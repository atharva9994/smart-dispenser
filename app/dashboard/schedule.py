"""Schedule page — view schedules, add new schedule, show next dispense time."""

from __future__ import annotations

import streamlit as st

from app.dashboard import api_client
from app.dashboard.api_client import fetch_medicines, fetch_next_dispense, get, post


@st.cache_data(ttl=20)
def _fetch_schedules_next(patient_id: int) -> dict | None:
    return fetch_next_dispense(patient_id)


def render(patient_id: int) -> None:
    st.title("📅 Schedules")

    # ── next dispense banner ──────────────────────────────────────────────────
    nxt = fetch_next_dispense(patient_id)
    next_dt = (nxt or {}).get("next_dispense_at")
    if next_dt:
        st.info(f"⏱ **Next dispense for this patient:** {next_dt[:19].replace('T', ' ')} UTC")
    else:
        st.info("No upcoming dispense scheduled.")

    st.divider()

    # ── existing schedules ────────────────────────────────────────────────────
    st.subheader("Active Schedules")

    # The API doesn't have a list-schedules-by-patient endpoint,
    # so we surface the next-dispense info and note what's scheduled.
    medicines = fetch_medicines()
    med_map = {m["id"]: m["name"] for m in medicines}

    # Fetch dispense history to infer which medicines are scheduled
    history_data = get(f"/dispense/history/{patient_id}", params={"limit": 100})
    events = (history_data or {}).get("events", [])

    if events:
        seen: dict[int, dict] = {}
        for e in events:
            mid = e["medicine_id"]
            if mid not in seen:
                seen[mid] = e
        rows = []
        for mid, e in seen.items():
            rows.append({
                "Medicine":       med_map.get(mid, f"id={mid}"),
                "Last Dispensed": e["dispensed_at"][:19].replace("T", " "),
                "Last Status":    e["status"],
            })
        import pandas as pd
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    else:
        st.caption("No dispense history yet — add a schedule below to get started.")

    st.divider()

    # ── add new schedule ──────────────────────────────────────────────────────
    st.subheader("Add New Schedule")

    if not medicines:
        st.warning("No medicines found. Add a medicine in the Inventory page first.")
        return

    med_options = {m["name"]: m["id"] for m in medicines}

    with st.form("add_schedule_form", clear_on_submit=True):
        selected_med  = st.selectbox("Medicine", list(med_options.keys()))
        times_per_day = st.number_input("Doses per day", min_value=1, max_value=6, value=2, step=1)

        st.caption("Enter one time per dose slot (HH:MM, 24-hour).")
        time_inputs = []
        cols = st.columns(min(int(times_per_day), 4))
        for i in range(int(times_per_day)):
            col = cols[i % len(cols)]
            t = col.text_input(f"Dose {i+1} time", value="08:00", key=f"sched_time_{i}")
            time_inputs.append(t)

        submitted = st.form_submit_button("Create Schedule")

    if submitted:
        import re
        bad = [t for t in time_inputs if not re.match(r"^\d{2}:\d{2}$", t)]
        if bad:
            st.error(f"Invalid time format (use HH:MM): {bad}")
        else:
            body = {
                "patient_id":     patient_id,
                "medicine_id":    med_options[selected_med],
                "times_per_day":  int(times_per_day),
                "scheduled_times": time_inputs,
            }
            result = post("/schedules", body)
            if result:
                api_client.fetch_next_dispense.clear()
                st.success(
                    f"Schedule created (id={result['id']}) for "
                    f"**{selected_med}** at {', '.join(time_inputs)}."
                )
                st.rerun()
