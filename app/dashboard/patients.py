"""Patients page — view profiles, add new patient, select active patient."""

from __future__ import annotations

import streamlit as st

from app.dashboard import api_client
from app.dashboard.api_client import fetch_patient, post


def render() -> None:
    st.title("👤 Patients")

    # ── patient lookup / selector ─────────────────────────────────────────────
    st.subheader("Select Active Patient")

    col_id, col_btn = st.columns([2, 1])
    lookup_id = col_id.number_input(
        "Patient ID", min_value=1, step=1, key="lookup_patient_id"
    )
    if col_btn.button("Load Patient", use_container_width=True):
        data = fetch_patient(int(lookup_id))
        if data:
            st.session_state["patient_id"]   = data["id"]
            st.session_state["patient_name"] = data["name"]
            st.success(f"Active patient set to **{data['name']}** (id={data['id']})")

    # ── show active patient card ──────────────────────────────────────────────
    pid = st.session_state.get("patient_id")
    if pid:
        data = fetch_patient(pid)
        if data:
            st.divider()
            st.subheader(f"Profile — {data['name']}")
            c1, c2, c3 = st.columns(3)
            c1.metric("ID", data["id"])
            c2.metric("Date of Birth", data.get("dob") or "—")
            c3.metric("Contact", data.get("contact") or "—")
            st.caption(f"Created: {data['created_at'][:19].replace('T', ' ')} UTC")

    st.divider()

    # ── add new patient ───────────────────────────────────────────────────────
    st.subheader("Add New Patient")
    with st.form("add_patient_form", clear_on_submit=True):
        name     = st.text_input("Full Name *", max_chars=120)
        dob      = st.date_input("Date of Birth", value=None)
        contact  = st.text_input("Contact (phone/email)", max_chars=20)
        caregiver_id = st.number_input(
            "Caregiver ID (optional)", min_value=0, step=1, value=0
        )
        submitted = st.form_submit_button("Create Patient")

    if submitted:
        if not name.strip():
            st.error("Name is required.")
        else:
            body = {
                "name": name.strip(),
                "dob": dob.isoformat() if dob else None,
                "contact": contact.strip() or None,
                "caregiver_id": int(caregiver_id) if caregiver_id else None,
            }
            result = post("/patients", body)
            if result:
                api_client.fetch_patient.clear()
                st.session_state["patient_id"]   = result["id"]
                st.session_state["patient_name"] = result["name"]
                st.success(
                    f"Patient **{result['name']}** created (id={result['id']}) "
                    "and set as active."
                )
