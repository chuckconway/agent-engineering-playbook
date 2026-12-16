#!/usr/bin/env python3
"""Check that there is exactly one Alembic migration head.

Parses migration files directly — no database connection needed.
Exits 0 if single head, 1 if multiple heads detected.

PORTABLE VERSION: Adapt MIGRATIONS_DIR to match your project's
migration directory.

Usage:
    python scripts/check_migration_heads.py
"""

import re
import sys
from pathlib import Path

# Adapt this path to your project's migration directory
MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "migrations" / "versions"


def find_heads() -> set[str]:
    """Find migration head revisions by parsing files (no DB needed).

    Reads each migration file, extracts the `revision` and `down_revision`
    values, then computes heads as revisions that no other migration
    points to as its down_revision.
    """
    revisions: set[str] = set()
    down_revisions: set[str] = set()

    for migration_file in MIGRATIONS_DIR.glob("*.py"):
        text = migration_file.read_text()

        # Extract revision
        rev_match = re.search(
            r"^revision.*?=.*?['\"]([^'\"]+)['\"]", text, re.MULTILINE
        )
        if rev_match:
            revisions.add(rev_match.group(1))

        # Extract down_revision(s) — can be a single string or tuple
        for line in text.splitlines():
            if "down_revision" in line:
                down_revisions.update(re.findall(r"['\"]([^'\"]+)['\"]", line))

    return revisions - down_revisions


def main() -> int:
    if not MIGRATIONS_DIR.exists():
        print(f"ERROR: migrations directory not found at {MIGRATIONS_DIR}")
        print("Adapt MIGRATIONS_DIR, or remove this check if you don't use Alembic.")
        return 1

    heads = find_heads()
    if len(heads) == 1:
        print(f"OK: single migration head ({heads.pop()})")
        return 0
    elif len(heads) == 0:
        print("ERROR: no migration heads found")
        return 1
    else:
        print(f"ERROR: {len(heads)} migration heads detected: {sorted(heads)}")
        print("Fix: run 'alembic merge heads -m \"merge\"' or rebase one migration")
        return 1


if __name__ == "__main__":
    sys.exit(main())
