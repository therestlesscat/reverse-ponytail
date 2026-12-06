"""29a: the command guard's reader (#29, Part 1): words, simple commands, and what it opens."""

import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, "plugin", "lib"))
import guard  # noqa: E402

HEREDOC_MESSAGE = "git commit -m \"$(cat <<'EOF'\nSubject\n\nBody\nEOF\n)\""


def programs(text):
    """Each program `text` runs at its top level, as its words, past what comes before it."""
    out = []
    for seg in guard.scan(text).segments:
        words, _, _ = guard.unwrap(seg)
        if words:
            out.append(words)
    return out


def inner(text):
    return [(t.strip(), kind) for t, kind in guard.scan(text).inner]


class Words(unittest.TestCase):
    """Simple commands, split at the separators, quoted text kept whole."""

    def test_separators(self):
        self.assertEqual(guard.scan("a 1 && b || c; d | e & f\ng |& h").segments,
                         [["a", "1"], ["b"], ["c"], ["d"], ["e"], ["f"], ["g"], ["h"]])

    def test_brackets_separate(self):
        self.assertEqual(guard.scan("(git stash)").segments, [["git", "stash"]])
        self.assertEqual(guard.scan("{ git stash; }").segments, [["{", "git", "stash"], ["}"]])

    def test_quotes_keep_a_word_whole(self):
        self.assertEqual(guard.scan("""git commit -m 'a b; c' -m "d && e" -m $'f\\tg' -m h\\ i""").segments,
                         [["git", "commit", "-m", "a b; c", "-m", "d && e", "-m", "f\tg", "-m", "h i"]])

    def test_quoted_words_join_their_parts(self):
        self.assertEqual(guard.scan("""git "com"'mit' -m x""").segments, [["git", "commit", "-m", "x"]])

    def test_a_backslash_before_a_new_line_joins_the_lines(self):
        self.assertEqual(guard.scan("git \\\ncommit -m x").segments, [["git", "commit", "-m", "x"]])

    def test_a_comment_ends_at_the_line(self):
        self.assertEqual(guard.scan("git status # git stash\ngit log").segments, [["git", "status"], ["git", "log"]])

    def test_a_hash_inside_a_word_is_no_comment(self):
        self.assertEqual(guard.scan("echo a#b").segments, [["echo", "a#b"]])

    def test_redirects_are_not_words(self):
        self.assertEqual(guard.scan("git commit -m x 2>&1 >out <in &>log").segments, [["git", "commit", "-m", "x"]])
        self.assertEqual(guard.scan("git commit -m x > -n <<< 'here -n'").segments, [["git", "commit", "-m", "x"]])

    def test_a_redirect_that_names_no_target_takes_no_word(self):
        self.assertEqual(guard.scan("git -C . 2>&1 stash").segments, [["git", "-C", ".", "stash"]])

    def test_a_redirect_with_no_target_takes_no_word_past_a_separator(self):
        self.assertEqual(guard.scan("echo x > ; git stash").segments, [["echo", "x"], ["git", "stash"]])

    def test_unfinished_text_reads_without_failing(self):
        for text in ('"$(', "'abc", "`x", "$((1", "git commit -m \"$(cat <<'X'\nno end", "a <<"):
            guard.scan(text)


class Plain(unittest.TestCase):
    """Whether a script holds only words and && || ; | and new lines: all Codex's rules read."""

    def test_plain(self):
        for text in ("git commit -m x", "git add a && git commit -m x", "git status\ngit log", "a || b; c | d",
                     "git commit -m 'a $b'", 'git commit -m "plain words"'):
            self.assertTrue(guard.scan(text).plain, text)

    def test_not_plain(self):
        for text in ("git commit -m x 2>&1", "git push origin $B", 'git push origin "$B"', "git add src/*.py",
                     "git add file?", "git add [ab]", "git commit -m x # done", "(git commit -m x)",
                     "git commit -m x &", "echo $(date)", "echo `date`", "cat <<X\nx\nX", "cat <<< x",
                     "echo $((1 + 2))", "diff <(a) <(b)", "git commit -m $'a\\nb'"):
            self.assertFalse(guard.scan(text).plain, text)

    def test_the_segments_fed_their_input(self):
        for text, fed in (("git commit -F - <<X\nm\nX", {0}), ("a; git commit -F - <<< m", {1}),
                          ("a && git commit -F - < f", {1}), ("git commit -m x > f 2>&1", set()),
                          ("diff <(a) b", set())):
            self.assertEqual(guard.scan(text).fed, fed, text)


class Opens(unittest.TestCase):
    """The places a command can hide, each read as a command of its own."""

    def test_a_substitution(self):
        self.assertEqual(inner("echo $(git stash)"), [("git stash", "sub")])

    def test_backticks(self):
        self.assertEqual(inner("echo `git stash`"), [("git stash", "sub")])

    def test_inside_double_quotes(self):
        self.assertEqual(inner('git commit -m "Use `git stash` nowhere"'), [("git stash", "sub")])
        self.assertEqual(inner('git commit -m "now $(git stash list)"'), [("git stash list", "sub")])

    def test_not_inside_single_quotes(self):
        self.assertEqual(inner("git commit -m 'Use `git stash` and $(git stash)'"), [])

    def test_process_substitution(self):
        self.assertEqual(inner("diff <(git stash show) >(cat)"), [("git stash show", "sub"), ("cat", "sub")])

    def test_arithmetic_holds_no_command(self):
        self.assertEqual(inner("echo $(( (1 + 2) * 3 ))"), [])

    def test_a_nested_substitution(self):
        s = guard.scan("echo $(echo $(git stash))")
        self.assertEqual([t for t, _ in s.inner], ["echo $(git stash)"])
        self.assertEqual(inner(s.inner[0][0]), [("git stash", "sub")])

    def test_the_words_hold_its_place(self):
        self.assertEqual(guard.scan("echo $(git stash) x").segments, [["echo", "$(...)", "x"]])

    def test_a_here_document_fed_to_a_shell(self):
        self.assertEqual(inner("bash <<'EOF'\ngit stash\nEOF"), [("git stash", "shell")])
        self.assertEqual(inner("sh <<-EOF\n\tgit stash\n\tEOF\ngit log"), [("git stash", "shell")])

    def test_a_here_document_fed_to_a_shell_behind_a_wrapper_or_an_assignment(self):
        for text in ("timeout 120 bash <<'EOF'\ngit stash\nEOF", "sudo bash <<'EOF'\ngit stash\nEOF",
                     "FOO=1 bash <<'EOF'\ngit stash\nEOF"):
            self.assertEqual(inner(text), [("git stash", "shell")], text)

    def test_a_delimiter_quoted_with_a_backslash(self):
        self.assertEqual(guard.scan("cat <<\\EOF\nhi\nEOF\ngit stash").segments, [["cat"], ["git", "stash"]])

    def test_a_here_document_fed_to_anything_else_is_text(self):
        self.assertEqual(inner("cat > f.py <<'EOF'\nimport os  # git stash\nEOF"), [])
        self.assertEqual(inner("python3 - <<'EOF'\nprint('git push --force')\nEOF"), [])
        self.assertEqual(guard.scan("cat <<X\ngit stash\nX\ngit log").segments, [["cat"], ["git", "log"]])

    def test_the_shell_script_word_is_left_to_the_judgement(self):
        # `bash -c` and `eval` are opened where the guard judges a command (29b); the reader keeps the script
        # as one word.
        self.assertEqual(guard.scan('bash -c "git stash; git log"').segments, [["bash", "-c", "git stash; git log"]])


class Substitutions(unittest.TestCase):
    """The end of `$(...)` is found by the same quoting and here-document rules as anywhere else."""

    def test_a_heredoc_message_with_an_unmatched_bracket_hides_nothing_after_it(self):
        text = "git commit -m \"$(cat <<'X'\nSee (#17 for the launcher\nX\n)\" && git stash"
        self.assertEqual(programs(text)[-1], ["git", "stash"])
        self.assertEqual(inner(text), [("cat <<'X'\nSee (#17 for the launcher\nX", "sub")])

    def test_brackets_in_quotes_inside_a_substitution(self):
        self.assertEqual(programs("echo \"$(echo '(' )\" && git stash")[-1], ["git", "stash"])
        self.assertEqual(programs('echo $(echo ")") && git stash')[-1], ["git", "stash"])

    def test_a_subshell_inside_a_substitution(self):
        self.assertEqual(inner("echo $( (git stash) ) x"), [("(git stash)", "sub")])

    def test_claude_codes_commit_message(self):
        s = guard.scan(HEREDOC_MESSAGE)
        self.assertEqual(s.segments, [["git", "commit", "-m", "$(...)"]])
        self.assertEqual(inner(HEREDOC_MESSAGE), [("cat <<'EOF'\nSubject\n\nBody\nEOF", "sub")])
        self.assertEqual(guard.scan(s.inner[0][0]).segments, [["cat"]])


class Before(unittest.TestCase):
    """What comes before a program: (the program, whether anything came before, whether Claude Code's
    rules cannot see past it)."""

    def test_nothing_before(self):
        self.assertEqual(guard.unwrap(["git", "commit"]), (["git", "commit"], False, False))

    def test_assignments(self):
        self.assertEqual(guard.unwrap(["FOO=bar", "A_1=", "git", "commit"]), (["git", "commit"], True, False))

    def test_keywords(self):
        self.assertEqual(programs("for f in a b; do git stash; done"), [["git", "stash"]])
        self.assertEqual(programs("if true; then git commit -m x; elif x; then :; else git push; fi"),
                         [["true"], ["git", "commit", "-m", "x"], ["x"], [":"], ["git", "push"]])
        self.assertEqual(programs("while true; do git push; done"), [["true"], ["git", "push"]])
        self.assertEqual(programs("! git stash"), [["git", "stash"]])

    def test_a_function_is_read_for_its_body(self):
        self.assertEqual(programs("function f { git stash; }; f"), [["git", "stash"], ["f"]])
        self.assertEqual(programs("f() { git stash; }"), [["f"], ["git", "stash"]])

    def test_a_segment_with_no_program(self):
        for words in (["for", "f", "in", "a"], ["case", "$x", "in"], ["select", "x", "in", "a"]):
            self.assertEqual(guard.unwrap(words)[0], None, words)

    def test_wrappers_claude_code_strips(self):
        for words in (["timeout", "120", "git", "push"], ["timeout", "-s", "KILL", "5", "git", "push"],
                      ["time", "git", "push"], ["nice", "-n", "5", "git", "push"], ["nohup", "git", "push"],
                      ["stdbuf", "-o", "0", "git", "push"], ["command", "git", "push"], ["builtin", "git", "push"],
                      ["noglob", "git", "push"], ["xargs", "git", "push"]):
            self.assertEqual(guard.unwrap(words), (["git", "push"], True, False), words)

    def test_wrappers_claude_code_does_not_strip(self):
        for words in (["env", "FOO=1", "-u", "BAR", "git", "push"], ["exec", "-a", "x", "git", "push"],
                      ["sudo", "-u", "me", "git", "push"], ["doas", "-u", "me", "git", "push"],
                      ["ionice", "-c", "3", "git", "push"], ["setsid", "git", "push"],
                      ["flock", "/tmp/l", "git", "push"], ["xargs", "-0", "git", "push"],
                      ["xargs", "-n", "1", "git", "push"], ["chronic", "git", "push"], ["unbuffer", "git", "push"]):
            self.assertEqual(guard.unwrap(words), (["git", "push"], True, True), words)

    def test_a_wrapper_by_its_path(self):
        self.assertEqual(guard.unwrap(["/usr/bin/env", "git", "push"]), (["git", "push"], True, True))

    def test_wrappers_in_a_row(self):
        self.assertEqual(guard.unwrap(["FOO=1", "timeout", "9", "sudo", "git", "push"]), (["git", "push"], True, True))

    def test_find_exec(self):
        self.assertEqual(programs("find . -name x -exec git stash \\;"), [["git", "stash"]])
        self.assertEqual(guard.unwrap(["find", ".", "-execdir", "git", "add", "{}", "+"]),
                         (["git", "add", "{}"], True, True))
        self.assertEqual(guard.unwrap(["find", ".", "-name", "x"]), (["find", ".", "-name", "x"], False, False))

    def test_a_wrapper_that_hands_its_command_to_a_shell(self):
        self.assertEqual(guard.unwrap(["flock", "/tmp/l", "-c", "git push"]), (["sh", "-c", "git push"], True, True))
        self.assertEqual(guard.unwrap(["watch", "-n", "1", "git", "push"]), (["sh", "-c", "git push"], True, True))


class NotSeen(unittest.TestCase):
    """The forms Part 1 lists as not seen, read as what they are (issue29.question.3)."""

    def test_a_program_built_at_run_time(self):
        self.assertEqual(programs("G=git; $G stash"), [["$G", "stash"]])

    def test_text_piped_into_a_shell(self):
        self.assertEqual(programs("echo 'git stash' | bash"), [["echo", "git stash"], ["bash"]])
        self.assertEqual(inner("echo 'git stash' | bash"), [])

    def test_a_script_run_or_sourced(self):
        self.assertEqual(programs("bash x.sh; source x"), [["bash", "x.sh"], ["source", "x"]])

    def test_what_xargs_reads(self):
        self.assertEqual(programs("echo stash | xargs git"), [["echo", "stash"], ["git"]])

    def test_another_language(self):
        self.assertEqual(programs("""python3 -c "subprocess.run(['git', 'stash'])\""""),
                         [["python3", "-c", "subprocess.run(['git', 'stash'])"]])


if __name__ == "__main__":
    unittest.main()
