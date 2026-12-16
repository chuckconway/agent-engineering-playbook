#!/usr/bin/env python3
"""Local CI check runner — runs all CI validation checks in a single pass.

Reads check definitions from ci-checks.json (the same file CI uses) and
runs them locally. Reports ALL failures at the end so you can fix everything
in one cycle instead of push-fix-push-fix.

PORTABLE VERSION: Adapt REPO_ROOT, SCAN_PATH, and UI_SRC to your project.

Usage:
    python scripts/ci_check_local.py           # run all checks
    python scripts/ci_check_local.py --api      # API checks only
    python scripts/ci_check_local.py --ui       # UI checks only
    python scripts/ci_check_local.py --fix      # auto-fix then validate
    python scripts/ci_check_local.py --no-setup # skip npm ci
    python scripts/ci_check_local.py --list     # list checks without running
    python scripts/ci_check_local.py --check "ruff" "mypy"  # specific checks
"""

import argparse
import csv
import io
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

# ──────────────────────────────────────────────
# ADAPT THESE to your project
# ──────────────────────────────────────────────
REPO_ROOT = Path(__file__).resolve().parent.parent
CONFIG_FILE = REPO_ROOT / "ci-checks.json"
SRC_DIR = REPO_ROOT / "src"                         # Python source root
UI_SRC = REPO_ROOT / "src" / "app" / "ui" / "src"   # UI source root (adjust path)

# ──────────────────────────────────────────────
# Color output
# ──────────────────────────────────────────────
NO_COLOR = os.environ.get("NO_COLOR") or not sys.stdout.isatty()


def _green(text: str) -> str:
    return text if NO_COLOR else f"\033[32m{text}\033[0m"


def _red(text: str) -> str:
    return text if NO_COLOR else f"\033[31m{text}\033[0m"


def _bold(text: str) -> str:
    return text if NO_COLOR else f"\033[1m{text}\033[0m"


def _dim(text: str) -> str:
    return text if NO_COLOR else f"\033[2m{text}\033[0m"


# ──────────────────────────────────────────────
# Config loading
# ──────────────────────────────────────────────


def load_config() -> dict:
    """Load ci-checks.json from the repo root."""
    if not CONFIG_FILE.exists():
        print(f"ERROR: {CONFIG_FILE} not found")
        sys.exit(2)
    return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))


# ──────────────────────────────────────────────
# Builtin checks (cross-platform Python implementations)
#
# These are checks that don't map to a single CLI command.
# Add new builtins here and register them in BUILTIN_CHECKS.
# ──────────────────────────────────────────────


def run_type_ignore_ratchet() -> tuple[bool, str]:
    """Count `# type: ignore` comments and compare against threshold.

    The threshold file (.type-ignore-threshold) contains a single integer.
    If the current count exceeds it, the check fails. The threshold can
    only go down — raising it requires explicit team discussion.
    """
    threshold_file = REPO_ROOT / ".type-ignore-threshold"
    if not threshold_file.exists():
        return False, "ERROR: .type-ignore-threshold file not found"

    threshold = int(threshold_file.read_text(encoding="utf-8").strip())

    files = list(SRC_DIR.rglob("*.py"))
    if not files:
        return False, f"ERROR: no Python files in {SRC_DIR}. Is SRC_DIR right?"

    count = 0
    for path in files:
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
            count += text.count("# type: ignore")
        except OSError:
            continue

    if count > threshold:
        return False, (
            f"type: ignore count increased from {threshold} to {count}\n"
            f"Reduce type: ignore usage or update .type-ignore-threshold"
        )
    return True, f"type: ignore count: {count} (threshold: {threshold})"


def run_ui_code_health() -> tuple[bool, str]:
    """Check UI file sizes (SLOC) and code duplication.

    Uses `npx cloc` for line counting and `npx jscpd` for duplication.
    Thresholds are configurable via SLOC_MAX and DUPLICATION_MAX_PCT env vars.
    """
    sloc_max = int(os.environ.get("SLOC_MAX", "500"))
    dup_max_pct = float(os.environ.get("DUPLICATION_MAX_PCT", "3"))
    output_lines: list[str] = []
    failed = False

    if not any(UI_SRC.rglob("*.ts*")):
        return False, f"ERROR: no TypeScript files in {UI_SRC}. Is UI_SRC right?"

    # --- Check 1: File SLOC via cloc ---
    output_lines.append(f"--- File SLOC (max: {sloc_max}) ---")

    cloc_result = subprocess.run(
        [
            "npx", "cloc", str(UI_SRC),
            "--by-file", "--csv",
            "--include-ext=ts,tsx",
            "--quiet",
        ],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
        shell=_is_windows(),
    )

    if cloc_result.returncode != 0 or not cloc_result.stdout.strip():
        return False, f"ERROR: cloc failed\n{cloc_result.stderr.strip()}"

    sloc_violations: list[str] = []
    if cloc_result.stdout.strip():
        reader = csv.reader(io.StringIO(cloc_result.stdout))
        for row in reader:
            if len(row) < 5 or row[0] == "language":
                continue
            filename = row[1]
            if not filename:
                continue
            # Skip test and declaration files
            if any(
                filename.endswith(ext)
                for ext in (".test.ts", ".test.tsx", ".spec.ts", ".spec.tsx", ".d.ts")
            ):
                continue
            try:
                blank = int(row[2])
                code = int(row[4])
                sloc = blank + code
            except (ValueError, IndexError):
                continue
            if sloc > sloc_max:
                sloc_violations.append(f"  {filename}: {sloc} SLOC (max {sloc_max})")

    if sloc_violations:
        output_lines.append("  FAIL File SLOC:")
        output_lines.extend(sloc_violations)
        failed = True
    else:
        output_lines.append("  PASS File SLOC")

    # --- Check 2: Code Duplication via jscpd ---
    output_lines.append("")
    output_lines.append(f"--- Code Duplication (max: {dup_max_pct}%) ---")

    report_dir = tempfile.mkdtemp(prefix="jscpd-ui-")
    subprocess.run(
        [
            "npx", "jscpd", str(UI_SRC),
            "--reporters", "json",
            "--output", report_dir,
            "--format", "typescript,typescriptreact",
            "--ignore", "**/node_modules/**,**/__tests__/**,**/*.test.*,**/*.spec.*,**/dist/**,**/build/**",
            "--min-lines", "10",
            "--min-tokens", "50",
        ],
        capture_output=True,
        text=True,
        cwd=str(REPO_ROOT),
        shell=_is_windows(),
    )

    report_file = Path(report_dir) / "jscpd-report.json"
    if not report_file.exists():
        output_lines.append("  FAIL Code Duplication: could not generate jscpd report")
        failed = True
    else:
        data = json.loads(report_file.read_text(encoding="utf-8"))
        stats = data.get("statistics", {}).get("total", {})
        pct = stats.get("percentage", 0)
        dup_lines = stats.get("duplicatedLines", 0)
        total_lines = stats.get("lines", 0)

        if pct > dup_max_pct:
            output_lines.append(
                f"  FAIL Code Duplication:\n"
                f"    {pct:.2f}% duplicated (max {dup_max_pct}%) "
                f"({dup_lines}/{total_lines} lines)"
            )
            failed = True
        else:
            output_lines.append(
                f"  PASS Code Duplication ({pct:.2f}% of {total_lines} lines)"
            )

    return not failed, "\n".join(output_lines)


# Register builtin checks here. The key must match the "type" field
# in ci-checks.json (e.g., "builtin:type-ignore-ratchet").
BUILTIN_CHECKS = {
    "builtin:type-ignore-ratchet": run_type_ignore_ratchet,
    "builtin:ui-code-health": run_ui_code_health,
}


# ──────────────────────────────────────────────
# Command execution
# ──────────────────────────────────────────────


def _is_windows() -> bool:
    return sys.platform == "win32"


def run_command(cmd: str, cwd: str | None = None) -> tuple[bool, str]:
    """Run a shell command and return (success, output)."""
    work_dir = cwd or str(REPO_ROOT)
    result = subprocess.run(
        cmd,
        shell=True,
        capture_output=True,
        text=True,
        cwd=work_dir,
    )
    output = result.stdout
    if result.stderr:
        output = output + "\n" + result.stderr if output else result.stderr
    return result.returncode == 0, output.strip()


def run_check(check: dict, group_cwd: str | None) -> tuple[bool, str]:
    """Run a single check and return (success, output)."""
    check_type = check.get("type")
    if check_type and check_type in BUILTIN_CHECKS:
        return BUILTIN_CHECKS[check_type]()

    cmd = check.get("cmd")
    if not cmd:
        return False, f"No command defined for check: {check['name']}"

    cwd = check.get("cwd") or group_cwd
    if cwd:
        cwd = str(REPO_ROOT / cwd)

    return run_command(cmd, cwd)


def run_fix(check: dict, group_cwd: str | None) -> tuple[bool, str]:
    """Run the fix command for a check if available."""
    fix_cmd = check.get("fixCmd")
    if not fix_cmd:
        return True, ""

    cwd = check.get("cwd") or group_cwd
    if cwd:
        cwd = str(REPO_ROOT / cwd)

    return run_command(fix_cmd, cwd)


def run_setup(group: dict) -> tuple[bool, str]:
    """Run the setup command for a group if defined."""
    setup_cmd = group.get("setup")
    if not setup_cmd:
        return True, ""

    cwd = group.get("cwd")
    if cwd:
        cwd = str(REPO_ROOT / cwd)

    return run_command(setup_cmd, cwd)


# ──────────────────────────────────────────────
# Main
# ──────────────────────────────────────────────


def matches_filter(check_name: str, filters: list[str] | None) -> bool:
    """Check if a check name matches any of the filter substrings."""
    if not filters:
        return True
    name_lower = check_name.lower()
    return any(f.lower() in name_lower for f in filters)


def list_checks(config: dict, groups: list[str]) -> None:
    """Print all available checks without running them."""
    for group_name in groups:
        group = config["groups"].get(group_name, {})
        checks = group.get("checks", [])
        print(f"\n{_bold(group_name.upper())} ({len(checks)} checks):")
        for check in checks:
            fix_marker = " [fixable]" if check.get("fixCmd") else ""
            builtin_marker = f" ({check['type']})" if check.get("type") else ""
            print(f"  - {check['name']}{fix_marker}{builtin_marker}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run CI validation checks locally. "
        "Reads check definitions from ci-checks.json."
    )
    parser.add_argument("--api", action="store_true", help="Run API checks only")
    parser.add_argument("--ui", action="store_true", help="Run UI checks only")
    parser.add_argument(
        "--fix", action="store_true",
        help="Run auto-fix commands before validation",
    )
    parser.add_argument(
        "--check", nargs="+", metavar="NAME",
        help="Run only checks whose name contains NAME (case-insensitive)",
    )
    parser.add_argument(
        "--no-setup", action="store_true",
        help="Skip group setup commands (e.g., npm ci)",
    )
    parser.add_argument(
        "--no-color", action="store_true",
        help="Disable colored output",
    )
    parser.add_argument(
        "--list", action="store_true",
        help="List all available checks without running them",
    )
    args = parser.parse_args()

    if args.no_color:
        global NO_COLOR
        NO_COLOR = True

    config = load_config()

    # Determine which groups to run
    if args.api and not args.ui:
        groups = ["api"]
    elif args.ui and not args.api:
        groups = ["ui"]
    else:
        groups = list(config["groups"].keys())

    if args.list:
        list_checks(config, groups)
        return 0

    print(_bold("=== Local CI Checks ==="))
    print()

    results: list[tuple[str, bool, str]] = []
    failed_outputs: list[tuple[str, str]] = []

    for group_name in groups:
        group = config["groups"].get(group_name, {})
        checks = group.get("checks", [])
        group_cwd = group.get("cwd")

        # Filter checks
        filtered = [c for c in checks if matches_filter(c["name"], args.check)]
        if not filtered:
            continue

        print(_bold(f"--- {group_name.upper()} ---"))

        # Run setup if needed
        if not args.no_setup and group.get("setup"):
            print(f"  Running setup: {group['setup']} ...", end="", flush=True)
            ok, output = run_setup(group)
            if ok:
                print(_green(" done"))
            else:
                print(_red(" FAILED"))
                print(output)
                print(f"\nSetup failed for {group_name}. Skipping group.")
                print(
                    "Use --no-setup to skip setup if dependencies are already installed."
                )
                for check in filtered:
                    results.append((check["name"], False, "Skipped (setup failed)"))
                continue

        # Run fixes if requested
        if args.fix:
            fixable = [c for c in filtered if c.get("fixCmd")]
            if fixable:
                print()
                print(_dim("  Auto-fixing:"))
                for check in fixable:
                    print(f"    {check['name']} ...", end="", flush=True)
                    ok, output = run_fix(check, group_cwd)
                    if ok:
                        print(_green(" done"))
                    else:
                        print(_red(" failed"))
                        if output:
                            for line in output.split("\n")[:5]:
                                print(f"      {line}")
                print()

        # Run validation checks
        for check in filtered:
            print(f"  {check['name']} ...", end="", flush=True)
            ok, output = run_check(check, group_cwd)
            results.append((check["name"], ok, output))
            if ok:
                print(_green(" PASS"))
            else:
                print(_red(" FAIL"))
                failed_outputs.append((check["name"], output))

        print()

    # --- Summary ---
    print(_bold("=== Results ==="))
    print()

    total = len(results)
    if total == 0:
        print(_red("No checks ran. Is the --check name right?"))
        return 1
    passed = sum(1 for _, ok, _ in results if ok)
    failed = total - passed

    for name, ok, _ in results:
        status = _green("PASS") if ok else _red("FAIL")
        print(f"  {status}  {name}")

    print()
    if failed == 0:
        print(_green(f"All {total} checks passed."))
    else:
        print(_red(f"{failed} of {total} checks failed."))

    # Print failure details
    if failed_outputs:
        print()
        for name, output in failed_outputs:
            print(_bold(f"--- {name} output ---"))
            # Limit output to avoid flooding the terminal
            lines = output.split("\n")
            if len(lines) > 80:
                for line in lines[:60]:
                    print(f"  {line}")
                print(f"  ... ({len(lines) - 60} more lines)")
            else:
                for line in lines:
                    print(f"  {line}")
            print()

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
