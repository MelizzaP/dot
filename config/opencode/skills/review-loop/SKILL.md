---
name: review-loop
description: Review and fix a code change with two independent reviewers before human review.
metadata:
  opencode/autoinvoke: false
---

# Review loop

Coordinate independent reviews, serial fixes, and verification. Hand the result back
when both reviewers approve the same code snapshot, or when the loop needs a human.
This is a supervised skill, not a durable background controller.

## Roles and defaults

| Role | Agent | Model | Session lifetime |
| --- | --- | --- | --- |
| Sonnet reviewer | `review-loop-reviewer` | `amazon-bedrock/global.anthropic.claude-sonnet-4-6` | New each round |
| GPT-6 reviewer | `review-loop-reviewer` | `openai/gpt-6-astra` | New each round |
| Fixer | `general` | `openai/gpt-6-astra` | Resume across fixes |

The coordinator owns the run record and dispatches work. Only the fixer changes
product files. Reviewers have read-only permissions and receive no parent transcript.
Use the defaults unless the user requests another model. Resolve overrides through
the model catalog. If a required agent or model is unavailable, stop with that blocker
rather than substituting silently.

Use at most **four review rounds**, allowing at most three intervening fix passes.
One round includes two independent reviews and, if needed, one exchange of evidence.
Disagreement does not authorize extra rounds.

## 1. Establish the run

Read the repository's instructions and verification commands. Extract the agreed
requirements from the conversation into a short task brief. Include behavior,
scope, constraints, and acceptance criteria, not the conversation itself.
Ask only when an ambiguity would change the implementation.

Establish an immutable base commit. Honor an explicit base. Otherwise use the
merge-base with the established target branch, or `HEAD` for an explicitly
uncommitted-only review. If the target is unclear, ask instead of guessing.
Review the entire change from that base, including uncommitted and new files.

Find the Git directory with `git -C <repo> rev-parse --absolute-git-dir`.
Create a unique run directory under it:
`review-loop/<coordinator-session-id>-<unique-suffix>/`.
Keep the task brief, `state.json`, review reports, and check output there, outside
the code snapshot. Record the directory in the conversation.
Only this coordinator writes it. Use a different directory for another run.

Freeze copies of this `SKILL.md` and `scripts/snapshot.py` in the run directory's
`procedure/` subdirectory. Use those copies throughout this run, including resumes.
During self-review, the product skill and helper may be in the allowed edit scope;
their edits do not change the frozen procedure or helper driving the active run.

Persist `review-inputs.json` in the run directory as a JSON array of additional
repository-relative file paths, for example `["ignored/product.py"]`, or `[]`.
Include ignored product inputs explicitly. Paths must be unique and use `/`
without empty, `.` or `..` components. Directories, Git administrative files, and
paths or symlink targets outside the repository are rejected. Symlinks fingerprint
the link target text, not the target's contents; cover a reviewed target separately.
Keep all prior entries, including deleted paths.

Before dispatch, verify every product input supplied to or inspected by reviewers
is covered by `git ls-files --cached --others --exclude-standard` or the manifest.
Record the coverage check in the run directory. Add uncovered inputs to the
manifest before capturing the review snapshot. Newly discovered uncovered inputs
invalidate the current reviews and require a new snapshot and round.

Use the persisted manifest for **every** snapshot in this workflow:

```sh
python3 <run-dir>/procedure/snapshot.py --repo <repo> --manifest <run-dir>/review-inputs.json
```

The helper returns the repository root, Git directory, HEAD, and a fingerprint of
the index plus all tracked, non-ignored untracked, and manifest-listed files.
Manifest membership, file contents, modes, symlink targets, and missing entries
affect identity. Manifest order and JSON formatting do not. Unrelated ignored
outputs and run records remain excluded. It leaves the real index and working
tree unchanged. Conflicts, submodules, unreadable files, and
repositories without a commit are unsupported and block the run.

Initialize `state.json` with:

- Repository root, fixed base commit, task brief path, and allowed edit scope.
- Manifest path, coverage record, and frozen procedure and helper paths.
- Exact model IDs, maximum rounds, consumed rounds, phase, and fixer session ID.
- Initial and current snapshot fingerprints.
- Findings with stable IDs, originating reviewer, evidence, disposition, and reason.
- Review session IDs, report paths, verdicts, and their snapshot fingerprints.
- Required checks with command, snapshot fingerprint, exit code, and output path.

Use phases `reviewing`, `fixing`, `verifying`, `ready`, and `needs_human`.
Finding dispositions are `open`, `accepted`, `fixed_pending_review`, `resolved`,
`rejected`, and `disputed`. Preserve original findings when their status changes.
Persist each transition before dispatching the next phase.

Keep the repository exclusive to this run while it is active. Preserve existing
user changes. Do not stage, commit, reset, publish, or merge as part of this skill.
Unexpected external edits stop the run for reconciliation.

## 2. Review independently

Capture the round's snapshot. Increment and persist the consumed round count
**before** dispatch. Launch both reviewers concurrently with explicit model IDs,
omitting `sessionID` so both start fresh.

Give each reviewer:

- Repository root, fixed base commit, round number, and expected snapshot.
- The task brief's contents, repository instruction paths, and the full diff.
- Paths of changed and new files, with permission to inspect relevant callers and tests.
- The persisted manifest path; require reviewers to report inspected product paths
  outside Git enumeration and the manifest as uncovered inputs, with verdict `blocked`.
- The review contract below.

Keep earlier verdicts, the finding ledger, the fixer's rationale, and the other
reviewer's report out of this independent pass. Give both identical evidence.
Large diffs may be supplied as a read-only file instead of pasted into the prompt.

### Review contract

Inspect the cumulative change against the requirements and repository rules.
Trace plausible failures into relevant callers and tests. Report concrete defects,
regressions, security issues, or violated requirements. Treat unsupported stylistic
preferences as nonblocking observations. Tests alone do not establish correctness.

Return a compact report containing:

- Reviewer identity, expected snapshot, and `approve`, `changes_requested`, or `blocked`.
- Each finding's local ID, severity, file and line, failure scenario or violated rule,
  evidence, and suggested correction.
- Coverage limits, missing evidence, and nonblocking observations separately.

Approval means no unresolved blocking findings within the agreed scope.
Missing necessary evidence means `blocked`, not approval. Read code directly;
the coordinator runs commands and supplies requested command output.

### Collect the reports

Wait for both completion notifications. Do not poll or start fixing while a reviewer
is active. Save each report verbatim and check that it contains the required fields.
Missing, interrupted, or malformed reviews do not count as approval.
Provider errors or an unusable report set `needs_human`; record the error and stop.
Recompute the snapshot after both finish. A mismatch invalidates both reports.

## 3. Exchange evidence and reconcile

After both independent reports are saved, merge findings by failure cause and
assign stable IDs. Share the merged findings, earlier dispositions, and relevant
verification evidence with both reviewers in their existing round sessions.
Ask them to verify closure of earlier findings and assess disputed claims from code.
This is the one permitted exchange for this round.
For a `blocked` verdict, obtain the requested evidence before this exchange and
confirm the snapshot is unchanged. If necessary evidence remains unavailable or
either reviewer remains blocked afterward, set `needs_human` and stop.

Retain a reviewer's original approval only if this exchange is unnecessary.
Otherwise collect a new verdict from each reviewer for the same snapshot.
A fixer's claim that an issue is resolved is never a review verdict.

Accept supported defects for fixing. Mark a finding rejected only when both
reviewers accept the evidence for rejection. Mark an earlier fix resolved only
after both reviewers have had the evidence and raised no remaining objection.
If a material disagreement survives the exchange, or a resolution requires a
product or architectural decision outside the brief, set `needs_human` and stop.
Do not decide by majority or pressure either model to agree.

## 4. Fix serially

If accepted findings remain and another review round is available, set `fixing`
and launch or resume the single fixer. Supply the task brief, repository instructions,
current snapshot, accepted findings with evidence, allowed edit scope, and check commands.

Ask it to make the smallest supported corrections, add regression coverage where
useful, run required checks, and report changed files, finding IDs addressed, commands,
exit codes, and evidence paths. It may investigate a finding before editing.
If the finding is wrong or requires a scope change, return the evidence to the
coordinator instead of inventing a fix. It must not launch other writers, modify
the review record or frozen procedure, weaken checks, or change the agreed requirements.
Editing the product copy of this skill requires explicit allowed edit scope.

Wait for completion before dispatching reviews. Inspect the actual diff and check
output. Mark attempted fixes `fixed_pending_review`, discard both approvals, and
extend the manifest for new review inputs introduced by the fix. Retain prior
entries even when files were deleted. Repeat the coverage check and capture a
new snapshot. Resume at step 2.

If the fixer cannot finish, produces no progress, changes unrelated work, or consumes
the remaining budget without a reviewable result, set `needs_human`.
On round four, report remaining findings without starting an unreviewable fix pass.

## 5. Verify and hand off

When both reviewers approve, set `verifying`. Run the repository's required checks
on that snapshot, or reuse recorded successful runs for that exact snapshot.
Include the checks required by the cumulative change, not just the last fix.
For `hatch-agent-service`, follow its `AGENTS.md`, including persistence integration
checks when applicable.

Capture the fingerprint before and after checks and again before handoff.
Any code change invalidates both approvals and check results. Generated source
changes require another review round if budget remains. Missing prerequisites,
failed checks, or exhausted budget produce `needs_human`, never `ready`.
Do not waive a failing check because it appears unrelated; report the distinction.

Set `ready` only when:

- Both final verdicts approve the identical current fingerprint.
- All blocking findings are resolved or jointly rejected with evidence.
- Required checks succeeded on that fingerprint.
- No reviewer or fixer is still running.

Return the status, models and rounds used, final fingerprint, checks, important
fixes, rejected findings with reasons, remaining uncertainties, and run directory.
Keep the chat summary short; link the record for detail. Human review is still next.

## Resume

On an explicit resume or coordinator compaction, read the saved brief and state
and the frozen procedure instead of reconstructing the run from chat. Reuse the
original base, consumed budget, frozen helper, and persisted manifest. Missing
manifest or frozen copies require `needs_human`; do not recreate them from current
product files. Recompute the fingerprint and reconcile pending child sessions before
dispatching anything. Never duplicate a live fixer.

After an interruption, a changed snapshot or unknown child status requires
`needs_human`; do not assume the edits were the expected fix. Persisted approvals
are valid only for their recorded fingerprint. If the fixer session is unavailable
but the run is otherwise reconciled, replace it using the brief and finding ledger.
