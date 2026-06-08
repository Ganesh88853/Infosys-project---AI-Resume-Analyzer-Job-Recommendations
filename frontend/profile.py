"""
profile.py — User Profile Page
=================================
File: frontend/profile.py

Allows the authenticated user to:
    - View their profile summary (name, email, member since, avatar)
    - See resume analysis statistics at a glance
    - View and manage their uploaded resume
    - Browse their full analysis history with expandable cards
    - Navigate to upload / analysis / recommendations
"""

import os
import html as _html
import streamlit as st

from backend.auth import is_logged_in
from utils.database import (
    get_user_by_id,
    get_user_stats,
    get_resume_analysis,
)
from utils.helpers import format_date, get_score_color, get_score_label, format_file_size


# ===========================================================================
# HTML Helpers — all styles on single lines to prevent Streamlit rendering bugs
# ===========================================================================

def _avatar(initials: str, size: int = 72) -> str:
    fs = size // 3
    return (
        f'<div style="width:{size}px; height:{size}px; border-radius:20px; '
        f'background:linear-gradient(135deg,#60a5fa 0%,#3b82f6 100%); '
        f'display:flex; align-items:center; justify-content:center; '
        f'font-size:{fs}px; font-weight:800; color:white; '
        f'box-shadow:0 4px 20px rgba(37,99,235,0.4); flex-shrink:0;">'
        f'{_html.escape(initials)}</div>'
    )


def _info_row(label: str, value: str, color: str = "#0f2748") -> str:
    return (
        f'<div style="display:flex; justify-content:space-between; align-items:center; '
        f'padding:0.6rem 0; border-bottom:1px solid #e2e8f0;">'
        f'<span style="color:#6b7280; font-size:0.82rem; font-weight:500; '
        f'text-transform:uppercase; letter-spacing:0.4px;">{_html.escape(label)}</span>'
        f'<span style="color:{color}; font-size:0.9rem; font-weight:600;">{_html.escape(str(value))}</span>'
        f'</div>'
    )


def _stat_pill(icon: str, value: str, label: str, color: str) -> str:
    return (
        f'<div style="background:#ffffff; border:1.5px solid #bae6fd; border-radius:14px; '
        f'padding:1.2rem 1rem; text-align:center;">'
        f'<div style="font-size:1.4rem; margin-bottom:4px;">{icon}</div>'
        f'<div style="font-size:1.5rem; font-weight:800; color:{color}; line-height:1.1;">{_html.escape(str(value))}</div>'
        f'<div style="font-size:0.72rem; color:#6b7280; text-transform:uppercase; '
        f'letter-spacing:0.5px; margin-top:4px;">{_html.escape(label)}</div>'
        f'</div>'
    )


def _skill_badge(skill: str) -> str:
    return (
        f'<span style="display:inline-block; background:#dbeafe; color:#2563eb; '
        f'border:1px solid #93c5fd; padding:4px 12px; border-radius:20px; '
        f'font-size:0.78rem; font-weight:500; margin:3px 3px;">'
        f'{_html.escape(skill)}</span>'
    )


# ===========================================================================
# Main Page
# ===========================================================================

def show():
    """Render the User Profile page."""

    # ── Auth guard ────────────────────────────────────────────────
    if not is_logged_in():
        st.warning("Please log in to view your profile.")
        st.session_state.current_page = "login"
        st.rerun()
        return

    user_id  = st.session_state.get("user_id")
    username = st.session_state.get("username", "User")

    # ── Fetch data ────────────────────────────────────────────────
    user_data = get_user_by_id(user_id) or {}
    stats     = get_user_stats(user_id)
    analyses  = get_resume_analysis(user_id, limit=10)

    full_name   = user_data.get("full_name", username)
    email       = user_data.get("email", "")
    resume_path = user_data.get("resume_path", "")
    reg_date    = format_date(user_data.get("registration_date", ""), fmt="%B %d, %Y")
    initials    = "".join(w[0].upper() for w in full_name.split()[:2]) if full_name else "U"
    has_resume  = bool(resume_path and os.path.exists(str(resume_path)))

    # ── Page Header ───────────────────────────────────────────────
    st.markdown(
        '<div style="background:linear-gradient(135deg,#60a5fa 0%,#3b82f6 50%,#06b6d4 100%); '
        'padding:2.2rem 1.5rem; border-radius:14px; margin-bottom:2rem; text-align:center; color:white;">'
        '<h1 style="font-size:2rem; font-weight:800; margin:0; letter-spacing:-0.02em;">&#128100; My Profile</h1>'
        '<p style="font-size:1rem; opacity:0.9; margin-top:0.4rem;">Manage your account and resume history</p>'
        '</div>',
        unsafe_allow_html=True,
    )

    # ── Profile Card + Stats ──────────────────────────────────────
    card_col, stats_col = st.columns([2, 3])

    with card_col:
        # Build profile card as a single joined string — no multi-line style attributes
        esc_name = _html.escape(full_name)
        esc_email = _html.escape(email)
        card_html = (
            '<div style="background:#ffffff; border:1.5px solid #bae6fd; border-radius:16px; padding:1.8rem 1.5rem;">'
            f'<div style="display:flex; align-items:center; gap:16px; margin-bottom:1.2rem;">'
            f'{_avatar(initials)}'
            f'<div>'
            f'<div style="font-size:1.2rem; font-weight:800; color:#0f2748; line-height:1.2;">{esc_name}</div>'
            f'<div style="font-size:0.85rem; color:#6b7280; margin-top:3px;">{esc_email}</div>'
            f'<div style="display:inline-block; background:#dcfce7; color:#22c55e; '
            f'border:1px solid #bbf7d0; padding:2px 10px; border-radius:20px; '
            f'font-size:0.72rem; font-weight:600; margin-top:6px;">&#10003; Active</div>'
            f'</div>'
            f'</div>'
            f'{_info_row("Member Since", reg_date)}'
            f'{_info_row("Resume", "Uploaded" if has_resume else "Not Uploaded", "#22c55e" if has_resume else "#f59e0b")}'
            f'{_info_row("Total Analyses", str(stats["total_analyses"]))}'
        )
        avg = stats["average_score"]
        if avg > 0:
            card_html += _info_row("Average Score", f"{avg:.0f}%", get_score_color(avg))
        else:
            card_html += _info_row("Average Score", "--", "#64748b")
        card_html += '</div>'

        st.markdown(card_html, unsafe_allow_html=True)

        # Quick actions
        st.markdown('<div style="height:0.5rem;"></div>', unsafe_allow_html=True)
        if st.button("&#128196;  Upload New Resume", use_container_width=True, key="prof_upload"):
            st.session_state.current_page = "upload"
            st.rerun()
        if st.button("&#129504;  Analyze Resume", use_container_width=True, key="prof_analyze"):
            st.session_state.current_page = "analysis"
            st.rerun()

    with stats_col:
        # ── Stats pills ───────────────────────────────────────────
        latest_score  = stats.get("latest_score") or 0
        total_jobs    = stats.get("total_jobs", 0)
        score_color   = get_score_color(latest_score) if latest_score else "#64748b"
        score_display = f"{latest_score:.0f}%" if latest_score else "--"

        p1, p2, p3 = st.columns(3)
        with p1:
            st.markdown(_stat_pill("&#129504;", str(stats["total_analyses"]),
                                   "Analyses", "#60a5fa"), unsafe_allow_html=True)
        with p2:
            st.markdown(_stat_pill("&#127919;", score_display,
                                   "Latest Score", score_color), unsafe_allow_html=True)
        with p3:
            st.markdown(_stat_pill("&#128188;", str(total_jobs),
                                   "Job Matches", "#06b6d4"), unsafe_allow_html=True)

        st.markdown('<div style="height:0.8rem;"></div>', unsafe_allow_html=True)

        # ── Resume file info ──────────────────────────────────────
        if has_resume:
            try:
                file_size = format_file_size(os.path.getsize(str(resume_path)))
            except OSError:
                file_size = "Unknown size"
            filename  = os.path.basename(str(resume_path))
            ext       = os.path.splitext(filename)[1].upper().lstrip(".")
            ext_color = "#ef4444" if ext == "PDF" else "#3b82f6"
            esc_fn = _html.escape(filename)

            st.markdown(
                f'<div style="background:#ffffff; border:1px solid #bbf7d0; border-radius:14px; padding:1.2rem 1.4rem;">'
                f'<div style="font-size:0.72rem; color:#6b7280; font-weight:700; text-transform:uppercase; letter-spacing:0.5px; margin-bottom:0.7rem;">Current Resume</div>'
                f'<div style="display:flex; align-items:center; gap:12px;">'
                f'<div style="width:44px; height:44px; border-radius:10px; background:{ext_color}20; color:{ext_color}; display:flex; align-items:center; justify-content:center; font-size:0.72rem; font-weight:800; border:1px solid {ext_color}30;">{ext}</div>'
                f'<div>'
                f'<div style="color:#0f2748; font-weight:600; font-size:0.9rem; word-break:break-all;">{esc_fn}</div>'
                f'<div style="color:#6b7280; font-size:0.78rem; margin-top:2px;">{_html.escape(file_size)}</div>'
                f'</div>'
                f'</div>'
                f'</div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                '<div style="background:#ffffff; border:2px dashed #cbd5e1; border-radius:14px; padding:1.8rem; text-align:center;">'
                '<div style="font-size:2rem; margin-bottom:0.5rem; opacity:0.4;">&#128196;</div>'
                '<div style="color:#6b7280; font-size:0.9rem;">No resume uploaded yet</div>'
                '</div>',
                unsafe_allow_html=True,
            )

        # ── Top skills from latest analysis ───────────────────────
        if analyses:
            latest_skills = analyses[0].get("identified_skills", [])
            if latest_skills:
                st.markdown('<div style="height:0.8rem;"></div>', unsafe_allow_html=True)
                badges = " ".join(_skill_badge(s) for s in latest_skills[:10])
                st.markdown(
                    f'<div style="background:#ffffff; border:1.5px solid #bae6fd; border-radius:14px; padding:1.2rem 1.4rem;">'
                    f'<div style="font-size:0.72rem; color:#6b7280; font-weight:700; text-transform:uppercase; letter-spacing:0.5px; margin-bottom:0.7rem;">Skills from Latest Analysis</div>'
                    f'<div style="line-height:2.2;">{badges}</div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )

    # ── Analysis History ──────────────────────────────────────────
    st.divider()
    st.markdown(
        '<h2 style="color:#0f2748; font-size:1.2rem; font-weight:700; margin-bottom:1rem;">&#128199; Analysis History</h2>',
        unsafe_allow_html=True,
    )

    if not analyses:
        st.info("No analyses yet. Upload your resume and run an analysis to get started.")
        col_l, col_c, col_r = st.columns([1, 1, 1])
        with col_c:
            if st.button("&#129504;  Analyze My Resume", use_container_width=True, key="prof_no_analysis"):
                st.session_state.current_page = "analysis"
                st.rerun()
    else:
        for i, record in enumerate(analyses):
            score  = record.get("resume_score", 0)
            ts     = format_date(record.get("analysis_timestamp", ""))
            color  = get_score_color(score)
            label  = get_score_label(score)
            skills = record.get("identified_skills", [])

            with st.expander(f"&#128202;  Score: {score:.0f}%  ({label})  —  {ts}", expanded=(i == 0)):
                col_s, col_w = st.columns(2)

                with col_s:
                    st.markdown("**&#129351; Strengths**")
                    for s in record.get("strengths", [])[:4]:
                        st.markdown(f"&nbsp;&nbsp;&#10003; {s}")

                with col_w:
                    st.markdown("**&#9888; Weaknesses**")
                    for w in record.get("weaknesses", [])[:3]:
                        st.markdown(f"&nbsp;&nbsp;&#9655; {w}")

                if skills:
                    badges = " ".join(_skill_badge(s) for s in skills[:8])
                    st.markdown(
                        f'<div style="margin-top:0.5rem; line-height:2.2;">{badges}</div>',
                        unsafe_allow_html=True,
                    )
