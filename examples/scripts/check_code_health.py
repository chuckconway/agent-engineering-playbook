#!/usr/bin/env python3
"""CI code health gate: MI, CC, file SLOC, aggregate file CC, duplication.

Designed to run in CI (no database/Redis needed). Reports ALL violations
before exiting with status 1 on failure.

PORTABLE VERSION: Adapt SCAN_PATH, EXCLUDE_PARTS, and DUPLICATION_AREAS
to match your project structure.

Usage:
    python scripts/check_code_health.py                     # all checks
    python scripts/check_code_health.py --check mi cc sloc  # specific checks
    python scripts/check_code_health.py --sloc-max 500      # override threshold

Dependencies:
    pip install radon    # Python code metrics (MI, CC, SLOC)
    npm install -g jscpd # Code duplication (or use npx)
"""

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

# ──────────────────────────────────────────────
# ADAPT THESE to your project
# ──────────────────────────────────────────────

# Thresholds (start lenient, tighten over time)
MI_MIN_GRADE = "B"         # Maintainability Index: minimum grade (A=best, F=worst)
CC_MAX_GRADE = "C"         # Cyclomatic Complexity: fail on grade D or worse (>20)
FILE_SLOC_MAX = 500        # Maximum source lines of code per file
AGG_CC_MAX = 160           # Maximum aggregate complexity per file
DUPLICATION_MAX_PCT = 2.75 # Maximum code duplication percentage

SCAN_PATH = "src/"         # Root directory to scan
EXCLUDE_PARTS = frozenset({"vendor", "migrations", "scripts", "tests", "__pycache__"})

# Directories to scan for duplication (independently, so one layer can't
# hide behind low duplication in another)
DUPLICATION_AREAS = [
    "src/api/",
    "src/ui/",
    "src/core/",
    "src/workers/",
]

ALL_CHECKS = ["mi", "cc", "sloc", "agg-cc", "duplication"]


# ──────────────────────────────────────────────
# Check implementations
# ──────────────────────────────────────────────


def _should_exclude(filepath: str) -> bool:
    """Return True if the file path contains an excluded directory."""
    return bool(set(Path(filepath).parts) & EXCLUDE_PARTS)


def _radon(*args: str) -> dict:
    """Run radon and return its JSON report.

    Exits if radon fails or the scan path has no Python files. Otherwise a missing
    tool or a wrong path would look the same as clean code.
    """
    if not any(Path(SCAN_PATH).rglob("*.py")):
        sys.exit(f"ERROR: no Python files in {SCAN_PATH}. Is SCAN_PATH right?")
    cmd = [sys.executable, "-m", "radon", *args, SCAN_PATH]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0 or not result.stdout.strip():
        sys.exit(f"ERROR: radon failed. Is it installed?\n{result.stderr.strip()}")
    return json.loads(result.stdout)


def check_maintainability() -> list[str]:
    """Return violations where MI grade is below minimum.

    Maintainability Index grades:
      A (20+) = Very maintainable
      B (10-19) = Maintainable
      C (0-9) = Needs improvement
      D/F (<0) = Unmaintainable
    """
    data = _radon("mi", "-j", "-n", MI_MIN_GRADE)
    violations = []
    for filepath, info in data.items():
        if _should_exclude(filepath):
            continue
        if isinstance(info, dict):
            grade = info.get("rank", "A")
            score = info.get("mi", 100)
            if grade > MI_MIN_GRADE:
                violations.append(f"  {filepath}: MI grade {grade} (score {score:.1f})")
    return violations


def check_complexity() -> list[str]:
    """Return violations where cyclomatic complexity is grade D or worse.

    CC grades:
      A (1-5)   = Simple
      B (6-10)  = Moderate
      C (11-20) = Complex but acceptable
      D (21-30) = Too complex
      E/F (31+) = Untestable
    """
    data = _radon("cc", "-j", "-n", "D")
    violations = []
    for filepath, blocks in data.items():
        if _should_exclude(filepath):
            continue
        for block in blocks:
            name = block.get("name", "?")
            complexity = block.get("complexity", 0)
            rank = block.get("rank", "A")
            lineno = block.get("lineno", 0)
            if rank >= "D":
                violations.append(
                    f"  {filepath}:{lineno} {name} — "
                    f"complexity {complexity} (grade {rank})"
                )
    return violations


def check_file_sloc(max_sloc: int) -> list[str]:
    """Return violations where any file exceeds the SLOC limit."""
    data = _radon("raw", "-j")
    violations = []
    for filepath, info in data.items():
        if _should_exclude(filepath):
            continue
        if isinstance(info, dict):
            sloc = info.get("sloc", 0)
            if sloc > max_sloc:
                violations.append((sloc, filepath))

    violations.sort(reverse=True)
    return [f"  {fp}: {sloc} SLOC (max {max_sloc})" for sloc, fp in violations]


def check_aggregate_complexity(max_agg: int) -> list[str]:
    """Return violations where aggregate CC per file exceeds threshold.

    This catches files where each function is individually acceptable
    but the file as a whole is too complex (e.g., 20 functions at CC 8 each).
    """
    data = _radon("cc", "-j")
    violations = []
    for filepath, blocks in data.items():
        if _should_exclude(filepath):
            continue
        if isinstance(blocks, list):
            total_cc = sum(b.get("complexity", 0) for b in blocks)
            if total_cc > max_agg:
                violations.append((total_cc, filepath))

    violations.sort(reverse=True)
    return [f"  {fp}: aggregate CC {cc} (max {max_agg})" for cc, fp in violations]


def _run_jscpd(scan_path: str, report_dir: str) -> tuple[float, int, int] | str:
    """Run jscpd on a path and return (pct, dup_lines, total_lines) or error."""
    cmd = [
        "npx", "jscpd", scan_path,
        "--reporters", "json",
        "--output", report_dir,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)

    report_file = Path(report_dir) / "jscpd-report.json"
    if not report_file.exists():
        return (
            f"Could not read jscpd report for {scan_path}: "
            f"stdout={result.stdout[:300]} stderr={result.stderr[:300]}"
        )

    data = json.loads(report_file.read_text())
    statistics = data.get("statistics", {})
    total = statistics.get("total", {})
    pct = total.get("percentage", 0)
    dup_lines = total.get("duplicatedLines", 0)
    total_lines = total.get("lines", 0)
    return (pct, dup_lines, total_lines)


def check_duplication(max_pct: float) -> list[str]:
    """Return violations if any area exceeds the duplication threshold.

    Scans each area independently so that a regression in one layer
    cannot hide behind low duplication elsewhere.
    """
    violations: list[str] = []

    if not any(Path(area).is_dir() for area in DUPLICATION_AREAS):
        sys.exit("ERROR: none of DUPLICATION_AREAS exists. Adapt it to your project.")

    for area in DUPLICATION_AREAS:
        if not Path(area).is_dir():
            continue

        report_dir = tempfile.mkdtemp(prefix="jscpd-")  # a fresh folder, so an old report can't pass for a new one
        result = _run_jscpd(area, report_dir)

        if isinstance(result, str):
            violations.append(f"  {result}")
            continue

        pct, dup_lines, total_lines = result
        if pct > max_pct:
            violations.append(
                f"  {area}: {pct:.2f}% duplicated (max {max_pct}%) "
                f"({dup_lines}/{total_lines} lines)"
            )

    return violations


# ──────────────────────────────────────────────
# Main
# ──────────────────────────────────────────────


def main() -> int:
    parser = argparse.ArgumentParser(description="Code health checks for CI")
    parser.add_argument(
        "--check", nargs="+", choices=ALL_CHECKS, default=ALL_CHECKS,
        help="Which checks to run (default: all)",
    )
    parser.add_argument("--sloc-max", type=int, default=FILE_SLOC_MAX)
    parser.add_argument("--agg-cc-max", type=int, default=AGG_CC_MAX)
    parser.add_argument("--dup-max", type=float, default=DUPLICATION_MAX_PCT)
    args = parser.parse_args()

    results: list[tuple[str, list[str]]] = []

    if "mi" in args.check:
        results.append(("Maintainability Index", check_maintainability()))
    if "cc" in args.check:
        results.append(("Cyclomatic Complexity", check_complexity()))
    if "sloc" in args.check:
        results.append(("File SLOC", check_file_sloc(args.sloc_max)))
    if "agg-cc" in args.check:
        results.append((
            "Aggregate File Complexity",
            check_aggregate_complexity(args.agg_cc_max),
        ))
    if "duplication" in args.check:
        results.append(("Code Duplication", check_duplication(args.dup_max)))

    failed = False
    for name, violations in results:
        if violations:
            failed = True
            print(f"\n  FAIL {name}:")
            for v in violations:
                print(v)
        else:
            print(f"  PASS {name}")

    if failed:
        print("\nCode health check failed. Fix violations above.")
        return 1

    print("\nAll code health checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
