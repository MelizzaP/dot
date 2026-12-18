---
name: rewind
description: |
  Conceptually rewind the conversation state. Creates a checkpoint of current state, then
  provides context for continuing from an earlier point. Keywords: rewind, undo, go back,
  previous state, rollback, undo changes, step back, earlier state.
allowed-tools: Bash, Read, Write, Grep, Glob
user-invocable: true
---

# Rewind - Return to Earlier State

Conceptually rewind the conversation to a previous point by creating a context restoration point.

## Usage

```
/rewind <n>
```

- **n** (required): Number of conceptual "steps" or checkpoints to go back

## What this does

Claude Code's built-in /rewind restores conversation and file state from its own checkpoints; use that for an actual rewind. This skill is a git-and-notes bookmark: it (1) auto-checkpoints the current state, (2) lists saved checkpoints so you can pick the nth most recent, (3) loads that checkpoint's context, and (4) can check out its git SHA.

## Execution Steps

### Step 1: Validate Input

```bash
# Ensure n is a positive integer
if ! [[ "$1" =~ ^[0-9]+$ ]] || [[ "$1" -eq 0 ]]; then
    echo "Error: Please provide a positive number (e.g., /rewind 3)"
    exit 1
fi
```

### Step 2: List Recent Checkpoints

Show the user what checkpoints are available:

```bash
$CLAUDE_CONFIG_DIR/skills/checkpoint/scripts/checkpoint-manager.sh list
```

### Step 3: Auto-checkpoint Current State

Before any rewind operation, save the current state:

```bash
# Generate auto-checkpoint name based on current context
$CLAUDE_CONFIG_DIR/skills/checkpoint/scripts/checkpoint-manager.sh create \
    "pre-rewind-$(date +%H%M%S)" \
    "Auto-checkpoint before rewind operation" \
    "User initiated /rewind $n" \
    true
```

### Step 4: Identify Target State

If rewinding by checkpoint count:
- List checkpoints and select the nth most recent
- Show the user details of that checkpoint

If rewinding by "message count" (conceptual):
- Explain that exact message rewind isn't possible
- Offer to show recent checkpoints as alternatives

### Step 5: Show Rewind Preview

Display what state the user would be "returning" to:

```bash
$CLAUDE_CONFIG_DIR/skills/checkpoint/scripts/checkpoint-manager.sh show <target-checkpoint>
```

Include:
- Checkpoint name and timestamp
- Git state at that time (branch, SHA)
- Working directory
- Any context notes

### Step 6: Offer Options

Present the user with choices:

1. **Restore git state** - If the checkpoint has a git SHA, offer to checkout that commit
2. **Load context** - Read the checkpoint's context to inform future responses
3. **Start fresh session** - Recommend starting a new claude session with the checkpoint context
4. **Cancel** - Keep current state, checkpoint was already saved

## Git Reversion (Optional)

If the user wants to restore the actual code state:

```bash
# Check current git status
git status

# Show what would change
git diff <checkpoint-sha>

# If user confirms, restore code state
git checkout <checkpoint-sha>

# Or create a new branch from that point
git checkout -b recovery/<checkpoint-name> <checkpoint-sha>
```

## Error Handling

- **No checkpoints exist**: Create one now and explain checkpoint system
- **n exceeds checkpoint count**: Show available checkpoints, suggest alternatives
- **No git available**: Skip git-related restoration options
- **Uncommitted changes would be lost**: Warn user, suggest committing or stashing first

## Conceptual Model

Think of `/rewind` as:
- A way to **bookmark and reference** earlier states
- A **safety net** (auto-checkpoints before risky operations)
- A **context loader** for continuing from earlier work
- NOT a literal time machine for conversation history

## Related Commands

- `/checkpoint [name]` - Create a checkpoint manually
- `/checkpoints` - List all saved checkpoints
- `/restore <name>` - Restore a specific named checkpoint
- `/fork-session` - Branch the session for experimentation
