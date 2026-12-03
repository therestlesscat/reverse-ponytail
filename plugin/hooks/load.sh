#!/bin/bash
# reverse-ponytail's loading hook (#24, part 6), the bash side; hooks.json runs load.ps1 on Windows.
#
# At a Codex session's startup, after /clear and after each compaction - hooks.json's matcher, not
# on a resume or a fork, which restore the session's history, where an earlier hand most likely is -
# it hands the session the project's copy of the core, the adapters the settings choose for Codex,
# the local workflow and both settings files, each whole, as SessionStart's additionalContext. In
# Claude Code, which imports the same files from CLAUDE.md, it hands nothing: Codex sets PLUGIN_ROOT
# for its hooks, to the folder it sets CLAUDE_PLUGIN_ROOT to, and Claude Code sets only
# CLAUDE_PLUGIN_ROOT, so a PLUGIN_ROOT a user's shell holds for something else does not count. The
# two are compared as folders, so one folder spelled two ways still counts as the same.
# Without jq it steps aside, and Codex falls back to AGENTS.md. A folder with no .reverse-ponytail/
# is no reverse-ponytail project: nothing is handed there either. A settings file is read only when
# it is a JSON object, as check-settings requires.
#
# In reverse-ponytail itself, which keeps no copy, the root WORKFLOW.md stands for it when it opens
# with the core's version line; a copy, where there is one, wins. No adapter is handed there.

[ -n "$PLUGIN_ROOT" ] && { [ "$PLUGIN_ROOT" = "$CLAUDE_PLUGIN_ROOT" ] || [ "$PLUGIN_ROOT" -ef "$CLAUDE_PLUGIN_ROOT" ]; } || exit 0
command -v jq >/dev/null 2>&1 || exit 0

input=$(cat)
cwd=$(printf '%s' "$input" | jq -r '.cwd // empty' 2>/dev/null)
[ -n "$cwd" ] || cwd=$PWD
root=$(git -C "$cwd" rev-parse --show-toplevel 2>/dev/null) || root=$cwd
cd "$root" 2>/dev/null || exit 0
[ -d .reverse-ponytail ] || exit 0

BOM=$(printf '\357\273\277')  # a UTF-8 byte-order mark, written so BSD sed takes it too
COPY=.reverse-ponytail/core/WORKFLOW.md
LOCAL=.reverse-ponytail/WORKFLOW.md
COMMITTED=.reverse-ponytail/settings.json
LOCALSET=.reverse-ponytail/settings.local.json
SETUP="run reverse-ponytail's setup (\$reverse-ponytail:setup)"
CHECK="run python3 \"$PLUGIN_ROOT/bin/check-settings\" in the project"

core=$COPY
if [ ! -f "$COPY" ] && [ -f WORKFLOW.md ] && head -c 64 WORKFLOW.md | sed "1s/^$BOM//" | head -n 1 | grep -q '^<!-- reverse-ponytail core '; then
  core=WORKFLOW.md
fi

notes=()
files=()
[ -f "$core" ] && files+=("$core") || notes+=("$COPY, the copy of the core, is missing: $SETUP.")

# The settings, read only when each file there is a JSON object; the adapters they choose for Codex.
settings=()
bad=
for f in "$COMMITTED" "$LOCALSET"; do
  [ -f "$f" ] || continue
  if jq -e 'type == "object"' "$f" >/dev/null 2>&1; then
    settings+=("$f")
  else
    notes+=("$f is not a JSON object, so the settings were not read: $CHECK.")
    settings=()
    bad=1
  fi
done
if [ -z "$bad" ] && [ "$core" = "$COPY" ] && [ ${#settings[@]} -gt 0 ]; then
  while IFS=$'\t' read -r kind name; do
    adapter=.reverse-ponytail/core/adapters/$kind-$name.md
    [ -f "$adapter" ] && files+=("$adapter") || notes+=("$adapter, the $kind adapter the settings choose, is missing: $SETUP.")
  done < <(jq -rs 'reduce .[] as $f ({}; . * $f) | .adapters // {} |
      [["testrun", .testrun.name?], ["plandoc", .plandoc.codex.name?]][]
      | select(.[1] | type == "string" and test("^[a-z0-9]+(-[a-z0-9]+)*$")) | @tsv' "${settings[@]}" 2>/dev/null)
fi
[ -f "$LOCAL" ] && files+=("$LOCAL") || notes+=("$LOCAL, the local workflow, is missing: $SETUP.")
[ -z "$bad" ] && files+=("${settings[@]}")

{
  printf "reverse-ponytail: this project's workflow, handed whole at the session's start. Each file follows its own heading line.\n"
  for n in "${notes[@]}"; do printf '\nreverse-ponytail: %s\n' "$n"; done
  for f in "${files[@]}"; do
    printf '\n===== %s =====\n\n' "$f"
    sed "1s/^$BOM//" "$f"
  done
} | jq -Rs '{hookSpecificOutput: {hookEventName: "SessionStart", additionalContext: .}}'
