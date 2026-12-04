#!/usr/bin/env bash
# End-to-end test bench: real Claude Code + overlay + hooks, against a fake API.
# Everything happens in a throwaway folder; your ~/.claude config is not touched.
#   bash tests/e2e/run.sh ["command the fake API will ask to run"] [claude arguments…]
#   e.g. bash tests/e2e/run.sh "$(cat tests/fixtures/rap-2725.sh)" --permission-mode default
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; ROOT="$HERE/../.."
T="$(mktemp -d)"; PORT=8787
mkdir -p "$T/home/.claude" "$T/proj"
cat > "$T/home/.claude.json" <<JSON
{"hasCompletedOnboarding": true, "theme": "dark",
 "customApiKeyResponses": {"approved": ["0000000000000000test"], "rejected": []},
 "projects": {"$T/proj": {"hasTrustDialogAccepted": true, "hasCompletedProjectOnboarding": true}}}
JSON
cp "$T/home/.claude.json" "$T/home/.claude/.claude.json"
CLAUDE_CONFIG_DIR="$T/home/.claude" python3 "$ROOT/redflag.py" install >/dev/null
MOCK_CMD="${1:-rm -rf ~/projects/old && git push --force origin main && npm install left-pad}" \
  python3 "$HERE/mockapi.py" $PORT & MOCK=$!
shift || true
trap 'kill $MOCK 2>/dev/null; rm -rf "$T"' EXIT
cat > "$T/steps.json" <<'JSON'
[{"sleep": 6}, {"send": "run the command"}, {"sleep": 1}, {"send": "\r"},
 {"wait_for": "Do you want", "timeout": 25}, {"sleep": 2}, {"snap": "prompt"},
 {"send": "\u001b"}, {"sleep": 3}, {"snap": "after-escape"}]
JSON
cd "$T/proj"
env -i PATH="$PATH" HOME="$T/home" CLAUDE_CONFIG_DIR="$T/home/.claude" TERM=xterm-256color LANG=C.UTF-8 \
  ANTHROPIC_BASE_URL=http://127.0.0.1:$PORT ANTHROPIC_API_KEY=sk-ant-0000000000000000000000test \
  CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1 DISABLE_AUTOUPDATER=1 \
  python3 "$HERE/drive.py" --cols 110 --rows 46 --steps "$T/steps.json" --raw "$T/run.raw" -- \
  bash -c "CLAUDE_REDFLAG_TTY=\$(tty) exec python3 '$ROOT/redflag.py' pty -- claude $*"
