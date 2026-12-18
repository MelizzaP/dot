---
name: work-focus
description: Budget development tasks in Pomodoros, find a contiguous work or review window, or preserve and resume interrupted work. Use with work-intake for morning PR batches. A meeting lookup alone is not a focus plan.
---

## Choose the right request

- **Pause or interruption:** Immediately return one restart cue with the goal, work reference, last completed step and next action. Use the user's words. Missing Calendar data must never block a cue.
- **Budget only:** Suggest a session count per task with a concrete outcome per session. Honor supplied counts. Budget the PR queue as a group. Use `workday_plan` without reading Calendar.
- **Schedule or resume:** Recheck the requested period. Keep a supplied cue even if the timing is unknown. Offer the next usable window and the first action to take.

## Read availability

For a calendar request, take the zone, bounds and work calendar IDs from `workday_scope`. Use `gws-calendar_list_events` for each selected calendar. Request local ISO bounds in the named zone. Follow each `nextPageToken` as `pageToken`. Resolve offsets, all-day dates and exceptions to recurring meetings. A missing calendar, page or ambiguous occurrence means incomplete coverage.

Exclude cancelled events, self-declined invitations and entries explicitly marked free. Include busy, tentative and away intervals and protected breaks. A free focus event is not a hold. Reuse an identified busy hold only after checking the exact occurrence and all other conflicts. If Calendar is incomplete, present the budget alone or use an interval the user explicitly confirms is free. Never infer availability from a duration preference.

## Supply the constraints

For a budget, give `workday_plan` a `request` with `intent: "budget"`, `tasks` in order, and `minutes` if the user gave a total limit. Each task needs `name` and `sessions`. Mark a suggested count with `suggested: true`. When included, `outcomes` needs one entry per session. Supply `completed_in_set` only for progress the user reports. After a full set start at zero.

For calendar fit, use `intent: "focus"`. Pass known meetings as `availability: {"kind":"checked","busy":[...]}`. On a partial read also set `coverage.calendar` to `{"gap":"missing page"}` in that same call. A known meeting can shorten a batch even when you can't establish free time. If no data was available, use `{"kind":"unknown","reason":"..."}`. After a complete recheck send `coverage.calendar.through` with the check time.

Use `kind: "free"` with `start` and `end` for an interval the user confirmed. Use offset timestamps for these intervals. The helper applies coding buffers to checked events, not to confirmed usable time.

## Plan once

Call `workday_plan` with the evidence and latest handoff. A preview never spends time. For a morning PR batch prefer the first window that fits a whole focus-and-rest pair. Respect a shorter user limit. A future opening is a suggestion. When the user returns, keep the earlier stop if the meeting moves later. If a meeting moves earlier, shorten the window. Don't create a second block after closing.

For coding, look for one continuous opening after buffers. Don't add separate gaps. If the full task won't fit, show what fits, what carries, and a longer opening if available. Only propose moving a named meeting if removing it actually recovers the block. Leave calendar changes to the user.

## Show the budget

Report **task · sessions · focused minutes · calendar minutes including breaks**. Use the configured rhythm and the helper's results. Carry the cycle across tasks. Use the user's reported position or label the fresh-set assumption. The fourth long break replaces the short one. Keep breaks free of Slack and other work.

Distinguish the requested budget from the number of whole sessions that fit. If work fits without its break, say so. Keep a meeting cutoff separate from the suggested budget. A phone recheck is not a new allocation. Never run a timer, send reminders, or infer completed Pomodoros from the clock.
