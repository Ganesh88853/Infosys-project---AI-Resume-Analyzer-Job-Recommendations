"""
login.py — Beautiful Light Theme Login Page
"""
import streamlit as st
from backend.auth import authenticate_user, login_user, is_logged_in
from utils.validators import validate_email


def show():
    if is_logged_in():
        st.session_state.current_page = "dashboard"
        st.rerun()
        return

    # ── Hero Banner ──────────────────────────────────────────────
    st.markdown("""
    <div style="
        background: linear-gradient(135deg, #2563eb 0%, #06b6d4 50%, #0891b2 100%);
        padding: 2.8rem 2rem;
        border-radius: 20px;
        margin-bottom: 2rem;
        text-align: center;
        color: white;
        box-shadow: 0 8px 32px rgba(29,78,216,0.45);
        animation: fadeInUp 0.5s ease-out;
    ">
        <div style="font-size:3rem; margin-bottom:0.5rem;">🤖</div>
        <h1 style="font-size:2.2rem; font-weight:900; margin:0; letter-spacing:-0.03em;">
            Welcome Back
        </h1>
        <p style="font-size:1.05rem; opacity:0.92; margin-top:0.6rem; font-weight:400;">
            Sign in to your AI Resume Analyzer account
        </p>
    </div>
    """, unsafe_allow_html=True)

    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        # ── Card ─────────────────────────────────────────────────
        st.markdown("""
        <div style="
            background: #ffffff;
            border: 1.5px solid #bae6fd;
            border-radius: 18px;
            padding: 2rem 2rem 1.2rem;
            box-shadow: 0 4px 30px rgba(79,70,229,0.12);
            margin-bottom: 1.2rem;
        ">
            <div style="display:flex; align-items:center; gap:10px; margin-bottom:0.3rem;">
                <span style="font-size:1.5rem;">🔑</span>
                <h2 style="margin:0; font-size:1.35rem; color:#1e3a5f; font-weight:800;">Sign In</h2>
            </div>
            <p style="color:#6b7280; font-size:0.88rem; margin:0 0 0.5rem;">
                Enter your credentials to continue
            </p>
        </div>
        """, unsafe_allow_html=True)

        with st.form("login_form", clear_on_submit=False):
            email = st.text_input("📧 Email Address", placeholder="you@example.com", key="login_email")
            password = st.text_input("🔒 Password", type="password", placeholder="Enter your password", key="login_password")
            st.markdown("<div style='height:6px'></div>", unsafe_allow_html=True)
            submitted = st.form_submit_button("Sign In →", use_container_width=True)

        if email:
            ok, msg = validate_email(email)
            if not ok:
                st.markdown(
                    f'<div style="color:#e11d48; font-size:0.85rem; margin:4px 0 8px; '
                    f'background:#fff1f2; padding:8px 12px; border-radius:8px; '
                    f'border-left:3px solid #e11d48;">⚠️ {msg}</div>',
                    unsafe_allow_html=True,
                )

        if submitted:
            if not email or not email.strip():
                st.error("Please enter your email address.")
                return
            if not password:
                st.error("Please enter your password.")
                return

            with st.spinner("Signing in..."):
                result = authenticate_user(email, password)

            if result["success"]:
                login_user(result["user"])
                st.markdown(f"""
                <div style="
                    background: linear-gradient(135deg, #059669, #10b981);
                    color: white; padding: 1.2rem 1.5rem;
                    border-radius: 14px; margin: 1rem 0; text-align: center;
                    box-shadow: 0 4px 16px rgba(5,150,105,0.3);
                ">
                    <div style="font-size:1.8rem; margin-bottom:0.3rem;">🎉</div>
                    <div style="font-size:1.1rem; font-weight:700;">{result['message']}</div>
                </div>
                """, unsafe_allow_html=True)
                st.rerun()
            else:
                st.error(result["message"])

        # ── Register link ─────────────────────────────────────────
        st.markdown("""
        <div style="text-align:center; color:#6b7280; font-size:0.92rem; margin:1rem 0 0.5rem;">
            Don't have an account?
        </div>
        """, unsafe_allow_html=True)

        if st.button("✨ Create Account →", key="go_register", use_container_width=True):
            st.session_state.current_page = "register"
            st.rerun()
