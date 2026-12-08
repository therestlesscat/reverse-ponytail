"""reverse-ponytail's loading hook (#24, part 6; #26; #17), in Python, run by the launcher (hooks/run.sh,
or hooks/run.ps1 on Windows) at a session's startup, after /clear and after each compaction.

It first replaces the project's copy of the core when this plugin carries a newer core (#26, part 1), in
both agents, and says so; then it lists the local rules a core newer than the local workflow's `Core:` line
may have made stale, read from the changelog (#5, part 3). Then, in Codex only, it hands the session the copy, the adapters the settings
choose for Codex, the local workflow and both settings files, each whole, as SessionStart's
additionalContext. The copy's backgrounds file (#27) is replaced with it and never handed: a session reads
a rule's background from it when the rule's edge is unclear. Claude Code imports the same files from CLAUDE.md, before this hook runs, so there it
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
BACKGROUNDS = ".reverse-ponytail/core/WORKFLOW-BACKGROUND.md"
VERSION = re.compile(r"^<!-- reverse-ponytail core ([0-9]+(?:\.[0-9]+)*) -->$")
NAME = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
# The update check (#5): the local workflow's `Core:` line, a changelog line it reads, a key and its left edge.
HEADER = re.compile(r"^Core: ([0-9]+(?:\.[0-9]+)*)\b")
SECTION = re.compile(r"^## ([0-9]+(?:\.[0-9]+)*)\b")
CHANGE = re.compile(r"^(?:- )?(Added|Changed|Retired) ")
KEY = re.compile(r"(?<![\w.])((?:rule|setting|adapter)\.[a-z0-9]+(?:\.[a-z0-9]+)*)")
ISSUE = re.compile(r"reverse-ponytail#([0-9]+)\b")
PROPOSED = re.compile(r"Proposed for core: reverse-ponytail#([0-9]+)\b")
FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
RULE = re.compile(r'^- <a id="(localrule\.[a-z0-9.]+)"></a>\*\*[^*]*\*\*\s*(.*)$')
LINK = re.compile(r"\[([^\]]*)\]\(")
CAP = 9500  # what the note may hold: Claude Code keeps 10,000 characters of a hook's text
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


MAIN = []


def main_checkout():
    """The main checkout of the git worktree this project is in: the first folder `git worktree list`
    names, where it holds a .git folder and is not this folder. None in the main checkout itself, outside
    git, where git fails (as where the main checkout was moved), for a bare repository and a submodule,
    whose first entry is a git folder, and where this folder is no folder git lists (#32). Looked up once, and only where a file is
    missing here. A copy of guard.py's main_checkout(), as this file imports none of the plugin's."""
    if not MAIN:
        try:
            r = subprocess.run(["git", "worktree", "list", "--porcelain"], capture_output=True, text=True, timeout=30)
            listed = [x[len("worktree "):] for x in r.stdout.split("\n")
                      if x.startswith("worktree ") and r.returncode == 0]
        except (OSError, ValueError, subprocess.TimeoutExpired):
            listed = []
        here = folder(os.getcwd()) in {folder(x) for x in listed[1:]}
        MAIN.append(listed[0] if here and os.path.isdir(os.path.join(listed[0], ".git")) else None)
    return MAIN[0]


def machine_settings():
    """(the path of this machine's settings file the session reads, its JSON object or None): the
    folder's own .reverse-ponytail/settings.local.json, or, in a git worktree, which holds no git-ignored
    file, the main checkout's (#32). (None, None) where neither is there."""
    if os.path.isfile(LOCALSET):
        return LOCALSET, json_object(LOCALSET)
    main = main_checkout()
    if main and os.path.isfile(os.path.join(main, LOCALSET)):
        path = os.path.join(main, LOCALSET)
        return path, json_object(path)
    return None, None


def other_spellings(committed, merged):
    """The spellings of git and gh only this machine's settings name, as written: Codex's local rules file
    holds their rules, and setup writes it only where there are some. A copy of the test in guards.py's
    codex_expected(): plain spellings first, compared as written."""
    def spellings(value, program):
        commands = value.get("commands") if isinstance(value, dict) else None
        named = commands.get(program) if isinstance(commands, dict) else None
        out = [program]
        for x in named if isinstance(named, list) else []:
            if isinstance(x, str) and x not in out:
                out.append(x)
        return out
    return [x for program in ("git", "gh") for x in spellings(merged, program) if x not in spellings(committed, program)]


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
    old version and is tried again next time. The backgrounds file (#27) goes with the changelog, and a
    copy that has none yet gains it."""
    carried = os.path.join(PLUGIN, "core", "WORKFLOW.md")
    if not (os.path.isfile(COPY) and os.path.isfile(carried)):
        return []
    have, carry = version(COPY), version(carried)
    if not have:
        return [f"{COPY} has no version line, so its version cannot be read: {setup}."]
    if carry and newer(carry, have):
        pairs = [(os.path.join(PLUGIN, "core", "CHANGES.md"), CHANGES)]
        if os.path.isfile(os.path.join(PLUGIN, "core", "WORKFLOW-BACKGROUND.md")):
            pairs.append((os.path.join(PLUGIN, "core", "WORKFLOW-BACKGROUND.md"), BACKGROUNDS))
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


def changed_keys(changelog, header, core):
    """{key: [(verb, version)]} and {issue: version} of the changelog's Added, Changed and Retired lines in its
    sections newer than `header` and not newer than `core`; Background lines are not read."""
    keys, issues, at, fenced = {}, {}, None, False
    for line in changelog.split("\n"):
        line = line.rstrip("\r")
        if FENCE.match(line):  # an example in a fence is not a change, as the key check reads it
            fenced = not fenced
            continue
        if fenced:
            continue
        if line.startswith("## "):
            m = SECTION.match(line)
            at = m.group(1) if m and newer(m.group(1), header) and not newer(m.group(1), core) else None
            continue
        m = CHANGE.match(line) if at else None
        if not m:
            continue
        key = KEY.search(line, m.end())
        if key:
            keys.setdefault(key.group(1), []).append((m.group(1).lower(), at))
        for n in ISSUE.findall(line):
            issues.setdefault(n, at)
    return keys, issues


def local_items(local):
    """[(name, text)] of the local workflow's rules that are not retired, each up to the next item, heading or
    blank line not followed by an indented one, and of its Settings lines, named by their first link."""
    items, current, settings = [], None, False
    lines = [line.rstrip("\r") for line in local.split("\n")]
    for i, line in enumerate(lines):
        if not line.strip():
            following = lines[i + 1] if i + 1 < len(lines) else ""
            if not following.startswith((" ", "\t")):
                current = None
            continue
        if line.startswith("#"):
            settings = line.strip() == "## Settings"
            current = None
            continue
        if line.startswith("- "):
            current = None
            m = RULE.match(line)
            if m and not m.group(2).startswith("Retired"):
                current = [m.group(1), line]
            elif settings:
                first = LINK.search(line)
                current = ["the Settings line for " + (first.group(1) if first else line[2:40]), line]
            if current:
                items.append(current)
        elif current is not None and line.strip():
            current[1] += "\n" + line
    return [(name, body) for name, body in items]


def update_check(room):
    """The local rules a core newer than the local workflow's `Core:` line may have made stale (#5, part 3),
    as lines for the note, cut to `room` characters with one line saying how many more there are."""
    core = COPY if os.path.isfile(COPY) or not root_core() else "WORKFLOW.md"
    log = CHANGES if core == COPY else "CHANGES.md"
    have = version(core)
    local = text(LOCAL)
    if not have or local is None:
        return []
    header = None
    for line in local.split("\n")[:20]:
        m = HEADER.match(line.rstrip("\r"))
        if m:
            header = m.group(1)
            break
    if header is None:
        return [f"{LOCAL} has no `Core:` line in its first 20 lines, so the rules a newer core may have made stale "
                f"cannot be listed: once its rules are checked against core {have}, add the line `Core: {have}` "
                "under its title, on the owner's yes."]
    if not newer(have, header):
        return []
    changelog = text(log)
    if changelog is None:
        return [f"{log}, the core's changelog, is missing, so the local rules core {have} may have made stale since "
                f"{header} cannot be listed."]
    keys, issues = changed_keys(changelog, header, have)
    found = []
    for name, body in local_items(local):
        parts = []
        named = [k for k in dict.fromkeys(m.group(1) for m in KEY.finditer(body)) if k in keys]
        for k in named:
            at = {}
            for verb, v in keys[k]:
                at.setdefault(verb, []).append(v)
            parts.append(k + ", " + " and ".join(f"{verb} in {' and '.join(vs)}" for verb, vs in at.items()))
        if named:
            parts = ["names " + "; ".join(parts)]
        for n in dict.fromkeys(PROPOSED.findall(body)):
            if n in issues:
                parts.append(f"was proposed as reverse-ponytail#{n}, which {issues[n]} took in")
        if parts:
            found.append(f"- {name} " + "; and ".join(parts) + ".")
    head = (f"this project's local workflow was last checked against core {header}, and the core is {have}. ")
    if not found:
        return [head + f"No local rule names what changed: raise its `Core:` line to {have} on the owner's yes "
                "(rule.coreupdate)."]
    head += ("Before any other work, put each local rule below to the owner as remove, keep or reword, with the "
             f"changelog line that named it (rule.coreupdate); then raise its `Core:` line to {have} on the owner's yes.")
    lines, used = [], len(head) + 20
    for i, line in enumerate(found):
        more = len(found) - i - 1
        tail = (f"\n- and {len(found) - i} more local rules name keys this core touched; the changelog's lines newer "
                f"than {header} name them.")
        if used + len(line) + 1 + (len(tail) if more else 0) > room:
            lines.append(tail.lstrip("\n"))
            break
        lines.append(line)
        used += len(line) + 1
    return [head + "\n" + "\n".join(lines)]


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
    guarded, missing = True, False
    top = folder(cwd) == folder(os.getcwd())
    for f in ([".codex/rules/reverse-ponytail.rules"] if codex else [".claude/settings.json", ".claude/settings.local.json"]):
        if os.path.isfile(f):
            continue
        missing = True
        if f == ".claude/settings.local.json" and not WINDOWS:
            # Claude Code reads a worktree's main checkout's file too (#32); missing there as well, a session in
            # the top folder still has .claude/settings.json's rules, which ask for plain git and gh.
            main = main_checkout()
            if main and os.path.isfile(os.path.join(main, f)):
                missing = False
                continue
            if top:
                gaps.append(f"{f} is missing, so its rules are not loaded: those for this machine's other spellings of "
                            "git and gh, where the settings name any, and every rule in a session started in a "
                            f"subfolder: {setup}.")
                continue
        gaps.append(f"{f}, a guard file, is missing: {setup}.")
        guarded = False
    if codex and not os.path.isfile(".codex/rules/reverse-ponytail.local.rules"):
        gaps += local_rules_gap(settings, gates, setup)
    if not codex and not os.path.isfile(LOCALSET) and machine_settings()[0]:
        gaps.append(f"this session is in a git worktree, whose folder lacks this machine's settings, {LOCALSET}; the "
                    f"main checkout's are at {machine_settings()[0]}.")
    if missing:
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


def local_rules_gap(settings, gates, setup):
    """Codex's gap line where .codex/rules/reverse-ponytail.local.rules is missing from the session's
    folder while this machine's settings name a spelling the committed settings do not: Codex loads that
    file only from the folder a session starts in, so a git worktree has none (#32)."""
    path, value = machine_settings()
    if value is None:
        return []
    others = other_spellings(settings, merge(settings or {}, value))
    if not others:
        return []
    names = ", ".join(dict.fromkeys(re.split(r"[\\/]", x)[-1] for x in others))
    f, them = ".codex/rules/reverse-ponytail.local.rules", f"this machine's other spellings of git and gh ({names})"
    if gates == "rule-only":
        what = f"no rule refuses a forbidden command in {them}" + (
            ", and the command guard is off on Windows" if WINDOWS else "; the command guard does")
    elif WINDOWS:
        what = f"nothing asks or refuses a commit, a push or a write to GitHub in {them}"
    else:
        what = (f"no rule asks for {them}: the command guard refuses a commit, a push or a write to GitHub in them, and "
                "the owner runs it")
    if path == LOCALSET:
        fix = setup[0].upper() + setup[1:]
    elif os.path.isfile(os.path.join(main_checkout(), f)):
        fix = "In this worktree, copy the main checkout's file into this folder and start a new session"
    else:
        fix = ("In this worktree, run reverse-ponytail's setup ($reverse-ponytail:setup) in the main checkout, copy the "
               "file it writes into this folder and start a new session")
    return [f"{f} is missing, so {what}. {fix}."]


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
    for f in (COMMITTED, machine_settings()[0] or LOCALSET):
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
    # What the note already holds, as Claude Code is given it: the update check takes what room is left.
    used = len(guards) + 1 + sum(len("reverse-ponytail: ") + len(s) + 1 for s in gaps + said)
    said += update_check(CAP - used)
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
