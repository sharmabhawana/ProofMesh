"""
ProofMesh: Comprehensive Resend Integration & Password Recovery Test
Tests:
1. Email provider configuration & secret protection on invalid email errors
2. User Forgot Password flow (single-use expiring token, DB persistence, login verification)
3. Admin Forgot Password flow (role_scope='admin' enforced, single-use token, login verification)
4. Live Resend API dispatch (explicit integration test when credentials & network are available)
"""

import os
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from auth.auth_database import create_user
from auth.db_session import get_db_session
from auth.email_service import (
    get_email_config,
    get_last_dispatched_reset,
    send_password_reset_email,
)
from auth.models import PasswordResetToken
from auth.security import hash_password
from main import app


def _can_resolve_host(hostname: str, port: int = 443, timeout: float = 2.0) -> bool:
    import socket
    try:
        with socket.create_connection((hostname, port), timeout=timeout):
            return True
    except OSError:
        return False


def _as_utc(dt: datetime) -> datetime:
    """Normalize SQLite naive datetimes to UTC for expiration comparisons."""
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def test_resend_password_reset_flows(isolated_db, monkeypatch):
    """
    Verify user and admin forgot-password / reset-password single-use token flows
    and secret-safe error handling using an isolated test database.
    """
    monkeypatch.setenv("TESTING", "true")
    client = TestClient(app)

    ts = int(time.time() * 1000)
    user_username = f"resend_user_{ts}"
    user_email = f"resend_user_{ts}@proofmesh.local"
    create_user(
        username=user_username,
        email=user_email,
        password_hash=hash_password("InitialUserPass123!"),
        role="user",
        full_name="Resend Test User",
    )

    admin_username = f"resend_admin_{ts}"
    admin_email = f"resend_admin_{ts}@proofmesh.local"
    create_user(
        username=admin_username,
        email=admin_email,
        password_hash=hash_password("InitialAdminPass123!"),
        role="admin",
        full_name="Resend Test Admin",
    )

    # 1. Verify email config structure and safe error handling (no secret leaks)
    config = get_email_config()
    assert config["provider"] in ("smtp", "resend", "development")

    bad_dispatch = send_password_reset_email(
        to_email="invalid_address_format",
        raw_token="fake_token",
        role_scope="user",
    )
    error_msg = str(bad_dispatch.get("error") or "")
    api_key = config.get("resend_api_key", "")
    if api_key and len(api_key) > 10:
        assert api_key not in error_msg, "Resend API key must never leak in error output"

    # 2. User Forgot Password & Single-Use Reset Flow
    user_new_pw = "NewUserPass456!Secure"
    user_fp_resp = client.post(
        "/api/auth/forgot-password",
        json={"email": user_email},
    )
    assert user_fp_resp.status_code == 200
    assert "message" in user_fp_resp.json()

    last_dispatched = get_last_dispatched_reset()
    assert last_dispatched is not None
    assert last_dispatched.get("recipient") == user_email
    user_raw_token = last_dispatched.get("token", "")
    assert len(user_raw_token) >= 16

    with get_db_session() as db:
        latest_token_row = (
            db.query(PasswordResetToken)
            .filter(PasswordResetToken.role_scope == "user")
            .order_by(PasswordResetToken.created_at.desc())
            .first()
        )
        assert latest_token_row is not None
        user_token_id = latest_token_row.id
        assert latest_token_row.role_scope == "user"
        assert latest_token_row.used_at is None
        assert _as_utc(latest_token_row.expires_at) > datetime.now(timezone.utc)

    user_reset_resp = client.post(
        "/api/auth/reset-password",
        json={"token": user_raw_token, "new_password": user_new_pw},
    )
    assert user_reset_resp.status_code == 200

    with get_db_session() as db:
        db_token = db.query(PasswordResetToken).filter(PasswordResetToken.id == user_token_id).first()
        assert db_token is not None and db_token.used_at is not None

    user_reuse_resp = client.post(
        "/api/auth/reset-password",
        json={"token": user_raw_token, "new_password": "AnotherPassword123!"},
    )
    assert user_reuse_resp.status_code == 400

    user_login_resp = client.post(
        "/api/auth/login",
        data={"username": user_username, "password": user_new_pw},
    )
    assert user_login_resp.status_code == 200

    # 3. Admin Forgot Password & Role-Scoped Single-Use Reset Flow
    admin_new_pw = "NewAdminPass789!Secure"
    admin_fp_resp = client.post(
        "/api/auth/admin/forgot-password",
        json={"email": admin_email},
    )
    assert admin_fp_resp.status_code == 200
    assert "message" in admin_fp_resp.json()

    admin_dispatched = get_last_dispatched_reset()
    assert admin_dispatched is not None
    assert admin_dispatched.get("recipient") == admin_email
    admin_raw_token = admin_dispatched.get("token", "")
    assert len(admin_raw_token) >= 16

    with get_db_session() as db:
        admin_token_row = (
            db.query(PasswordResetToken)
            .filter(PasswordResetToken.role_scope == "admin")
            .order_by(PasswordResetToken.created_at.desc())
            .first()
        )
        assert admin_token_row is not None
        admin_token_id = admin_token_row.id
        assert admin_token_row.role_scope == "admin"
        assert admin_token_row.used_at is None
        assert _as_utc(admin_token_row.expires_at) > datetime.now(timezone.utc)

    admin_reset_resp = client.post(
        "/api/auth/admin/reset-password",
        json={"token": admin_raw_token, "new_password": admin_new_pw},
    )
    assert admin_reset_resp.status_code == 200

    with get_db_session() as db:
        db_admin_token = db.query(PasswordResetToken).filter(PasswordResetToken.id == admin_token_id).first()
        assert db_admin_token is not None and db_admin_token.used_at is not None

    admin_reuse_resp = client.post(
        "/api/auth/admin/reset-password",
        json={"token": admin_raw_token, "new_password": "AnotherPassword123!"},
    )
    assert admin_reuse_resp.status_code == 400

    admin_login_resp = client.post(
        "/api/auth/login",
        data={"username": admin_username, "password": admin_new_pw},
    )
    assert admin_login_resp.status_code == 200


@pytest.mark.integration
def test_live_resend_email_dispatch():
    """Live integration test against Resend API; skipped cleanly if credentials or network are unavailable."""
    config = get_email_config()
    if config.get("provider") != "resend" or not config.get("resend_api_key"):
        pytest.skip("Resend provider / RESEND_API_KEY not configured for live dispatch test.")
    if not _can_resolve_host("api.resend.com", 443):
        pytest.skip("External network access to api.resend.com is unavailable in this environment.")

    recipient = os.getenv("RESEND_TEST_RECIPIENT", config.get("smtp_from") or "sharmabhawana66770@gmail.com")
    dispatch_res = send_password_reset_email(
        to_email=recipient,
        raw_token="test_resend_token_live_check",
        role_scope="user",
        expires_minutes=15,
    )
    assert dispatch_res.get("delivered") is True, f"Resend live delivery failed: {dispatch_res.get('error')}"
    assert bool(dispatch_res.get("provider_msg_id"))


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from conftest import isolated_sqlite_database

    os.environ["TESTING"] = "true"
    with tempfile.TemporaryDirectory() as tmp_dir:
        with isolated_sqlite_database(Path(tmp_dir) / "resend_audit.db"):
            sys.exit(pytest.main([__file__, "-v"]))
