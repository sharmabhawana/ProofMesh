"""
ProofMesh Authentication — Database Layer

SQLAlchemy ORM database layer supporting PostgreSQL and SQLite.
Preserves existing method signatures and data contracts.
"""

import hashlib
import json
import secrets
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Any
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError

from auth.models import AdminAuditLog, Base, User, RevokedToken, PasswordResetToken
from auth.db_session import (
    engine,
    get_db_session,
    check_db_connection,
    get_database_url,
)


def get_connection():
    """Return a raw database connection for compatibility with legacy test helpers."""
    return engine.raw_connection()


def initialize_database() -> None:
    """
    Initialize database schema (creates tables if they do not exist)
    and ensures default administrator credentials exist.
    """
    # Create all tables defined in SQLAlchemy models
    Base.metadata.create_all(bind=engine)

    # Ensure unique index on username exists cleanly (isolated from column migrations)
    from sqlalchemy import inspect, text
    try:
        with engine.begin() as conn:
            conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS uq_users_username ON users(username)"))
    except Exception:
        pass

    # Schema migration: ensure role_scope column exists on password_reset_tokens
    try:
        inspector = inspect(engine)
        if inspector.has_table("password_reset_tokens"):
            cols = {c["name"] for c in inspector.get_columns("password_reset_tokens")}
            if "role_scope" not in cols:
                with engine.begin() as conn:
                    conn.execute(
                        text("ALTER TABLE password_reset_tokens ADD COLUMN role_scope VARCHAR(16) DEFAULT 'user'")
                    )
        if inspector.has_table("users"):
            user_cols = {c["name"] for c in inspector.get_columns("users")}
            is_pg = engine.dialect.name == "postgresql"
            if "google_sub" not in user_cols:
                with engine.begin() as conn:
                    conn.execute(
                        text("ALTER TABLE users ADD COLUMN google_sub VARCHAR(128)")
                    )
            if "auth_provider" not in user_cols:
                with engine.begin() as conn:
                    conn.execute(
                        text("ALTER TABLE users ADD COLUMN auth_provider VARCHAR(32) DEFAULT 'email'")
                    )
            if "has_password" not in user_cols:
                with engine.begin() as conn:
                    default_expr = "TRUE" if is_pg else "1"
                    conn.execute(
                        text(f"ALTER TABLE users ADD COLUMN has_password BOOLEAN NOT NULL DEFAULT {default_expr}")
                    )
            if "tokens_invalid_before" not in user_cols:
                with engine.begin() as conn:
                    ts_type = "TIMESTAMP WITH TIME ZONE" if is_pg else "TIMESTAMP"
                    conn.execute(
                        text(f"ALTER TABLE users ADD COLUMN tokens_invalid_before {ts_type}")
                    )
            try:
                with engine.begin() as conn:
                    false_val = "FALSE" if is_pg else "0"
                    true_val = "TRUE" if is_pg else "1"
                    conn.execute(
                        text(f"UPDATE users SET has_password = {false_val}, auth_provider = 'google' WHERE password_hash LIKE 'oauth:%'")
                    )
                    conn.execute(
                        text(
                            f"UPDATE users SET auth_provider = 'google_and_email' "
                            f"WHERE google_sub IS NOT NULL AND has_password = {true_val} "
                            f"AND (auth_provider IS NULL OR auth_provider IN ('email', 'email+google'))"
                        )
                    )
            except Exception:
                pass
            try:
                with engine.begin() as conn:
                    conn.execute(
                        text("CREATE UNIQUE INDEX IF NOT EXISTS uq_users_google_sub ON users(google_sub)")
                    )
            except Exception:
                pass
    except Exception:
        pass

    # Ensure default admin account exists
    from auth.security import hash_password

    admin_user = find_user_by_username("admin")
    if not admin_user:
        create_user(
            username="admin",
            email="admin@proofmesh.local",
            password_hash=hash_password("AdminPass123!"),
            role="admin",
            full_name="System Administrator",
        )


def find_user_by_email(email: str) -> Optional[User]:
    """Find a user by email address (case-insensitive)."""
    clean_email = email.strip().lower()
    with get_db_session() as session:
        user = (
            session.query(User)
            .filter(func.lower(User.email) == clean_email)
            .first()
        )
        if user:
            session.expunge(user)
        return user


def find_user_by_username(username: str) -> Optional[User]:
    """Find a user by username (case-insensitive)."""
    clean_username = username.strip().lower()
    with get_db_session() as session:
        user = (
            session.query(User)
            .filter(func.lower(User.username) == clean_username)
            .first()
        )
        if user:
            session.expunge(user)
        return user


def find_user_by_google_sub(google_sub: str) -> Optional[User]:
    """Find a user by verified Google OAuth `sub` identifier."""
    clean_sub = (google_sub or "").strip()
    if not clean_sub:
        return None
    with get_db_session() as session:
        user = (
            session.query(User)
            .filter(User.google_sub == clean_sub)
            .first()
        )
        if user:
            session.expunge(user)
        return user


def link_google_account(
    user_id: int,
    google_sub: str,
    full_name: Optional[str] = None,
) -> bool:
    """Bind a verified Google `sub` onto an existing verified user account."""
    clean_sub = (google_sub or "").strip()
    if not clean_sub:
        return False
    with get_db_session() as session:
        conflict = (
            session.query(User)
            .filter(User.google_sub == clean_sub, User.id != user_id)
            .first()
        )
        if conflict:
            return False
        user = session.query(User).filter(User.id == user_id).first()
        if not user:
            return False
        user.google_sub = clean_sub
        has_pw = bool(getattr(user, "has_password", True)) and not str(user.password_hash or "").startswith("oauth:")
        user.has_password = has_pw
        user.auth_provider = "google_and_email" if has_pw else "google"
        if full_name and not user.full_name:
            user.full_name = full_name.strip()[:100]
        return True


def set_user_password(user_id: int, new_password_hash: str) -> bool:
    """Set or update a user's password hash and synchronize auth_provider state."""
    if not new_password_hash or str(new_password_hash).startswith("oauth:"):
        return False
    with get_db_session() as session:
        user = session.query(User).filter(User.id == user_id).first()
        if not user:
            return False
        user.password_hash = new_password_hash
        user.has_password = True
        user.auth_provider = "google_and_email" if user.google_sub else "email"
        return True


def unlink_google_account(user_id: int) -> tuple[bool, str]:
    """
    Safely unlink Google OAuth from a user account.
    Refuses to remove Google when the user does not have a working password login method.
    """
    with get_db_session() as session:
        user = session.query(User).filter(User.id == user_id).first()
        if not user:
            return False, "User account not found."
        if not user.google_sub:
            return False, "No Google account is currently linked."
        has_pw = bool(getattr(user, "has_password", True)) and not str(user.password_hash or "").startswith("oauth:")
        if not has_pw:
            return False, "Cannot unlink Google because it is your only sign-in method. Set a ProofMesh password first."
        user.google_sub = None
        user.auth_provider = "email"
        return True, "Google account unlinked."


def revoke_all_user_sessions(user_id: int) -> Optional[datetime]:
    """Invalidate all previously issued JWT sessions for a user via tokens_invalid_before."""
    now = datetime.now(timezone.utc)
    with get_db_session() as session:
        user = session.query(User).filter(User.id == user_id).first()
        if not user:
            return None
        user.tokens_invalid_before = now
        return now


def find_user_by_username_or_email(identifier: str) -> Optional[User]:
    """Find a user by either username or email (case-insensitive)."""
    clean = identifier.strip().lower()
    with get_db_session() as session:
        user = (
            session.query(User)
            .filter(
                or_(
                    func.lower(User.username) == clean,
                    func.lower(User.email) == clean,
                )
            )
            .first()
        )
        if user:
            session.expunge(user)
        return user


def find_user_by_id(user_id: int) -> Optional[User]:
    """Find a user by primary key ID."""
    with get_db_session() as session:
        user = session.query(User).filter(User.id == user_id).first()
        if user:
            session.expunge(user)
        return user


def create_user(
    username: str,
    email: str,
    password_hash: str,
    role: str = "user",
    full_name: Optional[str] = None,
    google_sub: Optional[str] = None,
    auth_provider: str = "email",
    has_password: Optional[bool] = None,
) -> int:
    """
    Create a new user in the database.
    Returns the newly created user ID.
    Raises IntegrityError if username or email already exists.
    """
    clean_username = username.strip()
    clean_email = email.strip().lower()
    clean_name = full_name.strip() if full_name else clean_username
    effective_has_password = (
        (not str(password_hash or "").startswith("oauth:"))
        if has_password is None
        else bool(has_password)
    )
    normalized_provider = (auth_provider or "email").strip().lower()
    if normalized_provider == "email+google":
        normalized_provider = "google_and_email"

    # Guard against duplicate username or email prior to insertion
    if find_user_by_username(clean_username):
        raise IntegrityError("Username already exists", params=(clean_username,), orig=Exception("Unique constraint violation: username"))

    if find_user_by_email(clean_email):
        raise IntegrityError("Email already exists", params=(clean_email,), orig=Exception("Unique constraint violation: email"))

    with get_db_session() as session:
        new_user = User(
            username=clean_username,
            email=clean_email,
            password_hash=password_hash,
            role=role,
            is_active=True,
            full_name=clean_name,
            google_sub=(google_sub.strip() if google_sub else None),
            auth_provider=normalized_provider,
            has_password=effective_has_password,
        )
        session.add(new_user)
        session.flush()
        user_id = new_user.id
        return user_id


def list_users() -> List[Dict[str, Any]]:
    """List all users ordered by ID descending."""
    with get_db_session() as session:
        users = session.query(User).order_by(User.id.desc()).all()
        return [user.to_dict() for user in users]


def update_user_status(user_id: int, is_active: bool) -> bool:
    """
    Update a user's is_active status.
    Returns True if user found and updated, False otherwise.
    """
    with get_db_session() as session:
        user = session.query(User).filter(User.id == user_id).first()
        if not user:
            return False
        user.is_active = bool(is_active)
        return True


def revoke_token(token_hash: str, user_id: int, expires_at: datetime) -> bool:
    """
    Record a revoked JWT hash in the revoked_tokens table.
    Returns True on success.
    """
    # Ensure expires_at has timezone info
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    with get_db_session() as session:
        existing = session.query(RevokedToken).filter(RevokedToken.token_hash == token_hash).first()
        if existing:
            return True
        revoked = RevokedToken(
            token_hash=token_hash,
            user_id=user_id,
            expires_at=expires_at,
        )
        session.add(revoked)
        return True


def is_token_revoked(token_hash: str) -> bool:
    """
    Check if a JWT token hash exists in the revoked_tokens table and has not passed its expiration window.
    """
    now = datetime.now(timezone.utc)
    with get_db_session() as session:
        record = (
            session.query(RevokedToken)
            .filter(
                RevokedToken.token_hash == token_hash,
                RevokedToken.expires_at > now
            )
            .first()
        )
        return record is not None


def cleanup_expired_revoked_tokens() -> int:
    """Purge expired revoked tokens from the database. Returns count of deleted records."""
    now = datetime.now(timezone.utc)
    with get_db_session() as session:
        deleted = (
            session.query(RevokedToken)
            .filter(RevokedToken.expires_at <= now)
            .delete(synchronize_session=False)
        )
        return deleted


def create_password_reset_token(
    user_id: int,
    role_scope: str = "user",
    expires_minutes: int = 15
) -> str:
    """
    Generate a cryptographically secure, single-use password reset token.
    Stores the SHA-256 hash in the database and returns the raw secret token.
    Binds the token to the given role_scope ('user' or 'admin').
    """
    raw_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=expires_minutes)

    with get_db_session() as session:
        # Invalidate any existing unused reset tokens for this user
        session.query(PasswordResetToken).filter(
            PasswordResetToken.user_id == user_id,
            PasswordResetToken.used_at.is_(None)
        ).update({"used_at": datetime.now(timezone.utc)}, synchronize_session=False)

        reset_record = PasswordResetToken(
            token_hash=token_hash,
            user_id=user_id,
            role_scope=role_scope,
            expires_at=expires_at,
        )
        session.add(reset_record)

    return raw_token


def verify_password_reset_token(
    raw_token: str,
    expected_role: Optional[str] = None
) -> Optional[int]:
    """
    Verify a password reset token:
    Checks that the token exists, is not expired, has not been used,
    and matches the expected role_scope if specified.
    Returns the user_id if valid, or None if invalid/expired/role-mismatched.
    """
    if not raw_token or not isinstance(raw_token, str):
        return None

    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    now = datetime.now(timezone.utc)

    with get_db_session() as session:
        query = session.query(PasswordResetToken).filter(
            PasswordResetToken.token_hash == token_hash,
            PasswordResetToken.used_at.is_(None),
            PasswordResetToken.expires_at > now,
        )
        if expected_role:
            query = query.filter(PasswordResetToken.role_scope == expected_role)

        record = query.first()
        if record:
            return record.user_id
    return None


def consume_password_reset_token(
    raw_token: str,
    new_password_hash: str,
    expected_role: Optional[str] = None
) -> bool:
    """
    Atomically validate the reset token against the database and role_scope,
    update the user's password hash, and mark the token as used (single-use enforcement).
    """
    if not raw_token or not new_password_hash:
        return False

    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    now = datetime.now(timezone.utc)

    with get_db_session() as session:
        query = session.query(PasswordResetToken).filter(
            PasswordResetToken.token_hash == token_hash,
            PasswordResetToken.used_at.is_(None),
            PasswordResetToken.expires_at > now,
        )
        if expected_role:
            query = query.filter(PasswordResetToken.role_scope == expected_role)

        token_record = query.first()
        if not token_record:
            return False

        user = session.query(User).filter(User.id == token_record.user_id).first()
        if not user or not user.is_active:
            return False

        # Strictly enforce role boundary: user's current database role must match token's role_scope
        if expected_role and user.role != expected_role:
            return False

        # Update password hash, provider flags, invalidate prior tokens, and consume reset token
        user.password_hash = new_password_hash
        user.has_password = True
        user.auth_provider = "google_and_email" if user.google_sub else "email"
        user.tokens_invalid_before = now
        token_record.used_at = now
        return True


def record_admin_audit_log(
    action: str,
    actor_user_id: Optional[int] = None,
    actor_email: Optional[str] = None,
    target_user_id: Optional[int] = None,
    ip_address: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
) -> None:
    """Safely record an administrative or security audit event."""
    try:
        log_id = f"alog_{secrets.token_hex(8)}"
        with get_db_session() as session:
            entry = AdminAuditLog(
                log_id=log_id,
                actor_user_id=actor_user_id,
                actor_email=actor_email,
                action=action,
                target_user_id=target_user_id,
                ip_address=ip_address,
                details_json=json.dumps(details or {}, default=str),
            )
            session.add(entry)
    except Exception:
        pass


def list_admin_audit_logs(limit: int = 30) -> List[Dict[str, Any]]:
    """Return latest administrative audit logs."""
    with get_db_session() as session:
        rows = (
            session.query(AdminAuditLog)
            .order_by(AdminAuditLog.created_at.desc())
            .limit(limit)
            .all()
        )
        return [r.to_dict() for r in rows]


