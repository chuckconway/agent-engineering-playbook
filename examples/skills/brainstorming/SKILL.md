---
name: brainstorming
description: "Use before creative work — creating features, building components, adding functionality, or modifying behavior. Scales the process to the size of the task."
metadata:
  version: "2.0"
---

# Scope-Adaptive Brainstorming

Find out what the user wants, and why, before building. When you understand the why, you can make the small decisions the way they would.

**Skip this skill when the request already says everything that matters,** such as "fix this typo" or "make the icon blue". Do it and say what you did.

<HARD-GATE>
For everything else, don't write product code until the user has approved the design. Reading and exploring are fine.
</HARD-GATE>

## Phase 0: Explore, Then Pick a Tier

Read the code the request touches until you can explain how it works today. Never ask what the project or the conversation already answers.

Then pick a tier, and say which one and why in one line. The user can change it. If the work turns out larger, say so and move up.

| Tier | Signal | Examples |
|------|--------|----------|
| **Lightweight** | Single file/component, well-bounded, low ambiguity | Add a button, rename a field, add a column to a table |
| **Standard** | Normal feature, some decisions, touches multiple files | New API endpoint, new UI feature, add a background task |
| **Deep** | Cross-cutting, strategic, highly ambiguous, multiple subsystems | New domain package, auth redesign, data model restructuring |

Ask yourself at every tier: Is this a real problem? Does it already exist in the code? Is there a simpler way to see it? What happens if we do nothing? Raise it if an answer suggests a different task.

## Lightweight

1. Say what you'll change, where, and any edge cases, in a few sentences
2. Build it once the user agrees

## Standard

1. **Find out why.** If the user hasn't said, ask that first, as an open question without suggested answers
2. **Lay out 2-3 real approaches** with trade-offs, and recommend one. If only one makes sense, say why
3. **Play the design back in short parts** as each becomes clear, and ask what's wrong or missing. Keep apart what the user said and what you filled in
4. **Write the design doc** to `docs/plans/YYYY-MM-DD-<topic>-design.md` (see below)
5. **Ask for approval of what's new.** List only the decisions and risks the user hasn't seen yet, not the whole document
6. Plan the implementation

## Deep

The same steps, with more exploration and these additions:

- **Split it first** if the request covers several independent systems. Each gets its own design
- **Cover** architecture, data flow, error handling, testing, migration, and rollback
- **Look ahead:** what should this make possible in 6-12 months, and what else does it affect?

## Asking Questions

- **Ask only when the answer changes what gets built** and neither the request nor the code has it. Otherwise decide, give your reason, and carry on. The user can correct you
- **One question per message,** and say what the answer would change
- **Once you know the why, name the choices.** Describe each one, what it costs, and which you'd pick
- **Say your defaults out loud.** The user can't reject one they never heard
- **Leave out what isn't needed**

## The Design Doc

Four sections are required. Add others as the task needs them.

1. **Original intent** — the request in the user's words, and why
2. **Non-goals** — what this leaves out on purpose
3. **Acceptance criteria** — results someone can observe. When all are true, stop building
4. **Validation** — how each criterion will be proven: a test, a check, or a manual step
