"""reverse-ponytail's loading hook (#24, part 6; #26; #17), in Python, run by the launcher (hooks/run.sh,
or hooks/run.ps1 on Windows) at a session's startup, after /clear and after each compaction.

It first replaces the project's copy of the core when this plugin carries a newer core (#26, part 1), in
both agents, and says so. Then, in Codex only, it hands the session the copy, the adapters the settings
choose for Codex, the local workflow and both settings files, each whole, as SessionStart's
additionalContext. Claude Code imports the same files from CLAUDE.md, before this hook runs, so there it
hands only what it has to say, as plain text. Codex sets PLUGIN_ROOT for its hooks, to the folder it sets
CLAUDE_PLUGIN_ROOT to, and Claude Code sets only CLAUDE_PLUGIN_ROOT, so a PLUGIN_ROOT a user's shell holds
for something else does not count; the two are compared as folders. A folder with no .reverse-ponytail/
is no reverse-ponytail project: nothing is done there. A settings file is read only when it is a JSON
object, as check-settings requires.

In reverse-ponytail itself, which keeps no copy, the root WORKFLOW.md stands for it when it opens with the
core's version line; a copy, where there is one, wins. No adapter is handed there, and nothing is replaced.
"""

import glob
import json
import os
import re
import subprocess
import sys

PLUGIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOM = b"\xef\xbb\xbf"
COPY = ".reverse-ponytail/core/WORKFLOW.md"
LOCAL = ".reverse-ponytail/WORKFLOW.md"
COMMITTED = ".reverse-ponytail/settings.json"
LOCALSET = ".reverse-ponytail/settings.local.json"
CHANGES = ".reverse-ponytail/core/CHANGES.md"
VERSION = re.compile(r"^<!-- reverse-ponytail core ([0-9]+(?:\.[0-9]+)*) -->$")
NAME = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
WINDOWS = os.name == "nt"


def folder(path):
    """A folder as this system compares it: Windows ignores case and the slashes' direction."""
    try:
        return os.path.normcase(os.path.realpath(path))
    except (OSError, ValueError):
        return None


def read_bytes(path, limit=None):
    try:
        with open(path, "rb") as f:
            data = f.read(limit) if limit else f.read()
    except OSError:
        return None
    return data[len(BOM):] if data.startswith(BOM) else data


def text(path):
    data = read_bytes(path)
    return None if data is None else data.decode("utf-8", "replace")


def first_line(path, limit):
    data = read_bytes(path, limit)
    return None if data is None else data.split(b"\n", 1)[0].rstrip(b"\r").decode("utf-8", "replace")


def version(path):
    """The version on a core file's first line, `<!-- reverse-ponytail core 1.2.3 -->`, or None."""
    m = VERSION.match(first_line(path, 200) or "")
    return m.group(1) if m else None


def newer(a, b):
    """Whether version a is newer than version b, field by field as numbers: 0.10.0 after 0.9.0."""
    x, y = [int(n) for n in a.split(".")], [int(n) for n in b.split(".")]
    width = max(len(x), len(y))
    return x + [0] * (width - len(x)) > y + [0] * (width - len(y))


def put(src, dst):
    """Copy src over dst: written beside it under a name holding this process's id, then moved over it."""
    tmp = f"{dst}.{os.getpid()}.tmp"
    try:
        with open(src, "rb") as f:
            data = f.read()
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, dst)
        return True
    except OSError:
        try:
            os.remove(tmp)
        except OSError:
            pass
        return False


def git(*args):
    try:
        r = subprocess.run(["git", *args], capture_output=True, text=True, timeout=30)
    except (OSError, ValueError, subprocess.TimeoutExpired):  # ValueError: a NUL or bytes that are not UTF-8
        return None
    return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None


def json_object(path):
    """The file's JSON object, or None where it is not one."""
    try:
        value = json.loads(read_bytes(path).decode("utf-8"))
    except (AttributeError, ValueError):
        return None
    return value if isinstance(value, dict) else None


def merge(a, b):
    """b over a, objects key by key, as jq's `*` merges them."""
    if isinstance(a, dict) and isinstance(b, dict):
        out = dict(a)
        for k, v in b.items():
            out[k] = merge(a.get(k), v)
        return out
    return b


def root_core():
    return (first_line("WORKFLOW.md", 64) or "").startswith("<!-- reverse-ponytail core ")


def replace_copy(codex, setup):
    """Replaces the copy when this plugin carries a newer core (#26, part 1); the lines it has to say.
    WORKFLOW.md, which holds the version line, goes last, so a replacement stopped part way leaves the
    old version and is tried again next time."""
    carried = os.path.join(PLUGIN, "core", "WORKFLOW.md")
    if not (os.path.isfile(COPY) and os.path.isfile(carried)):
        return []
    have, carry = version(COPY), version(carried)
    if not have:
        return [f"{COPY} has no version line, so its version cannot be read: {setup}."]
    if carry and newer(carry, have):
        pairs = [(os.path.join(PLUGIN, "core", "CHANGES.md"), CHANGES)]
        for a in sorted(glob.glob(".reverse-ponytail/core/adapters/*.md")):
            mine = os.path.join(PLUGIN, "adapters", os.path.basename(a))
            if os.path.isfile(a) and os.path.isfile(mine):
                pairs.append((mine, a.replace(os.sep, "/")))
        pairs.append((carried, COPY))
        for src, dst in pairs:
            if not put(src, dst):
                return [f"the copy of the core was not replaced from {have} to {carry}: {dst} could not be written. "
                        "It is tried again at the next session start."]
        said = [f"the copy of the core went from {have} to {carry} and is uncommitted: commit it on its own, "
                f"\"core {have} to {carry}\", on the owner's yes, staged by path."]
        # The changelog's text between the two versions: its sections above the copy's version, newest
        # first, cut to keep the note under Claude Code's 10,000-character cap on a hook's text.
        log, on = [], False
        for line in (text(CHANGES) or "").split("\n"):
            line = line[:-1] if line.endswith("\r") else line
            if line.startswith("## "):
                if line.split()[1:2] == [have]:
                    break
                on = True
            if on:
                log.append(line)
        log = "\n".join(log).rstrip("\n")
        if log:
            raw = log.encode("utf-8")
            if len(raw) > 6000:
                log = raw[:6000].decode("utf-8", "ignore") + "\n[cut here: the whole is in .reverse-ponytail/core/CHANGES.md]"
            said.append(f"the changes from {have} to {carry}, from the copy's CHANGES.md:\n{log}")
        # A session started with its prompt (claude -p) read CLAUDE.md's imports before this hook
        # replaced the copy; an interactive one reads them with its first prompt, after it.
        if not codex:
            said.append(f"if the core in your context is still {have}, it was read before the replacement: before any "
                        f"other work, ask the owner for a /clear, so this session reads core {carry}.")
        return said
    if carry and newer(have, carry):
        return [f"this project's core is {have}; this agent's plugin carries {carry}: update reverse-ponytail in this agent."]
    return []


def note(codex, cwd, hook_input, setup):
    """The note (#26, part 2; #29): which guards hold in this session, in one line when all of them do, and
    a line for each gap. It reads files, git's hooks' marker lines, the session's folder and the hook's
    input; whether a guard file holds every rule is #25's guard check. (guards line, [gaps])"""
    settings = json_object(COMMITTED) if os.path.isfile(COMMITTED) else None
    # Read from settings.json only, and `rule-only` only in those words, as #25's guards.gates reads it.
    gates = "rule-only" if settings and settings.get("gates") == "rule-only" else "ask"
    gaps = []
    if not codex and not os.path.isfile(COPY) and not root_core():
        # Claude Code skips an import of a missing file with no word (issue24.question.7); Codex is told later.
        gaps.append(f"{COPY}, the copy of the core, is missing, so this session runs without the core: {setup}.")
    guarded = True
    for f in ([".codex/rules/reverse-ponytail.rules"] if codex else [".claude/settings.json", ".claude/settings.local.json"]):
        if not os.path.isfile(f):
            gaps.append(f"{f}, a guard file, is missing: {setup}.")
            guarded = False
    if not guarded:
        gaps.append("whether the guard files hold every rule the settings call for is what `reverse-ponytail-guards "
                    "check` says; this note does not run it.")
    hooks = git("rev-parse", "--git-path", "hooks")
    hooked = bool(hooks)
    for h in ("commit-msg", "pre-push") if hooks else ():
        what = "an attribution line" if h == "commit-msg" else "a forced push or an attribution line in a pushed commit"
        path = os.path.join(hooks, h)
        lines = (text(path) or "").split("\n") if os.path.isfile(path) else []
        marker = lines[1].rstrip("\r") if len(lines) > 1 else ""
        if not os.path.isfile(path):
            gaps.append(f"git's {h} hook is missing from {hooks}: git no longer refuses {what} until it is put back: {setup}.")
        elif not (marker == "# reverse-ponytail git hook" or marker.startswith("# reverse-ponytail git hook ")):
            gaps.append(f"git's {h} hook in {hooks} is another program's: git no longer refuses {what} until it is put "
                        f"back: {setup}.")
        elif not WINDOWS and not os.access(path, os.X_OK):  # git for Windows runs a hook whatever its mode
            gaps.append(f"git's {h} hook in {hooks} is not executable, so git does not run it: git no longer refuses "
                        f"{what} until it is put back: {setup}.")
        else:
            continue
        hooked = False
    if not codex and folder(cwd) != folder(os.getcwd()):
        gaps.append("this session started below the project's top folder, so only .claude/settings.local.json's rules "
                    "load in it, not .claude/settings.json's (on Windows neither: start sessions in the top folder).")
    off = False
    mode = hook_input.get("permission_mode") if codex and isinstance(hook_input, dict) else None
    if mode in ("bypassPermissions", "dontAsk"):
        off = True
        gaps.append(f"approvals were off at this session's start (permission_mode {mode}): a prompt line refuses a "
                    "commit, a push or a write to GitHub instead of asking, so the owner runs it.")
    head = "reverse-ponytail guards: a commit, a push or a write to GitHub"
    if gates == "ask" and guarded and off:
        guards = f"{head} is refused by the rules files' prompt lines, as approvals are off (gates: ask)"
    elif gates == "ask" and guarded:
        guards = f"{head} waits at your permission prompt for the owner (gates: ask)"
        if codex:
            guards += ", unless approvals go to Codex's reviewer agent, which then answers the gate"
    elif gates == "ask":
        # The ask rules live in the guard files: with one missing, nothing asks.
        guards = f"{head} rests on the core's rules, as a guard file is missing (gates: ask)"
    else:
        guards = f"{head} rests on the core's rules (gates: rule-only)"
    if guarded:
        guards += "; forbidden commands are refused"
    if hooked:
        guards += "; git's commit-msg and pre-push hooks are in place"
    # The command guard (#29) acts where settings.json is found, under either gate, and steps aside on
    # Windows until #28 (issue29.question.6); without Python this hook does not run at all.
    if os.path.isfile(COMMITTED) and not WINDOWS:
        guards += "; the command guard refuses forbidden commands in any form"
        if gates == "ask":
            guards += ", and gated ones in a form the rules cannot see"
    elif os.path.isfile(COMMITTED):
        gaps.append("the command guard is off on Windows until #28.")
    return guards + ".", gaps


def handed(guards, notes, setup, check):
    """The text Codex is handed: the note, then each file whole under its heading line."""
    core = COPY if os.path.isfile(COPY) or not root_core() else "WORKFLOW.md"
    files = []
    if os.path.isfile(core):
        files.append(core)
    else:
        notes.append(f"{COPY}, the copy of the core, is missing: {setup}.")
    # The settings, read only when each file there is a JSON object; the adapters they choose for Codex.
    settings, values, bad = [], [], False
    for f in (COMMITTED, LOCALSET):
        if not os.path.isfile(f):
            continue
        value = json_object(f)
        if value is None:
            notes.append(f"{f} is not a JSON object, so the settings were not read: {check}.")
            settings, values, bad = [], [], True
        elif not bad:
            settings.append(f)
            values.append(value)
    if not bad and core == COPY and values:
        merged = {}
        for v in values:
            merged = merge(merged, v)
        adapters = merged.get("adapters") if isinstance(merged.get("adapters"), dict) else {}
        plandoc = adapters.get("plandoc") if isinstance(adapters.get("plandoc"), dict) else {}
        for kind, entry in (("testrun", adapters.get("testrun")), ("plandoc", plandoc.get("codex"))):
            name = entry.get("name") if isinstance(entry, dict) else None
            if not (isinstance(name, str) and NAME.fullmatch(name)):
                continue
            adapter = f".reverse-ponytail/core/adapters/{kind}-{name}.md"
            if os.path.isfile(adapter):
                files.append(adapter)
            else:
                notes.append(f"{adapter}, the {kind} adapter the settings choose, is missing: {setup}.")
    if os.path.isfile(LOCAL):
        files.append(LOCAL)
    else:
        notes.append(f"{LOCAL}, the local workflow, is missing: {setup}.")
    if not bad:
        files += settings
    out = ["reverse-ponytail: this project's workflow, handed whole at the session's start. Each file follows its "
           f"own heading line.\n\n{guards}\n"]
    out += [f"\nreverse-ponytail: {n}\n" for n in notes]
    out += [f"\n===== {f} =====\n\n{text(f) or ''}" for f in files]
    return "".join(out)


def is_codex():
    a, b = os.environ.get("PLUGIN_ROOT"), os.environ.get("CLAUDE_PLUGIN_ROOT")
    return bool(a and b and (a == b or folder(a) == folder(b)))


def main():
    try:
        return run()
    except Exception as e:  # a fault of the hook's own: the session goes on, told so (#17)
        sys.stdout.buffer.write(f"reverse-ponytail: the loading hook failed ({e.__class__.__name__}), so it did nothing "
                                "at this start.\n".encode("utf-8"))
        return 0


def run():
    codex = is_codex()
    try:
        hook_input = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    except ValueError:
        hook_input = None
    cwd = hook_input.get("cwd") if isinstance(hook_input, dict) and isinstance(hook_input.get("cwd"), str) else None
    cwd = cwd or os.getcwd()
    root = git("-C", cwd, "rev-parse", "--show-toplevel") or cwd
    try:
        os.chdir(root)
    except OSError:
        return 0
    if not os.path.isdir(".reverse-ponytail"):
        return 0
    setup = "run reverse-ponytail's setup (" + ("$reverse-ponytail:setup)" if codex else "/reverse-ponytail:setup)")
    # The settings check as Codex runs it (#17), for the note only Codex is given.
    root_env = os.environ.get("PLUGIN_ROOT", "")
    if WINDOWS:
        check = (f"run powershell -NoProfile -ExecutionPolicy Bypass -File \"{root_env}/hooks/run.ps1\" check-settings "
                 "in the project")
    else:
        check = f"run sh \"{root_env}/bin/check-settings\" in the project"
    said = replace_copy(codex, setup)
    guards, gaps = note(codex, cwd, hook_input, setup)
    if not codex:
        # Claude Code, which loads the files itself: the note alone, as plain text.
        out = guards + "\n" + "".join(f"reverse-ponytail: {s}\n" for s in gaps + said)
    else:
        context = handed(guards, gaps + said, setup, check)
        out = json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": context}},
                         ensure_ascii=False) + "\n"
    sys.stdout.buffer.write(out.encode("utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
