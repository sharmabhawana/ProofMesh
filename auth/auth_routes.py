"""
ProofMesh — Authentication Routes

Provides endpoints for:
- User registration with password complexity enforcement and rate limiting
- User and admin login (OAuth2 password flow) with rate limiting
- Server-side logout and token revocation
- Forgot password / password reset (single-use token, email delivery)
- Current user profile retrieval (/me)
- Administrator user management (/admin/users, /admin/users/{id}/status)
"""

import hashlib
import json
import os
import re
import secrets
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta
from typing import Optional

import jwt
from fastapi import APIRouter, Depends, Form, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, Field

from auth.auth_database import (
    create_user,
    find_user_by_email,
    find_user_by_google_sub,
    find_user_by_id,
    find_user_by_username,
    find_user_by_username_or_email,
    link_google_account,
    list_users,
    revoke_all_user_sessions,
    set_user_password,
    unlink_google_account,
    update_user_status,
    revoke_token,
    create_password_reset_token,
    verify_password_reset_token,
    consume_password_reset_token,
    record_admin_audit_log,
    list_admin_audit_logs,
)
from auth.db_session import check_db_connection, get_db_session
from auth.models import (
    DatasetRecord,
    MLTrainingRun,
    Report,
    Upload,
    User,
    VerificationEventRecord,
    Workflow,
)

from auth.security import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user,
    require_admin,
    is_owner_admin,
    get_configured_admin_emails,
    validate_password_strength,
    login_rate_limiter,
    register_rate_limiter,
    forgot_password_rate_limiter,
    oauth2_scheme,
    resolve_jwt_secret,
    JWT_ALGORITHM,
    ACCESS_TOKEN_EXPIRE_MINUTES,
    REMEMBER_ME_TOKEN_EXPIRE_MINUTES,
)

from auth.email_service import send_password_reset_email, send_google_account_notice_email

router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"]
)


class RegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    email: str = Field(max_length=254)
    password: str = Field(min_length=8, max_length=128)
    full_name: str | None = Field(default=None, max_length=100)


class UserStatusRequest(BaseModel):
    is_active: bool


def public_user(user):
    """Return a safe dictionary representation of a user without password hashes."""
    user_dict = dict(user)
    return {
        "id": user_dict["id"],
        "username": user_dict["username"],
        "email": user_dict["email"],
        "full_name": user_dict.get("full_name") or user_dict["username"],
        "role": user_dict["role"],
        "is_active": bool(user_dict["is_active"]),
        "auth_provider": user_dict.get("auth_provider") or "email",
        "has_password": bool(user_dict.get("has_password", True)),
        "google_linked": bool(user_dict.get("google_linked")),
        "created_at": str(user_dict.get("created_at", "")),
    }


def get_client_ip(request: Request) -> str:
    """Extract client IP safely from request headers or socket address."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "127.0.0.1"


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register_user(data: RegisterRequest, request: Request):
    """
    Register a new user account.
    Enforces password complexity, unique username/email, and rate limiting.
    Always assigns the standard 'user' role.
    """
    client_ip = get_client_ip(request)
    if not register_rate_limiter.is_allowed(client_ip):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many registration attempts. Please try again later."
        )

    username = data.username.strip()
    email = data.email.strip().lower()

    if not username:
        raise HTTPException(
            status_code=400,
            detail="Username cannot be empty."
        )

    # Validate username character restrictions (alphanumeric, dot, underscore, dash)
    if not re.fullmatch(r"[a-zA-Z0-9_.-]{3,50}", username):
        raise HTTPException(
            status_code=400,
            detail="Username must be 3-50 characters long and contain only letters, numbers, underscores, dots, or hyphens."
        )

    if not re.fullmatch(
        r"[^@\s]+@[^@\s]+\.[^@\s]+",
        email
    ):
        raise HTTPException(
            status_code=400,
            detail="Enter a valid email address."
        )

    # Check for duplicate email
    if find_user_by_email(email):
        raise HTTPException(
            status_code=409,
            detail="An account with this email already exists."
        )

    # Check for duplicate username
    if find_user_by_username(username):
        raise HTTPException(
            status_code=409,
            detail="An account with this username already exists."
        )

    # Validate password complexity
    try:
        validate_password_strength(data.password)
    except ValueError as val_err:
        raise HTTPException(
            status_code=400,
            detail=str(val_err)
        )

    password_hash = hash_password(data.password)

    try:
        user_id = create_user(
            username=username,
            email=email,
            password_hash=password_hash,
            role="user",
            full_name=data.full_name
        )
    except Exception:
        raise HTTPException(
            status_code=409,
            detail="Unable to create account. The email or username may already exist."
        )

    return {
        "message": "Account created successfully.",
        "user_id": user_id,
        "role": "user"
    }


@router.post("/login")
def login_user(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    remember_me: bool = Form(default=False),
):
    """
    Authenticate user via OAuth2 password grant.
    Enforces rate limiting, constant-time verification, active status, and portal role scoping.
    """
    client_ip = get_client_ip(request)
    if not login_rate_limiter.is_allowed(client_ip):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Please try again later."
        )

    identifier = form_data.username.strip()
    user = find_user_by_username_or_email(identifier)

    # Verify password with constant-time computation (reject passwordless OAuth placeholders cleanly)
    stored_hash = user["password_hash"] if user else ""
    has_pw = bool(user.get("has_password", True)) if user else False
    is_valid = (
        verify_password(form_data.password, stored_hash)
        if (user and has_pw and not str(stored_hash).startswith("oauth:"))
        else False
    )

    if not user or not is_valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username/email or password.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    if not user["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account has been disabled. Contact an administrator."
        )

    # Role-aware portal verification: reject misrouted logins and enforce ADMIN_EMAIL
    requested_scopes = form_data.scopes or []
    if "admin" in requested_scopes:
        if not is_owner_admin(dict(user)):
            record_admin_audit_log(
                action="ADMIN_LOGIN_DENIED",
                actor_user_id=user["id"],
                actor_email=user["email"],
                ip_address=client_ip,
                details={"reason": "Non-owner or non-admin account attempted Admin Portal login"},
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access Denied: Account '{user['username']}' is not authorized as an Owner Administrator for the Admin Portal. Please use User Sign In.",
            )
        record_admin_audit_log(
            action="ADMIN_LOGIN_SUCCESS",
            actor_user_id=user["id"],
            actor_email=user["email"],
            ip_address=client_ip,
        )
    elif "user" in requested_scopes:
        if user["role"] == "admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access Restricted: Account '{user['username']}' is an Administrator. Please use the Admin Portal tab to sign in.",
            )
    user_payload = dict(user)
    if user_payload["role"] == "admin" and not is_owner_admin(user_payload):
        # Fail closed / downgrade non-owner admin rows on unified login
        user_payload["role"] = "user"
    elif is_owner_admin(user_payload):
        record_admin_audit_log(
            action="ADMIN_LOGIN_SUCCESS",
            actor_user_id=user_payload["id"],
            actor_email=user_payload["email"],
            ip_address=client_ip,
        )

    remember_flag = isinstance(remember_me, bool) and remember_me
    ttl_minutes = REMEMBER_ME_TOKEN_EXPIRE_MINUTES if remember_flag else ACCESS_TOKEN_EXPIRE_MINUTES
    token = create_access_token(user_payload["id"], role=user_payload["role"], expires_minutes=ttl_minutes)

    return {
        "access_token": token,
        "token_type": "bearer",
        "remember_me": remember_flag,
        "expires_in_minutes": ttl_minutes,
        "user": public_user(user_payload)
    }


@router.post("/admin/login")
def login_admin(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    remember_me: bool = Form(default=False),
):
    """
    Dedicated Admin Portal login endpoint: strictly requires role='admin'.
    Rejects ordinary user accounts with HTTP 403.
    """
    form_data.scopes = ["admin"]
    return login_user(request=request, form_data=form_data, remember_me=remember_me)


@router.post("/user/login")
def login_standard_user(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    remember_me: bool = Form(default=False),
):
    """
    Dedicated User Portal login endpoint: strictly requires role='user'.
    Rejects administrator accounts with HTTP 403, advising them to use the Admin Portal.
    """
    form_data.scopes = ["user"]
    return login_user(request=request, form_data=form_data, remember_me=remember_me)


@router.post("/logout")
def logout_user(
    token: str = Depends(oauth2_scheme),
    current_user: dict = Depends(get_current_user),
):
    """
    Server-side logout: Invalidates current JWT by recording its SHA-256 hash
    in the revoked_tokens database table. Subsequent requests with this token are rejected.
    """
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    secret = resolve_jwt_secret()

    try:
        payload = jwt.decode(token, secret, algorithms=[JWT_ALGORITHM])
        exp_timestamp = payload.get("exp")
        if exp_timestamp:
            expires_at = datetime.fromtimestamp(exp_timestamp, tz=timezone.utc)
        else:
            expires_at = datetime.now(timezone.utc) + timedelta(hours=1)
    except Exception:
        expires_at = datetime.now(timezone.utc) + timedelta(hours=1)

    revoke_token(token_hash, current_user["id"], expires_at)

    return {
        "message": "Logged out successfully. Session invalidated.",
        "revoked": True
    }


@router.post("/logout-all")
def logout_all_sessions(
    request: Request,
    token: str = Depends(oauth2_scheme),
    current_user: dict = Depends(get_current_user),
):
    """Invalidate all active JWT sessions for the current user across all devices."""
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    revoke_token(token_hash, current_user["id"], datetime.now(timezone.utc) + timedelta(hours=24))
    invalidated_at = revoke_all_user_sessions(current_user["id"])
    record_admin_audit_log(
        action="USER_LOGOUT_ALL_SESSIONS",
        actor_user_id=current_user["id"],
        actor_email=current_user["email"],
        ip_address=get_client_ip(request),
    )
    return {
        "message": "All active sessions have been signed out.",
        "revoked": True,
        "invalidated_at": str(invalidated_at) if invalidated_at else None,
    }


@router.get("/me")
def get_profile(
    current_user=Depends(get_current_user)
):
    """Return the profile of the currently authenticated user."""
    return public_user(current_user)


class SetPasswordRequest(BaseModel):
    new_password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)


class LinkGoogleAccountRequest(BaseModel):
    credential: Optional[str] = Field(default=None, min_length=20)
    access_token: Optional[str] = Field(default=None, min_length=20)


@router.post("/me/set-password")
def set_account_password(
    data: SetPasswordRequest,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    """Allow passwordless (Google-only) accounts to set an initial ProofMesh password."""
    fresh_user = find_user_by_id(current_user["id"])
    if not fresh_user:
        raise HTTPException(status_code=404, detail="User account not found.")
    if bool(fresh_user["has_password"]) and not str(fresh_user["password_hash"] or "").startswith("oauth:"):
        raise HTTPException(
            status_code=400,
            detail="Your account already has a password. Use change password instead.",
        )
    if data.new_password != data.confirm_password:
        raise HTTPException(status_code=400, detail="Passwords do not match.")
    try:
        validate_password_strength(data.new_password)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    if not set_user_password(current_user["id"], hash_password(data.new_password)):
        raise HTTPException(status_code=500, detail="Failed to set account password.")

    record_admin_audit_log(
        action="USER_PASSWORD_CREATED",
        actor_user_id=current_user["id"],
        actor_email=current_user["email"],
        ip_address=get_client_ip(request),
    )
    updated = find_user_by_id(current_user["id"])
    return {
        "message": "ProofMesh password created successfully. You can now sign in with Email or Google.",
        "user": public_user(updated),
    }


@router.post("/me/change-password")
def change_account_password(
    data: ChangePasswordRequest,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    """Update an existing account password, invalidating older sessions and returning a fresh token."""
    fresh_user = find_user_by_id(current_user["id"])
    if not fresh_user:
        raise HTTPException(status_code=404, detail="User account not found.")
    if not bool(fresh_user["has_password"]) or str(fresh_user["password_hash"] or "").startswith("oauth:"):
        raise HTTPException(
            status_code=400,
            detail="This account does not have a password yet. Create one using Set Password.",
        )
    if not verify_password(data.current_password, fresh_user["password_hash"]):
        raise HTTPException(status_code=401, detail="Current password is incorrect.")
    if data.new_password != data.confirm_password:
        raise HTTPException(status_code=400, detail="New passwords do not match.")
    try:
        validate_password_strength(data.new_password)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    if not set_user_password(current_user["id"], hash_password(data.new_password)):
        raise HTTPException(status_code=500, detail="Failed to update password.")

    revoke_all_user_sessions(current_user["id"])
    role_for_token = "admin" if is_owner_admin(dict(fresh_user)) else "user"
    fresh_token = create_access_token(current_user["id"], role=role_for_token)
    record_admin_audit_log(
        action="USER_PASSWORD_CHANGED",
        actor_user_id=current_user["id"],
        actor_email=current_user["email"],
        ip_address=get_client_ip(request),
    )
    updated = find_user_by_id(current_user["id"])
    return {
        "message": "Password updated successfully. Other sessions have been signed out.",
        "access_token": fresh_token,
        "token_type": "bearer",
        "user": public_user(updated),
    }


@router.post("/me/link-google")
def link_current_user_google(
    data: LinkGoogleAccountRequest,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    """Link a verified Google account to the currently authenticated user."""
    client_id = _resolve_google_client_id()
    if not client_id:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google OAuth is not configured on the server.",
        )

    idinfo = _verify_google_identity(data.credential, data.access_token, client_id)
    google_sub = str(idinfo.get("sub") or "").strip()
    google_email = (idinfo.get("email") or "").strip().lower()
    full_name = (idinfo.get("name") or "").strip()[:100] or None

    existing_sub_owner = find_user_by_google_sub(google_sub)
    if existing_sub_owner and existing_sub_owner.id != current_user["id"]:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This Google account is already linked to another ProofMesh account.",
        )

    existing_email_owner = find_user_by_email(google_email)
    if existing_email_owner and existing_email_owner.id != current_user["id"]:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This Google email already belongs to a different ProofMesh account.",
        )

    fresh_user = find_user_by_id(current_user["id"])
    if fresh_user and fresh_user.google_sub and fresh_user.google_sub != google_sub:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Your account is already linked to a different Google account. Unlink it first to switch.",
        )

    if not link_google_account(current_user["id"], google_sub, full_name=full_name):
        raise HTTPException(status_code=400, detail="Could not link Google account.")

    record_admin_audit_log(
        action="USER_LINKED_GOOGLE",
        actor_user_id=current_user["id"],
        actor_email=current_user["email"],
        ip_address=get_client_ip(request),
        details={"google_email": google_email},
    )
    updated = find_user_by_id(current_user["id"])
    return {
        "message": "Google account connected successfully.",
        "user": public_user(updated),
    }


@router.post("/me/unlink-google")
def unlink_current_user_google(
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    """Unlink Google Sign-In only if the user has a password sign-in method configured."""
    ok, msg = unlink_google_account(current_user["id"])
    if not ok:
        raise HTTPException(status_code=400, detail=msg)
    record_admin_audit_log(
        action="USER_UNLINKED_GOOGLE",
        actor_user_id=current_user["id"],
        actor_email=current_user["email"],
        ip_address=get_client_ip(request),
    )
    updated = find_user_by_id(current_user["id"])
    return {
        "message": msg,
        "user": public_user(updated),
    }


@router.get("/admin/users")
def admin_get_users(
    admin=Depends(require_admin)
):
    """Administrator-only: list all registered users."""
    users = list_users()
    return {
        "total_users": len(users),
        "users": users
    }


@router.patch("/admin/users/{user_id}/status")
def admin_update_user(
    user_id: int,
    data: UserStatusRequest,
    admin=Depends(require_admin)
):
    """Administrator-only: update user active/disabled status. Prevents self-disabling."""
    if user_id == admin["id"] and not data.is_active:
        raise HTTPException(
            status_code=400,
            detail="You cannot disable your own account."
        )

    if not update_user_status(
        user_id,
        data.is_active
    ):
        raise HTTPException(
            status_code=404,
            detail="User not found."
        )

    record_admin_audit_log(
        action="USER_STATUS_CHANGED",
        actor_user_id=admin["id"],
        actor_email=admin["email"],
        target_user_id=user_id,
        details={"is_active": data.is_active},
    )

    return {
        "message": "User account status updated.",
        "user_id": user_id,
        "is_active": data.is_active
    }


class GoogleAuthRequest(BaseModel):
    credential: Optional[str] = Field(default=None, min_length=20)
    access_token: Optional[str] = Field(default=None, min_length=20)
    portal: str = Field(default="unified", pattern="^(user|admin|unified)$")
    remember_me: bool = Field(default=False)
    link_password: Optional[str] = Field(default=None, max_length=128)


def _resolve_google_client_id() -> str:
    return (
        os.getenv("GOOGLE_OAUTH_CLIENT_ID")
        or os.getenv("GOOGLE_CLIENT_ID")
        or ""
    ).strip()


def _verify_google_access_token(access_token: str, client_id: str) -> dict:
    """
    Verify a Google OAuth2 access token directly with Google endpoints:
    1) /oauth2/v3/tokeninfo checks audience (`aud`/`azp`) matches GOOGLE_OAUTH_CLIENT_ID and expiry > 0.
    2) /oauth2/v3/userinfo fetches verified `sub`, `email`, `email_verified`, and `name`.
    """
    tokeninfo_url = "https://oauth2.googleapis.com/tokeninfo?" + urllib.parse.urlencode(
        {"access_token": access_token}
    )
    req_info = urllib.request.Request(
        tokeninfo_url,
        headers={"User-Agent": "ProofMesh-OAuth/1.0"},
        method="GET",
    )
    try:
        with urllib.request.urlopen(req_info, timeout=8) as resp:
            token_meta = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid Google access token (status {exc.code}).",
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Unable to verify Google access token: {exc}",
        )

    token_aud = (token_meta.get("aud") or token_meta.get("azp") or "").strip()
    if token_aud != client_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Google access token audience mismatch.",
        )

    try:
        expires_in = int(token_meta.get("expires_in") or 0)
    except (TypeError, ValueError):
        expires_in = 0
    if expires_in <= 0:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Google access token is expired.",
        )

    userinfo_req = urllib.request.Request(
        "https://www.googleapis.com/oauth2/v3/userinfo",
        headers={
            "Authorization": f"Bearer {access_token}",
            "User-Agent": "ProofMesh-OAuth/1.0",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(userinfo_req, timeout=8) as resp:
            userinfo = json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Unable to load verified Google user profile: {exc}",
        )

    if not userinfo.get("sub") and token_meta.get("sub"):
        userinfo["sub"] = token_meta.get("sub")
    if not userinfo.get("email") and token_meta.get("email"):
        userinfo["email"] = token_meta.get("email")
    if "email_verified" not in userinfo and "email_verified" in token_meta:
        userinfo["email_verified"] = token_meta.get("email_verified")
    return userinfo


def _verify_google_identity(
    credential: Optional[str],
    access_token: Optional[str],
    client_id: str,
) -> dict:
    """Verify either a Google ID token (`credential`) or OAuth2 `access_token` against Google."""
    if not credential and not access_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A Google OAuth token (credential or access_token) is required.",
        )

    if credential:
        try:
            from google.oauth2 import id_token as google_id_token
            from google.auth.transport import requests as google_requests

            idinfo = google_id_token.verify_oauth2_token(
                credential,
                google_requests.Request(),
                client_id,
            )
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Invalid Google OAuth credential: {exc}",
            )

        if idinfo.get("iss") not in ("accounts.google.com", "https://accounts.google.com"):
            raise HTTPException(status_code=401, detail="Invalid Google token issuer.")
    else:
        idinfo = _verify_google_access_token(access_token, client_id)

    verified_raw = idinfo.get("email_verified")
    is_email_verified = verified_raw is True or str(verified_raw).strip().lower() == "true"
    if not is_email_verified:
        raise HTTPException(status_code=403, detail="Google account email must be verified.")

    if not (idinfo.get("email") or "").strip():
        raise HTTPException(status_code=400, detail="Google token did not include an email address.")

    if not str(idinfo.get("sub") or "").strip():
        raise HTTPException(status_code=400, detail="Google token did not include a stable subject identifier (sub).")

    return idinfo


@router.get("/oauth/config")
def get_oauth_configuration():
    """
    Public read-only OAuth availability configuration.
    Exposes only public client ID (never client secrets or admin emails).
    """
    client_id = _resolve_google_client_id()
    return {
        "google_enabled": bool(client_id),
        "google_client_id": client_id or None,
        "admin_email_configured": bool(get_configured_admin_emails()),
    }


@router.post("/google")
def google_oauth_login(data: GoogleAuthRequest, request: Request):
    """
    Real Google OAuth 2.0 authentication endpoint.
    Cryptographically verifies Google token (ID token or OAuth2 token),
    issuer/audience against GOOGLE_OAUTH_CLIENT_ID, expiry, verified email, and immutable `sub`.
    """
    client_ip = get_client_ip(request)
    if not login_rate_limiter.is_allowed(client_ip):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many authentication attempts. Please try again later.",
        )

    client_id = _resolve_google_client_id()
    if not client_id:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google OAuth is not configured on the server. Set GOOGLE_OAUTH_CLIENT_ID.",
        )

    idinfo = _verify_google_identity(data.credential, data.access_token, client_id)

    email = (idinfo.get("email") or "").strip().lower()
    google_sub = str(idinfo.get("sub") or "").strip()

    full_name = (idinfo.get("name") or email.split("@")[0]).strip()[:100]
    owner_emails = get_configured_admin_emails()
    is_configured_owner = bool(owner_emails and email in owner_emails)

    # Scenario B: Existing Google-linked account matched cleanly by immutable Google `sub`
    user = find_user_by_google_sub(google_sub)

    if not user:
        existing_by_email = find_user_by_email(email)
        if existing_by_email:
            # Guard against account hijacking or switching Google subjects silently
            if existing_by_email.google_sub and existing_by_email.google_sub != google_sub:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="This email address is already linked to a different Google account.",
                )

            # Scenario D: Passwordless / Google-only account (including legacy OAuth rows missing `google_sub`)
            is_google_only = (
                not bool(existing_by_email["has_password"])
                or str(existing_by_email["password_hash"] or "").startswith("oauth:")
                or (existing_by_email["auth_provider"] or "").strip().lower() == "google"
            )
            if is_google_only:
                link_google_account(existing_by_email["id"], google_sub, full_name=full_name)
                record_admin_audit_log(
                    action="OAUTH_GOOGLE_SUB_BACKFILLED",
                    actor_user_id=existing_by_email["id"],
                    actor_email=email,
                    ip_address=client_ip,
                    details={"provider": "google"},
                )
                user = find_user_by_google_sub(google_sub)
            else:
                # Scenario C: Existing Email/Password user without Google linked yet — require password verification
                if not data.link_password:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail={
                            "code": "linking_required",
                            "linking_required": True,
                            "email": email,
                            "message": "An account with this email already exists. Enter your existing ProofMesh password to confirm linking Google Sign-In.",
                        },
                    )

                if not verify_password(data.link_password, existing_by_email["password_hash"]):
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Incorrect ProofMesh password. Cannot link Google Sign-In without verifying existing account ownership.",
                    )

                link_google_account(existing_by_email["id"], google_sub, full_name=full_name)
                record_admin_audit_log(
                    action="OAUTH_GOOGLE_LINKED",
                    actor_user_id=existing_by_email["id"],
                    actor_email=email,
                    ip_address=client_ip,
                    details={"provider": "google"},
                )
                user = find_user_by_google_sub(google_sub)
        else:
            # Scenario A: Brand new user — auto-create isolated empty workspace bound to `google_sub`
            local_part = re.sub(r"[^a-zA-Z0-9_.-]", "_", email.split("@")[0])[:32] or "user"
            candidate = local_part
            if len(candidate) < 3:
                candidate = f"{candidate}_pm"
            if find_user_by_username(candidate):
                candidate = f"{candidate[:36]}_{secrets.token_hex(4)}"

            # Unguessable placeholder ensures password grant cannot log into Google-only accounts
            oauth_placeholder_hash = f"oauth:google:{secrets.token_hex(32)}"
            assigned_role = "admin" if is_configured_owner else "user"
            create_user(
                username=candidate,
                email=email,
                password_hash=oauth_placeholder_hash,
                role=assigned_role,
                full_name=full_name,
                google_sub=google_sub,
                auth_provider="google",
                has_password=False,
            )
            user = find_user_by_google_sub(google_sub)

    if not user or not user.get("is_active"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account has been disabled. Contact an administrator.",
        )

    # Portal & role scoping (unified permits verified owner admin or standard users cleanly)
    user_dict = dict(user)
    if data.portal == "admin":
        if not is_owner_admin(user_dict):
            record_admin_audit_log(
                action="ADMIN_OAUTH_DENIED",
                actor_user_id=user_dict["id"],
                actor_email=email,
                ip_address=client_ip,
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access Denied: This Google account is not authorized as an Owner Administrator.",
            )
    elif data.portal == "user" and user_dict["role"] == "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator accounts must sign in through the Admin Portal tab.",
        )
    elif data.portal == "unified" and user_dict["role"] == "admin" and not is_owner_admin(user_dict):
        # Downgrade non-owner admin rows safely on unified login if ADMIN_EMAIL changed
        user_dict["role"] = "user"

    ttl_minutes = REMEMBER_ME_TOKEN_EXPIRE_MINUTES if data.remember_me else ACCESS_TOKEN_EXPIRE_MINUTES
    token = create_access_token(user_dict["id"], role=user_dict["role"], expires_minutes=ttl_minutes)
    record_admin_audit_log(
        action="OAUTH_GOOGLE_LOGIN",
        actor_user_id=user_dict["id"],
        actor_email=email,
        ip_address=client_ip,
        details={"portal": data.portal, "role": user_dict["role"]},
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "remember_me": bool(data.remember_me),
        "expires_in_minutes": ttl_minutes,
        "user": public_user(user_dict),
    }


@router.get("/admin/overview")
def admin_system_overview(admin=Depends(require_admin)):
    """
    Owner-only Administrator Dashboard telemetry:
    Returns real database metrics across users, workflows, datasets, verification events,
    ML runs, reports, system/Neo4j connectivity, recent sanitized errors, and audit logs.
    """
    with get_db_session() as session:
        total_users = session.query(User).count()
        active_users = session.query(User).filter(User.is_active == True).count()
        admin_users = session.query(User).filter(User.role == "admin").count()

        total_workflows = session.query(Workflow).count()
        completed_workflows = session.query(Workflow).filter(Workflow.status == "completed").count()
        failed_workflows = session.query(Workflow).filter(Workflow.status == "failed").count()
        running_workflows = session.query(Workflow).filter(Workflow.status == "running").count()

        total_datasets = session.query(DatasetRecord).count()
        compromised_datasets = session.query(DatasetRecord).filter(DatasetRecord.is_integrity_compromised == True).count()
        verified_datasets = session.query(DatasetRecord).filter(DatasetRecord.verification_status == "HASH_MATCH").count()
        total_uploads = session.query(Upload).count()
        total_verifications = session.query(VerificationEventRecord).count()
        total_ml_runs = session.query(MLTrainingRun).count()
        total_reports = session.query(Report).count()

        failed_wf_rows = (
            session.query(Workflow)
            .filter(Workflow.status == "failed")
            .order_by(Workflow.created_at.desc())
            .limit(10)
            .all()
        )
        recent_errors = [
            {
                "source": "workflow",
                "id": w.workflow_id,
                "name": w.workflow_name,
                "error": (w.error_message or "Execution failed")[:220],
                "timestamp": str(w.created_at) if w.created_at else "",
            }
            for w in failed_wf_rows
        ]

    from main import _check_neo4j_health

    db_health = check_db_connection()
    neo4j_health = _check_neo4j_health()
    audit_logs = list_admin_audit_logs(limit=25)

    record_admin_audit_log(
        action="ADMIN_OVERVIEW_VIEWED",
        actor_user_id=admin["id"],
        actor_email=admin["email"],
    )

    return {
        "users": {
            "total": total_users,
            "active": active_users,
            "disabled": max(0, total_users - active_users),
            "admins": admin_users,
        },
        "workflows": {
            "total": total_workflows,
            "completed": completed_workflows,
            "failed": failed_workflows,
            "running": running_workflows,
        },
        "datasets": {
            "total": total_datasets,
            "verified_hash_match": verified_datasets,
            "compromised": compromised_datasets,
            "uploads": total_uploads,
            "verification_events": total_verifications,
            "ml_runs": total_ml_runs,
            "reports": total_reports,
        },
        "system_health": {
            "environment": os.getenv("ENVIRONMENT", "development"),
            "database": db_health,
            "neo4j": neo4j_health,
            "gemini_configured": bool(os.getenv("GEMINI_API_KEY")),
            "google_oauth_configured": bool(_resolve_google_client_id()),
            "admin_email_configured": bool(get_configured_admin_emails()),
        },
        "recent_errors": recent_errors,
        "audit_logs": audit_logs,
    }


# ---------------------------------------------------------------------------
# Password Reset Flow
# ---------------------------------------------------------------------------

class ForgotPasswordRequest(BaseModel):
    email: str = Field(max_length=254)


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=10)
    new_password: str = Field(min_length=8, max_length=128)


@router.post("/forgot-password")
def forgot_password(data: ForgotPasswordRequest, request: Request):
    """
    Request a standard user password-reset link.

    Always returns HTTP 200 with a generic message regardless of whether the
    email address is registered. This prevents user-enumeration attacks.
    Rate-limited to 5 requests per 60 seconds per client IP.
    """
    client_ip = get_client_ip(request)
    if not forgot_password_rate_limiter.is_allowed(client_ip):
        raise HTTPException(
            status_code=429,
            detail="Too many requests. Please try again later."
        )

    # Generic response — never reveal whether the email is registered
    generic_response = {
        "message": (
            "If an account with that email exists, "
            "a password reset link has been sent."
        )
    }

    email = data.email.strip().lower()
    user = find_user_by_email(email)
    if user and user.get("is_active"):
        if not bool(user.get("has_password", True)) or str(user["password_hash"] or "").startswith("oauth:"):
            send_google_account_notice_email(to_email=email)
        else:
            raw_token = create_password_reset_token(user["id"], role_scope="user", expires_minutes=15)
            send_password_reset_email(
                to_email=email,
                raw_token=raw_token,
                role_scope="user",
                expires_minutes=15,
            )

    return generic_response


@router.post("/reset-password")
def reset_password(data: ResetPasswordRequest):
    """
    Validate a single-use password-reset token and update the user's password.
    Enforces that the token was issued for standard user scope ('user').

    The token is consumed (invalidated) on first successful use.
    Returns HTTP 400 for invalid, expired, role-mismatched, or already-used tokens.
    """
    user_id = verify_password_reset_token(data.token, expected_role="user")
    if not user_id:
        raise HTTPException(
            status_code=400,
            detail=(
                "This password reset link is invalid, expired, or does not match this recovery portal. "
                "Please request a new one."
            ),
        )

    # Validate new password strength before consuming the token
    try:
        validate_password_strength(data.new_password)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    new_hash = hash_password(data.new_password)
    success = consume_password_reset_token(data.token, new_hash, expected_role="user")

    if not success:
        raise HTTPException(
            status_code=400,
            detail=(
                "This password reset link is invalid, expired, or does not match this recovery portal. "
                "Please request a new one."
            ),
        )

    return {
        "message": (
            "Your password has been updated successfully. "
            "You can now sign in with your new password."
        )
    }


# ---------------------------------------------------------------------------
# Administrator Password Recovery Flow (Strict Role Isolation)
# ---------------------------------------------------------------------------

@router.post("/admin/forgot-password")
def admin_forgot_password(data: ForgotPasswordRequest, request: Request):
    """
    Administrator Password Recovery:
    Validates that the email belongs to an ACTIVE ADMINISTRATOR account.
    If the account exists but has 'user' privileges, NO token is generated,
    preventing privilege-escalation / unauthorized admin password resets.

    Always returns HTTP 200 with generic messaging to prevent role discovery.
    """
    client_ip = get_client_ip(request)
    if not forgot_password_rate_limiter.is_allowed(client_ip):
        raise HTTPException(
            status_code=429,
            detail="Too many requests. Please try again later."
        )

    generic_response = {
        "message": (
            "If an administrator account with that email exists, "
            "a password reset link has been sent."
        )
    }

    email = data.email.strip().lower()
    user = find_user_by_email(email)

    # Server-side role enforcement: MUST be an active owner administrator
    if user and is_owner_admin(dict(user)):
        raw_token = create_password_reset_token(user["id"], role_scope="admin", expires_minutes=15)
        send_password_reset_email(
            to_email=email,
            raw_token=raw_token,
            role_scope="admin",
            expires_minutes=15,
        )

    return generic_response


@router.post("/admin/reset-password")
def admin_reset_password(data: ResetPasswordRequest):
    """
    Validate an administrator-scoped single-use reset token and update the admin's password.
    Strictly verifies that:
      1. The token was generated via the administrator recovery flow (role_scope='admin').
      2. The account is currently an active administrator.
      3. The token has not expired and has not been used.
    """
    user_id = verify_password_reset_token(data.token, expected_role="admin")
    if not user_id:
        raise HTTPException(
            status_code=400,
            detail=(
                "This administrator reset link is invalid, expired, or unauthorized for admin recovery. "
                "Please request a new reset link."
            ),
        )

    try:
        validate_password_strength(data.new_password)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    new_hash = hash_password(data.new_password)
    success = consume_password_reset_token(data.token, new_hash, expected_role="admin")

    if not success:
        raise HTTPException(
            status_code=400,
            detail=(
                "This administrator reset link is invalid, expired, or unauthorized for admin recovery. "
                "Please request a new reset link."
            ),
        )

    return {
        "message": (
            "Administrator password updated successfully. "
            "You can now sign in to the Admin Portal with your new credentials."
        )
    }


class DeleteAccountRequest(BaseModel):
    password: Optional[str] = None
    confirmation: str


@router.delete("/account")
async def delete_own_account(
    payload: DeleteAccountRequest,
    current_user: dict = Depends(get_current_user),
):
    """Permanently delete the authenticated user's ProofMesh account."""
    if (payload.confirmation or "").strip().upper() != "DELETE":
        raise HTTPException(status_code=400, detail="Type DELETE to confirm account deletion.")

    user_id = current_user.get("id")
    user_record = get_user_by_id(user_id)
    if not user_record:
        raise HTTPException(status_code=404, detail="Account not found.")

    stored_hash = user_record.get("password_hash")
    if stored_hash:
        if not payload.password or not verify_password(payload.password, stored_hash):
            raise HTTPException(status_code=401, detail="Invalid password. Account deletion cancelled.")

    from auth.db_session import get_db_session
    from auth.models import UserAccount

    with get_db_session() as db:
        acct = db.query(UserAccount).filter(UserAccount.id == user_id).first()
        if not acct:
            raise HTTPException(status_code=404, detail="Account not found.")
        db.delete(acct)
        db.commit()

    return {"status": "deleted", "message": "Your ProofMesh account has been permanently deleted."}
