---
allowed-tools: Bash, Read, Edit, Grep, Glob
description: Rebase current branch with main branch
---

# Rebase

You need to perform a git rebase on origin/main and systematically resolve any merge conflicts that arise. Here's the specific workflow to follow:

1. First, fetch the latest changes from origin
2. Start the rebase: `git rebase origin/main`
3. For each merge conflict that occurs:
      - Identify the conflicted files
      - Resolve the conflicts by examining the code and choosing the appropriate resolution
      - Stage the resolved files with `git add`
      - Run tests to ensure the resolution doesn't break functionality: `uv run pytest` or equivalent test command
      - Run formatting/linting commands to ensure code quality standards are met
      - Only proceed to the next conflict after tests pass
4. After all conflicts are resolved and tests pass, complete the rebase with `git rebase --continue`

Resolve one conflict at a time and validate with tests before moving on. If you hit a problem you cannot resolve from the code, stop and report it rather than guessing.
