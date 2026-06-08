"""
skills_gap_page.py — Skills Gap Analysis Frontend
===================================================
File: frontend/skills_gap_page.py

Interactive UI for the full skills gap analysis pipeline.

Features:
    - Role selector (7 industry roles)
    - Career level and industry selector
    - Auto-loads resume text from session state
    - 4 result tabs:
        Overview → Existing Skills → Missing Skills → Recommendations
    - Per-skill learning resource cards with free/paid badges
    - Priority score progress bars
    - Radar-style coverage summary
    - Actionable "Start Learning" call-to-action cards
    - Light sky-blue theme (matches app palette, zero purple/black)
"""

import html
import streamlit as st

from backend.auth import is_logged_in
from backend.skills_gap import (
    analyze_skills_gap,
    INDUSTRY_BENCHMARKS,
)
from utils.database import get_user_by_id
from backend.resume_parser import extract_resume_text
import os


# ===========================================================================
# Color Palette (matches app-wide light blue theme)
# ===========================================================================
C = {
    "blue":    "#2563eb",
    "sky":     "#0284c7",
    "cyan":    "#0891b2",
    "teal":    "#0d9488",
    "emerald": "#059669",
    "amber":   "#d97706",
    "rose":    "#e11d48",
    "navy":    "#0f2748",
    # light tints
    "blue_t":    "#dbeafe",
    "sky_t":     "#e0f2fe",
    "cyan_t":    "#cffafe",
    "teal_t":    "#ccfbf1",
    "emerald_t": "#d1fae5",
    "amber_t":   "#fef3c7",
    "rose_t":    "#ffe4e6",
}

IMPORTANCE_CONFIG = {
    "Critical": {"color": C["rose"],    "tint": C["rose_t"],    "icon": "🔴", "bar_pct": 100},
    "High":     {"color": C["amber"],   "tint": C["amber_t"],   "icon": "🟠", "bar_pct": 75},
    "Medium":   {"color": C["sky"],     "tint": C["sky_t"],     "icon": "🔵", "bar_pct": 50},
    "Low":      {"color": C["teal"],    "tint": C["teal_t"],    "icon": "🟢", "bar_pct": 25},
}

PRIORITY_CONFIG = {
    "Immediate":   {"color": C["rose"],    "tint": C["rose_t"]},
    "Short-term":  {"color": C["amber"],   "tint": C["amber_t"]},
    "Long-term":   {"color": C["emerald"], "tint": C["emerald_t"]},
}

ROLE_LABELS = {
    "software_engineer":     "💻 Software Engineer",
    "data_scientist":        "📊 Data Scientist",
    "full_stack_developer":  "🌐 Full Stack Developer",
    "devops_engineer":       "⚙️ DevOps Engineer",
    "ai_engineer":           "🤖 AI / ML Engineer",
    "cybersecurity_analyst": "🔒 Cybersecurity Analyst",
    "product_manager":       "📋 Product Manager",
}


# ===========================================================================
# HTML Helpers
# ===========================================================================

def _gradient_header(icon, title, subtitle,
                     grad="linear-gradient(135deg,#1d4ed8 0%,#0284c7 50%,#0891b2 100%)"):
    safe_title = html.escape(str(title))
    safe_subtitle = html.escape(str(subtitle))
    return (
        f'<div style="background:{grad}; padding:2.5rem 2rem; border-radius:20px; margin-bottom:2rem; text-align:center; color:white; box-shadow:0 8px 32px rgba(2,132,199,0.28); animation:fadeInUp 0.5s ease-out;">'
        f'<div style="font-size:2.8rem; margin-bottom:0.4rem;">{icon}</div>'
        f'<h1 style="font-size:2rem; font-weight:900; margin:0; letter-spacing:-0.03em;">{safe_title}</h1>'
        f'<p style="font-size:1rem; opacity:0.95; margin-top:0.5rem; font-weight:400;">{safe_subtitle}</p>'
        f'</div>'
    )


def _section_header(icon, title, color="#0284c7"):
    safe_title = html.escape(str(title))
    return (
        f'<div style="display:flex; align-items:center; gap:12px; margin:2rem 0 1rem; padding:0.85rem 1.1rem; background:linear-gradient(135deg,{color}10,{color}05); border-radius:12px; border-left:4px solid {color}; box-shadow:0 1px 6px {color}12;">'
        f'<span style="font-size:1.5rem;">{icon}</span>'
        f'<h3 style="margin:0; color:{C["navy"]}; font-size:1.1rem; font-weight:800;">{safe_title}</h3>'
        f'</div>'
    )


def _summary_card(icon, label, value, color, tint):
    safe_label = html.escape(str(label))
    safe_value = html.escape(str(value))
    return (
        f'<div style="background:{tint}; border:1.5px solid {color}40; border-top:4px solid {color}; border-radius:14px; padding:1.2rem; text-align:center; box-shadow:0 2px 10px {color}12;">'
        f'<div style="font-size:1.8rem; margin-bottom:6px;">{icon}</div>'
        f'<div style="color:{C["navy"]}; font-size:1.4rem; font-weight:900; line-height:1.1;">{safe_value}</div>'
        f'<div style="color:#64748b; font-size:0.75rem; font-weight:700; text-transform:uppercase; letter-spacing:0.6px; margin-top:5px;">{safe_label}</div>'
        f'</div>'
    )


def _strip_html(text: str) -> str:
    """Remove HTML tags from a string so it is safe to embed inside HTML attributes."""
    import re as _re
    if not isinstance(text, str):
        return str(text) if text else ""
    # Remove HTML tags
    clean = _re.sub(r"<[^>]+>", "", text)
    # Collapse whitespace
    return clean.strip()


def _safe_resources(resources) -> list[dict]:
    """
    Normalise the learning_resources field which can arrive in 3 forms:
      1. list[dict]  — correct: [{"name": ..., "url": ..., "free": ...}]
      2. list[str]   — LLM returned skill names as strings
      3. list        — mixed; some items are HTML strings or None
    Returns a clean list of dicts with name / url / free keys.
    """
    if not isinstance(resources, list):
        return []
    result = []
    for r in resources:
        if isinstance(r, dict):
            name = _strip_html(str(r.get("name", "")))
            url  = str(r.get("url",  "#") or "#")
            free = bool(r.get("free", True))
            # Skip if name is empty or is a raw HTML fragment
            if name and not name.startswith("<"):
                result.append({"name": name, "url": url, "free": free})
        elif isinstance(r, str) and r.strip():
            # Plain string — use it as the label, no URL
            clean = _strip_html(r)
            if clean:
                result.append({"name": clean, "url": "#", "free": True})
    return result


def _skill_badge(skill, color, tint, text_color):
    # Strip any HTML that leaked from the LLM before embedding in a span
    safe_skill = _strip_html(str(skill)) if skill else ""
    if not safe_skill or safe_skill.startswith("<"):
        return ""
    return (
        f'<span style="display:inline-block; background:{tint}; color:{text_color}; '
        f'border:1.5px solid {color}50; padding:5px 14px; border-radius:20px; '
        f'font-size:0.84rem; font-weight:700; margin:3px 4px; '
        f'box-shadow:0 1px 3px {color}20;">{safe_skill}</span>'
    )


def _priority_bar(score, color):
    return (
        f'<div style="background:#e0f2fe; border-radius:6px; height:8px; margin-top:6px; overflow:hidden;">'
        f'<div style="width:{score}%; height:100%; background:{color}; border-radius:6px; transition:width 0.4s ease;"></div>'
        f'</div>'
        f'<div style="color:#64748b; font-size:0.72rem; font-weight:600; margin-top:3px;">Priority Score: {score}/100</div>'
    )


def _resource_pill(name, url, free):
    badge_bg  = "#d1fae5" if free else "#fef3c7"
    badge_txt = "#065f46" if free else "#78350f"
    badge_lbl = "Free" if free else "Paid"
    return (
        f'<a href="{url}" target="_blank" style="display:inline-flex; align-items:center; '
        f'gap:6px; background:#ffffff; border:1.5px solid #bae6fd; border-radius:10px; '
        f'padding:5px 12px; font-size:0.82rem; font-weight:600; color:{C["sky"]}; '
        f'text-decoration:none; margin:3px 3px;">'
        f'{name}'
        f'<span style="background:{badge_bg}; color:{badge_txt}; font-size:0.68rem; '
        f'font-weight:800; padding:1px 7px; border-radius:10px;">{badge_lbl}</span>'
        f'</a>'
    )


def _missing_skill_card(item):
    imp    = item.get("importance", "Medium")
    cfg    = IMPORTANCE_CONFIG.get(imp, IMPORTANCE_CONFIG["Medium"])
    score  = item.get("priority_score", 50)
    resources = _safe_resources(item.get("learning_resources", []))

    resource_html = " ".join(
        _resource_pill(r["name"], r["url"], r["free"])
        for r in resources[:3]
    )

    skill_name = html.escape(str(item.get('skill', '')))
    industry_demand = html.escape(str(item.get('industry_demand', '')))
    time_to_learn = html.escape(str(item.get('time_to_learn', '4-8 weeks')))
    category = html.escape(str(item.get('category', 'technical')))

    fallback_resource = '<span style="color:#94a3b8; font-size:0.82rem;">Search online for tutorials</span>'

    return (
        f'<div style="background:#ffffff; border:1.5px solid {cfg["color"]}30; border-left:5px solid {cfg["color"]}; border-radius:14px; padding:1.2rem 1.5rem; margin-bottom:1rem; box-shadow:0 2px 12px {cfg["color"]}10;">'
        f'<div style="display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:8px; margin-bottom:0.5rem;">'
        f'<div style="display:flex; align-items:center; gap:10px;">'
        f'<span style="font-size:1.3rem;">{cfg["icon"]}</span>'
        f'<span style="color:{C["navy"]}; font-size:1rem; font-weight:800;">{skill_name}</span>'
        f'<span style="background:{cfg["tint"]}; color:{cfg["color"]}; font-size:0.72rem; font-weight:800; padding:2px 10px; border-radius:10px; border:1px solid {cfg["color"]}40;">{imp}</span>'
        f'</div>'
        f'<span style="background:#e0f2fe; color:{C["sky"]}; font-size:0.72rem; font-weight:700; padding:2px 10px; border-radius:10px; text-transform:capitalize;">{category}</span>'
        f'</div>'
        f'<p style="color:#374151; font-size:0.87rem; margin:4px 0 8px; line-height:1.6;">{industry_demand}</p>'
        f'<p style="color:#64748b; font-size:0.83rem; margin:0 0 8px; font-style:italic;">⏱ {time_to_learn}</p>'
        f'{_priority_bar(score, cfg["color"])}'
        f'<div style="margin-top:10px;">'
        f'<div style="color:#64748b; font-size:0.75rem; font-weight:700; text-transform:uppercase; letter-spacing:0.5px; margin-bottom:5px;">📚 Learning Resources</div>'
        f'{resource_html if resource_html else fallback_resource}'
        f'</div>'
        f'</div>'
    )


def _recommendation_card(item, index):
    pri    = item.get("priority", "Short-term")
    cfg    = PRIORITY_CONFIG.get(pri, PRIORITY_CONFIG["Short-term"])
    score  = item.get("priority_score", 60)
    resources = _safe_resources(item.get("learning_resources", []))

    resource_html = " ".join(
        _resource_pill(r["name"], r["url"], r["free"])
        for r in resources[:2]
    )

    skill_name = html.escape(str(item.get('skill', '')))
    reason = html.escape(str(item.get('reason', '')))
    time_to_learn = html.escape(str(item.get('time_to_learn', '4-8 weeks')))
    synergy = html.escape(str(item.get('synergy', 'Builds on existing skills')))

    return (
        f'<div style="background:#ffffff; border:1.5px solid {cfg["color"]}25; border-top:4px solid {cfg["color"]}; border-radius:14px; padding:1.2rem 1.5rem; margin-bottom:1rem; box-shadow:0 2px 12px {cfg["color"]}10;">'
        f'<div style="display:flex; align-items:flex-start; justify-content:space-between; gap:8px; margin-bottom:0.6rem;">'
        f'<div>'
        f'<span style="background:{C["blue_t"]}; color:{C["navy"]}; font-size:0.75rem; font-weight:800; padding:2px 8px; border-radius:6px; margin-right:8px;">#{index + 1}</span>'
        f'<span style="color:{C["navy"]}; font-size:1rem; font-weight:800;">{skill_name}</span>'
        f'</div>'
        f'<span style="background:{cfg["tint"]}; color:{cfg["color"]}; font-size:0.72rem; font-weight:800; padding:3px 12px; border-radius:10px; white-space:nowrap;">{pri}</span>'
        f'</div>'
        f'<p style="color:#374151; font-size:0.87rem; margin:4px 0 6px; line-height:1.6;">💡 {reason}</p>'
        f'<div style="display:flex; gap:12px; flex-wrap:wrap; margin-bottom:8px;">'
        f'<span style="color:#64748b; font-size:0.8rem; font-weight:600;">⏱ {time_to_learn}</span>'
        f'<span style="color:#64748b; font-size:0.8rem; font-weight:600;">🔗 {synergy}</span>'
        f'</div>'
        f'{_priority_bar(score, cfg["color"])}'
        f'<div style="margin-top:10px;">{resource_html}</div>'
        f'</div>'
    )


# ===========================================================================
# Tab Renderers
# ===========================================================================

def _render_overview(data):
    summary = data.get("summary", {})

    # ── 4 summary metric cards ────────────────────────────────────────────
    c1, c2, c3, c4 = st.columns(4)
    cards = [
        (c1, "✅", "Skills You Have",    summary.get("total_existing_skills", 0),  C["emerald"], C["emerald_t"]),
        (c2, "⚠️", "Skills Gap",         summary.get("total_missing_skills", 0),   C["amber"],   C["amber_t"]),
        (c3, "🎯", "Recommendations",    summary.get("total_recommendations", 0),  C["sky"],     C["sky_t"]),
        (c4, "📊", "Coverage %",         f"{summary.get('skills_coverage_pct',0)}%", C["blue"],  C["blue_t"]),
    ]
    for col, icon, label, value, color, tint in cards:
        col.markdown(_summary_card(icon, label, str(value), color, tint), unsafe_allow_html=True)

    # ── Coverage progress bar ─────────────────────────────────────────────
    pct = summary.get("skills_coverage_pct", 0)
    bar_color = C["emerald"] if pct >= 70 else C["amber"] if pct >= 40 else C["rose"]

    career_readiness = html.escape(str(summary.get('career_readiness', 'Developing')))
    top_gap_area = html.escape(str(summary.get('top_gap_area', 'Technical')))
    target_role = html.escape(str(summary.get('target_role', '')))

    coverage_html = (
        f'<div style="background:#ffffff; border:1.5px solid #bae6fd; border-radius:14px; padding:1.4rem 1.8rem; margin:1.5rem 0; box-shadow:0 2px 12px rgba(37,99,235,0.08);">'
        f'<div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">'
        f'<span style="color:{C["navy"]}; font-weight:800; font-size:1rem;">📈 Industry Skills Coverage</span>'
        f'<span style="color:{bar_color}; font-weight:900; font-size:1.3rem;">{pct}%</span>'
        f'</div>'
        f'<div style="background:#e0f2fe; border-radius:8px; height:14px; overflow:hidden;">'
        f'<div style="width:{pct}%; height:100%; background:linear-gradient(90deg,{C["sky"]},{bar_color}); border-radius:8px; transition:width 0.6s ease;"></div>'
        f'</div>'
        f'<div style="display:grid; grid-template-columns:repeat(3,1fr); gap:12px; margin-top:1.2rem;">'
        f'<div style="text-align:center;">'
        f'<div style="color:{C["navy"]}; font-weight:800; font-size:0.95rem;">{career_readiness}</div>'
        f'<div style="color:#64748b; font-size:0.72rem; font-weight:600; text-transform:uppercase;">Career Readiness</div>'
        f'</div>'
        f'<div style="text-align:center;">'
        f'<div style="color:{C["rose"]}; font-weight:800; font-size:0.95rem;">{top_gap_area}</div>'
        f'<div style="color:#64748b; font-size:0.72rem; font-weight:600; text-transform:uppercase;">Biggest Gap Area</div>'
        f'</div>'
        f'<div style="text-align:center;">'
        f'<div style="color:{C["sky"]}; font-weight:800; font-size:0.95rem;">{target_role}</div>'
        f'<div style="color:#64748b; font-size:0.72rem; font-weight:600; text-transform:uppercase;">Target Role</div>'
        f'</div>'
        f'</div>'
        f'</div>'
    )
    st.markdown(coverage_html, unsafe_allow_html=True)

    # ── Overall assessment ────────────────────────────────────────────────
    st.markdown(_section_header("🔍", "AI Assessment", C["sky"]), unsafe_allow_html=True)
    assessment = summary.get("overall_assessment", "")
    if assessment:
        safe_assessment = html.escape(str(assessment))
        assessment_html = (
            f'<div style="background:#f0f9ff; border:1.5px solid #bae6fd; border-left:5px solid {C["sky"]}; border-radius:14px; padding:1.3rem 1.5rem;">'
            f'<p style="color:{C["navy"]}; margin:0; font-size:0.97rem; line-height:1.8; font-weight:500;">{safe_assessment}</p>'
            f'</div>'
        )
        st.markdown(assessment_html, unsafe_allow_html=True)


def _render_existing_skills(existing):
    cat_config = [
        ("technical_skills",  "⚡", "Technical Skills",  C["blue"],    C["blue_t"],    "#1e40af"),
        ("soft_skills",       "🤝", "Soft Skills",       C["emerald"], C["emerald_t"], "#064e3b"),
        ("certifications",    "🏆", "Certifications",    C["amber"],   C["amber_t"],   "#78350f"),
        ("tools",             "🔧", "Tools",             C["cyan"],    C["cyan_t"],    "#155e75"),
        ("frameworks",        "📦", "Frameworks",        C["teal"],    C["teal_t"],    "#134e4a"),
    ]

    has_any = False
    for key, icon, label, color, tint, txt_color in cat_config:
        skills = existing.get(key, [])
        # Filter out any HTML strings that leaked from the LLM
        clean_skills = [s for s in skills if isinstance(s, str)
                        and s.strip() and not s.strip().startswith("<")]
        if not clean_skills:
            continue
        has_any = True
        st.markdown(_section_header(icon, f"{label} ({len(clean_skills)})", color),
                    unsafe_allow_html=True)
        badges = " ".join(_skill_badge(s, color, tint, txt_color) for s in clean_skills)
        badges_html = (
            f'<div style="background:{tint}; border:1.5px solid {color}25; border-radius:14px; padding:1.2rem 1.5rem; margin-bottom:0.5rem; line-height:2.6;">{badges}</div>'
        )
        st.markdown(badges_html, unsafe_allow_html=True)

    if not has_any:
        st.info("No skills were extracted. Ensure your resume has clear skills sections.")


def _render_missing_skills(missing):
    if not missing:
        st.success("🎉 No significant skill gaps found for your target role!")
        return

    # Group by importance
    order   = ["Critical", "High", "Medium", "Low"]
    grouped = {imp: [] for imp in order}
    for item in missing:
        imp = item.get("importance", "Medium")
        grouped.setdefault(imp, []).append(item)

    for imp in order:
        items = grouped.get(imp, [])
        if not items:
            continue
        cfg = IMPORTANCE_CONFIG[imp]
        st.markdown(_section_header(cfg["icon"], f"{imp} — {len(items)} skill(s)", cfg["color"]),
                    unsafe_allow_html=True)
        for item in items:
            st.markdown(_missing_skill_card(item), unsafe_allow_html=True)


def _render_recommendations(recommendations):
    if not recommendations:
        st.info("No recommendations generated yet.")
        return

    # Split into priority buckets
    buckets = {"Immediate": [], "Short-term": [], "Long-term": []}
    for rec in recommendations:
        p = rec.get("priority", "Short-term")
        buckets.setdefault(p, []).append(rec)

    for pri, items in buckets.items():
        if not items:
            continue
        cfg = PRIORITY_CONFIG.get(pri, PRIORITY_CONFIG["Short-term"])
        st.markdown(_section_header("🎯", f"{pri} — {len(items)} skill(s)", cfg["color"]),
                    unsafe_allow_html=True)
        for idx, item in enumerate(items):
            global_idx = recommendations.index(item)
            st.markdown(_recommendation_card(item, global_idx), unsafe_allow_html=True)

    # CTA
    st.divider()
    cta_html = (
        f'<div style="background:linear-gradient(135deg,#1d4ed8 0%,#0284c7 50%,#0891b2 100%); border-radius:16px; padding:1.8rem 2rem; text-align:center; color:white; box-shadow:0 6px 24px rgba(2,132,199,0.25);">'
        f'<div style="font-size:2rem; margin-bottom:0.5rem;">🚀</div>'
        f'<h3 style="margin:0 0 0.4rem; font-size:1.2rem; font-weight:800;">Ready to Start Learning?</h3>'
        f'<p style="margin:0; opacity:0.92; font-size:0.92rem;">Focus on <strong>Immediate</strong> priorities first, then progress through Short-term and Long-term goals.</p>'
        f'</div>'
    )
    st.markdown(cta_html, unsafe_allow_html=True)


# ===========================================================================
# Main Page
# ===========================================================================

def show():
    if not is_logged_in():
        st.warning("Please log in to access Skills Gap Analysis.")
        st.session_state.current_page = "login"
        st.rerun()
        return

    user_id = st.session_state.get("user_id")

    # ── Header ────────────────────────────────────────────────────────────
    st.markdown(_gradient_header(
        "🔍", "Skills Gap Analysis",
        "Discover what you need to learn to reach your career goals",
        "linear-gradient(135deg,#1d4ed8 0%,#0284c7 55%,#059669 100%)"
    ), unsafe_allow_html=True)

    # ── Resume check ──────────────────────────────────────────────────────
    session_text = st.session_state.get("extracted_text", "")
    user_data    = get_user_by_id(user_id) or {}
    resume_path  = user_data.get("resume_path", "")
    has_file     = bool(resume_path and os.path.exists(str(resume_path)))
    has_text     = bool(session_text and session_text.strip())

    if not has_file and not has_text:
        no_resume_html = (
            f'<div style="background:linear-gradient(135deg,#f0f9ff,#e0f2fe); border:2px dashed #7dd3fc; border-radius:18px; padding:3rem; text-align:center;">'
            f'<div style="font-size:3.5rem; margin-bottom:1rem;">📄</div>'
            f'<h3 style="color:{C["navy"]}; margin:0 0 0.5rem; font-weight:800;">No Resume Found</h3>'
            f'<p style="color:#64748b; margin:0;">Upload your resume first to run the skills gap analysis.</p>'
            f'</div>'
        )
        st.markdown(no_resume_html, unsafe_allow_html=True)
        if st.button("📤  Upload Resume →", use_container_width=False, key="sgp_go_upload"):
            st.session_state.current_page = "upload"
            st.rerun()
        return

    # ── Configuration Panel ───────────────────────────────────────────────
    config_html = (
        f'<div style="background:#ffffff; border:1.5px solid #bae6fd; border-radius:16px; padding:1.5rem 1.8rem; margin-bottom:1.5rem; box-shadow:0 2px 12px rgba(37,99,235,0.08);">'
        f'<div style="color:{C["navy"]}; font-weight:800; font-size:1rem; margin-bottom:0.3rem;">⚙️ Analysis Configuration</div>'
        f'<div style="color:#64748b; font-size:0.85rem;">Choose your target role and experience level for a personalized gap analysis.</div>'
        f'</div>'
    )
    st.markdown(config_html, unsafe_allow_html=True)

    col_role, col_level, col_industry = st.columns(3)

    with col_role:
        role_key = st.selectbox(
            "🎯 Target Role",
            options=list(ROLE_LABELS.keys()),
            format_func=lambda k: ROLE_LABELS[k],
            key="sgp_role",
            index=0,
        )

    with col_level:
        career_level = st.selectbox(
            "📈 Career Level",
            ["Junior", "Mid", "Senior", "Lead"],
            index=1,
            key="sgp_level",
        )

    with col_industry:
        industry = st.selectbox(
            "🏢 Industry",
            ["Technology", "Finance", "Healthcare", "E-commerce",
             "Education", "Consulting", "Startup", "Government"],
            key="sgp_industry",
        )

    st.markdown('<div style="height:6px"></div>', unsafe_allow_html=True)

    # ── Run Button ────────────────────────────────────────────────────────
    col_l, col_c, col_r = st.columns([1, 2, 1])
    with col_c:
        run_btn = st.button(
            "🔍  Analyze My Skills Gap",
            use_container_width=True,
            key="sgp_run_btn",
        )

    if run_btn:
        # Extract text if only file is present
        if not has_text and has_file:
            with st.spinner("Reading your resume..."):
                try:
                    with open(resume_path, "rb") as f:
                        file_bytes = f.read()

                    class _Fakefile:
                        def __init__(self, b, n):
                            self._b = b; self.name = n
                        def getvalue(self): return self._b
                        def read(self):    return self._b
                        def seek(self, _): pass

                    ext  = os.path.splitext(str(resume_path))[1].lower()
                    fake = _Fakefile(file_bytes, f"resume{ext}")
                    text, _ = extract_resume_text(fake)
                    st.session_state["extracted_text"] = text
                    session_text = text
                except Exception as exc:
                    st.error(f"Failed to read resume: {exc}")
                    return

        if not session_text or not session_text.strip():
            st.error("Could not extract text from your resume. Please upload a text-based PDF or DOCX.")
            return

        # Run analysis
        progress = st.progress(0, text="Extracting your skills...")
        progress.progress(15, text="Identifying technical skills...")

        result = analyze_skills_gap(
            resume_text=session_text,
            target_role=role_key,
            career_level=career_level,
            industry=industry,
            use_cache=True,
        )

        progress.progress(85, text="Generating recommendations...")
        progress.progress(100, text="Done!")
        progress.empty()

        if result["success"]:
            st.session_state["sgp_result"] = result["data"]
            success_html = (
                f'<div style="background:linear-gradient(135deg,#f0fdf4,#d1fae5); border:1.5px solid #6ee7b7; border-left:5px solid {C["emerald"]}; border-radius:12px; padding:1rem 1.3rem; margin:0.5rem 0;">'
                f'<span style="color:#064e3b; font-weight:700; font-size:1rem;">✅ Analysis complete! {html.escape(str(result["message"]))}</span>'
                f'</div>'
            )
            st.markdown(success_html, unsafe_allow_html=True)
        else:
            st.error(f"❌ {result['message']}")
            return

    # ── Results ────────────────────────────────────────────────────────────
    sgp_data = st.session_state.get("sgp_result")

    if sgp_data:
        existing      = sgp_data.get("existing_skills", {})
        missing       = sgp_data.get("missing_skills", [])
        recommendations = sgp_data.get("recommended_skills", [])
        summary       = sgp_data.get("summary", {})

        # Quick stats strip
        total_existing = sum(len(v) for v in existing.values())
        st.divider()

        tab1, tab2, tab3, tab4 = st.tabs([
            f"📊 Overview",
            f"✅ Your Skills ({total_existing})",
            f"⚠️ Skill Gaps ({len(missing)})",
            f"🎯 Recommendations ({len(recommendations)})",
        ])

        with tab1:
            _render_overview(sgp_data)

        with tab2:
            your_skills_html = (
                f'<p style="color:{C["navy"]}; font-size:0.93rem; font-weight:500; margin-bottom:1rem; line-height:1.7;">'
                f'Your resume contains <strong>{total_existing} recognized skills</strong> across 5 categories. These were extracted using AI analysis of your resume text.'
                f'</p>'
            )
            st.markdown(your_skills_html, unsafe_allow_html=True)
            _render_existing_skills(existing)

        with tab3:
            if missing:
                critical_count = sum(1 for m in missing if m.get("importance") == "Critical")
                critical_html = (
                    f'<div style="background:#fff1f2; border:1.5px solid #fca5a5; border-left:5px solid {C["rose"]}; border-radius:12px; padding:1rem 1.3rem; margin-bottom:1.5rem;">'
                    f'<span style="color:#881337; font-weight:700; font-size:0.95rem;">🔴 {critical_count} Critical gaps identified — address these first for maximum career impact!</span>'
                    f'</div>'
                )
                st.markdown(critical_html, unsafe_allow_html=True)
            _render_missing_skills(missing)

        with tab4:
            _render_recommendations(recommendations)

    else:
        # Empty state
        empty_html = (
            f'<div style="background:linear-gradient(135deg,#f0f9ff,#e0f2fe); border:1.5px dashed #7dd3fc; border-radius:18px; padding:3rem; text-align:center; margin-top:1rem;">'
            f'<div style="font-size:3.5rem; margin-bottom:1rem;">🔍</div>'
            f'<h3 style="color:{C["navy"]}; margin:0 0 0.5rem; font-weight:800;">Ready to Discover Your Gaps?</h3>'
            f'<p style="color:#64748b; margin:0; font-size:0.95rem; line-height:1.7;">Select your target role, career level, and industry above, then click <strong>Analyze My Skills Gap</strong>.</p>'
            f'</div>'
        )
        st.markdown(empty_html, unsafe_allow_html=True)
