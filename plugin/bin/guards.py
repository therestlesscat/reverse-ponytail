"""The guards setup writes (#25, parts 2 and 3): the rules, worked out from a project's settings.

Claude Code's ask and deny rules go in two files. `.claude/settings.json`, committed, holds the rules
for the spellings `settings.json` names; `.claude/settings.local.json`, git-ignored, holds them for
every spelling, the plain ones again, as only the local file loads in a session started in a
subfolder (issue25.question.9). Each rule is written as `Bash(...)` and as `PowerShell(...)`: on
Windows a scoped Bash deny rule alone turns Claude Code's PowerShell tool off. Claude Code matches a
program by its base name, so a spelling is written by its base name.

The ask rules are written only when `gates` is `ask`; the deny rules always. Deny rules keep the plain
shape, the flag straight after the subcommand, as a `*` before their words would also match a commit
message naming them (issue25.question.10).
"""

import json
import os
import re

import settings

CLAUDE = ".claude/settings.json"
CLAUDE_LOCAL = ".claude/settings.local.json"
TOOLS = ("Bash", "PowerShell")

# git: what each rule's program is followed by.
GIT_ASK = ("commit *", "* commit *", "* commit", "push *", "* push *", "* push")
GIT_DENY = (
    # staging everything (rule.stagebypath)
    "add -A*", "add --all*", "add .", "add . *", "commit -a*", "commit --all *",
    # setting files aside or discarding them (rule.nostash)
    "stash*", "checkout -- *", "checkout * -- *", "reset --hard*", "reset * --hard*",
    # skipping git's hooks
    "commit *--no-verify*", "push *--no-verify*", "commit -n*", "-c core.hooksPath*", "-c core.hookspath*",
    # a forced push (rule.push)
    "push *--force*", "push -f*", "push * -f*", "push * +*",
    # an attribution line in -m (rule.noattribution)
    "commit *Co-Authored-By*", "commit *Co-authored-by*", "commit *Claude-Session*",
    "commit *Generated with Claude*", "commit *Generated with [Claude*", "commit *Generated with Codex*",
)
# gh: the commands that write to GitHub, each asked when `gates` is `ask`.
GH_WRITES = (
    ("issue", ("create", "comment", "edit", "close", "reopen", "delete", "transfer", "lock", "unlock",
               "pin", "unpin")),
    ("pr", ("create", "comment", "edit", "merge", "close", "reopen", "review", "ready")),
    ("release", ("create", "edit", "delete", "upload")),
    ("label", ("create", "edit", "delete", "clone")),
    ("repo", ("create", "edit", "delete", "rename", "archive")),
    ("gist", ("create", "edit", "delete")),
    ("workflow", ("run",)),
    ("run", ("rerun", "cancel")),
    ("secret", ("set", "delete")),
    ("variable", ("set", "delete")),
)
GH_API = ("*-X*", "*--method*", "*-f *", "*-F *", "*--field*", "*--raw-field*", "*--input*")
GH_ASK = tuple(f"{group} {sub} *" for group, subs in GH_WRITES for sub in subs) + tuple(f"api {f}" for f in GH_API)
# Stopping processes by a pattern (rule.timelimit): no program of the settings in them.
PROCESS_DENY = ("pkill -f*", "killall*")

PLAIN = {"git": ["git"], "gh": ["gh"]}
RULE = re.compile(r"^(Bash|PowerShell)\((.+)\)$", re.S)


def base(spelling):
    """A spelling's program by its base name: the last part of a path, either slash."""
    return re.split(r"[\\/]", spelling.strip().strip('"').strip("'"))[-1]


def read_settings(root):
    """(the committed settings, the merged settings, [failure]); a file without `gates` reads as `ask`,
    without `commands` as plain `git` and `gh`."""
    committed, fails = settings.load(root, settings.COMMITTED)
    local, more = settings.load(root, settings.LOCAL)
    fails += more
    if committed is None and not fails:
        fails.append(f"{settings.COMMITTED}: missing: setup writes it")
    if fails:
        return None, None, fails
    merged = settings.merge(committed, local or {})
    return committed, merged, []


def gates(value):
    """The gate settings.json sets: `rule-only` only where it says so in those words; anything else,
    a missing key or a mistyped value, reads as `ask`, so a typo never drops a gate. A `gates` in
    settings.local.json is not read: one machine's file does not change what every contributor gets."""
    return "rule-only" if isinstance(value, dict) and value.get("gates") == "rule-only" else "ask"


def named(value, program):
    """`program`'s spellings `value` names; plain `git` and `gh` are always guarded, so they come first
    whether named or not."""
    n = (value.get("commands") or {}).get(program) if isinstance(value, dict) else None
    return PLAIN[program] + [s for s in (n if isinstance(n, list) else []) if isinstance(s, str)]


def commands(value, program):
    """The base names of `program`'s spellings in `value`, plain first."""
    out = []
    for s in named(value, program):
        b = base(s)
        if b and b not in out:
            out.append(b)
    return out


def claude_rules(gits, ghs, gate):
    """{'ask': [...], 'deny': [...]} for these base names of git and gh, under `gate`."""
    ask, deny = [], []
    for tool in TOOLS:
        if gate == "ask":
            ask += [f"{tool}({g} {t})" for g in gits for t in GIT_ASK]
            ask += [f"{tool}({h} {t})" for h in ghs for t in GH_ASK]
        deny += [f"{tool}({g} {t})" for g in gits for t in GIT_DENY]
        deny += [f"{tool}({t})" for t in PROCESS_DENY]
    return {"ask": ask, "deny": deny}


def expected(committed, merged):
    """What each of Claude Code's files holds of ours: the committed file for the spellings
    settings.json names, the local file for every spelling."""
    gate = gates(committed)
    return {
        CLAUDE: claude_rules(commands(committed, "git"), commands(committed, "gh"), gate),
        CLAUDE_LOCAL: claude_rules(commands(merged, "git"), commands(merged, "gh"), gate),
    }


def own(rule, gits=(), ghs=()):
    """Whether `rule` is exactly one the command would write: a git tail after git, git.exe or a git
    spelling the settings name, a gh tail after gh, gh.exe or a gh spelling they name, or a process
    rule (issue25.question.13). A rule naming any other program is the user's own and is never
    removed; a spelling dropped from the settings leaves its rules in place."""
    if not isinstance(rule, str):
        return False
    for tool in TOOLS:
        for t in PROCESS_DENY:
            if rule == f"{tool}({t})":
                return True
    m = RULE.match(rule)
    if not m:
        return False
    body = m.group(2)
    return (any(body == f"{p} {t}" for p in {"git", "git.exe", *gits} for t in GIT_ASK + GIT_DENY)
            or any(body == f"{p} {t}" for p in {"gh", "gh.exe", *ghs} for t in GH_ASK))


def permissions(value):
    """The ask and deny lists of one Claude Code settings value; [] where missing."""
    p = value.get("permissions") if isinstance(value, dict) else None
    p = p if isinstance(p, dict) else {}
    return {k: [r for r in p.get(k, []) if isinstance(r, str)] if isinstance(p.get(k), list) else []
            for k in ("ask", "deny")}


def check_claude(root, path, want, gits=(), ghs=()):
    """The failures of one of Claude Code's files against `want`."""
    value, fails = settings.load(root, path)
    if fails:
        return fails
    if value is None:
        return [f"{path}: missing: setup writes it"]
    have = permissions(value)
    for kind in ("ask", "deny"):
        for r in want[kind]:
            if r not in have[kind]:
                fails.append(f"{path}: permissions.{kind} lacks {r}")
        for r in have[kind]:
            if r not in want[kind] and own(r, gits, ghs):
                fails.append(f"{path}: permissions.{kind} holds {r}, which the settings no longer call for")
    return fails


def dumps(value):
    return json.dumps(value, indent=2, ensure_ascii=False) + "\n"


def plan_claude(root, path, want, gits=(), ghs=()):
    """(the file's text now or None, its new value, [added], [removed], failure or None) for one of
    Claude Code's files. Every key and rule of the user's is kept; a rule of ours the settings no
    longer call for is removed (issue25.question.13)."""
    full = os.path.join(root, path)
    value, fails = settings.load(root, path)
    if fails:
        return None, None, [], [], fails[0] + "; left as it is"
    text = open(full, encoding="utf-8-sig").read() if value is not None else None
    if value is None:
        value = {}
    if not isinstance(value, dict) or not isinstance(value.get("permissions", {}), dict):
        return text, None, [], [], f"{path}: its permissions are not an object; left as it is"
    new = json.loads(json.dumps(value))
    perms = new.setdefault("permissions", {})
    added, removed = [], []
    for kind in ("ask", "deny"):
        have = perms.get(kind, [])
        if not isinstance(have, list):
            return text, None, [], [], f"{path}: permissions.{kind} is not a list; left as it is"
        keep = []
        for r in have:
            if isinstance(r, str) and r not in want[kind] and own(r, gits, ghs):
                removed.append(f"permissions.{kind}: {r}")
            else:
                keep.append(r)
        for r in want[kind]:
            if r not in keep:
                keep.append(r)
                added.append(f"permissions.{kind}: {r}")
        if keep or kind in perms:
            perms[kind] = keep
    if not perms and "permissions" not in value:
        del new["permissions"]
    return text, new, added, removed, None


def plans(root):
    """{path: plan_claude(...)} of Claude Code's two files, or [failure] when the settings cannot be
    read."""
    committed, merged, fails = read_settings(root)
    if fails:
        return fails
    want = expected(committed, merged)
    return {path: plan_claude(root, path, want[path], commands(merged, "git"), commands(merged, "gh")) for path in (CLAUDE, CLAUDE_LOCAL)}


def show(root):
    """What `write` would change in each file, as lines; nothing is written."""
    p = plans(root)
    if isinstance(p, list):
        return p, True
    out, bad = [], False
    for path, (text, new, added, removed, fail) in p.items():
        if fail:
            out.append(f"== {path}: {fail}")
            bad = True
            continue
        if not added and not removed:
            out.append(f"== {path}: unchanged")
            continue
        head = "a new file" if text is None else f"{len(added)} added, {len(removed)} removed"
        if text is not None and text != dumps(json.loads(text)):
            head += "; written back with two-space indents"
        out.append(f"== {path}: {head}")
        out += [f"+ {a}" for a in added] + [f"- {r}" for r in removed]
    return out, bad


def write(root, path):
    """Writes one of Claude Code's files as `show` said; (message, ok)."""
    p = plans(root)
    if isinstance(p, list):
        return "; ".join(p), False
    if path not in p:
        return f"{path}: not a file the guard command writes", False
    text, new, added, removed, fail = p[path]
    if fail:
        return fail, False
    if not added and not removed:
        return f"{path}: unchanged", True
    full = os.path.join(root, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8", newline="\n") as f:
        f.write(dumps(new))
    return f"{path}: written, {len(added)} added, {len(removed)} removed", True


def check(root):
    """The failures of a project's guard files against its settings."""
    committed, merged, fails = read_settings(root)
    if fails:
        return fails
    want = expected(committed, merged)
    local, _ = settings.load(root, settings.LOCAL)
    if isinstance(local, dict) and "gates" in local:
        fails.append(f"{settings.LOCAL}: gates is read from {settings.COMMITTED} only; this one is not used")
    for path in (CLAUDE, CLAUDE_LOCAL):
        fails += check_claude(root, path, want[path], commands(merged, "git"), commands(merged, "gh"))
    return fails
