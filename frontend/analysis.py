"""
analysis.py — Professional Resume Scoring Dashboard
=====================================================
File: frontend/analysis.py

A premium Streamlit dashboard that presents the multi-dimensional
resume score from backend/resume_scoring.py using Plotly charts,
interactive cards, progress bars, animations, and PDF export.

Sections:
    1. Overall Score Gauge   — Plotly radial gauge + grade chip
    2. Score Breakdown Bars  — Plotly grouped horizontal bar chart
    3. Strength Cards        — Green expandable cards with icons
    4. Weakness Cards        — Amber expandable improvement cards
    5. Skills Visualization  — Plotly radar + bubble scatter chart
    6. Recommendations Panel — Priority-ranked learning action items
    7. Download PDF Report   — One-click HTML-to-PDF export via HTML template

Color Theme: Blue + White Professional
"""

from __future__ import annotations

import os
import json
import base64
import textwrap
from datetime import datetime, timezone

import streamlit as st
import plotly.graph_objects as go
import plotly.express as px

from backend.auth import is_logged_in
from backend.resume_scoring import calculate_scores, WEIGHTS, GRADE_BANDS
from backend.resume_parser import extract_resume_text
from backend.skills_gap import extract_skills
from utils.database import get_user_by_id

# ---------------------------------------------------------------------------
# Design Tokens
# ---------------------------------------------------------------------------
BLUE       = "#1d4ed8"
SKY        = "#0284c7"
CYAN       = "#0891b2"
TEAL       = "#0d9488"
NAVY       = "#0f2748"
EMERALD    = "#059669"
AMBER      = "#d97706"
ROSE       = "#e11d48"
SLATE      = "#475569"

BLUE_T     = "#dbeafe"
SKY_T      = "#e0f2fe"
CYAN_T     = "#cffafe"
TEAL_T     = "#ccfbf1"
EMERALD_T  = "#d1fae5"
AMBER_T    = "#fef3c7"
ROSE_T     = "#ffe4e6"

CHART_COLORS = [BLUE, SKY, CYAN, TEAL, EMERALD, AMBER]
PLOTLY_FONT  = dict(family="Inter, Segoe UI, Arial, sans-serif", color=NAVY)

GRADE_COLOR_MAP = {
    "Outstanding":   EMERALD,
    "Excellent":     "#22c55e",
    "Good":          "#84cc16",
    "Average":       AMBER,
    "Below Average": "#f97316",
    "Weak":          ROSE,
    "Poor":          "#dc2626",
}

COMPONENT_LABELS = {
    "completeness":      "Completeness",
    "content_quality":   "Content Quality",
    "formatting":        "Formatting",
    "keyword_relevance": "Keyword Relevance",
    "experience":        "Experience",
}

COMPONENT_ICONS = {
    "completeness":      "📋",
    "content_quality":   "✍️",
    "formatting":        "📐",
    "keyword_relevance": "🔑",
    "experience":        "💼",
}


# ===========================================================================
# Plotly Chart Builders
# ===========================================================================

def _gauge_chart(score: int, grade: str, grade_color: str) -> go.Figure:
    """Radial gauge — overall resume score."""
    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=score,
        number={
            "font": {"size": 52, "color": NAVY, "family": "Inter, sans-serif"},
            "suffix": "",
        },
        title={
            "text": f"<b>{grade}</b>",
            "font": {"size": 20, "color": grade_color, "family": "Inter, sans-serif"},
        },
        gauge={
            "axis": {
                "range": [0, 100],
                "tickwidth": 1,
                "tickcolor": "#cbd5e1",
                "tickfont": {"size": 12, "color": SLATE},
            },
            "bar": {"color": grade_color, "thickness": 0.22},
            "bgcolor": "white",
            "borderwidth": 0,
            "steps": [
                {"range": [0,  35],  "color": "#fee2e2"},
                {"range": [35, 50],  "color": "#fef3c7"},
                {"range": [50, 65],  "color": "#fef9c3"},
                {"range": [65, 75],  "color": "#d1fae5"},
                {"range": [75, 85],  "color": "#bbf7d0"},
                {"range": [85, 100], "color": "#a7f3d0"},
            ],
            "threshold": {
                "line": {"color": NAVY, "width": 3},
                "thickness": 0.75,
                "value": score,
            },
        },
    ))
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=20, r=20, t=30, b=10),
        height=280,
        font=PLOTLY_FONT,
    )
    return fig


def _breakdown_bar_chart(breakdown: dict) -> go.Figure:
    """Horizontal bar chart — score per component vs max possible."""
    labels   = [f"{COMPONENT_ICONS[k]} {COMPONENT_LABELS[k]}" for k in breakdown]
    scored   = [breakdown[k]["score"]                          for k in breakdown]
    remaining = [breakdown[k]["max"] - breakdown[k]["score"]   for k in breakdown]
    weights  = [f"{int(WEIGHTS[k]*100)}%"                      for k in breakdown]

    fig = go.Figure()

    # Scored portion
    fig.add_trace(go.Bar(
        name="Your Score",
        y=labels,
        x=scored,
        orientation="h",
        marker=dict(
            color=[GRADE_COLOR_MAP.get(breakdown[k]["grade"], SKY) for k in breakdown],
            line=dict(width=0),
        ),
        text=[f"{breakdown[k]['pct']}%" for k in breakdown],
        textposition="inside",
        textfont=dict(color="white", size=13, family="Inter, sans-serif"),
        hovertemplate="<b>%{y}</b><br>Score: %{x} pts<extra></extra>",
    ))

    # Remaining (gap)
    fig.add_trace(go.Bar(
        name="Gap",
        y=labels,
        x=remaining,
        orientation="h",
        marker=dict(color="#e2e8f0", line=dict(width=0)),
        text=[f"/{breakdown[k]['max']} pts ({w})" for k, w in zip(breakdown, weights)],
        textposition="outside",
        textfont=dict(color=SLATE, size=11, family="Inter, sans-serif"),
        hovertemplate="<b>%{y}</b><br>Remaining: %{x} pts<extra></extra>",
    ))

    fig.update_layout(
        barmode="stack",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        showlegend=False,
        height=300,
        margin=dict(l=10, r=120, t=10, b=10),
        xaxis=dict(
            range=[0, max(breakdown[k]["max"] for k in breakdown) + 2],
            showgrid=True,
            gridcolor="#f1f5f9",
            tickfont=dict(size=11, color=SLATE),
            title="Points",
        ),
        yaxis=dict(
            tickfont=dict(size=12, color=NAVY),
            automargin=True,
        ),
        font=PLOTLY_FONT,
    )
    return fig


def _radar_chart(breakdown: dict) -> go.Figure:
    """Radar / spider chart — all 5 dimensions as percentage."""
    categories = [COMPONENT_LABELS[k] for k in breakdown]
    values     = [breakdown[k]["pct"] for k in breakdown]
    # Close the radar loop
    categories_loop = categories + [categories[0]]
    values_loop     = values + [values[0]]

    fig = go.Figure()
    fig.add_trace(go.Scatterpolar(
        r=values_loop,
        theta=categories_loop,
        fill="toself",
        fillcolor=f"rgba(29,78,216,0.15)",
        line=dict(color=BLUE, width=2.5),
        marker=dict(color=BLUE, size=8),
        name="Your Score",
        hovertemplate="<b>%{theta}</b><br>Score: %{r}%<extra></extra>",
    ))
    # Target line at 80%
    fig.add_trace(go.Scatterpolar(
        r=[80] * len(categories_loop),
        theta=categories_loop,
        mode="lines",
        line=dict(color="#94a3b8", width=1.5, dash="dash"),
        name="Target (80%)",
        hoverinfo="skip",
    ))
    fig.update_layout(
        polar=dict(
            radialaxis=dict(
                visible=True,
                range=[0, 100],
                tickfont=dict(size=10, color=SLATE),
                gridcolor="#e2e8f0",
                linecolor="#e2e8f0",
            ),
            angularaxis=dict(
                tickfont=dict(size=12, color=NAVY),
                gridcolor="#e2e8f0",
                linecolor="#e2e8f0",
            ),
            bgcolor="rgba(0,0,0,0)",
        ),
        paper_bgcolor="rgba(0,0,0,0)",
        showlegend=True,
        legend=dict(
            orientation="h", x=0.5, xanchor="center", y=-0.12,
            font=dict(size=11, color=SLATE),
        ),
        height=360,
        margin=dict(l=30, r=30, t=30, b=50),
        font=PLOTLY_FONT,
    )
    return fig


def _skills_bubble_chart(skills: dict) -> go.Figure:
    """Bubble chart — skills by category with counts."""
    cat_config = [
        ("technical_skills",  "Technical",     BLUE,    26),
        ("soft_skills",       "Soft Skills",   TEAL,    20),
        ("tools",             "Tools",         SKY,     18),
        ("frameworks",        "Frameworks",    EMERALD, 22),
        ("certifications",    "Certifications",AMBER,   16),
    ]
    x_vals, y_vals, sizes, colors, texts, hovers = [], [], [], [], [], []
    import re as _re
    _html_tag = _re.compile(r"<[^>]+>")
    for i, (key, label, color, base_size) in enumerate(cat_config):
        raw_list   = skills.get(key, [])
        # Filter out items that are HTML strings (leaked from LLM)
        skill_list = [
            str(s).strip() for s in raw_list
            if isinstance(s, str) and s.strip()
            and not s.strip().startswith("<")
            and not _html_tag.search(str(s))
        ]
        count = len(skill_list)
        x_vals.append(i)
        y_vals.append(count)
        sizes.append(max(base_size + count * 4, 20))
        colors.append(color)
        texts.append(f"{label}<br>{count}")
        hovers.append(
            f"<b>{label}</b><br>Count: {count}<br>"
            + ("<br>".join(skill_list[:8]) if skill_list else "None detected")
        )

    fig = go.Figure(go.Scatter(
        x=x_vals,
        y=y_vals,
        mode="markers+text",
        marker=dict(
            size=sizes,
            color=colors,
            opacity=0.85,
            line=dict(color="white", width=2),
        ),
        text=[c.split("<br>")[0] for c in texts],
        textposition="middle center",
        textfont=dict(color="white", size=12, family="Inter, sans-serif"),
        hovertext=hovers,
        hovertemplate="%{hovertext}<extra></extra>",
    ))
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="#f8fafc",
        height=300,
        margin=dict(l=20, r=20, t=10, b=60),
        xaxis=dict(
            tickvals=list(range(len(cat_config))),
            ticktext=[c[1] for c in cat_config],
            tickfont=dict(size=12, color=NAVY),
            showgrid=False,
            zeroline=False,
        ),
        yaxis=dict(
            title="Count",
            tickfont=dict(size=11, color=SLATE),
            gridcolor="#f1f5f9",
            zeroline=False,
        ),
        font=PLOTLY_FONT,
    )
    return fig


def _component_donut(score: int, max_pts: int, label: str, color: str) -> go.Figure:
    """Mini donut for a single score component."""
    fig = go.Figure(go.Pie(
        values=[score, max_pts - score],
        labels=["Score", "Gap"],
        hole=0.72,
        marker=dict(colors=[color, "#e2e8f0"]),
        textinfo="none",
        hoverinfo="skip",
        sort=False,
    ))
    fig.add_annotation(
        text=f"<b>{score}</b>",
        x=0.5, y=0.55, showarrow=False,
        font=dict(size=20, color=NAVY, family="Inter, sans-serif"),
    )
    fig.add_annotation(
        text=f"/{max_pts}",
        x=0.5, y=0.35, showarrow=False,
        font=dict(size=12, color=SLATE, family="Inter, sans-serif"),
    )
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        showlegend=False,
        height=150,
        margin=dict(l=5, r=5, t=5, b=5),
    )
    return fig


# ===========================================================================
# HTML Component Builders
# ===========================================================================

def _section_header(icon: str, title: str, color: str = SKY) -> str:
    return f"""
    <div style="display:flex; align-items:center; gap:12px;
                margin:2rem 0 1.2rem; padding:0.9rem 1.2rem;
                background:linear-gradient(135deg,{color}12,{color}06);
                border-radius:14px; border-left:4px solid {color};
                box-shadow:0 1px 6px {color}15;">
        <span style="font-size:1.6rem;">{icon}</span>
        <h3 style="margin:0; color:{NAVY}; font-size:1.15rem; font-weight:800;
                   letter-spacing:-0.01em;">{title}</h3>
    </div>
    """


def _strength_card(text: str, index: int) -> str:
    icons = ["✅", "🌟", "💪", "🎯", "🏆", "⚡"]
    icon  = icons[index % len(icons)]
    return f"""
    <div style="background:#ffffff; border:1.5px solid {EMERALD}30;
                border-left:5px solid {EMERALD}; border-radius:14px;
                padding:1rem 1.3rem; margin-bottom:0.8rem;
                box-shadow:0 2px 10px {EMERALD}10;
                transition:transform 0.2s ease;">
        <div style="display:flex; align-items:flex-start; gap:10px;">
            <span style="font-size:1.4rem; flex-shrink:0;">{icon}</span>
            <p style="margin:0; color:{NAVY}; font-size:0.93rem;
                      font-weight:500; line-height:1.7;">{text}</p>
        </div>
    </div>
    """


def _weakness_card(text: str, index: int) -> str:
    icons = ["⚠️", "📌", "🔧", "💡", "🔄"]
    icon  = icons[index % len(icons)]
    return f"""
    <div style="background:#ffffff; border:1.5px solid {AMBER}30;
                border-left:5px solid {AMBER}; border-radius:14px;
                padding:1rem 1.3rem; margin-bottom:0.8rem;
                box-shadow:0 2px 10px {AMBER}10;">
        <div style="display:flex; align-items:flex-start; gap:10px;">
            <span style="font-size:1.4rem; flex-shrink:0;">{icon}</span>
            <p style="margin:0; color:{NAVY}; font-size:0.93rem;
                      font-weight:500; line-height:1.7;">{text}</p>
        </div>
    </div>
    """


def _quick_win_card(text: str, index: int) -> str:
    return f"""
    <div style="background:linear-gradient(135deg,{BLUE_T},{SKY_T});
                border:1.5px solid {SKY}40; border-radius:14px;
                padding:1rem 1.3rem; margin-bottom:0.7rem;
                box-shadow:0 2px 8px {SKY}12;">
        <div style="display:flex; align-items:center; gap:10px;">
            <span style="background:{BLUE}; color:white; font-size:0.78rem;
                         font-weight:800; padding:3px 9px; border-radius:20px;
                         flex-shrink:0;">#{index+1}</span>
            <p style="margin:0; color:{NAVY}; font-size:0.91rem;
                      font-weight:600; line-height:1.6;">{text}</p>
        </div>
    </div>
    """


def _metric_chip(label: str, value: str, color: str, tint: str) -> str:
    return f"""
    <div style="background:{tint}; border:1.5px solid {color}40;
                border-top:4px solid {color}; border-radius:14px;
                padding:1.1rem; text-align:center;
                box-shadow:0 2px 8px {color}12;">
        <div style="color:{NAVY}; font-size:1.5rem; font-weight:900;
                    line-height:1.1;">{value}</div>
        <div style="color:{SLATE}; font-size:0.73rem; font-weight:700;
                    text-transform:uppercase; letter-spacing:0.6px;
                    margin-top:5px;">{label}</div>
    </div>
    """


def _reasoning_box(text: str, color: str) -> str:
    return f"""
    <div style="background:#f8fafc; border:1.5px solid {color}30;
                border-left:4px solid {color}; border-radius:10px;
                padding:0.9rem 1.1rem; margin-top:0.5rem;">
        <p style="margin:0; color:{SLATE}; font-size:0.87rem;
                  line-height:1.7; font-style:italic;">{text}</p>
    </div>
    """


# ===========================================================================
# PDF Report Generator
# ===========================================================================

def _generate_pdf_html(
    result: dict,
    username: str,
    resume_snippet: str,
) -> str:
    """Generate a self-contained HTML string for the PDF report."""
    bd      = result["breakdown"]
    score   = result["overall_score"]
    grade   = result["grade"]
    color   = result.get("grade_color", SKY)
    ts      = datetime.now().strftime("%B %d, %Y at %I:%M %p")

    breakdown_rows = "".join(
        f"""
        <tr>
            <td>{COMPONENT_ICONS[k]} {COMPONENT_LABELS[k]}</td>
            <td style="text-align:center;">{v['pct']}%</td>
            <td style="text-align:center;">{v['score']}/{v['max']}</td>
            <td style="text-align:center; color:{GRADE_COLOR_MAP.get(v['grade'], SKY)};
                       font-weight:700;">{v['grade']}</td>
        </tr>
        """
        for k, v in bd.items()
    )

    strengths_html = "".join(
        f"<li style='margin-bottom:6px;'>{s}</li>"
        for s in result.get("strengths", [])
    )
    improvements_html = "".join(
        f"<li style='margin-bottom:6px;'>{s}</li>"
        for s in result.get("improvements", [])
    )
    quick_wins_html = "".join(
        f"<li style='margin-bottom:6px;'><b>#{i+1}:</b> {s}</li>"
        for i, s in enumerate(result.get("quick_wins", []))
    )

    return f"""
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<style>
  * {{ margin:0; padding:0; box-sizing:border-box; }}
  body {{ font-family:'Segoe UI',Arial,sans-serif; color:#0f2748;
          background:#f8fafc; padding:40px; }}
  .header {{ background:linear-gradient(135deg,#1d4ed8,#0284c7);
             color:white; padding:32px 40px; border-radius:18px;
             margin-bottom:32px; text-align:center; }}
  .header h1 {{ font-size:28px; font-weight:900; margin-bottom:6px; }}
  .header p  {{ font-size:14px; opacity:0.9; }}
  .score-box {{ display:flex; justify-content:center; align-items:center;
                margin:24px 0; gap:24px; }}
  .gauge-circle {{ width:160px; height:160px; border-radius:50%;
                   background:conic-gradient({color} {score*3.6}deg, #e2e8f0 {score*3.6}deg);
                   display:flex; align-items:center; justify-content:center;
                   box-shadow:0 0 0 10px white, 0 4px 24px rgba(0,0,0,0.12); }}
  .gauge-inner {{ width:120px; height:120px; border-radius:50%;
                  background:white; display:flex; flex-direction:column;
                  align-items:center; justify-content:center; }}
  .gauge-num {{ font-size:36px; font-weight:900; color:{NAVY}; }}
  .gauge-lbl {{ font-size:12px; color:{color}; font-weight:700; }}
  .card {{ background:white; border:1.5px solid #e2e8f0; border-radius:14px;
           padding:24px; margin-bottom:20px;
           box-shadow:0 2px 10px rgba(0,0,0,0.05); }}
  .card h2 {{ font-size:17px; font-weight:800; margin-bottom:16px;
              color:{NAVY}; border-bottom:2px solid #e0f2fe; padding-bottom:10px; }}
  table {{ width:100%; border-collapse:collapse; }}
  th, td {{ padding:10px 14px; text-align:left; font-size:14px; }}
  th {{ background:#f0f9ff; font-weight:700; color:{NAVY}; }}
  tr:nth-child(even) td {{ background:#f8fafc; }}
  td {{ border-bottom:1px solid #f1f5f9; }}
  ul {{ padding-left:20px; color:#374151; font-size:14px; line-height:1.8; }}
  .footer {{ text-align:center; color:#94a3b8; font-size:12px; margin-top:32px; }}
  .tag {{ display:inline-block; background:#e0f2fe; color:#0369a1;
          padding:2px 10px; border-radius:20px; font-size:12px;
          font-weight:700; margin:2px; }}
</style>
</head>
<body>
  <div class="header">
    <h1>&#129302; AI Resume Analysis Report</h1>
    <p>Prepared for: <b>{username}</b> &bull; Generated: {ts}</p>
  </div>

  <div class="score-box">
    <div class="gauge-circle">
      <div class="gauge-inner">
        <div class="gauge-num">{score}</div>
        <div class="gauge-lbl">{grade}</div>
      </div>
    </div>
  </div>

  <div class="card">
    <h2>&#128202; Score Breakdown</h2>
    <table>
      <tr>
        <th>Component</th>
        <th style="text-align:center">Percentage</th>
        <th style="text-align:center">Points</th>
        <th style="text-align:center">Grade</th>
      </tr>
      {breakdown_rows}
    </table>
  </div>

  <div class="card">
    <h2>&#9989; Strengths</h2>
    <ul>{strengths_html}</ul>
  </div>

  <div class="card">
    <h2>&#9888;&#65039; Areas to Improve</h2>
    <ul>{improvements_html}</ul>
  </div>

  <div class="card">
    <h2>&#127919; Quick Wins (High Impact Actions)</h2>
    <ul>{quick_wins_html}</ul>
  </div>

  <div class="footer">
    Generated by AI Resume Analyzer &bull; Powered by Gemini AI
  </div>
</body>
</html>
"""


def _download_html_button(html_content: str, filename: str = "resume_report.html") -> None:
    """Render a styled download button for the HTML report."""
    encoded = base64.b64encode(html_content.encode("utf-8")).decode()
    href    = f"data:text/html;base64,{encoded}"
    st.markdown(f"""
    <a href="{href}" download="{filename}" style="
        display:inline-flex; align-items:center; gap:8px;
        background:linear-gradient(135deg,{BLUE},{SKY});
        color:white; font-weight:700; font-size:0.95rem;
        padding:0.7rem 1.8rem; border-radius:10px;
        text-decoration:none;
        box-shadow:0 4px 16px rgba(29,78,216,0.35);
        transition:opacity 0.2s ease;">
        &#128196; Download HTML Report
    </a>
    """, unsafe_allow_html=True)


# ===========================================================================
# Main Dashboard
# ===========================================================================

def show() -> None:
    """Render the complete resume scoring dashboard."""

    if not is_logged_in():
        st.warning("Please log in to access the Scoring Dashboard.")
        st.session_state.current_page = "login"
        st.rerun()
        return

    user_id  = st.session_state.get("user_id")
    username = st.session_state.get("username", "User")

    # ── Page Header ──────────────────────────────────────────────────────
    st.markdown(f"""
    <div style="
        background:linear-gradient(135deg,{BLUE} 0%,{SKY} 50%,{CYAN} 100%);
        padding:2.5rem 2rem; border-radius:20px; margin-bottom:2rem;
        text-align:center; color:white;
        box-shadow:0 8px 32px rgba(29,78,216,0.28);
        animation:fadeInUp 0.5s ease-out;">
        <div style="font-size:3rem; margin-bottom:0.5rem;">📊</div>
        <h1 style="font-size:2.1rem; font-weight:900; margin:0;
                   letter-spacing:-0.03em;">Resume Scoring Dashboard</h1>
        <p style="font-size:1rem; opacity:0.95; margin-top:0.5rem;">
            AI-powered multi-dimensional resume analysis with actionable insights
        </p>
    </div>
    """, unsafe_allow_html=True)

    # ── Resume Text Resolution ────────────────────────────────────────────
    session_text = st.session_state.get("extracted_text", "")
    user_data    = get_user_by_id(user_id) or {}
    resume_path  = user_data.get("resume_path", "")
    has_file     = bool(resume_path and os.path.exists(str(resume_path)))
    has_text     = bool(session_text and session_text.strip())

    if not has_file and not has_text:
        st.markdown(f"""
        <div style="background:linear-gradient(135deg,{SKY_T},{CYAN_T});
                    border:2px dashed #7dd3fc; border-radius:18px;
                    padding:3rem; text-align:center; margin-top:1rem;">
            <div style="font-size:3.5rem; margin-bottom:1rem;">📄</div>
            <h3 style="color:{NAVY}; margin:0 0 0.5rem; font-weight:800;">
                No Resume Found
            </h3>
            <p style="color:{SLATE}; margin:0 0 1.5rem; font-size:0.95rem;">
                Upload your resume to generate a detailed scoring report.
            </p>
        </div>
        """, unsafe_allow_html=True)
        if st.button("📤  Upload Resume →", key="sd_upload_btn"):
            st.session_state.current_page = "upload"
            st.rerun()
        return

    # ── Target Role Configuration ─────────────────────────────────────────
    with st.expander("⚙️  Configure Scoring (optional)", expanded=False):
        c1, c2 = st.columns(2)
        target_role = c1.text_input(
            "Target Job Role",
            value=st.session_state.get("sd_role", "Software Engineer"),
            placeholder="e.g. Data Scientist, Product Manager",
            key="sd_role",
        )
        use_cache = c2.checkbox("Use cached score (faster)", value=True, key="sd_cache")

    # ── Run Scoring ───────────────────────────────────────────────────────
    score_key = f"sd_result_{hash(session_text[:200] + target_role)}"

    run_btn = st.button(
        "🔍  Generate Score Report",
        use_container_width=True,
        key="sd_run",
    )

    if run_btn or (score_key not in st.session_state and has_text):
        # Load text from file if not in session
        if not has_text and has_file:
            with st.spinner("Reading your resume..."):
                try:
                    ext  = os.path.splitext(str(resume_path))[1].lower()
                    with open(resume_path, "rb") as f:
                        raw = f.read()

                    class _F:
                        def __init__(self, b, n): self._b = b; self.name = n
                        def getvalue(self): return self._b
                        def read(self): return self._b
                        def seek(self, _): pass

                    text, _ = extract_resume_text(_F(raw, f"resume{ext}"))
                    st.session_state["extracted_text"] = text
                    session_text = text
                except Exception as exc:
                    st.error(f"Could not read resume: {exc}")
                    return

        with st.spinner("🤖 Analyzing your resume..."):
            prog = st.progress(0, text="Running completeness check...")
            prog.progress(20, text="Evaluating content quality...")
            prog.progress(40, text="Checking formatting...")
            prog.progress(60, text="Matching keywords...")
            prog.progress(80, text="Assessing experience...")

            result = calculate_scores(
                session_text,
                target_role=target_role,
                use_cache=use_cache,
            )
            prog.progress(100, text="Done!")
            prog.empty()

        if not result.get("success"):
            st.error(f"Scoring failed: {result.get('message', 'Unknown error')}")
            return

        st.session_state[score_key] = result

        # Extract skills for visualization (try session cache first)
        if "sd_skills" not in st.session_state:
            with st.spinner("Extracting skills..."):
                try:
                    skills = extract_skills(session_text)
                except Exception:
                    skills = {}
            st.session_state["sd_skills"] = skills

        st.markdown(f"""
        <div style="background:linear-gradient(135deg,{EMERALD_T},{TEAL_T});
                    border:1.5px solid #6ee7b7; border-left:5px solid {EMERALD};
                    border-radius:12px; padding:1rem 1.4rem; margin-bottom:0.5rem;">
            <span style="color:#065f46; font-weight:700;">
                ✅ {result['message']}
            </span>
        </div>
        """, unsafe_allow_html=True)

    # ── Retrieve cached result ────────────────────────────────────────────
    result = st.session_state.get(score_key)
    if not result:
        st.info("Configure options above and click **Generate Score Report** to begin.")
        return

    bd       = result["breakdown"]
    score    = result["overall_score"]
    grade    = result["grade"]
    g_color  = result.get("grade_color", SKY)
    skills   = st.session_state.get("sd_skills", {})

    st.divider()

    # =====================================================================
    # SECTION 1 — Overall Score Gauge
    # =====================================================================
    st.markdown(_section_header("🎯", "Overall Resume Score", BLUE), unsafe_allow_html=True)

    g_col, m_col = st.columns([1, 1], gap="large")

    with g_col:
        st.plotly_chart(_gauge_chart(score, grade, g_color),
                        use_container_width=True, config={"displayModeBar": False})

    with m_col:
        st.markdown("<div style='height:20px'></div>", unsafe_allow_html=True)
        mc1, mc2 = st.columns(2)
        mc1.markdown(_metric_chip("Overall Score", f"{score}/100", g_color,
                                  BLUE_T if score >= 70 else AMBER_T),
                     unsafe_allow_html=True)
        mc2.markdown(_metric_chip("Grade", grade, g_color, SKY_T),
                     unsafe_allow_html=True)
        st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)
        mc3, mc4 = st.columns(2)

        total_sections = bd["completeness"]["details"].get("complete_count", 0)
        mc3.markdown(_metric_chip("Complete Sections", str(total_sections), TEAL, TEAL_T),
                     unsafe_allow_html=True)
        kw_count = bd["keyword_relevance"]["details"].get("ats_density", {}).get("unique_keywords", 0)
        mc4.markdown(_metric_chip("ATS Keywords", str(kw_count), EMERALD, EMERALD_T),
                     unsafe_allow_html=True)

        # Grade description
        st.markdown(f"""
        <div style="background:#f8fafc; border:1.5px solid #e2e8f0;
                    border-radius:12px; padding:1rem 1.2rem; margin-top:0.8rem;">
            <div style="color:{g_color}; font-weight:800; font-size:1rem;
                        margin-bottom:0.4rem;">{grade} ({'🔥' if score >= 85 else '👍' if score >= 70 else '💪'})</div>
            <p style="color:{SLATE}; font-size:0.87rem; margin:0; line-height:1.7;">
                {result.get('message', '')}
            </p>
        </div>
        """, unsafe_allow_html=True)

    st.divider()

    # =====================================================================
    # SECTION 2 — Score Breakdown
    # =====================================================================
    st.markdown(_section_header("📊", "Score Breakdown by Component", SKY), unsafe_allow_html=True)

    # Mini donuts row
    donut_cols = st.columns(5)
    for i, (key, col) in enumerate(zip(bd.keys(), donut_cols)):
        comp  = bd[key]
        color = GRADE_COLOR_MAP.get(comp["grade"], SKY)
        col.markdown(f"""
        <div style="text-align:center;">
            <div style="color:{NAVY}; font-size:0.78rem; font-weight:700;
                        text-transform:uppercase; letter-spacing:0.5px;
                        margin-bottom:4px;">{COMPONENT_ICONS[key]}</div>
        </div>
        """, unsafe_allow_html=True)
        col.plotly_chart(
            _component_donut(comp["score"], comp["max"],
                             COMPONENT_LABELS[key], color),
            use_container_width=True,
            config={"displayModeBar": False},
        )
        col.markdown(f"""
        <div style="text-align:center; margin-top:-10px;">
            <div style="color:{NAVY}; font-size:0.75rem; font-weight:700;">
                {COMPONENT_LABELS[key].split()[0]}
            </div>
            <div style="color:{color}; font-size:0.8rem; font-weight:800;">
                {comp['grade']}
            </div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)

    # Horizontal stacked bar chart
    st.plotly_chart(_breakdown_bar_chart(bd), use_container_width=True,
                    config={"displayModeBar": False})

    # Expandable per-component reasoning
    st.markdown(f"<p style='color:{SLATE}; font-size:0.88rem; margin-bottom:8px; font-style:italic;'>Expand each component for detailed reasoning:</p>", unsafe_allow_html=True)
    for key, comp in bd.items():
        color = GRADE_COLOR_MAP.get(comp["grade"], SKY)
        with st.expander(
            f"{COMPONENT_ICONS[key]}  {COMPONENT_LABELS[key]}  —  "
            f"{comp['pct']}% ({comp['score']}/{comp['max']} pts)  [{comp['grade']}]"
        ):
            st.markdown(_reasoning_box(comp.get("reasoning", "No reasoning available."), color),
                        unsafe_allow_html=True)

            # Sub-details
            details = comp.get("details", {})
            if details:
                sub_items = {k: v for k, v in details.items() if isinstance(v, dict) and "score" in v}
                if sub_items:
                    st.markdown(f"<div style='height:8px'></div>", unsafe_allow_html=True)
                    sub_cols = st.columns(min(len(sub_items), 3))
                    for i, (sub_key, sub_val) in enumerate(sub_items.items()):
                        pct_sub = round((sub_val["score"] / max(sub_val["max"], 1)) * 100)
                        sub_color = EMERALD if pct_sub >= 75 else AMBER if pct_sub >= 50 else ROSE
                        sub_cols[i % 3].markdown(f"""
                        <div style="background:#f8fafc; border:1.5px solid #e2e8f0;
                                    border-radius:10px; padding:0.7rem; text-align:center;
                                    margin-bottom:6px;">
                            <div style="color:{NAVY}; font-weight:800; font-size:0.88rem;">
                                {sub_key.replace('_',' ').title()}
                            </div>
                            <div style="color:{sub_color}; font-weight:900; font-size:1.1rem;">
                                {sub_val['score']}/{sub_val['max']}
                            </div>
                            <div style="background:#e2e8f0; border-radius:4px;
                                        height:5px; margin-top:5px; overflow:hidden;">
                                <div style="width:{pct_sub}%; height:100%;
                                            background:{sub_color}; border-radius:4px;"></div>
                            </div>
                        </div>
                        """, unsafe_allow_html=True)
                        if i % 3 == 2 and i < len(sub_items) - 1:
                            sub_cols = st.columns(min(len(sub_items) - i - 1, 3))

                    if sub_val.get("reasoning"):
                        st.caption(sub_val["reasoning"])

    st.divider()

    # =====================================================================
    # SECTION 3 — Strength Cards
    # =====================================================================
    st.markdown(_section_header("💪", "Resume Strengths", EMERALD), unsafe_allow_html=True)

    strengths = result.get("strengths", [])
    if strengths:
        for i, s in enumerate(strengths):
            st.markdown(_strength_card(s, i), unsafe_allow_html=True)
    else:
        st.info("No specific strengths detected. Improve the overall score to unlock insights.")

    st.divider()

    # =====================================================================
    # SECTION 4 — Weakness / Improvement Cards
    # =====================================================================
    st.markdown(_section_header("🔧", "Areas to Improve", AMBER), unsafe_allow_html=True)

    improvements = result.get("improvements", [])
    if improvements:
        for i, w in enumerate(improvements):
            st.markdown(_weakness_card(w, i), unsafe_allow_html=True)
    else:
        st.success("🎉 No major weaknesses found — your resume is in great shape!")

    st.divider()

    # =====================================================================
    # SECTION 5 — Skills Visualization
    # =====================================================================
    st.markdown(_section_header("⚡", "Skills Visualization", BLUE), unsafe_allow_html=True)

    r_col, b_col = st.columns([1, 1], gap="large")

    with r_col:
        st.markdown(f"<p style='color:{NAVY}; font-weight:700; margin-bottom:6px;'>📡 Score Radar</p>",
                    unsafe_allow_html=True)
        st.plotly_chart(_radar_chart(bd), use_container_width=True,
                        config={"displayModeBar": False})

    with b_col:
        st.markdown(f"<p style='color:{NAVY}; font-weight:700; margin-bottom:6px;'>🫧 Skills by Category</p>",
                    unsafe_allow_html=True)
        st.plotly_chart(_skills_bubble_chart(skills), use_container_width=True,
                        config={"displayModeBar": False})

    # Skills detail
    if skills:
        cat_cfg = [
            ("technical_skills",  "Technical",     BLUE,    BLUE_T,    "#1e40af"),
            ("soft_skills",       "Soft Skills",   TEAL,    TEAL_T,    "#134e4a"),
            ("tools",             "Tools",         SKY,     SKY_T,     "#075985"),
            ("frameworks",        "Frameworks",    EMERALD, EMERALD_T, "#064e3b"),
            ("certifications",    "Certifications",AMBER,   AMBER_T,   "#78350f"),
        ]
        for key, label, color, tint, txt in cat_cfg:
            items = skills.get(key, [])
            if items:
                badges = " ".join(
                    f'<span style="display:inline-block; background:{tint}; color:{txt}; '
                    f'border:1.5px solid {color}40; padding:4px 12px; border-radius:20px; '
                    f'font-size:0.83rem; font-weight:700; margin:3px;">{s}</span>'
                    for s in items
                )
                st.markdown(f"""
                <div style="margin-bottom:0.8rem;">
                    <div style="color:{NAVY}; font-weight:700; font-size:0.85rem;
                                text-transform:uppercase; letter-spacing:0.5px;
                                margin-bottom:6px;">{label} ({len(items)})</div>
                    <div style="line-height:2.4;">{badges}</div>
                </div>
                """, unsafe_allow_html=True)

    st.divider()

    # =====================================================================
    # SECTION 6 — Recommendations Panel
    # =====================================================================
    st.markdown(_section_header("🎯", "Quick Win Recommendations", SKY), unsafe_allow_html=True)

    quick_wins = result.get("quick_wins", [])
    if quick_wins:
        st.markdown(f"""
        <p style="color:{SLATE}; font-size:0.91rem; margin-bottom:1.2rem; line-height:1.7;">
            These <b>{len(quick_wins)} high-impact actions</b> will give you the biggest
            score boost with the least effort. Tackle them in order.
        </p>
        """, unsafe_allow_html=True)
        for i, qw in enumerate(quick_wins):
            st.markdown(_quick_win_card(qw, i), unsafe_allow_html=True)
    else:
        st.success("🚀 Your resume is well-optimized! Consider tailoring it for each specific role.")

    # CTA to Skills Gap
    st.markdown(f"""
    <div style="background:linear-gradient(135deg,{BLUE},{SKY});
                border-radius:16px; padding:1.6rem 2rem;
                text-align:center; color:white; margin-top:1rem;
                box-shadow:0 6px 24px rgba(29,78,216,0.25);">
        <div style="font-size:1.8rem; margin-bottom:0.4rem;">🔍</div>
        <h3 style="margin:0 0 0.3rem; font-size:1.1rem; font-weight:800;">
            Want a Deeper Analysis?
        </h3>
        <p style="margin:0; opacity:0.92; font-size:0.9rem;">
            Run the <b>Skills Gap Analysis</b> to see exactly which skills
            you need to land your dream role.
        </p>
    </div>
    """, unsafe_allow_html=True)
    if st.button("🔍  Go to Skills Gap Analysis →", key="sd_goto_gap"):
        st.session_state.current_page = "skills_gap"
        st.rerun()

    st.divider()

    # =====================================================================
    # Download PDF Report
    # =====================================================================
    st.markdown(_section_header("📥", "Download Report", NAVY), unsafe_allow_html=True)

    dl_col, info_col = st.columns([1, 2])
    with dl_col:
        html_report = _generate_pdf_html(result, username, session_text[:200])
        _download_html_button(html_report, f"resume_report_{username}.html")

    with info_col:
        st.markdown(f"""
        <div style="background:{SKY_T}; border:1.5px solid #7dd3fc;
                    border-radius:12px; padding:1rem 1.2rem;">
            <p style="color:{NAVY}; font-weight:700; margin:0 0 4px;">
                📄 About the Report
            </p>
            <p style="color:{SLATE}; font-size:0.85rem; margin:0; line-height:1.7;">
                Downloads as a self-contained HTML file. Open in any browser
                and use <b>Print → Save as PDF</b> for a professional PDF copy.
                Includes score gauge, breakdown table, strengths, and quick wins.
            </p>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("<div style='height:20px'></div>", unsafe_allow_html=True)
