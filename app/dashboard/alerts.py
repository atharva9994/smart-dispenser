"""Alerts page — active alerts table, resolve & remote-dispense actions."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.dashboard import api_client
from app.dashboard.api_client import fetch_alerts, fetch_medicines, post

_TYPE_EMOJI = {
    "low_stock":      "📦",
    "missed_dose":    "💊",
    "remote_trigger": "📡",
    "system":         "⚙️",
}


def render(patient_id: int) -> None:
    st.title("🔔 Alerts")

    medicines = fetch_medicines()
    med_map   = {m["id"]: m["name"] for m in medicines}

    alerts = fetch_alerts(patient_id)

    if not alerts:
        st.success("✅ No active alerts for this patient.")
    else:
        st.warning(f"**{len(alerts)} active alert(s)** require attention.")

    # ── active alerts table ───────────────────────────────────────────────────
    if alerts:
        st.subheader("Active Alerts")
        for alert in alerts:
            atype   = alert.get("alert_type", "")
            emoji   = _TYPE_EMOJI.get(atype, "🔔")
            med_id  = alert.get("medicine_id")
            med_name = med_map.get(med_id, f"id={med_id}") if med_id else "—"
            created = alert.get("created_at", "")[:19].replace("T", " ")

            with st.container(border=True):
                col_info, col_actions = st.columns([4, 1])
                with col_info:
                    st.markdown(
                        f"**{emoji} {atype.replace('_',' ').title()}**  "
                        f"·  id={alert['id']}  ·  Medicine: {med_name}  ·  {created} UTC"
                    )
                    st.caption(alert.get("message", ""))

                with col_actions:
                    # Both buttons call the same endpoint (trigger resolves + dispenses).
                    # Show "Resolve & Dispense" for medicine-linked alerts,
                    # "Resolve" label for system/informational alerts.
                    btn_label = "💊 Resolve & Dispense" if med_id else "✅ Resolve"
                    if st.button(btn_label, key=f"resolve_{alert['id']}", use_container_width=True):
                        _trigger(alert["id"])

    st.divider()

    # ── alerts summary table (read-only) ──────────────────────────────────────
    if alerts:
        with st.expander("Table view"):
            rows = [{
                "ID":       a["id"],
                "Type":     f"{_TYPE_EMOJI.get(a['alert_type'], '🔔')} {a['alert_type']}",
                "Medicine": med_map.get(a.get("medicine_id"), "—"),  # type: ignore[arg-type]
                "Message":  a["message"][:80] + ("…" if len(a["message"]) > 80 else ""),
                "Created":  a["created_at"][:16].replace("T", " "),
            } for a in alerts]
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    st.divider()

    # ── create alert manually ─────────────────────────────────────────────────
    st.subheader("Create Alert Manually")
    with st.form("create_alert_form", clear_on_submit=True):
        alert_type = st.selectbox(
            "Alert Type",
            ["missed_dose", "low_stock", "remote_trigger", "system"],
        )
        medicine_options = {m["name"]: m["id"] for m in medicines}
        sel_med = st.selectbox("Medicine (optional)", ["— none —"] + list(medicine_options))
        message = st.text_area("Message", max_chars=500)
        submitted = st.form_submit_button("Create Alert")

    if submitted:
        if not message.strip():
            st.error("Message is required.")
        else:
            body = {
                "patient_id":  patient_id,
                "medicine_id": medicine_options.get(sel_med) if sel_med != "— none —" else None,
                "alert_type":  alert_type,
                "message":     message.strip(),
            }
            result = post("/alerts", body)
            if result:
                api_client.fetch_alerts.clear()
                st.success(f"Alert created (id={result['id']}).")
                st.rerun()

    # ── refresh ────────────────────────────────────────────────────────────────
    if st.button("🔄 Refresh Alerts"):
        api_client.fetch_alerts.clear()
        st.rerun()


def _trigger(alert_id: int) -> None:
    with st.spinner("Triggering remote dispense…"):
        result = post(f"/alerts/{alert_id}/trigger")
    if result is not None:
        api_client.fetch_alerts.clear()
        api_client.fetch_dispense_history.clear()
        st.success(f"Remote dispense triggered for alert {alert_id}.")
        st.rerun()
