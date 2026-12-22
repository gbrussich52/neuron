#!/bin/bash
# Claude Opus 5.6, 2026-12-22: the one 06:00 job for the Command Center. It takes over from the older rollup
# and notes-sweep jobs. A step that fails does not stop the next one, except
# that a failed privacy check holds the push; any failure makes the job red.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
export KB_DIR="${KB_DIR:-$HOME/knowledge-base}"
# Claude Opus 5.6, 2026-12-22: names and paths come from .neuron/center.json, not from one person's folders, so every install runs the same file.
cfg() { python3 -c 'import json,os,sys; print(os.path.expanduser(str(json.load(open(sys.argv[1])).get(sys.argv[2]) or "")))' "$KB_DIR/.neuron/center.json" "$1" 2>/dev/null; }
ROOT="$(cfg root)"
# Claude Code's memory index for the owner's code folder, when there is one; otherwise rollup uses the vault's own.
idx="$HOME/.claude/projects/$(printf %s "$ROOT" | tr / -)/memory/MEMORY.md"
[ -z "${NEURON_MEMORY_INDEX:-}" ] && [ -f "$idx" ] && export NEURON_MEMORY_INDEX="$idx"
# brain.js sits in the vault (setup.sh puts it there) or in a clone beside it. Paths start at this script, so a release copy runs release code.
BRAIN=""
for d in "$HERE/.." "$HERE/../../neuron" "$HERE/../../$(basename "${ROOT:-code}")/neuron" "$HERE/../../$(basename "${ROOT:-code}")/llm-knowledge-base"; do
  [ -f "$d/brain-cli/brain.js" ] && BRAIN="$d/brain-cli/brain.js" && break
done

echo "== $(date '+%Y-%m-%d %H:%M:%S')"
bad=0
step() { "$@" || { echo "FAILED ($?): $*"; bad=1; }; }
step /bin/bash "$HERE/notes-sweep.sh"
step python3 "$HERE/center.py" maintain "$@"
# Claude Opus 5.6, 2026-12-22: weekly look at what changed in the agent tools. It runs once every 6 days or later and files at most 3 open items.
step python3 "$HERE/field_watch.py"
step node "${BRAIN:-brain.js-not-found}" rollup
python3 "$HERE/center.py" check
safe=$?
[ "$safe" = 0 ] || { echo "FAILED ($safe): check"; bad=1; }

# Claude Opus 5.6, 2026-12-22: daily push to the private GitHub repo (owner approved). Only through neuron-sync.sh and its
# secret scan, and only when check says 0 (green) or 3 (red but nothing private). neuron-sync exits 0 on a held or failed push,
# so the proof is git: this branch and GitHub's must be level afterwards.
push_vault() {
  NEURON_BIN="node $BRAIN" NEURON_NO_LLM=1 NEURON_NO_AGE=1 /bin/bash "$HERE/neuron-sync.sh"
  git -C "$KB_DIR" fetch --quiet && [ "$(git -C "$KB_DIR" rev-list --count 'HEAD...@{u}')" = 0 ]
}
case "$safe" in
  0|3) step push_vault ;;
  *) echo "push held: check found private text or could not run" ;;
esac
exit $bad
