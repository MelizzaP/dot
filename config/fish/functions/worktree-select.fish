function worktree-select --description 'Pick a Git worktree by branch and path'
    argparse --name=worktree-select --max-args=1 h/help -- $argv
    or return

    if set -q _flag_help
        printf '%s\n' 'Usage: worktree-select [web-client | hatch-elixir | mcp | path]'
        return
    end

    set -l repo "$PWD"
    if set -q argv[1]
        set repo "$argv[1]"
    end
    if set -l checkout (__code_repo_path "$repo")
        set repo "$checkout"
    end

    set -l entries (command git -C "$repo" worktree list --porcelain -z | string split0)
    or return

    set -l paths
    set -l choices
    set -l worktree_path
    set -l branch
    for entry in $entries
        switch "$entry"
            case 'worktree *'
                set -l fields (string split --max 1 ' ' -- "$entry")
                set worktree_path "$fields[2]"
                set branch 'detached HEAD'
            case 'branch refs/heads/*'
                set branch (string replace 'branch refs/heads/' '' -- "$entry")
            case bare prunable 'prunable *'
                set worktree_path ''
            case ''
                if test -n "$worktree_path"; and test -d "$worktree_path"
                    set -a paths "$worktree_path"
                    set -a choices (printf '%s\t%s\t%s' (count $paths) "$branch" (string escape -- "$worktree_path"))
                end
        end
    end

    if not set -q paths[1]
        printf '%s\n' 'worktree-select: no worktree directories found' >&2
        return 1
    end

    set -l selection (printf '%s\n' $choices | command fzf --no-multi --delimiter='\t' \
        --with-nth=2.. --accept-nth=1 --prompt='Worktree> ')
    or return

    if test (count $selection) -ne 1
        printf '%s\n' 'worktree-select: select exactly one worktree' >&2
        return 1
    end

    cd -- "$paths[$selection]"
end
