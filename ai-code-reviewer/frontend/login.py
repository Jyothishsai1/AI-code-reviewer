"""
Login page UI component.
"""

from __future__ import annotations

from typing import Any

import requests
import streamlit as st


def render_login(api_base: str) -> dict[str, Any] | None:
    """Render login form and call backend /login."""
    with st.form("login_form", clear_on_submit=False):
        st.markdown("### Welcome back")
        email = st.text_input("Email", placeholder="you@example.com")
        password = st.text_input("Password", type="password", placeholder="Enter your password")
        submit = st.form_submit_button("Login", use_container_width=True)

    if not submit:
        return None
    if not email or not password:
        st.error("Please provide both email and password.")
        return None

    with st.spinner("Logging in..."):
        try:
            resp = requests.post(
                f"{api_base}/login",
                json={"email": email, "password": password},
                timeout=20,
            )
        except requests.RequestException as e:
            st.error(f"Could not reach backend: {e}")
            return None
    st.caption(f"Login API status: {resp.status_code}")
    with st.expander("Login API response"):
        st.code(resp.text)

    if resp.status_code != 200:
        try:
            detail = resp.json().get("detail", "Login failed.")
        except Exception:
            detail = resp.text
        st.error(detail)
        return None

    data = resp.json()
    st.success("Login successful.")
    return data
