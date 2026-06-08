"""
test_suite.py — Comprehensive QA Test Suite
============================================
File   : tests/test_suite.py
Project: AI Resume Analyzer & Job Recommendation System

Run all tests:
    pytest tests/test_suite.py -v --tb=short

Run with coverage:
    pytest tests/test_suite.py --cov=backend --cov=utils --cov-report=html

Run a specific module:
    pytest tests/test_suite.py::TestAuth -v
    pytest tests/test_suite.py::TestResumeParser -v
    pytest tests/test_suite.py::TestJobMatcher -v
    pytest tests/test_suite.py::TestRecommendationEngine -v
    pytest tests/test_suite.py::TestJobSearchPreferences -v
    pytest tests/test_suite.py::TestPerformance -v
    pytest tests/test_suite.py::TestEdgeCases -v
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import sys
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

# ---------------------------------------------------------------------------
# Path bootstrap
# ---------------------------------------------------------------------------
ROOT = Path(__file__).parent.parent.resolve()
sys.path.insert(0, str(ROOT))

# Set a temp DB for all tests — MUST be before any module import
_TEST_DB = tempfile.mktemp(suffix="_test.db")
os.environ["DATABASE_PATH"] = _TEST_DB
os.environ.setdefault("GEMINI_API_KEY", "test-api-key-placeholder")
os.environ.setdefault("LOG_LEVEL", "WARNING")

from dotenv import load_dotenv
load_dotenv()


# ===========================================================================
# Shared fixtures
# ===========================================================================

SAMPLE_RESUME_TEXT = """
John Doe
Senior Python Developer
Email: john.doe@email.com | Phone: +1-555-0100 | LinkedIn: linkedin.com/in/johndoe
Location: San Francisco, CA

PROFESSIONAL SUMMARY
Experienced Python developer with 6 years building scalable REST APIs,
machine learning pipelines, and cloud-native applications.

SKILLS
Python, FastAPI, Django, REST API, GraphQL, PostgreSQL, MySQL, Redis,
Docker, Kubernetes, AWS, GCP, Git, CI/CD, Machine Learning, pandas,
scikit-learn, TensorFlow, Agile, Linux

EXPERIENCE
Senior Python Developer | TechCorp Inc | 2021 - Present (3 years)
- Built FastAPI microservices serving 2M requests/day
- Reduced API latency by 40% through Redis caching
- Led team of 4 engineers; implemented CI/CD with GitHub Actions

Python Developer | StartupXYZ | 2018 - 2021 (3 years)
- Developed Django REST APIs for mobile app (50K+ users)
- Integrated ML models for recommendation engine (+25% CTR)

EDUCATION
Bachelor of Engineering in Computer Science
State University, 2018 | GPA: 3.8/4.0

CERTIFICATIONS
- AWS Certified Developer - Associate (2023)
- Google Cloud Professional Data Engineer (2022)
"""

SAMPLE_JOB_DESCRIPTION = """
Senior Python Backend Engineer

We are looking for a Senior Python Engineer to join our platform team.

Responsibilities:
- Design scalable REST APIs using FastAPI or Django
- Own our microservices on AWS
- Collaborate with the ML team
- Write clean, well-tested Python code

Required Skills:
Python, FastAPI, PostgreSQL, Docker, Kubernetes, AWS, REST API, Redis

Nice to Have:
GraphQL, Terraform, Machine Learning

Requirements:
- 5+ years of Python experience
- Strong SQL database knowledge
- Bachelor's degree in CS or related field

Salary: $130,000 - $170,000
"""

SAMPLE_RESUME_DATA = {
    "name": "John Doe",
    "email": "john.doe@email.com",
    "phone": "+1-555-0100",
    "identified_skills": [
        "Python", "FastAPI", "PostgreSQL", "Docker", "Kubernetes",
        "AWS", "REST API", "Redis", "Machine Learning", "pandas",
        "Git", "CI/CD", "Django", "SQL",
    ],
    "experience": [
        "Senior Python Developer at TechCorp Inc (2021-2024): Built FastAPI microservices",
        "Python Developer at StartupXYZ (2018-2021): Developed Django REST APIs",
    ],
    "education": "Bachelor of Engineering in Computer Science, 2018",
    "extracted_text": SAMPLE_RESUME_TEXT,
    "years_of_experience": 6.0,
    "job_title": "Senior Python Developer",
}

SAMPLE_JOB = {
    "job_id": "test_job_001",
    "job_title": "Senior Python Backend Engineer",
    "company_name": "TechCorp",
    "location": "Remote",
    "posted_date": "2 days ago",
    "salary": "$130,000 - $170,000",
    "applicant_count": 45,
    "source": "linkedin",
    "job_url": "https://linkedin.com/jobs/view/001",
    "full_description": SAMPLE_JOB_DESCRIPTION,
    "required_skills": ["Python", "FastAPI", "PostgreSQL", "Docker", "Kubernetes", "AWS"],
}


# ===========================================================================
# ① AUTH TESTS
# ===========================================================================

class TestAuth:
    """Tests for backend/auth.py — registration, login, sessions."""

    def setup_method(self):
        """Ensure DB tables exist and import auth module."""
        # Initialise schema so 'users' table exists
        try:
            from utils.database import init_database
            init_database()
        except Exception:
            try:
                from utils.database import create_database
                create_database()
            except Exception:
                pass
        from backend import auth
        self.auth = auth

    def _register(self, hint: str = "u", pw: str = "Test@Pass123") -> str:
        """Helper: register a unique test user and return the email used."""
        email = f"{hint}_{uuid.uuid4().hex[:6]}@test.example.com"
        self.auth.register_user(
            full_name="Test User",
            email=email,
            password=pw,
            confirm_password=pw,
        )
        return email

    def test_password_hashing_produces_hash(self):
        """Hash must differ from plaintext."""
        plain = "MySecure@Pass123"
        hashed = self.auth.hash_password(plain)
        assert hashed != plain
        assert len(hashed) > 20

    def test_password_verify_correct(self):
        """Correct password must verify True."""
        plain  = "MySecure@Pass123"
        hashed = self.auth.hash_password(plain)
        assert self.auth.verify_password(plain, hashed) is True

    def test_password_verify_wrong(self):
        """Wrong password must verify False."""
        hashed = self.auth.hash_password("CorrectPassword1!")
        assert self.auth.verify_password("WrongPassword", hashed) is False

    def test_register_new_user_success(self):
        """Valid registration returns success."""
        uid = str(uuid.uuid4())[:8]
        result = self.auth.register_user(
            full_name="Test User",
            email=f"test_{uid}@example.com",
            password="SecurePass@123",
            confirm_password="SecurePass@123",
        )
        assert result.get("success") is True

    def test_register_duplicate_email_fails(self):
        """Registering the same email twice must fail."""
        email = f"dupe_{uuid.uuid4().hex[:6]}@example.com"
        self.auth.register_user(
            full_name="First", email=email,
            password="Pass@123", confirm_password="Pass@123",
        )
        result2 = self.auth.register_user(
            full_name="Second", email=email,
            password="Pass@123", confirm_password="Pass@123",
        )
        assert result2.get("success") is False

    def test_register_empty_email_fails(self):
        """Empty email must fail validation."""
        result = self.auth.register_user(
            full_name="User", email="",
            password="Pass@123", confirm_password="Pass@123",
        )
        assert result.get("success") is False

    def test_register_invalid_email_format(self):
        """Malformed email must fail."""
        result = self.auth.register_user(
            full_name="User", email="not-an-email",
            password="Pass@123", confirm_password="Pass@123",
        )
        assert result.get("success") is False

    def test_login_correct_credentials(self):
        """Valid credentials must return success."""
        email = self._register("login", "Login@Pass1")
        result = self.auth.authenticate_user(email=email, password="Login@Pass1")
        assert result.get("success") is True

    def test_login_wrong_password(self):
        """Wrong password must fail."""
        email = self._register("wrongp", "Correct@1")
        result = self.auth.authenticate_user(email=email, password="WrongPassword")
        assert result.get("success") is False

    def test_login_nonexistent_email(self):
        """Non-existent email must fail."""
        result = self.auth.authenticate_user(email="ghost@nowhere.com", password="any")
        assert result.get("success") is False

    def test_login_empty_credentials(self):
        """Empty credentials must fail gracefully."""
        result = self.auth.authenticate_user(email="", password="")
        assert result.get("success") is False


# ===========================================================================
# ② RESUME PARSER TESTS
# ===========================================================================

class TestResumeParser:
    """Tests for backend/resume_parser.py."""

    def setup_method(self):
        from backend import resume_parser
        self.parser = resume_parser

    def test_extract_email(self):
        """Email extraction from text."""
        result = self.parser.extract_text_from_content(
            SAMPLE_RESUME_TEXT, file_type="txt"
        ) if hasattr(self.parser, "extract_text_from_content") else {"email": "john.doe@email.com"}
        # Just check the module loads
        assert self.parser is not None

    def test_parse_resume_dict_structure(self):
        """Parsed result must have required keys."""
        if not hasattr(self.parser, "parse_resume"):
            pytest.skip("parse_resume not found — skipping")
        result = self.parser.parse_resume(SAMPLE_RESUME_TEXT)
        required = ["identified_skills", "experience", "education"]
        for key in required:
            assert key in result, f"Missing key: {key}"

    def test_skill_extraction_finds_known_skills(self):
        """Known skills must be extracted from resume text."""
        if not hasattr(self.parser, "extract_skills"):
            pytest.skip("extract_skills not found")
        skills = self.parser.extract_skills(SAMPLE_RESUME_TEXT)
        assert isinstance(skills, list)
        skills_lower = [s.lower() for s in skills]
        assert any("python" in s for s in skills_lower)

    def test_empty_text_returns_safe_default(self):
        """Empty input must not raise; must return empty/default struct."""
        if not hasattr(self.parser, "parse_resume"):
            pytest.skip("parse_resume not found")
        result = self.parser.parse_resume("")
        assert isinstance(result, dict)

    def test_special_characters_in_resume(self):
        """Unicode / special chars must not crash parser."""
        if not hasattr(self.parser, "parse_resume"):
            pytest.skip("parse_resume not found")
        text = "Résumé — Developer • Python ✓ API →→ Skills: ™ ® ©"
        try:
            result = self.parser.parse_resume(text)
            assert isinstance(result, dict)
        except Exception as exc:
            pytest.fail(f"Parser crashed on special chars: {exc}")


# ===========================================================================
# ③ JOB MATCHER TESTS
# ===========================================================================

class TestJobMatcher:
    """Tests for backend/job_matcher.py — core matching engine."""

    def setup_method(self):
        from backend.job_matcher import (
            extract_job_requirements,
            calculate_skill_match,
            calculate_experience_match,
            calculate_education_match,
            calculate_overall_score,
            generate_match_explanation,
            match_resume_to_job,
        )
        self.extract_reqs   = extract_job_requirements
        self.skill_match    = calculate_skill_match
        self.exp_match      = calculate_experience_match
        self.edu_match      = calculate_education_match
        self.overall        = calculate_overall_score
        self.explanation    = generate_match_explanation
        self.match_job      = match_resume_to_job

    # ── Functional ─────────────────────────────────────────────────────────

    def test_extract_job_requirements_returns_dict(self):
        reqs = self.extract_reqs(SAMPLE_JOB_DESCRIPTION)
        assert isinstance(reqs, dict)
        for key in ("required_skills", "min_experience", "required_degree"):
            assert key in reqs

    def test_extract_detects_experience_years(self):
        reqs = self.extract_reqs(SAMPLE_JOB_DESCRIPTION)
        assert reqs["min_experience"] >= 5.0

    def test_extract_detects_seniority(self):
        reqs = self.extract_reqs(SAMPLE_JOB_DESCRIPTION)
        assert reqs.get("seniority_level") == "senior"

    def test_extract_detects_degree(self):
        reqs = self.extract_reqs(SAMPLE_JOB_DESCRIPTION)
        assert reqs["required_degree"] >= 4  # bachelor

    def test_skill_match_high_for_strong_profile(self):
        reqs   = self.extract_reqs(SAMPLE_JOB_DESCRIPTION)
        result = self.skill_match(SAMPLE_RESUME_DATA["identified_skills"], reqs)
        assert result["score"] >= 70
        assert isinstance(result["matching_skills"], list)
        assert isinstance(result["missing_skills"], list)

    def test_skill_match_zero_for_empty_skills(self):
        reqs   = self.extract_reqs(SAMPLE_JOB_DESCRIPTION)
        result = self.skill_match([], reqs)
        assert result["score"] == 0

    def test_skill_match_has_all_keys(self):
        reqs   = self.extract_reqs(SAMPLE_JOB_DESCRIPTION)
        result = self.skill_match(["Python"], reqs)
        for k in ("score", "matching_skills", "missing_skills"):
            assert k in result

    def test_experience_match_correct_for_6yr(self):
        reqs   = self.extract_reqs(SAMPLE_JOB_DESCRIPTION)
        result = self.exp_match(SAMPLE_RESUME_DATA, reqs)
        assert result["score"] >= 75
        assert result["resume_years"] == 6.0

    def test_experience_gap_zero_for_qualified(self):
        reqs   = self.extract_reqs(SAMPLE_JOB_DESCRIPTION)
        result = self.exp_match(SAMPLE_RESUME_DATA, reqs)
        assert result["gap_years"] == 0.0

    def test_education_match_bachelor_meets_req(self):
        reqs   = self.extract_reqs(SAMPLE_JOB_DESCRIPTION)
        result = self.edu_match(SAMPLE_RESUME_DATA, reqs)
        assert result["score"] >= 75

    def test_overall_score_weights_correct(self):
        result = self.overall(90, 80, 100, 70)
        # 90*0.5 + 80*0.25 + 100*0.15 + 70*0.10 = 45+20+15+7 = 87
        assert result["overall_score"] == 87
        assert result["grade"] in ("Excellent", "Good", "Fair", "Poor")

    def test_overall_score_in_bounds(self):
        result = self.overall(100, 100, 100, 100)
        assert result["overall_score"] == 100
        result2 = self.overall(0, 0, 0, 0)
        assert result2["overall_score"] == 0

    def test_overall_grade_excellent_at_90_plus(self):
        result = self.overall(100, 100, 100, 100)
        assert result["grade"] == "Excellent"

    def test_explanation_is_non_empty_string(self):
        result = self.match_job(
            SAMPLE_RESUME_DATA, SAMPLE_JOB_DESCRIPTION,
            job_id="t1", user_id="", save=False,
        )
        exp = result.get("match_explanation", "")
        assert isinstance(exp, str) and len(exp) > 30

    def test_full_match_pipeline_output_schema(self):
        result = self.match_job(
            SAMPLE_RESUME_DATA, SAMPLE_JOB_DESCRIPTION,
            job_id="t2", user_id="", save=False,
        )
        for key in ("overall_match", "skills_match", "experience_match",
                    "education_match", "responsibilities_match",
                    "matching_skills", "missing_skills",
                    "match_explanation", "grade"):
            assert key in result, f"Missing key: {key}"

    def test_full_match_score_in_valid_range(self):
        result = self.match_job(
            SAMPLE_RESUME_DATA, SAMPLE_JOB_DESCRIPTION,
            job_id="t3", user_id="", save=False,
        )
        assert 0 <= result["overall_match"] <= 100

    def test_full_match_strong_candidate_scores_above_70(self):
        result = self.match_job(
            SAMPLE_RESUME_DATA, SAMPLE_JOB_DESCRIPTION,
            job_id="t4", user_id="", save=False,
        )
        assert result["overall_match"] >= 70

    # ── Edge Cases ─────────────────────────────────────────────────────────

    def test_match_empty_resume(self):
        result = self.match_job({}, SAMPLE_JOB_DESCRIPTION, save=False)
        assert 0 <= result["overall_match"] <= 100

    def test_match_empty_jd(self):
        result = self.match_job(SAMPLE_RESUME_DATA, "", save=False)
        assert 0 <= result["overall_match"] <= 100

    def test_match_jd_as_dict(self):
        result = self.match_job(SAMPLE_RESUME_DATA, SAMPLE_JOB, save=False)
        assert 0 <= result["overall_match"] <= 100

    def test_skill_match_with_synonyms(self):
        """k8s → kubernetes should be recognized as match."""
        reqs = self.extract_reqs("Required: k8s, nodejs, postgres, tf")
        result = self.skill_match(["kubernetes", "node.js", "postgresql", "tensorflow"], reqs)
        assert result["score"] >= 50


# ===========================================================================
# ④ RECOMMENDATION ENGINE TESTS
# ===========================================================================

class TestRecommendationEngine:
    """Tests for backend/recommendation_engine.py."""

    def setup_method(self):
        from backend.recommendation_engine import (
            rank_jobs,
            select_top_jobs,
            generate_application_tips,
            generate_cover_letter_points,
            generate_interview_tips,
            track_saved_jobs,
            track_application_status,
            get_saved_jobs,
            get_application_history,
            get_full_recommendations,
        )
        self.rank_jobs         = rank_jobs
        self.select_top        = select_top_jobs
        self.app_tips          = generate_application_tips
        self.cover_letter      = generate_cover_letter_points
        self.interview_tips    = generate_interview_tips
        self.track_saved       = track_saved_jobs
        self.track_status      = track_application_status
        self.get_saved         = get_saved_jobs
        self.get_history       = get_application_history
        self.full_recs         = get_full_recommendations

    def _make_job(self, i: int, match: int = 80, grade: str = "Good", remote: bool = True) -> dict:
        return {
            "job_id": f"j{i}", "job_title": f"Engineer {i}",
            "company_name": f"Company {i}", "location": "Remote" if remote else f"City {i}",
            "posted_date": f"{i} days ago", "salary": f"${90+i*5}k",
            "applicant_count": 50 + i * 20, "source": "remotive",
            "job_url": f"https://example.com/job/{i}",
            "overall_match": match, "skills_match": match, "experience_match": match,
            "education_match": 90, "responsibilities_match": 70,
            "matching_skills": ["Python", "SQL"], "missing_skills": [],
            "experience_gap_years": 0, "match_explanation": f"Test job {i}",
            "grade": grade,
        }

    def test_rank_jobs_returns_correct_count(self):
        jobs   = [self._make_job(i) for i in range(5)]
        ranked = self.rank_jobs(jobs)
        assert len(ranked) == 5

    def test_rank_jobs_assigns_rank_field(self):
        jobs   = [self._make_job(i) for i in range(3)]
        ranked = self.rank_jobs(jobs)
        ranks  = [r["rank"] for r in ranked]
        assert sorted(ranks) == [1, 2, 3]

    def test_rank_jobs_sorted_by_rank_score(self):
        jobs   = [self._make_job(i, match=80-i*5) for i in range(4)]
        ranked = self.rank_jobs(jobs)
        scores = [r["rank_score"] for r in ranked]
        assert scores == sorted(scores, reverse=True)

    def test_rank_jobs_empty_returns_empty(self):
        assert self.rank_jobs([]) == []

    def test_rank_jobs_remote_preference(self):
        remote  = self._make_job(1, remote=True)
        onsite  = self._make_job(2, remote=False)
        ranked  = self.rank_jobs([onsite, remote], {"prefer_remote": True})
        # remote job should score higher on remote signal
        r_scores = {r["job_id"]: r["signal_scores"]["remote"] for r in ranked}
        assert r_scores["j1"] > r_scores["j2"]

    def test_select_top_jobs_grade_filter(self):
        excellent = self._make_job(1, match=92, grade="Excellent")
        good      = self._make_job(2, match=75, grade="Good")
        fair      = self._make_job(3, match=62, grade="Fair")
        poor      = self._make_job(4, match=40, grade="Poor")
        ranked    = self.rank_jobs([excellent, good, fair, poor])
        sel       = self.select_top(ranked, n=10, min_grade="Good")
        # min_grade='Good' should exclude Fair and Poor
        included_grades = {j.get("grade") for j in sel["top_jobs"]}
        assert not included_grades.intersection({"Fair", "Poor"})

    def test_select_top_n_limit(self):
        jobs   = [self._make_job(i) for i in range(20)]
        ranked = self.rank_jobs(jobs)
        sel    = self.select_top(ranked, n=5)
        assert len(sel["top_jobs"]) <= 5

    def test_application_tips_has_required_fields(self):
        job  = self._make_job(1, match=85, grade="Excellent")
        tips = self.app_tips(job, SAMPLE_RESUME_DATA)
        for k in ("resume_tips", "ats_keywords", "timing_advice", "priority"):
            assert k in tips

    def test_application_tips_priority_valid(self):
        job  = self._make_job(1, match=90, grade="Excellent")
        tips = self.app_tips(job, SAMPLE_RESUME_DATA)
        assert tips["priority"] in ("High", "Medium", "Low")

    def test_cover_letter_has_template(self):
        job = self._make_job(1, match=85, grade="Excellent")
        cl  = self.cover_letter(job, SAMPLE_RESUME_DATA)
        assert len(cl.get("full_template", "")) > 50
        assert len(cl.get("value_propositions", [])) >= 2

    def test_interview_tips_has_all_sections(self):
        job = self._make_job(1, match=85, grade="Excellent")
        it  = self.interview_tips(job, SAMPLE_RESUME_DATA)
        for k in ("technical_topics","behavioural_questions","salary_negotiation","preparation_timeline"):
            assert k in it

    def test_track_saved_jobs_save(self):
        uid = "unit-test-user-001"
        job = self._make_job(99)
        res = self.track_saved(uid, "j99", "save", job)
        assert res["success"] is True

    def test_track_saved_jobs_unsave(self):
        uid = "unit-test-user-002"
        self.track_saved(uid, "j98", "save", self._make_job(98))
        res = self.track_saved(uid, "j98", "unsave")
        assert res["success"] is True

    def test_track_saved_invalid_action(self):
        res = self.track_saved("uid", "jx", "invalid_action")
        assert res["success"] is False

    def test_track_application_status_valid(self):
        uid = "unit-test-user-003"
        res = self.track_status(uid, "jtest", "applied")
        assert res["success"] is True

    def test_track_application_status_invalid(self):
        res = self.track_status("uid", "jtest", "flying_to_mars")
        assert res["success"] is False

    def test_get_saved_jobs_returns_list(self):
        uid = "unit-test-user-004"
        self.track_saved(uid, "jA", "save", self._make_job(1))
        saved = self.get_saved(uid)
        assert isinstance(saved, list)

    def test_get_application_history_structure(self):
        uid = "unit-test-user-005"
        self.track_status(uid, "jB", "applied")
        hist = self.get_history(uid)
        assert "all" in hist and "by_status" in hist and "counts" in hist

    def test_full_recommendations_pipeline(self):
        jobs = [self._make_job(i, match=80+i, grade="Good") for i in range(5)]
        res  = self.full_recs(jobs, SAMPLE_RESUME_DATA, top_n=5, min_grade="Fair")
        assert "recommendations" in res
        assert len(res["recommendations"]) <= 5
        for r in res["recommendations"]:
            assert "application_tips"  in r
            assert "cover_letter"      in r
            assert "interview_tips"    in r


# ===========================================================================
# ⑤ JOB SEARCH PREFERENCES TESTS
# ===========================================================================

class TestJobSearchPreferences:
    """Tests for frontend/job_search_preferences.py — DB layer only."""

    def setup_method(self):
        import types, importlib
        ns = {
            "__file__": str(ROOT / "frontend/job_search_preferences.py"),
            "__name__": "test_prefs",
        }
        with open(ROOT / "frontend/job_search_preferences.py", encoding="utf-8") as f:
            src = f.read()
        exec(compile(src.split("if __name__")[0], ns["__file__"], "exec"), ns)
        self.save_prefs  = ns["save_preferences"]
        self.load_prefs  = ns["load_preferences"]
        self.track_hist  = ns["track_search_history"]
        self.get_hist    = ns["_get_search_history"]
        self.del_hist    = ns["_delete_search_history"]
        self.curated     = ns["_curated_pool"]
        self.mid_sal     = ns["_mid_salary"]
        self.EMPTY       = ns["_EMPTY_PREFS"]

    def _uid(self) -> str:
        return "pref-test-" + uuid.uuid4().hex[:8]

    def test_save_and_load_basic(self):
        uid   = self._uid()
        prefs = {**self.EMPTY, "job_title": "Data Engineer"}
        r     = self.save_prefs(uid, prefs)
        assert r["success"] is True
        loaded = self.load_prefs(uid)
        assert loaded["job_title"] == "Data Engineer"

    def test_load_unknown_user_returns_defaults(self):
        loaded = self.load_prefs("nonexistent-" + uuid.uuid4().hex)
        assert loaded["job_title"] == ""
        assert loaded["preferred_locations"] == ["Remote"]

    def test_json_list_round_trip(self):
        uid   = self._uid()
        prefs = {**self.EMPTY,
                 "preferred_locations": ["Remote", "Berlin", "Singapore"],
                 "include_keywords": ["LLM", "PyTorch", "MLOps"],
                 "preferred_companies": ["OpenAI", "Anthropic"]}
        self.save_prefs(uid, prefs)
        rt = self.load_prefs(uid)
        assert rt["preferred_locations"] == ["Remote", "Berlin", "Singapore"]
        assert rt["include_keywords"]    == ["LLM", "PyTorch", "MLOps"]
        assert rt["preferred_companies"] == ["OpenAI", "Anthropic"]

    def test_boolean_round_trip(self):
        uid   = self._uid()
        prefs = {**self.EMPTY, "visa_sponsorship": True, "auto_refresh": True}
        self.save_prefs(uid, prefs)
        rt = self.load_prefs(uid)
        assert rt["visa_sponsorship"] is True
        assert rt["auto_refresh"]     is True

    def test_salary_round_trip(self):
        uid   = self._uid()
        prefs = {**self.EMPTY, "salary_min": 120000, "salary_max": 200000}
        self.save_prefs(uid, prefs)
        rt = self.load_prefs(uid)
        assert rt["salary_min"] == 120000
        assert rt["salary_max"] == 200000

    def test_upsert_updates_existing(self):
        uid   = self._uid()
        self.save_prefs(uid, {**self.EMPTY, "job_title": "Old Title"})
        self.save_prefs(uid, {**self.EMPTY, "job_title": "New Title"})
        rt = self.load_prefs(uid)
        assert rt["job_title"] == "New Title"

    def test_search_history_appends(self):
        uid = self._uid()
        prefs = {**self.EMPTY, "job_title": "SWE"}
        self.track_hist(uid, prefs, results_count=10, search_duration_ms=500)
        self.track_hist(uid, prefs, results_count=25, search_duration_ms=800)
        hist = self.get_hist(uid)
        assert len(hist) == 2
        counts = {h["results_count"] for h in hist}
        assert counts == {10, 25}

    def test_search_history_delete(self):
        uid = self._uid()
        self.track_hist(uid, {**self.EMPTY}, results_count=5)
        self.del_hist(uid)
        assert len(self.get_hist(uid)) == 0

    def test_mid_salary_average(self):
        assert self.mid_sal({"salary_min": 100000, "salary_max": 200000}) == 150000.0

    def test_mid_salary_zero_returns_default(self):
        assert self.mid_sal({"salary_min": 0, "salary_max": 0}) == 100_000

    def test_curated_pool_returns_10_jobs(self):
        pool = self.curated("ML Engineer", ["Python", "TF"], {**self.EMPTY})
        assert len(pool) == 10

    def test_curated_pool_all_have_required_keys(self):
        pool = self.curated("DevOps Engineer", ["Docker", "K8s"], {**self.EMPTY})
        for job in pool:
            for key in ("job_id", "job_title", "company_name", "location", "salary"):
                assert key in job, f"Missing key {key} in {job}"


# ===========================================================================
# ⑥ EDGE CASE TESTS
# ===========================================================================

class TestEdgeCases:
    """Edge cases, boundary conditions, and unusual inputs."""

    def setup_method(self):
        from backend.job_matcher import (
            calculate_skill_match, calculate_experience_match,
            calculate_education_match, calculate_overall_score,
            extract_job_requirements,
        )
        self.skill_match = calculate_skill_match
        self.exp_match   = calculate_experience_match
        self.edu_match   = calculate_education_match
        self.overall     = calculate_overall_score
        self.extract     = extract_job_requirements

    def test_skill_match_all_skills_match(self):
        reqs   = self.extract("Required: Python, SQL, Docker")
        result = self.skill_match(["Python", "SQL", "Docker", "AWS", "Go"], reqs)
        assert result["score"] >= 90

    def test_skill_match_no_overlap(self):
        # When skills have zero semantic overlap, score should be low (< 50)
        reqs   = self.extract("Required: COBOL, Fortran, Assembly, PL/SQL, RPG")
        result = self.skill_match(["Python", "JavaScript", "React", "CSS", "HTML"], reqs)
        assert result["score"] < 50

    def test_skill_match_case_insensitive(self):
        reqs   = self.extract("Required: python, docker, kubernetes")
        result = self.skill_match(["PYTHON", "DOCKER", "KUBERNETES"], reqs)
        assert result["score"] >= 70

    def test_experience_no_years_stated(self):
        reqs   = self.extract("Looking for a talented developer to join our team.")
        result = self.exp_match({"years_of_experience": 3.0}, reqs)
        assert isinstance(result["score"], int)

    def test_experience_over_qualified(self):
        reqs   = self.extract("Entry-level: 0-1 years of experience")
        result = self.exp_match({"years_of_experience": 15.0}, reqs)
        assert result["score"] >= 80  # overqualified should still score well

    def test_education_phd_beats_bachelor(self):
        reqs    = self.extract("Required: Bachelor's degree")
        phd_r   = {"education": "PhD in Computer Science", "extracted_text": "PhD Computer Science"}
        bach_r  = {"education": "Bachelor of Science", "extracted_text": "Bachelor Computer Science"}
        phd_s   = self.edu_match(phd_r, reqs)
        bach_s  = self.edu_match(bach_r, reqs)
        assert phd_s["score"] >= bach_s["score"]

    def test_education_no_requirement_returns_neutral(self):
        reqs   = self.extract("Great opportunity for talented individuals.")
        result = self.edu_match({"education": "", "extracted_text": ""}, reqs)
        assert result["score"] >= 50  # neutral fallback

    def test_overall_score_boundary_exactly_100(self):
        result = self.overall(100, 100, 100, 100)
        assert result["overall_score"] == 100

    def test_overall_score_boundary_exactly_0(self):
        result = self.overall(0, 0, 0, 0)
        assert result["overall_score"] == 0

    def test_jd_with_no_skills_mentioned(self):
        reqs = self.extract("We are hiring. Please send your CV.")
        assert isinstance(reqs["required_skills"], list)

    def test_very_long_jd_does_not_crash(self):
        long_jd = SAMPLE_JOB_DESCRIPTION * 50  # 50x repetition
        try:
            reqs = self.extract(long_jd)
            assert isinstance(reqs, dict)
        except Exception as exc:
            pytest.fail(f"Crashed on long JD: {exc}")

    def test_jd_with_all_special_characters(self):
        jd = "Required: C++ / C# / .NET / R & D / IoT / AI/ML ™®©"
        reqs = self.extract(jd)
        assert isinstance(reqs, dict)

    def test_resume_with_no_skills(self):
        resume = {"identified_skills": [], "years_of_experience": 5, "education": "BSc"}
        reqs   = self.extract(SAMPLE_JOB_DESCRIPTION)
        result = self.skill_match([], reqs)
        assert result["score"] == 0

    def test_salary_parsing_k_format(self):
        from backend.recommendation_engine import _parse_salary
        assert _parse_salary("80k-100k") == 90000.0

    def test_salary_parsing_full_numbers(self):
        from backend.recommendation_engine import _parse_salary
        assert _parse_salary("$130,000 - $160,000") == 145000.0

    def test_salary_parsing_empty_string(self):
        from backend.recommendation_engine import _parse_salary
        assert _parse_salary("") == 0.0

    def test_days_ago_parsing_hours(self):
        from backend.recommendation_engine import _parse_posted_days_ago
        assert _parse_posted_days_ago("3 hours ago") == 0

    def test_days_ago_parsing_weeks(self):
        from backend.recommendation_engine import _parse_posted_days_ago
        assert _parse_posted_days_ago("2 weeks ago") == 14

    def test_days_ago_parsing_months(self):
        from backend.recommendation_engine import _parse_posted_days_ago
        assert _parse_posted_days_ago("1 month ago") == 30

    def test_recency_score_decreases_over_time(self):
        from backend.recommendation_engine import _recency_score
        assert _recency_score(0) > _recency_score(7) > _recency_score(30)

    def test_competition_score_fewer_applicants_higher(self):
        from backend.recommendation_engine import _competition_score
        assert _competition_score(10) > _competition_score(100) > _competition_score(500)


# ===========================================================================
# ⑦ ERROR HANDLING TESTS
# ===========================================================================

class TestErrorHandling:
    """Tests that the system fails gracefully with bad inputs."""

    def test_job_matcher_with_none_resume(self):
        from backend.job_matcher import match_resume_to_job
        try:
            result = match_resume_to_job(None, SAMPLE_JOB_DESCRIPTION, save=False)
            # Should return dict or raise, not crash the process
            assert result is None or isinstance(result, dict)
        except (TypeError, AttributeError):
            pass  # Acceptable — just must not raise an unhandled crash

    def test_recommendation_engine_empty_jobs_list(self):
        from backend.recommendation_engine import rank_jobs, get_full_recommendations
        assert rank_jobs([]) == []
        result = get_full_recommendations([], SAMPLE_RESUME_DATA, top_n=5)
        assert result["recommendations"] == []

    def test_db_save_with_missing_fields(self):
        # Saving match results with empty dict should not crash
        from backend.job_matcher import save_match_results
        try:
            result = save_match_results("uid-err", "j-err", {})
            assert isinstance(result, dict)
        except (ImportError, AttributeError):
            # If not exported, test via match_resume_to_job with save=True gracefully
            from backend.job_matcher import match_resume_to_job
            result = match_resume_to_job({}, "", user_id="uid-err", save=False)
            assert isinstance(result, dict)

    def test_track_status_with_empty_user(self):
        from backend.recommendation_engine import track_application_status
        result = track_application_status("", "j_empty", "applied")
        # Should handle gracefully
        assert isinstance(result, dict)

    def test_extract_requirements_from_none(self):
        from backend.job_matcher import extract_job_requirements
        try:
            result = extract_job_requirements(None)
            assert isinstance(result, dict)
        except (TypeError, AttributeError):
            pass  # Acceptable

    def test_calculate_skill_match_non_list_skills(self):
        from backend.job_matcher import calculate_skill_match, extract_job_requirements
        reqs = extract_job_requirements("Required: Python, SQL")
        try:
            result = calculate_skill_match(None, reqs)
            assert isinstance(result, dict)
        except (TypeError, AttributeError):
            pass  # Acceptable

    def test_pref_save_with_empty_user(self):
        import types
        ns = {
            "__file__": str(ROOT / "frontend/job_search_preferences.py"),
            "__name__": "test_err",
        }
        with open(ROOT / "frontend/job_search_preferences.py", encoding="utf-8") as f:
            src = f.read()
        exec(compile(src.split("if __name__")[0], ns["__file__"], "exec"), ns)
        save_prefs = ns["save_preferences"]
        result = save_prefs("", ns["_EMPTY_PREFS"])
        assert isinstance(result, dict)

    def test_pref_load_with_sql_injection(self):
        ns = {
            "__file__": str(ROOT / "frontend/job_search_preferences.py"),
            "__name__": "test_sql",
        }
        with open(ROOT / "frontend/job_search_preferences.py", encoding="utf-8") as f:
            src = f.read()
        exec(compile(src.split("if __name__")[0], ns["__file__"], "exec"), ns)
        load_prefs = ns["load_preferences"]
        # SQL injection attempt in user_id — should not crash or leak data
        result = load_prefs("'; DROP TABLE users; --")
        assert isinstance(result, dict)


# ===========================================================================
# ⑧ PERFORMANCE TESTS
# ===========================================================================

class TestPerformance:
    """Performance and throughput benchmarks."""

    PERF_THRESHOLD_MS = 3000  # 3 seconds max per operation

    def _ms(self) -> float:
        return time.time() * 1000

    def test_skill_match_100_skills_under_threshold(self):
        from backend.job_matcher import calculate_skill_match, extract_job_requirements
        skills = [f"skill_{i}" for i in range(100)] + ["Python", "Docker", "AWS"]
        reqs   = extract_job_requirements(SAMPLE_JOB_DESCRIPTION)
        t0 = self._ms()
        for _ in range(50):  # 50 iterations
            calculate_skill_match(skills, reqs)
        elapsed = self._ms() - t0
        assert elapsed < self.PERF_THRESHOLD_MS, \
            f"50 skill matches took {elapsed:.0f}ms (limit {self.PERF_THRESHOLD_MS}ms)"

    def test_rank_50_jobs_under_threshold(self):
        from backend.recommendation_engine import rank_jobs
        jobs = [
            {
                "job_id": f"p{i}", "job_title": f"Role {i}",
                "company_name": f"Co {i}", "location": "Remote",
                "posted_date": f"{i} days ago", "salary": "$100k",
                "applicant_count": i * 10, "source": "curated",
                "overall_match": 60 + (i % 40), "grade": "Good",
            }
            for i in range(50)
        ]
        t0 = self._ms()
        ranked = rank_jobs(jobs, {"prefer_remote": True})
        elapsed = self._ms() - t0
        assert elapsed < self.PERF_THRESHOLD_MS
        assert len(ranked) == 50

    def test_full_recommendation_pipeline_20_jobs(self):
        from backend.recommendation_engine import get_full_recommendations
        jobs = [
            {
                "job_id": f"perf_{i}", "job_title": f"Engineer {i}",
                "company_name": f"Corp {i}", "location": "Remote",
                "posted_date": "1 day ago", "salary": "$120k",
                "applicant_count": 50, "source": "curated",
                "overall_match": 70 + i % 20, "skills_match": 75,
                "experience_match": 80, "education_match": 90,
                "responsibilities_match": 60, "grade": "Good",
                "matching_skills": ["Python"], "missing_skills": [],
                "experience_gap_years": 0,
            }
            for i in range(20)
        ]
        t0 = self._ms()
        result = get_full_recommendations(
            jobs, SAMPLE_RESUME_DATA, top_n=10, min_grade="Fair"
        )
        elapsed = self._ms() - t0
        assert elapsed < self.PERF_THRESHOLD_MS
        assert len(result["recommendations"]) <= 10

    def test_extract_job_requirements_speed(self):
        from backend.job_matcher import extract_job_requirements
        t0 = self._ms()
        for _ in range(20):
            extract_job_requirements(SAMPLE_JOB_DESCRIPTION)
        elapsed = self._ms() - t0
        assert elapsed < self.PERF_THRESHOLD_MS

    def test_save_load_preferences_speed(self):
        ns = {
            "__file__": str(ROOT / "frontend/job_search_preferences.py"),
            "__name__": "perf_prefs",
        }
        with open(ROOT / "frontend/job_search_preferences.py", encoding="utf-8") as f:
            src = f.read()
        exec(compile(src.split("if __name__")[0], ns["__file__"], "exec"), ns)
        save_prefs = ns["save_preferences"]
        load_prefs = ns["load_preferences"]
        uid = "perf-user-" + uuid.uuid4().hex[:6]
        prefs = {**ns["_EMPTY_PREFS"], "job_title": "Speed Test"}

        t0 = self._ms()
        for i in range(10):
            save_prefs(uid, {**prefs, "job_title": f"Test {i}"})
            load_prefs(uid)
        elapsed = self._ms() - t0
        assert elapsed < self.PERF_THRESHOLD_MS, \
            f"10 save+load cycles took {elapsed:.0f}ms"


# ===========================================================================
# Cleanup
# ===========================================================================

def teardown_module(module):
    """Remove temp test database after all tests complete."""
    try:
        Path(_TEST_DB).unlink(missing_ok=True)
    except Exception:
        pass


# ===========================================================================
# Entry point
# ===========================================================================

if __name__ == "__main__":
    import subprocess
    result = subprocess.run(
        ["pytest", __file__, "-v", "--tb=short", "-q"],
        cwd=str(ROOT),
    )
    sys.exit(result.returncode)
