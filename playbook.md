# Engineering Process Playbook

**How to replicate our development process in a new project.**

This playbook documents every process, tool, and convention that makes our engineering workflow successful. It's written for a junior engineer setting up a new project on the same tech stack (Python/FastAPI backend, React/TypeScript frontend, PostgreSQL, Redis). You don't need to implement everything on day one — see the [Adoption Roadmap](#14-adoption-roadmap) at the end for a phased approach.

**Companion files:** The [examples/](examples/) directory contains copy-pasteable scripts, configuration files, skill definitions, and document templates. See [examples/README.md](examples/README.md) for a quick-start guide and a list of what needs adaptation for your project.

---

## Table of Contents

1. [Philosophy & Principles](#1-philosophy--principles)
2. [Agent.md as Project Constitution](#2-agentmd-as-project-constitution)
3. [Agent Tooling Setup](#3-agent-tooling-setup)
4. [Skills System](#4-skills-system)
5. [Branching & Worktree Workflow](#5-branching--worktree-workflow)
6. [Code Quality Gates](#6-code-quality-gates)
7. [Code Health Metrics & Quality Ratchet](#7-code-health-metrics--quality-ratchet)
8. [CI/CD Pipeline](#8-cicd-pipeline)
9. [Architecture Patterns](#9-architecture-patterns)
10. [Testing Strategy](#10-testing-strategy)
11. [Documentation Infrastructure](#11-documentation-infrastructure)
12. [Infrastructure & DevOps](#12-infrastructure--devops)
13. [Building LLM Agents](#13-building-llm-agents)
14. [Adoption Roadmap](#14-adoption-roadmap)

---

## 1. Philosophy & Principles

Before any tooling or configuration, understand the principles that drive every decision in this process. The tools enforce these principles — if you skip the principles and just copy the tools, you'll fight them constantly.

### 1.1 The Quality Ratchet

**Core idea: quality metrics can only improve, never regress.**

Every PR is compared against the merge base. If your PR adds a `# type: ignore` comment, the check fails — even if you're well below the project ceiling. If your PR introduces a function without type annotations, it fails. The ratchet only turns one direction.

This sounds strict, but it's the single most effective tool for preventing technical debt accumulation. Without it, "just this once" becomes "always." With it, every PR leaves the codebase slightly better than it found it.

**How it works in practice:**
- A `.type-ignore-threshold` file contains a hard ceiling (e.g., `142`). You can lower it. You cannot raise it without team discussion.
- A `NOQA_CEILING` constant caps `# noqa` lint suppressions (e.g., `350`). Same rule.
- PR checks compare the current branch against `origin/dev` — if you added suppressions, annotations, or complexity, the check fails.
- Complexity violations (C901) are tracked per-file on changed files only — you won't fail because of code you didn't touch.

**Why it works:** It shifts the conversation from "should we fix this?" to "we have to fix this." Junior engineers don't need to make judgment calls about whether a lint suppression is acceptable — the tooling makes the call for them.

### 1.2 Local CI = Remote CI

**Core idea: the exact same checks run locally before commit and remotely in CI. No surprises.**

This is one of the most impactful decisions in the entire process. Here's the tradeoff: committing takes 30-60 seconds longer because all checks run locally first. But the alternative — push, wait 5 minutes for CI, discover a lint error, fix it, push again, wait another 5 minutes — wastes far more time and creates noisy commit histories full of "fix lint" commits.

**How it works:**
- A single `ci-checks.json` file defines every check — name, command, optional fix command, which group (API or UI).
- A Python script (`ci_check_local.py`) reads that file and runs every check locally. The agent invokes this before every commit.
- The CI workflow reads the same file and runs the same checks remotely.

**The two tiers of quality gates:**

```
Tier 1: Local CI (full project, before commit, ~30-60 seconds)
  └── ci_check_local.py --fix
  └── Auto-fixes formatting and linting, then validates:
      types, code health, dead code, unused deps, migration heads, tests

Tier 2: Remote CI (full project, after push, ~3-5 minutes)
  └── Same ci-checks.json, same commands
  └── Plus: quality delta (PR only), Docker build, deployment
```

If something fails at Tier 1, the agent fixes it before committing — it's auto-fixed in most cases. Tier 2 should almost never fail because Tier 1 caught everything. When Tier 2 does fail, it's usually a test that depends on the CI environment (database, Redis) or a merge conflict.

**Why not pre-commit hooks too?** Pre-commit hooks only see staged files, which means full-project checks (mypy across the whole codebase, code health, test suites) require a separate run anyway. Having one script that does everything — the same script CI runs — means "local passes" and "remote passes" can never disagree. It also eliminates a class of frustrating bugs where the hook config drifts from the CI config.

### 1.3 Compound Learning

**Core idea: every hard-won debugging insight gets captured and fed back into future work.**

When you spend 2 hours tracking down a bug and discover that SAQ's default timeout is 10 seconds, that knowledge has enormous value — but only if it's written down where the next person (or the next agent session) can find it.

**The loop:**
1. **Consult** — Before starting work, search `docs/lessons-learned/` for relevant prior knowledge.
2. **Capture** — After resolving a non-trivial bug, write a lesson-learned document.
3. **Promote** — When a lesson has been violated more than once, elevate it to a rule in `Agent.md`.

This creates a compounding effect: the codebase gets smarter over time. A lesson captured today prevents the same mistake tomorrow, next month, and next year.

### 1.4 Honest Opposition

**Core idea: if an approach has a significant downside, say so — even when the user seems committed.**

This applies to both human-to-human code review and agent-assisted development. Agreeing because it's easier is a failure mode. When working with AI agents (Claude Code, Copilot, etc.), configure them to:

- State disagreements directly: "I disagree because X" — not "Great idea! One small thing..."
- Never silently simplify, drop scope, or pivot when blocked. Say what blocked you and what you're doing instead.
- When confirming the user is right, explain why alternatives are worse.

### 1.5 Tracer Bullets

**Core idea: build a tiny end-to-end slice first, then expand.**

When building a new feature, don't complete the database layer, then the service layer, then the API layer. Instead, wire a thin slice through all layers (API route → service → database), verify it works, then expand each layer. This catches architectural problems early when they're cheap to fix.

### 1.6 Prove It Works

**Core idea: a check only tells you something if it can fail, and passing checks don't mean the app runs.**

We learned this from our own [blueprint](https://github.com/chuckconway/ai-agent-blueprint), a starter project built with this playbook. It had the architecture, the docs, and the quality scripts, and it had never run end to end. The Docker image didn't build, login read a field the API didn't send, and the agent's tools never reached the model.

**The rules that came out of it:**

- **Run the whole app in CI.** A smoke test builds the real image, starts everything, logs in, and uses the main feature. Stand in for paid outside services, and nothing else. See [Section 10.6](#106-the-smoke-test).
- **Make every check fail once.** When you add a check, plant the problem it should catch and watch it fail. Do the same with a regression test: take the fix out and run it.
- **Finding nothing to check is a failure.** Ours passed when a path was wrong or a tool wasn't installed. "0 problems in 0 files" must not be green.
- **Don't trust names.** A setting called `requires_approval` looked like a safety feature, and nothing enforced it. Search for what uses a setting before you rely on it.
- **Try the real thing before you call it done.** Our stand-in for the AI model passed every test. The first real model showed a serious bug within minutes ([Section 13.4](#134-conversation-history)).

---

## 2. Agent.md as Project Constitution

`Agent.md` is the single most important file in the entire process. It's a project-level instruction file that AI agents (Claude Code) read at the start of every session. Think of it as the project's constitution — it defines the rules, conventions, and architectural decisions that every contributor (human or AI) must follow.

**Claude Code reads this file only if it's named `CLAUDE.md`.** This playbook says `Agent.md` because other tools use other names. Use the one your tool looks for.

### 2.1 Why It Matters

Without `Agent.md`, every agent session starts from zero. The agent doesn't know your branching strategy, your testing conventions, your exception hierarchy, or your file size limits. It will make reasonable guesses — but "reasonable" varies wildly, and you'll spend time correcting the same mistakes over and over.

With `Agent.md`, every session starts with full context. The agent knows to use worktrees, knows to run `ci_check_local.py` before committing, knows that `lazy="raise"` is required on all SQLAlchemy relationships, and knows that functions should be under 20 lines.

### 2.2 What Goes In It

`Agent.md` should contain **rules and conventions that aren't obvious from the code itself**. It should NOT contain documentation that duplicates the code or that changes frequently.

**Include:**
- Branching strategy and merge workflow
- Architecture constraints (layered imports, loading strategy, repository pattern)
- Code style rules that go beyond what linters enforce (file size limits, function length, naming conventions)
- Testing conventions (markers, fixtures, what to mock)
- CI/CD pipeline description
- Database migration strategy
- Exception handling patterns
- Commit message format
- Skills and tooling configuration
- Security and operations rules

**Do NOT include:**
- API endpoint documentation (that changes too frequently)
- Database schema details (read the models instead)
- Step-by-step tutorials for specific features
- Anything that `git log` or `git blame` can answer

### 2.3 Starter Template

Here's a starter `Agent.md` you can adapt for a new project. This covers the essential sections — add more as your project grows:

```markdown
# Project Rules

Authoritative reference for coding rules and conventions.

## Honest Opposition (Required)

**If the user's approach has a significant downside, say so — even if they seem committed.**

- State disagreements directly.
- Never silently simplify, drop scope, or pivot when blocked. Say so.
- When you have a recommendation, say it and proceed. Ask first only before something destructive or hard to undo.
- When confirming the user is right, explain why alternatives are worse.

## Branch Isolation (Required)

**Every task must be developed in isolation using git worktrees.**

- All development is based off the `dev` branch.
- Every worktree must be created from `dev`, and all PRs target `dev`.
- The `main` branch is for production releases only.
- One worktree per task. Naming: `../project-<type>-<short-description>`.
- Always pull latest `dev` before starting work.

## Architecture & Design

- [Reference your ARCHITECTURE.md here]
- Layered architecture: `api` → `workers` → `core`. Lower layers cannot import higher.
- Use explicit eager loading for all ORM relationships (never lazy load).
- Raise domain exceptions from core; map to HTTP in API layer.
- Use Unit of Work pattern for transaction management.

## Code Quality

- Functions ≤20 lines, cyclomatic complexity ≤10.
- File size target: 200-300 lines. Hard limit: 500 lines.
- Type hints on all public functions and methods.
- Docstrings on all public classes and functions.

## Testing

- Markers: @pytest.mark.unit, @pytest.mark.integration.
- Unit tests run with the other checks. Integration tests run in the smoke test.
- Use Arrange/Act/Assert style. Mock external APIs, not your own code.
- Target ≥80% coverage; add regression tests for every bug fix.

## CI/CD Pipeline

- All checks defined in `ci-checks.json`.
- The agent runs `python scripts/ci_check_local.py --fix` before every commit.
- The same script runs in remote CI — "local passes" means "CI will pass."

## Committing Changes

Follow Conventional Commits: `feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`.

## Database Migrations

Always use the expand/contract pattern for schema changes.
- Phase 1 (Expand): Add nullable columns, new tables, new indexes.
- Phase 2 (Deploy & Verify): Run new code with new schema.
- Phase 3 (Contract): Backfill, add constraints, drop deprecated columns.
```

### 2.4 Maintaining Agent.md

`Agent.md` is a living document. Update it when:
- You discover a convention that isn't documented and causes mistakes
- A lesson-learned gets promoted to a rule (see [Documentation Infrastructure](#11-documentation-infrastructure))
- You adopt a new tool or workflow
- A section becomes outdated

**Keep it short: about 250 lines.** It loads into every session, so each line costs tokens and competes for attention. We cut ours from 511 lines to 232, mostly general advice that a current model follows anyway. Keep what's specific to your project, and move details into linked documents (e.g., `ARCHITECTURE.md`, `docs/SYSTEM_OVERVIEW.md`).

**Keep it true.** The agent believes this file. Ours described classes, modules, and helpers that didn't exist, and an agent told to use them will invent them or waste time looking. When a PR changes something the file describes, change the file in the same PR. Now and then, check every path and name in it against the code. A short script can do most of that, and it found 11 wrong ones in our docs.

---

## 3. Agent Tooling Setup

This section covers the tools that make agent-assisted development effective: Serena for semantic code navigation, Claude Code configuration, and the memory system. (Quality gates are handled by `ci_check_local.py` — see [Section 6](#6-code-quality-gates) — not by pre-commit hooks.)

### 3.1 Serena (MCP Server for Semantic Code Navigation)

Serena is a Model Context Protocol (MCP) server that gives Claude Code semantic understanding of your codebase — not just text search, but actual symbol resolution, reference finding, and refactoring.

**What it provides:**
- `find_symbol` — Find a class, function, or variable by name
- `get_symbols_overview` — List all symbols in a file
- `find_referencing_symbols` — Find all code that references a symbol
- `replace_symbol_body` — Refactor a function's implementation
- `rename_symbol` — Rename across the entire codebase
- `insert_before_symbol` / `insert_after_symbol` — Add code relative to existing symbols

**Why it matters:** Without Serena, the agent relies on grep and glob patterns to find code. With Serena, it understands code structure — it knows that `UserService.create` is a method on a class, not just a string that appears in files.

#### Setup

1. **Install Serena:**
   ```bash
   # Serena runs via uvx (no global install needed)
   uvx --from git+https://github.com/oraios/serena serena --version
   ```

2. **Configure MCP in your project:**

   Create `.mcp.json` in your project root:
   ```json
   {
     "mcpServers": {
       "serena": {
         "command": "uvx",
         "args": [
           "--from", "git+https://github.com/oraios/serena",
           "serena", "start-mcp-server",
           "--context", "claude-code",
           "--project", "/absolute/path/to/your/project",
           "--open-web-dashboard", "False"
         ]
       }
     }
   }
   ```

3. **Project configuration:**

   On first run, Serena auto-generates `.serena/project.yml`:
   ```yaml
   project_name: "your-project"
   languages:
     - python
   encoding: utf-8
   ignore_all_files_in_gitignore: true
   read_only: false
   ```

4. **Worktree activation:**

   When you create a git worktree (see [Section 5](#5-branching--worktree-workflow)), Serena must be pointed at the new directory:
   ```
   # After creating worktree:
   activate_project("/absolute/path/to/worktree")
   ```
   For faster indexing on first activation, copy the cache:
   ```bash
   cp -r .serena/cache ../your-worktree/.serena/cache
   ```

#### Serena Memories

Serena has its own memory system (separate from Claude Code's). It stores architectural analysis in `.serena/memories/`. These memories help Serena understand system-level context — things like "the email system uses a pub/sub pattern" or "the chat system has a unified WebSocket connection."

You don't need to manage these manually — Serena creates them as it analyzes your codebase. But be aware they exist, and add `.serena/memories/` to your `.gitignore` if you don't want them committed.

### 3.2 Claude Code Configuration

Claude Code reads project-level settings from `.claude/settings.local.json`. This file controls permissions — what tools and commands the agent is allowed to run without asking.

#### Setup

Create `.claude/settings.local.json`:

```json
{
  "permissions": {
    "allow": [
      "mcp__serena__think_about_task_adherence",
      "Bash(git worktree add:*)"
    ]
  }
}
```

**What to allow:**
- Serena tools that are safe and frequently used
- Git worktree creation (required for the branching workflow)

**What NOT to allow (let the agent ask):**
- Destructive git operations (`git push --force`, `git reset --hard`)
- File deletion
- Direct database access
- Deployment commands

#### Custom Commands

You can define custom slash commands in `.claude/commands/`. For example, our `/commit` command lives at `.claude/commands/commit.md` and defines the full commit workflow with tool permissions.

```
.claude/
├── settings.local.json    # Project-level permissions
└── commands/
    └── commit.md          # /commit slash command definition
```

### 3.3 Memory Systems

There are **two separate memory systems** in play, serving different purposes:

#### Claude Code Memory (Cross-Session)

Claude Code has a persistent memory system stored in `~/.claude/projects/<project-path>/memory/`. These memories persist across conversation sessions and help the agent remember:

- **User memories** — Who you are, your role, your expertise level
- **Feedback memories** — Corrections and confirmations from past sessions ("always use worktrees, even for docs")
- **Project memories** — Current initiatives, decisions, status ("Gitea CI migration in progress")
- **Reference memories** — Where to find external resources ("bugs tracked in Linear project INGEST")

**Structure:**
```
memory/
├── MEMORY.md                          # Index file (always loaded)
├── user_background.md                 # "Senior engineer, 20+ years"
├── feedback_always_worktree.md        # "Even docs changes need a worktree"
├── project_gitea_ci_migration.md      # "Moving from GitHub Actions to Gitea"
└── reference_ui_only_pr_no_ci.md      # "UI PRs don't trigger API CI"
```

Each memory file has frontmatter:
```markdown
---
name: feedback_always_worktree
description: Writing directly to main worktree violates branch isolation
type: feedback
---

Always use a worktree, even for documentation changes.

**Why:** Branch isolation rules apply universally. Writing directly to the
main worktree risks merge conflicts when multiple agents work concurrently.

**How to apply:** Before ANY file modification, create a worktree first.
```

`MEMORY.md` is an index — one line per memory, under 150 characters:
```markdown
- [Always use a worktree](feedback_always_worktree.md) — Even docs need a worktree
```

#### Serena Memory (Architectural)

Serena stores its own memories in `.serena/memories/`. These are architectural analysis notes that help Serena understand system-level patterns. You don't manage these directly — Serena creates and updates them automatically.

**Key difference:** Claude Code memory is about *process and people*. Serena memory is about *code structure and architecture*.

---

## 4. Skills System

Skills are reusable, documented workflows that agents can activate on demand. Think of them as specialized instruction sets — when someone says `/commit`, the agent loads the commit skill and follows its step-by-step process.

### 4.1 Why Skills

Without skills, you'd write the same instructions in `Agent.md` for every workflow: "when committing, first run CI checks, then stage files, then commit with conventional format, then push, then create a PR..." That makes `Agent.md` enormous and hard to maintain.

Skills solve this with **progressive disclosure**:
1. **Discovery** — At startup, the agent loads only the skill name and description (one line each)
2. **Activation** — When a task matches, the full skill instructions load
3. **Execution** — The agent follows the instructions, loading reference files and scripts as needed

This keeps the agent fast (small initial context) while giving it access to detailed procedures on demand.

### 4.2 Skill Directory Structure

Every skill follows this structure:

```
skills/
├── README.md                     # Overview of all skills
├── commit/
│   └── SKILL.md                  # Commit workflow instructions
├── brainstorming/
│   └── SKILL.md                  # Brainstorming process
├── code-review/
│   ├── SKILL.md                  # Review orchestration
│   ├── findings-schema.md        # JSON schema for findings
│   └── personas/
│       ├── correctness.md        # Logic/edge case reviewer
│       ├── testing.md            # Test coverage reviewer
│       ├── project-standards.md  # Convention compliance reviewer
│       ├── security.md           # Security reviewer (conditional)
│       └── adversarial.md        # Failure scenario reviewer (conditional)
├── local-development/
│   ├── SKILL.md                  # Local dev setup
│   ├── scripts/
│   │   └── setup-env.sh          # Environment setup helper
│   └── references/
│       └── troubleshooting.md    # Common issues
├── database-operations/
│   ├── SKILL.md                  # DB connection and queries
│   ├── scripts/
│   │   └── db-connect.sh         # Connection helper
│   └── references/
│       └── troubleshooting.md
└── kubernetes-deployment/
    ├── SKILL.md                  # Deployment process
    ├── scripts/
    │   └── check-status.sh       # Pod status helper
    └── references/
        ├── troubleshooting.md
        └── public-access.md
```

### 4.3 SKILL.md Format

Every skill needs a `SKILL.md` with YAML frontmatter:

```markdown
---
name: commit
description: "Commit and push changes, create a PR to dev, and clean up the worktree."
compatibility: "Requires git, uv, npm, gh CLI"
metadata:
  author: your-name
  version: "1.0"
---

# Commit Skill

## When to use this skill

Use this skill for every commit. Invoke with `/commit` or `/commit fix: your message`.

## Steps

### Step 1: Validate worktree

Verify you're in an isolated worktree, not the main repository.

### Step 2: Run CI checks

Run `uv run python scripts/ci_check_local.py --fix` to auto-fix and validate.

### Step 3: Stage and commit

[detailed instructions...]

## Troubleshooting

For common issues, see [references/troubleshooting.md](references/troubleshooting.md).
```

**Frontmatter fields:**

| Field | Required | Description |
|-------|----------|-------------|
| `name` | Yes | 1-64 chars, lowercase + hyphens, matches folder name |
| `description` | Yes | 1-1024 chars, describes what it does and when to use it |
| `compatibility` | No | Environment requirements |
| `metadata` | No | Author, version, etc. |

### 4.4 The Six Essential Skills

These are the skills we've found most valuable. Start with **commit** and **code-review**; add others as needed.

#### 1. Commit (`/commit`)

The most important skill. Every commit goes through this process:
1. Verify you're in an isolated worktree
2. Run full CI checks with auto-fix (`ci_check_local.py --fix`)
3. Fix any remaining failures until all checks pass
4. Stage changes, commit with conventional message
5. Push to remote and create PR to `dev`
6. Optionally clean up worktree after merge

**Why it matters:** Without this skill, commits are inconsistent. Some have lint errors, some don't follow conventional commits, some skip CI checks. This skill makes every commit uniform.

#### 2. Code Review (Multi-Persona)

Our most sophisticated skill. It dispatches five specialized reviewers in parallel:

- **Correctness** — Logic errors, edge cases, state bugs, error propagation
- **Testing** — Coverage gaps, weak assertions, brittle tests
- **Project Standards** — Agent.md compliance, architecture rules, naming
- **Security** (conditional) — Injection, auth, data exposure, input validation
- **Adversarial** (conditional) — Failure scenarios, assumption violations, abuse cases

Each reviewer uses a persona document that defines what to look for. Findings are merged, deduplicated, and sorted by severity (P0-P3). Only findings with confidence ≥ 0.60 are reported.

**Why it matters:** A single reviewer can't catch everything. Multiple specialized reviewers catch different categories of issues, and the structured findings format prevents "LGTM" reviews.

#### 3. Brainstorming (Scope-Adaptive)

Scales ceremony based on task complexity:
- **Lightweight** — Single file/component, well-bounded → inline design, skip the spec
- **Standard** — Multiple files, some decisions → 2-3 approaches, design doc, user approval
- **Deep** — Cross-cutting, strategic, ambiguous → extended Q&A, architecture review, migration plan

**Why it matters:** A button color change doesn't need a design spec. A database schema change does. This skill adapts.

#### 4-6. Operational Skills

- **Local Development** — How to run the API and UI locally with hot-reload
- **Database Operations** — How to connect to PostgreSQL, query data, understand schemas
- **Kubernetes Deployment** — How to build, push, deploy, rollback, troubleshoot

### 4.5 Superpowers (Built-in Claude Code Skills)

Claude Code comes with built-in skills called "superpowers" — TDD, systematic debugging, verification before completion, etc. These are loaded automatically and provide general-purpose workflow disciplines.

**Key superpowers to be aware of:**
- `superpowers:test-driven-development` — Write tests first, then implement
- `superpowers:systematic-debugging` — Structured debugging process
- `superpowers:verification-before-completion` — Verify your work before claiming done

**Overriding superpowers:** If your project needs a specialized version of a built-in skill, create a project skill with the same name. Document the override in `Agent.md`:

```markdown
### Skill Overrides

| Task | Use this | NOT this |
|------|----------|----------|
| Brainstorming | `brainstorming` (project skill) | `superpowers:brainstorming` |
| Code review | `code-review` (project skill) | `superpowers:requesting-code-review` |
```

### 4.6 Creating Your Own Skills

Follow the [Agent Skills v1.0 specification](https://agentskills.io):

1. Create the directory: `mkdir -p skills/my-skill/{scripts,references}`
2. Write `SKILL.md` with frontmatter and step-by-step instructions
3. Add helper scripts in `scripts/` (make them executable with `chmod +x`)
4. Add detailed reference docs in `references/` for edge cases
5. Update `skills/README.md` with the new skill's entry
6. Reference the skill in `Agent.md` so agents know it exists

**Best practices:**
- Keep `SKILL.md` under 500 lines — move details to `references/`
- Write clear, step-by-step procedures with copy-pasteable commands
- Include a "When to use this skill" section for activation matching
- Add troubleshooting sections for common failure modes

---

## 5. Branching & Worktree Workflow

### 5.1 Branch Strategy

This is a simple, two-branch strategy:

```
main ← production releases only (deploy triggers on push)
  └── dev ← all development work targets this branch
        ├── feat/user-auth       (worktree: ../project-feat-user-auth)
        ├── fix/login-bug        (worktree: ../project-fix-login-bug)
        └── docs/api-reference   (worktree: ../project-docs-api-reference)
```

**Rules:**
- `main` is production. Never push directly to `main`. Only merge from `dev` when ready to release.
- `dev` is the integration branch. All PRs target `dev`. CI validates on push to `dev`.
- Feature/fix branches are created from `dev` and merged back to `dev`.

**Branch naming convention:**
- Features: `feat/<description>` (e.g., `feat/user-auth`)
- Fixes: `fix/<description>` (e.g., `fix/login-bug`)
- Docs: `docs/<description>`
- Chores: `chore/<description>`
- Refactors: `refactor/<description>`

### 5.2 Why Worktrees

Git worktrees give you multiple working directories from the same repository. Each worktree has its own branch, its own staged files, and its own working tree — but they all share the same `.git` directory (commit history, remotes, etc.).

**Why this matters:**
- **Parallel work without conflicts.** If two agents (or humans) work simultaneously, they can't step on each other's files because they're in separate directories.
- **Clean context switching.** Instead of stashing changes and switching branches, you just `cd` to a different directory.
- **Isolation enforced by structure.** You can't accidentally commit changes to the wrong branch because each worktree is a different branch.

**Without worktrees:** Agent A is working on a feature in `src/services/user.py`. Agent B starts a fix that also touches `src/services/user.py`. They stomp on each other's changes, creating merge conflicts or worse — silently overwriting work.

**With worktrees:** Agent A works in `../project-feat-user-auth/src/services/user.py`. Agent B works in `../project-fix-login-bug/src/services/user.py`. They're editing different copies. When both PRs merge to `dev`, git handles the merge normally.

### 5.3 Worktree Workflow Step by Step

#### Starting a new task

```bash
# 1. Always start by pulling the latest dev
cd /path/to/your/project    # Main repo directory
git fetch origin dev
git checkout dev && git pull origin dev

# 2. Create a worktree for your task
git worktree add ../project-feat-user-auth -b feat/user-auth origin/dev

# 3. Switch to the worktree
cd ../project-feat-user-auth

# 4. Verify you're in the right place
pwd                  # Should show ../project-feat-user-auth
git branch           # Should show * feat/user-auth
git worktree list    # Should show both worktrees

# 5. If using Serena, activate the project
# (call Serena's activate_project tool with the absolute path)
```

#### Working in the worktree

Do all your development work here — editing files, running tests, committing. The main repo directory stays untouched.

```bash
# Run tests
uv run pytest tests/ -m "not integration" -v

# Run CI checks
uv run python scripts/ci_check_local.py --fix

# Commit (use the /commit skill or manually)
git add src/services/user.py tests/unit/test_user.py
git commit -m "feat: add user authentication service"
git push -u origin feat/user-auth

# Create PR
gh pr create --base dev --title "feat: add user authentication service"
```

#### Cleaning up after merge

```bash
# Go back to main repo
cd /path/to/your/project

# Pull the merged changes
git checkout dev && git pull origin dev

# Remove the worktree
git worktree remove ../project-feat-user-auth

# Verify it's gone
git worktree list
```

### 5.4 Worktree Rules

These rules prevent the most common worktree mistakes:

1. **Create the worktree FIRST, before ANY code changes.** Investigation and reading in the main repo is fine. All file modifications happen in the worktree.

2. **One worktree per task.** If a task gets one PR, it gets one worktree. Don't mix unrelated changes.

3. **Naming convention:** `../project-<type>-<short-description>`. Examples:
   - `../project-feat-user-auth`
   - `../project-fix-reading-queue-delete`
   - `../project-docs-api-reference`

4. **Always pull latest dev before creating a worktree.** Working against stale code wastes effort.

5. **Never update an existing PR — always create a new one.** If a PR needs follow-up changes, create a new worktree, new branch, and new PR. This keeps each PR atomic and reviewable.

6. **When a user reports a bug, the PR is already merged.** Don't try to push to the old branch — create a new fix from `dev`.

### 5.5 What Constitutes a "Task"

**One task = one PR = one worktree.**

Examples of single tasks:
- "Add a delete button to the reading queue" → one worktree
- "Fix the bug where users can't log out" → one worktree
- "Refactor the menu API to use dependency injection" → one worktree

**Keep in the same worktree** (not separate tasks):
- Multiple files edited to implement one feature
- Tests added for a feature you just built
- Fixing lint errors from your own changes

**Rule of thumb:** If it gets one commit message or one PR title, it's one task.

---

## 6. Code Quality Gates

This is the two-tier system described in [Philosophy](#12-local-ci--remote-ci). Here's how to set up each tier.

### 6.1 Tier 1: Local CI

This is the **full validation suite** that runs before every commit. The agent invokes it automatically via the commit skill. It catches everything before the code ever leaves your machine.

**What Tier 1 catches:**
- Formatting issues (ruff format, prettier) — auto-fixed
- Linting violations (ruff check, eslint) — auto-fixed when possible
- Type errors across the whole project (mypy)
- Code health metrics (complexity, duplication, file size)
- Dead code and unused dependencies
- Test failures
- Migration head conflicts
- Quality ratchet violations (type-ignore threshold)

#### Setting Up ci-checks.json

Create `ci-checks.json` in your project root. This is the **single source of truth** for all CI checks — both local and remote CI read from this file.

```json
{
  "description": "Shared CI check definitions consumed by both local and remote CI.",
  "groups": {
    "api": {
      "checks": [
        {
          "name": "Ruff lint",
          "cmd": "ruff check src/ tests/",
          "fixCmd": "ruff check --fix src/ tests/"
        },
        {
          "name": "Ruff format",
          "cmd": "ruff format --check src/ tests/",
          "fixCmd": "ruff format src/ tests/"
        },
        {
          "name": "Mypy",
          "cmd": "uv run mypy --config-file pyproject.toml src/"
        },
        {
          "name": "Code health",
          "cmd": "uv run python scripts/check_code_health.py"
        },
        {
          "name": "Dead code (vulture)",
          "cmd": "uvx vulture src/your-package/ vulture_whitelist.py --min-confidence 80 --exclude \"*/tests/*,*test_*\""
        },
        {
          "name": "Unused deps (deptry)",
          "cmd": "uvx deptry src/"
        },
        {
          "name": "Type-ignore ratchet",
          "type": "builtin:type-ignore-ratchet"
        },
        {
          "name": "Migration heads",
          "cmd": "python3 scripts/check_migration_heads.py",
          "description": "Verify single Alembic migration head (no DB connection needed)"
        },
        {
          "name": "Pytest",
          "cmd": "uv run pytest tests/ -m \"not integration\" -x --tb=short -q",
          "description": "Run unit tests (excludes integration tests)"
        }
      ]
    },
    "ui": {
      "cwd": "src/your-ui-dir",
      "setup": "npm ci",
      "checks": [
        {
          "name": "ESLint",
          "cmd": "npm run lint",
          "fixCmd": "npm run lint:fix"
        },
        {
          "name": "TypeScript",
          "cmd": "npx tsc --noEmit"
        },
        {
          "name": "Knip (unused code)",
          "cmd": "npx knip --no-progress"
        },
        {
          "name": "Jest tests",
          "cmd": "npm test -- --ci --passWithNoTests"
        },
        {
          "name": "UI code health",
          "type": "builtin:ui-code-health"
        }
      ]
    }
  }
}
```

**Key features of the JSON format:**

- **`cmd`** — The validation command (must exit non-zero on failure)
- **`fixCmd`** — Optional auto-fix command (used by `--fix` mode)
- **`type`** — For built-in checks implemented in the runner script itself (like the type-ignore ratchet)
- **`cwd`** — Working directory for a group of checks (e.g., UI checks run from the UI directory)
- **`setup`** — One-time setup command for a group (e.g., `npm ci` before UI checks)
- **`required`** — Set to `false` for optional checks that shouldn't block the commit
- **`description`** — Human-readable description for `--list` output

#### The Local CI Runner Script

The runner script (`scripts/ci_check_local.py`) reads `ci-checks.json` and executes every check. Here's what it does:

```bash
# Run all checks (API + UI)
uv run python scripts/ci_check_local.py

# Run only API checks
uv run python scripts/ci_check_local.py --api

# Run only UI checks
uv run python scripts/ci_check_local.py --ui

# Auto-fix first, then validate
uv run python scripts/ci_check_local.py --fix

# Run specific checks by name (substring match, case-insensitive)
uv run python scripts/ci_check_local.py --check "Ruff" "Mypy"

# List all available checks without running them
uv run python scripts/ci_check_local.py --list

# Skip setup commands (e.g., skip npm ci)
uv run python scripts/ci_check_local.py --no-setup
```

**How `--fix` mode works:**
1. Runs every check that has a `fixCmd` (ruff format, ruff check, eslint)
2. After fixing, runs the validation `cmd` to verify the fix worked
3. Runs all remaining checks (those without `fixCmd`)
4. Reports ALL failures at the end — not one at a time

**Built-in checks** (implemented in the runner, not as external commands):

1. **`builtin:type-ignore-ratchet`** — Counts `# type: ignore` comments in `src/`, compares against the threshold in `.type-ignore-threshold`. Fails if the count exceeds the threshold.

2. **`builtin:ui-code-health`** — Two sub-checks:
   - File SLOC: Max 500 lines per file (configurable via `SLOC_MAX` env var)
   - Code duplication: Max 3% (configurable via `DUPLICATION_MAX_PCT` env var)

#### The Type-Ignore Threshold File

Create `.type-ignore-threshold` in your project root with a single number:

```
142
```

This is the maximum allowed count of `# type: ignore` comments in `src/`. The ratchet works like this:
- If you clean up type ignores and the count drops, lower the threshold to lock in the improvement
- If you need to add a new type ignore, you must remove an existing one first (or lower the threshold elsewhere)
- The threshold can only go down — raising it requires explicit team discussion

**Starting a new project:** Count your current type ignores (`grep -r "# type: ignore" src/ | wc -l`), set that as your initial threshold, and ratchet it down over time.

### 6.2 Tier 2: Remote CI

Remote CI runs the same script after push (see [Section 8.4](#84-the-ci-checksjson--ci-workflow-connection)). It's the safety net — if Tier 1 caught everything, Tier 2 should pass. Remote CI also runs checks that require infrastructure (database for tests, Docker for builds) and things that only make sense on PRs (like the quality delta regression check).

See [Section 8: CI/CD Pipeline](#8-cicd-pipeline) for the full remote CI setup.

### 6.3 Check Descriptions

Here's what each check catches and why it matters:

| Check | What It Catches | Why It Matters |
|-------|----------------|----------------|
| **Ruff lint** | Code style violations, common bugs, security issues | Consistent code, fewer bugs |
| **Ruff format** | Inconsistent formatting | No style debates in code review |
| **Mypy** | Type errors, missing annotations | Catch type bugs before runtime |
| **Code health** | High complexity, long files, duplication | Maintainable codebase |
| **Dead code (vulture)** | Unused functions, variables, imports | Less code to maintain |
| **Unused deps (deptry)** | Missing or unused dependencies | Clean dependency tree |
| **Type-ignore ratchet** | Growing type suppression debt | Prevent technical debt accumulation |
| **Migration heads** | Multiple Alembic migration heads | Prevent migration conflicts |
| **Pytest** | Test failures | Code correctness |
| **ESLint** | JavaScript/TypeScript code quality | Consistent frontend code |
| **TypeScript** | Type errors in frontend | Catch frontend type bugs |
| **Knip** | Unused frontend code | Clean frontend codebase |
| **Jest** | Frontend test failures | Frontend correctness |
| **UI code health** | Long files, code duplication in frontend | Maintainable frontend |

---

## 7. Code Health Metrics & Quality Ratchet

### 7.1 The Five Code Health Checks

These checks run as part of local and remote CI (the "Code health" check in `ci-checks.json`). They're implemented in `scripts/check_code_health.py`.

#### 1. Maintainability Index (MI)

**What:** Measures how maintainable a file is based on its complexity, size, and comment density.

**Tool:** `radon mi` (Python code metrics)

**Threshold:** Minimum grade B. Grades C and below fail.

**Grading scale:**
- A (20+) — Very maintainable
- B (10-19) — Maintainable
- C (0-9) — Needs improvement
- D/F (below 0) — Unmaintainable — **fails the check**

**How to fix:** Break large functions into smaller ones, reduce nesting, add clarifying comments.

#### 2. Cyclomatic Complexity (CC)

**What:** Measures the number of independent paths through a function. Higher = more branches, harder to test.

**Tool:** `radon cc` (per-function complexity)

**Threshold:** Maximum grade C (complexity ≤ 20). Grade D or worse fails.

**Grading scale:**
- A (1-5) — Simple, easy to test
- B (6-10) — Moderate complexity
- C (11-20) — Complex but acceptable
- D (21-30) — Too complex — **fails the check**
- E/F (31+) — Untestable — **fails the check**

**How to fix:** Extract helper functions, use early returns, replace nested conditionals with guard clauses or strategy patterns.

#### 3. File SLOC (Source Lines of Code)

**What:** Counts non-blank, non-comment lines per file.

**Threshold:** Maximum 500 lines per file.

**Why 500?** Target is 200-300 lines. Hard limit is 500. Files over 500 lines almost always have multiple responsibilities that should be separated.

**How to fix:** Split the file by responsibility. A file with a service class, its helper functions, AND its data validation should be three files.

**Excluded directories:** `vendor/`, `migrations/`, `scripts/`, `tests/`, `__pycache__/`

#### 4. Aggregate File Complexity

**What:** Total cyclomatic complexity across all functions in a single file. Catches files where each function is individually acceptable but the file as a whole is too complex.

**Threshold:** Maximum 160 total complexity per file.

**Why this matters:** A file with 20 functions at complexity 8 each has an aggregate of 160. Each function looks fine in isolation, but the file as a whole is a monster. This check catches that.

**How to fix:** Split the file into multiple modules, each handling a subset of the responsibility.

#### 5. Code Duplication

**What:** Detects copy-pasted code blocks.

**Tool:** `jscpd` (works for both Python and TypeScript)

**Threshold:** Maximum 2.75% duplicated code.

**How it scans:** Runs separately on each major directory:
- `src/your-api/` (API layer)
- `src/your-ui/` (UI layer)
- `src/your-core/` (Core business logic)
- `src/your-workers/` (Background jobs)

**Why separate scans?** If one layer has 10% duplication but another has 0%, the average might look fine. Separate scans ensure each layer stays clean independently.

**How to fix:** Extract the duplicated code into a shared utility, base class, or helper function.

### 7.2 Quality Delta (PR Regression Gate)

The quality delta check runs on PRs only. It compares the current branch against the merge base with `dev` and fails if quality regressed.

**Five quality delta checks:**

#### 1. Type Ignores
- Counts `# type: ignore` in `src/`
- Fails if count exceeds the hard ceiling in `.type-ignore-threshold`
- **This is an absolute check** — it doesn't compare against merge base

#### 2. Noqa Comments
- Counts `# noqa` lint suppressions in `src/`
- **Two-tier enforcement:**
  - Hard ceiling: 350 (a constant in the script)
  - Relative ratchet: your PR cannot increase the count vs. merge base
- Even if you're at 200 (well below 350), adding one noqa without removing another fails

#### 3. Complexity (C901)
- Runs ruff's C901 complexity check on changed Python files
- Compares violation count at merge base vs. HEAD
- Fails if you introduced new complexity violations

#### 4. Annotations
- Checks type annotations on changed functions (ANN001, ANN201, ANN202)
- Fails if any new or modified public function lacks type annotations
- **You only need to annotate code you touched** — not the whole file

#### 5. Docstrings
- Checks docstrings on changed classes and functions (D101, D102, D103)
- Fails if any new or modified public symbol lacks a docstring
- Same "only your changes" rule as annotations

**Running quality delta locally:**
```bash
uv run python scripts/quality_delta.py                     # all checks
uv run python scripts/quality_delta.py --check all         # same as above
uv run python scripts/quality_delta.py --check type-ignores noqa  # specific checks
```

### 7.3 Dead Code Detection

**Tool:** `vulture` (Python dead code finder)

**Command:** `uvx vulture src/your-package/ vulture_whitelist.py --min-confidence 80 --exclude "*/tests/*,*test_*"`

**Whitelist file:** `vulture_whitelist.py` suppresses false positives. Common false positives include:
- Async generator patterns (`if False: yield`)
- Pytest fixture injections via `@patch` decorators
- Protocol-required parameters (`__aexit__` tb, signal handlers)
- Intentionally unused placeholder parameters

**Regenerating the whitelist:**
```bash
uvx vulture src/your-package/ --min-confidence 80 --make-whitelist > vulture_whitelist.py
```

Review the generated whitelist before committing — some entries might be genuinely dead code.

### 7.4 Unused Dependency Detection

**Tool:** `deptry`

**Command:** `uvx deptry src/`

**What it catches:**
- Dependencies declared in `pyproject.toml` but never imported
- Imports used in code but not declared as dependencies
- Transitive dependencies used directly (should be explicit)

---

## 8. CI/CD Pipeline

### 8.1 Pipeline Architecture

Two separate pipelines run independently:

```
API Pipeline (ci.yml)
├── Triggers: push to dev, push to main, PRs to dev
├── Dev branch: validate → build → deploy to dev
└── Main branch: skip validation → promote → deploy to prod

UI Pipeline (ci-ui.yml)
├── Triggers: push to dev, push to main (UI files only)
├── Dev branch: validate → build → deploy to dev
└── Main branch: skip validation → promote → deploy to prod
```

**Key design decision: validate on dev, promote on main.**

When code is pushed to `dev`, the full validation suite runs (lint, types, tests, build). When code is pushed to `main` (release), validation is skipped because it already passed on `dev`. The Docker image built on `dev` is re-tagged for production — no rebuild.

**Why this matters:**
- The exact same image tested in dev is what runs in production. No "it works on dev but not prod" surprises.
- Main branch deploys are fast (skip validation, just re-tag and deploy).
- If tests pass on dev, they'll pass on main (same code, same image).

### 8.2 Dev Branch Flow (Full Validation)

When code is pushed to `dev`:

```
Step 1: Migration Check
  └── Verify single Alembic migration head
  └── No database connection needed (parses migration files directly)

Step 2: Lint (parallel)
  ├── Ruff linter
  └── Ruff formatter

Step 3: Code Quality (parallel)
  ├── Mypy type checking
  ├── Code health (MI, CC, SLOC, duplication)
  ├── pip-audit (dependency vulnerabilities)
  ├── Vulture (dead code)
  ├── Deptry (unused dependencies)
  └── Type-ignore ratchet

Step 4: Test
  └── Pytest with PostgreSQL + Redis services
  └── Runs: pytest -m "not integration"

Step 5: Smoke Test
  └── Build the image, start the app, use it, run the integration tests

Step 6: Quality Delta (PRs only)
  └── Compare metrics against merge base
  └── Fail on any regression

Step 7: Build & Push
  └── Docker image → registry, tagged dev-latest

Step 8: Deploy to Dev
  ├── Run database migrations (as Kubernetes Job)
  ├── Deploy API + workers
  ├── Health check
  └── Rollback on failure
```

**Steps 1-3 run in parallel** where possible. Step 4 (tests) waits for all validation to pass. Step 7 (build) waits for the tests and the smoke test. Step 8 (deploy) waits for the build.

### 8.3 Main Branch Flow (Promote & Deploy)

When code is pushed to `main`:

```
Step 1: Promote
  └── Re-tag dev-latest image as v1.2.3 and latest (no rebuild!)

Step 2: Deploy to Production
  ├── Run database migrations
  ├── Deploy API + workers + pattern engine
  ├── Health check
  └── Rollback on failure

Step 3: Create Version Tag
  └── Auto-increment patch version
  └── Create GitHub Release with changelog
```

### 8.4 The ci-checks.json ↔ CI Workflow Connection

**The CI workflow runs the local runner.** Don't copy the commands into the workflow file:

```yaml
# In your CI workflow (simplified)
jobs:
  checks:
    steps:
      - uses: actions/checkout@v7
      - uses: astral-sh/setup-uv@v10.4.2
      - run: uv sync --frozen
      - run: uv run python scripts/ci_check_local.py --api
```

A new check goes in `ci-checks.json` and runs in both places.

We used to list each command again in the workflow and keep the two in step by hand. They drifted: the blueprint had a quality ratchet that nothing ran, and a test job for a tool that was never installed.

**What belongs only in the workflow** is whatever needs more than the code and its dependencies: the smoke test, which needs Docker, and a secret scan over the whole git history.

**Also worth adding to `ci-checks.json`:** a dependency audit (`pip-audit`, `npm audit`) and the production UI build. Our UI passed lint and type checks while its production build was broken.

### 8.5 Database Migrations in CI

Migrations run **before** code deployment. This is critical for zero-downtime deploys:

```
1. Deploy migration job (runs `alembic upgrade head`)
2. Wait for migration job to complete
3. Deploy new code (new pods start, old pods drain)
```

If the migration fails, the deployment stops. If the new code fails, you can roll back the code — but the migration is already applied. This is why we use the **expand/contract pattern** (see [Section 12.2](#122-database-migration-strategy)).

### 8.6 Versioning

Version numbers are computed, not manually edited:

- **`VERSION` file** in project root contains `MAJOR.MINOR` (e.g., `2.2`)
- **Patch number** is auto-incremented from git tags by CI
- **CI creates tags** after each production deployment (`v2.2.1`, `v2.2.2`, etc.)
- **To bump major/minor:** Edit the `VERSION` file (e.g., `2.2` → `3.0`)

**Never manually edit a version string** beyond the `VERSION` file.

### 8.7 Gitea CI CLI (Optional)

If you run CI on a self-hosted Gitea instance, a CLI tool for checking status, reading logs, and triggering runs from the terminal is invaluable:

```bash
./scripts/gitea-ci status              # Latest run with per-job results
./scripts/gitea-ci status 150          # Specific run by ID
./scripts/gitea-ci logs <job-id>       # Read failure logs
./scripts/gitea-ci logs <job-id> 200   # Last 200 lines
./scripts/gitea-ci runs                # List recent runs
./scripts/gitea-ci failures            # List recent failures only
./scripts/gitea-ci trigger dev ci.yml  # Trigger a workflow
./scripts/gitea-ci sync               # Force mirror sync
```

This eliminates the need to open a browser to check CI status.

---

## 9. Architecture Patterns

These patterns are reusable across projects on the same tech stack. They're not specific to any domain — they're structural patterns for how layers communicate, how errors propagate, and how data flows.

### 9.1 Layered Architecture

```
┌─────────────────────────────────────┐
│  API Layer (FastAPI)                │  ← HTTP requests, auth, serialization
│  - Routes, schemas, middleware      │
├─────────────────────────────────────┤
│  Worker Layer (SAQ/Celery)          │  ← Background jobs, cron tasks
│  - Task definitions, scheduling     │
├─────────────────────────────────────┤
│  Core Layer                         │  ← Business logic, domain models
│  - Services, repositories, models   │
│  - Task queue interface (protocol)  │
└─────────────────────────────────────┘
```

**Import rules (enforced by import-linter):**
- API can import from Workers and Core
- Workers can import from Core
- **Core cannot import from API or Workers** — this is the critical rule

**Why:** Core contains your business logic. It should be independent of how it's invoked (HTTP request, background job, CLI script). If Core imports from API, you can't run your business logic without starting a web server.

### 9.2 Exception Hierarchy

Define exceptions at the **domain level** and map them to HTTP at the **API level**.

```python
# src/core/exceptions.py — Domain exceptions
class AppException(Exception):
    """Base exception with message and context."""
    def __init__(self, message: str, **context: Any) -> None:
        self.message = message
        self.context = context
        super().__init__(self._format_message())

    def _format_message(self) -> str:
        if self.context:
            ctx = ", ".join(f"{k}={v}" for k, v in self.context.items())
            return f"{self.message} ({ctx})"
        return self.message

class ResourceNotFoundError(AppException):
    """Resource does not exist."""
    def __init__(self, resource_type: str, identifier: Any) -> None:
        super().__init__(
            f"{resource_type} not found",
            resource_type=resource_type,
            identifier=identifier,
        )

class DuplicateResourceError(AppException):
    """Resource already exists."""

class ValidationError(AppException):
    """Input validation failed."""
    def __init__(self, message: str, field: str | None = None, **context: Any) -> None:
        super().__init__(message, field=field, **context)
        self.field = field

class AuthorizationError(AppException):
    """User lacks permission."""

class ExternalServiceError(AppException):
    """External API call failed."""
```

```python
# src/api/middleware/error_handler.py — Map to HTTP
from core.exceptions import (
    ResourceNotFoundError,
    DuplicateResourceError,
    ValidationError,
    AuthorizationError,
    ExternalServiceError,
)

EXCEPTION_STATUS_MAP = {
    ResourceNotFoundError: 404,
    DuplicateResourceError: 409,
    ValidationError: 422,
    AuthorizationError: 403,
    ExternalServiceError: 502,
}

class ErrorHandlingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        try:
            return await call_next(request)
        except AppException as exc:
            status = EXCEPTION_STATUS_MAP.get(type(exc), 500)
            return JSONResponse(
                status_code=status,
                content={"error": exc.message, "context": exc.context},
            )
```

**Why this pattern:** Your service code raises `ResourceNotFoundError("User", user_id)` — it doesn't know or care that this becomes HTTP 404. If you later add a CLI or gRPC interface, the same exception maps to whatever the new transport needs.

### 9.3 Unit of Work Pattern

The Unit of Work (UoW) manages database transaction boundaries. Application services own the UoW; repositories receive the session.

```python
# src/core/database/unit_of_work.py
class AsyncUnitOfWork:
    """Async context manager for database transactions."""

    def __init__(self) -> None:
        self.session: AsyncSession | None = None
        self._session_gen: AsyncGenerator | None = None

    async def __aenter__(self) -> "AsyncUnitOfWork":
        self._session_gen = get_db_session()
        self.session = await self._session_gen.__anext__()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        try:
            if exc_type is None:
                await self.session.commit()
            else:
                await self.session.rollback()
        finally:
            await self.session.close()

    async def flush(self) -> None:
        """Flush to get generated IDs mid-transaction."""
        await self.session.flush()
```

```python
# Usage in a service:
async def create_user(self, data: UserCreate) -> User:
    async with AsyncUnitOfWork() as uow:
        repo = UserRepository(uow.session)
        user = await repo.create(User(**data.model_dump()))
        # commit happens automatically on clean exit
        return user
```

**Key rules:**
- Repositories call `flush()`, never `commit()`
- The UoW commits on clean exit, rolls back on exception
- Use `uow.flush()` to get generated IDs mid-transaction
- Application services own the transaction boundary

### 9.4 Repository Pattern

Every database entity (aggregate root) gets its own repository. Repositories handle data access; services handle business logic.

```python
# src/core/database/base_repository.py
class BaseRepository[T: DeclarativeBase]:
    """Generic CRUD repository."""

    def __init__(self, session: AsyncSession, model: type[T]) -> None:
        self.session = session
        self.model = model

    async def get_by_id(self, entity_id: UUID) -> T | None:
        return await self.session.get(self.model, entity_id)

    async def create(self, entity: T) -> T:
        self.session.add(entity)
        await self.session.flush()
        return entity

    async def delete(self, entity: T) -> None:
        await self.session.delete(entity)
        await self.session.flush()


class SoftDeleteRepository[T: DeclarativeBase](BaseRepository[T]):
    """Repository with soft-delete support."""

    @property
    def _not_deleted(self):
        return self.model.deleted_at.is_(None)

    async def get_by_id(self, entity_id: UUID) -> T | None:
        query = select(self.model).where(
            self.model.id == entity_id,
            self._not_deleted,
        )
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def soft_delete(self, entity: T) -> None:
        entity.deleted_at = datetime.utcnow()
        await self.session.flush()
```

```python
# src/core/database/user_repository.py
class UserRepository(BaseRepository[User]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, User)

    async def get_by_email(self, email: str) -> User | None:
        query = select(User).where(User.email == email)
        result = await self.session.execute(query)
        return result.scalar_one_or_none()
```

### 9.5 Task Queue Abstraction

Decouple your core code from the specific task queue implementation (SAQ, Celery, etc.) using a Protocol:

```python
# src/core/task_queue/interface.py
from typing import Protocol

class TaskQueueBackend(Protocol):
    """Protocol for task queue implementations."""
    async def enqueue(
        self, task_name: str, kwargs: dict, **options
    ) -> str | None: ...

_backend: TaskQueueBackend | None = None

def register_backend(backend: TaskQueueBackend) -> None:
    global _backend
    _backend = backend

async def enqueue(
    task_name: str,
    timeout: int = 300,
    **kwargs,
) -> str | None:
    """Enqueue a task. Fails if no backend is registered, so a job is never lost silently."""
    if _backend is None:
        raise RuntimeError("No task queue backend registered")
    return await _backend.enqueue(task_name, kwargs, timeout=timeout)
```

**Why this pattern:**
- Core code calls `enqueue("send_email", timeout=300, user_id=user_id)` — it doesn't know about SAQ
- Tests register a fake backend and check what was enqueued
- A missing backend is an error. If it returned `None`, a misconfigured server would drop every job without a word
- You can swap SAQ for Celery without changing any core code

### 9.6 Middleware Stack

Use middleware for cross-cutting concerns. Each middleware handles one responsibility:

```python
# Register in reverse order (last added = first executed)
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(SQLInjectionProtectionMiddleware)
app.add_middleware(RequestSizeLimitMiddleware, max_size=10_000_000)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(ErrorHandlingMiddleware)
```

**Common middleware:**
- **ErrorHandlingMiddleware** — Catches exceptions, maps to HTTP responses
- **SecurityHeadersMiddleware** — Adds HSTS, CSP, X-Content-Type-Options
- **RequestSizeLimitMiddleware** — Rejects oversized requests
- **RequestLoggingMiddleware** — Logs state-changing requests and slow responses

### 9.7 Database Loading Strategy

**Never use SQLAlchemy lazy loading.** All relationships must use `lazy="raise"` or be explicitly eager-loaded.

```python
# Model definition
class User(Base):
    __tablename__ = "users"
    posts = relationship("Post", lazy="raise")  # Will error if not eager-loaded

# Query with eager loading
query = select(User).options(selectinload(User.posts))
result = await session.execute(query)
```

**Why:** Lazy loading creates N+1 queries in production. With `lazy="raise"`, you get an immediate error if you try to access an unloaded relationship — forcing you to explicitly decide what to load in each query.

---

## 10. Testing Strategy

### 10.1 Test Organization

Mirror your source directory structure:

```
tests/
├── conftest.py              # Root fixtures (mock_db_session, etc.)
├── unit/
│   ├── api/                 # API layer tests
│   ├── core/                # Business logic tests
│   │   ├── services/
│   │   ├── database/
│   │   └── ...
│   └── workers/             # Background job tests
├── integration/             # Tests that hit real databases
├── verification/            # Invariant tests for infrastructure
└── contract/                # API contract tests
```

### 10.2 Pytest Configuration

```toml
# pyproject.toml
[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests/"]
python_files = ["test_*.py"]
python_classes = ["Test*"]
python_functions = ["test_*"]
addopts = [
    "--import-mode=importlib",
    "--strict-markers",
    "--strict-config",
    "--cov=src",
    "--cov-report=html",
    "--cov-report=term-missing",
    "--cov-fail-under=34",
    "-v",
]
markers = [
    "unit: Unit tests",
    "integration: Integration tests (require database/Redis)",
    "e2e: End-to-end tests",
    "slow: Slow-running tests",
    "verification: Invariant tests for infrastructure",
]
```

**Key settings explained:**
- `asyncio_mode = "auto"` — Async tests work without explicit `@pytest.mark.asyncio` on every test
- `--import-mode=importlib` — Prevents module naming collisions between test directories
- `--strict-markers` — Fails if you use an undefined marker (catches typos)
- `--cov-fail-under=34` — Minimum coverage threshold (start low, ratchet up)

### 10.3 Core Fixtures

```python
# tests/conftest.py
import pytest
from unittest.mock import AsyncMock, MagicMock

@pytest.fixture
def mock_db_session():
    """Provides an AsyncMock database session for unit tests."""
    session = AsyncMock()
    session.execute = AsyncMock()
    session.commit = AsyncMock()
    session.rollback = AsyncMock()
    session.flush = AsyncMock()
    session.add = MagicMock()
    session.delete = MagicMock()
    session.close = AsyncMock()
    return session
```

```python
# tests/unit/database/conftest.py
from unittest.mock import AsyncMock, MagicMock

def make_mock_refresh(entity_id=None, **defaults):
    """Create a side_effect for session.refresh() that assigns generated IDs."""
    async def _refresh(entity, attribute_names=None):
        if entity_id is not None and not hasattr(entity, "id"):
            entity.id = entity_id
        for key, value in defaults.items():
            if not hasattr(entity, key):
                setattr(entity, key, value)
    return _refresh

def mock_scalar_result(session, entity):
    """Mock session.execute() to return a single entity."""
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = entity
    session.execute.return_value = mock_result

def mock_scalars_result(session, entities):
    """Mock session.execute() to return a list of entities."""
    mock_result = MagicMock()
    mock_scalars = MagicMock()
    mock_scalars.all.return_value = entities
    mock_result.scalars.return_value = mock_scalars
    # Also support .unique().scalars().all() chain
    mock_unique = MagicMock()
    mock_unique.scalars.return_value = mock_scalars
    mock_result.unique.return_value = mock_unique
    session.execute.return_value = mock_result
```

### 10.4 Test Patterns

**Arrange/Act/Assert:**

```python
@pytest.mark.asyncio
async def test_get_user_by_email_returns_user(mock_db_session):
    # Arrange
    expected_user = User(id=uuid4(), email="test@example.com", name="Test")
    mock_scalar_result(mock_db_session, expected_user)
    repo = UserRepository(mock_db_session)

    # Act
    result = await repo.get_by_email("test@example.com")

    # Assert
    assert result is not None
    assert result.email == "test@example.com"
    mock_db_session.execute.assert_called_once()
```

**Testing services with UoW:**

```python
@pytest.mark.asyncio
async def test_create_user_commits_on_success(mock_db_session):
    # Arrange
    with patch("core.database.unit_of_work.get_db_session") as mock_get:
        mock_gen = AsyncMock()
        mock_gen.__anext__ = AsyncMock(return_value=mock_db_session)
        mock_get.return_value = mock_gen

        service = UserService()
        data = UserCreate(email="test@example.com", name="Test")

        # Act
        result = await service.create_user(data)

        # Assert
        mock_db_session.commit.assert_called_once()
        mock_db_session.rollback.assert_not_called()
```

### 10.5 Test Markers

Use markers to categorize tests and control what runs where:

```python
@pytest.mark.unit
async def test_validate_email_format():
    """Unit test — no external dependencies."""
    assert is_valid_email("test@example.com")
    assert not is_valid_email("not-an-email")

@pytest.mark.integration
async def test_create_user_in_database(real_db_session):
    """Integration test — requires running PostgreSQL."""
    repo = UserRepository(real_db_session)
    user = await repo.create(User(email="test@example.com"))
    assert user.id is not None

@pytest.mark.slow
async def test_process_large_batch():
    """Slow test — takes >10 seconds."""
    results = await process_batch(range(10000))
    assert len(results) == 10000
```

**CI runs both.** Unit tests (`pytest -m "not integration"`) run with the other checks. Integration tests run in the smoke test, where there's a real database.

### 10.6 The Smoke Test

Unit tests with a mocked database session can all pass while the app can't start. One smoke test covers that gap. It's a script that runs in CI and on your machine:

1. Build the production Docker image and start the app with its real database and queue.
2. Run the migrations.
3. Log in, use the main feature, and run one background job.
4. Run the integration tests against that database.
5. Stop and remove everything, even after a failure.

Replace only what costs money or can't be controlled, such as the AI provider, with a small stand-in server. Include a failure: make the stand-in return an error, and check what the user sees.

**Use the integration tests for what mocks can't show:** two requests at once, another user's data, constraints, and migrations that match the models.

### 10.7 What NOT to Test

- **What the type system guarantees.** If TypeScript or mypy enforces a constraint, don't write a test for it.
- **Framework behavior.** Don't test that FastAPI returns 404 for missing routes — that's FastAPI's job.
- **Trivial getters/setters.** If a method just returns a property, the test has zero value.

**Focus tests on:** Runtime behavior, business logic, edge cases, integration boundaries, and error handling paths.

---

## 11. Documentation Infrastructure

### 11.1 Architecture Documentation

Create a `docs/architecture/` directory for per-system architecture documents. Each document covers one system or feature with:

- **System diagram** (ASCII art or Mermaid)
- **Component responsibilities** — What each component does, what it owns
- **Data flows** — How data moves through the system
- **Integration points** — Where this system connects to others
- **Key files** — Where to find the code

**Example structure:**
```
docs/
├── architecture/
│   ├── chat-system.md
│   ├── email-system.md
│   ├── email-redis-architecture.md
│   ├── notification-system.md
│   └── ...
```

**When to write:** When a system has enough complexity that a new developer can't understand it by reading the code alone. A simple CRUD endpoint doesn't need an architecture doc. A multi-stage email processing pipeline does.

**Root-level `ARCHITECTURE.md`:** A high-level overview that lists every package, its responsibility, and its import boundaries. This is the map — architecture docs are the detailed guides.

### 11.2 Lessons Learned

This is the **compound learning** system from [Section 1.3](#13-compound-learning).

**Location:** `docs/lessons-learned/`

**Index:** `docs/lessons-learned/README.md` with a table of all lessons:

```markdown
# Lessons Learned

Captured knowledge from debugging, development, and production incidents.

| Lesson | Date | Summary |
|--------|------|---------|
| [SAQ Default Job Timeout](saq-default-job-timeout.md) | 2026-02-10 | SAQ defaults to 10s; use DEFAULT_JOB_TIMEOUT |
| [Gmail Pub/Sub Permissions](gmail-pubsub-permissions.md) | 2026-02-10 | Service account needs Publisher role |
```

**Lesson format:**

```markdown
# SAQ Default Job Timeout Is 10 Seconds

**Date:** 2026-02-10
**Issue:** Email ingestion job timed out after 10 seconds
**Root Cause:** SAQ's default job timeout is 10 seconds

## The Problem
What happened and how it manifested.

## Why This Happens
Technical explanation of the root cause.

## The Fix
What the correct approach is, with code examples.

## The Rule Going Forward
The pattern to follow (and anti-pattern to avoid).

## Related Files
Links to relevant source files.
```

**When to write a lesson:**
- A bug took significant investigation
- The root cause was non-obvious or counter-intuitive
- The same mistake has been made more than once
- A library or integration behaves unexpectedly

**When NOT to write a lesson:**
- Typos or trivial fixes
- One-off configuration issues
- Things already well-documented in library docs

**Promotion to Agent.md:** When a lesson has been violated more than once or causes production issues, promote it to a rule in `Agent.md` with a concise summary and link back to the full lesson.

### 11.3 Plans

**Location:** `docs/plans/`

Plans are timestamped working documents for feature design and implementation strategy. They're disposable — once implemented, they're historical reference only.

**Naming:** `YYYY-MM-DD-<topic>.md` (e.g., `2026-04-04-user-auth-redesign.md`)

**Plans are NOT specifications.** They capture the thinking process and decisions made during planning. They may become outdated quickly. Always verify current state before acting on a plan.

### 11.4 System Overview

**Location:** `docs/SYSTEM_OVERVIEW.md`

High-level document covering:
- What the system is and what it does
- Deployment topology
- External integrations
- Storage strategies
- Core architectural decisions

**Update when:** New integrations, deployment topology changes, new storage strategies, core architectural shifts. Don't update for code-level changes.

---

## 12. Infrastructure & DevOps

### 12.1 Development Environment Setup

Essential setup scripts for a new developer:

```bash
# 1. Clone and install dependencies
git clone <repo-url>
cd project
uv sync --all-extras    # Python deps
cd src/your-ui && npm ci  # UI deps

# 2. Start infrastructure (PostgreSQL + Redis)
docker compose up -d postgres redis

# 3. Configure environment
cp env.example .env
# Edit .env with your credentials

# 4. Run database migrations
alembic upgrade head

# 5. Start the API (hot-reload)
uv run uvicorn src.your_package.main:app --reload --port 8000

# 6. Start the UI (hot-reload, in another terminal)
cd src/your-ui && npm run dev
```

**Docker Compose for infrastructure:**

```yaml
# docker-compose.yml
services:
  postgres:
    image: postgres:15
    ports: ["127.0.0.1:5434:5432"]
    environment:
      POSTGRES_USER: dev
      POSTGRES_PASSWORD: dev
      POSTGRES_DB: your_db
    volumes:
      - pgdata:/var/lib/postgresql/data

  redis:
    image: redis:7-alpine
    ports: ["127.0.0.1:6380:6379"]

  api:
    build:
      context: .
      dockerfile: Dockerfile.dev
    ports: ["127.0.0.1:8000:8000"]
    volumes:
      - ./src:/app/src    # Hot-reload
    depends_on: [postgres, redis]

volumes:
  pgdata:
```

**Keep `127.0.0.1` in front of the ports.** Without it, Docker opens them to your whole network, and the development password is easy to guess.

### 12.2 Database Migration Strategy

**Always use the expand/contract pattern.** This enables zero-downtime deployments and safe rollbacks.

**Why it matters:** Migrations run BEFORE code deployment. If the new code fails, the old code must still work with the new schema. A NOT NULL column without a default will break the old code that doesn't know about it.

#### Phase 1: Expand (backward-compatible)

```python
# Migration 1: Add nullable column
def upgrade():
    op.add_column("users",
        sa.Column("phone", sa.String(20), nullable=True))  # nullable!
    # Backfill existing rows
    op.execute("UPDATE users SET phone = '' WHERE phone IS NULL")
```

**Safe operations:** Add nullable columns, create new tables, add indexes.

**Unsafe operations (NEVER in expand):** Drop columns, rename columns, add NOT NULL without default, remove defaults.

#### Phase 2: Deploy & Verify

Deploy the new code. Monitor for errors. Confirm rollback is no longer needed.

#### Phase 3: Contract (later release)

```python
# Migration 2: Make column required (only after stability confirmed)
def upgrade():
    op.alter_column("users", "phone", nullable=False)
```

**Track contract migrations:** Use GitHub issue templates with `contract-migration` label and `eligible:YYYY-MM-DD` label (2 weeks after expand). Weekly automated check for overdue contracts.

### 12.3 Secrets Management

- **Never commit secrets.** Add `.env` to `.gitignore`.
- **Document all environment variables** in `env.example` with descriptions and placeholder values.
- **Separate dev/prod secrets.** Use different credentials for each environment.
- **Use scripts for bulk operations:** `upload-secrets.sh` for GitHub Actions, `create-dev-secret.sh` for Kubernetes.

- **Scan the git history for secrets in CI,** for example with gitleaks. A key removed in a later commit is still in the history.
- **Keep secrets out of error logs.** Some loggers print local variables in a traceback. structlog's default console output did, and wrote our AI provider's key to the log.

**Fail safe when a setting is missing.** Development needs an easy login and a throwaway signing key, and both end up published in your repository. Make the app refuse to start with them in production, and make production the default:

```python
# ENVIRONMENT defaults to "production", so forgetting it can't open the door
if settings.environment == "production":
    if settings.auth_provider == "dev":
        problems.append("AUTH_PROVIDER=dev has a published password")
    if len(settings.jwt_secret_key.encode()) < 32:
        problems.append("JWT_SECRET_KEY is too short")
if problems:
    raise RuntimeError("\n- ".join(["Refusing to start:", *problems]))
```

### 12.4 Deployment Automation

Key deployment scripts:

- **`deploy.sh`** — Full deployment pipeline (build → push → rollout → health check)
- **`release.sh`** — Version tagging and release creation
- **`init-dev-environment.sh`** — Bootstrap a new development environment
- **`setup-dev-database.sh`** — Create and configure the development database
- **`backup_postgres.sh`** — Database backup automation
- **`check_infrastructure.sh`** — Infrastructure health verification

---

## 13. Building LLM Agents

The rest of this playbook is about building software *with* AI agents. This section is for when the product *is* one: a model that calls tools, remembers a conversation, and acts for a user. It comes from making the [blueprint's](https://github.com/chuckconway/ai-agent-blueprint) agent work, and the code for each point is there.

### 13.1 Tools

- **The app decides whose data a tool touches, never the model.** Fill in the user ID from the login and leave it out of what the model sees. If the model can set it, a prompt can make it choose someone else.
- **Declare what each tool does to the world:** read, reversible, or irreversible. Have no default, so nobody can add a tool without deciding.
- **Don't send raw exceptions to the model.** They can hold keys, queries, or other users' data. Log the real error, and give the model a short message it can explain.
- **Limit the calls and time per turn.** Ours stops after 20 tool calls or 5 minutes.

```python
@tool("delete_invoice", "Permanently delete one of the user's invoices.", effect=ToolEffect.IRREVERSIBLE)
async def delete_invoice(user_id: UserId, number: str) -> str:  # the app fills in user_id
    ...
```

### 13.2 Irreversible Actions

**Let the model ask, and the user decide.** An instruction like "confirm before deleting" isn't a safeguard, and neither is a `confirm=true` parameter: the model fills it in itself.

1. The model gets a stand-in for the tool. It stores the request and replies "waiting for the user".
2. The user sees a card with the action and its exact arguments. Typing "yes" doesn't count.
3. Clicking Confirm runs exactly what the card showed, at most once. Claim the request in the database before running it, so a double click can't run it twice.
4. Be honest about the outcome. If the tool timed out or crashed, it may have worked. Say so, and don't retry by yourself.
5. Tell the model what happened, so it can answer "did that work?"

### 13.3 Prompt Caching

Providers charge much less for the part of a request that matches an earlier one, counted from the start. One changed character makes everything after it full price again. Nothing fails when that happens, so you find out from the bill.

- **Nothing that changes goes in the system prompt:** no date, name, or ID. Give the model a tool to look it up.
- **Send the same tools in the same order every time.**
- **Drop old messages in blocks.** Removing one per turn changes the start of every request, so a long conversation is never cached. Ours drops 20 at a time.
- **Log cached tokens for every turn.** It's the only way to notice that caching broke.

### 13.4 Conversation History

- **The server owns the history.** The client sends a conversation ID and one message. If it sent the whole history, it could invent what the agent said.
- **Show the model what it did, not only what it said.** We sent back the text of earlier replies without the tool calls behind them. The agent looked up the time, answered correctly, and then told the user it had guessed and shouldn't be trusted. This happened in 8 of 8 test conversations with Claude Sonnet 5.5. A short note listing each reply's tool calls brought it to 0 of 8.
- **Don't hold a database connection while the model runs.** Store the question, call the model, then store the reply in a second transaction.
- **Keep partial replies.** People close tabs and providers fail. Save what arrived and mark it incomplete.

### 13.5 Testing Agents

You need two kinds of test, because they find different bugs:

| | Stand-in model | Real model |
|---|---|---|
| **Finds** | Broken plumbing: tools not passed on, lost messages, double runs, broken caching | Bad behavior: false claims, wrong tool, ignored instructions |
| **Run it** | On every PR. It's free and gives the same answer each time | After changing the prompt, the tools, the history, or the model |

**For the real model,** hold conversations of several turns, not single questions. Include the awkward parts: cancel an action, then ask whether it worked. Replies vary, so run the same conversation several times before and after a change, and compare the counts.

### 13.6 Frameworks

- **Keep the agent framework behind one interface,** and import it in one place. We upgraded ours without touching the rest of the app.
- **Pin its exact version.** Streaming behavior changes between releases.
- **Check what it sends.** Ours passed raw error text to the model by default, and would have treated `{braces}` in the system prompt as a template. Look at the actual requests once.
- **Check that the model still exists.** Providers retire them, and the blueprint's default had been.

---

## 14. Adoption Roadmap

Don't set everything up on day one. Here's a phased approach, ordered by impact-to-effort ratio.

### Phase 1: Foundation (Day 1-3)

**Set up these first — they provide immediate value with minimal effort:**

1. **Create `Agent.md`** — Start with the [starter template](#23-starter-template). Add your branching strategy, code style rules, and testing conventions. This immediately makes agent-assisted development more effective.

2. **Create `ci-checks.json`** — Define your checks. Start with just linting, formatting, and tests. Add more checks as you go.

3. **Set up the local CI runner** — Copy `scripts/ci_check_local.py` and adapt it for your project. The agent runs this before every commit via the commit skill.

4. **Set up the commit skill** — Create `skills/commit/SKILL.md` that invokes `ci_check_local.py --fix` before every commit. This is what enforces quality gates — no pre-commit hooks needed.

5. **Establish branching workflow** — Document your `dev` → `main` strategy. Start using worktrees if you have multiple developers or agents.

### Phase 2: Quality Gates (Week 1-2)

**Add these once the foundation is solid:**

6. **Add code health checks** — Set up `scripts/check_code_health.py` with radon and jscpd. Start with lenient thresholds and tighten over time.

7. **Create `.type-ignore-threshold`** — Count your current type ignores, set that as the threshold, and start ratcheting down.

8. **Set up remote CI** — Have your GitHub Actions / Gitea workflow run `ci_check_local.py`. Now local and remote CI are identical.

### Phase 3: Documentation & Learning (Week 2-4)

**Add these as your first bugs and architectural decisions accumulate:**

10. **Start `docs/lessons-learned/`** — Write your first lesson after your first non-trivial debugging session. The format will feel like overhead at first — it compounds quickly.

11. **Create `ARCHITECTURE.md`** — Document your package map and import boundaries. Add per-system architecture docs as systems grow complex.

12. **Set up the code review skill** — Create reviewer personas. Start with correctness and testing; add security and adversarial later.

### Phase 4: Advanced Tooling (Month 2+)

**Add these when the project is mature enough to benefit:**

13. **Set up quality delta** — Implement the PR regression check. This is powerful but requires enough code to have meaningful metrics.

14. **Set up Serena** — Configure the MCP server for semantic code navigation. Most valuable when the codebase is large enough that grep isn't sufficient.

15. **Set up the brainstorming skill** — Implement scope-adaptive brainstorming with Lightweight/Standard/Deep tiers.

16. **Add dead code detection (vulture)** — Create the whitelist, add to CI.

17. **Add unused dependency detection (deptry)** — Add to CI.

18. **Create operational skills** — Local development, database operations, deployment skills as your infrastructure needs grow.

### What to Skip

Not everything in this playbook will apply to every project:

- **Gitea CI CLI** — Only if you use self-hosted Gitea
- **Kubernetes deployment skill** — Only if you deploy to Kubernetes
- **Serena memories** — Only if you use Serena
- **SAQ-specific patterns** — Adapt to your task queue (Celery, Dramatiq, etc.)
- **Expand/contract migrations** — Only if you need zero-downtime deployments

### The One Thing That Matters Most

If you take only one thing from this playbook, make it this: **local CI = remote CI**. Define your checks in one place (`ci-checks.json`), run them locally before pushing, and run the same checks remotely. Then make sure one of them [starts the app and uses it](#16-prove-it-works). Everything else builds on that foundation.

---

## Appendix A: Tool Reference

| Tool | Purpose | Install |
|------|---------|---------|
| **uv** | Python package manager | `curl -LsSf https://astral.sh/uv/install.sh \| sh` |
| **ruff** | Python linter + formatter | `uv add ruff --dev` |
| **mypy** | Python type checker | `uv add mypy --dev` |
| **radon** | Code complexity metrics | `uv add radon --dev` |
| **vulture** | Dead code detection | `uvx vulture` (no install needed) |
| **deptry** | Unused dependency detection | `uvx deptry` (no install needed) |
| **jscpd** | Code duplication detection | `npx jscpd` (no install needed) |
| **Serena** | Semantic code navigation (MCP) | `uvx --from git+https://github.com/oraios/serena` |
| **gh** | GitHub CLI | `brew install gh` |
| **knip** | Unused JS/TS code detection | `npx knip` (no install needed) |

## Appendix B: File Inventory

When setting up a new project, create these files:

```
project-root/
├── Agent.md                          # Project constitution
├── ARCHITECTURE.md                    # Package map and import rules
├── ci-checks.json                     # CI check definitions (single source of truth)
├── .type-ignore-threshold             # Hard ceiling for type suppressions
├── vulture_whitelist.py               # Dead code false positive suppressions
├── .mcp.json                          # MCP server configuration (Serena)
├── env.example                        # Environment variable documentation
├── .claude/
│   ├── settings.local.json            # Agent permissions
│   └── commands/
│       └── commit.md                  # /commit command definition
├── skills/
│   ├── README.md                      # Skills overview
│   ├── commit/SKILL.md                # Commit workflow
│   ├── code-review/                   # Multi-persona review
│   │   ├── SKILL.md
│   │   ├── findings-schema.md
│   │   └── personas/*.md
│   └── brainstorming/SKILL.md         # Scope-adaptive brainstorming
├── scripts/
│   ├── ci_check_local.py              # Local CI runner
│   ├── check_code_health.py           # Code health metrics
│   ├── quality_delta.py               # PR quality regression check
│   └── check_migration_heads.py       # Alembic head validator
├── docs/
│   ├── SYSTEM_OVERVIEW.md             # High-level system documentation
│   ├── architecture/                  # Per-system architecture docs
│   ├── lessons-learned/               # Debugging knowledge base
│   │   └── README.md                  # Lesson index
│   └── plans/                         # Timestamped design documents
└── .github/
    └── workflows/
        ├── ci.yml                     # API CI/CD pipeline
        └── ci-ui.yml                  # UI CI/CD pipeline
```
