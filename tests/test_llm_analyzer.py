"""
Unit tests for backend/llm_analyzer.py (no API calls required).
Run with: python tests/test_llm_analyzer.py
"""
import os
import sys

# Allow running from project root
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Set a fake key so load_llm() doesn't raise before we test other functions
os.environ.setdefault("GOOGLE_API_KEY", "test_placeholder")

from backend.llm_analyzer import (
    extract_json_response,
    track_token_usage,
    retry_failed_requests,
    get_usage_summary,
    reset_usage,
    strengths_prompt,
    weaknesses_prompt,
    skills_prompt,
    suggestions_prompt,
    _validate_and_normalize,
    TokenUsage,
)

errors = []

def check(label, condition, detail=""):
    if condition:
        print(f"[OK]   {label}")
    else:
        print(f"[FAIL] {label}" + (f" — {detail}" if detail else ""))
        errors.append(label)


print("=" * 55)
print("  LLM Analyzer — Unit Tests (no API key needed)")
print("=" * 55)

# ── 1. extract_json_response ──────────────────────────────────
print("\n[1] extract_json_response()")

r = extract_json_response('{"score": 85}', schema_keys=["score"])
check("Direct JSON parse", r.get("score") == 85)

r = extract_json_response('```json\n{"x": 1}\n```')
check("Markdown fence stripping", r.get("x") == 1)

r = extract_json_response('text before {"a": [1,2]} after')
check("Boundary detection", r.get("a") == [1, 2])

r = extract_json_response('   {"k": "v"}   ')
check("Whitespace trimming", r.get("k") == "v")

try:
    extract_json_response("no json here at all !!!")
    check("Raises ValueError on invalid input", False, "should have raised")
except ValueError:
    check("Raises ValueError on invalid input", True)

# ── 2. track_token_usage ──────────────────────────────────────
print("\n[2] track_token_usage()")
reset_usage()

u = track_token_usage("Hello " * 200, "World " * 100, success=True, retries_used=0)
check("Returns dict", isinstance(u, dict))
check("input_tokens > 0", u["request_input_tokens"] > 0)
check("output_tokens > 0", u["request_output_tokens"] > 0)
check("cost_usd >= 0", u["request_cost_usd"] >= 0)
check("session_totals present", "session_totals" in u)

# ── 3. get_usage_summary ──────────────────────────────────────
print("\n[3] get_usage_summary()")
s = get_usage_summary()
check("total_requests == 1", s["total_requests"] == 1)
check("total_tokens > 0", s["total_tokens"] > 0)
check("estimated_cost_usd key present", "estimated_cost_usd" in s)

# ── 4. retry_failed_requests ──────────────────────────────────
print("\n[4] retry_failed_requests()")
calls = [0]

@retry_failed_requests(max_attempts=3, base_delay=0.01)
def flaky_fn():
    calls[0] += 1
    if calls[0] < 3:
        raise ConnectionError("simulated transient error")
    return "success"

result = flaky_fn()
check("Retries on transient error", result == "success")
check("Used exactly 3 attempts", calls[0] == 3)

# Should NOT retry auth errors
try:
    @retry_failed_requests(max_attempts=3, base_delay=0.01)
    def auth_error_fn():
        raise Exception("invalid API key — auth error")
    auth_error_fn()
    check("Does not retry auth errors", False, "should have raised")
except Exception as exc:
    check("Does not retry auth errors", "api key" in str(exc).lower())

# ── 5. _validate_and_normalize ────────────────────────────────
print("\n[5] _validate_and_normalize()")

v = _validate_and_normalize({
    "overall_score": 150,
    "strengths": ["a", "b", "c"],
    "identified_skills": "Python",
    "recommended_skills": None,
})
check("Score clamped to 100", v["overall_score"] == 100)
check("Strengths list preserved", v["strengths"] == ["a", "b", "c"])
check("String skill coerced to list", v["identified_skills"] == ["Python"])
check("None coerced to empty list", v["recommended_skills"] == [])
check("Missing keys get defaults", "improvement_tips" in v)

v2 = _validate_and_normalize({"overall_score": -10})
check("Score clamped to 0", v2["overall_score"] == 0)

# ── 6. Prompt templates ───────────────────────────────────────
print("\n[6] Prompt templates")
for name, pt in [
    ("strengths_prompt",   strengths_prompt),
    ("weaknesses_prompt",  weaknesses_prompt),
    ("skills_prompt",      skills_prompt),
    ("suggestions_prompt", suggestions_prompt),
]:
    msgs = pt.format_messages(resume_text="Test resume content")
    check(f"{name} has >= 2 messages", len(msgs) >= 2)
    check(f"{name} contains resume text", any("Test resume" in m.content for m in msgs))

# ── 7. TokenUsage dataclass ───────────────────────────────────
print("\n[7] TokenUsage dataclass")
t = TokenUsage(total_input_tokens=1_000_000, total_output_tokens=500_000)
expected_cost = (1.0 * 0.075) + (0.5 * 0.30)   # $0.075 + $0.15 = $0.225
check("total_tokens property", t.total_tokens == 1_500_000)
check("estimated_cost_usd correct", abs(t.estimated_cost_usd - expected_cost) < 0.001,
      f"got {t.estimated_cost_usd}, expected {expected_cost}")

d = t.to_dict()
check("to_dict() has all keys", all(k in d for k in [
    "total_requests", "total_input_tokens", "total_output_tokens",
    "total_tokens", "estimated_cost_usd", "session_start",
]))

# ── Summary ───────────────────────────────────────────────────
print()
print("=" * 55)
if errors:
    print(f"RESULT: {len(errors)} test(s) FAILED: {errors}")
    sys.exit(1)
else:
    print(f"RESULT: All tests passed! (no API key required)")
    print("=" * 55)
