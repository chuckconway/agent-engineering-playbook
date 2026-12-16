#!/usr/bin/env python3
"""Quality delta gate: compare code quality metrics between PR base and HEAD.

Compares the current branch against the merge base with the base branch and
reports any quality regressions. Designed for CI but works locally too.

PORTABLE VERSION: Adapt BASE_REF, SCAN_PATH, NOQA_CEILING to your project.

Usage:
    python scripts/quality_delta.py                          # all checks
    python scripts/quality_delta.py --check all
    python scripts/quality_delta.py --check type-ignores noqa
    python scripts/quality_delta.py --check complexity annotations docstrings

Dependencies:
    pip install ruff   # For complexity, annotation, and docstring checks
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

# ──────────────────────────────────────────────
# ADAPT THESE to your project
# ──────────────────────────────────────────────
SCAN_PATH = Path("src")
THRESHOLD_FILE = Path(".type-ignore-threshold")
BASE_REF = "origin/dev"   # The branch PRs target

# Hard ceiling for `# noqa` suppression comments in src/.
# Start by counting your current noqas and setting this to that number.
# Lower it as you clean up. Never raise without team discussion.
NOQA_CEILING = 350

ALL_CHECKS = ["type-ignores", "noqa", "complexity", "annotations", "docstrings"]


# ──────────────────────────────────────────────
# Utility functions
# ──────────────────────────────────────────────


def _run(cmd: list[str], check: bool = False) -> subprocess.CompletedProcess[str]:
    """Run a subprocess, returning the CompletedProcess result."""
    return subprocess.run(cmd, capture_output=True, text=True, check=check)


def _get_merge_base() -> str | None:
    """Return the merge base commit between BASE_REF and HEAD, or None."""
    result = _run(["git", "merge-base", BASE_REF, "HEAD"])
    if result.returncode != 0:
        return None
    return result.stdout.strip()


def _get_changed_python_files(merge_base: str) -> list[str]:
    """Return Python files added, copied, modified, or renamed since merge_base."""
    result = _run([
        "git", "diff", "--name-only", "--diff-filter=ACMR",
        merge_base, "HEAD", "--", str(SCAN_PATH),
    ])
    if result.returncode != 0:
        sys.exit(f"ERROR: git diff failed\n{result.stderr}")
    return [f for f in result.stdout.splitlines() if f.endswith(".py") and Path(f).exists()]


def _count_pattern_in_tree(pattern: str, ref: str | None = None) -> int:
    """Count occurrences of a pattern in src/ at a given git ref (or working tree)."""
    if ref:
        result = _run(["git", "grep", "-c", pattern, ref, "--", str(SCAN_PATH)])
    else:
        result = _run(["git", "grep", "-c", pattern, "--", str(SCAN_PATH)])
    if result.returncode != 0 or not result.stdout.strip():
        return 0
    total = 0
    for line in result.stdout.strip().split("\n"):
        parts = line.rsplit(":", 1)
        if parts and parts[-1].isdigit():
            total += int(parts[-1])
    return total


def _run_ruff(rules: list[str], targets: list[str], source: str | None = None) -> list[str]:
    """Return one line per violation. Exits if ruff itself fails, so an error can't pass for clean code.

    With `source`, checks that text as if it were the file named in `targets`.
    """
    cmd = ["ruff", "check", "--select", ",".join(rules), "--no-fix", "--output-format", "json"]
    cmd += ["--stdin-filename", targets[0], "-"] if source is not None else targets
    result = subprocess.run(cmd, capture_output=True, text=True, input=source)
    if result.returncode not in (0, 1):
        sys.exit(f"ERROR: ruff failed\n{result.stderr}")
    return [
        f"{Path(v['filename']).name}:{v['location']['row']} {v['code']} {v['message']}"
        for v in json.loads(result.stdout)
    ]


# ──────────────────────────────────────────────
# Check result
# ──────────────────────────────────────────────


class CheckResult:
    """Outcome of a single quality check."""

    def __init__(
        self, name: str, passed: bool, summary: str, details: list[str] | None = None
    ) -> None:
        self.name = name
        self.passed = passed
        self.summary = summary
        self.details = details or []


# ──────────────────────────────────────────────
# Individual checks
# ──────────────────────────────────────────────


def check_type_ignores() -> CheckResult:
    """Count `# type: ignore` comments in src/. Fail if above threshold.

    This is an ABSOLUTE check — it compares against a hard ceiling,
    not against the merge base.
    """
    name = "type-ignores"
    current = _count_pattern_in_tree("type: ignore")

    if not THRESHOLD_FILE.exists():
        return CheckResult(name, False, f"{THRESHOLD_FILE} not found. Create it with your current count: {current}")

    threshold = int(THRESHOLD_FILE.read_text().strip())
    if current > threshold:
        return CheckResult(
            name, False,
            f"{current} (threshold: {threshold}) -- INCREASED",
            [
                f"  type: ignore count rose from {threshold} to {current}. "
                "Remove type: ignore comments or update .type-ignore-threshold."
            ],
        )
    return CheckResult(name, True, f"{current} (threshold: {threshold}) -- OK")


def check_noqa(merge_base: str) -> CheckResult:
    """Count `# noqa` comments in src/. Two-tier enforcement:

    1. Hard ceiling — prevents src/ from ever drifting above NOQA_CEILING
    2. Relative ratchet — prevents any single PR from increasing the count
    """
    name = "noqa"
    current = _count_pattern_in_tree("# noqa")

    # Hard ceiling check
    if current > NOQA_CEILING:
        return CheckResult(
            name, False,
            f"{current} (ceiling: {NOQA_CEILING}) -- EXCEEDED CEILING",
            [
                f"  noqa count in src/ is {current}, above the ceiling of "
                f"{NOQA_CEILING}. Either remove noqa comments, fix the "
                f"underlying violations, or discuss raising the ceiling."
            ],
        )

    # Relative ratchet — prevents a single PR from adding suppressions
    base_count = _count_pattern_in_tree("# noqa", merge_base)
    if current > base_count:
        return CheckResult(
            name, False,
            f"{base_count} -> {current} (ceiling: {NOQA_CEILING}) -- INCREASED",
            [
                f"  noqa count rose from {base_count} to {current}. "
                "Remove noqa comments or fix the underlying violations."
            ],
        )
    return CheckResult(
        name, True, f"{base_count} -> {current} (ceiling: {NOQA_CEILING}) -- OK"
    )


def check_complexity(changed_files: list[str], merge_base: str) -> CheckResult:
    """Check complexity of changed files. Fail if C901 violations increased."""
    name = "complexity"
    if not changed_files:
        return CheckResult(name, True, "no changed files")

    current_violations = _run_ruff(["C901"], changed_files)

    base_violations = _get_c901_at_ref(changed_files, merge_base)
    current_count = len(current_violations)
    base_count = len(base_violations)

    if current_count > base_count:
        return CheckResult(
            name, False,
            f"{base_count} -> {current_count} C901 violation(s) -- INCREASED",
            [f"  {v}" for v in current_violations],
        )
    return CheckResult(
        name, True, f"{base_count} -> {current_count} C901 violation(s) -- OK"
    )


def _get_c901_at_ref(files: list[str], ref: str) -> list[str]:
    """Get C901 violations for files as they existed at a git ref."""
    violations: list[str] = []
    for filepath in files:
        result = _run(["git", "show", f"{ref}:{filepath}"])
        if result.returncode != 0:
            continue  # File didn't exist at base
        violations.extend(_run_ruff(["C901"], [filepath], source=result.stdout))
    return violations


def check_annotations(changed_files: list[str]) -> CheckResult:
    """Check that every function in the changed files has type annotations.

    Rules checked:
      ANN001 — Missing type annotation for function argument
      ANN201 — Missing return type annotation for public function
      ANN202 — Missing return type annotation for private function
    """
    name = "annotations"
    if not changed_files:
        return CheckResult(name, True, "no changed files")

    violations = _run_ruff(["ANN001", "ANN201", "ANN202"], changed_files)
    if violations:
        return CheckResult(
            name, False,
            f"{len(violations)} missing type annotation(s)",
            [f"  {v}" for v in violations],
        )
    return CheckResult(name, True, "all changed functions have annotations -- OK")


def check_docstrings(changed_files: list[str]) -> CheckResult:
    """Check that every public symbol in the changed files has a docstring.

    Rules checked:
      D101 — Missing docstring in public class
      D102 — Missing docstring in public method
      D103 — Missing docstring in public function
    """
    name = "docstrings"
    if not changed_files:
        return CheckResult(name, True, "no changed files")

    violations = _run_ruff(["D101", "D102", "D103"], changed_files)
    if violations:
        return CheckResult(
            name, False,
            f"{len(violations)} public function(s)/class(es) without docstrings",
            [f"  {v}" for v in violations],
        )
    return CheckResult(name, True, "all changed public symbols have docstrings -- OK")


# ──────────────────────────────────────────────
# Output and main
# ──────────────────────────────────────────────


def _print_results(results: list[CheckResult]) -> int:
    """Print results and return exit code."""
    print("Quality Delta Check")
    print("===================\n")

    failed_count = 0
    for r in results:
        icon = "PASS" if r.passed else "FAIL"
        print(f"  {icon} {r.name}: {r.summary}")
        if not r.passed:
            failed_count += 1
            for detail in r.details:
                print(detail)
            print()

    if failed_count:
        print(f"FAILED: {failed_count} check(s) failed")
        return 1

    print("\nAll quality delta checks passed.")
    return 0


def main() -> int:
    """Entry point: parse args, run checks, report results."""
    parser = argparse.ArgumentParser(
        description="Compare code quality metrics between PR base and HEAD.",
    )
    parser.add_argument(
        "--check", nargs="+", choices=[*ALL_CHECKS, "all"], default=["all"],
        help="Which checks to run (default: all)",
    )
    args = parser.parse_args()

    checks = ALL_CHECKS if "all" in args.check else args.check

    # Verify we're in a git repo
    git_check = _run(["git", "rev-parse", "--is-inside-work-tree"])
    if git_check.returncode != 0:
        print("Error: not inside a git repository.")
        return 1

    if not any(SCAN_PATH.rglob("*.py")):
        print(f"Error: no Python files in {SCAN_PATH}. Is SCAN_PATH right?")
        return 1

    merge_base = _get_merge_base()
    if not merge_base:
        print(f"Error: no merge base with {BASE_REF}, so there is nothing to compare against.")
        print("Fetch it first. In GitHub Actions, check out with fetch-depth: 0.")
        return 1

    changed_files = _get_changed_python_files(merge_base)

    results: list[CheckResult] = []

    if "type-ignores" in checks:
        results.append(check_type_ignores())
    if "noqa" in checks:
        results.append(check_noqa(merge_base))
    if "complexity" in checks:
        results.append(check_complexity(changed_files, merge_base))
    if "annotations" in checks:
        results.append(check_annotations(changed_files))
    if "docstrings" in checks:
        results.append(check_docstrings(changed_files))

    return _print_results(results)


if __name__ == "__main__":
    sys.exit(main())
