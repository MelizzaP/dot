if status is-interactive
    # Commands to run in interactive sessions can go here
end


# Setting PATH for Python 3.12
set -x PATH "/Library/Frameworks/Python.framework/Versions/3.12/bin" "$PATH"
set -gx CLAUDE_CONFIG_DIR "$HOME/.config/claude"
source $HOME/.localrc
source $HOME/.config/fish/functions/functions.fish
starship init fish | source
set -gx ME Melizzap
