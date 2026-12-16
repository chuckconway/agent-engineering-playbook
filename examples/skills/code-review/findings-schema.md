# Findings Schema

Every reviewer must return one JSON object (see [Response Format](#response-format)). Each entry in `findings` must include all required fields.

## Required Fields

```json
{
  "title": "string, max 100 chars — concise description of the issue",
  "severity": "P0 | P1 | P2 | P3",
  "file": "string — relative file path",
  "line": "number — primary line number",
  "why_it_matters": "string — what breaks, not what's wrong",
  "autofix_class": "safe_auto | gated_auto | manual | advisory",
  "confidence": "number, 0.0-1.0",
  "evidence": ["string — code-grounded evidence, min 1 item"],
  "pre_existing": "boolean — true if this issue existed before the diff"
}
```

## Optional Fields

```json
{
  "suggested_fix": "string — only if the fix is obvious and correct",
  "flagged_by": "string — which reviewer persona found this (added during merge)"
}
```

## Severity Definitions

| Level | Meaning | Action |
|-------|---------|--------|
| **P0** | Critical breakage, exploitable vulnerability, data loss | Must fix before merge |
| **P1** | High-impact defect in normal usage | Should fix before proceeding |
| **P2** | Moderate — edge case, perf regression, maintainability trap | Fix if straightforward |
| **P3** | Low-impact, narrow scope | Reviewer's discretion |

## Autofix Classification

| Class | Meaning |
|-------|---------|
| **safe_auto** | Local, deterministic fix. Can be applied automatically |
| **gated_auto** | Concrete fix exists but changes behavior/contracts. Needs approval |
| **manual** | Actionable work. Requires human judgment |
| **advisory** | Report-only. Surfaces risk for awareness |

## Confidence Calibration

| Range | Meaning |
|-------|---------|
| **0.80-1.00** | High — complete concrete scenario traceable from code |
| **0.60-0.79** | Moderate — one step depends on unconfirmable conditions |
| **Below 0.60** | Low — suppressed during merge. Don't report |

## Response Format

```json
{
  "findings": [{ /* finding objects */ }],
  "residual_risks": ["string — risks not captured as individual findings"],
  "testing_gaps": ["string — areas where test coverage is insufficient"]
}
```
