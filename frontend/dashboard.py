"""
dashboard.py — User Dashboard Page
=====================================
Premium dashboard with:
    - Personalized welcome header with logout button
    - In-page sidebar navigation (Profile, Upload, Analysis, Jobs, Settings)
    - Dashboard stat cards (Resume Status, Last Analysis, Jobs Count)
    - Recent Activity feed pulled from database
    - Session management with redirect guard

All data is pulled live from the SQLite database via utils.database.
"""

import os
import html
import streamlit as st
from datetime import datetime

from backend.auth import is_logged_in, logout_user, get_current_user
from utils.database import (
    get_user_by_id,
    get_user_stats,
    get_resume_analysis,
    get_job_recommendations,
)
from utils.helpers import (
    format_date,
    get_score_color,
    get_score_label,
    format_file_size,
)


# ===========================================================================
# HTML Builders
# ===========================================================================

def _stat_card(icon: str, title: str, value: str, color: str, subtitle: str = "") -> str:
    """Build HTML for a single dashboard stat card."""
    sub_html = (
        f'<div style="color:#6b7280; font-size:0.75rem; margin-top:4px;">{html.escape(subtitle)}</div>'
        if subtitle else ""
    )
    return (
        '<div style="background:linear-gradient(135deg, #f0f9ff, #eff6ff); border:1.5px solid #bae6fd; border-radius:16px; padding:1.5rem 1.3rem; text-align:center; box-shadow:0 4px 20px rgba(37,99,235,0.10); transition:transform 0.25s ease, box-shadow 0.25s ease; height:100%;" '
        "onmouseover=\"this.style.transform='translateY(-4px)'; this.style.boxShadow='0 8px 32px rgba(0,0,0,0.4)';\" "
        "onmouseout=\"this.style.transform='translateY(0)'; this.style.boxShadow='0 4px 20px rgba(0,0,0,0.25)';\">"
        f'<div style="width:52px; height:52px; border-radius:14px; background:{color}18; color:{color}; display:flex; align-items:center; justify-content:center; font-size:1.5rem; margin:0 auto 0.8rem;">{icon}</div>'
        f'<div style="font-size:1.7rem; font-weight:800; color:{color}; letter-spacing:-0.03em; line-height:1.1;">{html.escape(value)}</div>'
        f'<div style="color:#6b7280; font-size:0.82rem; font-weight:500; margin-top:0.4rem; text-transform:uppercase; letter-spacing:0.6px;">{html.escape(title)}</div>'
        f'{sub_html}'
        '</div>'
    )


def _nav_item(icon: str, label: str, active: bool = False) -> str:
    """Build HTML for an in-page sidebar navigation item."""
    bg = "linear-gradient(135deg, #60a5fa, #3b82f6)" if active else "transparent"
    text_color = "#ffffff" if active else "#94a3b8"
    border = "none" if active else "1px solid transparent"
    font_weight = "700" if active else "500"
    return (
        f'<div style="background:{bg}; color:{text_color}; padding:0.65rem 1rem; border-radius:10px; font-size:0.9rem; font-weight:{font_weight}; cursor:pointer; border:{border}; transition:all 0.2s ease; margin-bottom:4px;" '
        f"onmouseover=\"if(!{str(active).lower()}){{this.style.background='#e2e8f0'; this.style.color='#1e293b';}}\" "
        f"onmouseout=\"if(!{str(active).lower()}){{this.style.background='transparent'; this.style.color='#94a3b8';}}\">"
        f'{icon} &nbsp; {html.escape(label)}'
        '</div>'
    )


def _activity_row(icon: str, text: str, timestamp: str, color: str) -> str:
    """Build HTML for a single activity feed item."""
    return (
        f'<div style="display:flex; align-items:flex-start; gap:14px; padding:0.85rem 1.2rem; border-bottom:1px solid #e2e8f0; transition:background 0.15s ease;" '
        f"onmouseover=\"this.style.background='#f0f9ff';\" "
        f"onmouseout=\"this.style.background='transparent';\">"
        f'<div style="width:36px; height:36px; border-radius:10px; background:{color}15; color:{color}; display:flex; align-items:center; justify-content:center; font-size:1rem; flex-shrink:0;">{icon}</div>'
        f'<div style="flex:1; min-width:0;">'
        f'<div style="color:#1f2937; font-size:0.88rem; font-weight:500; line-height:1.4;">{html.escape(text)}</div>'
        f'<div style="color:#6b7280; font-size:0.75rem; margin-top:3px;">{html.escape(timestamp)}</div>'
        '</div>'
        '</div>'
    )


# ===========================================================================
# Main Page
# ===========================================================================

def show():
    """Render the user dashboard."""

    # ── Session Guard ─────────────────────────────────────────────
    if not is_logged_in():
        st.warning("Please log in to access the dashboard.")
        st.session_state.current_page = "login"
        st.rerun()
        return

    user_id = st.session_state.get("user_id")
    username = st.session_state.get("username", "User")

    # ── Fetch Live Data ───────────────────────────────────────────
    user_data = get_user_by_id(user_id) or {}
    stats = get_user_stats(user_id)
    recent_analyses = get_resume_analysis(user_id, limit=5)
    recent_jobs = get_job_recommendations(user_id, limit=5)

    resume_path = user_data.get("resume_path")
    has_resume = bool(resume_path and os.path.exists(str(resume_path)))

    # ── Welcome Header with Logout ────────────────────────────────
    header_left, header_right = st.columns([5, 1])

    with header_left:
        hour = datetime.now().hour
        if hour < 12:
            greeting, greet_icon = "Good Morning", "&#9728;&#65039;"
        elif hour < 17:
            greeting, greet_icon = "Good Afternoon", "&#127774;"
        else:
            greeting, greet_icon = "Good Evening", "&#127769;"

        safe_username = html.escape(username)
        st.markdown(
            f'<div style="background:linear-gradient(135deg, #60a5fa 0%, #06b6d4 50%, #3b82f6 100%); padding:2rem 2.2rem; border-radius:16px; margin-bottom:1.8rem; color:white; animation:fadeInUp 0.5s ease-out;">'
            f'<div style="font-size:0.95rem; opacity:0.85; margin-bottom:0.3rem;">{greet_icon} {greeting}</div>'
            f'<h1 style="font-size:1.9rem; font-weight:800; margin:0; letter-spacing:-0.02em;">Welcome back, {safe_username}!</h1>'
            f'<p style="font-size:0.92rem; opacity:0.8; margin-top:0.4rem;">Your personal resume analysis command center</p>'
            '</div>',
            unsafe_allow_html=True,
        )

    with header_right:
        st.markdown('<div style="height:1.2rem;"></div>', unsafe_allow_html=True)
        if st.button("&#128682; Logout", use_container_width=True, key="dash_logout"):
            logout_user()
            st.rerun()
        # User email badge
        email = user_data.get("email", st.session_state.get("email", ""))
        safe_email = html.escape(email)
        st.markdown(
            f'<div style="text-align:center; color:#6b7280; font-size:0.78rem; margin-top:8px;">{safe_email}</div>',
            unsafe_allow_html=True,
        )

    # ── Main Layout: Sidebar Nav + Content ────────────────────────
    nav_col, content_col = st.columns([1, 4])

    # ── In-Page Sidebar Navigation ────────────────────────────────
    with nav_col:
        st.markdown(
            '<div style="background:#ffffff; border:1.5px solid #bae6fd; border-radius:14px; padding:1rem 0.8rem;">'
            '<div style="color:#6b7280; font-size:0.7rem; font-weight:700; text-transform:uppercase; letter-spacing:1px; padding:0 0.6rem 0.6rem; margin-bottom:0.3rem; border-bottom:1px solid #e2e8f0;">Navigation</div>',
            unsafe_allow_html=True,
        )

        # Navigation items
        nav_items = [
            ("&#128100;", "Profile", "dashboard"),
            ("&#128196;", "Upload Resume", "upload"),
            ("&#129504;", "Resume Analysis", "analysis"),
            ("&#128188;", "Job Recommendations", "recommendations"),
            ("&#9881;&#65039;", "Settings", "settings"),
        ]

        st.markdown("</div>", unsafe_allow_html=True)

        for icon, label, page_key in nav_items:
            is_active = (page_key == "dashboard")
            if st.button(
                f"{label}",
                key=f"dashnavb_{page_key}",
                use_container_width=True,
            ):
                st.session_state.current_page = page_key
                st.rerun()

    # ── Main Content Area ─────────────────────────────────────────
    with content_col:

        # ── Dashboard Stat Cards ──────────────────────────────────
        c1, c2, c3 = st.columns(3)

        # Card 1: Resume Status
        resume_status = "Uploaded" if has_resume else "Not Uploaded"
        resume_color = "#22c55e" if has_resume else "#f59e0b"
        resume_sub = ""
        if has_resume:
            try:
                resume_sub = format_file_size(os.path.getsize(resume_path))
            except OSError:
                resume_sub = ""

        with c1:
            st.markdown(
                _stat_card("&#128196;", "Resume Status", resume_status, resume_color, resume_sub),
                unsafe_allow_html=True,
            )

        # Card 2: Last Analysis Date
        if recent_analyses:
            last_ts = recent_analyses[0].get("analysis_timestamp", "")
            last_date = format_date(last_ts, fmt="%b %d, %Y")
            last_score = recent_analyses[0].get("resume_score", 0)
            analysis_sub = f"Score: {last_score:.0f}%"
            analysis_color = get_score_color(last_score)
        else:
            last_date = "No Analysis"
            analysis_sub = "Upload & analyze your resume"
            analysis_color = "#64748b"

        with c2:
            st.markdown(
                _stat_card("&#128197;", "Last Analysis", last_date, analysis_color, analysis_sub),
                unsafe_allow_html=True,
            )

        # Card 3: Job Recommendations Count
        job_count = stats["total_jobs"]
        job_color = "#06b6d4" if job_count > 0 else "#64748b"
        job_sub = "matched to your skills" if job_count > 0 else "Analyze resume first"

        with c3:
            st.markdown(
                _stat_card("&#128188;", "Job Matches", str(job_count), job_color, job_sub),
                unsafe_allow_html=True,
            )

        st.markdown('<div style="height:1.2rem;"></div>', unsafe_allow_html=True)

        # ── Quick Actions Row ─────────────────────────────────────
        qa1, qa2, qa3 = st.columns(3)
        with qa1:
            if st.button("&#128196;  Upload Resume", key="dash_qa_upload", use_container_width=True):
                st.session_state.current_page = "upload"
                st.rerun()
        with qa2:
            if st.button("&#129504;  Analyze Resume", key="dash_qa_analysis", use_container_width=True):
                st.session_state.current_page = "analysis"
                st.rerun()
        with qa3:
            if st.button("&#128188;  Find Jobs", key="dash_qa_jobs", use_container_width=True):
                st.session_state.current_page = "recommendations"
                st.rerun()

        st.divider()

        # ── Recent Activity + Profile Split ───────────────────────
        activity_col, profile_col = st.columns([3, 2])

        # ── Recent Activity Feed ──────────────────────────────────
        with activity_col:
            st.markdown(
                '<h3 style="color:#1e3a5f; font-weight:700; font-size:1.1rem; margin-bottom:0.8rem;">&#128203; Recent Activity</h3>',
                unsafe_allow_html=True,
            )

            activities = []

            # Analyses
            for a in recent_analyses:
                score = a.get("resume_score", 0)
                ts = format_date(a.get("analysis_timestamp", ""))
                skills_count = len(a.get("identified_skills", []))
                activities.append({
                    "icon": "&#129504;",
                    "text": f"Resume analyzed — Score: {score:.0f}% ({get_score_label(score)}), {skills_count} skills identified",
                    "timestamp": ts,
                    "color": get_score_color(score),
                })

            # Jobs
            for j in recent_jobs[:3]:
                ts = format_date(j.get("scraping_date", ""))
                match = j.get("match_percentage", 0)
                activities.append({
                    "icon": "&#128188;",
                    "text": f"Job match: {j.get('job_title', 'N/A')} at {j.get('company_name', 'N/A')} ({match:.0f}%)",
                    "timestamp": ts,
                    "color": "#06b6d4",
                })

            # Resume upload
            if has_resume:
                activities.append({
                    "icon": "&#128196;",
                    "text": "Resume uploaded",
                    "timestamp": format_date(user_data.get("registration_date", "")),
                    "color": "#22c55e",
                })

            # Account creation (always)
            activities.append({
                "icon": "&#128100;",
                "text": "Account created — Welcome!",
                "timestamp": format_date(user_data.get("registration_date", "")),
                "color": "#3b82f6",
            })

            if activities:
                items_html = "".join(
                    _activity_row(a["icon"], a["text"], a["timestamp"], a["color"])
                    for a in activities[:8]
                )
                st.markdown(
                    f'<div style="background:#ffffff; border:1.5px solid #bae6fd; border-radius:14px; overflow:hidden;">{items_html}</div>',
                    unsafe_allow_html=True,
                )

        # ── Profile Summary Card ──────────────────────────────────
        with profile_col:
            st.markdown(
                '<h3 style="color:#1e3a5f; font-weight:700; font-size:1.1rem; margin-bottom:0.8rem;">&#128100; Profile Summary</h3>',
                unsafe_allow_html=True,
            )

            reg_date = format_date(user_data.get("registration_date", ""), fmt="%b %d, %Y")
            initials = "".join(w[0].upper() for w in username.split()[:2]) if username else "U"

            # Skills from latest analysis
            latest_skills = []
            if recent_analyses:
                latest_skills = recent_analyses[0].get("identified_skills", [])[:6]

            skills_html = ""
            if latest_skills:
                badges = " ".join(
                    f'<span style="display:inline-block; background:#dbeafe; color:#2563eb; padding:4px 12px; border-radius:20px; font-size:0.76rem; margin:3px 2px; font-weight:500; border:1px solid #93c5fd;">{html.escape(s)}</span>'
                    for s in latest_skills
                )
                skills_html = (
                    '<div style="margin-top:1rem; padding-top:1rem; border-top:1px solid #e2e8f0;">'
                    '<div style="color:#6b7280; font-size:0.72rem; text-transform:uppercase; letter-spacing:0.5px; margin-bottom:6px; font-weight:600;">Top Skills</div>'
                    f'<div style="line-height:2;">{badges}</div>'
                    '</div>'
                )
            else:
                skills_html = (
                    '<div style="margin-top:1rem; padding-top:1rem; border-top:1px solid #e2e8f0;">'
                    '<div style="color:#6b7280; font-size:0.72rem; text-transform:uppercase; letter-spacing:0.5px; margin-bottom:6px; font-weight:600;">Top Skills</div>'
                    '<div style="color:#6b7280; font-size:0.82rem; font-style:italic;">Analyze your resume to discover skills</div>'
                    '</div>'
                )

            # Score display
            latest_score = stats.get("latest_score")
            if latest_score is not None:
                sc = get_score_color(latest_score)
                sl = get_score_label(latest_score)
                score_html = (
                    '<div style="margin-top:1rem; padding-top:1rem; border-top:1px solid #e2e8f0;">'
                    '<div style="color:#6b7280; font-size:0.72rem; text-transform:uppercase; letter-spacing:0.5px; margin-bottom:6px; font-weight:600;">Latest Score</div>'
                    f'<div style="display:flex; align-items:center; gap:10px;">'
                    f'<span style="font-size:1.8rem; font-weight:800; color:{sc};">{latest_score:.0f}%</span>'
                    f'<span style="color:{sc}; font-size:0.85rem; font-weight:600;">{html.escape(sl)}</span>'
                    '</div>'
                    '</div>'
                )
            else:
                score_html = ""

            # Build resume status color/text
            resume_status_color = '#22c55e' if has_resume else '#f59e0b'
            resume_status_text = 'Uploaded' if has_resume else 'Pending'

            # Build avg score color/text
            avg_score_color = get_score_color(stats['average_score']) if stats['average_score'] > 0 else '#64748b'
            avg_score_text = f"{stats['average_score']:.0f}%" if stats['average_score'] > 0 else '--'

            safe_username = html.escape(username)
            safe_email = html.escape(email)

            st.markdown(
                '<div style="background:#ffffff; border:1.5px solid #bae6fd; border-radius:14px; padding:1.4rem;">'
                '<div style="display:flex; align-items:center; gap:14px; margin-bottom:1rem;">'
                f'<div style="width:50px; height:50px; border-radius:14px; background:linear-gradient(135deg, #60a5fa, #3b82f6); display:flex; align-items:center; justify-content:center; font-size:1.15rem; font-weight:800; color:white; flex-shrink:0;">{html.escape(initials)}</div>'
                '<div>'
                f'<div style="font-size:1.05rem; font-weight:700; color:#1e3a5f;">{safe_username}</div>'
                f'<div style="font-size:0.8rem; color:#6b7280;">{safe_email}</div>'
                '</div>'
                '</div>'
                '<div style="display:grid; grid-template-columns:1fr 1fr; gap:8px 16px; padding-top:1rem; border-top:1px solid #e2e8f0;">'
                '<div>'
                '<div style="color:#6b7280; font-size:0.72rem; text-transform:uppercase; letter-spacing:0.4px;">Member Since</div>'
                f'<div style="color:#1f2937; font-size:0.85rem; font-weight:600; margin-top:2px;">{html.escape(reg_date)}</div>'
                '</div>'
                '<div>'
                '<div style="color:#6b7280; font-size:0.72rem; text-transform:uppercase; letter-spacing:0.4px;">Resume</div>'
                f'<div style="color:{resume_status_color}; font-size:0.85rem; font-weight:600; margin-top:2px;">{resume_status_text}</div>'
                '</div>'
                '<div>'
                '<div style="color:#6b7280; font-size:0.72rem; text-transform:uppercase; letter-spacing:0.4px;">Analyses</div>'
                f'<div style="color:#1f2937; font-size:0.85rem; font-weight:600; margin-top:2px;">{stats["total_analyses"]}</div>'
                '</div>'
                '<div>'
                '<div style="color:#6b7280; font-size:0.72rem; text-transform:uppercase; letter-spacing:0.4px;">Avg Score</div>'
                f'<div style="color:{avg_score_color}; font-size:0.85rem; font-weight:600; margin-top:2px;">{avg_score_text}</div>'
                '</div>'
                '</div>'
                f'{score_html}'
                f'{skills_html}'
                '</div>',
                unsafe_allow_html=True,
            )

        # ── Getting Started (new users) ───────────────────────────
        if not has_resume and stats["total_analyses"] == 0:
            st.markdown('<div style="height:1.5rem;"></div>', unsafe_allow_html=True)
            st.markdown(
                '<div style="background:linear-gradient(135deg, #eff6ff 0%, #f0f9ff 100%); border:1px solid #bae6fd; border-radius:16px; padding:2.2rem; text-align:center;">'
                '<div style="font-size:2.5rem; margin-bottom:0.8rem;">&#128640;</div>'
                '<h3 style="color:#1e3a5f; font-weight:700; margin:0 0 0.6rem; font-size:1.2rem;">Get Started in 3 Easy Steps</h3>'
                '<div style="color:#6b7280; font-size:0.92rem; line-height:2; max-width:500px; margin:0 auto;">'
                '<strong style="color:#2563eb;">Step 1:</strong> Upload your resume (PDF or DOCX)<br/>'
                '<strong style="color:#2563eb;">Step 2:</strong> Run AI-powered analysis<br/>'
                '<strong style="color:#2563eb;">Step 3:</strong> Get personalized job recommendations'
                '</div>'
                '</div>',
                unsafe_allow_html=True,
            )

            st.markdown('<div style="height:0.5rem;"></div>', unsafe_allow_html=True)
            _, center_btn, _ = st.columns([1, 1, 1])
            with center_btn:
                if st.button("&#128196; Upload Your First Resume", key="dash_first_upload", use_container_width=True):
                    st.session_state.current_page = "upload"
                    st.rerun()
