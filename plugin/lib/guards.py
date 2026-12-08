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
import shlex
import subprocess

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
    whether named or not; a `commands` that is not an object names none."""
    commands = value.get("commands") if isinstance(value, dict) else None
    n = commands.get(program) if isinstance(commands, dict) else None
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


CODEX = ".codex/rules/reverse-ponytail.rules"
CODEX_LOCAL = ".codex/rules/reverse-ponytail.local.rules"
GITIGNORE = ".gitignore"
IGNORED = (CLAUDE_LOCAL, CODEX_LOCAL)
CODEX_HEAD = ("# reverse-ponytail's guards in Codex (#25): written by its setup from .reverse-ponytail/settings.json\n"
              "# and settings.local.json, and written again whole when setup runs again; an edit here is replaced.\n"
              "# A line matches a command's first words only; git's own hooks hold what no line can see.\n")
# Codex's lines: (the words after the program, their alternatives as lists; decision; why; an example
# that must match; one that must not).
GIT_LINES = (
    (["commit"], "prompt", "a commit waits on the owner's yes (rule.commitonyes)", ["commit", "-m", "x"], ["log"]),
    (["push"], "prompt", "a push only when the owner asks (rule.push)", ["push"], ["log"]),
    (["add", ["-A", "--all", "."]], "forbidden", "stage by naming paths (rule.stagebypath)", ["add", "-A"],
     ["add", "src"]),
    (["commit", ["-a", "-am", "--all", "--no-verify", "-n", "-nm"]], "forbidden",
     "stage by path, and never skip git's hooks (rule.stagebypath)", ["commit", "-a"], ["commit", "-m", "x"]),
    (["stash"], "forbidden", "set files aside with cp into the work folder (rule.nostash)", ["stash"], ["status"]),
    (["checkout", "--"], "forbidden", "never discard files with git (rule.nostash)", ["checkout", "--", "f"],
     ["checkout", "dev"]),
    (["reset", "--hard"], "forbidden", "never discard files with git (rule.nostash)", ["reset", "--hard"],
     ["reset", "--keep"]),
    (["push", ["--no-verify", "--force", "-f", "--force-with-lease"]], "forbidden",
     "never a forced push, never skip git's hooks (rule.push)", ["push", "--force"], ["push", "origin"]),
)
PROCESS_LINES = (
    (["pkill", "-f"], "forbidden", "stop only a process you started, by its id (rule.timelimit)",
     ["pkill", "-f", "x"], ["pkill", "x"]),
    (["killall"], "forbidden", "stop only a process you started, by its id (rule.timelimit)", ["killall", "x"],
     ["kill", "1"]),
)


def gh_lines():
    out = [([group, list(subs)], "prompt", "a write to GitHub waits on the owner's yes (rule.posting)",
            [group, subs[0], "x"], [group, "view" if group != "workflow" else "list"]) for group, subs in GH_WRITES]
    out.append((["api"], "prompt", "gh api can write to GitHub; a prefix cannot see its flags (rule.posting)",
                ["api", "repos/o/r"], ["auth", "status"]))
    return out


def spellings(value, program):
    """`program`'s spellings in `value` as written, plain first."""
    out = []
    for s in named(value, program):
        if s not in out:
            out.append(s)
    return out


def codex_line(program, words, decision, why, yes, no):
    pattern = ([program] if program else []) + words
    head = [program] if program else []
    return ("prefix_rule(\n"
            f"    pattern = {json.dumps(pattern)},\n"
            f"    decision = {json.dumps(decision)},\n"
            f"    justification = {json.dumps(why)},\n"
            f"    match = [{json.dumps(shlex.join(head + yes))}],\n"
            f"    not_match = [{json.dumps(shlex.join(head + no))}],\n"
            ")\n")


def codex_text(gits, ghs, gate, processes=True):
    """A rules file's text for these spellings of git and gh, under `gate`."""
    lines = []
    for s in gits:
        lines += [codex_line(s, *line) for line in GIT_LINES if gate == "ask" or line[1] == "forbidden"]
    if gate == "ask":
        for s in ghs:
            lines += [codex_line(s, *line) for line in gh_lines()]
    if processes:
        lines += [codex_line(None, *line) for line in PROCESS_LINES]
    return CODEX_HEAD + "".join("\n" + line for line in lines)


def codex_expected(committed, merged):
    """{path: text} of Codex's two files: the committed one for the spellings settings.json names, the
    local one for those only the local file names (None when there are none)."""
    gate = gates(committed)
    gits, ghs = spellings(committed, "git"), spellings(committed, "gh")
    lgits = [s for s in spellings(merged, "git") if s not in gits]
    lghs = [s for s in spellings(merged, "gh") if s not in ghs]
    local = codex_text(lgits, lghs, gate, processes=False) if lgits or lghs else None
    return {CODEX: codex_text(gits, ghs, gate), CODEX_LOCAL: local}


def plan_codex(root, path, want):
    """(the file's text now or None, its new text or None, failure or None) of one of Codex's files,
    which are written whole."""
    full = os.path.join(root, path)
    text = None
    if os.path.exists(full):
        try:
            with open(full, encoding="utf-8") as f:
                text = f.read()
        except (OSError, ValueError) as e:
            return None, None, f"{path}: could not be read: {e}; left as it is"
        if not text.startswith(CODEX_HEAD.splitlines()[0]):
            return text, None, f"{path}: not written by setup; left as it is"
    if want is None:
        want = CODEX_HEAD if text is not None else None
    return text, want, None


def ignored(root, path):
    """Whether a .gitignore of the project's own ignores `path`: what every contributor gets, not the
    user's own excludes file or .git/info/exclude. Tracked or not, as `--no-index` reads only the
    patterns."""
    try:
        r = subprocess.run(["git", "-C", root, "check-ignore", "-v", "--no-index", path], capture_output=True,
                           text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return False
    if r.returncode != 0 or not r.stdout:
        return False
    source, _, rest = r.stdout.partition(":")
    pattern = rest.partition(":")[2].split("\t")[0]
    return (not os.path.isabs(source) and not source.startswith(".git/") and not pattern.startswith("!")
            and os.path.basename(source) == ".gitignore")


def plan_gitignore(root):
    """(the file's text now or None, its new text, [lines added], failure or None). The file keeps
    its line endings."""
    full = os.path.join(root, GITIGNORE)
    text = None
    if os.path.exists(full):
        try:
            with open(full, encoding="utf-8", newline="") as f:
                text = f.read()
        except (OSError, ValueError) as e:
            return None, None, [], f"{GITIGNORE}: could not be read: {e}; left as it is"
    add = [p for p in IGNORED if not ignored(root, p)]
    if not add:
        return text, text, [], None
    eol = "\r\n" if text and "\r\n" in text else "\n"
    base_text = text or ""
    if base_text and not base_text.endswith("\n"):
        base_text += eol
    return text, base_text + "".join(p + eol for p in add), add, None


HOOKS = "git-hooks"
HOOK_NAMES = ("commit-msg", "pre-push")
MARK = "# reverse-ponytail git hook"
PLUGIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def git_out(root, *args):
    try:
        r = subprocess.run(["git", "-C", root, *args], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def plugin_version(plugin=PLUGIN):
    with open(os.path.join(plugin, ".claude-plugin", "plugin.json"), encoding="utf-8") as f:
        return json.load(f)["version"]


def version_key(v):
    """A version's order: a pre-release (0.1.0-dev.43) before its release (0.1.0)."""
    release, _, pre = (v or "").partition("-")
    return ([int(x) for x in re.findall(r"\d+", release)], 0 if pre else 1, [int(x) for x in re.findall(r"\d+", pre)])


def hooks_folder(root):
    """(the folder git reads hooks from, why installing there reaches beyond this project or None).
    Two cases reach beyond it (issue25.question.6): a core.hooksPath set in the user's or the system's
    config serves every repository on the machine, and a folder whose files git tracks would commit
    ours for every contributor."""
    folder = os.path.normpath(os.path.join(root, git_out(root, "rev-parse", "--git-path", "hooks") or ".git/hooks"))
    scope = (git_out(root, "config", "--show-scope", "--get", "core.hooksPath") or "").split("\t")[0]
    if not scope:  # git before 2.26 has no --show-scope
        scope = next((s for s in ("system", "global") if git_out(root, "config", f"--{s}", "--get", "core.hooksPath")),
                     "")
    if scope and scope not in ("local", "worktree"):
        return folder, f"core.hooksPath is set in your {scope} config: its folder serves every repository on this machine"
    try:
        rel = os.path.relpath(folder, root)
    except ValueError:  # another drive, on Windows
        return folder, None
    if not rel.startswith("..") and git_out(root, "ls-files", "--", rel):
        return folder, f"git tracks files in {rel}: hooks installed there are committed for every contributor"
    return folder, None


def plan_hooks(root, plugin=PLUGIN):
    """{"text", "new", "head", "detail", "fail", "actions", "shared"} for git's two hooks, as part 4's flow
    says: copy ours where none is; replace ours only when older; leave ours when the same or newer; move
    another program's hook to name.chained and copy ours, unless name.chained is already there."""
    folder, shared = hooks_folder(root)
    version = plugin_version(plugin)
    actions, detail, fail = [], [], None
    for name in HOOK_NAMES:
        with open(os.path.join(plugin, "git-hooks", name), encoding="utf-8") as f:
            ours = f.read().replace(MARK + "\n", f"{MARK} {version}\n", 1)
        path = os.path.join(folder, name)
        if os.path.islink(path) and not os.path.exists(path):
            fail = f"{HOOKS}: {name} is a link to nothing; left as it is"
            break
        if not os.path.exists(path):
            actions.append(("copy", name, ours))
            detail.append(f"+ {name}: copied in")
            continue
        try:
            with open(path, encoding="utf-8") as f:
                there = f.read()
        except (OSError, ValueError) as e:
            fail = f"{HOOKS}: {name} could not be read: {e}; left as it is"
            break
        lines = there.splitlines()
        if len(lines) > 1 and lines[1].startswith(MARK):
            have = lines[1][len(MARK):].strip()
            if version_key(have) < version_key(version):
                actions.append(("copy", name, ours))
                detail.append(f"+ {name}: replaces our {have or 'unversioned'} hook")
        elif os.path.exists(path + ".chained"):
            fail = f"{HOOKS}: {name} is another program's and {name}.chained is already there; left as it is"
            break
        else:
            actions.append(("chain", name, ours))
            detail.append(f"+ {name}: the hook there moves to {name}.chained, and ours runs it after its own check")
    head = f"in {folder}" + (f"; {shared}; written only with --shared" if shared else "")
    return {"text": None, "new": actions or None, "head": head, "detail": detail, "fail": fail, "actions": actions,
            "shared": shared, "folder": folder}


def write_hooks(x):
    os.makedirs(x["folder"], exist_ok=True)
    for kind, name, ours in x["actions"]:
        path = os.path.join(x["folder"], name)
        if kind == "chain":
            os.rename(path, path + ".chained")
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(ours)
        os.chmod(path, 0o755)


def check_hooks(root, plugin=PLUGIN):
    folder, shared = hooks_folder(root)
    version = plugin_version(plugin)
    fails = []
    for name in HOOK_NAMES:
        path = os.path.join(folder, name)
        if not os.path.exists(path):
            fails.append(f"{HOOKS}: {name} is not installed in {folder}" + (f" ({shared})" if shared else ""))
            continue
        try:
            with open(path, encoding="utf-8") as f:
                lines = f.read().splitlines()
        except (OSError, ValueError):
            fails.append(f"{HOOKS}: {name} could not be read")
            continue
        if len(lines) < 2 or not lines[1].startswith(MARK):
            fails.append(f"{HOOKS}: {name} in {folder} is another program's: ours is not installed")
        elif version_key(lines[1][len(MARK):].strip()) < version_key(version):
            fails.append(f"{HOOKS}: {name} is an older version of ours: setup replaces it")
        elif not os.access(path, os.X_OK):
            fails.append(f"{HOOKS}: {name} is not executable, so git does not run it")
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
    text = None
    if value is not None:
        with open(full, encoding="utf-8-sig") as f:
            text = f.read()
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


def rule_patterns(text):
    """The pattern line of each prefix_rule in a rules file's text."""
    return [line.strip() for line in (text or "").splitlines() if line.strip().startswith("pattern = ")]


def plans(root):
    """{path: {"text", "new", "head", "detail", "fail"}} of every guard file, `new` None where nothing
    changes; or [failure] when the settings cannot be read."""
    committed, merged, fails = read_settings(root)
    if fails:
        return fails
    out = {}
    want = expected(committed, merged)
    for path in (CLAUDE, CLAUDE_LOCAL):
        text, value, added, removed, fail = plan_claude(root, path, want[path], commands(merged, "git"), commands(merged, "gh"))
        head = "a new file" if text is None else f"{len(added)} added, {len(removed)} removed"
        if text is not None and not fail and text != dumps(json.loads(text)):
            head += "; written back with two-space indents"
        out[path] = {"text": text, "new": dumps(value) if (added or removed) and not fail else None, "head": head,
                     "detail": [f"+ {a}" for a in added] + [f"- {r}" for r in removed], "fail": fail}
    for path, want_text in codex_expected(committed, merged).items():
        text, new, fail = plan_codex(root, path, want_text)
        if new == text:
            new = None
        before, after = rule_patterns(text), rule_patterns(new if new is not None else text)
        detail = [f"+ {x}" for x in after if x not in before] + [f"- {x}" for x in before if x not in after]
        head = "a new file" if text is None else "written again whole"
        out[path] = {"text": text, "new": new, "head": head, "detail": detail, "fail": fail}
    text, new, added, fail = plan_gitignore(root)
    out[GITIGNORE] = {"text": text, "new": new if added else None, "head": "a new file" if text is None else
                      "lines added", "detail": [f"+ {a}" for a in added], "fail": fail}
    out[HOOKS] = plan_hooks(root)
    return out


def show(root):
    """What `write` would change in each file, as lines; nothing is written. (lines, failed)"""
    p = plans(root)
    if isinstance(p, list):
        return p, True
    out, bad = [], False
    for path, x in p.items():
        if x["fail"]:
            out.append(f"== {path}: {x['fail']}")
            bad = True
        elif x["new"] is None:
            out.append(f"== {path}: unchanged")
        else:
            out.append(f"== {path}: {x['head']}")
            out += x["detail"]
    return out, bad


def write(root, path, shared=False):
    """Writes one guard file as `show` said, or installs git's hooks for `git-hooks`; (message, ok).
    Hooks go to a folder shared beyond this project only with `shared`, the owner's yes to that."""
    p = plans(root)
    if isinstance(p, list):
        return "; ".join(p), False
    if path not in p:
        return f"{path}: not a file the guard command writes", False
    x = p[path]
    if x["fail"]:
        return x["fail"], False
    if x["new"] is None:
        return f"{path}: unchanged", True
    if path == HOOKS:
        if x["shared"] and not shared:
            return f"{HOOKS}: {x['shared']}: not installed; write {HOOKS} --shared installs them there", False
        write_hooks(x)
        return f"{HOOKS}: installed {x['head']}", True
    full = os.path.join(root, path)
    os.makedirs(os.path.dirname(full) or root, exist_ok=True)
    with open(full, "w", encoding="utf-8", newline="\n") as f:
        f.write(x["new"])
    return f"{path}: written, {x['head']}", True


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
    for path, want_text in codex_expected(committed, merged).items():
        text, new, fail = plan_codex(root, path, want_text)
        if fail:
            fails.append(fail)
        elif text is None and want_text is not None:
            fails.append(f"{path}: missing: setup writes it")
        elif text is not None and text != new:
            fails.append(f"{path}: differs from what the settings call for: setup writes it again")
    for p in IGNORED:
        if not ignored(root, p):
            fails.append(f"{GITIGNORE}: does not ignore {p}")
    return fails + check_hooks(root)
