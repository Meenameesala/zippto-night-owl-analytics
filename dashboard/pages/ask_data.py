"""Page 7 — Ask the Data (Controlled SQL-Grounded AI Assistant)."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from dashboard.components.kpi_cards import render_hero_header
from src.ai_assistant import answer_data_question

SUGGESTED_QUESTIONS = [
    "Are night orders profitable?",
    "Which city loses the most money at night?",
    "What is the night repeat rate?",
    "Is free delivery increasing orders?",
    "Which hour has the highest contribution?",
    "How many duplicate rows were removed?",
    "What is the refund rate for night vs day?",
    "What is the four-week demand forecast?",
]


def render(filtered_df: pd.DataFrame, ctx: dict) -> None:
    render_hero_header(
        title="Ask the Data — AI Analytics Assistant",
        subtitle="Verified, zero-hallucination Q&A powered by controlled DuckDB SQL retrieval (no paid API key required)",
        status_text="SQL-Grounded Mode",
        refresh_label="Live DuckDB Backing",
    )

    if "chat_history" not in st.session_state:
        st.session_state["chat_history"] = [
            {
                "role": "assistant",
                "content": (
                    "Hello! I'm the **Zippto Night Owl Analytics Assistant**. Every number I share comes directly "
                    "from the cleaned DuckDB database and verified statistical models — never guessed. "
                    "Pick a suggested question below or type your own!"
                ),
                "sql": None,
            }
        ]

    st.caption("Quick prompts:")
    cols = st.columns(4)
    for idx, prompt_text in enumerate(SUGGESTED_QUESTIONS):
        with cols[idx % 4]:
            if st.button(prompt_text, key=f"qp_{idx}", width="stretch"):
                ans, sql = answer_data_question(prompt_text, ctx)
                st.session_state["chat_history"].append({"role": "user", "content": prompt_text, "sql": None})
                st.session_state["chat_history"].append({"role": "assistant", "content": ans, "sql": sql})
                st.rerun()

    st.markdown("---")
    for msg in st.session_state["chat_history"]:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg.get("sql"):
                with st.expander("View backing SQL query"):
                    st.code(msg["sql"], language="sql")

    user_q = st.chat_input("Ask anything about Zippto Night Owl profitability, cities, experiment, or forecast...")
    if user_q:
        ans, sql = answer_data_question(user_q, ctx)
        st.session_state["chat_history"].append({"role": "user", "content": user_q, "sql": None})
        st.session_state["chat_history"].append({"role": "assistant", "content": ans, "sql": sql})
        st.rerun()


if __name__ == "__main__":
    st.switch_page("app.py")
