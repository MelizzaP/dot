function worktree-new --description 'Create and enter a new Git worktree next to the primary checkout'
    argparse --name=worktree-new b/base= h/help -- $argv
    or return

    set -l usage 'Usage: worktree-new [--base REF] DIRECTORY BRANCH'
    if set -q _flag_help
        printf '%s\n' "$usage" 'The base defaults to the local main branch.'
        return
    end
    if test (count $argv) -ne 2
        printf '%s\n' "$usage" >&2
        return 2
    end

    set -l directory "$argv[1]"
    set -l branch "$argv[2]"
    switch "$directory"
        case '' . .. '*/*'
            printf '%s\n' 'worktree-new: DIRECTORY must be a single folder name' >&2
            return 2
    end

    set -l base refs/heads/main
    if set -q _flag_base
        set base "$_flag_base[-1]"
    end

    set -l entries (command git worktree list --porcelain -z | string split0)
    or return
    set -l primary (string split --max 1 --fields 2 ' ' -- "$entries[1]")
    set -l worktree_path "$primary-worktrees/$directory"

    if test -e "$worktree_path"; or test -L "$worktree_path"
        printf 'worktree-new: path already exists: %s\n' "$worktree_path" >&2
        return 1
    end

    command git worktree add --no-track -b "$branch" -- "$worktree_path" "$base"
    and cd -- "$worktree_path"
end
