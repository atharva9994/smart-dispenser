"""
Smart Dispenser Dashboard — Streamlit entry point.

Run with:
    streamlit run app/dashboard/main.py
"""

from __future__ import annotations

import streamlit as st

from app.config import settings

# ── page config (must be first Streamlit call) ────────────────────────────────
st.set_page_config(
    page_title="Smart Dispenser",
    page_icon="💊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── session-state defaults ────────────────────────────────────────────────────
if "patient_id" not in st.session_state:
    st.session_state["patient_id"]   = None
if "patient_name" not in st.session_state:
    st.session_state["patient_name"] = None

# ── sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 💊 Smart Dispenser")
    st.caption(f"API: `{settings.API_BASE_URL}`")
    st.caption(f"Hardware: `{settings.HARDWARE_BACKEND}`")
    st.divider()

    page = st.radio(
        "Navigation",
        [
            "📊 Overview",
            "👤 Patients",
            "📅 Schedule",
            "💊 Dispense Monitor",
            "📈 Adherence",
            "🤖 Prediction",
            "📦 Inventory",
            "🔔 Alerts",
        ],
        label_visibility="collapsed",
    )

    st.divider()

    # Active patient indicator
    pid   = st.session_state.get("patient_id")
    pname = st.session_state.get("patient_name")
    if pid:
        st.success(f"**Active patient**\n\n{pname} (id={pid})")
    else:
        st.warning("No patient selected.\nGo to **👤 Patients** to set one.")

    # Quick patient switcher
    with st.expander("Quick-switch patient"):
        new_pid = st.number_input("Patient ID", min_value=1, step=1, key="sidebar_pid")
        if st.button("Switch", use_container_width=True):
            from app.dashboard.api_client import fetch_patient
            data = fetch_patient(int(new_pid))
            if data:
                st.session_state["patient_id"]   = data["id"]
                st.session_state["patient_name"] = data["name"]
                st.rerun()

# ── patient-required guard ────────────────────────────────────────────────────
_PATIENT_FREE_PAGES = {"👤 Patients", "📦 Inventory"}

def _require_patient() -> int | None:
    pid = st.session_state.get("patient_id")
    if pid is None:
        st.info("👈 Select a patient in the **Patients** page or the sidebar first.")
        return None
    return int(pid)

# ── page routing ──────────────────────────────────────────────────────────────
if page == "📊 Overview":
    pid = _require_patient()
    if pid:
        from app.dashboard import overview
        overview.render(pid)

elif page == "👤 Patients":
    from app.dashboard import patients
    patients.render()

elif page == "📅 Schedule":
    pid = _require_patient()
    if pid:
        from app.dashboard import schedule
        schedule.render(pid)

elif page == "💊 Dispense Monitor":
    pid = _require_patient()
    if pid:
        from app.dashboard import dispense_monitor
        dispense_monitor.render(pid)

elif page == "📈 Adherence":
    pid = _require_patient()
    if pid:
        from app.dashboard import adherence
        adherence.render(pid)

elif page == "🤖 Prediction":
    pid = _require_patient()
    if pid:
        from app.dashboard import prediction
        prediction.render(pid)

elif page == "📦 Inventory":
    from app.dashboard import inventory
    inventory.render()

elif page == "🔔 Alerts":
    pid = _require_patient()
    if pid:
        from app.dashboard import alerts
        alerts.render(pid)
