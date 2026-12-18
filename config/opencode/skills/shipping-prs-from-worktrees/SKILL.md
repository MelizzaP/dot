---
name: shipping-prs-from-worktrees
description: Use for the Obsidian shipping checklist: record a Linear worktree, PR update, or confirmed merge; sync a stack; or answer what can ship next.
---

# Shipping PRs from worktrees

Use Git for checkouts, GitHub for PR state, and `## Top of Mind` in today's `melissanotes` daily note for delivery intent and dependencies. The source workflow and examples are in `Hatch/documentation/Shipping PRs from worktrees.md` in that vault.

## Route the request

| Event | Action |
| --- | --- |
| Worktree created | Verify the checkout, then upsert an `Open PR` task under the Linear story. |
| PR opened or updated | Verify the live PR, replace its placeholder, and refresh the shipping row. |
| Merge reported | Verify the merge in GitHub, record the squash SHA, then check the next PR. |
| Explicit sync | Reconcile today's tracked work with GitHub. Carry forward only unfinished work and needed dependency references from the preceding note, once. |

"What can I ship next?" is read-only. Report the next eligible PR first, then blockers and remaining order. A checklist entry records intent; only the user's request authorizes a merge. For an authorized merge, stack rewrite, or cleanup, read [the shipping procedure](references/shipping.md).

## Verify the worktree

When asked to provision a checkout, fetch `origin` and inspect `git worktree list --porcelain` in the owning repo. Reuse the checkout for the requested branch. For independent work, use the fetched remote default branch as the base. For a stack, use the preceding PR branch.

For a new branch, run the existing Fish function from the repo:

```sh
fish -c 'worktree-new --base "$argv[1]" "$argv[2]" "$argv[3]"' -- "$base" "$directory" "$linear_branch"
```

Use the Linear issue ID as the branch, with one numeric suffix for additional branches, such as `AI-123-0`. The directory name can be descriptive. If the local branch already exists without a checkout, add it under the primary checkout's sibling `*-worktrees` directory with `git worktree add -- "$path" "$branch"`. Verify the branch, checkout path, and base before recording them. Use the lookup key **owner/repo + branch** until a PR exists.

## Verify the PR and update its row

Use the full PR URL for every lookup. Obtain the current state, head SHA, intended base, reviews, and checks. For example:

```sh
gh pr view "$url" --json url,state,isDraft,baseRefName,headRefName,headRefOid,reviewDecision,mergeable,mergeStateStatus,statusCheckRollup,mergedAt,mergeCommit
gh pr checks "$url" --required
```

Read unresolved GitHub review threads separately. `Ready next` requires an open, non-draft PR on the right base, satisfied dependencies, current required approvals, no blocking threads or conflicts, and passing checks for the verified head. Include the app's relevant tests and builds even if the only GitHub required check is Helm. Recheck readiness after a push or a change in base. Report missing evidence as a blocker.

Use **owner/repo + PR number** as the identity once the PR exists, including across rebases and days. Retain the canonical URL, branch, target base, and worktree path when replacing the `Open PR` placeholder.

| Intent or state | Row |
| --- | --- |
| Reference | Plain PR link. |
| Review or test | Separate `Review` or `Test` task; keep it separate from delivery. |
| Delivery | Unchecked `Merge` task with the blocker and the next action. |
| Ready next | Unchecked `Merge` task with the verified head SHA. |
| Queued | Unchecked `Merge` task until GitHub reports `MERGED`. |
| Merged | Checked `Merge` task with the confirmed squash SHA. |
| Closed unmerged | Plain `Closed` or `Replaced by <link>` entry. Resolve what's required before closing the story. |

Use one row for a standalone PR. Put stack PRs under one Linear parent and record the order, including cross-repo work GitHub cannot infer. For example, one PR might require a web PR to merge **and** its fixture to be re-recorded and verified. Carry the fixture requirement forward and link to the earlier merge as context. Check the parent only after every required PR is confirmed merged, including those recorded in earlier notes. Refresh the next PR after a merge: GitHub can change its base or head and rerun checks.

## Commit a checklist update

Use [the daily-note writer](scripts/daily_note.py) for every checklist edit. It uses Obsidian's atomic update and rejects drafts based on stale text. Other sessions can collect evidence and hand it to the session applying the edit.

1. Resolve today's note with `obsidian vault=melissanotes daily:path`. Use a private scratch directory for the snapshot and draft.
2. Run `python3 <skill-dir>/scripts/daily_note.py read "$note" > "$scratch/before.md"`. Read `## Top of Mind`. If it appears twice, use the section containing the story or stack.
3. Prepare `"$scratch/after.md"` from the snapshot. Match by action and identity before adding a row. Reconcile duplicate merge rows, preserve separate review tasks, and leave the preceding note as history. A repeated event should produce the same checklist.
4. Run `python3 <skill-dir>/scripts/daily_note.py apply "$note" "$scratch/before.md" "$scratch/after.md"`. `updated` and `unchanged` are read-back verified. On a stale snapshot, re-read GitHub and today's note before preparing another edit. If Obsidian is unavailable, report the pending update and reconcile it on the next sync.

Report the changed row or confirmed merge and the next action. After the last merge, list shipped PRs and any follow-ups.
