function worktree-new --description 'Create and enter a new Git worktree next to the primary checkout'
    argparse --name=worktree-new b/base= h/help -- $argv
    or return

    set -l usage 'Usage: worktree-new [--base REF] DIRECTORY ISSUE-ID[-NUMBER]'
    if set -q _flag_help
        printf '%s\n' "$usage" \
            'Use a Linear issue ID, such as AI-123. Extra branches can use AI-123-0 or AI-123-1.' \
            'The base defaults to the local main branch.'
        return
    end
    if test (count $argv) -ne 2
        printf '%s\n' "$usage" >&2
        return 2
    end

    set -l directory "$argv[1]"
    switch "$directory"
        case '' . .. '*/*'
            printf '%s\n' 'worktree-new: DIRECTORY must be a single folder name' >&2
            return 2
    end

    set -l issue "$argv[2]"
    if not string match -qr -- '\A[A-Za-z][A-Za-z0-9]*-[0-9]+(-[0-9]+)?\z' "$issue"
        printf '%s\n' 'worktree-new: use a Linear issue ID with an optional numeric suffix, like AI-123 or AI-123-0' >&2
        return 2
    end
    set -l branch (string upper -- "$issue")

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
