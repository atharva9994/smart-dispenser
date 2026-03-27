"""Dispense Monitor — manual dispense button + live event log."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.dashboard import api_client
from app.dashboard.api_client import fetch_dispense_history, fetch_medicines, get, post

_STATUS_COLOR = {
    "taken":  "#28a745",
    "missed": "#dc3545",
    "manual": "#007bff",
    "remote": "#6f42c1",
}

_STATUS_EMOJI = {
    "taken":  "🟢 taken",
    "missed": "🔴 missed",
    "manual": "🔵 manual",
    "remote": "🟣 remote",
}


@st.cache_data(ttl=15)
def _fetch_schedules_for_patient(patient_id: int) -> list[dict]:
    """Infer active schedules from dispense history (no list endpoint)."""
    history_data = get(f"/dispense/history/{patient_id}", params={"limit": 200})
    events = (history_data or {}).get("events", [])
    seen: dict[int, int] = {}  # schedule_id → medicine_id
    for e in events:
        sid = e.get("schedule_id")
        if sid and sid not in seen:
            seen[sid] = e["medicine_id"]
    return [{"schedule_id": sid, "medicine_id": mid} for sid, mid in seen.items()]


def render(patient_id: int) -> None:
    st.title("💊 Dispense Monitor")

    medicines = fetch_medicines()
    med_map   = {m["id"]: m["name"] for m in medicines}

    # ── manual dispense ───────────────────────────────────────────────────────
    st.subheader("Manual Dispense")

    schedules = _fetch_schedules_for_patient(patient_id)
    if not schedules:
        st.info(
            "No schedules found for this patient. "
            "Create one on the Schedule page first."
        )
    else:
        sched_labels = {
            f"Schedule {s['schedule_id']} — {med_map.get(s['medicine_id'], 'unknown')}": s["schedule_id"]
            for s in schedules
        }
        col_sel, col_who, col_btn = st.columns([3, 2, 1])
        selected_label  = col_sel.selectbox("Select Schedule", list(sched_labels.keys()))
        triggered_by    = col_who.text_input("Triggered by", value="manual_dashboard", max_chars=100)
        do_dispense     = col_btn.button("🚀 Dispense", use_container_width=True, type="primary")

        if do_dispense:
            sid = sched_labels[selected_label]
            with st.spinner("Actuating dispenser…"):
                result = post(
                    f"/dispense/manual/{sid}",
                    params={"triggered_by": triggered_by or "manual_dashboard"},
                )
            if result:
                api_client.fetch_dispense_history.clear()
                st.success(
                    f"✅ Dispensed! Event id={result['id']} "
                    f"at {result['dispensed_at'][:19].replace('T', ' ')} UTC"
                )
                st.rerun()

    st.divider()

    # ── live event log ────────────────────────────────────────────────────────
    st.subheader("Dispense Event Log")

    limit = st.slider("Events to show", min_value=10, max_value=200, value=50, step=10)
    events = fetch_dispense_history(patient_id, limit=limit)

    if not events:
        st.info("No events yet.")
        return

    rows = []
    for e in events:
        status = e.get("status", "")
        rows.append({
            "ID":           e["id"],
            "Time (UTC)":   e["dispensed_at"][:19].replace("T", " "),
            "Medicine":     med_map.get(e["medicine_id"], f"id={e['medicine_id']}"),
            "Status":       _STATUS_EMOJI.get(status, status),
            "Schedule":     e.get("schedule_id") or "—",
            "Triggered By": e.get("triggered_by") or "—",
        })

    df = pd.DataFrame(rows)

    # Colour the Status column using st.dataframe column_config
    st.dataframe(
        df,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Status": st.column_config.TextColumn("Status"),
        },
    )

    # ── refresh controls ──────────────────────────────────────────────────────
    if st.button("🔄 Refresh Log"):
        api_client.fetch_dispense_history.clear()
        st.rerun()
