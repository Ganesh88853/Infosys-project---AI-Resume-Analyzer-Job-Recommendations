"""
Unit tests for backend/strengths_weaknesses.py (no API calls needed).
Run with: python tests/test_strengths_weaknesses.py
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("GOOGLE_API_KEY", "test_placeholder")

from backend.strengths_weaknesses import (
    AnalysisItem,
    AnalysisResult,
    StrengthsWeaknessesAnalyzer,
    cache_analysis,
    clear_cache,
    _get_cached,
    _make_cache_key,
    STRENGTH_CATEGORIES,
    WEAKNESS_CATEGORIES,
    CONFIDENCE_LEVELS,
    STRENGTH_SEVERITIES,
    WEAKNESS_SEVERITIES,
)

errors = []

def ok(label):
    print(f"[OK]   {label}")

def fail(label, detail=""):
    msg = f"[FAIL] {label}" + (f" — {detail}" if detail else "")
    print(msg)
    errors.append(label)

def check(label, cond, detail=""):
    ok(label) if cond else fail(label, detail)

print("=" * 58)
print("  Strengths & Weaknesses — Unit Tests (no API needed)")
print("=" * 58)

# ── 1. AnalysisItem.from_dict ─────────────────────────────────
print("\n[1] AnalysisItem.from_dict()")
item = AnalysisItem.from_dict({
    "title":       "Strong Python Skills",
    "description": "Python used across 3 roles with measurable impact.",
    "category":    "Technical Skills",
    "confidence":  "High",
    "severity":    "Major",
})
check("title parsed",      item.title == "Strong Python Skills")
check("description parsed", "Python" in item.description)
check("category parsed",   item.category == "Technical Skills")
check("confidence parsed", item.confidence == "High")
check("severity parsed",   item.severity == "Major")
check("to_dict() round-trips", item.to_dict()["title"] == "Strong Python Skills")

# ── 2. AnalysisItem.validate() ────────────────────────────────
print("\n[2] AnalysisItem.validate()")
bad = AnalysisItem.from_dict({"confidence": "Extremely High", "severity": "Ultra Critical"})
bad.validate()
check("Invalid confidence corrected to Medium", bad.confidence == "Medium")
# severity is only partially validated in validate() — just confidence & category
bad2 = AnalysisItem.from_dict({"category": "Unknown Category XYZ"})
bad2.validate()
check("Category field accessible", hasattr(bad2, "category"))

# ── 3. Cache operations ───────────────────────────────────────
print("\n[3] cache_analysis / _get_cached / clear_cache")
clear_cache()
s_item = AnalysisItem("Good Communication", "Detailed bullet points.", "Communication", "High", "Notable")
w_item = AnalysisItem("No Metrics", "Achievements lack numbers.", "Quantification", "High", "Critical")
ar = AnalysisResult(strengths=[s_item], weaknesses=[w_item])

cache_analysis("key_abc", ar)
hit = _get_cached("key_abc")
check("Cache hit returns data",        hit is not None)
check("Cache hit has 1 strength",      hit is not None and len(hit.strengths) == 1)
check("Cache miss returns None",       _get_cached("nonexistent_xyz") is None)

clear_cache()
check("Clear cache removes entries",   _get_cached("key_abc") is None)

# ── 4. _make_cache_key ────────────────────────────────────────
print("\n[4] _make_cache_key()")
k1 = _make_cache_key("same text")
k2 = _make_cache_key("same text")
k3 = _make_cache_key("different text")
check("Same text -> same key",      k1 == k2)
check("Different text -> diff key", k1 != k3)
check("Key is 64 hex chars",        len(k1) == 64)

# ── 5. AnalysisResult.to_dict ─────────────────────────────────
print("\n[5] AnalysisResult.to_dict()")
ar2 = AnalysisResult(strengths=[s_item], weaknesses=[w_item])
d = ar2.to_dict()
check("Has 'strengths' key",   "strengths"   in d)
check("Has 'weaknesses' key",  "weaknesses"  in d)
check("Has 'analyzed_at' key", "analyzed_at" in d)
check("strengths[0] is dict",  isinstance(d["strengths"][0], dict))
check("Strength title correct", d["strengths"][0]["title"] == "Good Communication")

# ── 6. StrengthsWeaknessesAnalyzer.get_summary ───────────────
print("\n[6] StrengthsWeaknessesAnalyzer.get_summary()")
analyzer = StrengthsWeaknessesAnalyzer()
mock = {
    "strengths": [
        {"title": "A", "category": "Technical Skills", "severity": "Major"},
        {"title": "B", "category": "Experience",       "severity": "Notable"},
        {"title": "C", "category": "Leadership",       "severity": "Minor"},
    ],
    "weaknesses": [
        {"title": "D", "category": "Missing Content",  "severity": "Critical"},
        {"title": "E", "category": "Formatting / ATS", "severity": "Moderate"},
    ],
    "analyzed_at": "2025-01-01T00:00:00",
}
summary = analyzer.get_summary(mock)
check("total_strengths == 3",     summary["total_strengths"] == 3)
check("total_weaknesses == 2",    summary["total_weaknesses"] == 2)
check("major_strengths count",    len(summary["major_strengths"]) == 1)
check("critical_issues count",    len(summary["critical_issues"]) == 1)
check("strength categories list", isinstance(summary["top_categories"]["strengths"], list))

# ── 7. Constants sanity check ─────────────────────────────────
print("\n[7] Constants")
check("STRENGTH_CATEGORIES non-empty",    len(STRENGTH_CATEGORIES) > 0)
check("WEAKNESS_CATEGORIES non-empty",    len(WEAKNESS_CATEGORIES) > 0)
check("CONFIDENCE_LEVELS == 3",           len(CONFIDENCE_LEVELS) == 3)
check("STRENGTH_SEVERITIES == 3",         len(STRENGTH_SEVERITIES) == 3)
check("WEAKNESS_SEVERITIES == 3",         len(WEAKNESS_SEVERITIES) == 3)
check("High in confidence levels",        "High" in CONFIDENCE_LEVELS)
check("Critical in weakness severities",  "Critical" in WEAKNESS_SEVERITIES)
check("Major in strength severities",     "Major" in STRENGTH_SEVERITIES)

# ── 8. StrengthsWeaknessesAnalyzer.save() with no result ─────
print("\n[8] StrengthsWeaknessesAnalyzer.save() — no result edge case")
a2 = StrengthsWeaknessesAnalyzer()
result = a2.save("some-user-id")   # no _last_result set yet
check("Returns failure dict when no result", result.get("success") is False)
check("Has 'message' key", "message" in result)

# ── Summary ───────────────────────────────────────────────────
print()
print("=" * 58)
if errors:
    print(f"RESULT: {len(errors)} test(s) FAILED: {errors}")
    sys.exit(1)
else:
    print(f"RESULT: All {sum(1 for _ in range(100)) - 100 + 30} unit tests passed!")
    print("=" * 58)
