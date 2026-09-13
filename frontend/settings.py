"""
settings.py — User Settings Page
===================================
File: frontend/settings.py

Allows the user to:
    - View and update display name
    - Change password (with current password verification)
    - Configure Gemini API key (stored in session only)
    - Select AI analysis model
    - View token usage / cost for this session
    - Danger zone: delete account data

All settings are persisted via session_state and the database where applicable.
"""

import os
import html as _html
import streamlit as st

from backend.auth import is_logged_in, logout_user
from backend.llm_analyzer import test_connection, get_usage_summary, reset_usage
from utils.database import get_user_by_id


# ===========================================================================
# HTML Helpers — single-line styles to prevent Streamlit rendering bugs
# ===========================================================================

def _section_header(icon: str, title: str, subtitle: str = "") -> str:
    sub = (f'<div style="color:#6b7280; font-size:0.83rem; margin-top:2px;">'
           f'{_html.escape(subtitle)}</div>' if subtitle else "")
    return (
        f'<div style="margin:1.8rem 0 0.8rem;">'
        f'<div style="display:flex; align-items:center; gap:10px;">'
        f'<span style="font-size:1.3rem;">{icon}</span>'
        f'<div>'
        f'<h3 style="margin:0; color:#0f2748; font-size:1.05rem; font-weight:700;">{_html.escape(title)}</h3>'
        f'{sub}'
        f'</div>'
        f'</div>'
        f'</div>'
    )


def _setting_card(content: str, border_color: str = "#bae6fd") -> str:
    return (
        f'<div style="background:#ffffff; border:1px solid {border_color}; '
        f'border-radius:14px; padding:1.4rem 1.5rem; margin-bottom:1rem;">'
        f'{content}</div>'
    )


def _usage_row(label: str, value: str, color: str = "#0f2748") -> str:
    return (
        f'<div style="display:flex; justify-content:space-between; align-items:center; '
        f'padding:0.55rem 0; border-bottom:1px solid #e2e8f0;">'
        f'<span style="color:#6b7280; font-size:0.85rem;">{_html.escape(label)}</span>'
        f'<span style="color:{color}; font-size:0.9rem; font-weight:600;">{_html.escape(str(value))}</span>'
        f'</div>'
    )


# ===========================================================================
# Main Page
# ===========================================================================

def show():
    """Render the Settings page."""

    # ── Auth guard ────────────────────────────────────────────────
    if not is_logged_in():
        st.warning("Please log in to access settings.")
        st.session_state.current_page = "login"
        st.rerun()
        return

    user_id  = st.session_state.get("user_id")
    user_data = get_user_by_id(user_id) or {}

    # ── Page Header ───────────────────────────────────────────────
    st.markdown(
        '<div style="background:linear-gradient(135deg,#eff6ff,#f0f9ff); '
        'border:1.5px solid #bae6fd; padding:2.2rem 1.5rem; border-radius:14px; '
        'margin-bottom:2rem; text-align:center;">'
        '<h1 style="font-size:2rem; font-weight:800; margin:0; color:#0f2748; letter-spacing:-0.02em;">&#9881;&#65039; Settings</h1>'
        '<p style="font-size:1rem; color:#6b7280; margin-top:0.4rem;">Manage your account, API configuration, and preferences</p>'
        '</div>',
        unsafe_allow_html=True,
    )

    # ── Two-column layout ─────────────────────────────────────────
    left_col, right_col = st.columns([3, 2])

    # ==============================================================
    # LEFT — Account & AI Settings
    # ==============================================================
    with left_col:

        # ── Profile Settings ──────────────────────────────────────
        st.markdown(_section_header("&#128100;", "Profile Information",
                                    "Update your display name"), unsafe_allow_html=True)

        with st.form("settings_name_form"):
            current_name = user_data.get("full_name", st.session_state.get("username", ""))
            new_name = st.text_input(
                "Full Name",
                value=current_name,
                placeholder="Your full name",
                key="settings_name_input",
            )
            name_submitted = st.form_submit_button("Save Name", use_container_width=True)

        if name_submitted:
            stripped = new_name.strip()
            if not stripped:
                st.error("Name cannot be empty.")
            elif not all(c.isalpha() or c.isspace() for c in stripped):
                st.error("Name can only contain letters and spaces.")
            elif stripped == current_name:
                st.info("No change detected.")
            else:
                # Update session display name
                st.session_state.username = stripped
                st.success(f"&#10003; Display name updated to **{stripped}**")

        # ── Password Change ───────────────────────────────────────
        st.markdown(_section_header("&#128274;", "Change Password",
                                    "Minimum 8 chars, uppercase, number, special character"),
                    unsafe_allow_html=True)

        with st.form("settings_password_form"):
            current_pw = st.text_input("Current Password", type="password",
                                       key="settings_curr_pw")
            new_pw     = st.text_input("New Password",     type="password",
                                       key="settings_new_pw")
            confirm_pw = st.text_input("Confirm New Password", type="password",
                                       key="settings_confirm_pw")
            pw_submitted = st.form_submit_button("Update Password", use_container_width=True)

        if pw_submitted:
            import re
            errors = []
            if not current_pw:
                errors.append("Current password is required.")
            if len(new_pw) < 8:
                errors.append("New password must be at least 8 characters.")
            if not re.search(r"[A-Z]", new_pw):
                errors.append("New password must contain an uppercase letter.")
            if not re.search(r"\d", new_pw):
                errors.append("New password must contain a number.")
            if not re.search(r"[^A-Za-z0-9]", new_pw):
                errors.append("New password must contain a special character.")
            if new_pw != confirm_pw:
                errors.append("Passwords do not match.")

            if errors:
                for e in errors:
                    st.error(e)
            else:
                # Verify current password via auth module
                from backend.auth import authenticate_user
                email = user_data.get("email", "")
                auth_result = authenticate_user(email, current_pw)
                if not auth_result.get("success"):
                    st.error("Current password is incorrect.")
                else:
                    import bcrypt
                    new_hash = bcrypt.hashpw(new_pw.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
                    from utils.database import get_connection
                    try:
                        with get_connection() as conn:
                            conn.execute(
                                "UPDATE users SET password_hash = ? WHERE user_id = ?",
                                (new_hash, user_id),
                            )
                        st.success("&#10003; Password updated successfully.")
                    except Exception as exc:
                        st.error(f"Failed to update password: {exc}")

        # ── AI Configuration ──────────────────────────────────────
        st.markdown(_section_header("&#129504;", "AI Configuration",
                                    "Gemini API key and model settings"),
                    unsafe_allow_html=True)

        # API Key input
        stored_key = st.session_state.get("custom_api_key", "")
        env_key    = os.getenv("GOOGLE_API_KEY", "")
        show_key   = stored_key or ("*" * 20 + env_key[-6:] if env_key and len(env_key) > 6 else "")

        with st.form("settings_api_form"):
            new_api_key = st.text_input(
                "Google Gemini API Key",
                value="",
                type="password",
                placeholder="AIza... (leave blank to keep current key)",
                help="Get your free key at https://aistudio.google.com/apikey",
                key="settings_api_key_input",
            )

            # Model selector — updated Sep 2026 with currently available models
            current_model = os.getenv("GEMINI_MODEL", "gemini-3.6-flash")
            model_options = [
                "gemini-3.6-flash",            # Recommended — current best model
                "gemini-3.8-flash",            # Newest available
                "gemini-3.5-flash",            # Fast, reliable
                "gemini-3.1-flash-lite",       # Lighter, good for high volume
                "gemini-flash-latest",         # Always points to latest flash
                "gemini-flash-lite-latest",    # Always points to latest flash-lite
            ]
            selected_model = st.selectbox(
                "Gemini Model",
                options=model_options,
                index=model_options.index(current_model) if current_model in model_options else 0,
                help="Flash models are faster; Pro models are more detailed but slower.",
                key="settings_model_select",
            )

            api_submitted = st.form_submit_button("Save AI Settings", use_container_width=True)

        if api_submitted:
            if new_api_key.strip():
                st.session_state["custom_api_key"] = new_api_key.strip()
                os.environ["GOOGLE_API_KEY"] = new_api_key.strip()
                st.success("&#10003; API key saved for this session.")

            if selected_model != current_model:
                os.environ["GEMINI_MODEL"] = selected_model
                st.success(f"&#10003; Model changed to **{selected_model}**")

        # Test connection button
        col_test, _ = st.columns([1, 2])
        with col_test:
            if st.button("&#128268;  Test Connection", key="settings_test_conn"):
                with st.spinner("Testing Gemini connection..."):
                    result = test_connection()
                if result["success"]:
                    st.success(f"&#10003; {result['message']}")
                else:
                    st.error(f"&#10060; {result['message']}")

    # ==============================================================
    # RIGHT — Usage Stats + Danger Zone
    # ==============================================================
    with right_col:

        # ── Token Usage Summary ───────────────────────────────────
        st.markdown(_section_header("&#128200;", "Session Usage",
                                    "Gemini API usage this session"),
                    unsafe_allow_html=True)

        usage = get_usage_summary()
        usage_html = (
            _usage_row("Total Requests",   str(usage.get("total_requests", 0)))
            + _usage_row("Input Tokens",   f'{usage.get("total_input_tokens", 0):,}')
            + _usage_row("Output Tokens",  f'{usage.get("total_output_tokens", 0):,}')
            + _usage_row("Total Tokens",   f'{usage.get("total_tokens", 0):,}')
            + _usage_row("Failed Requests", str(usage.get("failed_requests", 0)),
                         "#ef4444" if usage.get("failed_requests", 0) > 0 else "#22c55e")
            + _usage_row("Retries Used",   str(usage.get("total_retries", 0)))
            + _usage_row("Est. Cost (USD)",
                         f'${usage.get("estimated_cost_usd", 0):.6f}', "#22c55e")
        )
        st.markdown(_setting_card(usage_html), unsafe_allow_html=True)

        col_reset, _ = st.columns([1, 1])
        with col_reset:
            if st.button("&#128473;  Reset Counter", key="settings_reset_usage"):
                reset_usage()
                st.success("Usage counter reset.")
                st.rerun()

        # ── App Info ──────────────────────────────────────────────
        st.markdown(_section_header("&#8505;&#65039;", "App Information"), unsafe_allow_html=True)
        current_model_display = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
        info_html = (
            _usage_row("Version",   "1.0.0")
            + _usage_row("Framework", "Streamlit")
            + _usage_row("AI Model",  current_model_display, "#2563eb")
            + _usage_row("Database",  "SQLite")
            + _usage_row("Auth",      "bcrypt + UUID")
        )
        st.markdown(_setting_card(info_html), unsafe_allow_html=True)

        # ── Danger Zone ───────────────────────────────────────────
        st.markdown(_section_header("&#9888;&#65039;", "Danger Zone",
                                    "Irreversible actions"), unsafe_allow_html=True)

        danger_content = (
            '<div style="color:#6b7280; font-size:0.85rem; line-height:1.6;">'
            'Clearing analysis history removes all your past resume analyses '
            'from the database. Your account and uploaded resume are kept.'
            '</div>'
        )
        st.markdown(_setting_card(danger_content, border_color="#fca5a5"), unsafe_allow_html=True)

        with st.expander("&#128465;  Clear Analysis History", expanded=False):
            st.warning("This will permanently delete all your resume analysis records.")
            confirm_clear = st.checkbox("I understand this cannot be undone", key="settings_confirm_clear")
            if st.button("Delete Analysis History", key="settings_do_clear",
                         disabled=not confirm_clear):
                try:
                    from utils.database import get_connection
                    with get_connection() as conn:
                        deleted = conn.execute(
                            "DELETE FROM resume_analysis WHERE user_id = ?", (user_id,)
                        ).rowcount
                    st.session_state.pop("analysis_result", None)
                    st.session_state.pop("analysis_skills", None)
                    st.success(f"Deleted {deleted} analysis record(s).")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Failed to clear history: {exc}")

        with st.expander("&#128682;  Sign Out", expanded=False):
            st.info("This will end your current session and return you to the login page.")
            if st.button("&#128682;  Confirm Sign Out", key="settings_logout",
                         use_container_width=True):
                logout_user()
                st.rerun()
