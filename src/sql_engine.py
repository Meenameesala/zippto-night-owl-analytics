"""DuckDB analytical engine, table builder, and safe read-only SQL executor."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import duckdb
import pandas as pd

from src.config import (
    DQ_REPORT_CSV,
    DUCKDB_PATH,
    SQL_DIR,
    ensure_directories,
)
from src.data_loader import RawDataset


FORBIDDEN_SQL_PATTERNS = re.compile(
    r"\b(DROP|DELETE|UPDATE|INSERT|ALTER|CREATE|REPLACE|TRUNCATE|ATTACH|DETACH|COPY|EXPORT|IMPORT|PRAGMA|GRANT|REVOKE|VACUUM|CALL|LOAD|INSTALL)\b",
    re.IGNORECASE,
)


def is_safe_readonly_sql(query: str) -> Tuple[bool, str]:
    """Validate that a user-submitted SQL query is strictly read-only SELECT/WITH."""
    cleaned = re.sub(r"--.*?$", "", query, flags=re.MULTILINE)
    cleaned = re.sub(r"/\*.*?\*/", "", cleaned, flags=re.DOTALL).strip()
    if not cleaned:
        return False, "Query is empty."
    # Disallow multiple statements separated by semicolons
    no_trailing_semi = cleaned.rstrip(";").strip()
    if ";" in no_trailing_semi:
        return False, "Only a single SQL statement is permitted."
    first_word = no_trailing_semi.split(None, 1)[0].upper()
    if first_word not in {"SELECT", "WITH", "EXPLAIN", "DESCRIBE", "SHOW"}:
        return False, f"Only read-only queries (SELECT / WITH) are allowed; got '{first_word}'."
    match = FORBIDDEN_SQL_PATTERNS.search(no_trailing_semi)
    if match:
        return False, f"Disallowed SQL keyword detected: '{match.group(1).upper()}'."
    return True, "OK"


def build_duckdb_database(
    orders_enriched: pd.DataFrame,
    refunds_clean: pd.DataFrame,
    cancelled_clean: pd.DataFrame,
    store_nights: pd.DataFrame,
    dq_report: pd.DataFrame,
    dq_summary: dict,
    raw: RawDataset,
    db_path: Optional[Path] = None,
) -> Path:
    """Persist all cleaned, enriched, dimension, and audit tables into DuckDB."""
    ensure_directories()
    target = Path(db_path) if db_path else DUCKDB_PATH
    if target.exists():
        target.unlink()

    con = duckdb.connect(str(target))
    try:
        tables = {
            "orders_delivered": orders_enriched,
            "refunds_clean": refunds_clean,
            "cancelled_clean": cancelled_clean,
            "store_nights": store_nights,
            "customers": raw.customers,
            "stores": raw.stores,
            "riders": raw.riders,
            "experiment_assignment": raw.experiment_assignment,
            "cost_rider_by_hour": raw.cost_rider_by_hour,
            "data_quality_report": dq_report,
        }
        for name, frame in tables.items():
            con.register(f"_tmp_{name}", frame)
            con.execute(f"CREATE TABLE {name} AS SELECT * FROM _tmp_{name}")
            con.unregister(f"_tmp_{name}")

        # Metadata table storing scalar cleaning stats for Q10 / Q11 pure-SQL reproducibility
        meta_df = pd.DataFrame(
            [
                {"metric_key": "raw_order_rows", "metric_value": float(dq_summary["raw_order_rows"])},
                {"metric_key": "raw_exact_duplicates", "metric_value": float(dq_summary["raw_exact_duplicates"])},
                {"metric_key": "duplicate_order_id_removed", "metric_value": float(dq_summary["duplicate_order_id_removed"])},
                {"metric_key": "raw_utc_rows", "metric_value": float(dq_summary["raw_utc_rows"])},
                {"metric_key": "unique_test_orders_removed", "metric_value": float(dq_summary["unique_test_orders_removed"])},
                {"metric_key": "gross_margin_on_goods", "metric_value": float(raw.cost_sheet["gross_margin_on_goods"])},
                {"metric_key": "packaging_cost_per_order", "metric_value": float(raw.cost_sheet["packaging_cost_per_order"])},
                {
                    "metric_key": "night_store_cost_per_store_per_night_inr",
                    "metric_value": float(raw.cost_sheet["night_store_cost_per_store_per_night_inr"]),
                },
            ]
        )
        con.register("_tmp_meta", meta_df)
        con.execute("CREATE TABLE pipeline_metadata AS SELECT * FROM _tmp_meta")
        con.unregister("_tmp_meta")

        # Also store raw_orders_audit summary (keeps DB compact while letting SQL verify Q10/Q11)
        raw_audit = raw.orders[["order_id", "source_system", "status", "is_test"]].copy()
        raw_audit["has_utc_z"] = raw.orders["created_at"].astype("string").str.endswith("Z", na=False)
        raw_audit["is_duplicate_order_id"] = raw.orders.duplicated(subset=["order_id"], keep="first")
        con.register("_tmp_raw_audit", raw_audit)
        con.execute("CREATE TABLE raw_orders_audit AS SELECT * FROM _tmp_raw_audit")
        con.unregister("_tmp_raw_audit")

        # Helpful indexes / views
        con.execute(
            """
            CREATE VIEW orders_since_launch AS
            SELECT * FROM orders_delivered WHERE since_launch = TRUE;
            """
        )
        con.execute(
            """
            CREATE VIEW night_orders_since_launch AS
            SELECT * FROM orders_delivered WHERE since_launch = TRUE AND is_night = TRUE;
            """
        )
    finally:
        con.close()

    return target


def get_connection(read_only: bool = True, db_path: Optional[Path] = None) -> duckdb.DuckDBPyConnection:
    target = Path(db_path) if db_path else DUCKDB_PATH
    return duckdb.connect(str(target), read_only=read_only)


def execute_readonly_query(query: str, db_path: Optional[Path] = None) -> pd.DataFrame:
    ok, reason = is_safe_readonly_sql(query)
    if not ok:
        raise ValueError(reason)
    con = get_connection(read_only=True, db_path=db_path)
    try:
        return con.execute(query).fetchdf()
    finally:
        con.close()


def parse_named_sql_file(sql_path: Path) -> Dict[str, str]:
    """Parse SQL file containing sections marked by `-- @name: <key>`."""
    content = sql_path.read_text(encoding="utf-8")
    pattern = re.compile(r"^--\s*@name:\s*(\S+)\s*$", re.MULTILINE)
    matches = list(pattern.finditer(content))
    queries: Dict[str, str] = {}
    for i, m in enumerate(matches):
        key = m.group(1)
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(content)
        sql_text = content[start:end].strip()
        if sql_text:
            queries[key] = sql_text
    return queries


def load_all_named_queries() -> Dict[str, str]:
    """Load all named queries from sql/*.sql."""
    all_q: Dict[str, str] = {}
    for fname in ["business_questions.sql", "data_quality.sql", "unit_economics.sql", "experiment_analysis.sql"]:
        path = SQL_DIR / fname
        if path.exists():
            all_q.update(parse_named_sql_file(path))
    return all_q
