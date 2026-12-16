function speak_text --description 'Read stdin aloud using text-to-speech'
    # Usage: <command> | speak_text [rate] [extra say flags...]
    set rate 350
    if test (count $argv) -ge 1
        set rate $argv[1]
    end

    say -r $rate --voice=Karen $argv[2..-1]
end
