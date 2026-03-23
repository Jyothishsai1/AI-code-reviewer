"""
Streamlit UI for AI Code Reviewer.
"""

from __future__ import annotations

import os
import sys
from typing import Any

import requests
import streamlit as st
from dotenv import load_dotenv

# Ensure local frontend and project root are on PYTHONPATH.
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Load .env from project root (parent of frontend/)
load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

DEFAULT_API = "http://127.0.0.1:8000"
API_BASE = os.getenv("API_BASE_URL", DEFAULT_API).rstrip("/")
REVIEW_URL = f"{API_BASE}/review"


def _inject_styles() -> None:
    st.markdown(
        """
        <style>
            .stApp {
                background: radial-gradient(circle at top, #17223b 0%, #0e1117 45%, #0b0e14 100%);
                color: #f5f7ff;
            }
            .main-card {
                max-width: 900px;
                margin: 0 auto;
                padding: 1.1rem 1.2rem;
                background: rgba(20, 24, 34, 0.85);
                border: 1px solid rgba(160, 180, 255, 0.16);
                border-radius: 18px;
                box-shadow: 0 12px 40px rgba(0, 0, 0, 0.35);
            }
            .stTextArea textarea { border-radius: 12px !important; }
            .stButton > button {
                border-radius: 12px;
                font-weight: 600;
                padding: 0.6rem 1rem;
            }
            .stMetric {
                background: rgba(70, 100, 255, 0.12);
                border: 1px solid rgba(120, 145, 255, 0.35);
                border-radius: 14px;
                padding: 12px;
            }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _detect_language(code: str) -> str:
    code_lower = code.lower()
    if "def " in code_lower or "import " in code_lower or "class " in code_lower:
        return "python"
    if "function " in code_lower or "const " in code_lower or "let " in code_lower:
        return "javascript"
    if "public class " in code_lower or "system.out.println" in code_lower:
        return "java"
    return "text"


def _render_code_with_issue_markers(code: str, problematic_lines: list[dict[str, Any]]) -> None:
    line_to_issue = {
        int(item["line"]): str(item.get("issue", "Potential issue"))
        for item in problematic_lines
        if isinstance(item, dict) and isinstance(item.get("line"), int)
    }
    lines = code.splitlines()
    annotated_lines: list[str] = []
    for idx, line in enumerate(lines, start=1):
        marker = "🔴" if idx in line_to_issue else "⚪"
        annotated_lines.append(f"{marker} {idx:>3} | {line}")
    st.code("\n".join(annotated_lines) if annotated_lines else code, language="text")

    if line_to_issue:
        st.markdown("### ⚠️ Problematic lines")
        for line_no, issue in sorted(line_to_issue.items()):
            st.markdown(f"- Line `{line_no}`: {issue}")


def render_review(data: dict, original_code: str) -> None:
    score = float(data.get("score", 0))
    issues = data.get("issues") or []
    suggestions = data.get("suggestions") or []
    refactored = data.get("refactored_code") or ""
    problematic_lines = data.get("problematic_lines") or []

    st.subheader("📊 Code score")
    score_col, meter_col = st.columns([1, 3])
    with score_col:
        st.metric(label="Quality", value=f"{score:.1f}/10")
    with meter_col:
        st.progress(int(max(0, min(100, score * 10))))

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("### 🐞 Issues")
        if issues:
            for i, item in enumerate(issues, start=1):
                st.markdown(f"{i}. {item}")
        else:
            st.info("No issues reported.")

    with col2:
        st.markdown("### ✨ Suggestions")
        if suggestions:
            for i, item in enumerate(suggestions, start=1):
                st.markdown(f"{i}. {item}")
        else:
            st.info("No suggestions.")

    st.markdown("### 🧾 Submitted code")
    _render_code_with_issue_markers(original_code, problematic_lines)

    st.markdown("### 🛠️ Refactored code")
    if refactored.strip():
        st.code(refactored, language=_detect_language(original_code))
    else:
        st.caption("No refactored version provided (see suggestions above).")


def main() -> None:
    st.set_page_config(page_title="AI Code Reviewer", page_icon="🤖", layout="wide")
    _inject_styles()

    with st.sidebar:
        st.markdown("### ⚙️ Backend")
        st.code(API_BASE)
        st.caption("Set `API_BASE_URL` in `.env` to change API host.")

    st.markdown('<div class="main-card">', unsafe_allow_html=True)
    st.title("🤖 AI Code Reviewer")
    st.caption("Paste your code and get AI-powered review instantly.")

    code = st.text_area(
        "Source code",
        height=280,
        placeholder="Paste your code here...",
        label_visibility="collapsed",
    )

    if code.strip():
        st.markdown("### 👀 Live syntax preview")
        st.code(code, language=_detect_language(code))

    if st.button("Review Code", type="primary", use_container_width=True):
        if not code.strip():
            st.warning("Please paste some code before reviewing.")
            st.markdown("</div>", unsafe_allow_html=True)
            return

        with st.spinner("Analyzing code with AI..."):
            try:
                resp = requests.post(REVIEW_URL, json={"code": code}, timeout=120)
            except requests.RequestException as e:
                st.error(f"Could not reach API: {e}")
                st.markdown("</div>", unsafe_allow_html=True)
                return

        if resp.status_code != 200:
            try:
                detail = resp.json().get("detail", resp.text)
            except Exception:
                detail = resp.text
            st.error(f"Review failed ({resp.status_code}): {detail}")
            st.markdown("</div>", unsafe_allow_html=True)
            return

        try:
            data = resp.json()
        except ValueError:
            st.error("Invalid JSON response from server.")
            st.markdown("</div>", unsafe_allow_html=True)
            return

        st.success("Review complete.")
        render_review(data, code)

    st.markdown("</div>", unsafe_allow_html=True)


if __name__ == "__main__":
    main()
