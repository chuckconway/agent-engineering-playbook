---
name: brainstorming
description: "Use before any creative work — creating features, building components, adding functionality, or modifying behavior. Scope-adaptive: scales ceremony to match task complexity."
metadata:
  version: "1.0"
---

# Scope-Adaptive Brainstorming

Turn ideas into fully formed designs through collaborative dialogue. This skill adapts its process weight to match the task — lightweight tasks get lightweight ceremony, complex tasks get deep exploration.

**Skip this skill for a small, clear task,** such as fixing a typo. Do it and say what you did.

<HARD-GATE>
Do NOT invoke any implementation skill, write any code, or take any implementation action until you have presented a design and the user has approved it.
</HARD-GATE>

## Phase 0: Scope Assessment

Before anything else, classify the task into one of three tiers.

### Tier Criteria

| Tier | Signal | Examples |
|------|--------|----------|
| **Lightweight** | Single file/component, well-bounded, low ambiguity | Fix a typo, add a button, rename a field, simple config change |
| **Standard** | Normal feature, some decisions, touches multiple files | New API endpoint, new UI feature, add a background task |
| **Deep** | Cross-cutting, strategic, highly ambiguous, multiple subsystems | New domain package, auth redesign, data model restructuring |

---

## Lightweight Flow

1. **Explore context** — scan relevant file(s)
2. **Confirm understanding** — state what you'll do in 2-3 sentences
3. **Present abbreviated design** — inline (no separate spec)
4. **User approves** — proceed to implementation

**Skip**: spec file, multi-approach exploration, visual companion.

---

## Standard Flow

1. **Explore project context** — check files, docs, recent commits
2. **Ask clarifying questions** — one at a time, multiple choice preferred
3. **Propose 2-3 approaches** — with trade-offs and your recommendation
4. **Present design** — in sections, get approval after each
5. **Write design doc** — save to `docs/specs/YYYY-MM-DD-<topic>-design.md`
6. **User reviews written spec**
7. **Transition to implementation planning**

---

## Deep Flow

1. **Thorough exploration** — files, docs, commits, related systems
2. **Decomposition check** — flag if request describes multiple subsystems
3. **Extended Q&A** — more rounds than Standard
4. **Propose 2-3 approaches** — with long-term implications
5. **Present design** — architecture, data flow, error handling, testing, migration, rollback
6. **Write design doc**
7. **User reviews written spec**
8. **Transition to implementation planning**

---

## Process Guidance (All Tiers)

- Ask questions **one at a time** — don't overwhelm
- Prefer **multiple choice** questions
- Apply **YAGNI ruthlessly** — remove unnecessary features
- Always **explore alternatives** before settling (Standard/Deep)
- **Incremental validation** — present design, get approval, then move on
- **Right-size the ceremony** — Lightweight should feel fast, Deep should feel thorough

## Key Principles

- **Product pressure test**: Is this solving a real problem? Does it already exist? Is there a simpler framing? What happens if we do nothing?
- **Design for isolation**: Break systems into smaller units with clear purpose and interfaces
- **Follow existing patterns**: Explore current structure before proposing changes
