# claude-redflag

Underlines in red what needs your attention in Claude Code — auto mode included.

[![CI](https://github.com/remithomas/claude-redflag/actions/workflows/ci.yml/badge.svg)](https://github.com/remithomas/claude-redflag/actions/workflows/ci.yml) [![Buy me a coffee](https://img.shields.io/badge/Buy%20me%20a%20coffee-☕-FFDD00)](https://buymeacoffee.com/remithomas)

```
 Bash command
 Clean up and push
╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌
 rm -rf ~/projects/old && git push --force origin main && npm install left-pad
 ^^^^^^                    ^^^^^^^^^^^^^^^^                ~~~~~~~~~~~~~~~~~~~~
╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌╌
 │ Hook PreToolUse:Bash requires confirmation for this command:
 │ 🔴 RedFlag · 2 critical · 1 to check
 │   🔴 rm -rf → recursive or forced delete
 │   🔴 git push --force → force push (rewrites remote history)
 │   🟠 npm install left-pad → package install [settings]
 settings.json to update hooks
 Do you want to proceed?
 ❯ 1. Yes
   2. No
```
*(captured from a real Claude Code session; on screen `^` is bold red underline and `~` is orange underline; the terminal background turns dark red while the question is pending)*

## What it does

| | Examples | Effect |
|---|---|---|
| 🔴 **critical** | `rm -rf`, force push, `git reset --hard`, `sudo`, `curl … \| sh`, `.env`, `~/.ssh`, `sk-…`/`ghp_…` keys, `DROP TABLE`, `DELETE` without `WHERE`, `terraform apply`, `npm publish`, `gh pr merge`, `gh api -X DELETE`… | Claude Code **stops and asks for confirmation, even in auto mode**. The passage is red-underlined, the background is tinted red until you answer, plus a desktop notification and bell. |
| 🟠 **warning** | `git push`, `rm`, package installs, `curl -X POST`, `gh api -f`, `gh pr comment`, `ssh`, `/etc`, `defaults write`, "prod"… | Orange-underlined everywhere on screen (transcript included), without interrupting. |
| 🟠 **in the prompt** | variables `$PR`, `${X}` and substitutions `$(…)`, `` `…` `` — what Claude Code can't check before the command runs | Orange-underlined **only in the command awaiting your confirmation**. A small shell lexer skips single quotes, comments and quoted heredocs (`<<'EOF'`), so Markdown backticks or `$` in a file being written are not flagged. |

`redflag rules` lists the built-in rules; `redflag check '<command>'` shows what a command would trigger.

## Why a zsh plugin alone isn't enough

zsh launches Claude Code but sees nothing of what Claude Code draws: it's a full-screen app writing straight to the terminal. Two facts, checked against the real binary:

1. **A `PreToolUse` hook answering `ask` forces the question even in auto mode**, and its message shows in the permission box… but **ANSI colors there are escaped** (you'd see `�[31m`). So that message uses a plain-text `^^^` underline, which renders everywhere.
2. To color the text **Claude Code draws itself**, something has to sit between it and the terminal. The zsh `claude` function runs it inside a pseudo-terminal (PTY); the overlay keeps a model of the screen (both the fullscreen and classic renderers), spots risky passages and repaints only those cells, then puts the cursor back exactly where Claude Code expects it. Measured cost: < 1 ms per repaint.

## Install

```zsh
git clone https://github.com/remithomas/claude-redflag.git ~/.zsh/claude-redflag
echo 'source ~/.zsh/claude-redflag/claude-redflag.plugin.zsh' >> ~/.zshrc
exec zsh
redflag install      # adds the hooks to ~/.claude/settings.json (backup made)
redflag doctor       # checks everything
redflag check        # demo on a few commands
```

Requirements: Claude Code and Python 3.9+ (the macOS Command Line Tools one is fine — `xcode-select --install` if missing). No dependencies.

Oh-my-zsh: clone into the custom plugins folder, then add `claude-redflag` to `plugins=(…)` in `~/.zshrc` instead of the `source` line:

```zsh
git clone https://github.com/remithomas/claude-redflag.git "${ZSH_CUSTOM:-$HOME/.oh-my-zsh/custom}/plugins/claude-redflag"
```

Plugin managers: `remithomas/claude-redflag` (antidote, zinit `light`, sheldon `--github`).

Whichever way you install it, run `redflag install` once afterwards.

## Updating

```zsh
redflag update           # git pull + reinstall the hooks, shows what changed
redflag update --check   # only tell whether a newer version exists
```

You don't have to watch the repository: once a day, in the background, the `claude` function looks up the latest release tag (`git ls-remote`, nothing is downloaded or installed). When a newer version exists, it prints one line before Claude Code starts:

```
claude-redflag 0.5.0 is available (installed: 0.4.0) — run `redflag update`
```

`redflag doctor` shows it too. Nothing is ever updated without you running `redflag update`. To turn the check off: `export REDFLAG_UPDATE_CHECK=0`. To get notified by GitHub instead, use **Watch → Custom → Releases** on [the repository](https://github.com/remithomas/claude-redflag).

With a plugin manager, its own update command works too; run `redflag install` afterwards.

## Settings

Export in `~/.zshrc` (before the `source` line):

| Variable | Default | Values |
|---|---|---|
| `REDFLAG_ASK` | `critical` | `warning`: also force the question for 🟠 · `off`: never force |
| `REDFLAG_STYLE` | `fg` | `curly`: red squiggle under the text (Ghostty, iTerm2, kitty, WezTerm) · `bg`: red background |
| `REDFLAG_SCREEN` | `warning` | `critical`: color 🔴 only · `off`: no color on screen |
| `REDFLAG_TINT` | `critical` | `all`: also tint for 🟠 · `off` |
| `REDFLAG_NOTIFY` | `critical` | `all` · `off` |
| `REDFLAG_PTY` | `1` | `0`: no overlay (hooks only) |
| `REDFLAG_UPDATE_CHECK` | `1` | `0`: never look for a new version |

To skip the overlay once: `command claude`.

## Custom rules

Copy `rules.example.txt` to `~/.config/claude-redflag/rules.txt`:

```
critical | my app's production database | (?i:\bmy-?app[-_]prod\w*\b)
warning  | migration                     | {B}prisma\s+migrate{E}
off      | production environment            # disables a built-in rule
off      | variable: value only known at run time
```

Format `level[@scope] | label | Python regex` — `@all` also applies the rule to written file content, `@prompt` limits it to the command shown in a confirmation prompt; `{B}`/`{E}` are command-word boundaries.

## What triggers what

| Claude Code event | Role |
|---|---|
| `PreToolUse` (Bash, Write, Edit, Read, WebFetch, MCP…) | analysis; if 🔴: `ask` + underlined message |
| `PermissionRequest` | a question is showing: hands the command and its variables to the overlay, background tint + notification if 🔴 |
| `UserPromptSubmit`, `Stop` | resets the tint (it also goes away as soon as you press a key) |

## Limits

- **It's a highlighter, not a sandbox.** Regular expressions don't understand a command; an obfuscated script will get through. Keep your Claude Code permission rules for things that must never happen.
- Forced confirmations only apply to interactive sessions started through the `claude` function: not `-p`/SDK (an unanswerable question would turn into a refusal there), nor the VS Code extension.
- `bypassPermissions` / `dontAsk` modes are respected: nothing is forced.
- Background tint: terminals supporting OSC 11 (iTerm2, Ghostty, kitty, WezTerm, Alacritty). Notifications: OSC 9 (iTerm2, WezTerm), 777 (Ghostty, Warp), 99 (kitty); elsewhere, bell only.
- A passage split by Claude Code's line wrapping is only underlined if it fits on one line (variables and `$(…)` are the exception: both halves are matched).
- If the display ever looks shifted: `REDFLAG_PTY=0`, and note which terminal.

## Uninstall

```zsh
redflag uninstall   # removes only the claude-redflag hooks
```
then remove the `source` line from `~/.zshrc`.

## Tests

```zsh
python3 -m pytest -q tests     # rules, shell lexer, hook, installer, screen model, updates
```

`tests/e2e/` holds the bench used to validate against the real binary: a fake Anthropic API (`mockapi.py`), a mini terminal emulator that marks red cells (`vt.py`) and a driver that types and takes snapshots (`drive.py`). Handy to re-check after a Claude Code update:

```zsh
bash tests/e2e/run.sh "$(cat tests/fixtures/rap-2725.sh)" --permission-mode default
```

## Contributing

Contributions are welcome, through [issues](https://github.com/remithomas/claude-redflag/issues) and [pull requests](https://github.com/remithomas/claude-redflag/pulls).

- **Bug or display glitch:** open an issue. Say which terminal you use, your Claude Code version, the output of `redflag doctor` and, if possible, the command involved.
- **A rule that is missing, too noisy or wrong:** open an issue with an example command, or a pull request that adds the rule to `BUILTIN_RULES` in `redflag.py`. Add test cases to `test_rules` in `tests/test_redflag.py`, including commands that must *not* trigger it.
- **Pull requests:** branch from `master` and target `master`. Keep `redflag.py` dependency-free and compatible with Python 3.9. CI must pass: it runs the tests on macOS (system Python 3.9) and Linux.

## Support

If claude-redflag saves you from a bad command, you can [buy me a coffee ☕](https://buymeacoffee.com/remithomas).

## License

[MIT](LICENSE)
