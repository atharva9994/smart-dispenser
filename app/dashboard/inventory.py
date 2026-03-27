"""Inventory page — stock levels, progress bars, low-stock warnings, log history."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app.dashboard import api_client
from app.dashboard.api_client import fetch_medicines, fetch_stock, post


def _stock_bar_chart(medicines: list[dict]) -> go.Figure:
    names  = [m["name"] for m in medicines]
    stocks = [m["stock_quantity"] for m in medicines]
    tholds = [m["low_stock_threshold"] for m in medicines]
    colors = ["#dc3545" if m["is_low_stock"] else "#28a745" for m in medicines]

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=names, y=stocks,
        marker_color=colors,
        name="Stock",
        text=stocks,
        textposition="outside",
    ))
    fig.add_trace(go.Scatter(
        x=names, y=tholds,
        mode="markers",
        marker=dict(symbol="line-ew-open", size=20, color="#FFC107", line_width=2),
        name="Threshold",
    ))
    fig.update_layout(
        title="Current Stock Levels",
        xaxis_title="Medicine",
        yaxis_title="Units",
        height=350,
        margin=dict(l=0, r=0, t=40, b=0),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        showlegend=True,
    )
    return fig


def render() -> None:
    st.title("📦 Inventory")

    medicines = fetch_medicines()
    if not medicines:
        st.info("No medicines registered yet.")
        return

    # ── low-stock banners ─────────────────────────────────────────────────────
    low = [m for m in medicines if m["is_low_stock"]]
    if low:
        for m in low:
            st.error(
                f"🚨 **{m['name']}** is low: "
                f"{m['stock_quantity']} {m['dosage_unit']}(s) "
                f"(threshold: {m['low_stock_threshold']})"
            )
    else:
        st.success("✅ All medicines are adequately stocked.")

    st.divider()

    # ── stock overview ────────────────────────────────────────────────────────
    st.subheader("Stock Overview")
    st.plotly_chart(_stock_bar_chart(medicines), use_container_width=True)

    # ── per-medicine progress bars ────────────────────────────────────────────
    st.subheader("Stock Progress")
    for m in medicines:
        qty   = m["stock_quantity"]
        thold = m["low_stock_threshold"]
        # Progress relative to 30 (display ceiling)
        ceiling = max(30, qty, thold * 4)
        pct     = min(qty / ceiling, 1.0)
        color   = "🔴" if m["is_low_stock"] else "🟢"
        st.markdown(
            f"{color} **{m['name']}** — "
            f"{qty} / {ceiling} {m['dosage_unit']}(s)  "
            f"*(low-stock threshold: {thold})*"
        )
        st.progress(pct)

    st.divider()

    # ── add medicine ──────────────────────────────────────────────────────────
    st.subheader("Add New Medicine")
    with st.form("add_medicine_form", clear_on_submit=True):
        name       = st.text_input("Medicine Name *", max_chars=150)
        unit       = st.text_input("Dosage Unit (e.g. tablet, mg, ml) *", max_chars=40)
        stock_qty  = st.number_input("Initial Stock", min_value=0, value=30, step=1)
        thold      = st.number_input("Low-Stock Threshold", min_value=0, value=5, step=1)
        submitted  = st.form_submit_button("Add Medicine")

    if submitted:
        if not name.strip() or not unit.strip():
            st.error("Name and dosage unit are required.")
        else:
            result = post("/medicines", {
                "name":               name.strip(),
                "dosage_unit":        unit.strip(),
                "stock_quantity":     int(stock_qty),
                "low_stock_threshold": int(thold),
            })
            if result:
                api_client.fetch_medicines.clear()
                st.success(f"Medicine **{result['name']}** added (id={result['id']}).")
                st.rerun()

    st.divider()

    # ── per-medicine detail ───────────────────────────────────────────────────
    st.subheader("Medicine Details")
    rows = []
    for m in medicines:
        rows.append({
            "ID":            m["id"],
            "Name":          m["name"],
            "Stock":         m["stock_quantity"],
            "Unit":          m["dosage_unit"],
            "Threshold":     m["low_stock_threshold"],
            "Low Stock?":    "🔴 Yes" if m["is_low_stock"] else "🟢 No",
        })
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
