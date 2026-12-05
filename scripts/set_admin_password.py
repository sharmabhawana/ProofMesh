"""
ProofMesh — Secure Administrator Password Management Utility

Allows administrators to securely update account passwords or create an admin account.
Uses standard password complexity checks and PBKDF2/Argon2 hashing.
Never prints plain passwords or credentials.
"""

import getpass
import sys
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from auth.db_session import get_db_session
from auth.models import User
from auth.security import hash_password, validate_password_strength


def update_admin_password(username: str, new_password: str) -> bool:
    """Update password for an existing user and ensure role is admin."""
    validate_password_strength(new_password)
    new_hash = hash_password(new_password)

    with get_db_session() as session:
        user = session.query(User).filter(User.username == username.strip()).first()
        if not user:
            print(f"[ERROR] User '{username}' not found in the configured database.")
            return False

        user.password_hash = new_hash
        user.is_active = True
        user.role = "admin"
        print(f"[SUCCESS] Password updated for administrator '{username}'. Account is active with role='admin'.")
        return True


def main():
    print("=" * 55)
    print("ProofMesh — Secure Admin Password Management Utility")
    print("=" * 55)

    if len(sys.argv) > 1:
        username = sys.argv[1].strip()
    else:
        username = input("Enter admin username [default: bhawana123]: ").strip() or "bhawana123"

    try:
        pw1 = getpass.getpass(f"Enter new password for '{username}': ")
        pw2 = getpass.getpass("Confirm new password: ")
    except Exception:
        # Fallback if getpass is not supported in the active terminal
        pw1 = input(f"Enter new password for '{username}': ")
        pw2 = input("Confirm new password: ")

    if pw1 != pw2:
        print("[ERROR] Passwords do not match.")
        sys.exit(1)

    try:
        success = update_admin_password(username, pw1)
        sys.exit(0 if success else 1)
    except ValueError as ve:
        print(f"[ERROR] Password complexity requirement not met: {ve}")
        sys.exit(1)
    except Exception as e:
        print(f"[ERROR] Database error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
