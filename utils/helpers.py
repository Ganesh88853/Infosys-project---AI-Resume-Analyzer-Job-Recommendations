"""
helpers.py — Utility Helper Functions
=======================================
General-purpose helper functions used across the frontend and backend
layers for formatting, display, and data transformation.
"""

import json
import logging
from datetime import datetime

logger = logging.getLogger(__name__)


# ===========================================================================
# Date Formatting
# ===========================================================================

def format_date(dt_string: str, fmt: str = "%B %d, %Y %I:%M %p") -> str:
    """
    Convert an ISO-format datetime string into a human-readable format.

    Args:
        dt_string: Datetime string (e.g. '2025-06-15 14:30:00').
        fmt:       strftime format string.

    Returns:
        Formatted date string, or the original string if parsing fails.
    """
    if not dt_string:
        return "N/A"
    try:
        dt = datetime.fromisoformat(dt_string)
        return dt.strftime(fmt)
    except (ValueError, TypeError):
        logger.warning("Could not parse date: %s", dt_string)
        return str(dt_string)


# ===========================================================================
# Text Helpers
# ===========================================================================

def truncate_text(text: str, max_length: int = 200) -> str:
    """
    Truncate text to `max_length` characters, adding an ellipsis if needed.

    Args:
        text:       The text to truncate.
        max_length: Maximum number of characters.

    Returns:
        Truncated string.
    """
    if not text:
        return ""
    if len(text) <= max_length:
        return text
    return text[:max_length].rstrip() + "..."


# ===========================================================================
# Score Utilities
# ===========================================================================

def get_score_color(score: float) -> str:
    """
    Map a numeric score (0–100) to a hex colour for visual display.

    Args:
        score: A number between 0 and 100.

    Returns:
        Hex colour string (e.g. '#22c55e' for green).
    """
    if score >= 80:
        return "#22c55e"   # Green — excellent
    elif score >= 60:
        return "#3b82f6"   # Blue  — good
    elif score >= 40:
        return "#f59e0b"   # Amber — average
    elif score >= 20:
        return "#f97316"   # Orange — below average
    else:
        return "#ef4444"   # Red   — poor


def get_score_label(score: float) -> str:
    """
    Return a human-readable label for a numeric score.

    Args:
        score: A number between 0 and 100.

    Returns:
        Label string like 'Excellent', 'Good', etc.
    """
    if score >= 80:
        return "Excellent"
    elif score >= 60:
        return "Good"
    elif score >= 40:
        return "Average"
    elif score >= 20:
        return "Below Average"
    else:
        return "Needs Improvement"


# ===========================================================================
# Streamlit Display Helpers
# ===========================================================================

def create_skill_badge_html(skill: str, color: str = "#6366f1") -> str:
    """
    Generate an inline HTML badge for a skill tag.

    Args:
        skill: The skill name.
        color: Badge background colour (hex).

    Returns:
        HTML string for a styled badge.
    """
    return (
        f'<span style="'
        f"display:inline-block;"
        f"background:{color};"
        f"color:#fff;"
        f"padding:4px 12px;"
        f"border-radius:20px;"
        f"font-size:0.85rem;"
        f"margin:3px 4px;"
        f"font-weight:500;"
        f'">{skill}</span>'
    )


def render_skill_badges(skills: list[str], color: str = "#6366f1") -> str:
    """
    Render a row of skill badges as a single HTML string.

    Args:
        skills: List of skill names.
        color:  Badge background colour (hex).

    Returns:
        Combined HTML string.
    """
    if not skills:
        return "<em>No skills found.</em>"
    return " ".join(create_skill_badge_html(s, color) for s in skills)


# ===========================================================================
# JSON Helpers
# ===========================================================================

def safe_json_loads(json_string: str, default=None):
    """
    Safely parse a JSON string, returning a default on failure.

    Args:
        json_string: The JSON string to parse.
        default:     Value to return if parsing fails (defaults to empty list).

    Returns:
        Parsed Python object, or the default value.
    """
    if default is None:
        default = []
    if not json_string:
        return default
    try:
        return json.loads(json_string)
    except (json.JSONDecodeError, TypeError) as e:
        logger.warning("JSON parse error: %s", e)
        return default


def safe_json_dumps(obj, default: str = "[]") -> str:
    """
    Safely serialise an object to a JSON string.

    Args:
        obj:     The Python object to serialise.
        default: String to return if serialisation fails.

    Returns:
        JSON string.
    """
    if obj is None:
        return default
    try:
        return json.dumps(obj, ensure_ascii=False)
    except (TypeError, ValueError) as e:
        logger.warning("JSON serialization error: %s", e)
        return default


# ===========================================================================
# Metric Formatting
# ===========================================================================

def format_file_size(size_bytes: int) -> str:
    """
    Convert byte count to a human-readable string (KB / MB).

    Args:
        size_bytes: File size in bytes.

    Returns:
        Formatted string like '2.4 MB' or '128 KB'.
    """
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    else:
        return f"{size_bytes / (1024 * 1024):.1f} MB"


# ---------------------------------------------------------------------------
# Self-test
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    print("Date:", format_date("2025-06-15 14:30:00"))
    print("Truncate:", truncate_text("A" * 300, 50))
    print("Score color:", get_score_color(75))
    print("Score label:", get_score_label(75))
    print("Badge:", create_skill_badge_html("Python"))
    print("File size:", format_file_size(2_500_000))
    print("JSON loads:", safe_json_loads('["Python","Java"]'))
