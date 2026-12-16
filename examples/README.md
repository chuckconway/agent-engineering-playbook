# Playbook Examples

Copy-pasteable files for setting up the engineering process described in [../playbook.md](../playbook.md). Each file is a portable version — project-specific details have been replaced with placeholders marked `ADAPT`.

## Directory Structure

```
examples/
├── README.md                              # This file
├── ci-checks.json                         # CI check definitions (single source of truth)
│
├── scripts/                               # Quality and CI scripts
│   ├── ci_check_local.py                  # Local CI runner (reads ci-checks.json)
│   ├── check_code_health.py               # Code health metrics (MI, CC, SLOC, duplication)
│   ├── quality_delta.py                   # PR quality regression gate
│   └── check_migration_heads.py           # Alembic migration head validator
│
├── skills/                                # Agent skill definitions
│   ├── commit/
│   │   └── SKILL.md                       # Commit → push → PR → cleanup workflow
│   ├── code-review/
│   │   ├── SKILL.md                       # Multi-persona review orchestration
│   │   ├── findings-schema.md             # JSON schema for reviewer findings
│   │   └── personas/
│   │       ├── correctness.md             # Logic & edge case reviewer
│   │       ├── testing.md                 # Test coverage reviewer
│   │       ├── project-standards.md       # Convention compliance reviewer (ADAPT THIS)
│   │       ├── security.md                # Security reviewer (conditional)
│   │       └── adversarial.md             # Failure scenario reviewer (conditional)
│   └── brainstorming/
│       └── SKILL.md                       # Scope-adaptive brainstorming
│
├── config/                                # Configuration files
│   ├── mcp.json                           # Serena MCP server config (.mcp.json)
│   └── claude-settings.json               # Claude Code permissions (.claude/settings.local.json)
│
└── docs/                                  # Documentation templates
    ├── Agent.md                           # Starter Agent.md for a new project
    └── lessons-learned/
        ├── README.md                      # Lesson index template
        └── TEMPLATE.md                    # Individual lesson template
```

## How to Use

### Quick Start (Day 1)

1. Copy `docs/Agent.md` to your project root as `CLAUDE.md`, or the name your agent reads
2. Copy `ci-checks.json` to your project root, and delete the checks you haven't set up yet. A check whose script or tool is missing fails
3. Copy `scripts/ci_check_local.py` to `scripts/`
4. Copy `skills/commit/SKILL.md` to your project's skills directory — the agent uses this to run `ci_check_local.py --fix` before every commit

### Adding Code Health (Week 1)

5. Copy `scripts/check_code_health.py` to `scripts/`
6. Create `.type-ignore-threshold` with your current count
7. Update `ci-checks.json` to reference the health script

### Adding Skills (Week 2)

8. Copy the rest of the `skills/` directory (`code-review/`, `brainstorming/`) to your project root
9. Adapt `skills/code-review/personas/project-standards.md` to your conventions
10. Add skill references to your `Agent.md`

### Adding Quality Ratchet (Month 1)

11. Copy `scripts/quality_delta.py` to `scripts/`
12. Add quality delta to your CI workflow (PRs only)
13. Copy `scripts/check_migration_heads.py` if using Alembic

### Adding Lessons Learned

14. Copy `docs/lessons-learned/` to your `docs/` directory
15. Write your first lesson after your first non-trivial debugging session

## Files That Need Adaptation

These files contain `ADAPT` comments or project-specific placeholders:

| File | What to Change |
|------|---------------|
| `scripts/ci_check_local.py` | `REPO_ROOT`, `SRC_DIR`, `UI_SRC` paths |
| `scripts/check_code_health.py` | `SCAN_PATH`, `EXCLUDE_PARTS`, `DUPLICATION_AREAS` |
| `scripts/quality_delta.py` | `BASE_REF`, `NOQA_CEILING` |
| `scripts/check_migration_heads.py` | `MIGRATIONS_DIR` |
| `ci-checks.json` | Package names, directory paths |
| `config/mcp.json` | Absolute project path |
| `skills/code-review/personas/project-standards.md` | Your project's architecture rules |
| `docs/Agent.md` | Everything — this is your project's constitution |

## Dependencies

| Tool | Install | Used By |
|------|---------|---------|
| uv | `curl -LsSf https://astral.sh/uv/install.sh \| sh` | Scripts, CI |
| ruff | `uv add ruff --dev` | Lint, format, quality delta |
| mypy | `uv add mypy --dev` | Type checking |
| radon | `uv add radon --dev` | Code health (MI, CC, SLOC) |
| gh | `brew install gh` | PR creation |
| jscpd | `npx jscpd` (no install) | Code duplication |
| vulture | `uvx vulture` (no install) | Dead code detection |
| deptry | `uvx deptry` (no install) | Unused dependency detection |
| cloc | `npx cloc` (no install) | UI SLOC counting |
| knip | `npx knip` (no install) | Unused JS/TS code |
