"""24e: the loading hook, in bash and in PowerShell, given a project (#24, part 6).

Each case runs on both sides: bash where it is, and Windows PowerShell where `powershell.exe` and
`wslpath` are (WSL on Windows), its projects in the Windows temporary folder so Windows' git reads
them. Both sides must hand the same text."""

import json
import os
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
HOOKS = os.path.join(ROOT, "plugin", "hooks")
COPY, LOCAL = ".reverse-ponytail/core/WORKFLOW.md", ".reverse-ponytail/WORKFLOW.md"
SET, LOCALSET = ".reverse-ponytail/settings.json", ".reverse-ponytail/settings.local.json"
ADAPTERS = ".reverse-ponytail/core/adapters/"
SETUP = "run reverse-ponytail's setup ($reverse-ponytail:setup)"
CHECK = 'run python3 "/plugin/bin/check-settings" in the project'
HEAD = "reverse-ponytail: this project's workflow, handed whole at the session's start. Each file follows its own heading line.\n"
SETTINGS = {"adapters": {"testrun": {"name": "command", "command": "make test", "timeout": 60},
                         "plandoc": {"claude": {"name": "claude-docs"}, "codex": {"name": "chatgpt-pages"}}}}
FILES = {
    COPY: "# The loop\n\n- <a id=\"rule.keys\"></a>**rule.keys:** Keys.\n",
    ADAPTERS + "testrun-command.md": "Run the test command.\n",
    ADAPTERS + "plandoc-chatgpt-pages.md": "Write the plan in a page.\n",
    ADAPTERS + "plandoc-claude-docs.md": "Write the plan in a doc.\n",
    LOCAL: "# Local workflow\n\nThe code word is HERON-4.\n",
    SET: json.dumps(SETTINGS, indent=2) + "\n",
    LOCALSET: '{"commands": {"git": ["git", "git.exe"]}}\n',
}


def clean_env():
    return {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "PLUGIN_", "CLAUDE"))}


def text(*paths, notes=(), files=FILES):
    """The text the hook hands: its heading, each note, then each file under its heading line."""
    out = HEAD + "".join(f"\nreverse-ponytail: {n}\n" for n in notes)
    return out + "".join(f"\n===== {p} =====\n\n{files[p]}" for p in paths)


def windows_temp():
    if not (shutil.which("powershell.exe") and shutil.which("wslpath")):
        return None
    r = subprocess.run(["powershell.exe", "-NoProfile", "-Command", "[System.IO.Path]::GetTempPath()"],
                       capture_output=True, text=True, timeout=60)
    return subprocess.run(["wslpath", "-u", r.stdout.strip()], capture_output=True, text=True,
                          timeout=60).stdout.strip() or None


class Bash(unittest.TestCase):
    """Each case, on the bash side."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=self.temp_dir())
        self.root = os.path.join(os.path.realpath(self.tmp.name), "project")
        os.makedirs(os.path.join(self.root, "sub"))
        subprocess.run(["git", "init", "-q", self.root], check=True, timeout=60, env=clean_env())
        for path, body in FILES.items():
            self.put(path, body)

    def tearDown(self):
        self.tmp.cleanup()

    def temp_dir(self):
        return None

    def put(self, path, body, raw=False):
        full = os.path.join(self.root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as f:
            f.write(body if raw else body.encode("utf-8"))

    def drop(self, path):
        os.remove(os.path.join(self.root, path))

    def stdin(self, cwd):
        return json.dumps({"session_id": "s", "hook_event_name": "SessionStart", "source": "startup", "cwd": cwd})

    def run_hook(self, cwd=None, plugin_root="/plugin", claude_plugin_root=None, here=ROOT, stdin=None):
        """The hook run as Codex runs it: PLUGIN_ROOT and CLAUDE_PLUGIN_ROOT both set to the plugin's folder."""
        env = clean_env()
        if plugin_root:
            env["PLUGIN_ROOT"] = plugin_root
        if plugin_root or claude_plugin_root:
            env["CLAUDE_PLUGIN_ROOT"] = claude_plugin_root or plugin_root
        return subprocess.run(["bash", os.path.join(HOOKS, "load.sh")],
                              input=self.stdin(cwd or self.root) if stdin is None else stdin,
                              capture_output=True, text=True, timeout=60, env=env, cwd=here)

    def handed(self, **kwargs):
        r = self.run_hook(**kwargs)
        self.assertEqual(r.returncode, 0, r.stderr)
        if not r.stdout:
            return None
        out = json.loads(r.stdout)["hookSpecificOutput"]
        self.assertEqual(out["hookEventName"], "SessionStart")
        return out["additionalContext"]

    def test_a_project_is_handed_whole_in_order_from_a_subfolder(self):
        self.assertEqual(self.handed(cwd=os.path.join(self.root, "sub")),
                         text(COPY, ADAPTERS + "testrun-command.md",
                              ADAPTERS + "plandoc-chatgpt-pages.md", LOCAL, SET, LOCALSET))

    def test_a_missing_copy_is_named_and_the_rest_handed(self):
        self.drop(COPY)
        self.assertEqual(self.handed(), text(
            ADAPTERS + "testrun-command.md", ADAPTERS + "plandoc-chatgpt-pages.md",
            LOCAL, SET, LOCALSET, notes=[f"{COPY}, the copy of the core, is missing: {SETUP}."]))

    def test_settings_that_are_not_json_are_named_and_the_core_still_handed(self):
        self.put(LOCALSET, '{"adapters": ')
        self.assertEqual(self.handed(), text(
            COPY, LOCAL, notes=[f"{LOCALSET} is not a JSON object, so the settings were not read: {CHECK}."]))

    def test_a_broken_committed_file_beside_a_good_local_one_hands_neither(self):
        self.put(SET, '{"adapters": ')
        self.assertEqual(self.handed(), text(
            COPY, LOCAL, notes=[f"{SET} is not a JSON object, so the settings were not read: {CHECK}."]))

    def test_a_missing_adapter_and_local_workflow_are_named(self):
        self.drop(ADAPTERS + "testrun-command.md")
        self.drop(LOCAL)
        self.assertEqual(self.handed(), text(
            COPY, ADAPTERS + "plandoc-chatgpt-pages.md", SET, LOCALSET, notes=[
                f"{ADAPTERS}testrun-command.md, the testrun adapter the settings choose, is missing: {SETUP}.",
                f"{LOCAL}, the local workflow, is missing: {SETUP}."]))

    def test_the_local_settings_choose_over_the_committed_ones(self):
        self.put(LOCALSET, '{"adapters": {"plandoc": {"codex": {"name": "claude-docs"}}}}\n')
        files = dict(FILES, **{LOCALSET: '{"adapters": {"plandoc": {"codex": {"name": "claude-docs"}}}}\n'})
        self.assertEqual(self.handed(), text(
            COPY, ADAPTERS + "testrun-command.md", ADAPTERS + "plandoc-claude-docs.md",
            LOCAL, SET, LOCALSET, files=files))

    def test_an_adapter_name_that_is_a_path_is_not_read(self):
        self.put(SET, json.dumps({"adapters": {"testrun": {"name": "../../WORKFLOW"}}}))
        files = dict(FILES, **{SET: json.dumps({"adapters": {"testrun": {"name": "../../WORKFLOW"}}})})
        self.assertEqual(self.handed(), text(COPY, LOCAL, SET, LOCALSET, files=files))

    def test_no_settings_files_hand_no_adapter(self):
        self.drop(SET)
        self.drop(LOCALSET)
        self.assertEqual(self.handed(), text(COPY, LOCAL))

    def test_a_byte_order_mark_is_not_handed(self):
        self.put(LOCAL, b"\xef\xbb\xbf" + FILES[LOCAL].encode(), raw=True)
        self.put(SET, b"\xef\xbb\xbf" + FILES[SET].encode(), raw=True)
        self.assertEqual(self.handed(), text(
            COPY, ADAPTERS + "testrun-command.md",
            ADAPTERS + "plandoc-chatgpt-pages.md", LOCAL, SET, LOCALSET))

    def test_text_that_is_not_ascii_is_handed_as_it_is(self):
        files = dict(FILES, **{LOCAL: "# Local workflow\n\nThe code word is HÉRON-4 — été.\n"})
        self.put(LOCAL, files[LOCAL])
        self.assertEqual(self.handed(), text(
            COPY, ADAPTERS + "testrun-command.md",
            ADAPTERS + "plandoc-chatgpt-pages.md", LOCAL, SET, LOCALSET, files=files))

    def test_without_plugin_root_it_hands_nothing_as_in_claude_code(self):
        self.assertIsNone(self.handed(plugin_root=None, claude_plugin_root="/plugin"))

    def test_a_plugin_root_that_is_not_this_plugins_hands_nothing(self):
        self.assertIsNone(self.handed(plugin_root="/elsewhere", claude_plugin_root="/plugin"))

    def same_folder_two_ways(self):
        sub = os.path.join(self.root, "sub")
        return sub, sub + "/."

    def test_the_plugins_folder_spelled_two_ways_still_hands_the_project(self):
        plugin_root, claude_plugin_root = self.same_folder_two_ways()
        self.assertEqual(self.handed(plugin_root=plugin_root, claude_plugin_root=claude_plugin_root), text(
            COPY, ADAPTERS + "testrun-command.md", ADAPTERS + "plandoc-chatgpt-pages.md", LOCAL, SET, LOCALSET))

    def test_settings_that_are_empty_null_or_a_list_are_not_read(self):
        for body in ("", "null", "[]"):
            self.put(LOCALSET, body)
            self.assertEqual(self.handed(), text(COPY, LOCAL, notes=[
                f"{LOCALSET} is not a JSON object, so the settings were not read: {CHECK}."]), body)

    def test_a_local_entry_that_is_not_an_object_takes_the_adapter_away(self):
        body = '{"adapters": {"plandoc": {"codex": {"name": 5}}, "testrun": "command"}}\n'
        self.put(LOCALSET, body)
        self.assertEqual(self.handed(), text(COPY, LOCAL, SET, LOCALSET, files=dict(FILES, **{LOCALSET: body})))

    def test_keys_are_matched_with_their_case(self):
        body = json.dumps({"adapters": {"Plandoc": {"codex": {"name": "chatgpt-pages"}}, "testrun": {"Name": "command"}}})
        self.put(SET, body)
        self.assertEqual(self.handed(), text(COPY, LOCAL, SET, LOCALSET, files=dict(FILES, **{SET: body})))

    def test_input_with_no_cwd_reads_the_hooks_own_folder(self):
        r = self.run_hook(here=os.path.join(self.root, "sub"), stdin="{}")
        self.assertEqual(json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"], text(
            COPY, ADAPTERS + "testrun-command.md",
            ADAPTERS + "plandoc-chatgpt-pages.md", LOCAL, SET, LOCALSET))

    def test_a_folder_that_is_no_project_is_handed_nothing(self):
        shutil.rmtree(os.path.join(self.root, ".reverse-ponytail"))
        self.assertIsNone(self.handed())

    def test_the_cores_own_repository_hands_its_root_core_and_no_adapter(self):
        core = "<!-- reverse-ponytail core 0.1.0 -->\n\n" + FILES[COPY]
        self.put("WORKFLOW.md", core)
        self.drop(COPY)
        self.assertEqual(self.handed(), text("WORKFLOW.md", LOCAL, SET, LOCALSET, files=dict(FILES, **{"WORKFLOW.md": core})))

    def test_a_copy_wins_over_a_root_core(self):
        self.put("WORKFLOW.md", "<!-- reverse-ponytail core 0.1.0 -->\n\nThe root.\n")
        self.assertEqual(self.handed(), text(
            COPY, ADAPTERS + "testrun-command.md",
            ADAPTERS + "plandoc-chatgpt-pages.md", LOCAL, SET, LOCALSET))

    def test_a_root_workflow_with_no_version_line_is_no_core(self):
        self.put("WORKFLOW.md", "# The project's own\n")
        self.drop(COPY)
        got = self.handed() or ""
        self.assertNotIn("The project's own", got)
        self.assertIn(f"{COPY}, the copy of the core, is missing", got)


@unittest.skipUnless(windows_temp(), "Windows PowerShell is not reachable from here")
class PowerShell(Bash):
    """Each case, on the PowerShell side, in Windows PowerShell 5.1."""

    def temp_dir(self):
        return windows_temp()

    def same_folder_two_ways(self):
        sub = self.win(os.path.join(self.root, "sub"))
        return sub, sub.replace("\\", "/").upper() + "/"

    def win(self, path):
        return subprocess.run(["wslpath", "-w", path], capture_output=True, text=True, timeout=60).stdout.strip()

    def run_hook(self, cwd=None, plugin_root="/plugin", claude_plugin_root=None, here=ROOT, stdin=None):
        env = dict(clean_env(), WSLENV="PLUGIN_ROOT:CLAUDE_PLUGIN_ROOT")
        if plugin_root:
            env["PLUGIN_ROOT"] = plugin_root
        if plugin_root or claude_plugin_root:
            env["CLAUDE_PLUGIN_ROOT"] = claude_plugin_root or plugin_root
        return subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                               self.win(os.path.join(HOOKS, "load.ps1"))],
                              input=self.stdin(self.win(cwd or self.root)) if stdin is None else stdin,
                              capture_output=True, text=True, encoding="utf-8", timeout=120, env=env, cwd=here)


class Bash_NoJq(unittest.TestCase):
    def test_without_jq_the_bash_side_steps_aside(self):
        env = dict(clean_env(), PLUGIN_ROOT="/plugin", CLAUDE_PLUGIN_ROOT="/plugin", PATH="/nonexistent")
        r = subprocess.run([shutil.which("bash") or "/bin/bash", os.path.join(HOOKS, "load.sh")], input="{}", capture_output=True,
                           text=True, timeout=60, env=env)
        self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)


class Entry(unittest.TestCase):
    """The plugin's hooks.json: one SessionStart entry, each side's command naming its script."""

    def test_the_entry(self):
        with open(os.path.join(HOOKS, "hooks.json"), encoding="utf-8") as f:
            hooks = json.load(f)["hooks"]
        self.assertEqual(list(hooks), ["SessionStart"])
        [group] = hooks["SessionStart"]
        self.assertEqual(group["matcher"], "^(startup|clear|compact)$")
        [entry] = group["hooks"]
        self.assertEqual(entry["additionalContextLimit"], 0)
        self.assertEqual(entry["timeout"], 30)
        self.assertEqual(entry["command"], 'bash "${CLAUDE_PLUGIN_ROOT}/hooks/load.sh"')
        self.assertEqual(entry["commandWindows"],
                         'powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}/hooks/load.ps1"')


class ThisRepository(unittest.TestCase):
    def run_hook(self):
        return subprocess.run(["bash", os.path.join(HOOKS, "load.sh")], input=json.dumps({"cwd": ROOT}),
                              capture_output=True, text=True, timeout=60,
                              env=dict(clean_env(), PLUGIN_ROOT="/plugin", CLAUDE_PLUGIN_ROOT="/plugin"))

    def test_it_hands_the_root_core_and_the_local_workflow(self):
        r = self.run_hook()
        got = json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"]
        heads = [line for line in got.splitlines() if line.startswith("===== ")]
        settings = [f"===== {p} =====" for p in (SET, LOCALSET) if os.path.exists(os.path.join(ROOT, p))]
        self.assertEqual(heads, ["===== WORKFLOW.md =====", f"===== {LOCAL} ====="] + settings)
        with open(os.path.join(ROOT, "WORKFLOW.md"), encoding="utf-8") as f:
            self.assertIn(f.read(), got)


@unittest.skipUnless(windows_temp(), "Windows PowerShell is not reachable from here")
class ThisRepositoryPowerShell(ThisRepository):
    def run_hook(self):
        win = lambda p: subprocess.run(["wslpath", "-w", p], capture_output=True, text=True, timeout=60).stdout.strip()
        env = dict(clean_env(), PLUGIN_ROOT="/plugin", CLAUDE_PLUGIN_ROOT="/plugin", WSLENV="PLUGIN_ROOT:CLAUDE_PLUGIN_ROOT")
        return subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                               win(os.path.join(HOOKS, "load.ps1"))], input=json.dumps({"cwd": win(ROOT)}),
                              capture_output=True, text=True, encoding="utf-8", timeout=120, env=env, cwd=ROOT)



if __name__ == "__main__":
    unittest.main()
