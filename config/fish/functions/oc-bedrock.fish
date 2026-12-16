function oc-bedrock
    if not set -l auth_error (aws sts get-caller-identity --profile hatch-staging \
            --region us-east-2 --no-cli-pager 2>&1 >/dev/null)
        switch "$auth_error"
            case '*Token has expired*' '*Token for * does not exist*'
                awslogin staging; or return $status
            case '*'
                printf '%s\n' $auth_error >&2
                return 1
        end
    end

    command opencode $argv
end
