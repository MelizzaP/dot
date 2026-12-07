#!/bin/sh
# PreToolUse(Bash): block commands that would write Claude attribution into git
# commits or PR bodies. attribution is disabled in settings.json; this catches
# the model adding the trailer by hand.
cmd=$(jq -r '.tool_input.command // empty')
case "$cmd" in
  *"Co-Authored-By: Claude"*|*"Co-authored-by: Claude"*|*"noreply@anthropic.com"*|*"Generated with [Claude Code]"*)
    echo "Blocked: remove the Claude attribution (Co-Authored-By / Generated with Claude Code) from this command. The user has attribution disabled; never add it to commits or PR bodies." >&2
    exit 2 ;;
esac
exit 0
