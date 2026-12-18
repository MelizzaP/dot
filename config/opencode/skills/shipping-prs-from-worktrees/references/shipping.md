# Authorized shipping actions

## Merge a PR

Resolve "ship it" to the single PR just identified. Ask if the target is ambiguous. Use the repo's shipping rules and active release restrictions. Immediately before the merge, re-read the target, base, and full `headRefOid` and confirm the readiness checks still apply. If the head changed, verify the new revision first. If the user authorized a specific SHA, ask before shipping a different one.

- **Ordinary PR:** `gh pr merge "$url" --squash --match-head-commit "$sha"`.
- **Merge queue:** Verify the queue's merge method is squash. Use the normal queue flow with the head check. Queue admission leaves the PR open.
- **Native GitHub stack:** Start with the lowest open PR. Selecting a higher PR also merges the open PRs below it. For a group merge, name every affected PR and get the user's authorization for that exact set. Follow [GitHub's stack merge procedure](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/merging-stacked-pull-requests). A direct API merge uses `PUT /repos/{owner}/{repo}/pulls/{number}/merge-async` with `sha`, `merge_action: default`, and `merge_method: squash`.

Confirm `MERGED`, the intended base, `mergedAt`, and the squash commit SHA before checking off a row. If GitHub is still processing or the PR is queued, record it as pending and report that result. Once confirmed, update the checklist and re-read the next PR's base, head, approvals, and checks.

## Rewrite a stack

"Push a squashed commit" authorizes the branch update, leaving the PR open. For an authorized stack rebase, record each remote head first, replay each child onto its new parent, verify `git range-diff` and repo checks, and push the rewritten refs together with `--atomic` and an explicit `--force-with-lease=<ref>:<original-sha>` per ref. Recheck CI and reviews after the push.

## Close out a story

Move the Linear issue to Done and clean up worktrees or branches only on request. Before authorized cleanup, check the exact checkout for tracked edits, untracked files, and unique changes. Compare the actual patch with what landed because squash merging changes commit IDs. Move any session out of that checkout, remove the clean worktree, and verify the requested local and remote refs.
