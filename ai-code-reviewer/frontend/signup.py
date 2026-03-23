"""
Signup page UI component.
"""

from __future__ import annotations

import requests
import streamlit as st


def render_signup(api_base: str) -> bool:
    """Render signup form and call backend /signup."""
    with st.form("signup_form", clear_on_submit=False):
        st.markdown("### Create account")
        email = st.text_input("Email", placeholder="you@example.com")
        password = st.text_input("Password", type="password", placeholder="Create a strong password")
        submit = st.form_submit_button("Sign up", use_container_width=True)

    if not submit:
        return False
    if not email or not password:
        st.error("Email and password are required.")
        return False

    with st.spinner("Creating account..."):
        try:
            resp = requests.post(
                f"{api_base}/signup",
                json={"email": email, "password": password},
                timeout=20,
            )
        except requests.RequestException as e:
            st.error(f"Could not reach backend: {e}")
            return False
    st.caption(f"Signup API status: {resp.status_code}")
    with st.expander("Signup API response"):
        st.code(resp.text)

    if resp.status_code != 200:
        try:
            detail = resp.json().get("detail", "Signup failed.")
        except Exception:
            detail = resp.text
        st.error(detail)
        return False

    st.success("Account created. You can now log in.")
    return True
