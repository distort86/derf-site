---
name: derf-issue-learn
description: Record a verified lesson from one DERFBand/derf-site issue run and fold repeated lessons into the worker and audit skills. Use after an issue worker finishes, after CI fails, or when a merged fix leaves its issue open.
---

# Learn from one issue run

The worker and the audit keep a fixed bar. This skill adds only what a finished run proved the bar missed.

## Where the notes live

- Canonical skills: `/Users/alexey.dobrov/derf-site/.cursor/skills/derf-issue-worker/SKILL.md` and `/Users/alexey.dobrov/derf-site/.cursor/skills/derf-issue-audit/SKILL.md`
- Accepted lessons: `/Users/alexey.dobrov/derf-site/.cursor/skills/derf-issue-learn/lessons.md`
- One inbox note per run: `/Users/alexey.dobrov/derf-site/.cursor/skills/derf-issue-learn/inbox/issue-<number>.md`

Issue workers write only the inbox note. They do not edit `SKILL.md` or `lessons.md`. Parallel runs would overwrite each other.

## Inbox note

Write the note after the pull request, or after `BRANCH_PUSHED` / `NO_PULL_REQUEST`. One note per issue. Replace an earlier note for the same issue.

```markdown
# Issue <number>
- Outcome: pull request URL, BRANCH_PUSHED, or NO_PULL_REQUEST
- Miss: the skill sentence that was absent or wrong, or `none`
- Evidence: the failing check, the audit finding, or the issue sentence the run missed
- Proposed rule: one sentence the next run should follow, or `none`
```

A miss is a verified failure: a check failed, the audit found a defect the skill did not name, the plan contradicted the issue, or the same class of defect already appears in `lessons.md`. "Could have been nicer" is not a miss.

## Fold lessons

The watcher, not the issue worker, folds notes.

1. Read every inbox note and `lessons.md`.
2. Keep a proposed rule only when the evidence is a real check, a cited finding, or a repeated miss.
3. Append the accepted rule to `lessons.md` with the issue number and the date.
4. When the same rule is accepted from two different issues, add that sentence to the worker skill or the audit skill, whichever owns the miss. Copy the same change into `agents/derf-ticket-runner/bot/skills/issue-worker.md` and `issue-audit.md` when those files exist.
5. Do not weaken the bar. Do not delete an existing rule. Do not add a rule that only restates a sentence already in the skill.
6. After folding, leave the inbox note in place and mark it `folded`.

The next worker reads `lessons.md` before it plans.
