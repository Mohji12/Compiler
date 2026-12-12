#!/usr/bin/env python3
"""
Secure CLI bootstrap for the first Super Admin account.

Usage (from project root):
  .\\venv\\Scripts\\python.exe scripts\\create_superadmin.py

Credentials are prompted interactively and never hardcoded.
Public registration cannot assign Super Admin privileges.
"""

from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.db.session import SessionLocal
from app.services.auth_service import EmailAlreadyRegisteredError, create_super_admin


def main() -> int:
    parser = argparse.ArgumentParser(description="Create or promote a Super Admin user")
    parser.add_argument("--email", help="Admin email (prompted if omitted)")
    parser.add_argument("--full-name", default=None, help="Optional display name")
    args = parser.parse_args()

    email = (args.email or input("Super Admin email: ")).strip()
    if not email or "@" not in email:
        print("Invalid email address.", file=sys.stderr)
        return 1

    password = getpass.getpass("Password (min 8 characters): ")
    confirm = getpass.getpass("Confirm password: ")
    if password != confirm:
        print("Passwords do not match.", file=sys.stderr)
        return 1
    if len(password) < 8:
        print("Password must be at least 8 characters.", file=sys.stderr)
        return 1

    db = SessionLocal()
    try:
        user = create_super_admin(
            db,
            email=email,
            password=password,
            full_name=args.full_name,
        )
        print(f"Super Admin ready: id={user.id} email={user.email}")
        return 0
    except EmailAlreadyRegisteredError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
