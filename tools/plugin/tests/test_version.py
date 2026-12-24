"""#59, #61: the plugin's version and the core's are <major>.<minor>.<patch>.<count>, the count being the
repository's commit count with the commit itself, and a commit that breaks either is refused."""

import json
import os
import subprocess
import tempfile
import unittest
import unittest.mock

import version

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
GIT = ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "core.hooksPath=/dev/null",
       "-c", "init.defaultBranch=dev"]
NO_VERSION = object()


def clean_env():
    """The environment without git's hook variables, so a test run from a hook reads its own repository."""
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


class Repo:
    """A throwaway repository shaped like this one: a core whose first line is its version, a changelog,
    the plugin's manifest, an adapter, a template, a README and a local workflow.
    Its first commit is in the old form, as this repository's are before the switch."""

    def __init__(self):
        self.dir = tempfile.TemporaryDirectory()
        self.root = os.path.realpath(self.dir.name)
        self.git("init", "-q", ".")
        self.core("0.13.0")
        self.changes("0.13.0")
        self.manifest("0.1.0-dev.1")
        self.write("plugin/core/WORKFLOW-BACKGROUND.md", "# Backgrounds\n\n- A case.\n")
        self.write("plugin/adapters/claude.md", "# Adapter\n")
        self.write("plugin/lib/load.py", "# the loader\n")
        self.write("README.md", "# probe\n")
        self.write(".reverse-ponytail/WORKFLOW.md", "Core: 0.13.0, `plugin/core/WORKFLOW.md`.\n")
        self.commit("base")

    def git(self, *args):
        r = subprocess.run(["git", "-C", self.root, *GIT, *args], capture_output=True, text=True,
                           timeout=60, env=clean_env())
        if r.returncode:
            raise RuntimeError(r.stderr)
        return r.stdout

    def write(self, path, text, newline=""):
        full = os.path.join(self.root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8", newline=newline) as f:
            f.write(text)

    def core(self, v, rule="- A rule.", newline=""):
        """The core at `v`, and the template's Core: line with it, as a core raise writes both."""
        self.write("plugin/core/WORKFLOW.md", f"<!-- reverse-ponytail core {v} -->\n# The core\n\n{rule}\n", newline)
        self.template(v)

    def template(self, v):
        self.write("plugin/templates/WORKFLOW.md", f"# Local workflow\n\nCore: {v}, the copy in `core/WORKFLOW.md`.\n")

    def changes(self, *headings):
        self.write("plugin/core/CHANGES.md", "# Changes\n" + "".join(f"\n## {h}\n\n- Background: a line.\n" for h in headings))

    def manifest(self, v):
        if v is NO_VERSION:
            self.write(version.MANIFEST, '{"name": "probe"}\n')
        else:
            self.write(version.MANIFEST, json.dumps({"name": "probe", "version": v}) + "\n")

    def stage(self):
        self.git("add", "-A")

    def commit(self, message):
        self.stage()
        self.git("commit", "-qm", message)
        return self.head()

    def head(self):
        return self.git("rev-parse", "HEAD").strip()

    def next(self):
        """The count the next commit on HEAD takes."""
        return int(self.git("rev-list", "--count", "HEAD")) + 1

    def switch(self):
        """The switch, made right: manifest, core line, first heading and template all 0.13.0.<count>."""
        n = self.next()
        self.manifest(f"0.13.0.{n}")
        self.core(f"0.13.0.{n}")
        self.changes(f"0.13.0.{n}", "0.13.0")
        return self.commit("one version")

    def close(self):
        self.dir.cleanup()


class Check(unittest.TestCase):
    """The rules, read from what is staged (the commit hook's form) and from a commit (the push hook's)."""

    def setUp(self):
        self.repo = Repo()
        self.env = os.environ.copy()
        os.environ.clear()
        os.environ.update(clean_env())

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self.env)
        self.repo.close()

    def staged(self):
        self.repo.stage()
        return version.staged(self.repo.root)

    def committed(self, message="change"):
        """The commit's failures as the push hook reads them; the same as the staged form's, checked here."""
        before = self.staged()
        sha = self.repo.commit(message)
        after = [f.replace(version.AMEND, "") for f in before]
        self.assertEqual([f.replace(version.REORDER, "") for f in version.commit(self.repo.root, sha)], after)
        return before

    def assertRefused(self, fails, *parts):
        self.assertEqual(len(fails), 1, fails)
        for part in parts:
            self.assertIn(part, fails[0])

    # Before the switch, nothing is judged.

    def test_a_commit_that_adds_only_the_check_is_not_judged(self):
        self.repo.write("tools/plugin/version.py", "# the check\n")
        self.assertEqual(self.committed(), [])

    def test_a_plugin_change_in_the_old_form_after_the_old_form_is_not_judged(self):
        self.repo.write("plugin/lib/load.py", "# the loader, changed\n")
        self.repo.manifest(f"0.1.0-dev.{self.repo.next()}")
        self.assertEqual(self.committed(), [])

    def test_a_manifest_with_no_version_after_one_with_none_is_not_judged(self):
        self.repo.manifest(NO_VERSION)
        self.repo.commit("no version")
        self.repo.write("plugin/lib/load.py", "# the loader, changed\n")
        self.assertEqual(self.committed(), [])

    # The switch.

    def test_the_switch_with_the_stamp_passes(self):
        sha = self.repo.switch()
        self.assertEqual(version.commit(self.repo.root, sha), [])

    def test_the_stamp_riding_a_rule_change_is_refused(self):
        n = self.repo.next()
        self.repo.manifest(f"0.13.0.{n}")
        self.repo.core(f"0.13.0.{n}", rule="- A rule, reworded.")
        self.repo.changes(f"0.13.0.{n}", "0.13.0")
        self.assertRefused(self.committed(), f"is 0.13.0.{n}, its first three numbers not raised from 0.13.0")

    def test_a_later_stamp_is_refused(self):
        n = self.repo.next()
        self.repo.manifest(f"0.13.0.{n}")
        self.repo.write("plugin/lib/load.py", "# the loader, changed\n")
        self.assertEqual(self.committed("the manifest alone"), [])
        n = self.repo.next()
        self.repo.manifest(f"0.13.0.{n}")
        self.repo.core(f"0.13.0.{n}")
        self.repo.changes(f"0.13.0.{n}", "0.13.0")
        self.assertRefused(self.committed(), "its first three numbers not raised from 0.13.0")

    def test_a_stamp_that_lowers_the_core_is_refused(self):
        n = self.repo.next()
        self.repo.manifest(f"0.12.0.{n}")
        self.repo.core(f"0.12.0.{n}")
        self.repo.changes(f"0.12.0.{n}", "0.13.0")
        self.assertRefused(self.committed(), f"is 0.12.0.{n}, its first three numbers not raised from 0.13.0")

    def test_the_switch_one_off_is_refused_naming_the_right_version(self):
        n = self.repo.next()
        self.repo.manifest(f"0.13.0.{n - 1}")
        self.repo.core(f"0.13.0.{n - 1}")
        self.repo.changes(f"0.13.0.{n - 1}", "0.13.0")
        fails = self.committed()
        self.assertEqual(len(fails), 2, fails)
        self.assertIn(f"the core's version line is 0.13.0.{n - 1}: a commit that changes it writes the core's "
                      f"three numbers and its count, 0.13.0.{n}", fails[0])
        self.assertIn(f"{version.MANIFEST}'s version is 0.13.0.{n - 1}: this commit changes the plugin, so it is "
                      f"0.13.0.{n}", fails[1])

    # After the switch.

    def test_a_plugin_change_that_keeps_the_parents_version_is_refused(self):
        self.repo.switch()
        was = self.repo.next() - 1
        self.repo.write("plugin/lib/load.py", "# the loader, changed\n")
        self.assertRefused(self.committed(), f"version is 0.13.0.{was}: this commit changes the plugin, "
                                             f"so it is 0.13.0.{was + 1}")

    def test_a_plugin_change_that_goes_back_to_the_old_form_is_refused(self):
        self.repo.switch()
        self.repo.manifest(f"0.1.0-dev.{self.repo.next()}")
        self.repo.write("plugin/lib/load.py", "# the loader, changed\n")
        self.assertRefused(self.committed(), f"version is 0.1.0-dev.{self.repo.next() - 1}")

    def test_a_commit_that_deletes_the_manifest_is_refused(self):
        self.repo.switch()
        os.remove(os.path.join(self.repo.root, version.MANIFEST))
        self.assertRefused(self.committed(), f"{version.MANIFEST} is gone")

    def test_a_manifest_that_is_not_json_is_refused(self):
        self.repo.switch()
        self.repo.write(version.MANIFEST, '{"name": "probe", "version": \n')
        self.assertEqual(self.committed(), [f"{version.MANIFEST} is not valid JSON"])

    def test_a_commit_that_changes_only_the_readme_passes(self):
        self.repo.switch()
        self.repo.write("README.md", "# probe, reworded\n")
        self.assertEqual(self.committed(), [])

    def test_a_folder_named_plugins_is_not_the_plugin(self):
        self.repo.switch()
        self.repo.write("plugins/other/notes.md", "another plugin\n")
        self.assertEqual(self.committed(), [])

    def test_a_commit_that_raises_only_the_core_line_of_the_local_workflow_passes(self):
        sha = self.repo.switch()
        self.repo.write(".reverse-ponytail/WORKFLOW.md", f"Core: 0.13.0.{self.repo.next() - 1}, `plugin/core/WORKFLOW.md`.\n")
        self.assertEqual(self.committed(), [])
        self.assertEqual(version.state(self.repo.root, "HEAD")[2], version.state(self.repo.root, sha)[2])

    # A core change.

    def test_a_core_change_with_line_manifest_and_heading_alike_passes(self):
        self.repo.switch()
        n = self.repo.next()
        self.repo.core(f"0.14.0.{n}", rule="- A rule, changed.")
        self.repo.changes(f"0.14.0.{n}", f"0.13.0.{n - 1}", "0.13.0")
        self.repo.manifest(f"0.14.0.{n}")
        self.assertEqual(self.committed(), [])

    def test_a_core_change_that_writes_only_a_new_count_is_refused(self):
        self.repo.switch()
        n = self.repo.next()
        self.repo.core(f"0.13.0.{n}", rule="- A rule, changed.")
        self.repo.changes(f"0.13.0.{n}", f"0.13.0.{n - 1}", "0.13.0")
        self.repo.manifest(f"0.13.0.{n}")
        self.assertRefused(self.committed(), f"is 0.13.0.{n}, its first three numbers not raised from 0.13.0.{n - 1}")

    def test_a_core_change_whose_manifest_keeps_the_old_cores_numbers_is_refused(self):
        self.repo.switch()
        n = self.repo.next()
        self.repo.core(f"0.14.0.{n}", rule="- A rule, changed.")
        self.repo.changes(f"0.14.0.{n}", f"0.13.0.{n - 1}", "0.13.0")
        self.repo.manifest(f"0.13.0.{n}")
        self.assertRefused(self.committed(), f"version is 0.13.0.{n}: this commit changes the plugin, so it is 0.14.0.{n}")

    def test_a_core_change_whose_line_keeps_three_numbers_is_refused(self):
        self.repo.switch()
        n = self.repo.next()
        self.repo.core("0.14.0", rule="- A rule, changed.")
        self.repo.changes("0.14.0", f"0.13.0.{n - 1}", "0.13.0")
        self.repo.manifest(f"0.14.0.{n}")
        self.assertRefused(self.committed(), f"the core's version line is 0.14.0: a commit that changes it writes the "
                                             f"core's three numbers and its count, 0.14.0.{n}")

    def test_a_core_change_under_a_heading_of_three_numbers_is_refused(self):
        self.repo.switch()
        n = self.repo.next()
        self.repo.core(f"0.14.0.{n}", rule="- A rule, changed.")
        self.repo.changes("0.14.0", f"0.13.0.{n - 1}", "0.13.0")
        self.repo.manifest(f"0.14.0.{n}")
        self.assertRefused(self.committed(), f"CHANGES.md's first section is headed 0.14.0, not the core's version, "
                                             f"0.14.0.{n}")

    # A change to the core's files without a raise.

    def test_an_adapter_changed_without_a_raise_is_refused(self):
        self.repo.switch()
        self.repo.write("plugin/adapters/claude.md", "# Adapter, changed\n")
        self.repo.manifest(f"0.13.0.{self.repo.next()}")
        self.assertRefused(self.committed(), "changes plugin/adapters/claude.md, and not the core's version line")

    def test_the_backgrounds_changed_without_a_raise_are_refused(self):
        self.repo.switch()
        self.repo.write("plugin/core/WORKFLOW-BACKGROUND.md", "# Backgrounds\n\n- A case, and another.\n")
        self.repo.manifest(f"0.13.0.{self.repo.next()}")
        self.assertRefused(self.committed(), "changes plugin/core/WORKFLOW-BACKGROUND.md, and not the core's version line")

    def test_an_adapter_with_a_name_git_quotes_is_read_as_the_core(self):
        self.repo.switch()
        self.repo.write('plugin/adapters/\u00e9 x"q.md', "# Adapter\n")
        self.repo.manifest(f"0.13.0.{self.repo.next()}")
        self.assertRefused(self.committed(), 'changes plugin/adapters/\u00e9 x"q.md, and not the core')

    def test_an_adapter_moved_out_of_the_core_is_read_as_the_core(self):
        self.repo.switch()
        self.repo.git("mv", "plugin/adapters/claude.md", "plugin/lib/claude.md")
        self.repo.manifest(f"0.13.0.{self.repo.next()}")
        self.assertRefused(self.committed(), "changes plugin/adapters/claude.md, and not the core")

    def test_a_changelog_typo_needs_a_patch_raise(self):
        self.repo.switch()
        n = self.repo.next()
        with open(os.path.join(self.repo.root, "plugin/core/CHANGES.md"), encoding="utf-8") as f:
            text = f.read()
        self.repo.write("plugin/core/CHANGES.md", text.replace("- Background: a line.\n", "- Background: a line, fixed.\n"))
        self.repo.manifest(f"0.13.0.{n}")
        self.assertRefused(self.staged(), "changes plugin/core/CHANGES.md, and not the core's version line")
        self.repo.core(f"0.13.1.{n}")
        self.repo.write("plugin/core/CHANGES.md", f"# Changes\n\n## 0.13.1.{n}\n\n- Background: a typo fixed.\n"
                        + text.split("\n", 2)[2].replace("- Background: a line.\n", "- Background: a line, fixed.\n"))
        self.repo.manifest(f"0.13.1.{n}")
        self.assertEqual(self.committed(), [])

    # How it reads.

    def test_windows_line_ends_read_as_the_same_version(self):
        self.repo.switch()
        n = self.repo.next()
        self.repo.core(f"0.13.0.{n - 1}", newline="\r\n")
        self.repo.stage()
        self.assertEqual(version.state(self.repo.root, ":")[0], f"0.13.0.{n - 1}")
        self.repo.core(f"0.14.0.{n}", rule="- A rule, changed.", newline="\r\n")
        self.repo.changes(f"0.14.0.{n}", f"0.13.0.{n - 1}", "0.13.0")
        self.repo.manifest(f"0.14.0.{n}")
        self.assertEqual(self.committed(), [])

    def test_a_git_that_fails_is_not_taken_for_a_missing_file(self):
        with self.assertRaises(version.GitError):
            version.state(self.repo.root, "0" * 40)
        with self.assertRaises(version.GitError):
            version.commit(self.repo.root, "nosuchref")
        # The manifest is listed in the commit, and reading it fails: its object is gone.
        blob = self.repo.git("rev-parse", f"HEAD:{version.MANIFEST}").strip()
        os.remove(os.path.join(self.repo.root, ".git", "objects", blob[:2], blob[2:]))
        with self.assertRaises(version.GitError) as e:
            version.state(self.repo.root, "HEAD")
        self.assertIn("cat-file", str(e.exception))

    def test_a_staged_merge_counts_both_sides(self):
        base = self.repo.switch()
        self.repo.write("README.md", "# probe, on dev\n")
        self.repo.commit("dev")
        self.repo.git("checkout", "-qb", "side", base)
        self.repo.write("docs.md", "a side note\n")
        self.repo.commit("side one")
        self.repo.write("docs.md", "a side note, again\n")
        self.repo.commit("side two")
        self.repo.git("checkout", "-q", "dev")
        self.repo.git("merge", "-q", "--no-commit", "--no-ff", "side")
        both = int(self.repo.git("rev-list", "--count", "HEAD", "MERGE_HEAD")) + 1
        self.repo.write("plugin/lib/load.py", "# the loader, changed in the merge\n")
        self.repo.manifest(f"0.13.0.{self.repo.next()}")
        self.assertRefused(self.staged(), f"so it is 0.13.0.{both}")
        self.assertNotIn("amend", self.staged()[0])
        self.repo.manifest(f"0.13.0.{both}")
        self.assertEqual(self.staged(), [])
        sha = self.repo.commit("merge side")
        self.assertEqual(int(self.repo.git("rev-list", "--count", sha)), both)
        self.assertEqual(version.commit(self.repo.root, sha), [])

    def test_a_staged_octopus_merge_counts_every_branch(self):
        base = self.repo.switch()
        for branch in ("a", "b"):
            self.repo.git("checkout", "-qb", branch, base)
            self.repo.write(f"{branch}.md", f"on {branch}\n")
            self.repo.commit(branch)
        self.repo.git("checkout", "-q", "dev")
        self.repo.write("README.md", "# probe, on dev\n")
        self.repo.commit("dev")
        self.repo.git("merge", "-q", "--no-commit", "--no-ff", "a", "b")
        every = int(self.repo.git("rev-list", "--count", "HEAD", "a", "b")) + 1
        self.repo.write("plugin/lib/load.py", "# the loader, changed in the merge\n")
        self.repo.manifest(f"0.13.0.{every}")
        self.assertEqual(self.staged(), [])
        sha = self.repo.commit("merge a and b")
        self.assertEqual(int(self.repo.git("rev-list", "--count", sha)), every)

    def test_an_amend_is_told_it_counts_one_too_many(self):
        self.repo.switch()
        n = self.repo.next()
        self.repo.write("plugin/lib/load.py", "# the loader, changed\n")
        self.repo.manifest(f"0.13.0.{n}")
        self.repo.commit("a plugin change")
        # An amend runs the hook with HEAD still the commit it replaces: the right version is n, the count n + 1.
        self.repo.write("plugin/lib/load.py", "# the loader, changed and amended\n")
        fails = self.staged()
        self.assertRefused(fails, f"so it is 0.13.0.{n + 1}", "if this is an amend, it counts one too many")
        self.assertTrue(fails[0].endswith(version.AMEND))

    def test_a_new_commit_is_told_the_hint_is_for_an_amend_alone(self):
        self.repo.switch()
        was = self.repo.next() - 1
        self.repo.write("plugin/lib/load.py", "# the loader, changed\n")
        fails = self.staged()
        self.assertRefused(fails, f"version is 0.13.0.{was}: this commit changes the plugin, so it is "
                                  f"0.13.0.{was + 1}; if this is an amend")

    # The template's Core: line.

    def test_a_core_raise_that_leaves_the_template_is_refused(self):
        self.repo.switch()
        n = self.repo.next()
        self.repo.manifest(f"0.14.0.{n}")
        self.repo.core(f"0.14.0.{n}", rule="- A rule, changed.")
        self.repo.changes(f"0.14.0.{n}", "0.13.0")
        self.repo.template(f"0.13.0.{n - 1}")
        self.assertRefused(self.committed(), f"{version.TEMPLATE}'s Core: line names 0.13.0.{n - 1}, not the "
                                             f"core's version, 0.14.0.{n}")

    def test_a_template_with_an_older_count_is_refused(self):
        self.repo.switch()
        n = self.repo.next()
        self.repo.manifest(f"0.13.0.{n}")
        self.repo.template(f"0.13.0.{n - 2}")
        self.assertRefused(self.committed(), f"Core: line names 0.13.0.{n - 2}, not the core's version, "
                                             f"0.13.0.{n - 1}")

    def test_a_stale_template_before_the_switch_is_not_judged(self):
        self.repo.write("plugin/lib/load.py", "# the loader, changed\n")
        self.repo.template("0.12.0")
        self.assertEqual(self.committed(), [])

    def test_a_template_changed_to_another_version_is_refused(self):
        self.repo.switch()
        n = self.repo.next()
        self.repo.manifest(f"0.13.0.{n}")
        self.repo.template("0.13.1")
        self.assertRefused(self.committed(), "Core: line names 0.13.1, not the core's version")

    def test_a_template_with_no_core_line_is_refused(self):
        self.repo.switch()
        n = self.repo.next()
        self.repo.manifest(f"0.13.0.{n}")
        self.repo.write("plugin/templates/WORKFLOW.md", "# Local workflow\n")
        self.assertRefused(self.committed(), f"{version.TEMPLATE} has no Core: line")

    def test_a_repository_with_no_template_is_not_asked_for_one(self):
        self.repo.switch()
        os.remove(os.path.join(self.repo.root, version.TEMPLATE))
        self.repo.manifest(f"0.13.0.{self.repo.next()}")
        self.assertEqual(self.committed(), [])

    def test_a_core_raise_with_its_template_passes(self):
        self.repo.switch()
        n = self.repo.next()
        self.repo.manifest(f"0.14.0.{n}")
        self.repo.core(f"0.14.0.{n}", rule="- A rule, changed.")
        self.repo.changes(f"0.14.0.{n}", "0.13.0")
        self.assertEqual(self.committed(), [])

    def test_a_stray_file_in_the_cores_folder_is_refused(self):
        # #64: the deleted build check refused it; a core raise with everything else right.
        self.repo.switch()
        n = self.repo.next()
        self.repo.core(f"0.14.0.{n}", "- A rule, changed.")
        self.repo.changes(f"0.14.0.{n}", "0.13.0")
        self.repo.manifest(f"0.14.0.{n}")
        for path in ("plugin/core/notes.md", "plugin/core/old/WORKFLOW.md"):
            with self.subTest(path=path):
                self.repo.write(path, "extra\n")
                self.assertRefused(self.staged(), f"{path} is none of the core's files")
                os.remove(os.path.join(self.repo.root, path))
        self.repo.write("plugin/core/notes.md", "extra\n")
        self.assertRefused(self.committed(), "plugin/core/notes.md is none of the core's files")

    def test_the_loops_version_line_is_the_cores(self):  # #94
        self.repo.switch()
        n = self.repo.next()
        self.repo.manifest(f"0.14.0.{n}")
        self.repo.core(f"0.14.0.{n}")
        self.repo.changes(f"0.14.0.{n}")
        self.repo.write("plugin/core/LOOP.md", f"<!-- reverse-ponytail core 0.14.0.{n} -->\n")
        self.assertEqual(self.staged(), [])
        self.repo.write("plugin/core/LOOP.md", "<!-- reverse-ponytail core 0.13.0 -->\n")
        self.assertRefused(self.staged(), f"plugin/core/LOOP.md's version line is 0.13.0, not the core's version, 0.14.0.{n}")

    def test_a_core_file_brought_back_to_the_root_is_refused(self):
        self.repo.switch()
        for name in version.NAMES:
            with self.subTest(name=name):
                self.repo.write(name, "# Back\n")
                self.assertRefused(self.staged(), f"{name} is at the repository's root", f"goes in plugin/core/{name}")
                os.remove(os.path.join(self.repo.root, name))
        self.repo.write("WORKFLOW.md", "# Back\n")
        self.assertRefused(self.committed(), "WORKFLOW.md is at the repository's root")

    def test_the_core_moved_to_the_root_is_refused_naming_both(self):
        self.repo.switch()
        self.repo.git("mv", "plugin/core/WORKFLOW.md", "WORKFLOW.md")
        fails = self.committed()
        self.assertEqual(len(fails), 2, fails)
        self.assertIn("WORKFLOW.md is at the repository's root", fails[0])
        self.assertIn("plugin/core/WORKFLOW.md is missing or has no core version line", fails[1])

    def test_commits_that_still_hold_the_root_files_pass(self):
        # This repository's commits up to #64's last: the parent holds them too, changed or not.
        for name in version.NAMES:
            self.repo.write(name, "# At the root\n")
        self.repo.commit("the root files, in the old form")
        base = self.repo.switch()
        self.repo.write("WORKFLOW.md", "# At the root, changed\n")
        self.repo.commit("a root file changed")
        os.remove(os.path.join(self.repo.root, "WORKFLOW.md"))
        self.repo.commit("one gone")
        tip = self.repo.head()
        self.assertEqual(version.pushed(self.repo.root, tip, base), [])
        self.repo.write("WORKFLOW.md", "# Back\n")
        self.assertRefused(self.committed(), "WORKFLOW.md is at the repository's root")

    def test_a_shallow_clone_stops(self):
        self.repo.switch()
        self.repo.write("README.md", "# probe, again\n")
        self.repo.commit("again")
        with tempfile.TemporaryDirectory() as d:
            clone = os.path.join(d, "clone")
            subprocess.run(["git", "clone", "-q", "--depth", "1", "file://" + self.repo.root, clone],
                           check=True, capture_output=True, timeout=60, env=clean_env())
            for read in (lambda: version.staged(clone), lambda: version.commit(clone, "HEAD")):
                with self.assertRaises(version.GitError) as e:
                    read()
                self.assertIn("shallow clone, so its commit count is not the repository's", str(e.exception))

    # The push hook's form.

    def test_the_push_form_over_the_three_commits_passes(self):
        base = self.repo.head()
        self.repo.write("tools/plugin/version.py", "# the check\n")
        self.repo.commit("the check")
        n = self.repo.next()
        self.repo.switch()
        self.repo.write(".reverse-ponytail/WORKFLOW.md", f"Core: 0.13.0.{n}, `plugin/core/WORKFLOW.md`.\n")
        tip = self.repo.commit("Core: line")
        self.assertEqual(version.pushed(self.repo.root, tip, base), [])

    def test_the_push_form_refuses_a_commit_made_with_commit_tree(self):
        base = self.repo.switch()
        self.repo.write("plugin/lib/load.py", "# the loader, changed\n")
        self.repo.stage()
        tree = self.repo.git("write-tree").strip()
        sha = self.repo.git("commit-tree", tree, "-p", base, "-m", "no hook ran").strip()
        fails = version.pushed(self.repo.root, sha, base)
        self.assertRefused(fails, f"commit {sha[:12]}: ", "this commit changes the plugin",
                           "set it again where the commit now stands")
        # A right commit on top: the push still reads the one below it.
        self.repo.git("reset", "-q", "--soft", sha)
        self.repo.manifest(f"0.13.0.{self.repo.next()}")
        self.repo.write("plugin/lib/load.py", "# the loader, changed again\n")
        tip = self.repo.commit("right on top")
        self.assertEqual(version.commit(self.repo.root, tip), [])
        self.assertRefused(version.pushed(self.repo.root, tip, base), f"commit {sha[:12]}: ")

    def test_the_push_form_refuses_a_rebased_plugin_commit_whose_count_moved(self):
        base = self.repo.switch()
        self.repo.git("checkout", "-qb", "side")
        n = self.repo.next()
        self.repo.write("plugin/lib/load.py", "# the loader, changed\n")
        self.repo.manifest(f"0.13.0.{n}")
        made = self.repo.commit("a plugin change")
        self.assertEqual(version.commit(self.repo.root, made), [])
        self.repo.git("checkout", "-q", "dev")
        self.repo.write("README.md", "# probe, on dev first\n")
        self.repo.commit("dev first")
        self.repo.git("cherry-pick", made)
        tip = self.repo.head()
        self.assertRefused(version.pushed(self.repo.root, tip, base), f"so it is 0.13.0.{n + 1}")

    def test_a_new_branch_pushes_what_no_remote_has(self):
        self.repo.switch()
        self.repo.write("plugin/lib/load.py", "# the loader, changed\n")
        tip = self.repo.commit("a plugin change, version kept")
        self.assertRefused(version.pushed(self.repo.root, tip, version.ZERO), "this commit changes the plugin")


class Raised(unittest.TestCase):
    """#94: from the count RAISED on, any change to the plugin raises its three numbers, not one to the core alone."""

    setUp, tearDown, staged, committed, assertRefused = (Check.setUp, Check.tearDown, Check.staged, Check.committed,
                                                         Check.assertRefused)

    def hook(self, v):
        """The loader changed, and the manifest at `v`; the core and its version stay."""
        self.repo.write("plugin/lib/load.py", f"# the loader, changed for {v}\n")
        self.repo.manifest(v)

    def raised(self, since=0):
        self.repo.switch()
        mock = unittest.mock.patch.object(version, "RAISED", since)
        mock.start()
        self.addCleanup(mock.stop)
        return self.repo.next()

    def test_a_hook_change_that_raises_the_plugin_alone_passes(self):
        n = self.raised()
        for v in (f"0.13.1.{n}", f"0.14.0.{n + 1}", f"0.14.1.{n + 2}"):
            self.hook(v)
            self.assertEqual(self.committed(), [])

    def test_a_hook_change_that_raises_only_the_count_is_refused(self):
        n = self.raised()
        self.hook(f"0.13.0.{n}")
        self.assertRefused(self.committed(), f"three numbers are raised from 0.13.0.{n - 1} and its fourth is {n}, as in 0.13.1.{n}")

    def test_a_hook_change_with_lower_numbers_another_count_or_another_form_is_refused(self):
        n = self.raised()
        for v in (f"0.12.9.{n}", f"0.13.1.{n + 1}", f"0.13.1.1{n}", "0.13.1", f"0.13.1.0.{n}", NO_VERSION):
            with self.subTest(v=v):
                self.hook(v)
                self.assertRefused(self.staged(), f"as in 0.13.1.{n}")

    def test_a_change_to_the_manifest_or_a_skill_alone_raises_it_too(self):
        n = self.raised()
        self.repo.write("plugin/skills/setup/SKILL.md", "# Setup\n")
        self.assertRefused(self.staged(), f"as in 0.13.1.{n}")
        self.repo.manifest(f"0.13.1.{n}")
        self.assertEqual(self.committed(), [])
        self.repo.write(version.MANIFEST, json.dumps({"name": "probe two", "version": f"0.13.1.{n}"}) + "\n")
        self.assertRefused(self.committed(), f"as in 0.13.2.{n + 1}")

    def test_a_core_change_is_raised_over_the_plugin(self):
        n = self.raised()
        self.hook(f"0.13.1.{n}")
        self.assertEqual(self.committed(), [])
        for v, fails in ((f"0.13.1.{n + 1}", 1), (f"0.13.2.{n + 1}", 0)):
            with self.subTest(v=v):
                self.repo.core(v, rule="- A rule, changed.")
                self.repo.changes(v, f"0.13.0.{n - 1}", "0.13.0")
                self.repo.manifest(v)
                got = self.staged()
                self.assertEqual(len(got), fails, got)
                if fails:
                    self.assertIn(f"is {v}, its first three numbers not raised from 0.13.1.{n}", got[0])
        self.assertEqual(self.committed(), [])

    def test_a_commit_before_the_count_is_held_to_the_rule_it_was_made_under(self):
        n = self.raised(since=0)
        for since, v in ((n + 1, f"0.13.0.{n}"), (n, f"0.13.1.{n}")):
            with self.subTest(since=since), unittest.mock.patch.object(version, "RAISED", since):
                self.hook(v)
                self.assertEqual(self.staged(), [])

    def test_this_repositorys_count(self):
        def judge(count, plugin):  # the loader changed at `count`, after a commit whose core and plugin are 0.26.0.150
            now, before = ((c, c, m, "", c, [], [], c) for c, m in (("0.26.0.150", plugin), ("0.26.0.150", "0.26.0.150")))
            return len(version.failures(now, before, count, ["plugin/lib/load.py"]))
        self.assertEqual([judge(152, "0.26.0.152"), judge(152, "0.26.1.152")], [0, 1])
        self.assertEqual([judge(153, "0.26.0.153"), judge(153, "0.26.1.153")], [1, 0])


class Hooks(unittest.TestCase):
    """The hook scripts run the check: a throwaway repository that holds them and version.py."""

    def setUp(self):
        self.repo = Repo()
        for name in ("version.py", "pre-commit", "pre-push"):
            with open(os.path.join(ROOT, "tools/plugin", name), encoding="utf-8") as f:
                self.repo.write("tools/plugin/" + name, f.read())
        with open(os.path.join(ROOT, "tools/python"), encoding="utf-8") as f:
            self.repo.write("tools/python", f.read())
        self.base = self.repo.switch()

    def tearDown(self):
        self.repo.close()

    def sh(self, *args):
        return subprocess.run(["sh", *args], cwd=self.repo.root, capture_output=True, text=True,
                              timeout=120, env=clean_env())

    def test_pre_commit_refuses_a_wrong_version(self):
        self.repo.write("plugin/lib/load.py", "# the loader, changed\n")
        self.repo.stage()
        r = self.sh("tools/plugin/pre-commit")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("version: plugin/.claude-plugin/plugin.json's version is", r.stderr)
        self.repo.manifest(f"0.13.0.{self.repo.next()}")
        self.repo.stage()
        r = self.sh("tools/plugin/pre-commit")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_pre_commit_reads_the_temporary_index_of_a_commit_of_paths(self):
        hooks = os.path.join(self.repo.root, ".git", "test-hooks")
        os.makedirs(hooks)
        with open(os.path.join(hooks, "pre-commit"), "w", encoding="utf-8") as f:
            f.write("#!/bin/sh\nsh tools/plugin/pre-commit\n")
        os.chmod(os.path.join(hooks, "pre-commit"), 0o755)
        self.repo.write("plugin/lib/load.py", "# the loader, changed\n")
        self.repo.manifest(f"0.13.0.{self.repo.next()}")
        self.repo.stage()
        r = subprocess.run(["git", "-C", self.repo.root, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                            "-c", f"core.hooksPath={hooks}", "commit", "-qm", "the loader alone", "plugin/lib/load.py"],
                           capture_output=True, text=True, timeout=120, env=clean_env())
        self.assertNotEqual(r.returncode, 0, "a commit of load.py alone went in with the version left out")
        self.assertIn("this commit changes the plugin", r.stderr)

    def test_pre_push_refuses_a_wrong_version(self):
        self.repo.write("plugin/lib/load.py", "# the loader, changed\n")
        tip = self.repo.commit("a plugin change, version kept")
        r = self.sh("tools/plugin/pre-push", tip, self.base)
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn(f"version: commit {tip[:12]}: ", r.stderr)
        self.assertEqual(self.sh("tools/plugin/pre-push", self.base, self.base).returncode, 0)


class ThisRepository(unittest.TestCase):
    def test_a_commit_that_does_not_exist(self):
        r = subprocess.run(["python3", "-B", os.path.join(ROOT, "tools/plugin/version.py"), "--commit", "nosuchref"],
                           capture_output=True, text=True, timeout=60, env=clean_env())
        self.assertEqual(r.returncode, 2, r.stderr)


if __name__ == "__main__":
    unittest.main()
