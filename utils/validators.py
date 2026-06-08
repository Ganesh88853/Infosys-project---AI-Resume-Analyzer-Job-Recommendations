"""
validators.py — Input Validation Utilities
============================================
Provides reusable validation functions for user input, file uploads,
and data integrity checks throughout the application.
"""

import re
import os
import logging

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
MAX_FILE_SIZE_MB = 5
MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024  # 5 MB
ALLOWED_EXTENSIONS = {".pdf", ".docx"}
MIN_PASSWORD_LENGTH = 8
MAX_USERNAME_LENGTH = 50
MAX_EMAIL_LENGTH = 254  # RFC 5321


# ===========================================================================
# Email Validation
# ===========================================================================

def validate_email(email: str) -> tuple[bool, str]:
    """
    Validate an email address using a reasonable regex pattern.

    Args:
        email: The email string to validate.

    Returns:
        Tuple of (is_valid, error_message).
        error_message is empty when is_valid is True.
    """
    if not email or not email.strip():
        return False, "Email is required."

    email = email.strip()

    if len(email) > MAX_EMAIL_LENGTH:
        return False, f"Email must not exceed {MAX_EMAIL_LENGTH} characters."

    # RFC-compliant-ish regex (covers 99% of real-world emails)
    pattern = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
    if not re.match(pattern, email):
        return False, "Please enter a valid email address."

    return True, ""


# ===========================================================================
# Password Validation
# ===========================================================================

def validate_password(password: str) -> tuple[bool, str]:
    """
    Validate password strength.

    Requirements:
        - Minimum 8 characters
        - At least one uppercase letter
        - At least one lowercase letter
        - At least one digit
        - At least one special character (!@#$%^&*()_+-=[]{}|;:',.<>?/~`)

    Args:
        password: The password string to validate.

    Returns:
        Tuple of (is_valid, error_message).
    """
    if not password:
        return False, "Password is required."

    errors = []

    if len(password) < MIN_PASSWORD_LENGTH:
        errors.append(f"at least {MIN_PASSWORD_LENGTH} characters")

    if not re.search(r"[A-Z]", password):
        errors.append("one uppercase letter")

    if not re.search(r"[a-z]", password):
        errors.append("one lowercase letter")

    if not re.search(r"\d", password):
        errors.append("one digit")

    if not re.search(r"[!@#$%^&*()_+\-=\[\]{}|;:'\",.<>?/~`]", password):
        errors.append("one special character")

    if errors:
        return False, "Password must contain: " + ", ".join(errors) + "."

    return True, ""


# ===========================================================================
# Full Name Validation
# ===========================================================================

def validate_full_name(name: str) -> tuple[bool, str]:
    """
    Validate a user's full name.

    Requirements:
        - Not empty
        - 2–50 characters
        - Letters and spaces only (no digits or special characters)

    Args:
        name: The full name string to validate.

    Returns:
        Tuple of (is_valid, error_message).
    """
    if not name or not name.strip():
        return False, "Full name is required."

    name = name.strip()

    if len(name) < 2:
        return False, "Full name must be at least 2 characters."

    if len(name) > MAX_USERNAME_LENGTH:
        return False, f"Full name must not exceed {MAX_USERNAME_LENGTH} characters."

    # Allow only letters (including accented) and spaces
    if not re.match(r"^[a-zA-ZÀ-ÿ\s]+$", name):
        return False, "Full name must contain only letters and spaces."

    return True, ""



def validate_username(username: str) -> tuple[bool, str]:
    """
    Validate a username.

    Requirements:
        - Not empty
        - 2–50 characters
        - Only letters, numbers, underscores, and hyphens

    Args:
        username: The username string to validate.

    Returns:
        Tuple of (is_valid, error_message).
    """
    if not username or not username.strip():
        return False, "Username is required."

    username = username.strip()

    if len(username) < 2:
        return False, "Username must be at least 2 characters."

    if len(username) > MAX_USERNAME_LENGTH:
        return False, f"Username must not exceed {MAX_USERNAME_LENGTH} characters."

    if not re.match(r"^[a-zA-Z0-9_-]+$", username):
        return False, "Username may only contain letters, numbers, underscores, and hyphens."

    return True, ""


# ===========================================================================
# Confirm Password
# ===========================================================================

def validate_password_match(password: str, confirm_password: str) -> tuple[bool, str]:
    """
    Check that password and confirmation match.

    Args:
        password:         The password.
        confirm_password: The confirmation entry.

    Returns:
        Tuple of (is_valid, error_message).
    """
    if password != confirm_password:
        return False, "Passwords do not match."
    return True, ""


# ===========================================================================
# File Validation
# ===========================================================================

def validate_file(uploaded_file) -> tuple[bool, str]:
    """
    Validate an uploaded file (Streamlit UploadedFile object).

    Checks:
        - File is not None
        - Extension is .pdf or .docx
        - File size ≤ 10 MB

    Args:
        uploaded_file: A Streamlit UploadedFile object.

    Returns:
        Tuple of (is_valid, error_message).
    """
    if uploaded_file is None:
        return False, "No file uploaded."

    # Check extension
    filename = getattr(uploaded_file, "name", "")
    _, ext = os.path.splitext(filename)
    ext = ext.lower()

    if ext not in ALLOWED_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_EXTENSIONS))
        return False, f"Unsupported file type '{ext}'. Allowed: {allowed}."

    # Check file size
    file_size = getattr(uploaded_file, "size", 0)
    if file_size > MAX_FILE_SIZE_BYTES:
        return False, f"File too large ({file_size / (1024*1024):.1f} MB). Maximum is {MAX_FILE_SIZE_MB} MB."

    if file_size == 0:
        return False, "File is empty."

    return True, ""


# ===========================================================================
# Filename Sanitization
# ===========================================================================

def sanitize_filename(filename: str) -> str:
    """
    Remove unsafe characters from a filename, preserving the extension.

    Args:
        filename: Original filename.

    Returns:
        Sanitised filename safe for filesystem use.
    """
    if not filename:
        return "untitled"

    name, ext = os.path.splitext(filename)

    # Keep only alphanumeric, underscores, hyphens, and dots
    name = re.sub(r"[^\w\-.]", "_", name)

    # Collapse multiple underscores
    name = re.sub(r"_+", "_", name).strip("_")

    if not name:
        name = "untitled"

    return name + ext.lower()


# ---------------------------------------------------------------------------
# Self-test
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    # Quick smoke tests
    print("Email:", validate_email("user@example.com"))
    print("Email bad:", validate_email("not-an-email"))
    print("Password good:", validate_password("Str0ng!Pass"))
    print("Password weak:", validate_password("weak"))
    print("Username:", validate_username("john_doe"))
    print("Sanitize:", sanitize_filename("My Resume (2024).PDF"))
