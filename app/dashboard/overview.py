"""Overview page — summary cards + recent events."""

from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd
import streamlit as st

from app.dashboard.api_client import (
    fetch_adherence,
    fetch_alerts,
    fetch_dispense_history,
    fetch_medicines,
    fetch_next_dispense,
)

_STATUS_EMOJI = {
    "taken":  "🟢",
    "missed": "🔴",
    "manual": "🔵",
    "remote": "🟣",
}


def _countdown(next_dt_str: str | None) -> str:
    if not next_dt_str:
        return "—"
    try:
        nxt = datetime.fromisoformat(next_dt_str.replace("Z", "+00:00"))
        delta = nxt - datetime.now(timezone.utc)
        if delta.total_seconds() < 0:
            return "Now"
        h, rem = divmod(int(delta.total_seconds()), 3600)
        m = rem // 60
        return f"{h}h {m}m"
    except Exception:
        return "—"


def render(patient_id: int) -> None:
    st.title("📊 Overview")

    # ── summary cards ─────────────────────────────────────────────────────────
    next_data    = fetch_next_dispense(patient_id)
    adh_data     = fetch_adherence(patient_id, days=1)
    alerts       = fetch_alerts(patient_id)
    medicines    = fetch_medicines()

    low_stock_count = sum(1 for m in medicines if m.get("is_low_stock"))
    active_alerts   = len(alerts)
    today_adh       = (adh_data or {}).get("average_adherence_pct", 0.0)
    next_dt         = (next_data or {}).get("next_dispense_at")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("⏱ Next Dose", _countdown(next_dt))
    c2.metric(
        "✅ Today's Adherence",
        f"{today_adh:.0f}%",
        delta=None,
    )
    c3.metric(
        "🔔 Active Alerts",
        active_alerts,
        delta_color="inverse",
    )
    c4.metric(
        "📦 Low-Stock Medicines",
        low_stock_count,
        delta_color="inverse",
    )

    st.divider()

    # ── stock warnings banner ─────────────────────────────────────────────────
    low_meds = [m for m in medicines if m.get("is_low_stock")]
    if low_meds:
        names = ", ".join(m["name"] for m in low_meds)
        st.warning(f"⚠️ Low stock: **{names}**")

    # ── recent dispense events ────────────────────────────────────────────────
    st.subheader("Recent Dispense Events")
    events = fetch_dispense_history(patient_id, limit=20)
    if not events:
        st.info("No dispense events recorded yet.")
        return

    rows = []
    for e in events:
        status = e.get("status", "")
        rows.append({
            "Time":         e.get("dispensed_at", "")[:19].replace("T", " "),
            "Status":       f"{_STATUS_EMOJI.get(status, '⚪')} {status}",
            "Medicine ID":  e.get("medicine_id"),
            "Triggered By": e.get("triggered_by") or "—",
        })

    df = pd.DataFrame(rows)
    st.dataframe(df, use_container_width=True, hide_index=True)
