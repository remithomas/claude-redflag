# claude-redflag — underlines in red what needs your attention in Claude Code.
#
#   Load:  source ~/path/to/claude-redflag/claude-redflag.plugin.zsh
#   (also works as an oh-my-zsh custom plugin, with antidote, zinit, sheldon…)
#   Then, once:  redflag install
#
# This file defines:
#   claude    wraps the `claude` command: runs Claude Code inside the PTY overlay
#             that colors risky passages, and enables forced confirmations.
#   redflag   check | install | uninstall | doctor | rules | regex | update
#
# Settings (export in ~/.zshrc BEFORE the `source` line):
#   REDFLAG_PTY=1           0 = no PTY overlay (hooks only)
#   REDFLAG_ASK=critical    warning = also force a confirmation for 🟠 · off = never
#   REDFLAG_STYLE=fg        fg (red underlined text) · curly (red squiggle under the text) · bg
#   REDFLAG_SCREEN=warning  critical = color 🔴 only · off = color nothing
#   REDFLAG_TINT=critical   all = also tint for 🟠 · off = never tint the background
#   REDFLAG_NOTIFY=critical all · off   (desktop notification + bell)
#   REDFLAG_PYTHON=…        Python 3.9+ interpreter to use (default: python3)
#   REDFLAG_UPDATE_CHECK=1  0 = never look for a new version (otherwise: once a day,
#                           in the background, `git ls-remote` on the repository)

0="${ZERO:-${${0:#$ZSH_ARGZERO}:-${(%):-%N}}}"
0="${${(M)0:#/*}:-$PWD/$0}"
typeset -g CLAUDE_REDFLAG_HOME="${0:A:h}"
: ${REDFLAG_PTY:=1}
: ${REDFLAG_UPDATE_CHECK:=1}

_redflag_python() {
  local py="${REDFLAG_PYTHON:-${commands[python3]}}"
  [[ -n "$py" ]] && print -r -- "$py"
}

# Prints a one-line notice if a newer release was seen, and refreshes that
# information in the background at most once a day. Never pulls anything.
_redflag_update_notice() {
  emulate -L zsh
  [[ "$REDFLAG_UPDATE_CHECK" == 1 ]] || return 0
  local py="$1" cache="${XDG_CACHE_HOME:-$HOME/.cache}/claude-redflag/latest"
  local latest="" line local_v=""
  [[ -r "$cache" ]] && latest="$(<$cache)"
  while IFS= read -r line; do
    if [[ "$line" == 'VERSION = "'*'"' ]]; then
      local_v=${${line#VERSION = \"}%\"}
      break
    fi
  done < "$CLAUDE_REDFLAG_HOME/redflag.py"
  autoload -Uz is-at-least
  if [[ "$latest" == <->.<->.<-> && -n "$local_v" ]] && ! is-at-least "$latest" "$local_v"; then
    print -u2 "claude-redflag $latest is available (installed: $local_v) — run \`redflag update\`"
  fi
  local -a fresh=( "$cache"(N.mh-24) )
  if (( ! $#fresh )); then
    "$py" "$CLAUDE_REDFLAG_HOME/redflag.py" update --check --quiet &>/dev/null &!
  fi
}

claude() {
  emulate -L zsh
  local real="${commands[claude]}"
  if [[ -z "$real" ]]; then
    print -u2 "claude-redflag: \`claude\` not found in PATH"
    return 127
  fi

  # Non-interactive use (-p, --print, SDK, pipes): stay out of the way, so a
  # forced confirmation never turns into a refusal inside a script.
  local arg interactive=1
  for arg in "$@"; do
    case "$arg" in
      -p|--print|--output-format|--output-format=*|--input-format|--input-format=*) interactive=0 ;;
    esac
  done
  [[ -t 0 && -t 1 ]] || interactive=0
  if (( ! interactive )); then
    command claude "$@"
    return
  fi

  local py="$(_redflag_python)"
  [[ -n "$py" ]] && _redflag_update_notice "$py"
  if [[ "$REDFLAG_PTY" == 1 && -n "$py" && -z "$CLAUDE_REDFLAG_STATE" ]]; then
    CLAUDE_REDFLAG_TTY="$TTY" CLAUDE_REDFLAG_INTERACTIVE=1 \
      "$py" "$CLAUDE_REDFLAG_HOME/redflag.py" pty -- "$real" "$@"
  else
    CLAUDE_REDFLAG_TTY="$TTY" CLAUDE_REDFLAG_INTERACTIVE=1 command claude "$@"
  fi
}

redflag() {
  emulate -L zsh
  local py="$(_redflag_python)"
  if [[ -z "$py" ]]; then
    print -u2 "claude-redflag: python3 not found (macOS: xcode-select --install)"
    return 1
  fi
  "$py" "$CLAUDE_REDFLAG_HOME/redflag.py" "$@"
}

_redflag() {
  local -a subcommands
  subcommands=(
    'check:analyze a command and show it underlined'
    'install:add the hooks to ~/.claude/settings.json'
    'uninstall:remove the hooks'
    'doctor:check the installation'
    'rules:list active rules'
    'regex:combined pattern (kitty, iTerm2…)'
    'update:pull the latest version and reinstall the hooks'
  )
  _describe 'subcommand' subcommands
}
(( $+functions[compdef] )) && compdef _redflag redflag
