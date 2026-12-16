function stay-late --description 'Keep the Mac awake on AC power for 12 hours in a tmux pane'
    if test -z "$TMUX_PANE"
        printf '%s\n' 'stay-late: run this inside tmux' >&2
        return 1
    end

    command tmux split-window -d -v -l 5 -t "$TMUX_PANE" /bin/sh -c '
        printf "%s\n" "Keeping the Mac awake on AC power for 12 hours." "Ctrl-C in this pane stops the timer."
        exec /usr/bin/caffeinate -s -t 43200
    '
end
