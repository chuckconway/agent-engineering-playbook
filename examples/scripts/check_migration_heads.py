#!/usr/bin/env python3
"""Check that there is exactly one Alembic migration head.

Parses migration files directly — no database connection needed.
Exits 0 if single head, 1 if multiple heads detected.

PORTABLE VERSION: Adapt MIGRATIONS_DIR to match your project's
migration directory.

Usage:
    python scripts/check_migration_heads.py
"""

import ast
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
        for node in ast.parse(migration_file.read_text(encoding="utf-8")).body:
            if isinstance(node, ast.Assign):
                names = [target.id for target in node.targets if isinstance(target, ast.Name)]
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                names = [node.target.id]
            else:
                continue
            if "revision" in names:
                revisions.add(ast.literal_eval(node.value))
            elif "down_revision" in names:
                # None, one revision, or a tuple of them for a merge
                parents = ast.literal_eval(node.value) or ()
                down_revisions.update([parents] if isinstance(parents, str) else parents)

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
