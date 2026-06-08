"""
analysis_page.py — Beautiful Light Theme Analysis Page
========================================================
Full AI-powered resume analysis with vibrant light colors.
"""
import os
import streamlit as st

from backend.auth import is_logged_in
from backend.analysis import analyze_resume, get_analysis_history
from backend.resume_parser import extract_resume_text
from utils.database import get_user_by_id
from utils.helpers import format_date, get_score_color, get_score_label, truncate_text


# =========================================================
# Color Palette (light theme)
# =========================================================
COLORS = {
    "purple":  "#2563eb",
    "indigo":  "#3b82f6",
    "cyan":    "#0891b2",
    "teal":    "#0d9488",
    "emerald": "#059669",
    "amber":   "#d97706",
    "rose":    "#e11d48",
    "pink":    "#db2777",
}

# Card background tints
TINTS = {
    "purple": "#f0f9ff",
    "indigo": "#eff6ff",
    "cyan":   "#ecfeff",
    "teal":   "#f0fdfa",
    "emerald":"#f0fdf4",
    "amber":  "#fffbeb",
    "rose":   "#fff1f2",
}


# =========================================================
# HTML Helpers  —  Sky Blue + Teal + Emerald palette
# =========================================================

def _gradient_header(icon, title, subtitle,
                     grad="linear-gradient(135deg,#1d4ed8 0%,#0284c7 50%,#0891b2 100%)"):
    return f"""
    <div style="
        background: {grad};
        padding: 2.5rem 2rem;
        border-radius: 20px;
        margin-bottom: 2rem;
        text-align: center;
        color: white;
        box-shadow: 0 8px 32px rgba(2,132,199,0.30);
        animation: fadeInUp 0.5s ease-out;
    ">
        <div style="font-size:2.8rem; margin-bottom:0.4rem;">{icon}</div>
        <h1 style="font-size:2rem; font-weight:900; margin:0; letter-spacing:-0.03em;">{title}</h1>
        <p style="font-size:1rem; opacity:0.95; margin-top:0.5rem; font-weight:400;">{subtitle}</p>
    </div>
    """


def _score_gauge(score, color):
    angle = int(score * 3.6)
    label = get_score_label(score)
    tint_map = {
        "#22c55e": "#f0fdf4", "#f59e0b": "#fffbeb",
        "#ef4444": "#fff1f2", "#6366f1": "#eff6ff",
    }
    bg = tint_map.get(color, "#f0f9ff")
    return f"""
    <div style="display:flex; flex-direction:column; align-items:center; margin:1.2rem 0;">
        <div style="
            width:150px; height:150px; border-radius:50%;
            background: conic-gradient({color} {angle}deg, #e0f2fe {angle}deg);
            display:flex; align-items:center; justify-content:center;
            box-shadow: 0 0 0 8px #ffffff, 0 0 0 12px {color}30, 0 8px 24px rgba(0,0,0,0.08);
        ">
            <div style="
                width:116px; height:116px; border-radius:50%;
                background:{bg};
                display:flex; flex-direction:column;
                align-items:center; justify-content:center;
            ">
                <span style="font-size:2.2rem; font-weight:900; color:{color}; line-height:1;">{score}</span>
                <span style="font-size:0.72rem; color:#64748b; text-transform:uppercase;
                             letter-spacing:1px; font-weight:700; margin-top:2px;">/ 100</span>
            </div>
        </div>
        <div style="margin-top:14px; color:{color}; font-weight:800; font-size:1.1rem;">{label}</div>
    </div>
    """


def _section_header(icon, title, color="#0284c7"):
    """Section header with light blue accent bar — text always dark and readable."""
    return f"""
    <div style="
        display:flex; align-items:center; gap:12px;
        margin:2rem 0 1rem;
        padding:0.85rem 1.1rem;
        background: linear-gradient(135deg,{color}10,{color}05);
        border-radius:12px;
        border-left: 4px solid {color};
        box-shadow: 0 1px 6px {color}12;
    ">
        <span style="font-size:1.5rem;">{icon}</span>
        <h3 style="margin:0; color:#0f2748; font-size:1.1rem; font-weight:800;">{title}</h3>
    </div>
    """


def _info_card(content, accent="#0284c7", tint="#f0f9ff"):
    """Info card with light border and tinted background."""
    return f"""
    <div style="
        background:{tint};
        border:1.5px solid {accent}30;
        border-left:4px solid {accent};
        border-radius:14px;
        padding:1.3rem 1.5rem;
        margin-bottom:1rem;
        box-shadow:0 2px 10px {accent}10;
    ">{content}</div>
    """


def _skill_badge(skill, color="#0284c7"):
    """
    Skill badge: light sky-blue background, deep readable text.
    color = accent/border color; text is always a dark variant.
    """
    dark_map = {
        "#3b82f6":  "#1e40af",  # blue  → deep blue
        "#0284c7":  "#0369a1",  # sky   → deep sky
        "#0891b2":  "#155e75",  # cyan  → deep cyan
        "#0d9488":  "#134e4a",  # teal  → deep teal
        "#059669":  "#064e3b",  # emerald
        "#d97706":  "#78350f",  # amber
        "#e11d48":  "#881337",  # rose
        "#f59e0b":  "#78350f",  # yellow
    }
    bg_map = {
        "#3b82f6":  "#dbeafe",
        "#0284c7":  "#e0f2fe",
        "#0891b2":  "#cffafe",
        "#0d9488":  "#ccfbf1",
        "#059669":  "#d1fae5",
        "#d97706":  "#fef3c7",
        "#e11d48":  "#ffe4e6",
        "#f59e0b":  "#fef3c7",
    }
    txt = dark_map.get(color, "#0c4a6e")
    bg  = bg_map.get(color, "#e0f2fe")
    return (
        f'<span style="'
        f'display:inline-block; '
        f'background:{bg}; '
        f'color:{txt}; '
        f'border:1.5px solid {color}60; '
        f'padding:5px 15px; '
        f'border-radius:20px; '
        f'font-size:0.85rem; font-weight:700; '
        f'margin:3px 4px; '
        f'box-shadow:0 1px 3px {color}20;">'
        f'{skill}</span>'
    )


def _bullet_item(icon, text, color="#0284c7"):
    bg_map = {
        "#22c55e":  "#dcfce7", "#059669":  "#d1fae5",
        "#f59e0b":  "#fef3c7", "#d97706":  "#fef3c7",
        "#e11d48":  "#ffe4e6", "#0284c7":  "#e0f2fe",
        "#3b82f6":  "#dbeafe", "#0891b2":  "#cffafe",
    }
    dark_map = {
        "#22c55e":  "#14532d", "#059669":  "#064e3b",
        "#f59e0b":  "#78350f", "#d97706":  "#78350f",
        "#e11d48":  "#881337", "#0284c7":  "#0369a1",
        "#3b82f6":  "#1e40af", "#0891b2":  "#155e75",
    }
    bg   = bg_map.get(color, "#e0f2fe")
    icon_color = dark_map.get(color, color)
    return f"""
    <div style="display:flex; align-items:flex-start; gap:12px;
                padding:0.8rem 0.5rem; border-bottom:1px solid #f1f5f9;">
        <span style="
            min-width:32px; height:32px; border-radius:8px;
            background:{bg}; color:{icon_color};
            display:flex; align-items:center; justify-content:center;
            font-size:0.95rem; font-weight:800;
            border:1.5px solid {color}40;
        ">{icon}</span>
        <span style="color:#1e3a5f; font-size:0.93rem; line-height:1.65;
                     font-weight:500; padding-top:4px;">{text}</span>
    </div>
    """


# =========================================================
# Tab Renderers
# =========================================================

def _render_overview_tab(data):
    score = data.get("overall_score", 0)
    color = get_score_color(score)

    col_gauge, col_info = st.columns([1, 2])

    with col_gauge:
        st.markdown(_score_gauge(score, color), unsafe_allow_html=True)

    with col_info:
        st.markdown(_section_header("📄", "Score Explanation", "#3b82f6"), unsafe_allow_html=True)
        st.markdown(
            _info_card(
                f'<p style="color:#374151; margin:0; font-size:0.96rem; line-height:1.75; font-weight:500;">'
                f'{data.get("score_explanation", "N/A")}</p>',
                "#3b82f6", "#eff6ff"
            ),
            unsafe_allow_html=True,
        )

        meta_items = [
            ("🎓", "Experience Level", data.get("experience_level", "N/A"), "#1d4ed8", "#eff6ff"),
            ("🌍", "Industry",         data.get("industry", "N/A"),         "#0891b2", "#ecfeff"),
        ]
        meta_cols = st.columns(2)
        for col, (icon, label, value, c, tint) in zip(meta_cols, meta_items):
            col.markdown(f"""
            <div style="
                background:{tint}; border:1.5px solid {c}30;
                border-top:4px solid {c};
                border-radius:14px; padding:1.2rem; text-align:center;
                box-shadow: 0 2px 12px {c}15;
            ">
                <div style="font-size:1.6rem; margin-bottom:6px;">{icon}</div>
                <div style="color:#6b7280; font-size:0.72rem; text-transform:uppercase;
                            letter-spacing:0.8px; margin-bottom:6px; font-weight:700;">{label}</div>
                <div style="color:{c}; font-size:1.05rem; font-weight:800;">{value}</div>
            </div>
            """, unsafe_allow_html=True)

    st.markdown(_section_header("👤", "Professional Summary", "#2563eb"), unsafe_allow_html=True)
    summary = data.get("professional_summary", "")
    if summary:
        st.markdown(
            _info_card(
                f'<p style="color:#1f2937; margin:0; line-height:1.85; font-size:0.97rem; font-weight:500;">{summary}</p>',
                "#2563eb", "#f0f9ff"
            ),
            unsafe_allow_html=True,
        )
    else:
        st.info("No professional summary generated.")


def _render_skills_tab(data):
    identified  = data.get("identified_skills",  [])
    recommended = data.get("recommended_skills", [])

    st.markdown(_section_header("⚡", f"Identified Skills  ({len(identified)})", "#1e3a8a"), unsafe_allow_html=True)
    if identified:
        badges = " ".join(_skill_badge(s, "#3b82f6") for s in identified)
        st.markdown(
            _info_card(f'<div style="line-height:2.6;">{badges}</div>', "#3b82f6", "#f0f0ff"),
            unsafe_allow_html=True,
        )
    else:
        st.info("No skills identified.")

    st.markdown(_section_header("🎯", f"Recommended Skills to Learn  ({len(recommended)})", "#92400e"), unsafe_allow_html=True)
    if recommended:
        badges = " ".join(_skill_badge(s, "#d97706") for s in recommended)
        st.markdown(
            _info_card(f'<div style="line-height:2.6;">{badges}</div>', "#d97706", "#fffbeb"),
            unsafe_allow_html=True,
        )
    else:
        st.info("No skill recommendations generated.")


def _render_strengths_tab(data):
    strengths  = data.get("strengths",  [])
    weaknesses = data.get("weaknesses", [])

    s_col, w_col = st.columns(2)

    with s_col:
        st.markdown(_section_header("🏆", "Strengths", "#059669"), unsafe_allow_html=True)
        if strengths:
            bullets = "".join(_bullet_item("✓", s, "#059669") for s in strengths)
            st.markdown(_info_card(bullets, "#059669", "#f0fdf4"), unsafe_allow_html=True)
        else:
            st.info("No strengths identified.")

    with w_col:
        st.markdown(_section_header("💡", "Areas to Improve", "#d97706"), unsafe_allow_html=True)
        if weaknesses:
            bullets = "".join(_bullet_item("▲", w, "#d97706") for w in weaknesses)
            st.markdown(_info_card(bullets, "#d97706", "#fffbeb"), unsafe_allow_html=True)
        else:
            st.info("No weaknesses identified.")


def _render_career_tab(data):
    suggestions = data.get("career_suggestions", [])
    tips        = data.get("improvement_tips",   [])

    st.markdown(_section_header("💼", "Recommended Job Titles", "#0891b2"), unsafe_allow_html=True)
    if suggestions:
        badges = " ".join(_skill_badge(s, "#0891b2") for s in suggestions)
        st.markdown(_info_card(f'<div style="line-height:2.4;">{badges}</div>', "#0891b2", "#ecfeff"), unsafe_allow_html=True)
    else:
        st.info("No career suggestions generated.")

    st.markdown(_section_header("📝", "Actionable Improvement Tips", "#2563eb"), unsafe_allow_html=True)
    if tips:
        bullets = "".join(_bullet_item(str(i + 1), t, "#2563eb") for i, t in enumerate(tips))
        st.markdown(_info_card(bullets, "#2563eb", "#f0f9ff"), unsafe_allow_html=True)
    else:
        st.info("No improvement tips generated.")

    st.divider()
    col_l, col_c, col_r = st.columns([1, 2, 1])
    with col_c:
        if st.button("💼  Find Matching Jobs →", use_container_width=True, key="analysis_go_jobs"):
            st.session_state.current_page = "recommendations"
            st.rerun()


# =========================================================
# Analysis History
# =========================================================

def _render_history(user_id):
    history = get_analysis_history(user_id, limit=10)

    if not history:
        st.markdown("""
        <div style="
            background:#f0f9ff; border:1.5px dashed #93c5fd;
            border-radius:14px; padding:2rem; text-align:center;
        ">
            <div style="font-size:2.5rem; margin-bottom:0.5rem;">📋</div>
            <p style="color:#6b7280; margin:0; font-weight:500;">
                No previous analyses found. Run your first analysis above!
            </p>
        </div>
        """, unsafe_allow_html=True)
        return

    st.markdown(f"""
    <h3 style="color:#1e3a5f; font-size:1.1rem; font-weight:800; margin-bottom:1rem;">
        📅 Analysis History ({len(history)} records)
    </h3>
    """, unsafe_allow_html=True)

    score_colors = {"green": "#059669", "yellow": "#d97706", "red": "#e11d48", "blue": "#3b82f6"}

    for i, record in enumerate(history):
        score = record.get("resume_score", 0)
        ts    = format_date(record.get("analysis_timestamp", ""))
        color = get_score_color(score)
        label = get_score_label(score)

        with st.expander(f"📊  Score: {score:.0f}%  ·  {label}  ·  {ts}", expanded=(i == 0)):
            col1, col2 = st.columns(2)
            with col1:
                st.markdown(f"**Score:** `{score:.0f}%`")
                st.markdown(f"**Rating:** `{label}`")
                st.markdown(f"**Date:** {ts}")

            with col2:
                exp   = record.get("experience_level", "N/A")
                ind   = record.get("industry", "N/A")
                skills = record.get("identified_skills", [])
                if isinstance(skills, str):
                    import json
                    try: skills = json.loads(skills)
                    except: skills = []
                st.markdown(f"**Experience:** `{exp}`")
                st.markdown(f"**Industry:** `{ind}`")
                if skills:
                    st.markdown("**Top Skills:** " + "  ".join(f"`{s}`" for s in skills[:5]))

            strengths  = record.get("strengths",  [])
            weaknesses = record.get("weaknesses", [])
            if isinstance(strengths, str):
                import json
                try: strengths = json.loads(strengths)
                except: strengths = []
            if isinstance(weaknesses, str):
                import json
                try: weaknesses = json.loads(weaknesses)
                except: weaknesses = []

            if strengths or weaknesses:
                st.divider()
                sc, wc = st.columns(2)
                with sc:
                    st.markdown("**✅ Strengths:**")
                    for s in strengths[:3]:
                        st.markdown(f"- {s}")
                with wc:
                    st.markdown("**💡 Areas to Improve:**")
                    for w in weaknesses[:3]:
                        st.markdown(f"- {w}")


# =========================================================
# Error Display
# =========================================================

def _show_error(result):
    """Show quota-aware, beautiful error messages."""
    msg        = result.get("message", "")
    error_type = result.get("error_type", "unknown")

    if error_type == "quota" or msg.startswith("QUOTA_"):

        if msg.startswith("QUOTA_DAILY"):
            st.markdown("""
            <div style="
                background: linear-gradient(135deg,#fff1f2,#ffe4e6);
                border: 1.5px solid #fca5a5;
                border-left: 5px solid #e11d48;
                border-radius: 16px; padding: 1.8rem; margin-top: 0.5rem;
            ">
                <div style="font-size:2.5rem; margin-bottom:0.8rem;">🚫</div>
                <h3 style="color:#9f1239; margin:0 0 0.5rem; font-size:1.1rem; font-weight:800;">
                    Daily API Quota Exhausted
                </h3>
                <p style="color:#6b7280; margin:0 0 1rem; font-size:0.92rem; line-height:1.7;">
                    Your free Gemini API key has used up its daily request limit.
                    Resets at <strong style="color:#374151;">midnight Pacific Time (PT)</strong>.
                </p>
                <div style="background:#ffffff; border-radius:12px; padding:1rem 1.2rem; border:1px solid #fecdd3;">
                    <div style="color:#e11d48; font-weight:800; font-size:0.88rem; margin-bottom:0.5rem;">
                        💡 3 ways to fix this:
                    </div>
                    <ol style="color:#374151; margin:0; padding-left:1.2rem; font-size:0.87rem; line-height:2.2;">
                        <li><strong>Wait until tomorrow</strong> — quota resets at midnight PT</li>
                        <li><strong>Get a second free key</strong> — new Google account →
                            <a href="https://aistudio.google.com/apikey" target="_blank"
                               style="color:#1d4ed8;">aistudio.google.com/apikey</a></li>
                        <li><strong>Upgrade</strong> — paid tier at
                            <a href="https://ai.google.dev/pricing" target="_blank"
                               style="color:#1d4ed8;">ai.google.dev/pricing</a></li>
                    </ol>
                </div>
            </div>
            """, unsafe_allow_html=True)
        else:
            import re as _re
            match = _re.search(r"QUOTA_MINUTE:(\d+):", msg)
            wait_secs = int(match.group(1)) if match else 60

            st.markdown(f"""
            <div style="
                background: linear-gradient(135deg,#fffbeb,#fef3c7);
                border: 1.5px solid #fcd34d;
                border-left: 5px solid #d97706;
                border-radius: 16px; padding: 1.8rem; margin-top: 0.5rem;
            ">
                <div style="font-size:2.5rem; margin-bottom:0.8rem;">⏳</div>
                <h3 style="color:#92400e; margin:0 0 0.5rem; font-size:1.1rem; font-weight:800;">
                    Rate Limit Hit — Wait {wait_secs}s
                </h3>
                <p style="color:#6b7280; margin:0; font-size:0.92rem; line-height:1.7;">
                    Free tier allows ~15 requests/minute. Wait <strong style="color:#374151;">{wait_secs} seconds</strong>
                    then click <em>Run AI Analysis</em> again.
                </p>
            </div>
            """, unsafe_allow_html=True)

            import time as _t
            ph = st.empty()
            for i in range(wait_secs, 0, -1):
                ph.info(f"⏱️ Retrying in **{i}s**...")
                _t.sleep(1)
            ph.success("✅ Ready! Click **Run AI Analysis** above.")
            if st.button("🔄 Retry Now", key="quota_retry_btn"):
                st.rerun()

    elif error_type == "auth" or "api key" in msg.lower():
        st.markdown("""
        <div style="background:#fff1f2; border:1.5px solid #fca5a5; border-left:5px solid #e11d48;
                    border-radius:14px; padding:1.5rem; margin-top:0.5rem;">
            <h4 style="color:#9f1239; margin:0 0 0.5rem;">🔑 Invalid API Key</h4>
            <ol style="color:#374151; margin:0; font-size:0.9rem; line-height:2.2;">
                <li>Get your free key at <a href="https://aistudio.google.com/apikey"
                    target="_blank" style="color:#1d4ed8;">aistudio.google.com/apikey</a></li>
                <li>Open <code style="background:#ffffff;color:#1d4ed8;padding:2px 5px;border-radius:4px;">.env</code></li>
                <li>Set <code style="background:#ffffff;color:#1d4ed8;padding:2px 5px;border-radius:4px;">GOOGLE_API_KEY=your_key</code></li>
                <li>Restart: <code style="background:#ffffff;color:#1d4ed8;padding:2px 5px;border-radius:4px;">streamlit run app.py</code></li>
            </ol>
        </div>
        """, unsafe_allow_html=True)

    elif error_type == "timeout":
        st.warning("⏱️ **Request timed out.** Your connection may be slow. Please try again.")
        if st.button("🔄 Retry", key="timeout_retry_btn"):
            st.rerun()
    else:
        st.markdown(f"""
        <div style="background:#fff1f2; border:1.5px solid #fca5a5; border-left:5px solid #e11d48;
                    border-radius:14px; padding:1.5rem;">
            <h4 style="color:#9f1239; margin:0 0 0.3rem;">❌ Analysis Failed</h4>
            <p style="color:#374151; margin:0; font-size:0.9rem;">{msg}</p>
        </div>
        """, unsafe_allow_html=True)


# =========================================================
# Main Page
# =========================================================

def show():
    if not is_logged_in():
        st.warning("Please log in to access resume analysis.")
        st.session_state.current_page = "login"
        st.rerun()
        return

    user_id = st.session_state.get("user_id")

    # ── Header ────────────────────────────────────────────
    st.markdown(_gradient_header(
        "🧠", "Resume Analysis",
        "AI-powered analysis using Google Gemini",
        "linear-gradient(135deg,#2563eb 0%,#06b6d4 50%,#0891b2 100%)"
    ), unsafe_allow_html=True)

    # ── Resume Status ──────────────────────────────────────
    user_data    = get_user_by_id(user_id) or {}
    resume_path  = user_data.get("resume_path", "")
    session_text = st.session_state.get("extracted_text", "")

    has_file = bool(resume_path and os.path.exists(str(resume_path)))
    has_text = bool(session_text and session_text.strip())

    if not has_file and not has_text:
        st.markdown("""
        <div style="
            background: linear-gradient(135deg,#f0f9ff,#eff6ff);
            border: 1.5px dashed #93c5fd;
            border-radius: 18px; padding: 3rem; text-align: center;
        ">
            <div style="font-size:4rem; margin-bottom:1rem;">📄</div>
            <h3 style="color:#1e3a5f; margin:0 0 0.5rem; font-weight:800;">No Resume Found</h3>
            <p style="color:#6b7280; margin:0;">Please upload your resume first to run analysis.</p>
        </div>
        """, unsafe_allow_html=True)
        st.markdown("<div style='height:0.5rem;'></div>", unsafe_allow_html=True)
        col_l, col_c, col_r = st.columns([1, 1, 1])
        with col_c:
            if st.button("📤  Upload Resume →", use_container_width=True, key="analysis_go_upload"):
                st.session_state.current_page = "upload"
                st.rerun()
        return

    # ── Resume status chip ─────────────────────────────────
    if has_file:
        filename = os.path.basename(str(resume_path))
        st.markdown(f"""
        <div style="
            background: linear-gradient(135deg,#f0fdf4,#ecfdf5);
            border: 1.5px solid #6ee7b7;
            border-radius: 12px; padding: 0.9rem 1.3rem;
            margin-bottom: 1.2rem;
            display:flex; align-items:center; gap:12px;
        ">
            <span style="font-size:1.8rem;">📄</span>
            <div>
                <div style="color:#065f46; font-weight:800; font-size:0.95rem;">✓ Resume Ready</div>
                <div style="color:#6b7280; font-size:0.82rem;">{filename}</div>
            </div>
        </div>
        """, unsafe_allow_html=True)

    col_btn1, col_btn2, col_btn3 = st.columns([1, 2, 1])
    with col_btn2:
        analyze_btn = st.button("🧠  Run AI Analysis", use_container_width=True, key="run_analysis_btn")

    if analyze_btn:
        if not has_text and has_file:
            with st.spinner("Extracting text from resume..."):
                try:
                    with open(resume_path, "rb") as f:
                        file_bytes = f.read()

                    class _FileLike:
                        def __init__(self, b, name):
                            self._b = b; self.name = name
                        def getvalue(self): return self._b
                        def read(self):    return self._b
                        def seek(self, _): pass

                    ext       = os.path.splitext(resume_path)[1].lower()
                    fake_file = _FileLike(file_bytes, f"resume{ext}")
                    text, _   = extract_resume_text(fake_file)
                    st.session_state["extracted_text"] = text
                    session_text = text
                except Exception as e:
                    st.error(f"Failed to read resume file: {e}")
                    return

        if not session_text or not session_text.strip():
            st.error("Could not extract text. Your resume may be image-based. Please upload a text-based PDF or DOCX.")
            return

        progress = st.progress(0, text="Initializing AI...")
        progress.progress(20, text="Sending resume to Gemini...")

        result = analyze_resume(session_text, user_id)
        progress.progress(80, text="Processing results...")

        if not result["success"]:
            progress.empty()
            _show_error(result)
            return

        progress.progress(100, text="Analysis complete!")
        progress.empty()

        st.session_state["analysis_result"] = result["data"]
        st.session_state["analysis_skills"]  = result["data"].get("identified_skills", [])

        st.markdown("""
        <div style="
            background: linear-gradient(135deg,#f0fdf4,#ecfdf5);
            border: 1.5px solid #6ee7b7; border-left:4px solid #059669;
            border-radius: 12px; padding: 1rem 1.3rem; margin: 0.5rem 0;
        ">
            <span style="color:#065f46; font-weight:700; font-size:1rem;">
                ✅ Analysis complete! Scroll down to see your results.
            </span>
        </div>
        """, unsafe_allow_html=True)

    # ── Display Results ────────────────────────────────────
    analysis_data = st.session_state.get("analysis_result")

    if analysis_data:
        st.divider()
        st.markdown("""
        <h2 style="color:#1e3a5f; font-size:1.4rem; font-weight:900; margin-bottom:1rem;">
            📊 Analysis Results
        </h2>
        """, unsafe_allow_html=True)

        tab1, tab2, tab3, tab4 = st.tabs([
            "📋 Overview", "⚡ Skills", "🏆 Strengths & Weaknesses", "💼 Career Tips"
        ])
        with tab1: _render_overview_tab(analysis_data)
        with tab2: _render_skills_tab(analysis_data)
        with tab3: _render_strengths_tab(analysis_data)
        with tab4: _render_career_tab(analysis_data)

    # ── History ────────────────────────────────────────────
    st.divider()
    st.markdown("""
    <h2 style="color:#1e3a5f; font-size:1.4rem; font-weight:900; margin-bottom:1rem;">
        📅 Analysis History
    </h2>
    """, unsafe_allow_html=True)
    _render_history(user_id)
