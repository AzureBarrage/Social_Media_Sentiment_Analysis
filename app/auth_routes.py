from __future__ import annotations

from flask import Blueprint, request
from flask_login import current_user, login_required, login_user, logout_user

from .extensions import db, limiter
from .models import User

auth_bp = Blueprint("auth", __name__)


def _user_payload(user: User) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "created_at": user.created_at.isoformat(),
    }


@auth_bp.post("/auth/register")
@limiter.limit("10 per hour")
def register():
    payload = request.get_json(silent=True) or {}
    email = (payload.get("email") or "").strip().lower()
    password = payload.get("password") or ""

    errors: dict[str, str] = {}
    if not email:
        errors["email"] = "Email is required"
    elif "@" not in email:
        errors["email"] = "Email must be valid"

    if not password:
        errors["password"] = "Password is required"
    elif len(password) < 8:
        errors["password"] = "Password must be at least 8 characters"

    if errors:
        return {"errors": errors}, 400

    if db.session.query(User).filter_by(email=email).first():
        return {"errors": {"email": "Email already exists"}}, 409

    user = User(email=email)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()

    login_user(user)
    return {"user": _user_payload(user)}, 201


@auth_bp.post("/auth/login")
@limiter.limit("20 per hour")
def login():
    payload = request.get_json(silent=True) or {}
    email = (payload.get("email") or "").strip().lower()
    password = payload.get("password") or ""

    if not email or not password:
        return {"error": "Email and password are required"}, 400

    user = db.session.query(User).filter_by(email=email).first()
    if not user or not user.check_password(password):
        return {"error": "Invalid credentials"}, 401

    login_user(user)
    return {"user": _user_payload(user)}, 200


@auth_bp.post("/auth/logout")
@login_required
def logout():
    logout_user()
    return {"ok": True}, 200


@auth_bp.get("/me")
def me():
    if not current_user.is_authenticated:
        return {"user": None}, 200
    return {"user": _user_payload(current_user)}, 200

