"""
job_recommendations.py  —  AI Job Recommendations Dashboard
=============================================================
File   : frontend/job_recommendations.py
Project: AI Resume Analyzer & Job Recommendation System

Premium Streamlit page for browsing, filtering, sorting, and acting
on AI-ranked job recommendations personalised to the user's resume.

Features:
    ✦ Top KPI stats: Total Jobs / Avg Match / New Today / Top Grade count
    ✦ Advanced sidebar filters: location, remote, job type, experience,
      salary range, match %, source
    ✦ Sort by: Best Match | Most Recent | Highest Salary | Fewest Applicants
    ✦ Job cards with: logo-avatar, grade badge, match ring, signal scores
    ✦ Full-screen job detail modal with tabs:
          Overview | Match Analysis | Application Tips | Cover Letter | Interview Prep
    ✦ Actions: Save Job / Apply / Not Interested
    ✦ Plotly match breakdown radar + signal bars charts
    ✦ Pagination: 20 jobs per page
    ✦ Real-time search box
    ✦ Empty states and loading spinners
"""

from __future__ import annotations

import math
import os
import re
import sys
import time
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import plotly.graph_objects as go
import plotly.express as px
import streamlit as st

# ---------------------------------------------------------------------------
# Path bootstrap
# ---------------------------------------------------------------------------
ROOT = Path(__file__).parent.parent.resolve()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
load_dotenv()

from backend.auth import is_logged_in, get_current_user
from backend.recommendation_engine import (
    get_full_recommendations,
    track_saved_jobs,
    track_application_status,
    get_saved_jobs,
    get_application_history,
)

try:
    from backend.job_scraper import search_jobs, get_job_recommendations
    _SCRAPER_OK = True
except ImportError:
    _SCRAPER_OK = False

try:
    from backend.job_matcher import match_resume_to_jobs
    _MATCHER_OK = True
except ImportError:
    _MATCHER_OK = False

try:
    from utils.database import get_resume_analysis, get_user_by_id
    _DB_OK = True
except ImportError:
    _DB_OK = False


# ===========================================================================
# Constants & Colours
# ===========================================================================

PAGE_SIZE   = 20
MAX_PAGES   = 20

GRADE_COLORS = {
    "Excellent": ("#0ea5e9", "#e0f2fe"),   # sky blue
    "Good":      ("#10b981", "#d1fae5"),   # green
    "Fair":      ("#f59e0b", "#fef3c7"),   # amber
    "Poor":      ("#ef4444", "#fee2e2"),   # red
}

SOURCE_ICONS = {
    "linkedin": "💼",
    "remotive": "🌐",
    "curated":  "⭐",
    "": "📋",
}

SORT_OPTIONS = {
    "🎯 Best Match":       "overall_match",
    "🕐 Most Recent":      "days_ago",
    "💰 Highest Salary":   "salary_parsed",
    "👥 Fewest Applicants":"applicant_count",
}

EXP_LEVELS = ["Any", "Internship", "Entry Level", "Mid Level", "Senior", "Lead / Principal"]
JOB_TYPES  = ["Any", "Full-time", "Part-time", "Contract", "Freelance", "Internship"]
SOURCES    = ["All Sources", "LinkedIn", "Remotive", "Curated"]


# ===========================================================================
# CSS Injection
# ===========================================================================

def _inject_css() -> None:
    st.markdown("""
    <style>
    /* ── Page background ─────────────────────────────────────── */
    [data-testid="stAppViewContainer"] {
        background: linear-gradient(160deg, #f0f9ff 0%, #eff6ff 50%, #f8fafc 100%);
        min-height: 100vh;
    }
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #f0f9ff 0%, #e0f2fe 100%) !important;
        border-right: 1.5px solid #bae6fd;
    }

    /* ── Typography ─────────────────────────────────────────── */
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap');
    html, body, [class*="css"] { font-family: 'Inter', sans-serif !important; }

    /* ── Buttons ────────────────────────────────────────────── */
    .stButton > button {
        background: linear-gradient(135deg, #0ea5e9, #2563eb) !important;
        color: white !important;
        border: none !important;
        border-radius: 10px !important;
        font-weight: 600 !important;
        padding: 0.45rem 1.2rem !important;
        transition: all 0.2s ease !important;
        box-shadow: 0 2px 8px rgba(14,165,233,0.3) !important;
    }
    .stButton > button:hover {
        transform: translateY(-1px) !important;
        box-shadow: 0 4px 16px rgba(14,165,233,0.4) !important;
    }

    /* ── Selectbox / sliders ─────────────────────────────────── */
    .stSelectbox > div > div,
    .stMultiSelect > div > div {
        border: 1.5px solid #bae6fd !important;
        border-radius: 10px !important;
        background: white !important;
    }
    .stSlider > div > div > div { background: #0ea5e9 !important; }

    /* ── Text input ──────────────────────────────────────────── */
    .stTextInput > div > div > input {
        border: 1.5px solid #bae6fd !important;
        border-radius: 10px !important;
        background: white !important;
    }

    /* ── Tabs ─────────────────────────────────────────────────── */
    .stTabs [data-baseweb="tab-list"] {
        background: rgba(240,249,255,0.8) !important;
        border-radius: 12px !important;
        border: 1px solid #bae6fd !important;
        padding: 4px !important;
        gap: 4px !important;
    }
    .stTabs [data-baseweb="tab"] {
        border-radius: 8px !important;
        font-weight: 600 !important;
        color: #0369a1 !important;
    }
    .stTabs [aria-selected="true"] {
        background: white !important;
        color: #0ea5e9 !important;
        box-shadow: 0 2px 8px rgba(14,165,233,0.2) !important;
    }

    /* ── Expander ─────────────────────────────────────────────── */
    details {
        border: 1.5px solid #bae6fd !important;
        border-radius: 12px !important;
        background: white !important;
        padding: 0.25rem !important;
    }

    /* ── Metric ───────────────────────────────────────────────── */
    [data-testid="stMetricValue"] {
        font-weight: 800 !important;
        color: #0ea5e9 !important;
    }

    /* ── Progress bar ─────────────────────────────────────────── */
    .stProgress > div > div > div > div {
        background: linear-gradient(90deg, #0ea5e9, #2563eb) !important;
        border-radius: 4px !important;
    }

    /* ── Pagination ──────────────────────────────────────────── */
    .pagination-btn button {
        background: white !important;
        color: #0ea5e9 !important;
        border: 1.5px solid #bae6fd !important;
    }
    </style>
    """, unsafe_allow_html=True)


# ===========================================================================
# HTML / UI component builders
# ===========================================================================

def _kpi_card(icon: str, title: str, value: str, subtitle: str = "", color: str = "#0ea5e9") -> str:
    return f"""
    <div style="
        background: linear-gradient(135deg, #f0f9ff, #eff6ff);
        border: 1.5px solid #bae6fd;
        border-radius: 16px;
        padding: 1.25rem 1rem;
        text-align: center;
        box-shadow: 0 4px 16px rgba(14,165,233,0.10);
        transition: transform 0.2s ease;
        height: 100%;
    ">
        <div style="font-size:1.8rem; margin-bottom:0.4rem;">{icon}</div>
        <div style="font-size:1.6rem; font-weight:800; color:{color};">{value}</div>
        <div style="font-size:0.75rem; font-weight:700; color:#0369a1;
                    text-transform:uppercase; letter-spacing:0.05em; margin-top:2px;">
            {title}
        </div>
        {f'<div style="font-size:0.7rem; color:#64748b; margin-top:3px;">{subtitle}</div>' if subtitle else ''}
    </div>"""


def _grade_badge(grade: str) -> str:
    fg, bg = GRADE_COLORS.get(grade, ("#64748b", "#f1f5f9"))
    return (
        f'<span style="background:{bg}; color:{fg}; border:1px solid {fg}40; '
        f'font-size:0.68rem; font-weight:700; padding:2px 8px; border-radius:20px; '
        f'text-transform:uppercase; letter-spacing:0.05em;">{grade}</span>'
    )


def _match_ring_svg(pct: int, grade: str) -> str:
    """SVG circular progress ring for match percentage."""
    fg, _ = GRADE_COLORS.get(grade, ("#0ea5e9", "#e0f2fe"))
    r = 30
    circ = 2 * math.pi * r
    dash = circ * pct / 100
    return f"""
    <div style="position:relative; width:80px; height:80px; flex-shrink:0;">
        <svg width="80" height="80" viewBox="0 0 80 80">
            <circle cx="40" cy="40" r="{r}" fill="none" stroke="#e0f2fe" stroke-width="6"/>
            <circle cx="40" cy="40" r="{r}" fill="none" stroke="{fg}" stroke-width="6"
                stroke-dasharray="{dash:.1f} {circ:.1f}"
                stroke-linecap="round"
                transform="rotate(-90 40 40)"/>
        </svg>
        <div style="
            position:absolute; top:50%; left:50%;
            transform:translate(-50%,-50%);
            font-size:0.85rem; font-weight:800; color:{fg};
            line-height:1;">{pct}%</div>
    </div>"""


def _skill_pill(skill: str, matched: bool = True) -> str:
    if matched:
        return (
            f'<span style="background:#d1fae5; color:#065f46; border:1px solid #6ee7b7; '
            f'font-size:0.7rem; font-weight:600; padding:2px 8px; border-radius:20px; '
            f'margin:2px; display:inline-block;">✓ {skill}</span>'
        )
    return (
        f'<span style="background:#fee2e2; color:#991b1b; border:1px solid #fca5a5; '
        f'font-size:0.7rem; font-weight:600; padding:2px 8px; border-radius:20px; '
        f'margin:2px; display:inline-block;">✗ {skill}</span>'
    )


def _company_avatar(company: str, source: str = "") -> str:
    """Generate a coloured letter avatar for the company."""
    letter = (company or "?")[0].upper()
    colors = [
        "#0ea5e9","#2563eb","#10b981","#f59e0b",
        "#8b5cf6","#ec4899","#14b8a6","#f97316",
    ]
    color = colors[ord(letter) % len(colors)]
    icon  = SOURCE_ICONS.get(source.lower(), "📋")
    return f"""
    <div style="
        width:52px; height:52px; border-radius:14px;
        background:linear-gradient(135deg,{color}22,{color}44);
        border:2px solid {color}40;
        display:flex; align-items:center; justify-content:center;
        font-size:1.3rem; font-weight:800; color:{color};
        flex-shrink:0; position:relative;
    ">{letter}
        <span style="
            position:absolute; bottom:-4px; right:-4px;
            font-size:0.7rem; background:white; border-radius:50%;
            width:18px; height:18px; display:flex;
            align-items:center; justify-content:center;
            border:1px solid #e2e8f0; line-height:1;">{icon}</span>
    </div>"""


def _render_job_card(job: dict, idx: int) -> None:
    """Render a single job recommendation card."""
    title    = job.get("job_title", "Unknown Role")
    company  = job.get("company_name", "Unknown Company")
    location = job.get("location", "")
    salary   = job.get("salary", "")
    posted   = job.get("posted_date", "")
    match    = int(job.get("overall_match", 0))
    grade    = job.get("grade", "Fair")
    rank     = job.get("rank", idx)
    source   = job.get("source", "")
    days_ago = int(job.get("days_ago", 30))
    applicants = job.get("applicant_count", "")
    missing  = job.get("missing_skills", [])
    matching = job.get("matching_skills", [])
    job_url  = job.get("job_url", "#")
    fg_col, bg_col = GRADE_COLORS.get(grade, ("#64748b", "#f1f5f9"))

    # Build recency badge
    if days_ago == 0:
        recency_badge = '<span style="background:#d1fae5; color:#065f46; font-size:0.65rem; font-weight:700; padding:1px 6px; border-radius:10px; margin-left:6px;">🔥 Today</span>'
    elif days_ago <= 3:
        recency_badge = f'<span style="background:#e0f2fe; color:#0369a1; font-size:0.65rem; font-weight:700; padding:1px 6px; border-radius:10px; margin-left:6px;">{days_ago}d ago</span>'
    else:
        recency_badge = f'<span style="color:#94a3b8; font-size:0.72rem; margin-left:6px;">{posted or f"{days_ago}d ago"}</span>'

    # Top 3 matching skills for preview
    top_skills_html = "".join(_skill_pill(s, True) for s in matching[:3])
    miss_count = len(missing)
    miss_note  = f'<span style="color:#ef4444; font-size:0.7rem; font-weight:600;">+{miss_count} missing</span>' if miss_count else ""

    st.markdown(f"""
    <div style="
        background: white;
        border: 1.5px solid {'#bae6fd' if grade != 'Poor' else '#fecaca'};
        border-left: 4px solid {fg_col};
        border-radius: 16px;
        padding: 1.2rem 1.4rem;
        margin-bottom: 1rem;
        box-shadow: 0 2px 12px rgba(14,165,233,0.08);
        transition: all 0.25s ease;
    ">
        <div style="display:flex; align-items:flex-start; gap:1rem;">

            <!-- Company avatar -->
            {_company_avatar(company, source)}

            <!-- Main content -->
            <div style="flex:1; min-width:0;">
                <div style="display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:0.5rem;">
                    <div>
                        <span style="font-size:1rem; font-weight:700; color:#0f172a;">{title}</span>
                        {recency_badge}
                    </div>
                    <div style="display:flex; align-items:center; gap:0.5rem;">
                        {_grade_badge(grade)}
                        <span style="font-size:0.72rem; color:#64748b;">#{rank}</span>
                    </div>
                </div>

                <div style="color:#0369a1; font-weight:600; font-size:0.85rem; margin-top:3px;">
                    🏢 {company}
                </div>

                <div style="display:flex; flex-wrap:wrap; gap:1rem; margin-top:6px; color:#64748b; font-size:0.78rem;">
                    {'<span>📍 ' + location + '</span>' if location else ''}
                    {'<span>💰 ' + salary + '</span>' if salary else ''}
                    {'<span>👥 ' + str(applicants) + ' applicants</span>' if applicants else ''}
                    {'<span>🌐 Remote</span>' if "remote" in location.lower() else ''}
                </div>

                <div style="margin-top:8px;">
                    {top_skills_html}
                    {miss_note}
                </div>
            </div>

            <!-- Match ring -->
            {_match_ring_svg(match, grade)}
        </div>
    </div>
    """, unsafe_allow_html=True)

    # Action buttons row
    c1, c2, c3, c4 = st.columns([2, 2, 2, 2])
    card_key = f"card_{idx}_{hash(title+company) & 0xFFFF}"

    with c1:
        if st.button("🔍 View Details", key=f"view_{card_key}", use_container_width=True):
            st.session_state["detail_job"] = job
            st.session_state["show_detail"] = True
            st.rerun()
    with c2:
        saved_label = "💾 Saved" if job.get("_saved") else "💾 Save"
        if st.button(saved_label, key=f"save_{card_key}", use_container_width=True):
            _save_job(job)
    with c3:
        if st.button("✅ Apply", key=f"apply_{card_key}", use_container_width=True):
            _apply_job(job, job_url)
    with c4:
        if st.button("❌ Skip", key=f"skip_{card_key}", use_container_width=True):
            _skip_job(job, idx)


# ===========================================================================
# Action handlers
# ===========================================================================

def _save_job(job: dict) -> None:
    user = get_current_user()
    if not user:
        st.warning("Please log in to save jobs.")
        return
    jid = str(job.get("job_id") or job.get("job_title", ""))[:60]
    uid = user.get("user_id") or user.get("id", "")
    result = track_saved_jobs(uid, jid, "save", job)
    if result["success"]:
        st.success(f"✅ Saved: **{job.get('job_title')}**")
        track_application_status(uid, jid, "saved", job_data=job)
    else:
        st.error(result["message"])


def _apply_job(job: dict, url: str) -> None:
    user = get_current_user()
    jid  = str(job.get("job_id") or job.get("job_title", ""))[:60]
    if user:
        uid = user.get("user_id") or user.get("id", "")
        track_application_status(uid, jid, "applied", job_data=job)
    if url and url != "#":
        st.markdown(
            f'<meta http-equiv="refresh" content="0;url={url}">',
            unsafe_allow_html=True,
        )
        st.success(f"🚀 Opening application for **{job.get('job_title')}**...")
        st.markdown(f"[Open in new tab]({url})", unsafe_allow_html=False)
    else:
        st.info("Application link not available — search for this role directly.")


def _skip_job(job: dict, idx: int) -> None:
    skipped = st.session_state.get("skipped_jobs", set())
    skipped.add(idx)
    st.session_state["skipped_jobs"] = skipped
    user = get_current_user()
    if user:
        jid = str(job.get("job_id") or job.get("job_title", ""))[:60]
        uid = user.get("user_id") or user.get("id", "")
        track_application_status(uid, jid, "withdrawn", job_data=job)
    st.rerun()


# ===========================================================================
# Plotly charts
# ===========================================================================

def _match_radar(job: dict) -> go.Figure:
    categories = ["Skills", "Experience", "Education", "Responsibilities"]
    values = [
        int(job.get("skills_match", 0)),
        int(job.get("experience_match", 0)),
        int(job.get("education_match", 0)),
        int(job.get("responsibilities_match", 0)),
    ]
    values_closed = values + [values[0]]
    cats_closed   = categories + [categories[0]]

    fig = go.Figure()
    fig.add_trace(go.Scatterpolar(
        r=values_closed, theta=cats_closed, fill="toself",
        name="Your Match",
        line=dict(color="#0ea5e9", width=2.5),
        fillcolor="rgba(14,165,233,0.15)",
        marker=dict(size=6, color="#0ea5e9"),
    ))
    fig.add_trace(go.Scatterpolar(
        r=[100]*5, theta=cats_closed, fill="toself",
        name="Required",
        line=dict(color="#e2e8f0", width=1, dash="dot"),
        fillcolor="rgba(226,232,240,0.05)",
    ))
    fig.update_layout(
        polar=dict(
            bgcolor="rgba(240,249,255,0.5)",
            radialaxis=dict(
                visible=True, range=[0, 100],
                tickfont=dict(size=9, color="#64748b"),
                gridcolor="#e2e8f0",
            ),
            angularaxis=dict(
                tickfont=dict(size=11, color="#0f172a", family="Inter", weight=600),
                gridcolor="#e2e8f0",
                linecolor="#bae6fd",
            ),
        ),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        showlegend=True,
        legend=dict(
            x=0.5, y=-0.12, xanchor="center",
            orientation="h",
            font=dict(size=11, color="#0f172a"),
        ),
        margin=dict(t=20, b=40, l=50, r=50),
        height=340,
    )
    return fig


def _signal_bars(job: dict) -> go.Figure:
    signals = job.get("signal_scores", {})
    if not signals:
        return None

    labels = {
        "match":        "📊 Match %",
        "recency":      "🕐 Recency",
        "salary":       "💰 Salary",
        "competition":  "👥 Competition",
        "remote":       "🌐 Remote Fit",
    }
    keys   = ["match", "recency", "salary", "competition", "remote"]
    names  = [labels.get(k, k) for k in keys]
    values = [round(signals.get(k, 0), 1) for k in keys]
    colors = ["#0ea5e9","#10b981","#f59e0b","#8b5cf6","#14b8a6"]

    fig = go.Figure(go.Bar(
        x=values, y=names,
        orientation="h",
        marker=dict(
            color=colors,
            line=dict(color="rgba(255,255,255,0.3)", width=1),
        ),
        text=[f"{v:.0f}" for v in values],
        textposition="inside",
        textfont=dict(color="white", size=11, family="Inter"),
        width=0.55,
    ))
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(240,249,255,0.3)",
        xaxis=dict(
            range=[0, 100], showgrid=True,
            gridcolor="#e2e8f0", tickfont=dict(size=10, color="#64748b"),
        ),
        yaxis=dict(tickfont=dict(size=11, color="#0f172a", family="Inter")),
        margin=dict(t=10, b=10, l=10, r=20),
        height=220,
        showlegend=False,
    )
    return fig


def _match_history_chart(history: list[dict]) -> go.Figure:
    """Trend chart of match scores from recent recommendations."""
    if not history:
        return None
    dates  = [h.get("matched_at", "")[:10] for h in history[-20:]]
    scores = [int(h.get("overall_match", 0)) for h in history[-20:]]

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=dates, y=scores,
        mode="lines+markers",
        name="Match Score",
        line=dict(color="#0ea5e9", width=2.5, shape="spline"),
        marker=dict(color="#0ea5e9", size=7),
        fill="tozeroy",
        fillcolor="rgba(14,165,233,0.08)",
    ))
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(240,249,255,0.3)",
        xaxis=dict(
            showgrid=False, tickfont=dict(size=9, color="#64748b"),
        ),
        yaxis=dict(
            range=[0, 105], showgrid=True,
            gridcolor="#e2e8f0", tickfont=dict(size=9, color="#64748b"),
        ),
        margin=dict(t=10, b=10, l=10, r=10),
        height=140,
        showlegend=False,
    )
    return fig


# ===========================================================================
# Job detail modal
# ===========================================================================

def _render_detail_modal(job: dict, resume_data: dict) -> None:
    """Full-width job detail view rendered when a card is expanded."""
    title   = job.get("job_title", "Unknown Role")
    company = job.get("company_name", "")
    grade   = job.get("grade", "Fair")
    match   = int(job.get("overall_match", 0))
    fg, bg  = GRADE_COLORS.get(grade, ("#64748b", "#f1f5f9"))

    # Header
    st.markdown(f"""
    <div style="
        background: linear-gradient(135deg, {bg}, #f0f9ff);
        border: 1.5px solid {fg}40;
        border-radius: 20px;
        padding: 1.8rem 2rem;
        margin-bottom: 1.5rem;
    ">
        <div style="display:flex; align-items:center; gap:1rem;">
            {_company_avatar(company, job.get("source",""))}
            <div style="flex:1;">
                <div style="font-size:1.4rem; font-weight:800; color:#0f172a;">{title}</div>
                <div style="color:#0369a1; font-weight:600; margin-top:3px;">
                    🏢 {company} &nbsp;·&nbsp; 📍 {job.get("location","")}
                    &nbsp;·&nbsp; 💰 {job.get("salary","N/A")}
                </div>
            </div>
            <div style="text-align:center;">
                {_match_ring_svg(match, grade)}
                <div style="margin-top:4px;">{_grade_badge(grade)}</div>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # Close button
    col_close, _ = st.columns([1, 5])
    with col_close:
        if st.button("← Back to Jobs", key="close_modal"):
            st.session_state["show_detail"] = False
            st.session_state["detail_job"]  = None
            st.rerun()

    # Action buttons
    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("💾 Save Job", key="modal_save", use_container_width=True):
            _save_job(job)
    with col2:
        if st.button("🚀 Apply Now", key="modal_apply", use_container_width=True):
            _apply_job(job, job.get("job_url", "#"))
    with col3:
        if st.button("❌ Not Interested", key="modal_skip", use_container_width=True):
            st.session_state["show_detail"] = False
            st.session_state["detail_job"]  = None
            st.rerun()

    st.markdown("<br>", unsafe_allow_html=True)

    # Detail tabs
    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "📋 Overview",
        "📊 Match Analysis",
        "💡 Application Tips",
        "✉️ Cover Letter",
        "🎯 Interview Prep",
    ])

    # ── Tab 1: Overview ───────────────────────────────────────────────────
    with tab1:
        desc = job.get("full_description") or job.get("match_explanation", "")
        if desc:
            st.markdown(f"""
            <div style="background:white; border:1.5px solid #bae6fd; border-radius:14px;
                        padding:1.5rem; line-height:1.7; color:#334155; font-size:0.9rem;">
                {desc}
            </div>""", unsafe_allow_html=True)
        else:
            st.info("Full description not available. View on the job platform for details.")

        # Quick details grid
        st.markdown("<br>", unsafe_allow_html=True)
        d1, d2, d3 = st.columns(3)
        with d1:
            st.metric("📅 Posted", job.get("posted_date", "N/A"))
        with d2:
            st.metric("👥 Applicants", str(job.get("applicant_count", "N/A")))
        with d3:
            st.metric("🌐 Source", job.get("source", "N/A").title())

    # ── Tab 2: Match Analysis ─────────────────────────────────────────────
    with tab2:
        col_radar, col_bars = st.columns([1, 1])

        with col_radar:
            st.markdown("**Match Breakdown (Radar)**")
            radar_fig = _match_radar(job)
            st.plotly_chart(radar_fig, use_container_width=True)

        with col_bars:
            st.markdown("**Ranking Signal Scores**")
            sig_fig = _signal_bars(job)
            if sig_fig:
                st.plotly_chart(sig_fig, use_container_width=True)

        # Skill analysis
        st.markdown("---")
        sc1, sc2 = st.columns(2)
        with sc1:
            st.markdown("**✅ Matching Skills**")
            matching_skills = job.get("matching_skills", [])
            if matching_skills:
                pills = "".join(_skill_pill(s, True) for s in matching_skills)
                st.markdown(
                    f'<div style="line-height:2;">{pills}</div>',
                    unsafe_allow_html=True,
                )
            else:
                st.info("No matching skills identified.")

        with sc2:
            st.markdown("**❌ Missing Skills**")
            missing_skills = job.get("missing_skills", [])
            if missing_skills:
                pills = "".join(_skill_pill(s, False) for s in missing_skills)
                st.markdown(
                    f'<div style="line-height:2;">{pills}</div>',
                    unsafe_allow_html=True,
                )
            else:
                st.success("🎉 You have all required skills!")

        # Score bars
        st.markdown("---")
        st.markdown("**Component Score Detail**")
        score_items = [
            ("🛠️ Skills Match",          int(job.get("skills_match", 0))),
            ("📅 Experience Match",       int(job.get("experience_match", 0))),
            ("🎓 Education Match",        int(job.get("education_match", 0))),
            ("📝 Responsibilities Match", int(job.get("responsibilities_match", 0))),
        ]
        for label, score in score_items:
            fg_s, _ = GRADE_COLORS.get(
                "Excellent" if score >= 85 else "Good" if score >= 70 else "Fair" if score >= 60 else "Poor",
                ("#64748b", "#f1f5f9"),
            )
            st.markdown(f"""
            <div style="margin-bottom:10px;">
                <div style="display:flex; justify-content:space-between;
                            font-size:0.82rem; font-weight:600; color:#374151;">
                    <span>{label}</span>
                    <span style="color:{fg_s};">{score}%</span>
                </div>
            </div>""", unsafe_allow_html=True)
            st.progress(score / 100)

    # ── Tab 3: Application Tips ───────────────────────────────────────────
    with tab3:
        app_tips = job.get("application_tips", {})
        if not app_tips:
            from backend.recommendation_engine import generate_application_tips
            app_tips = generate_application_tips(job, resume_data)

        priority = app_tips.get("priority", "Medium")
        p_colors = {"High": "#ef4444", "Medium": "#f59e0b", "Low": "#10b981"}
        p_col    = p_colors.get(priority, "#64748b")

        st.markdown(f"""
        <div style="background:white; border:1.5px solid #bae6fd; border-radius:14px;
                    padding:1.2rem; margin-bottom:1rem;">
            <div style="display:flex; justify-content:space-between; align-items:center;">
                <span style="font-weight:700; color:#0f172a;">Application Priority</span>
                <span style="background:{p_col}18; color:{p_col}; border:1px solid {p_col}40;
                             padding:3px 12px; border-radius:20px; font-weight:700;
                             font-size:0.8rem;">{priority}</span>
            </div>
            <div style="margin-top:8px; color:#475569; font-size:0.85rem; line-height:1.6;">
                ⏰ {app_tips.get("timing_advice", "")}
            </div>
        </div>
        """, unsafe_allow_html=True)

        # Resume tips
        st.markdown("**📄 Resume Tips**")
        for tip in app_tips.get("resume_tips", []):
            st.markdown(f"""
            <div style="background:#f0f9ff; border-left:3px solid #0ea5e9;
                        border-radius:0 10px 10px 0; padding:0.7rem 1rem;
                        margin-bottom:0.5rem; color:#334155; font-size:0.85rem;">
                💡 {tip}
            </div>""", unsafe_allow_html=True)

        # ATS keywords
        keywords = app_tips.get("ats_keywords", [])
        if keywords:
            st.markdown("**🔑 ATS Keywords to Include**")
            pills = "".join(
                f'<span style="background:#e0f2fe; color:#0369a1; border:1px solid #7dd3fc; '
                f'font-size:0.72rem; font-weight:600; padding:3px 10px; border-radius:20px; '
                f'margin:3px; display:inline-block;">#{k}</span>'
                for k in keywords
            )
            st.markdown(f'<div style="line-height:2.2;">{pills}</div>', unsafe_allow_html=True)

    # ── Tab 4: Cover Letter ───────────────────────────────────────────────
    with tab4:
        cl = job.get("cover_letter", {})
        if not cl:
            from backend.recommendation_engine import generate_cover_letter_points
            cl = generate_cover_letter_points(job, resume_data)

        sections = [
            ("🎯 Opening Hook",         cl.get("opening_hook", "")),
            ("💼 Skill Bridge",         cl.get("skill_bridge", "")),
            ("🤝 Closing Call-to-Action", cl.get("closing_cta", "")),
        ]
        for heading, text in sections:
            if text:
                st.markdown(f"""
                <div style="background:white; border:1.5px solid #bae6fd;
                            border-radius:14px; padding:1.2rem; margin-bottom:0.8rem;">
                    <div style="font-weight:700; color:#0369a1; margin-bottom:6px;">{heading}</div>
                    <div style="color:#334155; font-size:0.88rem; line-height:1.7;">{text}</div>
                </div>""", unsafe_allow_html=True)

        vps = cl.get("value_propositions", [])
        if vps:
            st.markdown("**⭐ Value Propositions**")
            for vp in vps:
                st.markdown(f"""
                <div style="background:#f0f9ff; border-left:3px solid #0ea5e9;
                            border-radius:0 10px 10px 0; padding:0.6rem 1rem;
                            margin-bottom:0.4rem; color:#334155; font-size:0.85rem;">
                    • {vp}
                </div>""", unsafe_allow_html=True)

        # Full template copy
        full = cl.get("full_template", "")
        if full:
            with st.expander("📋 Full Cover Letter Template (Click to Copy)"):
                st.text_area(
                    "Cover Letter Draft",
                    value=full,
                    height=300,
                    key="cover_letter_text",
                )
                st.caption(cl.get("tone_advice", ""))

    # ── Tab 5: Interview Prep ─────────────────────────────────────────────
    with tab5:
        it = job.get("interview_tips", {})
        if not it:
            from backend.recommendation_engine import generate_interview_tips
            it = generate_interview_tips(job, resume_data)

        col_a, col_b = st.columns(2)

        with col_a:
            # Technical topics
            st.markdown("**🔧 Technical Topics to Study**")
            for topic in it.get("technical_topics", [])[:6]:
                st.markdown(f"""
                <div style="background:#f0f9ff; border:1px solid #bae6fd;
                            border-radius:8px; padding:0.5rem 0.8rem;
                            margin-bottom:4px; font-size:0.82rem; color:#334155;">
                    📚 {topic}
                </div>""", unsafe_allow_html=True)

            # Company research
            st.markdown("<br>**🔍 Company Research Checklist**", unsafe_allow_html=True)
            for item in it.get("company_research", [])[:5]:
                st.markdown(f"- {item}")

        with col_b:
            # Behavioural questions
            st.markdown("**🗣️ Behavioural Questions to Prepare**")
            for q in it.get("behavioural_questions", []):
                st.markdown(f"""
                <div style="background:white; border:1px solid #bae6fd;
                            border-radius:8px; padding:0.5rem 0.8rem;
                            margin-bottom:4px; font-size:0.82rem; color:#334155;">
                    ❓ {q}
                </div>""", unsafe_allow_html=True)

        # Salary negotiation
        st.markdown("---")
        st.markdown("**💰 Salary Negotiation Tips**")
        for tip in it.get("salary_negotiation", []):
            st.markdown(f"""
            <div style="background:#fefce8; border-left:3px solid #f59e0b;
                        border-radius:0 8px 8px 0; padding:0.5rem 0.8rem;
                        margin-bottom:4px; font-size:0.82rem; color:#334155;">
                💡 {tip}
            </div>""", unsafe_allow_html=True)

        # Timeline
        timeline = it.get("preparation_timeline", "")
        if timeline:
            st.markdown("---")
            st.markdown("**📅 7-Day Preparation Plan**")
            st.markdown(f"""
            <div style="background:#f0fdf4; border:1.5px solid #86efac;
                        border-radius:12px; padding:1rem; color:#166534;
                        font-size:0.85rem; line-height:1.7;">
                {timeline.replace(". ", ".<br>")}
            </div>""", unsafe_allow_html=True)


# ===========================================================================
# Data loading
# ===========================================================================

@st.cache_data(ttl=300, show_spinner=False)
def _load_recommendations(user_id: str, skills: list, title: str, prefer_remote: bool) -> dict:
    """Fetch and rank job recommendations (cached 5 min)."""
    dummy_resume = {
        "identified_skills": skills,
        "years_of_experience": st.session_state.get("exp_years", 3),
        "education": st.session_state.get("education", "Bachelor"),
        "extracted_text": " ".join(skills),
    }
    user_prefs = {
        "prefer_remote":    prefer_remote,
        "preferred_salary": st.session_state.get("preferred_salary", 100_000),
    }

    # Try scraper first
    if _SCRAPER_OK and _MATCHER_OK:
        try:
            scraped = search_jobs(
                skills=skills,
                job_title=title,
                location="Remote" if prefer_remote else "",
                user_id=user_id,
                limit=50,
                use_cache=True,
            )
            raw_jobs = scraped.get("jobs", [])
        except Exception:
            raw_jobs = []

        if raw_jobs and _MATCHER_OK:
            try:
                matched = match_resume_to_jobs(
                    resume_data=dummy_resume,
                    jobs=raw_jobs,
                    user_id=user_id,
                    save=False,
                )
                return get_full_recommendations(
                    matched_jobs=matched,
                    resume_data=dummy_resume,
                    user_prefs=user_prefs,
                    user_id=user_id,
                    top_n=100,
                    min_grade="Fair",
                )
            except Exception:
                pass

    # Fallback: curated sample data for demo
    sample = _curated_sample_jobs(skills, title)
    return get_full_recommendations(
        matched_jobs=sample,
        resume_data=dummy_resume,
        user_prefs=user_prefs,
        user_id=user_id,
        top_n=100,
        min_grade="Fair",
    )


def _curated_sample_jobs(skills: list, target_title: str) -> list[dict]:
    """Curated job pool for demo when scraper is unavailable."""
    top_skills = skills[:5] if skills else ["Python", "SQL", "Machine Learning"]
    pool = [
        {
            "job_id": f"demo_{i}", "source": "curated",
            "job_title": t, "company_name": c,
            "location": loc, "salary": sal,
            "posted_date": pd_, "applicant_count": ac,
            "job_url": "#",
            "full_description": f"Exciting opportunity for a {t} at {c}.",
            "required_skills": top_skills[:3],
            "overall_match": m, "skills_match": sm, "experience_match": em,
            "education_match": 90, "responsibilities_match": 70,
            "matching_skills": top_skills[:3], "missing_skills": [],
            "experience_gap_years": 0, "match_explanation": f"Strong match for {t}.",
            "grade": "Excellent" if m >= 85 else "Good" if m >= 70 else "Fair",
        }
        for i, (t, c, loc, sal, pd_, ac, m, sm, em) in enumerate([
            ("Senior Python Developer",   "TechCorp",      "Remote",         "$130k–160k",  "1 day ago",   45,  91, 95, 88),
            ("Machine Learning Engineer", "DeepAI Labs",   "Remote",         "$150k–185k",  "2 days ago",  80,  87, 90, 85),
            ("Backend Engineer",          "CloudBuild",    "Bangalore, India","₹18–24 LPA", "3 days ago",  130, 82, 85, 78),
            ("Data Scientist",            "InsightCo",     "Remote",         "$120k–145k",  "4 days ago",  95,  78, 80, 75),
            ("Full Stack Developer",      "StartupHub",    "Hyderabad, India","₹12–18 LPA", "5 days ago",  220, 75, 78, 72),
            ("API Developer",             "FinTech Pro",   "Remote",         "$110k–135k",  "1 week ago",  60,  72, 75, 68),
            ("Python Automation Engineer","QualityTech",   "Remote",         "$95k–115k",   "1 week ago",  40,  80, 82, 78),
            ("Data Engineer",             "DataFlow Inc",  "Remote",         "$125k–155k",  "2 weeks ago", 170, 68, 70, 65),
            ("Cloud Developer",           "CloudNative Co","Remote",         "$115k–140k",  "3 weeks ago", 280, 65, 68, 60),
            ("Software Engineer II",      "MegaCorp",      "Mumbai, India",  "₹20–30 LPA",  "1 month ago", 500, 62, 65, 58),
        ])
    ]
    return pool


def _get_resume_skills(user: dict) -> tuple[list[str], str]:
    """Extract skills and target title from the user's latest resume analysis."""
    skills, title = [], ""
    if _DB_OK and user:
        try:
            analysis = get_resume_analysis(user.get("user_id") or user.get("id", ""))
            if analysis:
                raw = analysis.get("identified_skills", [])
                if isinstance(raw, str):
                    try:
                        raw = json.loads(raw)
                    except Exception:
                        raw = [s.strip() for s in raw.split(",") if s.strip()]
                skills = [str(s) for s in raw if s][:30]
                title  = analysis.get("job_title", "") or ""
        except Exception:
            pass
    return skills or ["Python", "SQL", "Machine Learning"], title


# ===========================================================================
# Sidebar filters
# ===========================================================================

def _render_sidebar_filters(jobs: list[dict]) -> dict:
    """Render filter controls in the sidebar, return filter spec dict."""
    st.sidebar.markdown("""
    <div style="font-size:1.1rem; font-weight:800; color:#0f172a;
                padding:0.5rem 0; border-bottom:1.5px solid #bae6fd;
                margin-bottom:1rem;">
        🔎 Filter Jobs
    </div>""", unsafe_allow_html=True)

    # Search
    search = st.sidebar.text_input(
        "Search", placeholder="Job title, company, skill...", key="jrec_search",
        label_visibility="collapsed",
    )

    st.sidebar.markdown("---")

    # Grade filter
    grade = st.sidebar.multiselect(
        "🎯 Match Grade",
        ["Excellent", "Good", "Fair"],
        default=["Excellent", "Good", "Fair"],
        key="jrec_grade",
    )

    # Match % slider
    match_range = st.sidebar.slider(
        "📊 Min Match %", 0, 100, 60, 5, key="jrec_match_range"
    )

    # Remote toggle
    remote_only = st.sidebar.checkbox("🌐 Remote Only", key="jrec_remote")

    st.sidebar.markdown("---")

    # Location
    locations = sorted({j.get("location", "").split(",")[0].strip() for j in jobs if j.get("location")})
    location  = st.sidebar.selectbox(
        "📍 Location", ["All"] + locations[:20], key="jrec_location"
    )

    # Source
    source = st.sidebar.selectbox(
        "🔗 Source", SOURCES, key="jrec_source"
    )

    st.sidebar.markdown("---")

    # Salary range
    sal_values = [j.get("salary_parsed", 0) for j in jobs if j.get("salary_parsed", 0) > 1000]
    sal_min = int(min(sal_values)) if sal_values else 0
    sal_max = int(max(sal_values)) if sal_values else 300_000
    if sal_min < sal_max:
        sal_range = st.sidebar.slider(
            "💰 Salary Range ($)",
            sal_min, sal_max, (sal_min, sal_max), 5000,
            key="jrec_salary",
        )
    else:
        sal_range = (0, 999_999_999)

    st.sidebar.markdown("---")

    # Sort
    sort_opt = st.sidebar.selectbox(
        "📶 Sort By", list(SORT_OPTIONS.keys()), key="jrec_sort"
    )

    # Refresh
    if st.sidebar.button("🔄 Refresh Jobs", use_container_width=True, key="jrec_refresh"):
        st.cache_data.clear()
        st.session_state.pop("rec_data", None)
        st.rerun()

    return {
        "search":       search.lower().strip(),
        "grades":       grade,
        "match_min":    match_range,
        "remote_only":  remote_only,
        "location":     location,
        "source":       source,
        "sal_range":    sal_range,
        "sort_key":     SORT_OPTIONS.get(sort_opt, "overall_match"),
        "sort_reverse": sort_opt not in ("🕐 Most Recent", "👥 Fewest Applicants"),
    }


# ===========================================================================
# Filter & sort engine
# ===========================================================================

def _apply_filters(jobs: list[dict], f: dict) -> list[dict]:
    skipped = st.session_state.get("skipped_jobs", set())
    result  = []

    for i, j in enumerate(jobs):
        if i in skipped:
            continue

        # Search
        if f["search"]:
            hay = (
                j.get("job_title", "") + " "
                + j.get("company_name", "") + " "
                + " ".join(j.get("matching_skills", []))
            ).lower()
            if f["search"] not in hay:
                continue

        # Grade
        if f["grades"] and j.get("grade") not in f["grades"]:
            continue

        # Match %
        if int(j.get("overall_match", 0)) < f["match_min"]:
            continue

        # Remote
        if f["remote_only"] and "remote" not in str(j.get("location", "")).lower():
            continue

        # Location
        if f["location"] != "All":
            if f["location"].lower() not in str(j.get("location", "")).lower():
                continue

        # Source
        if f["source"] != "All Sources":
            if f["source"].lower() not in str(j.get("source", "")).lower():
                continue

        # Salary
        sal_lo, sal_hi = f["sal_range"]
        sal_val = j.get("salary_parsed", 0)
        if sal_val > 0 and not (sal_lo <= sal_val <= sal_hi):
            continue

        result.append(j)

    # Sort
    sort_key = f["sort_key"]
    reverse  = f["sort_reverse"]

    if sort_key == "days_ago":
        result.sort(key=lambda j: j.get("days_ago", 999), reverse=False)
    elif sort_key == "applicant_count":
        def _ac(j):
            try:
                return int(str(j.get("applicant_count", 9999)).split()[0].replace(",", ""))
            except Exception:
                return 9999
        result.sort(key=_ac, reverse=False)
    else:
        result.sort(key=lambda j: j.get(sort_key, 0), reverse=reverse)

    return result


# ===========================================================================
# KPI header
# ===========================================================================

def _render_kpis(all_jobs: list[dict], filtered: list[dict]) -> None:
    total    = len(all_jobs)
    avg_match = round(sum(j.get("overall_match", 0) for j in all_jobs) / max(len(all_jobs), 1))
    new_today = sum(1 for j in all_jobs if int(j.get("days_ago", 99)) <= 1)
    excellent = sum(1 for j in all_jobs if j.get("grade") == "Excellent")
    showing   = len(filtered)

    c1, c2, c3, c4, c5 = st.columns(5)
    cards = [
        (c1, "📋", "Total Jobs",    str(total),     f"{showing} showing"),
        (c2, "🎯", "Avg Match",     f"{avg_match}%", "Across all jobs"),
        (c3, "🔥", "New Today",     str(new_today),  "Posted ≤ 24h"),
        (c4, "⭐", "Excellent",     str(excellent),  "Score ≥ 85%"),
        (c5, "📑", "Filtered",      str(showing),    "After your filters"),
    ]
    for col, icon, title, value, sub in cards:
        with col:
            st.markdown(_kpi_card(icon, title, value, sub), unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)


# ===========================================================================
# Pagination
# ===========================================================================

def _paginate(jobs: list[dict], page: int) -> tuple[list[dict], int]:
    total_pages = max(1, math.ceil(len(jobs) / PAGE_SIZE))
    page = max(1, min(page, total_pages))
    start = (page - 1) * PAGE_SIZE
    return jobs[start : start + PAGE_SIZE], total_pages


def _render_pagination(current: int, total: int) -> int:
    if total <= 1:
        return current

    st.markdown("<br>", unsafe_allow_html=True)
    cols = st.columns([2, 1, 1, 1, 2])

    with cols[1]:
        if st.button("◀ Prev", key="pg_prev", disabled=(current == 1), use_container_width=True):
            return current - 1

    with cols[2]:
        st.markdown(
            f'<div style="text-align:center; padding:0.45rem; font-weight:700; '
            f'color:#0369a1; font-size:0.85rem;">{current} / {total}</div>',
            unsafe_allow_html=True,
        )

    with cols[3]:
        if st.button("Next ▶", key="pg_next", disabled=(current == total), use_container_width=True):
            return current + 1

    return current


# ===========================================================================
# Application tracker panel
# ===========================================================================

def _render_tracker(user_id: str) -> None:
    """Compact application status tracker widget."""
    history = get_application_history(user_id)
    counts  = history.get("counts", {})
    total   = history.get("total", 0)

    if total == 0:
        st.info("No applications tracked yet. Save or apply to jobs above to track them here.")
        return

    status_order = [
        ("💾 Saved",         "saved",          "#0ea5e9"),
        ("📤 Applied",       "applied",        "#2563eb"),
        ("🎤 Interviewing",  "interviewing",   "#8b5cf6"),
        ("🎉 Offer",         "offer_received", "#10b981"),
        ("✅ Accepted",      "accepted",       "#059669"),
        ("❌ Rejected",      "rejected",       "#ef4444"),
        ("↩️ Withdrawn",     "withdrawn",      "#94a3b8"),
    ]

    html = '<div style="display:flex; flex-wrap:wrap; gap:0.6rem; margin-top:0.5rem;">'
    for label, key, color in status_order:
        cnt = counts.get(key, 0)
        if cnt > 0:
            html += f"""
            <div style="background:white; border:1.5px solid {color}40;
                        border-radius:10px; padding:0.5rem 0.9rem;
                        display:flex; align-items:center; gap:0.5rem;">
                <span style="font-size:0.8rem;">{label}</span>
                <span style="background:{color}18; color:{color}; font-weight:800;
                             font-size:0.85rem; padding:1px 8px; border-radius:12px;">
                    {cnt}
                </span>
            </div>"""
    html += "</div>"
    st.markdown(html, unsafe_allow_html=True)

    # Recent activity
    recent = history.get("all", [])[:5]
    if recent:
        st.markdown("<br>**Recent Activity**", unsafe_allow_html=True)
        for rec in recent:
            status_emoji = {
                "saved":"💾","applied":"📤","interviewing":"🎤",
                "offer_received":"🎉","accepted":"✅","rejected":"❌","withdrawn":"↩️",
            }.get(rec.get("status",""), "📋")
            updated = (rec.get("updated_at") or "")[:10]
            st.markdown(f"""
            <div style="background:white; border:1px solid #e2e8f0; border-radius:8px;
                        padding:0.5rem 0.8rem; margin-bottom:4px; font-size:0.8rem;
                        display:flex; justify-content:space-between; align-items:center;">
                <span>{status_emoji} <b>{rec.get("job_title","")}</b> @ {rec.get("company","")}</span>
                <span style="color:#94a3b8;">{updated}</span>
            </div>""", unsafe_allow_html=True)


# ===========================================================================
# Main page entry point
# ===========================================================================

def show_job_recommendations() -> None:
    """Main entry point for the Job Recommendations page."""
    _inject_css()

    # ── Auth guard ────────────────────────────────────────────────────────
    if not is_logged_in():
        st.warning("⚠️ Please log in to view your personalised job recommendations.")
        st.stop()

    user = get_current_user()
    uid  = user.get("id", "") if user else ""

    # ── Session state init ────────────────────────────────────────────────
    for key, default in [
        ("jrec_page",    1),
        ("show_detail",  False),
        ("detail_job",   None),
        ("skipped_jobs", set()),
        ("rec_data",     None),
    ]:
        if key not in st.session_state:
            st.session_state[key] = default

    # ── Page header ───────────────────────────────────────────────────────
    st.markdown("""
    <div style="
        background: linear-gradient(135deg, #0ea5e9, #2563eb);
        border-radius: 20px;
        padding: 2rem 2.5rem;
        margin-bottom: 1.5rem;
        box-shadow: 0 8px 32px rgba(14,165,233,0.25);
    ">
        <h1 style="color:white; font-size:1.8rem; font-weight:800; margin:0; letter-spacing:-0.02em;">
            🎯 Job Recommendations
        </h1>
        <p style="color:rgba(255,255,255,0.85); margin:0.4rem 0 0; font-size:0.92rem;">
            AI-ranked jobs tailored to your resume — personalised application tips included.
        </p>
    </div>
    """, unsafe_allow_html=True)

    # ── Extract resume skills ─────────────────────────────────────────────
    skills, target_title = _get_resume_skills(user)

    # ── Load recommendations ──────────────────────────────────────────────
    if st.session_state.get("rec_data") is None:
        with st.spinner("🔄 Finding the best jobs for your profile..."):
            try:
                prefer_remote = True
                rec_data = _load_recommendations(uid, skills, target_title, prefer_remote)
                st.session_state["rec_data"] = rec_data
            except Exception as exc:
                st.error(f"Error loading recommendations: {exc}")
                st.stop()

    rec_data  = st.session_state["rec_data"]
    all_recs  = rec_data.get("recommendations", [])
    all_jobs  = [r for r in all_recs]   # flat list with all content

    # ── DETAIL VIEW ───────────────────────────────────────────────────────
    if st.session_state.get("show_detail") and st.session_state.get("detail_job"):
        resume_data, _ = {
            "identified_skills": skills,
            "years_of_experience": st.session_state.get("exp_years", 3),
        }, None
        _render_detail_modal(
            st.session_state["detail_job"],
            {"identified_skills": skills},
        )
        return

    # ── Sidebar filters ───────────────────────────────────────────────────
    filters  = _render_sidebar_filters(all_jobs)

    # ── Filter & sort ─────────────────────────────────────────────────────
    filtered = _apply_filters(all_jobs, filters)

    # ── KPI row ───────────────────────────────────────────────────────────
    _render_kpis(all_jobs, filtered)

    # ── Summary banner ────────────────────────────────────────────────────
    if filtered:
        st.markdown(f"""
        <div style="background:#f0f9ff; border:1px solid #bae6fd; border-radius:12px;
                    padding:0.7rem 1.2rem; margin-bottom:1rem; font-size:0.85rem; color:#0369a1;">
            📊 Showing <b>{len(filtered)}</b> jobs matching your filters
            — ranked by <b>{list(SORT_OPTIONS.keys())[list(SORT_OPTIONS.values()).index(filters['sort_key'])]}</b>
            &nbsp;·&nbsp; <b>{rec_data.get("summary","")}</b>
        </div>""", unsafe_allow_html=True)
    else:
        st.markdown("""
        <div style="background:#fff7ed; border:1px solid #fed7aa; border-radius:12px;
                    padding:1.5rem; text-align:center; margin:2rem 0;">
            <div style="font-size:2rem;">🔍</div>
            <div style="font-weight:700; color:#9a3412; margin-top:0.5rem;">No jobs match your filters</div>
            <div style="color:#c2410c; font-size:0.85rem; margin-top:0.3rem;">
                Try widening your filters or lowering the minimum match percentage.
            </div>
        </div>""", unsafe_allow_html=True)

    # ── Paginate ──────────────────────────────────────────────────────────
    page_jobs, total_pages = _paginate(filtered, st.session_state["jrec_page"])

    # ── Job cards ─────────────────────────────────────────────────────────
    for i, job in enumerate(page_jobs):
        global_idx = (st.session_state["jrec_page"] - 1) * PAGE_SIZE + i
        _render_job_card(job, global_idx)

    # ── Pagination controls ───────────────────────────────────────────────
    new_page = _render_pagination(st.session_state["jrec_page"], total_pages)
    if new_page != st.session_state["jrec_page"]:
        st.session_state["jrec_page"] = new_page
        st.rerun()

    # ── Application tracker ───────────────────────────────────────────────
    if uid:
        st.markdown("---")
        st.markdown("""
        <div style="font-size:1.1rem; font-weight:800; color:#0f172a; margin-bottom:0.8rem;">
            📊 Application Tracker
        </div>""", unsafe_allow_html=True)
        _render_tracker(uid)

    # ── Footer ────────────────────────────────────────────────────────────
    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown("""
    <div style="text-align:center; color:#94a3b8; font-size:0.75rem; padding:1rem;">
        🤖 Powered by AI Resume Analyzer &nbsp;·&nbsp;
        Jobs sourced from LinkedIn, Remotive &amp; curated listings &nbsp;·&nbsp;
        Scores update when you re-upload your resume
    </div>""", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Streamlit page config (when run directly)
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    st.set_page_config(
        page_title="Job Recommendations — AI Resume Analyzer",
        page_icon="🎯",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    show_job_recommendations()
