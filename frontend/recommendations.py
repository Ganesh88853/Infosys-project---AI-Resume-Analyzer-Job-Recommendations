"""
recommendations.py — Job Recommendations Page
================================================
File: frontend/recommendations.py

Full job recommendations UI with:
    - Auto-populated skills from latest resume analysis
    - Manual skill input + location filter
    - Source indicator (Remotive API / Curated)
    - Job cards with match percentage, company, location, links
    - Save/refresh recommendations
    - Saved recommendations from database
    - Navigation to analysis page
"""

import streamlit as st

from backend.auth import is_logged_in
from backend.job_scraper import search_jobs, get_job_recommendations, get_saved_recommendations
from utils.helpers import format_date, get_score_color


# ===========================================================================
# HTML Helpers
# ===========================================================================

def _job_card(job: dict, index: int) -> str:
    """Render a styled job card with Apply button."""
    import html as _html

    match = job.get("match_percentage", 0)
    color = get_score_color(match)
    title = _html.escape(str(job.get("job_title", "Software Engineer")))
    company = _html.escape(str(job.get("company_name", "N/A")))

    # Fix: location sometimes contains the job title — detect and fall back
    raw_loc = str(job.get("location", "Remote")).strip()
    if raw_loc == title or not raw_loc:
        raw_loc = "Remote"
    location = _html.escape(raw_loc)

    description = _html.escape(str(job.get("description", "") or job.get("full_description", ""))[:180])
    url = job.get("job_url", "") or ""

    # Match badge
    if match >= 70:
        badge_bg = "#22c55e"
        badge_label = "Strong Match"
    elif match >= 45:
        badge_bg = "#3b82f6"
        badge_label = "Good Match"
    else:
        badge_bg = "#94a3b8"
        badge_label = "Partial Match"

    # Description HTML
    desc_html = ""
    if description:
        if len(str(job.get("description", "") or job.get("full_description", ""))) > 180:
            description += "..."
        desc_html = f'<p style="color:#6b7280; font-size:0.85rem; margin:0.5rem 0; line-height:1.5;">{description}</p>'

    # Links — View Job + Apply button
    links_html = ""
    if url and url != "#":
        escaped_url = _html.escape(url)
        links_html = f'''<div style="margin-top:10px; display:flex; gap:10px; align-items:center; flex-wrap:wrap;">
            <a href="{escaped_url}" target="_blank" style="color:#60a5fa; font-size:0.83rem; text-decoration:none; font-weight:600;">&#128269; View Job &#8599;</a>
            <a href="{escaped_url}" target="_blank" style="display:inline-block; background:linear-gradient(135deg,#2563eb,#1d4ed8); color:white; font-size:0.8rem; font-weight:700; padding:6px 18px; border-radius:8px; text-decoration:none; border:none; cursor:pointer; transition:all 0.2s;">&#9989; Apply Now</a>
        </div>'''

    return f'''<div style="background:linear-gradient(135deg,#f0f9ff,#eff6ff); border:1.5px solid #bae6fd; border-radius:14px; padding:1.3rem 1.5rem; margin-bottom:0.8rem;">
        <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:12px; flex-wrap:wrap;">
            <div style="flex:1; min-width:200px;">
                <div style="font-size:1.05rem; font-weight:700; color:#0f2748; margin-bottom:3px;">{title}</div>
                <div style="display:flex; align-items:center; gap:12px; flex-wrap:wrap;">
                    <span style="color:#6b7280; font-size:0.85rem;">&#127970; {company}</span>
                    <span style="color:#6b7280; font-size:0.85rem;">&#128205; {location}</span>
                </div>
                {desc_html}
                {links_html}
            </div>
            <div style="text-align:center; flex-shrink:0;">
                <div style="font-size:1.5rem; font-weight:800; color:{color}; line-height:1.1;">{match:.0f}%</div>
                <div style="background:{badge_bg}; color:white; font-size:0.7rem; font-weight:600; padding:3px 10px; border-radius:20px; margin-top:4px; white-space:nowrap;">{badge_label}</div>
            </div>
        </div>
    </div>'''



def _source_badge(source: str) -> str:
    """Render a data source indicator badge."""
    source_map = {
        "remotive":         ("&#127760;", "Remotive API", "#22c55e"),
        "adzuna":           ("&#128269;", "Adzuna API", "#3b82f6"),
        "adzuna+remotive":  ("&#127760;", "Remotive + Adzuna", "#60a5fa"),
        "curated":          ("&#9889;", "Curated Database", "#3b82f6"),
        "fallback":         ("&#9889;", "Curated Database", "#3b82f6"),
    }
    icon, label, color = source_map.get(source.lower(), ("&#128269;", source, "#94a3b8"))
    return f"""
    <span style="
        display:inline-flex; align-items:center; gap:6px;
        background:{color}18; color:{color};
        border:1px solid {color}40;
        padding:4px 14px; border-radius:20px;
        font-size:0.82rem; font-weight:600;
    ">{icon} {label}</span>
    """


# ===========================================================================
# Main Page
# ===========================================================================

def show():
    """Render the Job Recommendations page."""

    # ── Auth guard ────────────────────────────────────────────────
    if not is_logged_in():
        st.warning("Please log in to view job recommendations.")
        st.session_state.current_page = "login"
        st.rerun()
        return

    user_id = st.session_state.get("user_id")

    # ── Header ────────────────────────────────────────────────────
    st.markdown("""
    <div style="
        background: linear-gradient(135deg, #06b6d4 0%, #60a5fa 50%, #3b82f6 100%);
        padding: 2.2rem 1.5rem;
        border-radius: 14px;
        margin-bottom: 2rem;
        text-align: center;
        color: white;
        animation: fadeInUp 0.5s ease-out;
    ">
        <h1 style="font-size:2rem; font-weight:800; margin:0; letter-spacing:-0.02em;">
            &#128188; Job Recommendations
        </h1>
        <p style="font-size:1rem; opacity:0.9; margin-top:0.4rem;">
            Discover job openings matched to your skills
        </p>
    </div>
    """, unsafe_allow_html=True)

    # ── Auto-populate skills from session ────────────────────────
    session_skills = st.session_state.get("analysis_skills", [])
    default_skills = ", ".join(session_skills) if session_skills else ""

    # ── Search Controls ───────────────────────────────────────────
    with st.container():
        st.markdown("""
        <div style="
            background: #ffffff; border: 1.5px solid #bae6fd;
            border-radius:14px; padding:1.5rem;
            margin-bottom:1rem;
        ">
            <h3 style="color: #0f2748; font-size:1rem; font-weight:700; margin:0 0 1rem;">
                &#128269; Search Filters
            </h3>
        </div>
        """, unsafe_allow_html=True)

        ctrl1, ctrl2 = st.columns([3, 1])

        with ctrl1:
            skills_input = st.text_input(
                "&#9889; Skills (comma-separated)",
                value=default_skills,
                placeholder="e.g. Python, Machine Learning, SQL, AWS",
                key="rec_skills_input",
                help="Skills are auto-populated from your latest resume analysis. You can also type manually.",
            )

        with ctrl2:
            location_input = st.text_input(
                "&#128205; Location",
                placeholder="e.g. Remote",
                key="rec_location_input",
                help="Leave blank for remote/worldwide jobs.",
            )

        if session_skills and not default_skills == skills_input:
            st.markdown(
                f'<div style="color: #6b7280; font-size:0.82rem; margin-top:-8px;">'
                f'&#9889; Auto-populated from your resume analysis: '
                f'<strong style="color:#93c5fd;">{", ".join(session_skills[:5])}</strong>'
                f'{"..." if len(session_skills) > 5 else ""}</div>',
                unsafe_allow_html=True,
            )
        elif not session_skills:
            st.markdown(
                '<div style="color:#f59e0b; font-size:0.82rem; margin-top:-8px;">'
                '&#9888; No skills from analysis found. '
                '<a href="#" style="color:#60a5fa;">Analyze your resume</a> first, or enter skills manually.</div>',
                unsafe_allow_html=True,
            )

        search_col, refresh_col = st.columns([3, 1])
        with search_col:
            search_btn = st.button(
                "&#128269;  Find Jobs",
                use_container_width=True,
                key="rec_search_btn",
            )

    # ── Handle Search ─────────────────────────────────────────────
    if search_btn:
        raw_skills = skills_input.strip()
        if not raw_skills:
            st.warning("Please enter at least one skill to search for jobs.")
            return

        skills_list = [s.strip() for s in raw_skills.split(",") if s.strip()]
        location = location_input.strip()

        with st.spinner("🔍 Searching LinkedIn, Remotive and curated jobs..."):
            try:
                raw = search_jobs(
                    skills=skills_list,
                    job_title="",
                    location=location if location else "Remote",
                    user_id=user_id or "",
                    limit=50,
                    use_cache=True,
                )
                # search_jobs returns a dict with "jobs", "source", "count" etc.
                jobs_found = raw.get("jobs", [])
                result = {
                    "success": True,
                    "jobs": jobs_found,
                    "source": raw.get("source", "curated"),
                    "count": len(jobs_found),
                    "message": f"Found {len(jobs_found)} matching jobs.",
                }
            except Exception as exc:
                # Graceful fallback: load any previously saved jobs for this user
                saved = get_job_recommendations(user_id or "", limit=50) if user_id else []
                if saved:
                    result = {
                        "success": True,
                        "jobs": saved,
                        "source": "saved",
                        "count": len(saved),
                        "message": f"Loaded {len(saved)} saved jobs (live search unavailable).",
                    }
                else:
                    result = {
                        "success": False,
                        "jobs": [],
                        "source": "none",
                        "count": 0,
                        "message": f"Search failed: {exc}. Please try again.",
                    }


        if result["success"]:
            st.session_state["job_results"] = result
            st.session_state["job_skills_used"] = skills_list
        else:
            st.error(result["message"])

    # ── Display Job Results ───────────────────────────────────────
    job_data = st.session_state.get("job_results")

    if job_data and job_data["jobs"]:
        st.divider()

        jobs = job_data["jobs"]
        source = job_data.get("source", "unknown")
        skills_used = st.session_state.get("job_skills_used", [])

        # Results header
        results_col, badge_col = st.columns([3, 1])
        with results_col:
            st.markdown(f"""
            <h2 style="color: #0f2748; font-size:1.2rem; font-weight:700; margin:0 0 0.5rem;">
                &#128203; {len(jobs)} Jobs Found
            </h2>
            """, unsafe_allow_html=True)
        with badge_col:
            st.markdown(
                f'<div style="padding-top:8px;">{_source_badge(source)}</div>',
                unsafe_allow_html=True,
            )

        # Skills used summary
        if skills_used:
            badges = " ".join(
                f'<span style="display:inline-block; background:#60a5fa18; '
                f'color:#93c5fd; border:1px solid #60a5fa30; '
                f'padding:3px 10px; border-radius:20px; font-size:0.78rem; margin:2px;">'
                f'{s}</span>'
                for s in skills_used[:8]
            )
            st.markdown(
                f'<div style="margin-bottom:1rem;">{badges}</div>',
                unsafe_allow_html=True,
            )

        # Sorting & filtering controls
        sort_col, filter_col = st.columns([2, 1])
        with sort_col:
            sort_by = st.selectbox(
                "Sort by",
                ["Match %  (High → Low)", "Match %  (Low → High)"],
                key="rec_sort",
                label_visibility="collapsed",
            )
        with filter_col:
            min_match = st.slider(
                "Min match %",
                min_value=0,
                max_value=100,
                value=0,
                step=10,
                key="rec_min_match",
                label_visibility="collapsed",
            )

        # Apply sort & filter
        filtered_jobs = [j for j in jobs if j.get("match_percentage", 0) >= min_match]
        if sort_by.startswith("Match %  (Low"):
            filtered_jobs = sorted(filtered_jobs, key=lambda x: x.get("match_percentage", 0))
        else:
            filtered_jobs = sorted(filtered_jobs, key=lambda x: x.get("match_percentage", 0), reverse=True)

        if not filtered_jobs:
            st.info(f"No jobs match the {min_match}% minimum threshold. Try lowering the filter.")
        else:
            for i, job in enumerate(filtered_jobs):
                st.markdown(_job_card(job, i), unsafe_allow_html=True)

    elif job_data and not job_data["jobs"]:
        st.info("No jobs found for those skills. Try different or more general keywords.")

    # ── Saved Recommendations from DB ─────────────────────────────
    if not job_data:
        st.divider()
        saved_jobs = get_saved_recommendations(user_id)

        if saved_jobs:
            st.markdown("""
            <h2 style="color: #0f2748; font-size:1.2rem; font-weight:700; margin-bottom:1rem;">
                &#128190; Previously Saved Recommendations
            </h2>
            """, unsafe_allow_html=True)

            for i, job in enumerate(saved_jobs):
                st.markdown(_job_card(job, i), unsafe_allow_html=True)

        else:
            # Empty state
            st.markdown("""
            <div style="
                background: #ffffff; border:2px dashed #334155;
                border-radius:14px; padding:3rem; text-align:center;
            ">
                <div style="font-size:3rem; margin-bottom:1rem; opacity:0.5;">&#128188;</div>
                <h3 style="color: #0f2748; margin:0 0 0.5rem;">No Jobs Found Yet</h3>
                <p style="color: #6b7280; margin:0; font-size:0.9rem;">
                    Enter your skills above and click Find Jobs,<br/>
                    or analyze your resume to auto-populate skills.
                </p>
            </div>
            """, unsafe_allow_html=True)

            st.markdown("<div style='height:0.5rem;'></div>", unsafe_allow_html=True)
            col_l, col_c, col_r = st.columns([1, 1, 1])
            with col_c:
                if st.button("&#129504;  Analyze My Resume", use_container_width=True, key="rec_go_analysis"):
                    st.session_state.current_page = "analysis"
                    st.rerun()
