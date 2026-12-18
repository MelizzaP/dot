---
description: End-to-end story workflow, plan with atomic TDD commits, implement, draft PR, Obsidian capture
allowed-tools:
  - Bash
  - Read
  - Glob
  - Grep
  - Write
  - Edit
  - Agent
  - Skill
  - AskUserQuestion
  - TodoWrite
  - mcp__claude_ai_Linear__get_issue
  - mcp__claude_ai_Linear__list_issues
  - mcp__claude_ai_Slack__slack_search_public_and_private
  - mcp__claude_ai_Slack__slack_search_public
---

# Plan Story

End-to-end workflow: read a Linear story, plan atomic TDD commits, implement, open a draft PR, then capture everything in Obsidian.

## Input

$ARGUMENTS - A Linear ticket ID (e.g., `AI-672`) followed by your initial thoughts/prompt.

Example: `/plan-story AI-672 I think we should use GenServer for the supervisor tree and keep the state minimal`

## Global writing rules

These apply to ALL generated text throughout this command:

- NEVER use em dashes (the Unicode character). Use hyphens, commas, semicolons, or rewrite.
- No "This PR" preambles, no hedging, no AI slop
- Principal-engineer voice, terse, direct
- Tests are tablestakes: NEVER mention adding tests in commit messages, PR descriptions, or plans
- If there are no tests for a commit, explain why

---

## Phase 0: Workspace Detection

1. Check current branch: `git rev-parse --abbrev-ref HEAD`
2. Check tmux session: `tmux display-message -p '#S' 2>/dev/null`
3. If on `main` or `master`, or not in a tmux session, use `AskUserQuestion`:
   - "Run /linear-workspace first" (user needs to set up workspace)
   - "Continue anyway" (already in the right place, just on the wrong branch or outside tmux)
4. Capture the tmux session name and current branch for later phases.

## Phase 1: Context Gathering

1. Parse `$ARGUMENTS`. The first token matching `[A-Z]{2,}-\d+` is the story ID. Everything after it is the initial prompt.
2. If no story ID found, use `AskUserQuestion` to get one (or skip).
3. Fetch the story via `mcp__claude_ai_Linear__get_issue` with the identifier. Capture title, description, status, labels, project. If Linear MCP is unauthorized, warn and continue with whatever the user provided.
4. **Store the raw initial prompt text.** This exact text gets saved to Obsidian in Phase 5.
5. Spawn an Explore subagent via `Agent` to map the change surface area:
   - Search for files/modules relevant to the story
   - Identify existing patterns and conventions
   - Note technical constraints
   - Return a summary of relevant files, patterns to follow, and potential gotchas

## Phase 2: Planning

Using the Linear story, user prompt, and codebase exploration results, produce a plan.

### Plan format

Write to `plans/<story-number>-plan.md`:

```markdown
# [STORY-NUMBER]: [Story Title]

## Context
[Problem being solved, derived from Linear story + user prompt]

## Approach
[High-level strategy, 3-5 sentences]

## Commits

### 1. [STORY-NUMBER]: Short description
- Bullet describing what changes
- Another bullet
- If no tests possible, explain why

### 2. [STORY-NUMBER]: Next short description
- What changes

## Risks / Open Questions
- [Anything unresolved]
```

### Commit message rules

Every commit message in the plan uses this shape:

```
[STORY-NUMBER]: Short Description

- What changed, as bullets
- Why, when it is not obvious
```

Bullets are concise, use a colon or comma instead of an em dash, never mention adding tests, and explain why when a commit has none.

### Plan approval

Present the plan to the user via `AskUserQuestion`:
- "Approve plan"
- "Modify plan" (user provides changes)
- "Abort"

Iterate until approved.

## Phase 3: Implementation

For each commit in the approved plan, in order:

1. **Write test(s) first** (TDD). Follow existing test patterns in the codebase.
2. **Run tests.** Confirm the new test fails (red).
3. **Write implementation.**
4. **Run tests.** Confirm all pass (green).
5. **Run lint/format.** Auto-detect project type:
   - Elixir: `mix format` + `mix credo --strict`
   - Python: `ruff check --fix` + `basedpyright`
   - JavaScript/TypeScript: project-specific linter
6. **Commit:**
   ```bash
   git add -A
   git commit -m "[STORY-NUMBER]: Short description

   - bullet 1
   - bullet 2"
   ```

For complex commits, delegate to `Agent(subagent_type="developer")` with the full commit spec and codebase context.

**If tests fail after implementation:** attempt to fix (max 2 tries). If still failing, stop and use `AskUserQuestion` to discuss.

**If an unforeseen issue arises:** stop and use `AskUserQuestion`. Do not deviate from the plan without user approval.

## Phase 4: Draft PR

Push the branch (`git push -u origin HEAD`), then run the `/pr-description` flow via the Skill tool (`pr-description`), passing the Linear story, the user's initial prompt, and the commit history so its Context proposal starts from them. It handles pre-flight checks, the Changes and Testing subagents, the reviewer pass, user approval, the title, and `gh pr create --draft`. Capture the PR URL it returns for Phase 5. The PR stays in draft; marking it ready and labeling it is on you once review wraps up.

## Phase 5: Obsidian Capture

Two insertions into today's daily note.

### Step 1: Top of Mind (story + PR link)

1. Get today's date: `date +%Y-%m-%d`
2. Read the daily note: `~/Documents/melissanotes/dailies/YYYY-MM-DD.md`
   - If it doesn't exist, run `obsidian daily:read` to trigger creation from template, then read the file.
3. Find the `## Top of Mind` section.
4. Search for an existing TODO referencing the story number (line containing `[[STORY-NUMBER]]` or just `STORY-NUMBER`).
5. **If found:** use `Edit` to insert an indented sub-item on the next line:
   ```
       - PR: <PR_URL>
   ```
6. **If not found:** use `Edit` to insert a new TODO before the next `##` header after Top of Mind:
   ```
   - [ ] [[STORY-NUMBER]] - <Story Title>
       - PR: <PR_URL>
   ```

### Step 2: Prompts section (full initial prompt)

1. Check if `## Prompts` section exists in the daily note.
2. **If not:** use `obsidian daily:append` to add:
   ```

   ## Prompts

   ### [[STORY-NUMBER]] - <Story Title>
   <full initial prompt text>
   ```
3. **If exists:** use `Edit` to append the new entry at the end of the Prompts section:
   ```

   ### [[STORY-NUMBER]] - <Story Title>
   <full initial prompt text>
   ```

## Error Handling

| Scenario | Action |
|----------|--------|
| Linear MCP unauthorized | Warn, continue with user-provided context |
| On `main`/`master` with no workspace | Offer `/linear-workspace` setup |
| `gh pr create` fails | Print error + assembled body for manual submission |
| Tests fail during implementation (2 tries) | Stop, ask user |
| Daily note missing | Create via `obsidian daily:read`, then proceed |
| Subagent returns empty | Stop before PR create, report which section failed |
