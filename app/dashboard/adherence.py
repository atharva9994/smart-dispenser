"""Adherence page — line chart, taken vs missed bar chart, overall score."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app.dashboard.api_client import fetch_adherence, fetch_dispense_history, fetch_medicines


def _adherence_line_chart(logs: list[dict]) -> go.Figure:
    dates = [l["date"] for l in logs]
    pcts  = [l["adherence_pct"] for l in logs]

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=dates, y=pcts,
        mode="lines+markers",
        name="Adherence %",
        line=dict(color="#4CAF50", width=2),
        marker=dict(size=6),
        fill="tozeroy",
        fillcolor="rgba(76,175,80,0.12)",
    ))
    fig.add_hline(y=80, line_dash="dash", line_color="#FFC107",
                  annotation_text="Target 80%", annotation_position="bottom right")
    fig.update_layout(
        title="Daily Adherence % (last 30 days)",
        xaxis_title="Date",
        yaxis_title="Adherence %",
        yaxis=dict(range=[0, 105]),
        height=350,
        margin=dict(l=0, r=0, t=40, b=0),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def _taken_missed_bar(events: list[dict], med_map: dict[int, str]) -> go.Figure:
    taken_counts:  dict[str, int] = {}
    missed_counts: dict[str, int] = {}

    for e in events:
        name = med_map.get(e["medicine_id"], f"id={e['medicine_id']}")
        if e["status"] == "missed":
            missed_counts[name] = missed_counts.get(name, 0) + 1
        else:
            taken_counts[name] = taken_counts.get(name, 0) + 1

    all_names = sorted(set(list(taken_counts) + list(missed_counts)))

    fig = go.Figure()
    fig.add_trace(go.Bar(
        name="Taken",
        x=all_names,
        y=[taken_counts.get(n, 0) for n in all_names],
        marker_color="#28a745",
    ))
    fig.add_trace(go.Bar(
        name="Missed",
        x=all_names,
        y=[missed_counts.get(n, 0) for n in all_names],
        marker_color="#dc3545",
    ))
    fig.update_layout(
        barmode="group",
        title="Taken vs Missed per Medicine",
        xaxis_title="Medicine",
        yaxis_title="Count",
        height=350,
        margin=dict(l=0, r=0, t=40, b=0),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    return fig


def render(patient_id: int) -> None:
    st.title("📈 Adherence")

    days = st.slider("Lookback period (days)", min_value=7, max_value=90, value=30, step=7)
    data = fetch_adherence(patient_id, days=days)

    if not data or not data.get("logs"):
        st.info("No adherence data for this patient yet.")
        return

    logs    = data["logs"]
    avg_pct = data["average_adherence_pct"]

    # ── overall score card ────────────────────────────────────────────────────
    color = "#28a745" if avg_pct >= 80 else ("#FFC107" if avg_pct >= 50 else "#dc3545")
    label = "Excellent" if avg_pct >= 80 else ("Moderate" if avg_pct >= 50 else "Poor")

    c1, c2, c3 = st.columns(3)
    c1.metric("📊 Avg Adherence", f"{avg_pct:.1f}%")
    c2.metric("📅 Days Tracked", len(logs))
    total_taken  = sum(l["taken_doses"]  for l in logs)
    total_doses  = sum(l["total_doses"]  for l in logs)
    c3.metric("💊 Total Doses Taken", f"{total_taken} / {total_doses}")

    st.markdown(
        f"<p style='font-size:1.1rem;'>Overall status: "
        f"<strong style='color:{color};'>{label}</strong></p>",
        unsafe_allow_html=True,
    )

    st.divider()

    # ── line chart ────────────────────────────────────────────────────────────
    logs_sorted = sorted(logs, key=lambda l: l["date"])
    st.plotly_chart(_adherence_line_chart(logs_sorted), use_container_width=True)

    # ── taken vs missed bar chart ─────────────────────────────────────────────
    medicines = fetch_medicines()
    med_map   = {m["id"]: m["name"] for m in medicines}
    events    = fetch_dispense_history(patient_id, limit=200)

    if events:
        st.plotly_chart(_taken_missed_bar(events, med_map), use_container_width=True)
    else:
        st.info("No dispense events to break down per medicine yet.")

    # ── raw log table ─────────────────────────────────────────────────────────
    with st.expander("Raw Adherence Log"):
        df = pd.DataFrame([
            {
                "Date":          l["date"],
                "Total Doses":   l["total_doses"],
                "Taken":         l["taken_doses"],
                "Missed":        l["total_doses"] - l["taken_doses"],
                "Adherence %":   f"{l['adherence_pct']:.1f}%",
            }
            for l in logs_sorted
        ])
        st.dataframe(df, use_container_width=True, hide_index=True)
