"""The command guard (#29): a hook that reads each shell command before it runs.

This part is the reader (Part 1 of #29's plan): a word scanner, not a parser of bash's grammar. It
splits a command into simple commands, each a list of words, keeping quoted text whole, and finds the
places a command can hide: a shell's script (`bash -c`, `eval`, a here-document fed to a shell),
command output used as words (`$(...)`, backticks, `<(...)`, `>(...)`), keywords and function bodies,
and the wrappers and assignments before a program. What it does not see, by design
(issue29.question.3): a program built at run time (`$G stash`), text piped into a shell, a script file
run or sourced, the shell's own functions and aliases, what `xargs` reads from its input, git run from
another language, and input written into a running session.
"""

import os
import re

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
