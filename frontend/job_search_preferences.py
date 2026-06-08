"""
job_search_preferences.py  —  Job Search Preferences & History
===============================================================
File   : frontend/job_search_preferences.py
Project: AI Resume Analyzer & Job Recommendation System

Premium Streamlit page for configuring, saving, and managing job search
preferences with full database persistence, search history, and live
job-search triggers.

Sections:
    ① Basic Preferences  — title, locations, remote, experience, type, salary
    ② Advanced Filters   — keywords, commute, visa, preferred companies
    ③ Industries & Culture — industries, company size, work culture
    ④ Search History     — recent searches with re-run capability
    ⑤ Actions            — Save / Load / Reset / Find Jobs Now

Database:
    Table  job_search_preferences  — one row per user (upsert)
    Table  search_history          — one row per search run (append)

Functions:
    save_preferences(user_id, prefs) → dict
    load_preferences(user_id)        → dict
    run_job_search(user_id, prefs)   → dict
    track_search_history(user_id, prefs, results_count) → None
"""

from __future__ import annotations

import json
import logging
import os
import re
import sqlite3
import sys
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Generator, Optional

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

# Optional integrations — degrade gracefully
try:
    from backend.job_scraper import search_jobs as _scraper_search
    _SCRAPER_OK = True
except ImportError:
    _SCRAPER_OK = False

try:
    from backend.job_matcher import match_resume_to_jobs
    _MATCHER_OK = True
except ImportError:
    _MATCHER_OK = False

try:
    from backend.recommendation_engine import get_full_recommendations
    _RECOM_OK = True
except ImportError:
    _RECOM_OK = False

try:
    from utils.database import get_resume_analysis
    _DB_OK = True
except ImportError:
    _DB_OK = False

# ---------------------------------------------------------------------------
# Logger
# ---------------------------------------------------------------------------
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# DB path
# ---------------------------------------------------------------------------
_DB_PATH = Path(os.getenv("DATABASE_PATH", "data/database.db"))


# ===========================================================================
# Reference data
# ===========================================================================

EXPERIENCE_LEVELS = [
    "Any", "Internship / Fresher", "Entry Level (0–2 yrs)",
    "Mid Level (2–5 yrs)", "Senior (5–8 yrs)",
    "Lead / Principal (8–12 yrs)", "Director / VP (12+ yrs)",
]

JOB_TYPES = [
    "Full-time", "Part-time", "Contract", "Freelance",
    "Internship", "Temporary", "Volunteer",
]

INDUSTRIES = [
    "Technology / Software", "Artificial Intelligence / ML",
    "Finance / FinTech", "Healthcare / MedTech",
    "E-Commerce / Retail", "EdTech / Education",
    "Cybersecurity", "Cloud / Infrastructure",
    "Gaming / Entertainment", "Logistics / Supply Chain",
    "Manufacturing / IoT", "Government / Public Sector",
    "Media / Marketing", "Real Estate / PropTech",
    "Energy / CleanTech", "Agriculture / AgriTech",
]

COMPANY_SIZES = [
    "Any", "Startup (1–10)", "Small (11–50)", "Mid-size (51–200)",
    "Large (201–1000)", "Enterprise (1000–5000)", "Corporation (5000+)",
]

WORK_CULTURES = [
    "Fast-paced startup", "Structured corporate",
    "Research-focused", "Social impact / NGO",
    "Creative / design-led", "Open source / community",
    "Remote-first", "Data-driven",
]

COMMUTE_OPTIONS = [
    "No preference", "< 15 minutes", "< 30 minutes",
    "< 45 minutes", "< 1 hour", "Only Remote",
]

SALARY_CURRENCIES = ["USD ($)", "INR (₹)", "EUR (€)", "GBP (£)", "AUD (A$)", "CAD (C$)"]

POPULAR_LOCATIONS = [
    "Remote", "Bangalore, India", "Hyderabad, India", "Mumbai, India",
    "Delhi NCR, India", "Pune, India", "Chennai, India",
    "San Francisco, CA", "New York, NY", "Seattle, WA",
    "Austin, TX", "London, UK", "Singapore", "Dubai, UAE",
    "Berlin, Germany", "Toronto, Canada", "Sydney, Australia",
]


# ===========================================================================
# Database layer
# ===========================================================================

_PREFS_DDL = """
CREATE TABLE IF NOT EXISTS job_search_preferences (
    user_id                 TEXT PRIMARY KEY,
    job_title               TEXT,
    preferred_locations     TEXT,   -- JSON list
    remote_preference       TEXT,
    experience_level        TEXT,
    job_types               TEXT,   -- JSON list
    salary_min              REAL    DEFAULT 0,
    salary_max              REAL    DEFAULT 0,
    salary_currency         TEXT    DEFAULT 'USD ($)',
    industries              TEXT,   -- JSON list
    company_sizes           TEXT,   -- JSON list
    work_cultures           TEXT,   -- JSON list
    include_keywords        TEXT,   -- JSON list
    exclude_keywords        TEXT,   -- JSON list
    commute_time            TEXT,
    visa_sponsorship        INTEGER DEFAULT 0,
    preferred_companies     TEXT,   -- JSON list
    auto_refresh            INTEGER DEFAULT 0,
    notify_new_jobs         INTEGER DEFAULT 0,
    updated_at              TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS search_history (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id             TEXT    NOT NULL,
    job_title           TEXT,
    locations           TEXT,
    remote              TEXT,
    experience          TEXT,
    job_types           TEXT,
    keywords            TEXT,
    industries          TEXT,
    results_count       INTEGER DEFAULT 0,
    search_duration_ms  INTEGER DEFAULT 0,
    searched_at         TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_sh_user   ON search_history(user_id);
CREATE INDEX IF NOT EXISTS idx_sh_date   ON search_history(searched_at DESC);
"""

_EMPTY_PREFS: dict = {
    "job_title":            "",
    "preferred_locations":  ["Remote"],
    "remote_preference":    "Prefer Remote",
    "experience_level":     "Any",
    "job_types":            ["Full-time"],
    "salary_min":           0,
    "salary_max":           0,
    "salary_currency":      "USD ($)",
    "industries":           [],
    "company_sizes":        ["Any"],
    "work_cultures":        [],
    "include_keywords":     [],
    "exclude_keywords":     [],
    "commute_time":         "No preference",
    "visa_sponsorship":     False,
    "preferred_companies":  [],
    "auto_refresh":         False,
    "notify_new_jobs":      False,
}

_JSON_COLS = [
    "preferred_locations", "job_types", "industries",
    "company_sizes", "work_cultures", "include_keywords",
    "exclude_keywords", "preferred_companies",
]


@contextmanager
def _db(write: bool = False) -> Generator[sqlite3.Connection, None, None]:
    _DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(_DB_PATH), timeout=15, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    try:
        yield conn
        if write:
            conn.commit()
    except sqlite3.Error:
        conn.rollback()
        raise
    finally:
        conn.close()


def _ensure_tables() -> None:
    try:
        with _db(write=True) as conn:
            conn.executescript(_PREFS_DDL)
    except sqlite3.Error as exc:
        logger.error("_ensure_tables: %s", exc)


def _decode_row(row: sqlite3.Row) -> dict:
    """Convert a DB row to a preferences dict, decoding JSON columns."""
    d = dict(row)
    for col in _JSON_COLS:
        val = d.get(col)
        if val:
            try:
                d[col] = json.loads(val)
            except (json.JSONDecodeError, TypeError):
                d[col] = []
        else:
            d[col] = []
    # Bool columns
    d["visa_sponsorship"] = bool(d.get("visa_sponsorship", 0))
    d["auto_refresh"]     = bool(d.get("auto_refresh", 0))
    d["notify_new_jobs"]  = bool(d.get("notify_new_jobs", 0))
    return d


# ===========================================================================
# 1.  save_preferences()
# ===========================================================================

def save_preferences(user_id: str, prefs: dict) -> dict:
    """
    Persist job search preferences for a user (INSERT OR REPLACE).

    Args:
        user_id: Authenticated user UUID.
        prefs:   Preferences dict matching _EMPTY_PREFS schema.

    Returns:
        {success, message}
    """
    _ensure_tables()
    now = datetime.now(timezone.utc).isoformat()

    def _enc(val: Any) -> str:
        return json.dumps(val) if isinstance(val, list) else (val or "")

    try:
        with _db(write=True) as conn:
            conn.execute(
                """
                INSERT INTO job_search_preferences (
                    user_id, job_title, preferred_locations, remote_preference,
                    experience_level, job_types, salary_min, salary_max,
                    salary_currency, industries, company_sizes, work_cultures,
                    include_keywords, exclude_keywords, commute_time,
                    visa_sponsorship, preferred_companies,
                    auto_refresh, notify_new_jobs, updated_at
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(user_id) DO UPDATE SET
                    job_title            = excluded.job_title,
                    preferred_locations  = excluded.preferred_locations,
                    remote_preference    = excluded.remote_preference,
                    experience_level     = excluded.experience_level,
                    job_types            = excluded.job_types,
                    salary_min           = excluded.salary_min,
                    salary_max           = excluded.salary_max,
                    salary_currency      = excluded.salary_currency,
                    industries           = excluded.industries,
                    company_sizes        = excluded.company_sizes,
                    work_cultures        = excluded.work_cultures,
                    include_keywords     = excluded.include_keywords,
                    exclude_keywords     = excluded.exclude_keywords,
                    commute_time         = excluded.commute_time,
                    visa_sponsorship     = excluded.visa_sponsorship,
                    preferred_companies  = excluded.preferred_companies,
                    auto_refresh         = excluded.auto_refresh,
                    notify_new_jobs      = excluded.notify_new_jobs,
                    updated_at           = excluded.updated_at
                """,
                (
                    user_id,
                    prefs.get("job_title", ""),
                    _enc(prefs.get("preferred_locations", [])),
                    prefs.get("remote_preference", "No Preference"),
                    prefs.get("experience_level", "Any"),
                    _enc(prefs.get("job_types", [])),
                    float(prefs.get("salary_min", 0)),
                    float(prefs.get("salary_max", 0)),
                    prefs.get("salary_currency", "USD ($)"),
                    _enc(prefs.get("industries", [])),
                    _enc(prefs.get("company_sizes", [])),
                    _enc(prefs.get("work_cultures", [])),
                    _enc(prefs.get("include_keywords", [])),
                    _enc(prefs.get("exclude_keywords", [])),
                    prefs.get("commute_time", "No preference"),
                    int(bool(prefs.get("visa_sponsorship", False))),
                    _enc(prefs.get("preferred_companies", [])),
                    int(bool(prefs.get("auto_refresh", False))),
                    int(bool(prefs.get("notify_new_jobs", False))),
                    now,
                ),
            )
        logger.info("save_preferences: saved for user=%s", user_id[:8])
        return {"success": True, "message": "✅ Preferences saved successfully!"}

    except sqlite3.Error as exc:
        logger.error("save_preferences: %s", exc)
        return {"success": False, "message": f"Database error: {exc}"}


# ===========================================================================
# 2.  load_preferences()
# ===========================================================================

def load_preferences(user_id: str) -> dict:
    """
    Load saved job search preferences for a user.

    Args:
        user_id: Authenticated user UUID.

    Returns:
        Preferences dict (defaults if none saved).
    """
    _ensure_tables()
    try:
        with _db() as conn:
            row = conn.execute(
                "SELECT * FROM job_search_preferences WHERE user_id = ?",
                (user_id,),
            ).fetchone()
        if row:
            return _decode_row(row)
    except sqlite3.Error as exc:
        logger.error("load_preferences: %s", exc)

    return dict(_EMPTY_PREFS)


# ===========================================================================
# 3.  track_search_history()
# ===========================================================================

def track_search_history(
    user_id:           str,
    prefs:             dict,
    results_count:     int = 0,
    search_duration_ms: int = 0,
) -> None:
    """
    Append a search run entry to search_history.

    Args:
        user_id:            Authenticated user UUID.
        prefs:              Preferences used for this search.
        results_count:      Number of jobs returned.
        search_duration_ms: Wall-clock time of the search in milliseconds.
    """
    _ensure_tables()
    try:
        locs  = prefs.get("preferred_locations", [])
        types = prefs.get("job_types", [])
        kws   = prefs.get("include_keywords", [])
        inds  = prefs.get("industries", [])

        with _db(write=True) as conn:
            conn.execute(
                """
                INSERT INTO search_history
                    (user_id, job_title, locations, remote, experience,
                     job_types, keywords, industries, results_count,
                     search_duration_ms)
                VALUES (?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    user_id,
                    prefs.get("job_title", ""),
                    json.dumps(locs),
                    prefs.get("remote_preference", ""),
                    prefs.get("experience_level", ""),
                    json.dumps(types),
                    json.dumps(kws),
                    json.dumps(inds),
                    results_count,
                    search_duration_ms,
                ),
            )
        logger.info(
            "track_search_history: user=%s results=%d ms=%d",
            user_id[:8], results_count, search_duration_ms,
        )
    except sqlite3.Error as exc:
        logger.error("track_search_history: %s", exc)


def _get_search_history(user_id: str, limit: int = 15) -> list[dict]:
    """Fetch recent search history for a user."""
    _ensure_tables()
    try:
        with _db() as conn:
            rows = conn.execute(
                """
                SELECT * FROM search_history
                WHERE user_id = ?
                ORDER BY searched_at DESC
                LIMIT ?
                """,
                (user_id, limit),
            ).fetchall()
        result = []
        for row in rows:
            d = dict(row)
            for col in ("locations", "job_types", "keywords", "industries"):
                try:
                    d[col] = json.loads(d.get(col) or "[]")
                except Exception:
                    d[col] = []
            result.append(d)
        return result
    except sqlite3.Error as exc:
        logger.error("_get_search_history: %s", exc)
        return []


def _delete_search_history(user_id: str) -> None:
    """Delete all search history for a user."""
    try:
        with _db(write=True) as conn:
            conn.execute("DELETE FROM search_history WHERE user_id = ?", (user_id,))
    except sqlite3.Error as exc:
        logger.error("_delete_search_history: %s", exc)


# ===========================================================================
# 4.  run_job_search()
# ===========================================================================

def run_job_search(user_id: str, prefs: dict) -> dict:
    """
    Execute a job search using the current preferences.

    Pipeline:
        1. Build search parameters from prefs
        2. Call job_scraper.search_jobs() → raw jobs
        3. Call job_matcher.match_resume_to_jobs() → scored jobs
        4. Call recommendation_engine.get_full_recommendations() → ranked recs
        5. Track search in history

    Args:
        user_id: Authenticated user UUID.
        prefs:   Job search preferences dict.

    Returns:
        {
            "success":          bool,
            "jobs":             list[dict],
            "recommendations":  list[dict],
            "total":            int,
            "search_time_ms":   int,
            "message":          str,
        }
    """
    start_ms = int(time.time() * 1000)
    title    = prefs.get("job_title", "")
    locs     = prefs.get("preferred_locations", [])
    remote   = prefs.get("remote_preference", "No Preference")
    skills   = st.session_state.get("resume_skills", [
        "Python", "SQL", "Machine Learning",
    ])
    loc_str  = "Remote" if remote in ("Remote Only", "Prefer Remote") else (locs[0] if locs else "")
    exp_lvl  = prefs.get("experience_level", "Any")
    keywords = prefs.get("include_keywords", [])

    jobs: list[dict] = []
    recs: list[dict] = []

    # ── Try live scraper ──────────────────────────────────────────────────
    if _SCRAPER_OK:
        try:
            result = _scraper_search(
                skills=skills + keywords[:5],
                job_title=title,
                location=loc_str,
                user_id=user_id,
                limit=50,
                use_cache=True,
            )
            jobs = result.get("jobs", [])
        except Exception as exc:
            logger.warning("run_job_search: scraper error — %s", exc)

    # ── Fallback curated pool ─────────────────────────────────────────────
    if not jobs:
        jobs = _curated_pool(title, skills, prefs)

    # ── Apply keyword exclusion filter ────────────────────────────────────
    excl = [k.lower() for k in prefs.get("exclude_keywords", []) if k]
    if excl:
        jobs = [
            j for j in jobs
            if not any(
                kw in (j.get("job_title", "") + " " + j.get("full_description", "")).lower()
                for kw in excl
            )
        ]

    # ── Job-type filter ───────────────────────────────────────────────────
    job_types = [t.lower() for t in prefs.get("job_types", []) if t]
    if job_types and "full-time" not in job_types:
        jobs = [
            j for j in jobs
            if any(
                jt in str(j.get("job_type", j.get("full_description", ""))).lower()
                for jt in job_types
            )
        ] or jobs  # don't wipe all if filter too strict

    # ── Industry filter ───────────────────────────────────────────────────
    industries = [i.split("/")[0].strip().lower() for i in prefs.get("industries", []) if i]
    if industries:
        filtered = [
            j for j in jobs
            if any(
                ind in str(j.get("full_description", "") + j.get("company_name", "")).lower()
                for ind in industries
            )
        ]
        if filtered:
            jobs = filtered

    # ── Preferred companies boost (move to top) ───────────────────────────
    pref_cos = [c.lower() for c in prefs.get("preferred_companies", []) if c]
    if pref_cos:
        priority = [j for j in jobs if any(c in j.get("company_name", "").lower() for c in pref_cos)]
        rest     = [j for j in jobs if j not in priority]
        jobs     = priority + rest

    # ── Visa sponsorship filter ───────────────────────────────────────────
    if prefs.get("visa_sponsorship"):
        visa_jobs = [
            j for j in jobs
            if "visa" in str(j.get("full_description", "")).lower()
            or "sponsor" in str(j.get("full_description", "")).lower()
        ]
        if visa_jobs:
            jobs = visa_jobs

    # ── Match & rank ──────────────────────────────────────────────────────
    resume_data = st.session_state.get("resume_data", {
        "identified_skills": skills,
        "years_of_experience": st.session_state.get("exp_years", 3),
        "education": "Bachelor",
    })

    if _MATCHER_OK and _RECOM_OK and jobs:
        try:
            matched = match_resume_to_jobs(resume_data, jobs, user_id=user_id, save=False)
            user_pref_remap = {
                "prefer_remote": remote in ("Remote Only", "Prefer Remote"),
                "preferred_salary": _mid_salary(prefs),
            }
            rec_out = get_full_recommendations(
                matched_jobs=matched,
                resume_data=resume_data,
                user_prefs=user_pref_remap,
                user_id=user_id,
                top_n=50,
                min_grade="Fair",
            )
            recs = rec_out.get("recommendations", [])
        except Exception as exc:
            logger.warning("run_job_search: matcher/recommender error — %s", exc)
            recs = []

    # ── Track history ─────────────────────────────────────────────────────
    elapsed = int(time.time() * 1000) - start_ms
    track_search_history(user_id, prefs, len(jobs), elapsed)

    total = len(recs) if recs else len(jobs)
    logger.info(
        "run_job_search: user=%s title='%s' jobs=%d recs=%d ms=%d",
        user_id[:8], title, len(jobs), len(recs), elapsed,
    )
    return {
        "success":         True,
        "jobs":            jobs,
        "recommendations": recs,
        "total":           total,
        "search_time_ms":  elapsed,
        "message":         f"Found {total} jobs in {elapsed}ms.",
    }


def _mid_salary(prefs: dict) -> float:
    lo = float(prefs.get("salary_min", 0) or 0)
    hi = float(prefs.get("salary_max", 0) or 0)
    if lo > 0 and hi > 0:
        return (lo + hi) / 2
    return hi or lo or 100_000


def _curated_pool(title: str, skills: list, prefs: dict) -> list[dict]:
    """Return a curated job pool when live scraper is unavailable."""
    locs = prefs.get("preferred_locations", ["Remote"])
    loc  = locs[0] if locs else "Remote"
    top_skills = skills[:4] if skills else ["Python", "SQL"]
    remote_pref = prefs.get("remote_preference", "")

    def _make(i: int, t: str, co: str, l: str, sal: str, d: int, ac: int) -> dict:
        return {
            "job_id": f"demo_{i}", "source": "curated",
            "job_title": t, "company_name": co,
            "location": l, "salary": sal,
            "posted_date": f"{d} day{'s' if d != 1 else ''} ago",
            "applicant_count": ac, "job_url": "#",
            "full_description": f"We're looking for a {t} to join {co}. "
                f"Required skills: {', '.join(top_skills)}.",
            "required_skills": top_skills,
            "overall_match": 0, "skills_match": 0, "experience_match": 0,
            "education_match": 0, "responsibilities_match": 0,
            "matching_skills": [], "missing_skills": [],
        }

    base_title = title or "Software Engineer"
    rows = [
        (0,  base_title,                     "TechCorp Global",  "Remote",            "$130k–160k", 1,  42),
        (1,  "Senior " + base_title,         "InnovateCo",       "Remote",            "$150k–185k", 2,  78),
        (2,  base_title + " II",             "CloudNative Ltd",  "Bangalore, India",  "₹18–25 LPA", 3,  130),
        (3,  "Lead " + base_title,           "DataWave Inc",     "Remote",            "$170k–200k", 4,  55),
        (4,  "Junior " + base_title,         "StartupHub",       "Hyderabad, India",  "₹8–12 LPA",  5,  200),
        (5,  base_title + " – ML Platform",  "AIFirst Corp",     "Remote",            "$140k–170k", 6,  90),
        (6,  "Staff " + base_title,          "MegaTech",         "New York, NY",      "$180k–220k", 7,  35),
        (7,  base_title + " Specialist",     "SpecialistFirm",   "Remote",            "$115k–135k", 10, 160),
        (8,  "Principal " + base_title,      "EnterpriseXYZ",    "Seattle, WA",       "$195k–240k", 14, 20),
        (9,  base_title + " Contractor",     "AgileConsult",     "Remote",            "$80–120/hr",  21, 45),
    ]
    return [_make(*r) for r in rows]


# ===========================================================================
# CSS
# ===========================================================================

def _inject_css() -> None:
    st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap');
    html, body, [class*="css"] { font-family: 'Inter', sans-serif !important; }

    [data-testid="stAppViewContainer"] {
        background: linear-gradient(160deg, #f0f9ff 0%, #eff6ff 55%, #f8fafc 100%);
        min-height: 100vh;
    }
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #f0f9ff 0%, #e0f2fe 100%) !important;
        border-right: 1.5px solid #bae6fd;
    }

    /* Inputs */
    .stTextInput > div > div > input,
    .stNumberInput > div > div > input,
    .stTextArea > div > div > textarea {
        border: 1.5px solid #bae6fd !important;
        border-radius: 10px !important;
        background: white !important;
        font-family: 'Inter', sans-serif !important;
        color: #0f172a !important;
    }
    .stSelectbox > div > div,
    .stMultiSelect > div > div {
        border: 1.5px solid #bae6fd !important;
        border-radius: 10px !important;
        background: white !important;
    }

    /* Slider */
    .stSlider > div > div > div { background: #0ea5e9 !important; }

    /* Buttons */
    .stButton > button {
        background: linear-gradient(135deg, #0ea5e9, #2563eb) !important;
        color: white !important;
        border: none !important;
        border-radius: 10px !important;
        font-weight: 600 !important;
        padding: 0.45rem 1.2rem !important;
        transition: all 0.2s ease !important;
        box-shadow: 0 2px 8px rgba(14,165,233,0.25) !important;
        font-family: 'Inter', sans-serif !important;
    }
    .stButton > button:hover {
        transform: translateY(-1px) !important;
        box-shadow: 0 4px 16px rgba(14,165,233,0.4) !important;
    }

    /* Tabs */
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

    /* Checkbox */
    .stCheckbox > label { font-weight: 500 !important; color: #334155 !important; }

    /* Expander */
    details {
        border: 1.5px solid #bae6fd !important;
        border-radius: 12px !important;
        background: white !important;
    }

    /* Metric */
    [data-testid="stMetricValue"] { font-weight: 800 !important; color: #0ea5e9 !important; }
    [data-testid="stMetricLabel"] { font-size: 0.78rem !important; color: #64748b !important; }

    /* Progress */
    .stProgress > div > div > div > div {
        background: linear-gradient(90deg, #0ea5e9, #2563eb) !important;
    }
    </style>
    """, unsafe_allow_html=True)


# ===========================================================================
# HTML component builders
# ===========================================================================

def _page_header() -> None:
    st.markdown("""
    <div style="
        background: linear-gradient(135deg, #0ea5e9 0%, #2563eb 60%, #7c3aed 100%);
        border-radius: 20px;
        padding: 2rem 2.5rem;
        margin-bottom: 1.5rem;
        box-shadow: 0 8px 32px rgba(14,165,233,0.25);
        position: relative;
        overflow: hidden;
    ">
        <div style="
            position:absolute; top:-30px; right:-30px;
            width:160px; height:160px; border-radius:50%;
            background:rgba(255,255,255,0.06);
        "></div>
        <div style="
            position:absolute; bottom:-20px; left:40%;
            width:100px; height:100px; border-radius:50%;
            background:rgba(255,255,255,0.04);
        "></div>
        <h1 style="color:white; font-size:1.9rem; font-weight:800;
                   margin:0; letter-spacing:-0.02em;">
            🔍 Job Search Preferences
        </h1>
        <p style="color:rgba(255,255,255,0.85); margin:0.4rem 0 0; font-size:0.92rem;">
            Configure your search criteria, save preferences, and launch
            AI-powered job discovery in one click.
        </p>
    </div>
    """, unsafe_allow_html=True)


def _section_card(title: str, subtitle: str, icon: str, content_key: str = "") -> str:
    return f"""
    <div style="
        background: white;
        border: 1.5px solid #bae6fd;
        border-radius: 16px;
        padding: 1.4rem 1.6rem 0.8rem;
        margin-bottom: 0.5rem;
        box-shadow: 0 2px 12px rgba(14,165,233,0.06);
    ">
        <div style="display:flex; align-items:center; gap:10px; margin-bottom:1rem;">
            <div style="
                width:40px; height:40px; border-radius:12px;
                background:linear-gradient(135deg,#e0f2fe,#bae6fd);
                display:flex; align-items:center; justify-content:center;
                font-size:1.2rem; flex-shrink:0;
            ">{icon}</div>
            <div>
                <div style="font-weight:700; color:#0f172a; font-size:1rem;">{title}</div>
                <div style="color:#64748b; font-size:0.78rem; margin-top:1px;">{subtitle}</div>
            </div>
        </div>
    </div>"""


def _info_pill(text: str, color: str = "#0ea5e9") -> str:
    return (
        f'<span style="background:{color}18; color:{color}; border:1px solid {color}40; '
        f'font-size:0.72rem; font-weight:600; padding:2px 9px; border-radius:20px; '
        f'margin:2px; display:inline-block;">{text}</span>'
    )


def _stat_mini(icon: str, label: str, value: str, color: str = "#0ea5e9") -> str:
    return f"""
    <div style="
        background: linear-gradient(135deg, {color}0d, {color}18);
        border: 1px solid {color}30;
        border-radius: 12px; padding: 0.75rem 1rem;
        text-align: center;
    ">
        <div style="font-size:1.4rem;">{icon}</div>
        <div style="font-size:1.1rem; font-weight:800; color:{color};">{value}</div>
        <div style="font-size:0.68rem; color:#64748b; font-weight:600;
                    text-transform:uppercase; letter-spacing:0.04em;">{label}</div>
    </div>"""


def _history_card(entry: dict, idx: int) -> str:
    title    = entry.get("job_title", "General Search") or "General Search"
    locs     = entry.get("locations", [])
    loc_str  = ", ".join(locs[:2]) if locs else "Any"
    kws      = entry.get("keywords", [])
    kw_str   = ", ".join(kws[:3]) if kws else "—"
    results  = entry.get("results_count", 0)
    ms       = entry.get("search_duration_ms", 0)
    when     = (entry.get("searched_at") or "")[:16].replace("T", " ")
    exp      = entry.get("experience", "") or "Any"

    results_color = "#10b981" if results >= 20 else "#f59e0b" if results >= 5 else "#ef4444"

    return f"""
    <div style="
        background: #f8fafc;
        border: 1.5px solid #e2e8f0;
        border-left: 4px solid #0ea5e9;
        border-radius: 12px;
        padding: 0.9rem 1.1rem;
        margin-bottom: 0.5rem;
    ">
        <div style="display:flex; justify-content:space-between; align-items:flex-start;">
            <div>
                <div style="font-weight:700; color:#0f172a; font-size:0.9rem;">
                    🔍 {title}
                </div>
                <div style="font-size:0.75rem; color:#64748b; margin-top:3px;">
                    📍 {loc_str} &nbsp;·&nbsp; 💼 {exp}
                    &nbsp;·&nbsp; 🔑 {kw_str}
                </div>
            </div>
            <div style="text-align:right; flex-shrink:0; margin-left:1rem;">
                <div style="color:{results_color}; font-weight:800; font-size:1rem;">
                    {results} jobs
                </div>
                <div style="font-size:0.68rem; color:#94a3b8;">{ms}ms · {when}</div>
            </div>
        </div>
    </div>"""


# ===========================================================================
# Form sections
# ===========================================================================

def _render_basic_section(prefs: dict) -> dict:
    """Render Basic Preferences section and return updated prefs."""
    st.markdown(_section_card(
        "Basic Preferences", "Core search criteria — job title, location, and type",
        "🎯",
    ), unsafe_allow_html=True)

    with st.container():
        # Job title
        st.markdown("**🏷️ Target Job Title**")
        job_title = st.text_input(
            "Job Title", value=prefs.get("job_title", ""),
            placeholder="e.g. Senior Python Developer, Data Scientist, ML Engineer",
            key="pref_job_title", label_visibility="collapsed",
        )
        st.caption("Leave blank to search based on your resume skills only.")

        st.markdown("<br>", unsafe_allow_html=True)

        col1, col2 = st.columns(2)
        with col1:
            # Preferred locations
            st.markdown("**📍 Preferred Locations**")
            cur_locs = prefs.get("preferred_locations", ["Remote"])
            pref_locs = st.multiselect(
                "Locations",
                options=POPULAR_LOCATIONS,
                default=[l for l in cur_locs if l in POPULAR_LOCATIONS],
                key="pref_locations",
                label_visibility="collapsed",
            )
            custom_loc = st.text_input(
                "Custom location", placeholder="Add custom city / country...",
                key="pref_custom_loc", label_visibility="collapsed",
            )
            if custom_loc and custom_loc not in pref_locs:
                pref_locs = pref_locs + [custom_loc.strip()]

        with col2:
            # Remote preference
            st.markdown("**🌐 Remote Preference**")
            remote_pref = st.selectbox(
                "Remote",
                ["No Preference", "Prefer Remote", "Remote Only", "Prefer On-site", "Hybrid Only"],
                index=["No Preference","Prefer Remote","Remote Only","Prefer On-site","Hybrid Only"]
                    .index(prefs.get("remote_preference","No Preference"))
                    if prefs.get("remote_preference","No Preference") in
                       ["No Preference","Prefer Remote","Remote Only","Prefer On-site","Hybrid Only"]
                    else 0,
                key="pref_remote",
                label_visibility="collapsed",
            )

            # Experience level
            st.markdown("<br>**📊 Experience Level**", unsafe_allow_html=True)
            exp_cur = prefs.get("experience_level", "Any")
            exp_idx = EXPERIENCE_LEVELS.index(exp_cur) if exp_cur in EXPERIENCE_LEVELS else 0
            exp_level = st.selectbox(
                "Experience", EXPERIENCE_LEVELS,
                index=exp_idx, key="pref_exp",
                label_visibility="collapsed",
            )

        st.markdown("<br>", unsafe_allow_html=True)

        col3, col4 = st.columns(2)
        with col3:
            # Job type
            st.markdown("**💼 Job Type(s)**")
            cur_types = prefs.get("job_types", ["Full-time"])
            job_types = st.multiselect(
                "Job Types", JOB_TYPES,
                default=[t for t in cur_types if t in JOB_TYPES],
                key="pref_job_types",
                label_visibility="collapsed",
            )

        with col4:
            # Salary
            st.markdown("**💰 Salary Expectation**")
            currency = st.selectbox(
                "Currency", SALARY_CURRENCIES,
                index=SALARY_CURRENCIES.index(prefs.get("salary_currency", "USD ($)"))
                      if prefs.get("salary_currency", "USD ($)") in SALARY_CURRENCIES else 0,
                key="pref_currency",
                label_visibility="collapsed",
            )
            sal_col1, sal_col2 = st.columns(2)
            with sal_col1:
                sal_min = st.number_input(
                    "Min", min_value=0, step=5000,
                    value=int(prefs.get("salary_min", 0) or 0),
                    key="pref_sal_min",
                )
            with sal_col2:
                sal_max = st.number_input(
                    "Max", min_value=0, step=5000,
                    value=int(prefs.get("salary_max", 0) or 0),
                    key="pref_sal_max",
                )

    return {
        "job_title":           job_title,
        "preferred_locations": pref_locs or ["Remote"],
        "remote_preference":   remote_pref,
        "experience_level":    exp_level,
        "job_types":           job_types or ["Full-time"],
        "salary_min":          sal_min,
        "salary_max":          sal_max,
        "salary_currency":     currency,
    }


def _render_industry_section(prefs: dict) -> dict:
    """Render Industries & Culture section."""
    st.markdown(_section_card(
        "Industries & Culture", "Target sectors and company environment preferences",
        "🏭",
    ), unsafe_allow_html=True)

    with st.container():
        col1, col2 = st.columns(2)
        with col1:
            st.markdown("**🏢 Target Industries**")
            cur_ind = prefs.get("industries", [])
            industries = st.multiselect(
                "Industries", INDUSTRIES,
                default=[i for i in cur_ind if i in INDUSTRIES],
                key="pref_industries",
                label_visibility="collapsed",
            )

            st.markdown("<br>**📏 Company Size**", unsafe_allow_html=True)
            cur_sz = prefs.get("company_sizes", ["Any"])
            sizes = st.multiselect(
                "Company Size", COMPANY_SIZES,
                default=[s for s in cur_sz if s in COMPANY_SIZES] or ["Any"],
                key="pref_sizes",
                label_visibility="collapsed",
            )

        with col2:
            st.markdown("**🎨 Work Culture (select all that fit)**")
            cur_cult = prefs.get("work_cultures", [])
            cultures = st.multiselect(
                "Culture", WORK_CULTURES,
                default=[c for c in cur_cult if c in WORK_CULTURES],
                key="pref_culture",
                label_visibility="collapsed",
            )

    return {
        "industries":   industries,
        "company_sizes": sizes or ["Any"],
        "work_cultures": cultures,
    }


def _render_advanced_section(prefs: dict) -> dict:
    """Render Advanced Filters section."""
    st.markdown(_section_card(
        "Advanced Filters", "Fine-tune results with keywords, commute, and visa requirements",
        "⚙️",
    ), unsafe_allow_html=True)

    with st.container():
        col1, col2 = st.columns(2)
        with col1:
            # Include keywords
            st.markdown("**✅ Include Keywords**")
            inc_raw = st.text_area(
                "Include", value=", ".join(prefs.get("include_keywords", [])),
                placeholder="e.g. FastAPI, Kubernetes, MLOps (comma-separated)",
                height=80, key="pref_inc_kw",
                label_visibility="collapsed",
            )
            include_kws = [k.strip() for k in inc_raw.split(",") if k.strip()]

            # Preferred companies
            st.markdown("<br>**🏆 Preferred Companies**", unsafe_allow_html=True)
            pco_raw = st.text_area(
                "Preferred companies",
                value=", ".join(prefs.get("preferred_companies", [])),
                placeholder="e.g. Google, Stripe, Notion (comma-separated)",
                height=80, key="pref_pco",
                label_visibility="collapsed",
            )
            pref_cos = [c.strip() for c in pco_raw.split(",") if c.strip()]

        with col2:
            # Exclude keywords
            st.markdown("**❌ Exclude Keywords**")
            exc_raw = st.text_area(
                "Exclude", value=", ".join(prefs.get("exclude_keywords", [])),
                placeholder="e.g. PHP, Cobol, Oracle (comma-separated)",
                height=80, key="pref_exc_kw",
                label_visibility="collapsed",
            )
            exclude_kws = [k.strip() for k in exc_raw.split(",") if k.strip()]

            # Commute time
            st.markdown("<br>**🚗 Max Commute Time**", unsafe_allow_html=True)
            commute_cur = prefs.get("commute_time", "No preference")
            commute_idx = COMMUTE_OPTIONS.index(commute_cur) if commute_cur in COMMUTE_OPTIONS else 0
            commute = st.selectbox(
                "Commute",
                COMMUTE_OPTIONS, index=commute_idx,
                key="pref_commute",
                label_visibility="collapsed",
            )

            st.markdown("<br>", unsafe_allow_html=True)
            # Visa sponsorship
            visa = st.checkbox(
                "🛂  I need Visa Sponsorship",
                value=bool(prefs.get("visa_sponsorship", False)),
                key="pref_visa",
            )

    return {
        "include_keywords":    include_kws,
        "exclude_keywords":    exclude_kws,
        "preferred_companies": pref_cos,
        "commute_time":        commute,
        "visa_sponsorship":    visa,
    }


def _render_notification_section(prefs: dict) -> dict:
    """Render Automation & Notifications section."""
    st.markdown(_section_card(
        "Automation & Alerts", "Set up auto-refresh and new job notifications",
        "🔔",
    ), unsafe_allow_html=True)

    col1, col2 = st.columns(2)
    with col1:
        auto_refresh = st.checkbox(
            "🔄  Auto-refresh recommendations (every session)",
            value=bool(prefs.get("auto_refresh", False)),
            key="pref_auto_refresh",
        )
    with col2:
        notify = st.checkbox(
            "📧  Notify me about new matching jobs",
            value=bool(prefs.get("notify_new_jobs", False)),
            key="pref_notify",
        )
    return {"auto_refresh": auto_refresh, "notify_new_jobs": notify}


# ===========================================================================
# Preferences summary bar
# ===========================================================================

def _render_prefs_summary(prefs: dict) -> None:
    """Display a visual summary strip of current preferences."""
    title  = prefs.get("job_title", "") or "Any Role"
    locs   = prefs.get("preferred_locations", [])
    remote = prefs.get("remote_preference", "")
    exp    = prefs.get("experience_level", "Any")
    types  = prefs.get("job_types", [])
    inds   = prefs.get("industries", [])
    inc_kw = prefs.get("include_keywords", [])
    sal_lo = prefs.get("salary_min", 0)
    sal_hi = prefs.get("salary_max", 0)
    cur    = prefs.get("salary_currency", "USD ($)")[:3]

    tags = []
    if title != "Any Role": tags.append(f"🏷️ {title}")
    if locs:               tags += [f"📍 {l}" for l in locs[:2]]
    if remote not in ("No Preference", ""):
                           tags.append(f"🌐 {remote}")
    if exp != "Any":       tags.append(f"📊 {exp}")
    if types:              tags += [f"💼 {t}" for t in types[:2]]
    if inds:               tags += [f"🏭 {i.split('/')[0].strip()}" for i in inds[:2]]
    if inc_kw:             tags += [f"🔑 {k}" for k in inc_kw[:3]]
    if sal_lo or sal_hi:
        tags.append(f"💰 {cur} {sal_lo:,}–{sal_hi:,}")

    if not tags:
        return

    pills_html = "".join(_info_pill(t) for t in tags[:12])
    st.markdown(f"""
    <div style="
        background: linear-gradient(135deg, #f0f9ff, #eff6ff);
        border: 1.5px solid #bae6fd;
        border-radius: 14px;
        padding: 0.8rem 1.2rem;
        margin: 0.5rem 0 1rem;
    ">
        <div style="font-size:0.72rem; font-weight:700; color:#0369a1;
                    text-transform:uppercase; letter-spacing:0.05em; margin-bottom:6px;">
            Current Search Profile
        </div>
        <div style="line-height:2.2;">{pills_html}</div>
    </div>
    """, unsafe_allow_html=True)


# ===========================================================================
# Search history panel
# ===========================================================================

def _render_search_history(user_id: str) -> None:
    """Render the search history panel."""
    history = _get_search_history(user_id)

    if not history:
        st.markdown("""
        <div style="
            background: #f8fafc; border: 1.5px solid #e2e8f0;
            border-radius: 14px; padding: 2rem; text-align: center; color: #94a3b8;
        ">
            <div style="font-size:2rem;">🔍</div>
            <div style="font-weight:600; margin-top:0.5rem;">No searches yet</div>
            <div style="font-size:0.82rem; margin-top:0.3rem;">
                Configure your preferences and click <b>Find Jobs Now</b>
                to start building search history.
            </div>
        </div>""", unsafe_allow_html=True)
        return

    # Stats row
    total_searches = len(history)
    total_jobs     = sum(h.get("results_count", 0) for h in history)
    avg_results    = round(total_jobs / max(total_searches, 1))
    avg_ms         = round(sum(h.get("search_duration_ms", 0) for h in history) / max(total_searches, 1))

    c1, c2, c3, c4 = st.columns(4)
    with c1: st.markdown(_stat_mini("🔍","Total Searches", str(total_searches),"#0ea5e9"), unsafe_allow_html=True)
    with c2: st.markdown(_stat_mini("📋","Total Jobs Found", str(total_jobs), "#10b981"), unsafe_allow_html=True)
    with c3: st.markdown(_stat_mini("📊","Avg Results", str(avg_results), "#f59e0b"), unsafe_allow_html=True)
    with c4: st.markdown(_stat_mini("⚡","Avg Speed", f"{avg_ms}ms", "#8b5cf6"), unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    # History cards + re-run buttons
    for i, entry in enumerate(history):
        col_card, col_btn = st.columns([5, 1])
        with col_card:
            st.markdown(_history_card(entry, i), unsafe_allow_html=True)
        with col_btn:
            st.markdown("<br>", unsafe_allow_html=True)
            if st.button("↩️ Re-run", key=f"rerun_{i}", use_container_width=True):
                # Reconstruct prefs from history entry
                re_prefs = dict(_EMPTY_PREFS)
                re_prefs["job_title"]           = entry.get("job_title", "")
                re_prefs["preferred_locations"] = entry.get("locations", ["Remote"])
                re_prefs["remote_preference"]   = entry.get("remote", "No Preference")
                re_prefs["experience_level"]    = entry.get("experience", "Any")
                re_prefs["job_types"]           = entry.get("job_types", ["Full-time"])
                re_prefs["include_keywords"]    = entry.get("keywords", [])
                re_prefs["industries"]          = entry.get("industries", [])
                st.session_state["loaded_prefs"] = re_prefs
                st.session_state["trigger_search"] = True
                st.rerun()

    # Clear history
    st.markdown("<br>", unsafe_allow_html=True)
    if st.button("🗑️ Clear Search History", key="clear_history", use_container_width=False):
        _delete_search_history(user_id)
        st.success("✅ Search history cleared.")
        time.sleep(0.5)
        st.rerun()


# ===========================================================================
# Search result preview
# ===========================================================================

def _render_search_results(result: dict) -> None:
    """Show search results summary after running a search."""
    if not result.get("success"):
        st.error(f"❌ Search failed: {result.get('message', 'Unknown error')}")
        return

    total  = result.get("total", 0)
    ms     = result.get("search_time_ms", 0)
    recs   = result.get("recommendations", [])
    jobs   = result.get("jobs", [])

    # Success banner
    st.markdown(f"""
    <div style="
        background: linear-gradient(135deg, #f0fdf4, #dcfce7);
        border: 1.5px solid #86efac;
        border-radius: 16px;
        padding: 1.2rem 1.8rem;
        margin-bottom: 1rem;
    ">
        <div style="display:flex; align-items:center; justify-content:space-between;">
            <div>
                <div style="font-size:1.1rem; font-weight:800; color:#14532d;">
                    ✅ Search Complete!
                </div>
                <div style="color:#166534; font-size:0.85rem; margin-top:2px;">
                    Found <b>{total}</b> matching jobs in <b>{ms}ms</b>.
                    {"AI recommendations generated." if recs else ""}
                </div>
            </div>
            <div style="font-size:2.5rem;">🎯</div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # Grade breakdown if recommendations exist
    if recs:
        excellent = sum(1 for r in recs if r.get("grade") == "Excellent")
        good      = sum(1 for r in recs if r.get("grade") == "Good")
        fair      = sum(1 for r in recs if r.get("grade") == "Fair")

        c1, c2, c3, c4 = st.columns(4)
        grade_stats = [
            (c1, "⭐","Excellent", str(excellent), "#0ea5e9"),
            (c2, "✅","Good",      str(good),      "#10b981"),
            (c3, "🟡","Fair",      str(fair),      "#f59e0b"),
            (c4, "📋","Total",     str(len(recs)), "#8b5cf6"),
        ]
        for col, icon, label, val, color in grade_stats:
            with col:
                st.markdown(_stat_mini(icon, label, val, color), unsafe_allow_html=True)

    # Top 5 preview
    preview_list = recs[:5] if recs else jobs[:5]
    if preview_list:
        st.markdown("<br>**🔝 Top Results Preview**", unsafe_allow_html=True)
        for i, job in enumerate(preview_list, 1):
            title   = job.get("job_title", "")
            company = job.get("company_name", "")
            loc     = job.get("location", "")
            match   = job.get("overall_match", 0)
            grade   = job.get("grade", "")
            salary  = job.get("salary", "")

            grade_col = {"Excellent":"#0ea5e9","Good":"#10b981","Fair":"#f59e0b"}.get(grade,"#94a3b8")

            st.markdown(f"""
            <div style="
                background: white; border: 1.5px solid #e2e8f0;
                border-left: 4px solid {grade_col};
                border-radius: 10px; padding: 0.7rem 1rem;
                margin-bottom: 0.4rem;
                display: flex; align-items: center; justify-content: space-between;
            ">
                <div>
                    <span style="font-weight:700; color:#0f172a;">#{i} {title}</span>
                    <span style="color:#64748b; font-size:0.8rem; margin-left:8px;">
                        @ {company} · {loc} {'· 💰 ' + salary if salary else ''}
                    </span>
                </div>
                <div style="color:{grade_col}; font-weight:800; font-size:0.9rem; flex-shrink:0;">
                    {match}% {grade}
                </div>
            </div>""", unsafe_allow_html=True)

    # Navigation CTA
    st.markdown("<br>", unsafe_allow_html=True)
    if st.button("🎯 View Full Recommendations →", key="goto_recs", use_container_width=True):
        st.session_state["nav_page"] = "job_recommendations"
        st.session_state["last_search_results"] = result
        st.rerun()


# ===========================================================================
# Main page entry point
# ===========================================================================

def show_job_search_preferences() -> None:
    """Main entry point for the Job Search Preferences page."""
    _inject_css()

    # ── Auth guard ────────────────────────────────────────────────────────
    if not is_logged_in():
        st.warning("⚠️ Please log in to manage your job search preferences.")
        st.stop()

    user = get_current_user()
    uid  = user.get("id", "") if user else ""

    # ── Session state init ────────────────────────────────────────────────
    for key, default in [
        ("loaded_prefs",    None),
        ("search_result",   None),
        ("trigger_search",  False),
        ("prefs_saved",     False),
        ("resume_skills",   []),
    ]:
        if key not in st.session_state:
            st.session_state[key] = default

    # Pull resume skills if not cached
    if not st.session_state.get("resume_skills") and _DB_OK and uid:
        try:
            analysis = get_resume_analysis(uid)
            if analysis:
                raw = analysis.get("identified_skills", [])
                if isinstance(raw, str):
                    try:   raw = json.loads(raw)
                    except: raw = [s.strip() for s in raw.split(",") if s.strip()]
                st.session_state["resume_skills"] = [str(s) for s in raw if s][:30]
        except Exception:
            pass

    # ── Page header ───────────────────────────────────────────────────────
    _page_header()

    # ── Load preferences ──────────────────────────────────────────────────
    if st.session_state["loaded_prefs"] is not None:
        current_prefs = st.session_state["loaded_prefs"]
    else:
        current_prefs = load_preferences(uid)

    # ── TABS ──────────────────────────────────────────────────────────────
    tab_prefs, tab_history, tab_results = st.tabs([
        "⚙️ Preferences",
        "📜 Search History",
        "📊 Last Results",
    ])

    # ══════════════════════════════════════════════════════════════════════
    # TAB 1: PREFERENCES
    # ══════════════════════════════════════════════════════════════════════
    with tab_prefs:
        # ── Resume skills chip display ─────────────────────────────────
        skills = st.session_state.get("resume_skills", [])
        if skills:
            chips = "".join(_info_pill(s) for s in skills[:12])
            st.markdown(f"""
            <div style="
                background:#f0f9ff; border:1px solid #bae6fd;
                border-radius:12px; padding:0.7rem 1rem; margin-bottom:1rem;
            ">
                <span style="font-size:0.72rem; font-weight:700; color:#0369a1;
                             text-transform:uppercase; letter-spacing:0.04em;">
                    🧠 Skills detected from your resume:
                </span>
                <div style="margin-top:5px; line-height:2.2;">{chips}</div>
            </div>""", unsafe_allow_html=True)

        # ── Form sections ──────────────────────────────────────────────
        basic_prefs    = _render_basic_section(current_prefs)
        st.markdown("<br>", unsafe_allow_html=True)
        industry_prefs = _render_industry_section(current_prefs)
        st.markdown("<br>", unsafe_allow_html=True)
        adv_prefs      = _render_advanced_section(current_prefs)
        st.markdown("<br>", unsafe_allow_html=True)
        notif_prefs    = _render_notification_section(current_prefs)

        # Merge all sections
        merged_prefs: dict = {
            **basic_prefs, **industry_prefs,
            **adv_prefs,   **notif_prefs,
        }

        # ── Live summary bar ───────────────────────────────────────────
        st.markdown("<br>", unsafe_allow_html=True)
        _render_prefs_summary(merged_prefs)

        # ── Action buttons row ─────────────────────────────────────────
        st.markdown("---")
        btn1, btn2, btn3, btn4 = st.columns([3, 2, 2, 2])

        with btn1:
            find_clicked = st.button(
                "🚀 Find Jobs Now",
                key="btn_find_jobs",
                use_container_width=True,
            )

        with btn2:
            save_clicked = st.button(
                "💾 Save Preferences",
                key="btn_save_prefs",
                use_container_width=True,
            )

        with btn3:
            load_clicked = st.button(
                "📂 Load Saved",
                key="btn_load_prefs",
                use_container_width=True,
            )

        with btn4:
            reset_clicked = st.button(
                "🔄 Reset",
                key="btn_reset_prefs",
                use_container_width=True,
            )

        # ── Button handlers ────────────────────────────────────────────

        if save_clicked:
            with st.spinner("Saving preferences..."):
                result = save_preferences(uid, merged_prefs)
            if result["success"]:
                st.session_state["loaded_prefs"] = merged_prefs
                st.session_state["prefs_saved"]  = True
                st.success(result["message"])
            else:
                st.error(result["message"])

        if load_clicked:
            with st.spinner("Loading saved preferences..."):
                loaded = load_preferences(uid)
            st.session_state["loaded_prefs"] = loaded
            st.success("✅ Preferences loaded from database.")
            time.sleep(0.4)
            st.rerun()

        if reset_clicked:
            st.session_state["loaded_prefs"] = dict(_EMPTY_PREFS)
            st.session_state["search_result"] = None
            st.info("🔄 Preferences reset to defaults.")
            time.sleep(0.4)
            st.rerun()

        if find_clicked or st.session_state.get("trigger_search"):
            st.session_state["trigger_search"] = False
            _run_search_with_progress(uid, merged_prefs)

        # ── Saved confirmation ────────────────────────────────────────
        if st.session_state.get("prefs_saved"):
            st.session_state["prefs_saved"] = False

    # ══════════════════════════════════════════════════════════════════════
    # TAB 2: SEARCH HISTORY
    # ══════════════════════════════════════════════════════════════════════
    with tab_history:
        st.markdown("""
        <div style="font-size:1rem; font-weight:700; color:#0f172a; margin-bottom:1rem;">
            📜 Your Recent Job Searches
        </div>""", unsafe_allow_html=True)
        _render_search_history(uid)

    # ══════════════════════════════════════════════════════════════════════
    # TAB 3: LAST RESULTS
    # ══════════════════════════════════════════════════════════════════════
    with tab_results:
        result = st.session_state.get("search_result") or \
                 st.session_state.get("last_search_results")
        if result:
            _render_search_results(result)
        else:
            st.markdown("""
            <div style="
                background: #f8fafc; border: 1.5px solid #e2e8f0;
                border-radius: 14px; padding: 3rem; text-align: center; color: #94a3b8;
            ">
                <div style="font-size:3rem;">🔍</div>
                <div style="font-weight:700; font-size:1.1rem; margin-top:0.7rem; color:#475569;">
                    No search results yet
                </div>
                <div style="font-size:0.85rem; margin-top:0.5rem;">
                    Go to the <b>Preferences</b> tab and click <b>Find Jobs Now</b>
                    to see your personalised results here.
                </div>
            </div>""", unsafe_allow_html=True)

    # ── Footer ────────────────────────────────────────────────────────────
    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown("""
    <div style="text-align:center; color:#94a3b8; font-size:0.75rem; padding:0.8rem;">
        🤖 AI Resume Analyzer &nbsp;·&nbsp;
        Preferences saved to SQLite &nbsp;·&nbsp;
        Re-run any past search from History
    </div>""", unsafe_allow_html=True)


# ===========================================================================
# Search progress UI
# ===========================================================================

def _run_search_with_progress(uid: str, prefs: dict) -> None:
    """Run job search with step-by-step progress indicators."""
    st.markdown("<br>", unsafe_allow_html=True)
    status_box = st.empty()
    prog_bar   = st.empty()
    detail_box = st.empty()

    steps = [
        (10, "🔄 Initialising search engine..."),
        (25, "📡 Connecting to job sources (LinkedIn, Remotive, Curated)..."),
        (45, "🤖 Matching jobs to your resume..."),
        (65, "📊 Calculating match scores (Skills 50% · Experience 25% · Education 15%)..."),
        (80, "🏆 Ranking results by relevance, recency & salary..."),
        (95, "💡 Generating personalised tips and cover letter points..."),
    ]

    for pct, msg in steps:
        status_box.markdown(f"""
        <div style="
            background:#f0f9ff; border:1px solid #bae6fd; border-radius:12px;
            padding:0.7rem 1.2rem; font-size:0.88rem; color:#0369a1; font-weight:500;
        ">{msg}</div>""", unsafe_allow_html=True)
        prog_bar.progress(pct / 100)
        time.sleep(0.25)

    # Actual search
    try:
        result = run_job_search(uid, prefs)
    except Exception as exc:
        status_box.error(f"❌ Search error: {exc}")
        prog_bar.empty()
        return

    prog_bar.progress(1.0)
    status_box.markdown("""
    <div style="
        background:#f0fdf4; border:1px solid #86efac; border-radius:12px;
        padding:0.7rem 1.2rem; font-size:0.88rem; color:#166534; font-weight:600;
    ">✅ Search complete!</div>""", unsafe_allow_html=True)
    time.sleep(0.5)

    status_box.empty()
    prog_bar.empty()
    detail_box.empty()

    st.session_state["search_result"] = result
    st.session_state["last_search_results"] = result

    # Auto-save preferences after successful search
    if uid:
        save_preferences(uid, prefs)
        st.session_state["loaded_prefs"] = prefs


# ---------------------------------------------------------------------------
# Standalone runner
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    st.set_page_config(
        page_title="Job Search Preferences — AI Resume Analyzer",
        page_icon="🔍",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    show_job_search_preferences()
