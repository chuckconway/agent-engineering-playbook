# Project Rules

Authoritative reference for coding rules and conventions.

## Honest Opposition (Required)

**If the user's approach has a significant downside, say so — even if they seem committed.**

- State disagreements directly: "I disagree because X" — not "Great idea! One small thing..."
- Never silently simplify, drop scope, or pivot when blocked. Stop and present options.
- When confirming the user is right, explain why alternatives are worse.

## Branch Isolation (Required)

**Every task must be developed in isolation using git worktrees.**

- All development is based off the `dev` branch.
- Every worktree must be created from `dev`, and all PRs target `dev`.
- The `main` branch is for production releases only.
- One worktree per task. Naming: `../project-<type>-<short-description>`.
- Always pull latest `dev` before starting work.
- Never update an existing PR — always create a new one for follow-up changes.

## Architecture & Design

- Layered architecture: `api` → `workers` → `core`. Lower layers cannot import higher.
- Use explicit eager loading for all ORM relationships (`lazy="raise"`).
- Raise domain exceptions from core; map to HTTP in API layer.
- Use Unit of Work pattern for transaction management.
- Repositories call `flush()`, never `commit()`.

## Tracer Bullets

Build a tiny end-to-end slice first (API route → service → database), verify it works, then expand.

## Code Quality

- Functions ≤20 lines, cyclomatic complexity ≤10.
- File size target: 200-300 lines. Hard limit: 500 lines.
- Type hints on all public functions and methods.
- Docstrings on all public classes and functions.
- No magic numbers; favor named constants/enums.

## Testing

- Markers: `@pytest.mark.unit`, `@pytest.mark.integration`.
- CI runs: `pytest -m "not integration"`.
- Use Arrange/Act/Assert style. Mock external APIs, not your own code.
- Target ≥80% coverage; add regression tests for every bug fix.
- Don't test what the type system guarantees.

## CI/CD Pipeline

- All checks defined in `ci-checks.json` — single source of truth.
- Run `python scripts/ci_check_local.py` before pushing.
- Pre-commit hooks enforce formatting and linting on staged files.
- Quality delta prevents regressions on PRs (type-ignores, noqa, complexity).

## Committing Changes

Use the `/commit` skill for every commit. Follow Conventional Commits: `feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`.

## Database Migrations

Always use the expand/contract pattern for schema changes.
- Phase 1 (Expand): Add nullable columns, new tables, new indexes. Never drop/rename.
- Phase 2 (Deploy & Verify): Run new code with new schema. Monitor.
- Phase 3 (Contract): Backfill, add constraints, drop deprecated columns.

## Skills

| Skill | When to Use |
|-------|-------------|
| `/commit` | Every commit |
| `code-review` | After features, before merge |
| `brainstorming` | Before creative work |

## Compound Learning

1. **Consult**: Before starting work, search `docs/lessons-learned/` for prior knowledge.
2. **Capture**: After resolving non-trivial bugs, write a lesson-learned document.
3. **Promote**: When a lesson recurs, add a rule to this file.

## Security & Operations

- Secrets in env vars or secret stores — never commit them.
- Parameterized queries and escaped user input.
- Least-privilege access for tokens/credentials.
