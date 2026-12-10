import json
import socket
import sys
from contextlib import contextmanager
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Ensure ProofMesh project root is importable for all test suites inside tests/
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


def can_resolve_host(hostname: str, port: int = 443, timeout: float = 2.0) -> bool:
    """Return True if DNS resolution and TCP connectivity succeed for a live service."""
    try:
        with socket.create_connection((hostname, port), timeout=timeout):
            return True
    except OSError:
        return False


@contextmanager
def isolated_sqlite_database(db_path: Path):
    """
    Bind ProofMesh SQLAlchemy engine & SessionLocal to an isolated temporary SQLite DB,
    initialize the schema using auth_database.initialize_database(), and restore on exit.
    """
    import auth.auth_database as auth_db_mod
    import auth.db_session as db_session_mod
    from auth.security import (
        forgot_password_rate_limiter,
        login_rate_limiter,
        register_rate_limiter,
    )

    orig_session_engine = db_session_mod.engine
    orig_session_local = db_session_mod.SessionLocal
    orig_auth_engine = auth_db_mod.engine

    test_engine = create_engine(
        f"sqlite:///{db_path.as_posix()}",
        connect_args={"check_same_thread": False},
        echo=False,
    )
    TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

    db_session_mod.engine = test_engine
    db_session_mod.SessionLocal = TestSessionLocal
    auth_db_mod.engine = test_engine

    login_rate_limiter._requests.clear()
    register_rate_limiter._requests.clear()
    forgot_password_rate_limiter._requests.clear()

    try:
        auth_db_mod.initialize_database()
        yield test_engine
    finally:
        test_engine.dispose()
        db_session_mod.engine = orig_session_engine
        db_session_mod.SessionLocal = orig_session_local
        auth_db_mod.engine = orig_auth_engine
        login_rate_limiter._requests.clear()
        register_rate_limiter._requests.clear()
        forgot_password_rate_limiter._requests.clear()


@pytest.fixture
def isolated_db(tmp_path):
    """Provide an isolated SQLite database initialized with the current ORM schema."""
    with isolated_sqlite_database(tmp_path / "test_proofmesh.db") as eng:
        yield eng


@pytest.fixture(autouse=True)
def preserve_provenance_ledger():
    """Snapshot and restore production provenance_logs.json, hash chain, and generated_reports."""
    from provenance_integrity import CHAIN_FILE, LOG_FILE

    log_backup = LOG_FILE.read_bytes() if LOG_FILE.exists() else None
    chain_backup = CHAIN_FILE.read_bytes() if CHAIN_FILE.exists() else None
    reports_dir = ROOT_DIR / "generated_reports"
    existing_reports = set(reports_dir.iterdir()) if reports_dir.exists() else set()

    try:
        yield
    finally:
        if log_backup is not None:
            LOG_FILE.write_bytes(log_backup)
        elif LOG_FILE.exists():
            LOG_FILE.unlink()

        if chain_backup is not None:
            CHAIN_FILE.write_bytes(chain_backup)
        elif CHAIN_FILE.exists():
            CHAIN_FILE.unlink()

        if reports_dir.exists():
            for p in reports_dir.iterdir():
                if p not in existing_reports and p.is_file():
                    p.unlink(missing_ok=True)
