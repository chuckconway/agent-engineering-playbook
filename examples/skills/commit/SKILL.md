---
name: commit
description: "Commit and push changes, create a PR to dev, and clean up the worktree."
compatibility: "Requires git, uv (or pip), npm, gh CLI"
metadata:
  version: "1.0"
---

# Commit, PR, and Cleanup Skill

Commit staged changes, push to the remote, create a pull request to `dev`, and clean up the worktree. Pre-commit hooks automatically run formatting, linting, and type checking when you commit.

## Usage

```
/commit [message]
```

If no message is provided, generate one based on the changes.

## What Happens Automatically

When you run `git commit`, prek pre-commit hooks automatically:
1. Format Python code with `ruff format`
2. Lint Python code with `ruff check --fix`
3. Type check staged Python files with `mypy`
4. Lint/format UI files with ESLint and Prettier (if UI files are staged)

If any check fails, the commit is blocked until you fix the issues.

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

### Step 4: Stage All Changes

```bash
git add -A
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

Pre-commit hooks will run automatically. If they fail, fix the issues and try again.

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

### Step 11: Clean Up Worktree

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

If pre-commit hooks fail:
- **ruff format/check**: Fix the reported Python issues
- **mypy**: Fix type errors in the staged files
- **ESLint/Prettier**: Fix UI issues

If `gh pr create` fails:
- **Not logged in**: Run `gh auth login`
- **No upstream**: Push first (`git push origin HEAD`)
- **PR already exists**: Check with `gh pr list --head <branch-name>`
