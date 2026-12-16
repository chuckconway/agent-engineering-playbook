---
name: persona-review
description: "Multi-persona code review with parallel specialized reviewers and structured findings. Dispatches correctness, testing, and project-standards reviewers (always-on) plus conditional security and adversarial reviewers."
metadata:
  version: "1.0"
---

# Multi-Persona Code Review

Dispatch specialized reviewer agents in parallel, merge their structured findings, and present a unified report. Each reviewer focuses on what it's best at, with explicit "don't flag" boundaries to prevent overlap.

## When to Request Review

**Mandatory:**
- After completing a major feature
- Before merge to main/dev

**Optional but valuable:**
- When stuck (fresh perspective)
- Before refactoring (baseline check)
- After fixing a complex bug

## Stage 1: Scope Detection

Resolve the diff range to review.

```bash
BASE_SHA=$(git merge-base origin/dev HEAD)
HEAD_SHA=$(git rev-parse HEAD)
git diff --stat $BASE_SHA..$HEAD_SHA
git diff $BASE_SHA..$HEAD_SHA
```

## Stage 2: Intent Summary

Write a 2-3 line summary of what was implemented and why. This shapes reviewer focus.

## Stage 3: Reviewer Selection

### Always-On Reviewers (every review)

| Reviewer | Focus |
|----------|-------|
| **correctness** | Logic errors, edge cases, state bugs, error propagation |
| **testing** | Coverage gaps, weak assertions, brittle tests |
| **project-standards** | AGENTS.md compliance, architecture rules, naming conventions |

### Conditional Reviewers

| Reviewer | Trigger | Focus |
|----------|---------|-------|
| **security** | Diff touches auth, payments, external APIs, user input, data mutations | Injection, secrets, access control, data exposure |
| **adversarial** | Diff has >= 50 changed non-test lines OR touches auth/payments/data | Failure scenarios, assumption violations, cascade failures |

## Stage 4: Dispatch Reviewers

Dispatch each reviewer as a **parallel Agent subagent** (read-only). Each gets:
1. The persona prompt from `personas/<name>.md`
2. The findings schema from `findings-schema.md`
3. The intent summary and diff

## Stage 5: Merge Findings

1. **Validate** — Reject findings that don't match the schema
2. **Confidence gate** — Suppress findings with confidence < 0.60
3. **Deduplicate** — Fingerprint by file + line bucket (+-3) + title
4. **Separate pre-existing** — Issues that existed before this diff
5. **Sort** — By severity (P0 first) -> confidence -> file -> line

## Stage 6: Present Report

### Strengths
What's well done — with file:line references.

### Issues (by priority)

- **P0 Critical** — Must fix before merge (bugs, security, data loss)
- **P1 High** — Should fix (defects in normal paths, architecture problems)
- **P2 Moderate** — Fix if straightforward (edge cases, perf, maintainability)
- **P3 Low** — Your discretion (narrow scope, style, optimization)

Each issue includes: title, file:line, why it matters, confidence, evidence, suggested fix (if obvious), flagged by.

### Pre-Existing Issues
Separated to reduce noise.

### Assessment
**Ready to merge?** Yes / No / With fixes — 1-2 sentence reasoning.
