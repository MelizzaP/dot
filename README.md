# Laptop Setup

## Install some basic programs and tools

- [firefox](https://www.mozilla.org/en-US/firefox/mac/)
- [1Password](https://1password.com/downloads/mac/)
- [Rectangle Pro](https://rectangleapp.com/pro)
- [Alacritty](https://alacritty.org/)
- [Dash](https://kapeli.com/dash)
- [Podman desktop](https://podman-desktop.io/)
- [Obsidian](https://obsidian.md/)
- Homebrew `/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"`
- [Open Dyslexic Font](https://www.nerdfonts.com/font-downloads), then in Font Book application click file add font for this user
- Before adding credentials, restrict `~/.localrc` to your user. These commands preserve existing contents:

	```sh
	touch ~/.localrc
	chmod 600 ~/.localrc
	```

	Verify that `stat -f '%Lp' ~/.localrc` prints `600`.
- Fish loads `~/.localrc` on startup. Add `/opt/homebrew/bin/brew shellenv fish | source` and export `OPENAI_API_KEY` and `ANTHROPIC_API_KEY` there.
- For OpenCode's read-only MongoDB MCP, add `set -g MDB_MCP_CONNECTION_STRING '<read-only Atlas URI>'` to `~/.localrc`. Connect `mongodb-atlas` through `/mcps`.
- brew install
    - git
    - gh
    - fish
    - neovim
    - asdf
    - ripgrep
    - fzf
    - fd
    - tmux
    - starship
    - chafa
    - gum
    - pgcli
    - tree-sitter
    - tree-sitter-cli
    - kubectl
    - podman
    - podman-compose
    - uv
    - expert
    - --cask claude-code
    - mcp-grafana
- Install [Hex](https://anoma.ly/hex/mac) for voice dictation with `brew install --cask anomalyco/tap/hex`.
- setup github ssh key
    - `ssh-keygen -t ed25519 -C "melissa.patterson.va@gmail.com"`
    - `pbcopy < .ssh/id_ed25519.pub`
- clone dotfiles `git clone git@github.com:MelizzaP/dot.git .dot`
- symlink dotfiles config directory `ln -s .dot/config .config`
- symlink snippets directory `ln -s .dot/vsnip .vsnip`
- symlink tmux conf to $HOME path `ln -s .dot/tmux.conf $HOME/.tmux.conf`
- Open a new Fish shell after linking `~/.config`. `config/fish/config.fish` sets the Claude Code directory:

	```fish
	set -gx CLAUDE_CONFIG_DIR "$HOME/.config/claude"
	```

	Run `ls "$CLAUDE_CONFIG_DIR/settings.json"` to verify the path. Claude Code uses a separate macOS Keychain entry for each config directory. If `claude auth status` shows you're signed out, run `claude auth login`.
- install omf `curl https://raw.githubusercontent.com/oh-my-fish/oh-my-fish/master/bin/install | fish`
- install [vim plug](https://github.com/junegunn/vim-plug)
    `sh -c 'curl -fLo "${XDG_DATA_HOME:-$HOME/.local/share}"/nvim/site/autoload/plug.vim --create-dirs \
    https://raw.githubusercontent.com/junegunn/vim-plug/master/plug.vim'`
-   install lexical ls
    -   `git clone git@github.com:lexical-lsp/lexical.git`
    -   `cd lexical`
    -   `mix deps.get`
    -   `mix package`
-   install ts_ls `npm install -g typescript-language-server typescript`
-   open neovim and run plug install
