"""4-week night demand forecasting using historical daily/weekly night orders."""

from __future__ import annotations

from typing import Dict

import numpy as np
import pandas as pd
import statsmodels.api as sm
from sklearn.metrics import mean_absolute_error, mean_squared_error


def build_night_demand_forecast(
    orders_enriched: pd.DataFrame,
    horizon_days: int = 28,
) -> Dict[str, object]:
    """Forecast 4 weeks (28 days) of night demand from actual post-launch history.

    Methodology:
    - Uses real daily night order series (56 observed days: 28 Sep – 22 Nov 2026).
    - Evaluates OLS trend + day-of-week seasonality model on a 14-day chronological
      holdout (training on first 42 days, validating on last 14 days), and compares
      against a naive 7-day seasonal benchmark.
    - Refits the selected model on all 56 days and produces 28-day daily & 4-week
      weekly forecasts with 95% prediction intervals.
    """
    night_sl = orders_enriched[orders_enriched["since_launch"] & orders_enriched["is_night"]].copy()
    daily = (
        night_sl.groupby("date_ist", as_index=False)
        .agg(night_orders=("order_id", "count"), night_gmv=("gmv", "sum"))
        .sort_values("date_ist")
        .reset_index(drop=True)
    )

    # Ensure continuous daily index
    full_idx = pd.date_range(daily["date_ist"].min(), daily["date_ist"].max(), freq="D")
    daily = (
        pd.DataFrame({"date_ist": full_idx})
        .merge(daily, on="date_ist", how="left")
        .fillna({"night_orders": 0.0, "night_gmv": 0.0})
    )
    daily["t"] = np.arange(len(daily), dtype=float)
    daily["dow"] = daily["date_ist"].dt.dayofweek
    daily["is_weekend"] = daily["dow"].isin([5, 6]).astype(int)

    def _design_matrix(df: pd.DataFrame) -> pd.DataFrame:
        X = pd.DataFrame({"const": 1.0, "t": df["t"].to_numpy()}, index=df.index)
        for d in range(1, 7):
            X[f"dow_{d}"] = (df["dow"] == d).astype(float).to_numpy()
        return X

    # Chronological holdout evaluation: 42 train / 14 test
    train = daily.iloc[:-14].copy()
    test = daily.iloc[-14:].copy()

    model_cv = sm.OLS(train["night_orders"].to_numpy(), _design_matrix(train)).fit()
    pred_cv = model_cv.predict(_design_matrix(test)).to_numpy()
    actual_cv = test["night_orders"].to_numpy()

    # Seasonal naive benchmark (same day previous week, rolling 14 days via 7-day lag)
    naive_cv = np.concatenate([train["night_orders"].to_numpy()[-7:], train["night_orders"].to_numpy()[-7:]])

    # Evaluation metrics
    mae_ols = float(mean_absolute_error(actual_cv, pred_cv))
    rmse_ols = float(np.sqrt(mean_squared_error(actual_cv, pred_cv)))
    mape_ols = float(np.mean(np.abs((actual_cv - pred_cv) / np.maximum(actual_cv, 1.0))) * 100.0)

    mae_naive = float(mean_absolute_error(actual_cv, naive_cv))
    rmse_naive = float(np.sqrt(mean_squared_error(actual_cv, naive_cv)))
    mape_naive = float(np.mean(np.abs((actual_cv - naive_cv) / np.maximum(actual_cv, 1.0))) * 100.0)

    # Also test dampened/log-trend or pure DOW-mean (no linear trend) to guard against overfitting novelty decay
    X_tr_notrend = _design_matrix(train).drop(columns=["t"])
    X_te_notrend = _design_matrix(test).drop(columns=["t"])
    model_dow = sm.OLS(train["night_orders"].to_numpy(), X_tr_notrend).fit()
    pred_dow = model_dow.predict(X_te_notrend).to_numpy()
    mae_dow = float(mean_absolute_error(actual_cv, pred_dow))
    rmse_dow = float(np.sqrt(mean_squared_error(actual_cv, pred_dow)))
    mape_dow = float(np.mean(np.abs((actual_cv - pred_dow) / np.maximum(actual_cv, 1.0))) * 100.0)

    eval_table = pd.DataFrame(
        [
            {"model": "OLS (Trend + Day-of-Week)", "mae": mae_ols, "rmse": rmse_ols, "mape_pct": mape_ols},
            {"model": "DOW Seasonal Mean (No Trend)", "mae": mae_dow, "rmse": rmse_dow, "mape_pct": mape_dow},
            {"model": "Seasonal Naive (Lag-7)", "mae": mae_naive, "rmse": rmse_naive, "mape_pct": mape_naive},
        ]
    ).sort_values("rmse").reset_index(drop=True)

    best_model_name = str(eval_table.loc[0, "model"])

    # Refit best-performing model (between Trend+DOW and DOW-only) on all 56 observed days
    future_dates = pd.date_range(
        daily["date_ist"].max() + pd.Timedelta(days=1),
        periods=horizon_days,
        freq="D",
    )
    future = pd.DataFrame({"date_ist": future_dates})
    future["t"] = np.arange(len(daily), len(daily) + horizon_days, dtype=float)
    future["dow"] = future["date_ist"].dt.dayofweek

    if best_model_name == "OLS (Trend + Day-of-Week)":
        X_full = _design_matrix(daily)
        X_fut = _design_matrix(future)
    else:
        X_full = _design_matrix(daily).drop(columns=["t"])
        X_fut = _design_matrix(future).drop(columns=["t"])
        best_model_name = "DOW Seasonal Mean (No Trend)"

    final_model = sm.OLS(daily["night_orders"].to_numpy(), X_full).fit()
    sf = final_model.get_prediction(X_fut).summary_frame(alpha=0.05)
    # Clip floor at 0 orders
    future["predicted_orders"] = np.clip(sf["mean"].to_numpy(), 0.0, None)
    future["pi_low_95"] = np.clip(sf["obs_ci_lower"].to_numpy(), 0.0, None)
    future["pi_high_95"] = np.clip(sf["obs_ci_upper"].to_numpy(), 0.0, None)
    future["type"] = "Forecast"

    hist_out = daily[["date_ist", "night_orders", "night_gmv"]].copy()
    hist_out["predicted_orders"] = np.clip(final_model.fittedvalues.to_numpy(), 0.0, None)
    hist_out["pi_low_95"] = np.nan
    hist_out["pi_high_95"] = np.nan
    hist_out["type"] = "Actual"

    # Weekly summaries (historical W09..W16 + forecast W17..W20)
    daily["week_num"] = 9 + (np.arange(len(daily)) // 7)
    weekly_hist = (
        daily.groupby("week_num", as_index=False)
        .agg(
            week_start=("date_ist", "min"),
            orders=("night_orders", "sum"),
        )
    )
    weekly_hist["pi_low_95"] = np.nan
    weekly_hist["pi_high_95"] = np.nan
    weekly_hist["type"] = "Actual"

    # Forecast weekly variance assumes independent daily errors around model residual std
    future["week_num"] = 17 + (np.arange(len(future)) // 7)
    weekly_fut = (
        future.groupby("week_num", as_index=False)
        .agg(
            week_start=("date_ist", "min"),
            orders=("predicted_orders", "sum"),
        )
    )
    resid_std = float(np.sqrt(final_model.mse_resid))
    wk_margin = 1.96 * resid_std * np.sqrt(7.0)
    weekly_fut["pi_low_95"] = np.clip(weekly_fut["orders"] - wk_margin, 0.0, None)
    weekly_fut["pi_high_95"] = weekly_fut["orders"] + wk_margin
    weekly_fut["type"] = "Forecast"

    weekly_combined = pd.concat([weekly_hist, weekly_fut], ignore_index=True)
    weekly_combined["week_label"] = "W" + weekly_combined["week_num"].astype(str).str.zfill(2)

    # Trend diagnostic (OLS slope from Trend+DOW model on full 56 days)
    trend_full = sm.OLS(daily["night_orders"].to_numpy(), _design_matrix(daily)).fit()
    slope_per_day = float(trend_full.params["t"])
    slope_p = float(trend_full.pvalues["t"])

    return {
        "selected_model": best_model_name,
        "daily_history": hist_out,
        "daily_forecast": future,
        "weekly_combined": weekly_combined,
        "weekly_forecast": weekly_fut,
        "cv_table": eval_table,
        "cv_predictions": pd.DataFrame(
            {
                "date_ist": test["date_ist"].to_numpy(),
                "actual": actual_cv,
                "ols_trend_dow": pred_cv,
                "dow_mean": pred_dow,
                "seasonal_naive": naive_cv,
            }
        ),
        "diagnostics": {
            "observed_days": int(len(daily)),
            "horizon_days": horizon_days,
            "avg_daily_orders_hist": float(daily["night_orders"].mean()),
            "total_4wk_forecast": float(future["predicted_orders"].sum()),
            "total_4wk_pi_low": float(future["predicted_orders"].sum() - 1.96 * resid_std * np.sqrt(horizon_days)),
            "total_4wk_pi_high": float(future["predicted_orders"].sum() + 1.96 * resid_std * np.sqrt(horizon_days)),
            "trend_slope_per_day": slope_per_day,
            "trend_slope_p_value": slope_p,
            "r_squared_full": float(final_model.rsquared),
            "residual_std": resid_std,
        },
    }
