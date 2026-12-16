function __code_repo_path --argument-names repo
    switch "$repo"
        case web-client hatch-web-client
            printf '%s\n' "$HOME/code/web-client"
        case hatch-elixir "$HOME/code/hatch-elixir"
            printf '%s\n' "$HOME/code/hatch-elixir/hatch-elixir"
        case mcp hatch-mcp "$HOME/code/mcp"
            printf '%s\n' "$HOME/code/mcp/hatch-mcp"
        case '*'
            return 1
    end
end
