# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

claude-redflag highlights risky commands, paths and secrets in Claude Code: it red-underlines them, and for critical ones it forces a confirmation even in auto mode. It is a zsh plugin (`claude-redflag.plugin.zsh`) plus one Python script (`redflag.py`). The script uses **only the standard library and must stay compatible with Python 3.9+**, because the target interpreter is the one in the macOS Command Line Tools. Do not add dependencies.

## Workflow

Never commit or push directly to `master`. Every change goes through a pull request on `master`:
1. create a branch from an up-to-date `master` (`git switch master && git pull && git switch -c <type>/<topic>`);
2. commit there and push the branch;
3. open the PR with `gh pr create --base master`.

CI must pass before merging. Release tags are the one exception: they are pushed on `master` after the release PR is merged (see Releasing).

## Commands

```zsh
python3 -m pip install --user pytest                              # once: pytest is the only dev dependency, not shipped with the macOS python3
python3 -m pytest -q tests                                        # unit tests
python3 -m pytest -q tests/test_redflag.py -k test_hook_file_tools  # a single test
python3 -m pytest -q tests -k "test_rules and force"              # a subset of the parametrized rule cases

python3 redflag.py check 'git push --force origin main'           # show which rules a command triggers
python3 redflag.py check                                          # run the built-in examples
python3 redflag.py rules                                          # list active rules (built-in + user file)
echo '{"hook_event_name":"PreToolUse","tool_name":"Bash","tool_input":{"command":"rm -rf x"},"cwd":"/p"}' \
  | CLAUDE_REDFLAG_INTERACTIVE=1 python3 redflag.py hook            # simulate one hook call

bash tests/e2e/run.sh                                             # end-to-end run against the real `claude` binary
bash tests/e2e/run.sh "$(cat tests/fixtures/rap-2725.sh)" --permission-mode default
```

The e2e bench needs `claude` on `PATH`. It creates a throwaway `HOME`/`CLAUDE_CONFIG_DIR`, so it never touches `~/.claude`. It runs `redflag.py install` there, and starts a fake Anthropic API (`tests/e2e/mockapi.py`, port 8787) that asks Claude Code to run the command given as the first argument. `drive.py` then types keystrokes into the PTY overlay and takes snapshots through `vt.py`, a small terminal emulator that marks the cells painted red. Re-run it after a Claude Code update to check that the overlay still lines up.

## Architecture

`redflag.py` is one file split into sections by `# ────` banner comments. `main()` dispatches its subcommands. There are two layers, running as separate processes, that share the same rules:

1. **Hook layer** (`redflag.py hook`, called by Claude Code with JSON on stdin; entry points `hook_main`/`handle_hook`).
   - `PreToolUse`: `analyze_tool()` → findings. For a critical finding (or one at or above `REDFLAG_ASK`) it returns `permissionDecision: "ask"` with a **plain-text** `^^^`/`~~~` underline (`format_reason`/`underline_block`). Claude Code escapes ANSI in this message, and the tests assert that the reason contains no `\x1b`.
   - `PermissionRequest`: writes the pending command to the state file (see below). It also returns `terminalSequence` with an OSC notification + BEL; only those sequences are allowed there.
   - `UserPromptSubmit`/`Stop`/`PostToolUse`/`PermissionDenied`: write `clear` to the state file.
   - The hook must never break Claude Code: it swallows every exception and exits 0. Set `REDFLAG_DEBUG=1` to see errors on stderr.
   - It only forces `ask` when `CLAUDE_REDFLAG_INTERACTIVE=1`, which the zsh `claude` function sets. It never forces in `bypassPermissions`/`dontAsk` mode. The zsh function skips the wrapper entirely for `-p`/`--print`/SDK/non-TTY use, so a forced question can't turn into a refusal there.

2. **PTY overlay** (`redflag.py pty -- claude …`, `pty_main`). It runs Claude Code in a pseudo-terminal and feeds every byte of output into `VScreen`, an in-memory terminal model (cells + SGR attributes). `ScreenMatcher` finds risky passages row by row: it normalizes whitespace and strips UI gutter characters with `ROW_LEAD_RX`. `compute_paint` repaints only those cells and puts the cursor back. The overlay also tints the background with OSC 11 while a critical question is pending.

**Hook ↔ overlay channel:** `pty_main` creates a temp file and exports its path as `CLAUDE_REDFLAG_STATE` to the child. Claude Code passes that variable on to its hooks. The `PermissionRequest` hook writes `{"sev", "text", "tokens"}` to that file atomically (tmp + `os.replace`), and the overlay polls the file's mtime. Prompt-scope tokens (`$VAR`, `$(…)`) are painted **only** inside the command awaiting confirmation. When the state file exists, the hook leaves out the `^^^` block for shell tools, because the overlay already colors that command on screen.

### Rules

- `BUILTIN_RULES` is a text block that `parse_rules` parses. It uses the same format as the user file `~/.config/claude-redflag/rules.txt` (or `$REDFLAG_RULES`; see `rules.example.txt`): `level[@scope] | label | regex`. Before compiling, `parse_rules` replaces `{B}`/`{E}` with the command-word boundaries `B_TOKEN`/`E_TOKEN`.
- Scopes: `cmd` (the default) applies to commands, paths, URLs and the screen. `all` also applies to file content written by Write/Edit, and that content is reported masked through `_mask`. `prompt` applies only to the command in a confirmation prompt, never in the hook.
- **A rule's label is its identity.** Users disable a built-in rule with `off | <exact label>`, so renaming a label silently breaks their rules files.
- Variables and command substitutions are **not** regex rules. `shell_expansions()` is a small shell lexer that skips single quotes, comments and quoted heredocs. They use the labels `VAR_LABEL`/`SUBST_LABEL`.
- `analyze_tool` routes by tool:
  - shell tools: the command.
  - `PATH_TOOLS`: the path, plus a "file outside the project" warning (temp dirs are exempt), plus the written content.
  - `WebFetch`: the URL.
  - anything else, MCP tools included: the flattened `tool_input`.
- `load_rules()` caches its result in the module globals `_RULES_CACHE`/`_DISABLED`. A test that changes the rules must reset both (see `test_user_rules_file`).
- To add a rule, put a test case in the `test_rules` parametrize list in `tests/test_redflag.py`. Include negative cases (`N`) for look-alikes that must not trigger.

### Updates

- `redflag update` runs `git pull --ff-only` in the clone. It then re-runs `install` through a **new** Python process, so the updated installer is the one that writes the hooks.
- `redflag update --check` runs `git ls-remote --tags` on the clone's `origin`, or on `REPO_URL` if the folder isn't a git clone. It writes the highest `vX.Y.Z` tag to `~/.cache/claude-redflag/latest`.
- The zsh function `_redflag_update_notice` runs before each interactive `claude`:
  - if that cache is more than 24 h old, it starts the check in the background;
  - it prints a notice when the cached version is newer than the `VERSION = "…"` line it reads from `redflag.py`, compared with `is-at-least`.
- So `VERSION` must stay on its own line, in exactly that form. Nothing auto-updates: the user runs `redflag update`.
- The hook never checks for updates, because it runs on every tool call.

### Installer

`install_main` edits `settings.json` under `$CLAUDE_CONFIG_DIR` (or `~/.claude`) and writes a timestamped backup first. Every hook command it adds ends with the marker comment `# claude-redflag` (`MARK`). `strip_ours` uses that marker to find and remove only its own hooks, so install is idempotent and uninstall is surgical. `PRE_MATCHER` sets which tools the `PreToolUse` hook covers.

## Keeping things in sync

- **Subcommands:** the help text comes from the module docstring (`USAGE = __doc__.split("Subcommands:")…`). A new subcommand needs three updates: the docstring, `main()`, and the `_redflag` completion in `claude-redflag.plugin.zsh`.
- **`REDFLAG_*` settings:** each one is documented in three places: the header comment of `claude-redflag.plugin.zsh`, the README "Settings" table, and the defaults passed to `_env_level(...)` in `redflag.py`.
- **Version:** stored in `VERSION` in `redflag.py`.

## Releasing

Update notices are driven by git tags, so every release needs a tag that matches `VERSION`. Pushing the tag is enough. `.github/workflows/release.yml` checks that the tag equals `v` + `VERSION`, runs the tests, then creates the GitHub release with generated notes:

```zsh
# on master, after bumping VERSION = "X.Y.Z" in redflag.py and committing
git tag vX.Y.Z && git push origin master vX.Y.Z
```

## CI

`.github/workflows/ci.yml` runs on every push to master and on every pull request:
- **macOS job:** uses the runner's system `python3`, i.e. the Command Line Tools 3.9 that is the real target. It also runs `zsh -n` on the plugin.
- **Linux job:** uses the latest Python.
