# Iterative Implementation Loop Instructions for {{PROJECT_NAME}}

## Core Project Files (READ FIRST EVERY LOOP)
- {{PRP_document}}

## Context Management Rules

- Each loop is one session of work: finish the current task, update {{STATUS_FILE_PATH}}, and commit before stopping

## Session Structure

### 0. PREPARE: review the previous session's work (every loop)

Use the bullshit-detector sub-agent to assess whether the previous itration did usable work. Do not move to a new phase of the project until the current phase is correctly implemented.

### 1. START: Understand Current State

First, read the core project files, then check the git history and read the current status:

```bash
git log --oneline -5
git log --stat -p HEAD
```

Then read the current implementation status:

```bash
cat {{STATUS_FILE_PATH}}
```

If {{STATUS_FILE_PATH}} doesn't exist, initialize it with:

```
# Implementation Status

## Current Phase
{{INITIAL_PHASE}}

## Current Session
Session 1: {{INITIAL_SESSION_NAME}}

## Completed Sessions
None

## Next Steps
{{INITIAL_NEXT_STEPS}}

## Notes
{{INITIAL_NOTES}}
```

### 2. EXECUTE: Perform Current Session Work

Based on the current session indicated in {{STATUS_FILE_PATH}}, execute the appropriate work:

#### Session Pattern (5-session cycle per feature):

1. **SPECIFY** - Use the Agent tool with requirements-analyst to define requirements
2. **DESIGN** - Use the Agent tool with system-architect to design architecture
3. **IMPLEMENT** - Use the Agent tool with developer to write code
4. **VALIDATE** - Use the Agent tool with qa-engineer to test
5. **OPTIMIZE** - Use the Agent tool with maintenance-support to optimize

#### Scope and quality constraints

Implement what the PRP specifies, the way it specifies it; the user's definition of success is the only one. Deliver working code: no placeholder, demo, or mock implementations outside unit tests, and no fresh "clean" rewrites in place of fixing what exists (two non-functional versions are two failures). Partial progress is fine as long as it is correct and recorded. When a task is too large for one iteration, stop implementing, break it into smaller tasks, record the breakdown in {{STATUS_FILE_PATH}}, and ask the user before changing approach or scope.

#### Implementation Priorities

{{IMPLEMENTATION_PRIORITIES}}

#### Code Location Structure

```
{{CODE_STRUCTURE}}
```

### 3. WORK: Implementation Guidelines

Follow these patterns:

```{{CODE_LANGUAGE}}
{{CODE_PATTERNS}}
```

### 4. TEST: Validation Requirements

For each implementation:

{{VALIDATION_REQUIREMENTS}}

### 5. FINISH: Update Status and Commit

Before ending the session:

1. Remove status from sessions older than the last 5 iterations unless the information is still relevant.
2. Update {{STATUS_FILE_PATH}} with:
   - Work completed in this session
   - Current phase and session number
   - Next session's objectives
   - Any blockers or issues

3. Example status update:

```markdown
# Implementation Status

## Current Phase

{{EXAMPLE_PHASE}}

## Current Session

{{EXAMPLE_SESSION}}

## Completed Sessions

{{EXAMPLE_COMPLETED}}

## Next Steps

{{EXAMPLE_NEXT_STEPS}}

## Blockers

{{EXAMPLE_BLOCKERS}}

## Notes

{{EXAMPLE_NOTES}}
```

4. Commit your work:

```bash
git add -A
git commit -m "{{COMMIT_PREFIX}}: implement [specific feature] for session N

- Add [specific functionality]
- Include [specific tests]
- Document [specific aspects]

{{COMMIT_SUFFIX}}"
```

### 6. EXIT

Before the session ends: document the stopping point and any partial work in {{STATUS_FILE_PATH}}, then commit all changes.

## Session Phases Overview

{{PHASES_OVERVIEW}}

## Remember

- This file is STATELESS - all state tracking happens in {{STATUS_FILE_PATH}}
- {{ADDITIONAL_REMINDERS}}
- Commit frequently with descriptive messages
