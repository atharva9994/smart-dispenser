"""
Prediction page — risk gauge, probability score, what-if sliders.

The main prediction calls POST /predict/{patient_id} (uses ML model or heuristic).
The what-if panel computes probability client-side using the same logistic formula
as the training data generator, so no model file is needed for exploration.
"""

from __future__ import annotations

import math

import plotly.graph_objects as go
import streamlit as st

from app.dashboard.api_client import post

_RISK_COLOR = {
    "low":    "#28a745",
    "medium": "#FFC107",
    "high":   "#dc3545",
}

_RISK_EMOJI = {
    "low":    "🟢",
    "medium": "🟡",
    "high":   "🔴",
}


def _gauge(probability: float, risk_label: str) -> go.Figure:
    color = _RISK_COLOR.get(risk_label, "#6c757d")
    fig = go.Figure(go.Indicator(
        mode="gauge+number+delta",
        value=round(probability * 100, 1),
        number={"suffix": "%", "font": {"size": 40}},
        delta={"reference": 30, "valueformat": ".1f", "suffix": "%"},
        title={"text": "Miss Probability", "font": {"size": 18}},
        gauge={
            "axis": {"range": [0, 100], "ticksuffix": "%"},
            "bar":  {"color": color, "thickness": 0.25},
            "steps": [
                {"range": [0,  30], "color": "rgba(40,167,69,0.15)"},
                {"range": [30, 60], "color": "rgba(255,193,7,0.15)"},
                {"range": [60,100], "color": "rgba(220,53,69,0.15)"},
            ],
            "threshold": {
                "line": {"color": color, "width": 4},
                "thickness": 0.8,
                "value": probability * 100,
            },
        },
    ))
    fig.update_layout(
        height=300,
        margin=dict(l=20, r=20, t=30, b=10),
        paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def _sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def _whatif_prob(
    hour: int,
    dow: int,
    prev_missed: int,
    last_delay: int,
    doses_per_day: int,
    adherence_pct: float,
    stock_level: int,
) -> float:
    """Same logistic formula used in generate_data.py."""
    off_hours  = 1.0 if (hour < 7 or hour > 20) else 0.0
    is_weekend = 1.0 if dow >= 5 else 0.0
    low_stock  = 1.0 if stock_level < 5 else 0.0

    logit = (
        -2.50
        + 0.55  * prev_missed
        + 0.012 * last_delay
        - 0.030 * adherence_pct
        + 0.40  * off_hours
        + 0.30  * is_weekend
        + 0.60  * low_stock
        + 0.10  * (doses_per_day - 2)
    )
    return round(_sigmoid(logit), 4)


def _risk_from_prob(p: float) -> str:
    if p < 0.30:
        return "low"
    if p < 0.60:
        return "medium"
    return "high"


def render(patient_id: int) -> None:
    st.title("🤖 Missed-Dose Prediction")

    # ── live prediction ───────────────────────────────────────────────────────
    st.subheader("Live Prediction (from API)")
    st.caption(
        "Calls POST /predict/{patient_id} — uses the trained ML model when available, "
        "otherwise falls back to an adherence heuristic."
    )

    if st.button("🔮 Run Prediction", type="primary"):
        with st.spinner("Running prediction…"):
            result = post(f"/predict/{patient_id}")
        if result:
            prob  = result["miss_probability"]
            label = result["risk_label"]
            color = _RISK_COLOR.get(label, "#6c757d")
            emoji = _RISK_EMOJI.get(label, "⚪")

            col_gauge, col_info = st.columns([2, 1])
            col_gauge.plotly_chart(_gauge(prob, label), use_container_width=True)

            col_info.markdown("### Result")
            col_info.markdown(
                f"<h2 style='color:{color};'>{emoji} {label.upper()}</h2>",
                unsafe_allow_html=True,
            )
            col_info.metric("Miss Probability", f"{prob*100:.1f}%")
            col_info.metric("Prediction ID", result["id"])
            col_info.caption(
                f"Predicted at: {result['predicted_at'][:19].replace('T',' ')} UTC"
            )

    st.divider()

    # ── what-if analysis ──────────────────────────────────────────────────────
    st.subheader("What-If Analysis (interactive sliders)")
    st.caption(
        "Explore how each feature affects miss probability using the training-data "
        "logistic formula. No API call needed."
    )

    col_a, col_b = st.columns(2)
    with col_a:
        hour         = st.slider("Hour of Day",         0,  23, 8)
        dow          = st.slider("Day of Week (0=Mon)",  0,   6, 1)
        prev_missed  = st.slider("Prev Missed Doses",    0,   5, 0)
        last_delay   = st.slider("Last Delay (minutes)", 0, 120, 5)
    with col_b:
        doses_day    = st.slider("Doses per Day",        1,   6, 2)
        adherence    = st.slider("Adherence %",          0, 100, 85)
        stock        = st.slider("Stock Level",          0,  30, 15)

    prob  = _whatif_prob(hour, dow, prev_missed, last_delay, doses_day, adherence, stock)
    label = _risk_from_prob(prob)
    color = _RISK_COLOR[label]
    emoji = _RISK_EMOJI[label]

    c1, c2, c3 = st.columns(3)
    c1.metric("Simulated Miss Probability", f"{prob*100:.1f}%")
    c2.markdown(
        f"<div style='text-align:center;padding-top:8px;"
        f"font-size:1.3rem;font-weight:bold;color:{color};'>"
        f"{emoji} {label.upper()}</div>",
        unsafe_allow_html=True,
    )
    c3.plotly_chart(_gauge(prob, label), use_container_width=True)

    # ── feature impact table ──────────────────────────────────────────────────
    with st.expander("Feature impact (partial effects)"):
        import pandas as pd
        baseline = _whatif_prob(8, 1, 0, 5, 2, 85, 15)
        impacts = []
        for name, val, alt in [
            ("hour_of_day",        hour,        22),
            ("day_of_week",        dow,          6),
            ("prev_missed_doses",  prev_missed,  5),
            ("last_delay_minutes", last_delay,  60),
            ("doses_per_day",      doses_day,    4),
            ("adherence_pct",      adherence,   40),
            ("stock_level",        stock,        2),
        ]:
            alt_args = dict(
                hour=hour, dow=dow, prev_missed=prev_missed,
                last_delay=last_delay, doses_per_day=doses_day,
                adherence_pct=adherence, stock_level=stock,
            )
            key_map = {
                "hour_of_day": "hour", "day_of_week": "dow",
                "prev_missed_doses": "prev_missed", "last_delay_minutes": "last_delay",
                "doses_per_day": "doses_per_day", "adherence_pct": "adherence_pct",
                "stock_level": "stock_level",
            }
            alt_args[key_map[name]] = alt
            alt_prob = _whatif_prob(**alt_args)
            impacts.append({
                "Feature":       name,
                "Current Value": val,
                "Stress Value":  alt,
                "Current Prob %": f"{prob*100:.1f}%",
                "Stressed Prob %": f"{alt_prob*100:.1f}%",
                "Δ":             f"{(alt_prob - prob)*100:+.1f}%",
            })
        st.dataframe(pd.DataFrame(impacts), use_container_width=True, hide_index=True)
