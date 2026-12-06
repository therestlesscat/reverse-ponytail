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
# The settings check as Codex runs it (#17), for the note only Codex is given.
CHECK="run sh \"$PLUGIN_ROOT/bin/check-settings\" in the project"

# A newer core replaces the copy (#26, part 1). Each file is written beside its old one under a name
# holding this process's id, then moved over it; WORKFLOW.md, which holds the version line, goes
# last, so a replacement stopped part way leaves the old version and is tried again next time.
version() {
  # The version on a core file's first line, `<!-- reverse-ponytail core 1.2.3 -->`, or nothing.
  head -c 200 "$1" 2>/dev/null | sed "1s/^$BOM//" | head -n 1 | tr -d '\r' |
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
      # The changelog's text between the two versions: its sections above the copy's version, newest
      # first, cut to keep the note under Claude Code's 10,000-character cap on a hook's text.
      log=$(sed "1s/^$BOM//" .reverse-ponytail/core/CHANGES.md 2>/dev/null |
        awk -v have="$have" '{ sub(/\r$/, "") } /^## / { if ($2 == have) exit; on = 1 } on')
      if [ -n "$log" ]; then
        if [ "$(printf '%s' "$log" | wc -c)" -gt 6000 ]; then
          log="$(printf '%s' "$log" | head -c 6000)
[cut here: the whole is in .reverse-ponytail/core/CHANGES.md]"
        fi
        said+=("the changes from $have to $carry, from the copy's CHANGES.md:
$log")
      fi
      # A session started with its prompt (claude -p) read CLAUDE.md's imports before this hook replaced
      # the copy; an interactive one reads them with its first prompt, after it.
      [ -n "$codex" ] || said+=("if the core in your context is still $have, it was read before the replacement: before any other work, ask the owner for a /clear, so this session reads core $carry.")
    fi
  elif [ -n "$carry" ] && newer "$have" "$carry"; then
    said+=("this project's core is $have; this agent's plugin carries $carry: update reverse-ponytail in this agent.")
  fi
fi

# The note (#26, part 2): which guards hold in this session, in one line when all of them do, and a
# line for each gap. It reads only what bash can see: files, git's hooks' marker lines, the session's
# folder and the hook's input; whether a guard file holds every rule is #25's guard check.
gates=ask
if [ -f "$COMMITTED" ]; then
  # Read from settings.json only, and `rule-only` only in those words, as #25's guards.gates reads it.
  if [ -n "$jq" ]; then
    [ "$(jq -r 'if type == "object" and .gates == "rule-only" then "rule-only" else "ask" end' "$COMMITTED" 2>/dev/null)" = rule-only ] && gates=rule-only
  else
    grep -q '"gates"[[:space:]]*:[[:space:]]*"rule-only"' "$COMMITTED" 2>/dev/null && gates=rule-only
  fi
fi
gaps=()
if { [ -z "$codex" ] || [ -z "$jq" ]; } && [ ! -f "$COPY" ] && ! { [ -f WORKFLOW.md ] && head -c 64 WORKFLOW.md | sed "1s/^$BOM//" | head -n 1 | grep -q '^<!-- reverse-ponytail core '; }; then
  # Claude Code skips an import of a missing file with no word (issue24.question.7); Codex is told below.
  gaps+=("$COPY, the copy of the core, is missing, so this session runs without the core: $SETUP.")
fi
guarded=1
if [ -n "$codex" ]; then guard_files=(.codex/rules/reverse-ponytail.rules); else guard_files=(.claude/settings.json .claude/settings.local.json); fi
for f in "${guard_files[@]}"; do
  [ -f "$f" ] && continue
  gaps+=("$f, a guard file, is missing: $SETUP.")
  guarded=
done
[ -n "$guarded" ] || gaps+=("whether the guard files hold every rule the settings call for is what \`reverse-ponytail-guards check\` says; this note does not run it.")
hooked=1
hooks=$(git rev-parse --git-path hooks 2>/dev/null) || hooks=
[ -n "$hooks" ] || hooked=
if [ -n "$hooks" ]; then
  for h in commit-msg pre-push; do
    if [ "$h" = commit-msg ]; then what="an attribution line"; else what="a forced push or an attribution line in a pushed commit"; fi
    if [ ! -f "$hooks/$h" ]; then
      gaps+=("git's $h hook is missing from $hooks: git no longer refuses $what until it is put back: $SETUP.")
    elif ! case $(sed -n 2p "$hooks/$h" | tr -d '\r') in "# reverse-ponytail git hook" | "# reverse-ponytail git hook "*) true ;; *) false ;; esac; then
      gaps+=("git's $h hook in $hooks is another program's: git no longer refuses $what until it is put back: $SETUP.")
    elif [ ! -x "$hooks/$h" ]; then
      gaps+=("git's $h hook in $hooks is not executable, so git does not run it: git no longer refuses $what until it is put back: $SETUP.")
    else
      continue
    fi
    hooked=
  done
fi
if [ -z "$codex" ] && [ "$(cd "$cwd" 2>/dev/null && pwd -P)" != "$(pwd -P)" ]; then
  gaps+=("this session started below the project's top folder, so only .claude/settings.local.json's rules load in it, not .claude/settings.json's (on Windows neither: start sessions in the top folder).")
fi
off=
if [ -n "$codex" ] && [ -n "$jq" ]; then
  mode=$(printf '%s' "$input" | jq -r '.permission_mode // empty' 2>/dev/null)
  case $mode in
    bypassPermissions|dontAsk)
      off=1
      gaps+=("approvals were off at this session's start (permission_mode $mode): a prompt line refuses a commit, a push or a write to GitHub instead of asking, so the owner runs it.") ;;
  esac
fi
[ -n "$codex" ] && [ -z "$jq" ] && gaps+=("jq was not found, so the core was not handed: read the files AGENTS.md names.")
if [ "$gates" = ask ] && [ -n "$guarded" ] && [ -n "$off" ]; then
  guards="reverse-ponytail guards: a commit, a push or a write to GitHub is refused by the rules files' prompt lines, as approvals are off (gates: ask)"
elif [ "$gates" = ask ] && [ -n "$guarded" ]; then
  guards="reverse-ponytail guards: a commit, a push or a write to GitHub waits at your permission prompt for the owner (gates: ask)"
  [ -n "$codex" ] && guards="$guards, unless approvals go to Codex's reviewer agent, which then answers the gate"
elif [ "$gates" = ask ]; then
  # The ask rules live in the guard files: with one missing, nothing asks.
  guards="reverse-ponytail guards: a commit, a push or a write to GitHub rests on the core's rules, as a guard file is missing (gates: ask)"
else
  guards="reverse-ponytail guards: a commit, a push or a write to GitHub rests on the core's rules (gates: rule-only)"
fi
[ -n "$guarded" ] && guards="$guards; forbidden commands are refused"
[ -n "$hooked" ] && guards="$guards; git's commit-msg and pre-push hooks are in place"
guards="$guards."

if [ -z "$codex" ] || [ -z "$jq" ]; then
  # Claude Code, which loads the files itself, or no jq to write JSON: the note alone, as plain text,
  # which both agents add to the session.
  printf '%s\n' "$guards"
  for s in ${gaps[@]+"${gaps[@]}"} ${said[@]+"${said[@]}"}; do printf 'reverse-ponytail: %s\n' "$s"; done
  exit 0
fi

core=$COPY
if [ ! -f "$COPY" ] && [ -f WORKFLOW.md ] && head -c 64 WORKFLOW.md | sed "1s/^$BOM//" | head -n 1 | grep -q '^<!-- reverse-ponytail core '; then
  core=WORKFLOW.md
fi

notes=(${gaps[@]+"${gaps[@]}"} ${said[@]+"${said[@]}"})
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
  printf '\n%s\n' "$guards"
  for n in "${notes[@]}"; do printf '\nreverse-ponytail: %s\n' "$n"; done
  for f in "${files[@]}"; do
    printf '\n===== %s =====\n\n' "$f"
    sed "1s/^$BOM//" "$f"
  done
} | jq -Rs '{hookSpecificOutput: {hookEventName: "SessionStart", additionalContext: .}}'
