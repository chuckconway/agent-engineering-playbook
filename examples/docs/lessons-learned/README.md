# Lessons Learned

Captured knowledge from debugging, development, and production incidents.
Consult these before working in related areas.

| Lesson | Date | Summary |
|--------|------|---------|
| [Example: Default Timeout](TEMPLATE.md) | YYYY-MM-DD | Template for new lessons |

## When to Write a Lesson

Write a lesson when:
- A bug took significant investigation to diagnose
- The root cause was non-obvious or counter-intuitive
- The same mistake has been made more than once
- A library or integration behaves unexpectedly

Do NOT write a lesson for:
- Typos or trivial fixes
- One-off configuration issues
- Things already well-documented in library docs

## When to Promote to AGENTS.md

A lesson should become a rule in AGENTS.md when:
- The mistake has occurred more than once
- It involves a project-specific convention that isn't obvious
- Violating it causes production issues or hard-to-debug failures
