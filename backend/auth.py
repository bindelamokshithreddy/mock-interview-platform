"""User registration, login, and session authentication helpers."""

from __future__ import annotations

import re
from functools import wraps
from typing import Any, Callable

from flask import jsonify, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from database import DuplicateEmailError, create_user, get_user_by_email, get_user_by_id

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def register_user(
    full_name: str,
    email: str,
    password: str,
    confirm_password: str | None = None,
) -> tuple[bool, str, int | None]:
    """Validate and register a new user account."""
    clean_name = (full_name or "").strip()
    clean_email = (email or "").strip().lower()

    if len(clean_name) < 2:
        return False, "Please enter your full name (at least 2 characters).", None
    if not EMAIL_REGEX.match(clean_email):
        return False, "Please enter a valid email address.", None
    if not password or len(password) < 6:
        return False, "Password must be at least 6 characters long.", None
    if confirm_password is not None and password != confirm_password:
        return False, "Passwords do not match.", None
    if get_user_by_email(clean_email):
        return False, "An account with this email already exists.", None

    password_hash = generate_password_hash(password)
    try:
        user_id = create_user(clean_name, clean_email, password_hash)
    except DuplicateEmailError:
        return False, "An account with this email already exists.", None
    return True, "Account created successfully.", user_id


def authenticate_user(email: str, password: str) -> tuple[bool, str, dict[str, Any] | None]:
    """Verify user credentials and return user details on success."""
    clean_email = (email or "").strip().lower()
    if not clean_email or not password:
        return False, "Email and password are required.", None

    user = get_user_by_email(clean_email)
    if not user or not check_password_hash(user["password_hash"], password):
        return False, "Invalid email or password.", None

    safe_user = {
        "id": user["id"],
        "full_name": user["full_name"],
        "email": user["email"],
        "created_at": user["created_at"],
    }
    return True, "Signed in successfully.", safe_user


def get_current_user() -> dict[str, Any] | None:
    """Return the currently logged-in user from Flask session, if valid."""
    user_id = session.get("user_id")
    if not user_id:
        return None
    user = get_user_by_id(int(user_id))
    if not user:
        session.clear()
        return None
    return user


def login_required(view_func: Callable[..., Any]) -> Callable[..., Any]:
    """Protect HTML views and JSON API routes for authenticated users only."""

    @wraps(view_func)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        user = get_current_user()
        if not user:
            if request.path.startswith("/api/"):
                return jsonify({"error": "Authentication required."}), 401
            return redirect(url_for("auth_page", next=request.path))
        return view_func(*args, **kwargs)

    return wrapped
