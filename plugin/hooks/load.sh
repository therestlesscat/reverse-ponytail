#!/bin/bash
# reverse-ponytail's loading hook (#24, part 6; #26), the bash side; hooks.json runs load.ps1 on Windows.
#
# At a session's startup, after /clear and after each compaction - hooks.json's matcher, not on a
# resume or a fork, which restore the session's history, where an earlier hand most likely is - it
# first replaces the project's copy of the core when this plugin carries a newer core (#26, part 1),
# in both agents, and says so. Then, in Codex only, it hands the session the copy, the adapters the
# settings choose for Codex, the local workflow and both settings files, each whole, as
# SessionStart's additionalContext. Claude Code imports the same files from CLAUDE.md, before this
# hook runs, so there it hands only what it has to say. Codex sets PLUGIN_ROOT for its hooks, to the
# folder it sets CLAUDE_PLUGIN_ROOT to, and Claude Code sets only CLAUDE_PLUGIN_ROOT, so a PLUGIN_ROOT
# a user's shell holds for something else does not count. The two are compared as folders, so one
# folder spelled two ways still counts as the same.
# Without jq it still replaces the copy, reads the session's folder as its own working folder and
# says what it has to say as plain text; in Codex it hands no files then, and Codex falls back to
# AGENTS.md. A folder with no .reverse-ponytail/ is no reverse-ponytail project: nothing is done there.
# A settings file is read only when it is a JSON object, as check-settings requires.
#
# In reverse-ponytail itself, which keeps no copy, the root WORKFLOW.md stands for it when it opens
# with the core's version line; a copy, where there is one, wins. No adapter is handed there, and
# nothing is replaced.

codex=
[ -n "$PLUGIN_ROOT" ] && { [ "$PLUGIN_ROOT" = "$CLAUDE_PLUGIN_ROOT" ] || [ "$PLUGIN_ROOT" -ef "$CLAUDE_PLUGIN_ROOT" ]; } && codex=1
jq=
command -v jq >/dev/null 2>&1 && jq=1
PLUGIN=$(cd "$(dirname "$0")/.." 2>/dev/null && pwd) || PLUGIN=

input=$(cat)
cwd=
[ -n "$jq" ] && cwd=$(printf '%s' "$input" | jq -r '.cwd // empty' 2>/dev/null)
[ -n "$cwd" ] || cwd=$PWD
root=$(git -C "$cwd" rev-parse --show-toplevel 2>/dev/null) || root=$cwd
cd "$root" 2>/dev/null || exit 0
[ -d .reverse-ponytail ] || exit 0

BOM=$(printf '\357\273\277')  # a UTF-8 byte-order mark, written so BSD sed takes it too
COPY=.reverse-ponytail/core/WORKFLOW.md
LOCAL=.reverse-ponytail/WORKFLOW.md
COMMITTED=.reverse-ponytail/settings.json
LOCALSET=.reverse-ponytail/settings.local.json
if [ -n "$codex" ]; then
  SETUP="run reverse-ponytail's setup (\$reverse-ponytail:setup)"
else
  SETUP="run reverse-ponytail's setup (/reverse-ponytail:setup)"
fi
CHECK="run python3 \"$PLUGIN_ROOT/bin/check-settings\" in the project"

# A newer core replaces the copy (#26, part 1). Each file is written beside its old one under a name
# holding this process's id, then moved over it; WORKFLOW.md, which holds the version line, goes
# last, so a replacement stopped part way leaves the old version and is tried again next time.
version() {
  # The version on a core file's first line, `<!-- reverse-ponytail core 1.2.3 -->`, or nothing.
  head -c 200 "$1" 2>/dev/null | sed "1s/^$BOM//" | head -n 1 |
    sed -n 's/^<!-- reverse-ponytail core \([0-9][0-9]*\(\.[0-9][0-9]*\)*\) -->$/\1/p'
}
newer() {
  # Whether version $1 is newer than version $2, field by field as numbers: 0.10.0 is newer than 0.9.0.
  local a=$1 b=$2 x y
  while [ -n "$a$b" ]; do
    x=${a%%.*}; y=${b%%.*}
    x=$((10#${x:-0})); y=$((10#${y:-0}))
    [ "$x" -gt "$y" ] && return 0
    [ "$x" -lt "$y" ] && return 1
    case $a in *.*) a=${a#*.} ;; *) a= ;; esac
    case $b in *.*) b=${b#*.} ;; *) b= ;; esac
  done
  return 1
}
put() {
  # Copy $1 over $2: written beside it, then moved over it.
  local tmp="$2.$$.tmp"
  cp "$1" "$tmp" 2>/dev/null && mv -f "$tmp" "$2" 2>/dev/null && return 0
  rm -f "$tmp" 2>/dev/null
  return 1
}
said=()
if [ -f "$COPY" ] && [ -n "$PLUGIN" ] && [ -f "$PLUGIN/core/WORKFLOW.md" ]; then
  have=$(version "$COPY")
  carry=$(version "$PLUGIN/core/WORKFLOW.md")
  if [ -z "$have" ]; then
    said+=("$COPY has no version line, so its version cannot be read: $SETUP.")
  elif [ -n "$carry" ] && newer "$carry" "$have"; then
    src=("$PLUGIN/core/CHANGES.md")
    dst=(.reverse-ponytail/core/CHANGES.md)
    for a in .reverse-ponytail/core/adapters/*.md; do
      [ -f "$a" ] && [ -f "$PLUGIN/adapters/${a##*/}" ] || continue
      src+=("$PLUGIN/adapters/${a##*/}")
      dst+=("$a")
    done
    src+=("$PLUGIN/core/WORKFLOW.md")
    dst+=("$COPY")
    failed=
    i=0
    while [ "$i" -lt "${#dst[@]}" ]; do
      put "${src[$i]}" "${dst[$i]}" || { failed=${dst[$i]}; break; }
      i=$((i + 1))
    done
    if [ -n "$failed" ]; then
      said+=("the copy of the core was not replaced from $have to $carry: $failed could not be written. It is tried again at the next session start.")
    else
      said+=("the copy of the core went from $have to $carry and is uncommitted: commit it on its own, \"core $have to $carry\", on the owner's yes, staged by path.")
    fi
  elif [ -n "$carry" ] && newer "$have" "$carry"; then
    said+=("this project's core is $have; this agent's plugin carries $carry: update reverse-ponytail in this agent.")
  fi
fi

if [ -z "$codex" ] || [ -z "$jq" ]; then
  # Claude Code, which loads the files itself, or no jq to write JSON: only what there is to say, as
  # plain text, which both agents add to the session.
  for s in ${said[@]+"${said[@]}"}; do printf 'reverse-ponytail: %s\n' "$s"; done
  exit 0
fi

core=$COPY
if [ ! -f "$COPY" ] && [ -f WORKFLOW.md ] && head -c 64 WORKFLOW.md | sed "1s/^$BOM//" | head -n 1 | grep -q '^<!-- reverse-ponytail core '; then
  core=WORKFLOW.md
fi

notes=(${said[@]+"${said[@]}"})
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
