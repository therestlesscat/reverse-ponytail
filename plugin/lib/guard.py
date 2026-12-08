"""The command guard (#29): a hook that reads each shell command before it runs.

This part is the reader (Part 1 of #29's plan): a word scanner, not a parser of bash's grammar. It
splits a command into simple commands, each a list of words, keeping quoted text whole, and finds the
places a command can hide: a shell's script (`bash -c`, `eval`, a here-document fed to a shell),
command output used as words (`$(...)`, backticks, `<(...)`, `>(...)`), keywords and function bodies,
and the wrappers and assignments before a program. What it does not see, by design
(issue29.question.3): a program built at run time (`$G stash`), text piped into a shell, a script file
run or sourced, the shell's own functions and aliases, what `xargs` reads from its input, git run from
another language, and input written into a running session.

The judgement (Parts 2 and 3): a forbidden command is refused wherever it sits, under either setting of
`gates`, from #25's lists in guards.py, read by meaning; git's hooks pointed elsewhere and a git alias
defined inside the command are refused too. Under `gates: ask` a gated command - a commit, a push, a
write to GitHub - is refused only in a form the agent's own permission rules cannot see, with the form
to run (issue26.question.2); what each agent's rules see is its own (issue29.question.2). It runs as a PreToolUse hook through the launcher; exit 2
with the reason on stderr refuses the command, and a fault of its own lets the command pass with one
line saying so (issue29.question.4). On Windows it steps aside until #28 (issue29.question.6).
"""

import json
import os
import re
import shlex
import subprocess
import sys

import guards

# The separators between simple commands. A bracket separates too: `(git stash)` holds `git stash`.
OPS = ("&&", "||", ";;", "|&", ";", "|", "&", "\n", "(", ")")
# Words skipped before a program, so the command after them is read: `for f in a; do git stash; done`.
KEYWORDS = {"if", "then", "elif", "else", "fi", "do", "done", "while", "until", "!", "{", "}", "case", "esac", "coproc"}
# A simple command that starts with one of these holds no program: `for f in a b`, `case $x in`.
SKIP_SEGMENT = {"for", "select", "case"}
SHELLS = {"bash", "sh", "zsh", "dash", "ksh"}
# Each wrapper: (its options that take a value, its plain words before the program, as `timeout 120`).
WRAPPERS = {
    "env": ({"-u", "--unset", "-C", "--chdir", "-S"}, 0), "command": (set(), 0), "builtin": (set(), 0),
    "exec": ({"-a"}, 0), "nohup": (set(), 0), "time": (set(), 0), "nice": ({"-n"}, 0), "noglob": (set(), 0),
    "sudo": ({"-u", "-g", "-h", "-p", "-C", "-D", "-r", "-t", "-U"}, 0), "doas": ({"-u"}, 0),
    "ionice": ({"-c", "-n", "-p"}, 0), "timeout": ({"-s", "-k", "--signal", "--kill-after"}, 1),
    "setsid": (set(), 0), "stdbuf": ({"-i", "-o", "-e"}, 0), "flock": ({"-w", "-E", "-c"}, 1),
    "watch": ({"-n", "-d"}, 0), "xargs": ({"-I", "-i", "-n", "-P", "-L", "-d", "-E", "-a", "-s"}, 0),
    "chronic": (set(), 0), "unbuffer": (set(), 0),
}
# The wrappers Claude Code's permission rules see past (its permissions documentation, "Wrappers");
# `xargs` too, when no flag follows it.
STRIPPED = {"timeout", "time", "nice", "nohup", "stdbuf", "command", "builtin", "noglob"}
ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
HEREDOC = re.compile(r"<<-?\s*\\?(['\"]?)([^\s'\";&|<>\\]+)\1")
REDIRECT = re.compile(r"\d*(&>>?|>>?|<>?|>\|)(&\d+-?|&-)?")
# git's options before its subcommand that take the next word as their value.
GIT_VALUE_OPTS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env", "--super-prefix",
                  "--exec-path", "--list-cmds", "--attr-source"}
# A commit option that takes a value: a short one takes the rest of its word, or else the next word.
COMMIT_VALUE_SHORTS = set("mFCct")
# A commit option whose value is optional: only ever the rest of its word, `-S<keyid>`, `-uno`.
COMMIT_OPTIONAL_SHORTS = set("Su")
# git config's options that take the next word as their value.
CONFIG_VALUE_OPTS = {"-f", "--file", "--blob", "--type", "--default", "--comment", "--value"}
COMMIT_VALUE_LONG = {"--message", "--file", "--author", "--date", "--template", "--reuse-message", "--reedit-message",
                     "--fixup", "--squash", "--trailer", "--cleanup"}
SYNONYMS = {"stage": "add"}
# Pathspecs that name the whole tree, as `.` does in `git add .`.
WHOLE_TREE = {"./": ".", ":/": "."}
# git's own subcommands: any other word after git may be an alias, which is looked up.
KNOWN_GIT = set("""add am apply archive bisect blame branch bundle cat-file check-ignore checkout cherry-pick
citool clean clone commit config describe diff difftool fetch format-patch fsck gc grep gui help init log
ls-files ls-remote ls-tree merge merge-base mv notes pull push range-diff rebase reflog remote repack replace
reset restore rev-list rev-parse revert rm shortlog show show-ref sparse-checkout stage stash status submodule
switch tag worktree write-tree read-tree commit-tree update-index hash-object for-each-ref symbolic-ref""".split())
HOOKSPATH = re.compile(r"(?i)^core\.hookspath(=|$)")
ENV_HOOKSPATH = re.compile(r"(?i)^GIT_CONFIG_(KEY_\d+|PARAMETERS)=.*core\.hookspath")
ENV_ALIAS = re.compile(r"(?i)^GIT_CONFIG_(KEY_\d+|PARAMETERS)=.*alias\.")
HOOKS_AWAY = "git's hooks are never pointed elsewhere (rule.identity)"
ALIAS_HERE = "a git alias is not defined inside a command: run git's own commands"
# gh's options before its group that take the next word as their value.
GH_VALUE_OPTS = {"-R", "--repo", "--hostname"}
# gh api's flags that write, as Claude Code's ask rules have them (guards.GH_API).
GH_API_WRITES = ("-X", "--method", "-f", "-F", "--field", "--raw-field", "--input")


class Script:
    """What `scan` reads from a command.

    segments: its simple commands, each a list of words, a substitution's place held by `$(...)`.
    inner: the scripts found inside it, each with how it was reached: "sub", command output used as
    words, or "shell", a here-document a shell reads.
    plain: whether the text holds only words and the separators && || ; | and new lines, which is all
    Codex's rules read: no quote that holds `$`, no `$'...'` string, no substitution, redirect, glob,
    comment, bracket or background `&`.
    fed: the indexes of the segments whose input is a here-document, a here-string or a `<` redirect.
    """

    def __init__(self):
        self.segments, self.inner, self.plain, self.fed = [[]], [], True, set()


def scan(text):
    """The simple commands of `text` and the scripts inside it."""
    return _scan(text, 0, False)[0]


def _scan(text, i, nested):
    """Scan `text` from `i`. When `nested`, the scan is of a substitution's body and stops at the `)`
    that closes it, so quotes, here-documents and brackets inside the body are read by the same rules
    as anywhere else: an unmatched `(` in a quoted message does not run the substitution on to the end
    of the command. Returns (the Script, the index after where it stopped)."""
    s = Script()
    n, word, has, heredocs, depth = len(text), [], False, [], 0
    target = False  # the next word is a redirect's target, which the program never sees

    def end_word():
        nonlocal word, has, target
        if has:
            if target:
                target = False
            else:
                s.segments[-1].append("".join(word))
        word, has = [], False

    def substitution(j):
        """Read the substitution whose body starts at `j`; record it; return the index after its `)`."""
        end = _scan(text, j, True)[1]
        s.inner.append((text[j:end - 1] if end <= n and text[end - 1:end] == ")" else text[j:end], "sub"))
        s.plain = False
        return end

    def backtick(j):
        k = j
        while k < n and text[k] != "`":
            k += 2 if text[k] == "\\" else 1
        s.inner.append((text[j:min(k, n)], "sub"))
        s.plain = False
        return k + 1

    while i < n:
        c = text[i]
        if c == "\\" and i + 1 < n:
            if text[i + 1] != "\n":  # a backslash before a new line joins the lines
                word.append(text[i + 1])
                has = True
            i += 2
        elif c == "'":
            j = text.find("'", i + 1)
            j = n if j < 0 else j
            word.append(text[i + 1:j])
            has = True
            i = j + 1
        elif text.startswith("$'", i):
            j = i + 2
            while j < n and text[j] != "'":
                j += 2 if text[j] == "\\" else 1
            word.append(text[i + 2:j].encode("utf-8", "replace").decode("unicode_escape", "ignore"))
            has = True
            s.plain = False
            i = j + 1
        elif c == '"':
            j, buf = i + 1, []
            while j < n and text[j] != '"':
                if text[j] == "\\" and j + 1 < n:
                    buf.append(text[j + 1])
                    j += 2
                elif text.startswith("$(", j) and not text.startswith("$((", j):
                    j = substitution(j + 2)
                    buf.append("$(...)")
                elif text[j] == "`":
                    j = backtick(j + 1)
                    buf.append("$(...)")
                else:
                    if text[j] == "$":
                        s.plain = False
                    buf.append(text[j])
                    j += 1
            word.append("".join(buf))
            has = True
            i = j + 1
        elif c == "`":
            i = backtick(i + 1)
            word.append("$(...)")
            has = True
        elif text.startswith("$((", i):
            # Arithmetic holds no command: its brackets are counted, not read.
            k, d = i + 3, 2
            while k < n and d:
                d += {"(": 1, ")": -1}.get(text[k], 0)
                k += 1
            s.plain = False
            word.append("$(...)")
            has = True
            i = k
        elif text.startswith("$(", i):
            i = substitution(i + 2)
            word.append("$(...)")
            has = True
        elif c in "<>" and i + 1 < n and text[i + 1] == "(":
            end_word()
            i = substitution(i + 2)
        elif text.startswith("<<<", i):
            end_word()
            s.plain = False
            s.fed.add(len(s.segments) - 1)
            target = True
            i += 3
        elif text.startswith("<<", i):
            end_word()
            s.plain = False
            s.fed.add(len(s.segments) - 1)
            m = HEREDOC.match(text, i)
            if m:
                heredocs.append((m.group(2), len(s.segments) - 1))
                i = m.end()
            else:
                i += 2
        elif c in "<>" or text.startswith("&>", i) or (c.isdigit() and not has and re.match(r"\d+[<>]", text[i:])):
            end_word()
            s.plain = False
            m = REDIRECT.match(text, i)
            target = not (m and m.group(2))  # `2>&1` names no target word
            if m and m.group(1).startswith("<"):
                s.fed.add(len(s.segments) - 1)
            i = m.end() if m else i + 1
        elif c == "#" and not has:
            k = text.find("\n", i)
            i = n if k < 0 else k
            s.plain = False
        elif c in " \t":
            end_word()
            i += 1
        elif any(text.startswith(op, i) for op in OPS):
            end_word()
            target = False  # a separator ends a redirect that named no target
            op = next(op for op in OPS if text.startswith(op, i))
            if nested and op == ")" and depth == 0:
                break
            depth += {"(": 1, ")": -1}.get(op, 0)
            if op in ("(", ")", ";;", "&", "|&"):
                s.plain = False
            i += len(op)
            if op == "\n" and heredocs:
                i = _heredoc_bodies(text, i, heredocs, s)
                heredocs = []
            if s.segments[-1]:
                s.segments.append([])
        else:
            if c in "*?[$":
                s.plain = False
            word.append(c)
            has = True
            i += 1
    end_word()
    s.segments = [w for w in s.segments if w]
    return s, i + 1 if nested and i < n else i


def _heredoc_bodies(text, i, heredocs, s):
    """Read the here-documents whose lines start at `i`; a body fed to a shell is a script of its own,
    one fed to anything else is text. Returns the index after the last body."""
    n = len(text)
    for delim, seg in heredocs:
        body = []
        while i < n:
            k = text.find("\n", i)
            k = n if k < 0 else k
            line = text[i:k]
            i = k + 1
            if line.strip("\t") == delim:
                break
            body.append(line)
        words = unwrap(s.segments[seg])[0]  # `timeout 120 bash <<EOF` feeds the shell too
        if words and os.path.basename(words[0]) in SHELLS and "-c" not in words:
            s.inner.append(("\n".join(body), "shell"))
    return min(i, n)


def unwrap(words):
    """The program of a simple command, past what comes before it.

    Returns (the program and its words, or None; whether anything came before the program; whether
    Claude Code's rules cannot see past what came before). Assignments and keywords are skipped; a
    wrapper is skipped with its options and plain words; `find ... -exec` gives the command after
    `-exec`; `flock <file> -c`, `env -S` and `watch` give their command to `sh -c`, as they hand it on.
    """
    before, hidden, i = False, False, 0
    while i < len(words):
        w = words[i]
        if w in SKIP_SEGMENT:
            return None, True, True
        if ASSIGNMENT.match(w) or w in KEYWORDS:
            before = True
            i += 1
            continue
        if w == "function":
            before = True
            i += 2
            continue
        b = os.path.basename(w)
        if b == "find":
            k = next((k for k, x in enumerate(words) if x in ("-exec", "-execdir", "-ok", "-okdir")), None)
            if k is None:
                return words[i:], before, hidden
            rest = words[k + 1:]
            return rest[:next((j for j, x in enumerate(rest) if x in (";", "+")), len(rest))], True, True
        if b in WRAPPERS:
            values, plain_words = WRAPPERS[b]
            flagged = i + 1 < len(words) and words[i + 1].startswith("-")
            if b not in STRIPPED and not (b == "xargs" and not flagged):
                hidden = True
            before = True
            i += 1
            while i < len(words) and (words[i].startswith("-") or (b == "env" and "=" in words[i])):
                if words[i] in ("-S", "--split-string") and b == "env":
                    return ["sh", "-c"] + words[i + 1:i + 2], True, True
                i += 2 if words[i] in values else 1
            if b == "watch":
                return ["sh", "-c", " ".join(words[i:])], True, True
            i += plain_words
            if b == "flock" and i < len(words) and words[i] in ("-c", "--command"):  # flock <file> -c <command>
                return ["sh", "-c"] + words[i + 1:], True, True
            continue
        return words[i:], before, hidden
    return None, before, hidden


class Guard:
    """The judgement of one command: `check` gives the reason to refuse it, or None.

    gits, ghs: the spellings the settings name; gate: `ask` or `rule-only`; cwd: where the command runs;
    codex: whether the agent is Codex, whose rules see a plain script only. Claude Code's rules also see
    inside a substitution, a subshell and a control-flow body, past assignments and past the wrappers it
    strips (its permissions documentation); not inside a shell's script, behind another wrapper, nor a gh
    option before its subcommand.

    committed: the spellings settings.json names, (gits, ghs), whose rules are in the committed rules
    file, loaded wherever the project is; by default every spelling. missing: a function that gives what
    is missing for the rules of the other spellings, those only the local settings name, and what puts
    them back, or None where their file is loaded (#32).
    """

    def __init__(self, gits, ghs, gate, cwd, codex, committed=None, missing=None):
        self.gits, self.ghs, self.gate, self.cwd, self.codex = gits, ghs, gate, cwd, codex
        self.spelled = set(gits) | set(ghs)
        cgits, cghs = committed if committed is not None else (gits, ghs)
        # Codex's rules match a spelling as written, Claude Code's a program by its base name.
        key = (lambda s: s) if codex else guards.base
        self.committed = {key(s) for s in list(cgits) + list(cghs)}
        self.named = {key(s) for s in self.spelled}
        self.key, self.missing = key, missing or (lambda: None)
        self.git_bases = {guards.base(g) for g in gits} | {"git", "git.exe"}
        self.gh_bases = {guards.base(g) for g in ghs} | {"gh", "gh.exe"}
        self.gated = {w[0]: why for w, decision, why, _, _ in guards.GIT_LINES if decision == "prompt"}
        # Each forbidden line of #25's GIT_LINES: (subcommand, its options as a list or None, why). A line
        # whose second word is one option holds it as a string; it is matched whole, not as text.
        self.forbidden = [(w[0], (w[1] if isinstance(w[1], list) else [w[1]]) if len(w) > 1 else None, why)
                          for w, decision, why, _, _ in guards.GIT_LINES if decision == "forbidden"]

    def check(self, text, how="top", depth=0):
        """`how` is how the text was reached: "top", "sub" (command output used as words) or "shell" (a
        script a shell or eval runs, which neither agent's rules read)."""
        if depth > 8:
            return None  # nested past this, the command is not read, and passes (issue29.question.3)
        s = scan(text)
        for inner, kind in s.inner:
            r = self.check(inner, "shell" if how == "shell" else kind, depth + 1)
            if r:
                return r
        for k, seg in enumerate(s.segments):
            words, before, hidden = unwrap(seg)
            # git's config set through its environment: in the assignments and wrappers before the program,
            # or in what `export` sets for the commands after it; not in a program's own words, such as a
            # commit message that names them.
            env = seg[:len(seg) - len(words)] if words else seg
            if words and os.path.basename(words[0]) in ("export", "declare", "typeset", "readonly"):
                env = env + words[1:]
            if any(ENV_HOOKSPATH.match(w) for w in env):
                return HOOKS_AWAY
            if any(ENV_ALIAS.match(w) for w in env):
                return ALIAS_HERE
            if not words:
                continue
            if self.codex:
                seen = how == "top" and s.plain and not before and words[0] in self.spelled
            else:
                seen = how != "shell" and not hidden
            r = self.program(words, depth, seen, k in s.fed)
            if r:
                return r
        return None

    def program(self, words, depth, seen, fed=False):
        """The reason to refuse one program and its words, or None. `seen`: whether the agent's rules see
        this program as it stands; `fed`: whether its input is a here-document or a redirect, which the
        form to run cannot carry."""
        b = os.path.basename(words[0])
        if b in SHELLS:
            k = next((j for j, w in enumerate(words) if j and re.match(r"^-[a-z]*c[a-z]*$", w)), None)
            if k is not None and k + 1 < len(words) and words[k + 1] == "--":
                k += 1  # `bash -c -- 'script'`
            return self.check(words[k + 1], "shell", depth + 1) if k is not None and k + 1 < len(words) else None
        if b == "eval":
            return self.check(" ".join(words[1:]), "shell", depth + 1)
        for line, _, why, _, _ in guards.PROCESS_LINES:
            if b == line[0] and all(x in process_flags(words[1:]) for x in line[1:]):
                return f"`{' '.join(line)}` is forbidden: {why}"
        # A form the rules see is left to them only where a rule for its spelling is loaded (#32).
        if b in self.git_bases or words[0] in self.gits:
            return self.git(words, depth, seen and not self.unloaded(words[0]), fed)
        if b in self.gh_bases or words[0] in self.ghs:
            return self.gh(words, seen and not self.unloaded(words[0]), fed)
        return None

    def unloaded(self, program):
        """Why no permission rule for `program` is loaded in this session, with what puts one there, or
        None where one is: a spelling settings.json names has its rules in the committed file; one only
        the local settings name, in the local rules file, where that is loaded; `git.exe` or `gh.exe` that
        no settings name, nowhere."""
        k = self.key(program)
        if k in self.committed:
            return None
        if k not in self.named:
            setup = "$reverse-ponytail:setup" if self.codex else "/reverse-ponytail:setup"
            return (f"{program} is not a spelling the settings name, so no permission rule for it is loaded. Name it "
                    f"under `commands` in {guards.settings.LOCAL} and run reverse-ponytail's setup ({setup}), which "
                    "writes its rules, or the owner runs the command")
        gap = self.missing()
        return f"no permission rule for {program} is loaded in this session: {gap}" if gap else None

    def git(self, words, depth, seen, fed=False):
        i, opts = 1, False
        while i < len(words) and words[i].startswith("-"):
            w, key = words[i], None
            opts = True
            if w in ("-c", "--config-env") and i + 1 < len(words):
                key = words[i + 1]
                i += 2
            elif w.startswith("--config-env="):
                key = w.split("=", 1)[1]
                i += 1
            elif w.startswith("-c") and len(w) > 2:
                key = w[2:]
                i += 1
            else:
                i += 2 if w in GIT_VALUE_OPTS else 1
            if key and HOOKSPATH.match(key):
                return HOOKS_AWAY
            if key and key.lower().startswith("alias."):
                return ALIAS_HERE
        if i >= len(words):
            return None
        sub, args = SYNONYMS.get(words[i], words[i]), words[i + 1:]
        if sub not in KNOWN_GIT and depth < 4:
            alias = self.alias(sub)
            if alias:
                # Neither agent's rules see what an alias runs.
                if alias.startswith("!"):
                    return self.check(alias[1:] + " " + shlex.join(args), "shell", depth + 1)
                return self.git([words[0]] + shlex.split(alias) + args, depth + 1, False, fed)
        if sub == "config":
            pos, j = [], 0
            while j < len(args):
                if args[j] in CONFIG_VALUE_OPTS:
                    j += 2  # the option and its value
                    continue
                if not args[j].startswith("-"):
                    pos.append(args[j])
                j += 1
            unset = pos[:1] == ["unset"] or any(a in ("--unset", "--unset-all") for a in args)
            pos = pos[1:] if pos[:1] in (["set"], ["unset"]) else pos
            if pos and HOOKSPATH.match(pos[0]) and (len(pos) > 1 or unset):
                return HOOKS_AWAY
        flags = git_flags(sub, args)
        for fsub, alts, why in self.forbidden:
            if sub != fsub:
                continue
            if alts is None:
                return f"`git {sub}` is forbidden: {why}"
            for a in flags:
                # A long flag git takes by a prefix of it, `--forc`, counts as the flag.
                if a in alts or (a.startswith("--") and len(a) > 3 and any(x.startswith(a) for x in alts
                                                                           if x.startswith("--"))):
                    return f"`git {sub} {a}` is forbidden: {why}"
        if sub == "push" and any(a.startswith("+") for a in args):
            return "`git push +<ref>` is a forced push, forbidden (rule.push)"
        # Codex's rules match the subcommand straight after the program, so git's options before it hide it.
        if sub in self.gated and self.gate == "ask" and not (seen and not (self.codex and opts)):
            return self.unseen(words[0], sub, args, self.gated[sub], fed)
        return None

    def gh(self, words, seen, fed=False):
        """A gh command that writes to GitHub, in a form the rules cannot see: the reason, or None."""
        i, pos, at = 1, [], []
        while i < len(words) and len(pos) < 2:
            w = words[i]
            if w.startswith("-"):
                i += 2 if w in GH_VALUE_OPTS else 1
                continue
            pos.append(w)
            at.append(i)
            i += 1
        if not pos or self.gate != "ask":
            return None
        k = 1 if pos[0] == "api" else 2
        moved = at[:k] != [1, 2][:k]  # an option before the subcommand, which neither agent's rules see past
        # The words but the group and its subcommand, taken out by their places: a value that is the same
        # word stays.
        rest = [w for j, w in enumerate(words) if j and j not in at[:k]]
        if pos[0] == "api":
            writes = any(a.split("=", 1)[0] in GH_API_WRITES or re.match(r"^-[XfF].", a) for a in rest)
            # Claude Code's rules `*-f *` and `*-F *` need a space after the flag, so `-ftitle=x` passes them;
            # Codex's line holds every gh api.
            attached = not self.codex and any(re.match(r"^-[fF].", a) for a in rest)
            if writes and not (seen and not moved and not attached):
                return self.unseen(words[0], "api", rest, "gh api can write to GitHub (rule.posting)", fed)
            return None
        if len(pos) == 2 and pos[1] in dict(guards.GH_WRITES).get(pos[0], ()) and not (seen and not moved):
            return self.unseen(words[0], f"{pos[0]} {pos[1]}", rest,
                               "a write to GitHub waits on the owner's yes (rule.posting)", fed)
        return None

    def unseen(self, program, sub, args, why, fed=False):
        """The refusal of a gated command the rules cannot see, with the form to run: the settings'
        spelling of the program, and, where the command held a substitution or a variable, or was fed a
        here-document or a redirect, no value the guard cannot write out."""
        base = guards.base(program)
        spelled = next((s for s in (self.gits + self.ghs) if guards.base(s) == base), program)
        gap = self.unloaded(spelled)
        if gap:  # the form to run would be refused in turn
            return f"{why}, and {gap}."
        head = f"{why}, and in this form the agent's permission rules cannot see it. Run it on its own"
        if self.codex:
            head += ", as plain words straight after the program, with no redirect or glob in the same command"
        if fed or any("$" in a for a in args):
            hint = {"commit": "; a long message goes in a file, `git commit -F <file>`",
                    "api": "; a body goes in a file, `--input <file>`"}.get(
                        sub, "; a long body goes in a file, `--body-file <file>`" if " " in sub else "")
            return (f"{head}: {spelled} {sub}, then its arguments with every value written out, no $(...), no "
                    "variable and no here-document" + hint)
        return f"{head}: {shlex.join([spelled] + sub.split() + args)}"

    def alias(self, sub):
        """What `git <sub>` runs, when git's config holds an alias by that name, or None."""
        try:
            r = subprocess.run(["git", "-C", self.cwd, "config", "--get", f"alias.{sub}"], capture_output=True,
                               text=True, timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            return None
        return r.stdout.strip() if r.returncode == 0 else None


def git_flags(sub, args):
    """The flags and words after a git subcommand, by meaning: short flags in one word split (`-am` is
    `-a` and `-m`), the value of a commit flag that takes one skipped, `--name=value` read as `--name`, a
    pathspec of the whole tree read as `.`; after `--`, the words as they stand."""
    out, i = [], 0
    while i < len(args):
        a = args[i]
        if a == "--":
            return out + [WHOLE_TREE.get(x, x) for x in args[i:]]
        if a.startswith("--"):
            out.append(a.split("=", 1)[0])
            if sub == "commit" and a in COMMIT_VALUE_LONG:
                i += 1
        elif a.startswith("-") and len(a) > 1:
            for k, ch in enumerate(a[1:]):
                out.append("-" + ch)
                if sub == "commit" and ch in COMMIT_OPTIONAL_SHORTS:
                    break
                if sub == "commit" and ch in COMMIT_VALUE_SHORTS:
                    if k == len(a) - 2:
                        i += 1
                    break
        else:
            out.append(WHOLE_TREE.get(a, a))
        i += 1
    return out


def process_flags(args):
    """pkill's and killall's flags: short ones split (`-fe` is `-f` and `-e`), `--full` read as `-f`."""
    out = []
    for a in args:
        if a == "--":
            break
        if a == "--full":
            out.append("-f")
        elif a.startswith("-") and not a.startswith("--"):
            out += ["-" + ch for ch in a[1:]]
    return out


def project(cwd):
    """The project the command runs in: the folder holding .reverse-ponytail/settings.json, from `cwd`
    upward, stopping at the first folder that holds .git, as the session's repository is the project, as
    for the loading hook. None where there is none."""
    d = os.path.abspath(cwd)
    while True:
        if os.path.isfile(os.path.join(d, guards.settings.COMMITTED)):
            return d
        up = os.path.dirname(d)
        if up == d or os.path.exists(os.path.join(d, ".git")):
            return None
        d = up


def folder(path):
    """A folder as this system compares it, as load.py's folder() does."""
    try:
        return os.path.normcase(os.path.realpath(path))
    except (OSError, ValueError):
        return None


def main_checkout(root):
    """The main checkout of the git worktree `root` is in: the first folder `git worktree list` names,
    where it holds a .git folder and is not `root`'s own. None in the main checkout itself, outside git,
    where git fails (as where the main checkout was moved), for a bare repository and a submodule, whose
    first entry is a git folder, and where `root` is no folder git lists, as a project below a
    repository's top folder (#32). load.py has the same function, in a copy of its own."""
    try:
        r = subprocess.run(["git", "-C", root, "worktree", "list", "--porcelain"], capture_output=True, text=True,
                           timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    listed = [x[len("worktree "):] for x in r.stdout.split("\n") if x.startswith("worktree ") and r.returncode == 0]
    if not listed or folder(root) not in {folder(x) for x in listed[1:]}:
        return None
    return listed[0] if os.path.isdir(os.path.join(listed[0], ".git")) else None


def missing_rules(root, codex, main):
    """What is missing for the rules of the spellings only the local settings name, and what puts them
    back, or None where their file is loaded: Codex reads .codex/rules/reverse-ponytail.local.rules only
    from the folder a session starts in; Claude Code reads .claude/settings.local.json from a worktree's
    main checkout too (#32). `main` gives the main checkout, or None."""
    if codex:
        f = guards.CODEX_LOCAL
        if os.path.isfile(os.path.join(root, f)):
            return None
        if not main():
            return (f"{f}, which holds them, is missing. Run reverse-ponytail's setup ($reverse-ponytail:setup), which "
                    "writes it, or the owner runs the command")
        if os.path.isfile(os.path.join(main(), f)):
            return (f"Codex reads {f} only from the folder a session starts in, and this worktree has none. Copy the "
                    "main checkout's into this folder and start a new session, or the owner runs the command")
        return (f"Codex reads {f} only from the folder a session starts in, and neither this worktree nor its main "
                "checkout has one. Run reverse-ponytail's setup ($reverse-ponytail:setup) in the main checkout, copy "
                "the file it writes into this folder and start a new session, or the owner runs the command")
    f = guards.CLAUDE_LOCAL
    if os.path.isfile(os.path.join(root, f)) or (main() and os.path.isfile(os.path.join(main(), f))):
        return None
    if main():
        return (f"{f}, which holds them, is missing here and in the main checkout. Run reverse-ponytail's setup "
                "(/reverse-ponytail:setup) in the main checkout, which writes it there, where this worktree's session "
                "also reads it, or the owner runs the command")
    return (f"{f}, which holds them, is missing. Run reverse-ponytail's setup (/reverse-ponytail:setup), which writes "
            "it, or the owner runs the command")


def is_codex():
    """Codex sets PLUGIN_ROOT to the folder it sets CLAUDE_PLUGIN_ROOT to; Claude Code sets only the
    second. The same comparison as load.py's is_codex(), in a copy of its own."""
    a, b = os.environ.get("PLUGIN_ROOT"), os.environ.get("CLAUDE_PLUGIN_ROOT")
    return bool(a and b and (a == b or folder(a) == folder(b)))


def main():
    if os.name == "nt":  # off on Windows until #28 (issue29.question.6)
        return 0
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        command = (data.get("tool_input") or {}).get("command")
        cwd = data.get("cwd") or os.getcwd()
        if not isinstance(command, str) or not isinstance(cwd, str):
            return 0
        root = project(cwd)
        if root is None:
            return 0
        found = []

        def main_checkout_once():  # looked up only where a local file is missing (#32)
            if not found:
                found.append(main_checkout(root))
            return found[0]

        committed, merged, fails = guards.read_settings(root)
        if not fails and not os.path.exists(os.path.join(root, guards.settings.LOCAL)) and main_checkout_once():
            # A worktree holds no git-ignored file: the main checkout's settings stand in for its own, read
            # as a folder's own are.
            local, fails = guards.settings.load(main_checkout_once(), guards.settings.LOCAL)
            if local is not None:
                merged = guards.settings.merge(merged, local)
        if fails:  # settings that fail to read are read as `ask`, with plain git and gh, as guards.py does
            committed = merged = {}
        codex = is_codex()
        reason = Guard(guards.spellings(merged, "git"), guards.spellings(merged, "gh"), guards.gates(committed), cwd,
                       codex, (guards.spellings(committed, "git"), guards.spellings(committed, "gh")),
                       lambda: missing_rules(root, codex, main_checkout_once)).check(command)
    except Exception as e:  # a fault of the guard's own never blocks work (issue29.question.4)
        sys.stderr.write(f"reverse-ponytail: the command guard failed ({e.__class__.__name__}); the command was not "
                         "checked\n")
        return 0
    if reason:
        sys.stderr.write(f"reverse-ponytail: refused. {reason}\n")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
