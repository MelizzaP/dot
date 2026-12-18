---
name: work-intake
description: Triage incoming work, prepare or resume the morning PR queue, draft replies to Slack requests, or recheck commitments. Use for deciding what needs the user's attention, not for performing a code review or rendering the morning brief.
---

## Read a bounded batch

Use supplied snapshots as of their stated times. For live requests, use the work profile from `workday_scope`. Read only the selected channel IDs, time range, and repositories. Recheck unresolved sources from the last handoff even if the parent is older than the new window.

1. Confirm the work Slack identity with `slack_slack_read_user_profile` for self. Page `slack_slack_read_channel` from the last complete check or the requested start. For a first run without a range, ask for a starting point. Follow `next_cursor` to exhaustion.
2. For each relevant thread call `slack_slack_read_thread` with the channel and **parent** timestamp. Keep timestamps as strings. Preserve the specific ask's timestamp and permalink. Read all replies before deciding. For older public parents, supplement history with `slack_slack_search_public` scoped to `in:<#CHANNEL_ID> is:thread` and the same time range. Search hits are leads, never proof of complete coverage.
3. Match the work GitHub login with `github_get_me` before any GitHub search. Check linked PRs in the configured repositories via `github_pull_request_read` with `get` and all pages of `get_reviews`. Only when requested, add direct requests with `github_search_pull_requests` per configured repo using `repo:OWNER/REPO is:open user-review-requested:@me`. Check `incomplete_results`. A title, PR creation date or last edit is not a review-request time.
4. On an account mismatch, inaccessible page, missing timestamp or conflicting update, mark the affected evidence unknown. Keep the last verified obligation and original age. State the gap. Never move a failed source's checkpoint forward or report an all-clear for it.

## Decide what the user owes

Keep one fact per distinct action. A PR and an RFC in the same message are two actions. Merge a repeated review across channels by repository, PR number and round. Retain the earliest reliable ask and its sources. Link to evidence or use the supplied fixture references. Do not manufacture URLs.

- A personal assignment, a direct ask, or a confirmed duty is for the user. Keep "anyone?" requests shared unless claimed. Drop FYIs. Acknowledging an ask does not accept it. Track explicit promises, agreed deadlines and who owes the next reply separately.
- For a PR, check open, draft, closed or merged status. Match submitted reviews to the user's login, submission time, review state and revision. Count substantive feedback, including requested changes. Exclude pending, dismissed, automated or other reviewers' submissions. A new commit or another tag doesn't start a new round. Look for an explicit request after prior feedback on a revision.
- For a project question, identify the decision, the blocker and the cutoff. If unclear, draft one question. For an RFC, identify the requested section, feedback and decision date. Keep both out of the PR batch.
- Only recommend switching when the user is needed before the next check-in and waiting has a concrete cost. Name the work that would slip. Offer a draft asking for cover or a priority decision. Repeated pings alone don't change priority.

## Pass evidence to the calculator

- Build `request.asks` with the original `ref`, `action`, `audience`, known `at`, and links. Use `pr: "owner/repo#number"` for a review or `kind: "rfc"`, `"project"` or `"other"` for another ask. Set `requested_by` for a requester's deadline, `agreed_by` only for an accepted one, and `blocker` only for a verified consequence. Record an actual acknowledgment as `reply: {ref, at}`.
- Put GitHub status in `request.prs` keyed by the same PR. Encode the user's submitted feedback in the open PR's `reviews` list with `id`, `reviewer`, `at`, and `state` such as `approved` or `changes_requested`. For pasted evidence without a review ID use the source reference and submission time as a local key. Reserve `ask.resolved` for evidence of withdrawal or reassignment. Set `rerequest: true` on the later explicit ask.
- Use `coverage[source] = {through}` for a completed read and `{gap: reason}` for an incomplete one. For missing GitHub evidence also use `status: "unknown"` with a reason. Leave fictional sources out of live checkpoints. Refer to results by their `handoff.open_items` keys.

## Return the next decision

For the morning batch, use `work-focus` for availability. Omit `tasks` unless the user specified a session count. `workday_plan` sizes the queue as a single shared budget. Keep the original stop and eligible reviews on resume. New routine work and unfinished reviews carry over. A new blocker earns an explicit tradeoff, never a silent second batch.

Lead with any real cutoff, the stop time and how many sessions fit. Give each ready PR one line with its source and why it's next. Put later work in a short recheck line. `drafts` in the result means draft PRs. Omit empty groups. Show the full evidence only if asked.

Separate **needs a reply** from **needs a review**. Aim for acknowledgment at a Slack check-in within one business day and substantive feedback within one to two business days. These are personal targets. If a target is at risk, draft an update or suggest another reviewer. Keep replies unsent and follow-ups open until verified.

On "what changed?", show just changed decisions, at-risk promises, and coverage gaps. If nothing needs the user, give one scoped sentence. A missed source is never empty evidence.

At batch close, account for both `deferred` PRs and open `other` actions. Include RFC feedback, unanswered project questions, and outstanding promises in the recheck line even in a short reply. Use compact labels rather than dropping a category. End with the user's next action.
