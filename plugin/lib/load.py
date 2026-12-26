"""assent's loading hook (#24, part 6; #26; #17), in Python, run by the launcher (hooks/run.sh,
or hooks/run.ps1 for Codex on Windows) at a session's startup, after /clear and after each compaction.

It first replaces the project's copy of the core when this plugin carries a newer core (#26, part 1), in
both agents, and says so; then it lists the local rules a core newer than the local workflow's `Core:` line
may have made stale, read from the changelog (#5, part 3). Then, in Codex only, it hands the session the copy's
LOOP.md, the steps and when to read each one's rules in WORKFLOW.md (#94), or WORKFLOW.md itself where the copy
has no LOOP.md, the adapters the settings
choose for Codex, the local workflow and both settings files, each whole, as SessionStart's
additionalContext. The copy's backgrounds file (#27) is replaced with it and never handed: a session reads
a rule's background from it when the rule's edge is unclear. Claude Code imports the same files from CLAUDE.md, before this hook runs, so there it
hands only what it has to say. What the owner has to act on, a copy of the core that is not committed among it, goes
to the owner as well, at every run, as systemMessage, which each agent puts on screen (#69). Codex sets PLUGIN_ROOT for its hooks, to the folder it sets
CLAUDE_PLUGIN_ROOT to, and Claude Code sets only CLAUDE_PLUGIN_ROOT, so a PLUGIN_ROOT a user's shell holds
for something else does not count; the two are compared as folders. A folder with no .assent/ of this
plugin's is no assent project: nothing is done there, but where it was set up under the plugin's former
name (#102) the hook says that setup moves it. A settings file is read only when it is a JSON
object, as check-settings requires.

In assent itself, which keeps no copy, plugin/core/ stands for it when its WORKFLOW.md opens with
the core's version line (#64); a copy, where there is one, wins. No adapter is handed there, and nothing is replaced.
"""

import glob
import json
import os
import re
import subprocess
import sys

PLUGIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOM = b"\xef\xbb\xbf"
COPY = ".assent/core/WORKFLOW.md"
OWN = "plugin/core/WORKFLOW.md"
LOOP = ".assent/core/LOOP.md"
OWN_LOOP = "plugin/core/LOOP.md"
OWN_CHANGES = "plugin/core/CHANGES.md"
LOCAL = ".assent/WORKFLOW.md"
COMMITTED = ".assent/settings.json"
LOCALSET = ".assent/settings.local.json"
CHANGES = ".assent/core/CHANGES.md"
BACKGROUNDS = ".assent/core/WORKFLOW-BACKGROUND.md"
LICENSE = ".assent/core/LICENSE"
VERSION = re.compile(r"^<!-- (?:assent|reverse-ponytail) core ([0-9]+(?:\.[0-9]+)*) -->$")
NAME = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
# The update check (#5): the local workflow's `Core:` line, a changelog line it reads, a key and its left edge.
HEADER = re.compile(r"^Core: ([0-9]+(?:\.[0-9]+)*)\b")
SECTION = re.compile(r"^## ([0-9]+(?:\.[0-9]+)*)\b")
CHANGE = re.compile(r"^(?:- )?(Added|Changed|Retired) ")
KEY = re.compile(r"(?<![\w.])((?:rule|setting|adapter)\.[a-z0-9]+(?:\.[a-z0-9]+)*)")
ISSUE = re.compile(r"assent#([0-9]+)\b")
PROPOSED = re.compile(r"Proposed for core: (?:assent|reverse-ponytail)#([0-9]+)\b")
FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
RULE = re.compile(r'^- <a id="(localrule\.[a-z0-9.]+)"></a>\*\*[^*]*\*\*\s*(.*)$')
LINK = re.compile(r"\[([^\]]*)\]\(")
CAP = 9500  # what the note may hold: Claude Code keeps 10,000 characters of a hook's text
WINDOWS = os.name == "nt"
FOLDER = ".assent/core"
FORMER = ".reverse-ponytail"  # the project's folder while the plugin was named reverse-ponytail (#102)
SLOW = 5  # seconds git gets to say whether the copy is committed
SHOWN = []  # the owner's lines, which the agent puts on screen (#69)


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
    """The version on a core file's first line, `<!-- assent core 1.2.3 -->`, or None."""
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


def show(line):
    """A line for the owner, on screen; what the function returns is the session's."""
    SHOWN.append(line)


def uncommitted():
    """The line on a copy of the core git holds a change to, or None: where it is committed, git-ignored, or in no
    git repository. The committed copy's version says what the change is. None too for a copy that is missing, or
    that this plugin's newer core could not replace: that one is not to be committed. Git gets SLOW seconds a
    call, as the hook has 30 in all, and in Codex a session gets the core from it."""
    have, carry = version(COPY), version(os.path.join(PLUGIN, "core", "WORKFLOW.md"))
    if not have or (carry and newer(carry, have)):
        return None
    if not git("--no-optional-locks", "status", "--porcelain", "--untracked-files=normal", "--", FOLDER, timeout=SLOW):
        return None
    was = VERSION.match((git("show", f"HEAD:{COPY}", timeout=SLOW) or "").split("\n", 1)[0].rstrip("\r"))
    if was and was.group(1) != have:
        return f"the core's copy went from {was.group(1)} to {have} and is not committed yet.\n  What changed: {CHANGES}"
    return f"the core's copy, {FOLDER}/, has changes that are not committed yet."


def git(*args, timeout=30):
    try:
        r = subprocess.run(["git", *args], capture_output=True, text=True, timeout=timeout)
    except (OSError, ValueError, subprocess.TimeoutExpired):  # ValueError: a NUL or bytes that are not UTF-8
        return None
    return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None


MAIN = []


def main_checkout():
    """The main checkout of the git worktree this project is in: the first folder `git worktree list`
    names, where it holds a .git folder and is not this folder. None in the main checkout itself, outside
    git, where git fails (as where the main checkout was moved), for a bare repository and a submodule,
    whose first entry is a git folder, and where this folder is no folder git lists (#32). Looked up once, and only where a file is
    missing here."""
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
    folder's own .assent/settings.local.json, or, in a git worktree, which holds no git-ignored
    file, the main checkout's (#32). (None, None) where neither is there."""
    if os.path.isfile(LOCALSET):
        return LOCALSET, json_object(LOCALSET)
    main = main_checkout()
    if main and os.path.isfile(os.path.join(main, LOCALSET)):
        path = os.path.join(main, LOCALSET)
        return path, json_object(path)
    return None, None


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
    """Whether this is the core's own repository: its plugin/core/WORKFLOW.md opens with the version line."""
    return (first_line(OWN, 64) or "").startswith("<!-- assent core ")


def imports(name):
    """The import of the core's file `name` in the project's CLAUDE.md, as it stands there, or None (#94): a path
    after an @, anywhere in a line, written from the folder of the file that holds it."""
    line = re.compile(r"(?:^|\s)(@\S*\.assent/core/" + re.escape(name) + r")(?![\w-])")
    found = [line.search(text(p) or "") for p in ("CLAUDE.md", ".claude/CLAUDE.md")]
    return next((m.group(1) for m in found if m), None)


def replace_copy(codex, setup):
    """Replaces the copy when this plugin carries a newer core (#26, part 1); the lines it has to say.
    WORKFLOW.md, which holds the version line, goes last, so a replacement stopped part way leaves the
    old version and is tried again next time. The backgrounds file (#27), the license (#74) and LOOP.md (#94)
    go before it with the changelog, and a copy that has none yet gains them."""
    carried = os.path.join(PLUGIN, "core", "WORKFLOW.md")
    if not (os.path.isfile(COPY) and os.path.isfile(carried)):
        return []
    have, carry = version(COPY), version(carried)
    if not have:
        show(f"the version of the core's copy cannot be read: {setup}.")
        return [f"{COPY} has no version line, so its version cannot be read: {setup}."]
    if carry and newer(carry, have):
        pairs = [(os.path.join(PLUGIN, "core", "CHANGES.md"), CHANGES)]
        if os.path.isfile(os.path.join(PLUGIN, "core", "WORKFLOW-BACKGROUND.md")):
            pairs.append((os.path.join(PLUGIN, "core", "WORKFLOW-BACKGROUND.md"), BACKGROUNDS))
        if os.path.isfile(os.path.join(PLUGIN, "LICENSE")):  # MIT asks for its notice in every copy (#74)
            pairs.append((os.path.join(PLUGIN, "LICENSE"), LICENSE))
        for a in sorted(glob.glob(".assent/core/adapters/*.md")):
            mine = os.path.join(PLUGIN, "adapters", os.path.basename(a))
            if os.path.isfile(a) and os.path.isfile(mine):
                pairs.append((mine, a.replace(os.sep, "/")))
        # LOOP.md is new to the copy, or came with this same core in an update that was stopped before its end.
        first = os.path.isfile(os.path.join(PLUGIN, "core", "LOOP.md")) and (not os.path.isfile(LOOP) or version(LOOP) == carry)
        if os.path.isfile(os.path.join(PLUGIN, "core", "LOOP.md")):
            pairs.append((os.path.join(PLUGIN, "core", "LOOP.md"), LOOP))
        pairs.append((carried, COPY))
        for src, dst in pairs:
            if not put(src, dst):
                show(f"the core was not updated from {have} to {carry}: {dst} could not be written. It is tried again "
                     "at the next session start.")
                return [f"the copy of the core was not replaced from {have} to {carry}: {dst} could not be written. "
                        "It is tried again at the next session start."]
        said = [f"the copy of the core went from {have} to {carry} and is uncommitted."]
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
                log = raw[:6000].decode("utf-8", "ignore") + "\n[cut here: the whole is in .assent/core/CHANGES.md]"
            said.append(f"the changes from {have} to {carry}, from the copy's CHANGES.md:\n{log}")
        if first and imports("WORKFLOW.md"):  # said once, at the update that brings LOOP.md (#94)
            if codex:  # Claude Code shows its own line, at every start: note()
                show(f"CLAUDE.md loads the whole core, and the core now has a small file to load in its place: {setup}, "
                     "which offers the change.")
            said.append(f"CLAUDE.md loads {COPY} whole; the core now has {LOOP}, a small file to load in its place. "
                        f"Tell the owner, once: to change it, {setup}. Until then all works as before.")
        # A session started with its prompt (claude -p) read CLAUDE.md's imports before this hook
        # replaced the copy; an interactive one reads them with its first prompt, after it.
        if not codex:
            said.append(f"if the core in your context is still {have}, it was read before the replacement: before any "
                        f"other work, ask the owner for a /clear, so this session reads core {carry}.")
        return said
    if carry and newer(have, carry):
        show(f"this project's core is {have} and this agent's plugin carries {carry}: update the plugin in this agent.")
        return [f"this project's core is {have}; this agent's plugin carries {carry}: update assent in this agent."]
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


def update_check(room, pending):
    """The local rules a core newer than the local workflow's `Core:` line may have made stale (#5, part 3),
    as lines for the note, cut to `room` characters with one line saying how many more there are."""
    core = COPY if os.path.isfile(COPY) or not root_core() else OWN
    log = CHANGES if core == COPY else OWN_CHANGES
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
        show(f"{LOCAL} names no core version, so the local rules a newer core made stale cannot be listed. The agent asks you "
             "to add it.")
        return [f"{LOCAL} has no `Core:` line in its first 20 lines, so the rules a newer core may have made stale "
                f"cannot be listed: once its rules are checked against core {have}, add the line `Core: {have}` "
                "under its title, on the owner's yes."]
    if not newer(have, header):
        return []
    changelog = text(log)
    if changelog is None:
        show(f"{log} is missing, so the local rules core {have} may have made stale cannot be listed: run setup again.")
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
                parts.append(f"was proposed as assent#{n}, which {issues[n]} took in")
        if parts:
            found.append(f"- {name} " + "; and ".join(parts) + ".")
    head = (f"this project's local workflow was last checked against core {header}, and the core is {have}. ")
    rules = (f"{len(found)} local rule{'s' if len(found) > 1 else ''} may need a change for core {have}. The agent puts "
             "each to you, then raises" if found else
             f"no local rule names what core {have} changed. On your yes the agent raises")
    show(f"{rules} the `Core:` line in {LOCAL}." + (" Commit that file together with the core's copy." if pending else ""))
    if not found:
        return [head + f"No local rule names what changed: raise its `Core:` line to {have} on the owner's yes "
                "(rule.coreupdate)."]
    head += (f"Before any other work, read rule.coreupdate in {core}, then put each local rule below to the owner as it says: "
             "as remove, keep or reword, with the changelog line that named it. Offer remove only where you can say when "
             "the local rule is needed and where the core says it at that moment, and say both. Then raise its `Core:` "
             f"line to {have} on the owner's yes.")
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


def ours(name):
    """Whether the project's folder `name` is this plugin's: another program may keep a folder of the same name (#102)."""
    return any(os.path.isfile(os.path.join(name, f)) for f in ("WORKFLOW.md", "settings.json", "core/WORKFLOW.md"))


def former(codex, setup):
    """What a project set up under the plugin's former name is told (#102): nothing in it is read or changed. Where
    this machine's settings are in .assent/ already, another branch of the project is moved, and this one is not."""
    now = ("read whole, in order, the files AGENTS.md lists for this workflow" if codex else
           "the files CLAUDE.md loads from it hold, as they stand")
    if os.path.isfile(LOCALSET):
        show(f"this branch is from before the project moved to .assent/, so assent does not run in it: it gets the move by a "
             f"merge. Do not commit {LOCALSET} here: it holds this machine's own settings.")
        return (f"this branch is from before the project moved to .assent/: its workflow is still in {FORMER}/, and it gets the "
                f"move by a merge. {LOCALSET} holds this machine's own settings, and this branch's .gitignore may not name it: "
                f"do not commit it here. Until the merge {now}.")
    show(f"this project was set up while the plugin was named reverse-ponytail, so assent does not run in it yet: {setup}, "
         f"which offers to move {FORMER}/ to .assent/.")
    return (f"this project's workflow is still in {FORMER}/, the folder this plugin used under its former name, so assent "
            f"does not keep its core current. Tell the owner: {setup}, which offers to move it. Until then {now}.")


def note(codex, setup):
    """The note (#26, part 2; #34): a line for each thing the session should know about its files, none when
    there is nothing to say. Codex is told of a missing copy where it is handed the files."""
    gaps = []
    if not codex and not os.path.isfile(COPY) and not root_core():
        # Claude Code skips an import of a missing file with no word (issue24.question.7); Codex is told later.
        show(f"the copy of the core is missing, so this session runs without it: {setup}.")
        gaps.append(f"{COPY}, the copy of the core, is missing, so this session runs without the core: {setup}.")
    if not codex and os.path.isfile(COPY) and not os.path.isfile(LOOP) and imports("LOOP.md"):
        show(f"{LOOP}, which CLAUDE.md loads, is missing, so this session runs without the loop: {setup}.")
        gaps.append(f"{LOOP}, which CLAUDE.md loads, is missing, so this session runs without the loop: {setup}.")
    left = FORMER + "/settings.local.json"
    if os.path.isfile(left) and not os.path.isfile(LOCALSET):  # the project was moved in another clone (#102)
        show(f"this machine's settings are still in {left} and are not read: move that file to {LOCALSET}. A branch "
             "from before the move lists it as new: do not commit it there.")
        gaps.append(f"this project moved to .assent/, and this machine's settings are still in {left}, so they are not read: "
                    f"tell the owner to move that file to {LOCALSET}, and not to commit it on a branch from before the move.")
    whole = None if codex else imports("WORKFLOW.md")
    if whole and version(LOOP) and version(LOOP) == version(COPY):
        # The owner's alone, at every start until the line is changed (#94): the session is told once, at the update.
        show(f"CLAUDE.md loads the whole core. To load the small file in its place, change {whole} in it to "
             f"{whole[:-len('WORKFLOW.md')]}LOOP.md, or run /assent:setup, which offers the change.")
    if not codex and not os.path.isfile(LOCALSET) and machine_settings()[0]:
        gaps.append(f"this session is in a git worktree, whose folder lacks this machine's settings, {LOCALSET}; the "
                    f"main checkout's are at {machine_settings()[0]}.")
    return gaps


def handed(notes, setup, check):
    """The text Codex is handed: the note, then each file whole under its heading line, LOOP.md in place of the
    core where there is one (#94)."""
    core = COPY if os.path.isfile(COPY) or not root_core() else OWN
    files = []
    base = LOOP if core == COPY else OWN_LOOP
    if os.path.isfile(core):
        files.append(base if os.path.isfile(base) else core)
    else:
        show(f"the copy of the core is missing, so this session runs without it: {setup}.")
        notes.append(f"{COPY}, the copy of the core, is missing: {setup}.")
    def gap(line):
        show(line)
        notes.append(line)

    # The settings, read only when each file there is a JSON object; the adapters they choose for Codex.
    settings, values, bad = [], [], False
    for f in (COMMITTED, machine_settings()[0] or LOCALSET):
        if not os.path.isfile(f):
            continue
        value = json_object(f)
        if value is None:
            gap(f"{f} is not a JSON object, so the settings were not read: {check}.")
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
            adapter = f".assent/core/adapters/{kind}-{name}.md"
            if os.path.isfile(adapter):
                files.append(adapter)
            else:
                gap(f"{adapter}, the {kind} adapter the settings choose, is missing: {setup}.")
    if os.path.isfile(LOCAL):
        files.append(LOCAL)
    else:
        gap(f"{LOCAL}, the local workflow, is missing: {setup}.")
    if not bad:
        files += settings
    if base in files:
        out = ["assent: this project's workflow, handed at the session's start in place of the files AGENTS.md "
               "lists. Each file below is whole and follows its own heading line. The rules of each step are not below: "
               "LOOP.md says when to read them.\n"]
    else:
        out = ["assent: this project's workflow, handed whole at the session's start. Each file follows its "
               "own heading line.\n"]
    out += [f"\nassent: {n}\n" for n in notes]
    out += [f"\n===== {f} =====\n\n{text(f) or ''}" for f in files]
    return "".join(out)


def is_codex():
    a, b = os.environ.get("PLUGIN_ROOT"), os.environ.get("CLAUDE_PLUGIN_ROOT")
    return bool(a and b and (a == b or folder(a) == folder(b)))


def main():
    try:
        return run()
    except Exception as e:  # a fault of the hook's own: the session goes on, told so (#17)
        line = f"the loading hook failed ({e.__class__.__name__}) and stopped part way, so it may not have done all its work at this start."
        show(line)
        answer(f"assent: {line}\n")
        return 0


def answer(context):
    """One JSON object, as both agents read it: the session's text, and the owner's lines, which each agent shows."""
    out = {"systemMessage": "\n".join(f"assent: {s}" for s in SHOWN)} if SHOWN else {}
    if context:
        out["hookSpecificOutput"] = {"hookEventName": "SessionStart", "additionalContext": context}
    if out:
        sys.stdout.buffer.write((json.dumps(out, ensure_ascii=False) + "\n").encode("utf-8"))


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
    setup = "run assent's setup (" + ("$assent:setup)" if codex else "/assent:setup)")
    if not ours(".assent"):
        if ours(FORMER):
            answer(f"assent: {former(codex, setup)}\n")
        return 0
    # The settings check as Codex runs it (#17), for the note only Codex is given.
    root_env = os.environ.get("PLUGIN_ROOT", "")
    if WINDOWS:
        check = (f"run powershell -NoProfile -ExecutionPolicy Bypass -File \"{root_env}/hooks/run.ps1\" check-settings "
                 "in the project")
    else:
        check = f"run sh \"{root_env}/scripts/check-settings\" in the project"
    said = replace_copy(codex, setup)
    pending = uncommitted()
    if pending:
        show(pending)
    gaps = note(codex, setup)
    # What the note already holds, as Claude Code is given it: the update check takes what room is left.
    used = sum(len("assent: ") + len(s) + 1 for s in gaps + said)
    said += update_check(CAP - used, pending)
    # Claude Code loads the files itself: the note alone.
    context = handed(gaps + said, setup, check) if codex else "".join(f"assent: {s}\n" for s in gaps + said)
    answer(context)
    return 0


if __name__ == "__main__":
    sys.exit(main())
