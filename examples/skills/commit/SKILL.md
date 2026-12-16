---
name: commit
description: "Commit and push changes, create a PR to dev, and clean up the worktree."
compatibility: "Requires git, uv (or pip), npm, gh CLI"
metadata:
  version: "1.0"
---

# Commit, PR, and Cleanup Skill

Commit staged changes, push to the remote, create a pull request to `dev`, and clean up the worktree.

## Usage

```
/commit [message]
```

If no message is provided, generate one based on the changes.

## How This Skill Works

All quality gates run via `ci_check_local.py` — the same script that runs in remote CI. Running it locally with `--fix` auto-fixes formatting/linting and validates everything else (types, tests, code health, migrations) before the commit leaves your machine. No pre-commit hooks are used — the single-script approach keeps local and remote CI in perfect sync.

## Instructions

Follow these steps in order.

### Step 1: Verify Worktree

Confirm you are working in an isolated worktree (not the main repo):

```bash
git worktree list
pwd
```

If you are in the main repo, stop — you should have created a worktree first.

### Step 2: Check Status

```bash
git status
git diff --stat
```

Review what files have changed.

### Step 3: Run Full CI Checks Locally

Run all CI checks with auto-fix before staging. This catches lint, type, test, and migration issues before they hit remote CI:

```bash
uv run python scripts/ci_check_local.py --fix
```

If checks fail after auto-fix, manually fix the remaining issues and re-run until all checks pass. **Do not proceed until all checks pass.**

### Step 4: Stage Your Changes

Stage the files you changed by name, then check what you're about to commit for secrets and leftovers:

```bash
git add path/to/file
git diff --cached
```

### Step 5: Generate Commit Message

If no message was provided, analyze the changes and create one:
- Use conventional commits: `feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`
- Keep the first line under 72 characters
- Add body if changes are complex

### Step 6: Commit

```bash
git commit -m "type: description"
```

### Step 7: Push

```bash
git push origin HEAD
```

### Step 8: Create Pull Request

Create a PR targeting the `dev` branch:

```bash
gh pr create --base dev --title "type: description" --body "$(cat <<'EOF'
## Summary
- Brief description of the changes

## Test plan
- [ ] All CI checks pass locally
- [ ] Tests pass
- [ ] Linting clean
EOF
)"
```

### Step 9: Verify No Merge Conflicts

```bash
gh pr view --json mergeable,mergeStateStatus
```

If conflicts exist, merge latest `dev`, resolve them, and push.

### Step 10: Wait for CI

```bash
gh pr checks --watch --fail-fast
```

If any check fails, fix, commit, push, and wait again.

### Step 11: Clean Up Worktree (After the Merge)

Only once the PR is merged:

```bash
WORKTREE_PATH=$(pwd)
cd /path/to/main/repo
git worktree remove "$WORKTREE_PATH"
```

## Commit Message Guidelines

- Use conventional commits: `feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`
- Keep the first line under 72 characters
- Add body if changes are complex

## Troubleshooting

If `ci_check_local.py` fails repeatedly on the same check:
- Run the specific check in isolation: `uv run python scripts/ci_check_local.py --check "Check Name"`
- Check if the issue is pre-existing by running the check on a clean copy of `dev`:
  ```bash
  git fetch origin dev
  git worktree add --detach ../project-check-dev origin/dev
  (cd ../project-check-dev && uv run python scripts/ci_check_local.py --check "Check Name")
  git worktree remove --force ../project-check-dev
  ```
  Don't use `git stash` for this. All worktrees share one stash, so another agent can pop your changes.

Common fixes:
- **Ruff format/check**: The `--fix` flag handles most issues. For remaining errors, fix them manually.
- **Mypy**: Fix type errors in the reported files.
- **ESLint/TypeScript**: Fix issues in the UI directory.
- **Code health**: Decompose files that exceed size limits.
- **Vitest/Pytest**: Fix failing tests — do not skip them.

If `gh pr create` fails:
- **Not logged in**: Run `gh auth login`
- **No upstream**: Push first (`git push origin HEAD`)
- **PR already exists**: Check with `gh pr list --head <branch-name>`
