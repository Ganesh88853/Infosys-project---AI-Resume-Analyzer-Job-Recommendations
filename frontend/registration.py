"""
registration.py — User Registration Page
==========================================
Renders a premium registration form with real-time field validation,
helpful inline error messages, and password strength feedback.

Features:
    - Full Name (letters & spaces only)
    - Email (regex validation)
    - Password (8+ chars, uppercase, lowercase, digit, special char)
    - Confirm Password (must match)
    - Real-time validation indicators outside the form
    - Streamlit form with session_state persistence
    - Modern gradient UI with animated banner
    - Seamless navigation to Login page
"""

import streamlit as st
import re

from backend.auth import register_user
from utils.validators import (
    validate_full_name,
    validate_email,
    validate_password,
    validate_password_match,
)


# ===========================================================================
# Password Strength Meter
# ===========================================================================

def _password_strength(password: str) -> tuple[int, str, str]:
    """
    Calculate password strength as a score, label, and colour.

    Returns:
        (score 0-5, label, hex_colour)
    """
    if not password:
        return 0, "", "#e0f2fe"

    score = 0
    if len(password) >= 8:
        score += 1
    if re.search(r"[A-Z]", password):
        score += 1
    if re.search(r"[a-z]", password):
        score += 1
    if re.search(r"\d", password):
        score += 1
    if re.search(r"[!@#$%^&*()_+\-=\[\]{}|;:'\",.<>?/~`]", password):
        score += 1

    labels = {0: "", 1: "Very Weak", 2: "Weak", 3: "Fair", 4: "Strong", 5: "Excellent"}
    colours = {0: "#e0f2fe", 1: "#ef4444", 2: "#f97316", 3: "#f59e0b", 4: "#22c55e", 5: "#06b6d4"}

    return score, labels[score], colours[score]


def _render_strength_bar(password: str) -> None:
    """Render a visual password strength meter below the password field."""
    score, label, colour = _password_strength(password)

    if not password:
        return

    # Build 5-segment progress bar
    segments = ""
    for i in range(5):
        bg = colour if i < score else "#dbeafe"
        segments += (
            f'<div style="flex:1; height:6px; border-radius:3px;'
            f'background:{bg}; transition:background 0.3s ease;"></div>'
        )

    st.markdown(f"""
    <div style="margin: -8px 0 12px 0;">
        <div style="display:flex; gap:4px; margin-bottom:4px;">
            {segments}
        </div>
        <span style="font-size:0.78rem; color:{colour}; font-weight:600;">
            {label}
        </span>
    </div>
    """, unsafe_allow_html=True)


# ===========================================================================
# Validation Checklist
# ===========================================================================

def _render_password_checklist(password: str) -> None:
    """Render a live checklist showing which password requirements are met."""
    if not password:
        return

    checks = [
        (len(password) >= 8, "At least 8 characters"),
        (bool(re.search(r"[A-Z]", password)), "One uppercase letter"),
        (bool(re.search(r"[a-z]", password)), "One lowercase letter"),
        (bool(re.search(r"\d", password)), "One digit (0-9)"),
        (bool(re.search(r"[!@#$%^&*()_+\-=\[\]{}|;:'\",.<>?/~`]", password)), "One special character"),
    ]

    items_html = ""
    for passed, text in checks:
        icon = "&#10003;" if passed else "&#10007;"
        color = "#22c55e" if passed else "#ef4444"
        items_html += (
            f'<div style="display:flex; align-items:center; gap:8px; margin:3px 0;'
            f'color:{color}; font-size:0.82rem;">'
            f'<span style="font-weight:700; font-size:0.9rem;">{icon}</span>'
            f'<span>{text}</span></div>'
        )

    st.markdown(f"""
    <div style="
        background: #f0f9ff;
        border: 1.5px solid #bae6fd;
        border-radius: 10px;
        padding: 12px 16px;
        margin: -4px 0 14px 0;
    ">
        <div style="font-size:0.78rem; color: #6b7280; margin-bottom:6px;
                    font-weight:600; text-transform:uppercase; letter-spacing:0.5px;">
            Password Requirements
        </div>
        {items_html}
    </div>
    """, unsafe_allow_html=True)


# ===========================================================================
# Main Page
# ===========================================================================

def show():
    """Render the registration page."""

    # ── Animated Header Banner ────────────────────────────────────
    st.markdown("""
    <div style="
        background: linear-gradient(135deg, #0284c7 0%, #0891b2 50%, #06b6d4 100%);
        padding: 2.2rem 1.5rem;
        border-radius: 14px;
        margin-bottom: 2rem;
        text-align: center;
        color: white;
        animation: fadeInUp 0.5s ease-out;
    ">
        <h1 style="font-size:2rem; font-weight:800; margin:0; letter-spacing:-0.02em;">
            &#128221; Create Your Account
        </h1>
        <p style="font-size:1.05rem; opacity:0.9; margin-top:0.4rem;">
            Join AI Resume Analyzer and supercharge your career
        </p>
    </div>
    """, unsafe_allow_html=True)

    # ── Centered Form Card ────────────────────────────────────────
    col_left, col_center, col_right = st.columns([1, 2, 1])

    with col_center:

        # Card container
        st.markdown("""
        <div style="
            background: #ffffff;
            border: 1.5px solid #bae6fd;
            border-radius: 14px;
            padding: 2rem 1.8rem 1.5rem;
            box-shadow: 0 4px 20px rgba(37,99,235,0.10);
            margin-bottom: 1.5rem;
        ">
            <h2 style="margin:0 0 0.2rem; font-size:1.4rem; color: #0f2748; font-weight:700;">
                &#128100; Register
            </h2>
            <p style="color: #6b7280; font-size:0.88rem; margin:0 0 1rem;">
                Fill in all fields to create your account
            </p>
        </div>
        """, unsafe_allow_html=True)

        # ── Form Fields ──────────────────────────────────────────
        with st.form("registration_form", clear_on_submit=False):

            # Full Name
            full_name = st.text_input(
                "Full Name *",
                placeholder="e.g. John Doe",
                help="Letters and spaces only. Min 2 characters.",
                key="reg_full_name",
            )

            # Email
            email = st.text_input(
                "Email Address *",
                placeholder="you@example.com",
                help="We'll use this for login.",
                key="reg_email",
            )

            # Password
            password = st.text_input(
                "Password *",
                type="password",
                placeholder="Min 8 chars, upper, lower, digit, symbol",
                key="reg_password",
            )

            # Confirm Password
            confirm_password = st.text_input(
                "Confirm Password *",
                type="password",
                placeholder="Re-enter your password",
                key="reg_confirm_password",
            )

            st.markdown("<div style='height: 4px'></div>", unsafe_allow_html=True)

            # Submit Button
            submitted = st.form_submit_button(
                "Create Account",
                use_container_width=True,
            )

        # ── Real-time Validation Feedback (outside form) ─────────
        # Streamlit re-runs the script on every widget change,
        # so these render live as the user types.

        has_input = any([full_name, email, password, confirm_password])

        if has_input:
            # Password strength meter
            if password:
                _render_strength_bar(password)
                _render_password_checklist(password)

            # Inline validation messages for non-empty fields
            validation_messages = []

            if full_name:
                ok, msg = validate_full_name(full_name)
                if not ok:
                    validation_messages.append(("error", msg))

            if email:
                ok, msg = validate_email(email)
                if not ok:
                    validation_messages.append(("error", msg))

            if confirm_password and password:
                ok, msg = validate_password_match(password, confirm_password)
                if not ok:
                    validation_messages.append(("error", msg))
                elif confirm_password:
                    validation_messages.append(("success", "Passwords match!"))

            # Render validation messages
            for msg_type, msg_text in validation_messages:
                if msg_type == "error":
                    st.markdown(
                        f'<div style="color:#ef4444; font-size:0.85rem; '
                        f'margin: 2px 0 8px; display:flex; align-items:center; gap:6px;">'
                        f'<span style="font-size:1rem;">&#9888;</span> {msg_text}</div>',
                        unsafe_allow_html=True,
                    )
                else:
                    st.markdown(
                        f'<div style="color:#22c55e; font-size:0.85rem; '
                        f'margin: 2px 0 8px; display:flex; align-items:center; gap:6px;">'
                        f'<span style="font-size:1rem;">&#10003;</span> {msg_text}</div>',
                        unsafe_allow_html=True,
                    )

        # ── Handle Form Submission ───────────────────────────────
        if submitted:
            # Call the backend registration function
            result = register_user(full_name, email, password, confirm_password)

            if result["success"]:
                # Show success banner
                st.markdown(f"""
                <div style="
                    background: linear-gradient(135deg, #059669 0%, #10b981 100%);
                    color: white;
                    padding: 1.2rem 1.5rem;
                    border-radius: 12px;
                    margin: 1rem 0;
                    text-align: center;
                    animation: fadeInUp 0.4s ease-out;
                ">
                    <div style="font-size:2rem; margin-bottom:0.3rem;">&#127881;</div>
                    <div style="font-size:1.1rem; font-weight:700;">
                        {result['message']}
                    </div>
                    <div style="font-size:0.88rem; opacity:0.9; margin-top:0.3rem;">
                        Click below to sign in with your new account.
                    </div>
                </div>
                """, unsafe_allow_html=True)

                # Auto-navigate button
                if st.button("Go to Login  -->", key="post_register_login", use_container_width=True):
                    st.session_state.current_page = "login"
                    st.rerun()

            else:
                # Show error messages
                for err in result.get("errors", []):
                    st.error(err)

        # ── Login Link ───────────────────────────────────────────
        st.markdown("---")

        st.markdown("""
        <div style="text-align:center; color: #6b7280; font-size:0.92rem; margin-bottom:0.5rem;">
            Already have an account?
        </div>
        """, unsafe_allow_html=True)

        if st.button("Sign In  -->", key="go_to_login", use_container_width=True):
            st.session_state.current_page = "login"
            st.rerun()
