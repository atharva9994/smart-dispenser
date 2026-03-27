"""
Thin httpx wrapper used by every dashboard page.
All API calls go through here so the base URL lives in one place.
"""

from __future__ import annotations

from typing import Any

import httpx
import streamlit as st

from app.config import settings

_BASE = settings.API_BASE_URL.rstrip("/")
_TIMEOUT = 10.0


def _url(path: str) -> str:
    return f"{_BASE}/{path.lstrip('/')}"


def get(path: str, params: dict | None = None) -> Any | None:
    try:
        r = httpx.get(_url(path), params=params, timeout=_TIMEOUT)
        r.raise_for_status()
        return r.json()
    except httpx.HTTPStatusError as e:
        st.error(f"API error {e.response.status_code}: {e.response.text}")
    except Exception as e:
        st.error(f"Could not reach API: {e}")
    return None


def post(path: str, body: dict | None = None, params: dict | None = None) -> Any | None:
    try:
        r = httpx.post(_url(path), json=body, params=params, timeout=_TIMEOUT)
        r.raise_for_status()
        if r.status_code == 204:
            return {}
        return r.json()
    except httpx.HTTPStatusError as e:
        st.error(f"API error {e.response.status_code}: {e.response.text}")
    except Exception as e:
        st.error(f"Could not reach API: {e}")
    return None


# ── cached fetchers (TTL keeps dashboard snappy without hammering the API) ─────

@st.cache_data(ttl=20)
def fetch_patients() -> list[dict]:
    # patients list: build by fetching ids 1..N — API has no list endpoint,
    # so we rely on the dispense history endpoint's patient_id set instead.
    # For simplicity we expose a helper that pages call to prime session_state.
    return []   # populated via fetch_patient() after creation


@st.cache_data(ttl=20)
def fetch_patient(patient_id: int) -> dict | None:
    return get(f"/patients/{patient_id}")


@st.cache_data(ttl=15)
def fetch_medicines() -> list[dict]:
    return get("/medicines") or []


@st.cache_data(ttl=15)
def fetch_stock(medicine_id: int) -> dict | None:
    return get(f"/medicines/{medicine_id}/stock")


@st.cache_data(ttl=20)
def fetch_dispense_history(patient_id: int, limit: int = 50) -> list[dict]:
    data = get(f"/dispense/history/{patient_id}", params={"limit": limit})
    return data.get("events", []) if data else []


@st.cache_data(ttl=20)
def fetch_next_dispense(patient_id: int) -> dict | None:
    return get(f"/schedules/{patient_id}/next")


@st.cache_data(ttl=20)
def fetch_adherence(patient_id: int, days: int = 30) -> dict | None:
    return get(f"/adherence/{patient_id}", params={"days": days})


@st.cache_data(ttl=20)
def fetch_alerts(patient_id: int) -> list[dict]:
    return get(f"/alerts/{patient_id}") or []
