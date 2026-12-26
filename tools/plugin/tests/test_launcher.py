"""17a: the launcher (#17, part 1), run.sh and run.ps1, given a made-up PATH of fake and real Pythons.

Each case builds a throwaway plugin folder holding a copy of the launcher and a program in lib/ that
reports what it was given. run.sh's cases run everywhere; run.ps1's run where `powershell.exe` and
`wslpath` are (WSL on Windows) and a Windows Python is found, in the Windows temporary folder."""

import json
import ntpath
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
HOOKS = os.path.join(ROOT, "plugin", "hooks")
OFF = ("assent: the plugin's hooks are off: no Python 3.8 or newer was found as python3, python or py. "
       "Install Python 3, then start a new session.")
OFF_JSON = {"systemMessage": OFF, "hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": OFF}}
# The program the launcher runs: it reports its input, its arguments and two of its settings, then exits
# with the code its first argument names.
REPORT = """import json, os, sys
data = sys.stdin.buffer.read()
sys.stdout.buffer.write(json.dumps({"input": data.decode("utf-8"), "args": sys.argv[1:],
    "utf8": os.environ.get("PYTHONUTF8"), "nocache": os.environ.get("PYTHONDONTWRITEBYTECODE")}).encode("utf-8"))
sys.stdout.buffer.write(TAIL)
sys.exit(int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 0)
"""
# The report's second line: non-ASCII, ending in LF, so a launcher that re-encodes or re-ends the
# program's output is seen.
TAIL = "\nline two: é — 日\n".encode("utf-8")
INPUT = '{"cwd": "/p", "text": "é — 日"}'


def plugin(tmp):
    """A throwaway plugin folder: the launchers, and lib/report.py."""
    hooks, lib = os.path.join(tmp, "plugin", "hooks"), os.path.join(tmp, "plugin", "lib")
    os.makedirs(hooks)
    os.makedirs(lib)
    for name in ("run.sh", "run.ps1"):
        shutil.copy(os.path.join(HOOKS, name), hooks)
    with open(os.path.join(lib, "report.py"), "w", encoding="utf-8") as f:
        f.write(REPORT.replace("TAIL", repr(TAIL)))
    return os.path.join(tmp, "plugin")


def script(path, body):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("#!/bin/sh\n" + body)
    os.chmod(path, 0o755)
    return path


class Sh(unittest.TestCase):
    """run.sh, on Linux: candidates are links and scripts in folders made for each case."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = plugin(self.tmp.name)
        self.mark = os.path.join(self.tmp.name, "started")

    def tearDown(self):
        self.tmp.cleanup()

    def folder(self, name):
        path = os.path.join(self.tmp.name, name)
        os.makedirs(path, exist_ok=True)
        return path

    def link(self, folder, name, target=sys.executable):
        os.symlink(target, os.path.join(self.folder(folder), name))

    def run_sh(self, *args, path_dirs=(), stdin=INPUT, env=None):
        """run.sh with a PATH of the case's folders, then one holding readlink, which every system the
        launcher runs on has, and no Python."""
        system = self.folder("system")
        if not os.path.exists(os.path.join(system, "readlink")):
            os.symlink(shutil.which("readlink"), os.path.join(system, "readlink"))
        e = {"PATH": os.pathsep.join([os.path.join(self.tmp.name, d) for d in path_dirs] + [system]), "LANG": "C.UTF-8"}
        e.update(env or {})
        return subprocess.run(["/bin/sh", os.path.join(self.root, "hooks", "run.sh"), *args],
                              input=stdin.encode("utf-8"), capture_output=True, timeout=60, env=e)

    def report(self, r):
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(r.stdout.endswith(TAIL), r.stdout)
        return json.loads(r.stdout[:-len(TAIL)].decode("utf-8"))

    def test_a_real_python_runs_the_program_with_the_input_and_settings(self):
        self.link("a", "python3")
        got = self.report(self.run_sh("report", "x y", path_dirs=["a"]))
        self.assertEqual(got, {"input": INPUT, "args": ["x y"], "utf8": "1", "nocache": "1"})
        self.assertFalse(os.path.exists(os.path.join(self.root, "lib", "__pycache__")))

    def test_the_programs_exit_code_passes_through(self):
        self.link("a", "python3")
        self.assertEqual(self.run_sh("report", "2", path_dirs=["a"]).returncode, 2)

    def test_a_python_under_a_folder_with_a_space(self):
        self.link("Program Files/Py", "python3")
        self.assertEqual(self.report(self.run_sh("report", path_dirs=["Program Files/Py"]))["input"], INPUT)

    def test_app_installers_redirector_is_passed_over_without_starting_it(self):
        fake = script(os.path.join(self.tmp.name, "Microsoft.DesktopAppInstaller_8wekyb3d8bbwe", "Redirector"),
                      f": > '{self.mark}'\nexit 9009\n")
        self.link("WindowsApps", "python3", fake)
        self.link("b", "python")
        self.assertEqual(self.report(self.run_sh("report", path_dirs=["WindowsApps", "b"]))["input"], INPUT)
        self.assertFalse(os.path.exists(self.mark))

    def test_a_packaged_pythons_alias_is_used(self):
        self.link("WindowsApps", "python3")
        self.assertEqual(self.report(self.run_sh("report", path_dirs=["WindowsApps"]))["input"], INPUT)

    def test_macos_shim_without_command_line_tools_is_passed_over_without_starting_it(self):
        shim = script(os.path.join(self.tmp.name, "usrbin", "python3"), f": > '{self.mark}'\nexit 1\n")
        script(os.path.join(self.tmp.name, "tools", "uname"), "echo Darwin\n")
        script(os.path.join(self.tmp.name, "tools", "xcode-select"), "exit 2\n")
        self.link("b", "python")
        r = self.run_sh("report", path_dirs=["usrbin", "tools", "b"], env={"ASSENT_TEST_MACOS_SHIM": shim})
        self.assertEqual(self.report(r)["input"], INPUT)
        self.assertFalse(os.path.exists(self.mark))

    def test_macos_python3_is_used_where_the_command_line_tools_are(self):
        self.link("usrbin", "python3")
        script(os.path.join(self.tmp.name, "tools", "uname"), "echo Darwin\n")
        script(os.path.join(self.tmp.name, "tools", "xcode-select"), "exit 0\n")
        shim = os.path.join(self.tmp.name, "usrbin", "python3")
        r = self.run_sh("report", path_dirs=["usrbin", "tools"], env={"ASSENT_TEST_MACOS_SHIM": shim})
        self.assertEqual(self.report(r)["input"], INPUT)

    def test_a_python_too_old_or_a_broken_shim_is_passed_over(self):
        self.link("b", "python")
        # Too old: a real Python that reports itself as 3.7, so the launcher's own check turns it away.
        old = (f"[ \"$1\" = -c ] || exit 1\nexec '{sys.executable}' -c "
               "'import sys; sys.version_info = (3, 7, 0); sys.executable = \"/nonexistent/python3.7\"; exec(sys.argv[1])' \"$2\"\n")
        for name, body in (("too old", old),
                           ("a broken shim", 'echo "pyenv: python3: command not found" >&2\nexit 127\n')):
            with self.subTest(name):
                script(os.path.join(self.tmp.name, "old", "python3"), body)
                self.assertEqual(self.report(self.run_sh("report", path_dirs=["old", "b"]))["input"], INPUT)

    def test_python_2_named_python3_is_passed_over(self):
        script(os.path.join(self.tmp.name, "old", "python3"), 'echo "  File \\"<string>\\", line 3" >&2\nexit 1\n')
        self.link("b", "python")
        self.assertEqual(self.report(self.run_sh("report", path_dirs=["old", "b"]))["input"], INPUT)

    def test_a_shim_gets_no_input_and_the_program_runs_by_the_pythons_own_path(self):
        seen = os.path.join(self.tmp.name, "seen")
        script(os.path.join(self.tmp.name, "shims", "python3"), f": > '{seen}'\nwhile IFS= read -r line; do printf '%s\\n' \"$line\" >> '{seen}'; done\n"
               f"exec '{sys.executable}' \"$@\"\n")
        self.assertEqual(self.report(self.run_sh("report", path_dirs=["shims"]))["input"], INPUT)
        with open(seen, encoding="utf-8") as f:
            self.assertEqual(f.read(), "")

    def test_python3_comes_before_python(self):
        self.link("a", "python3")
        # A python that, were it taken, hands the launcher a path where there is no Python.
        script(os.path.join(self.tmp.name, "a", "python"),
               f"exec '{sys.executable}' -c 'import sys; sys.executable = \"/nonexistent/python\"; exec(sys.argv[1])' \"$2\"\n")
        self.assertEqual(self.report(self.run_sh("report", path_dirs=["a"]))["input"], INPUT)

    def test_py_is_run_with_3(self):
        script(os.path.join(self.tmp.name, "w", "py"), f"[ \"$1\" = -3 ] || exit 1\nshift\nexec '{sys.executable}' \"$@\"\n")
        self.assertEqual(self.report(self.run_sh("report", path_dirs=["w"]))["input"], INPUT)

    def test_the_install_manager_with_no_python_installs_none(self):
        # Its py, and the python and python3 it can stand behind, install a Python when none is there, unless told not to.
        for name in ("python3", "python", "py"):
            mark = f"{self.mark}-{name}"
            with self.subTest(name=name):
                script(os.path.join(self.tmp.name, "im-" + name, name), f": > '{mark}-ran'\n"
                       f"[ \"$PYTHON_MANAGER_AUTOMATIC_INSTALL\" = false ] || : > '{mark}'\nexit 1\n")
                r = self.run_sh("load", path_dirs=["im-" + name])
                self.assertTrue(os.path.exists(mark + "-ran"), "the launcher did not try it")
                self.assertFalse(os.path.exists(mark), "a Python would have been installed")
                self.assertEqual(json.loads(r.stdout), OFF_JSON)

    def test_no_python_at_a_sessions_start_one_json_line(self):
        r = self.run_sh("load", path_dirs=["empty"])
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout.decode("utf-8").count("\n"), 1)
        self.assertEqual(json.loads(r.stdout), OFF_JSON)

    def test_no_python_a_plugin_command_says_so_and_exits_3(self):
        for name in ("check-settings", "check-keys"):
            with self.subTest(name=name):
                r = self.run_sh(name, path_dirs=["empty"])
                self.assertEqual((r.returncode, r.stdout, r.stderr.decode("utf-8")), (3, b"", OFF + "\n"))


def windows():
    """(the Windows temporary folder seen from WSL, a Windows Python's path) or None."""
    if not (shutil.which("powershell.exe") and shutil.which("wslpath")):
        return None
    r = subprocess.run(["powershell.exe", "-NoProfile", "-Command",
                        "$env:PYTHON_MANAGER_AUTOMATIC_INSTALL = 'false'; "
                        "[System.IO.Path]::GetTempPath(); & py -3 -c 'import sys; print(sys.executable)'"],
                       capture_output=True, text=True, timeout=120)
    lines = [l.strip() for l in r.stdout.splitlines() if l.strip()]
    if len(lines) < 2:
        return None
    temp = subprocess.run(["wslpath", "-u", lines[0]], capture_output=True, text=True, timeout=60).stdout.strip()
    return (temp, lines[1]) if temp else None


WINDOWS = windows()
SYSTEM32 = r"C:\Windows\System32"
# fsutil's output for an App Installer redirector and for a packaged Python's alias, cut to the lines
# that name the package, as fsutil printed them for this machine's aliases.
FSUTIL_REDIRECTOR = """Reparse Tag Value : 0x8000001b
Reparse Data:
0000:  03 00 00 00 4d 00 69 00  63 00 72 00 6f 00 73 00  ....M.i.c.r.o.s.
0010:  6f 00 66 00 74 00 2e 00  44 00 65 00 73 00 6b 00  o.f.t...D.e.s.k.
0020:  74 00 6f 00 70 00 41 00  70 00 70 00 49 00 6e 00  t.o.p.A.p.p.I.n.
0030:  73 00 74 00 61 00 6c 00  6c 00 65 00 72 00 5f 00  s.t.a.l.l.e.r._.
"""
FSUTIL_PACKAGED = """Reparse Tag Value : 0x8000001b
Reparse Data:
0000:  03 00 00 00 50 00 79 00  74 00 68 00 6f 00 6e 00  ....P.y.t.h.o.n.
0010:  53 00 6f 00 66 00 74 00  77 00 61 00 72 00 65 00  S.o.f.t.w.a.r.e.
"""


@unittest.skipUnless(WINDOWS, "needs powershell.exe, wslpath and a Windows Python (WSL on Windows)")
class PowerShell(unittest.TestCase):
    """run.ps1, under Windows PowerShell 5.1, its PATH set for each case by a small wrapper script."""

    def setUp(self):
        self.temp, self.python = WINDOWS
        self.tmp = tempfile.TemporaryDirectory(dir=self.temp)
        self.root = plugin(self.tmp.name)
        self.mark = os.path.join(self.tmp.name, "started")

    def tearDown(self):
        self.tmp.cleanup()

    def win(self, path):
        return subprocess.run(["wslpath", "-w", path], capture_output=True, text=True, timeout=60).stdout.strip()

    def bat(self, folder, name, body):
        path = os.path.join(self.tmp.name, folder, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="ascii", newline="\r\n") as f:
            f.write("@echo off\n" + body)
        return os.path.join(self.tmp.name, folder)

    def run_ps(self, *args, path_dirs=(), stdin=INPUT, fsutil=None):
        wrapper = os.path.join(self.tmp.name, "wrapper.ps1")
        lines = [f"$env:PATH = '{';'.join(path_dirs)}'"]
        if fsutil is not None:
            canned = os.path.join(self.tmp.name, "fsutil.txt")
            with open(canned, "w", encoding="utf-8") as f:
                f.write(fsutil)
            lines.append(f"$env:ASSENT_TEST_FSUTIL = '{self.win(canned)}'")
        quoted = " ".join("'" + a.replace("'", "''") + "'" for a in args)
        lines.append(f"& '{self.win(os.path.join(self.root, 'hooks', 'run.ps1'))}' {quoted}")
        lines.append("exit $LASTEXITCODE")
        with open(wrapper, "w", encoding="utf-8-sig") as f:
            f.write("\n".join(lines) + "\n")
        return subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", self.win(wrapper)],
                              input=stdin.encode("utf-8"), capture_output=True, timeout=120)

    def report(self, r):
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(r.stdout.endswith(TAIL), r.stdout)
        return json.loads(r.stdout[:-len(TAIL)].decode("utf-8"))

    def real(self):
        return ntpath.dirname(self.python)

    def test_a_real_python_runs_the_program_with_the_input_passed_through_unchanged(self):
        got = self.report(self.run_ps("report", "x y", path_dirs=[self.real(), SYSTEM32]))
        self.assertEqual(got, {"input": INPUT, "args": ["x y"], "utf8": "1", "nocache": "1"})

    def test_the_programs_exit_code_passes_through(self):
        self.assertEqual(self.run_ps("report", "2", path_dirs=[self.real(), SYSTEM32]).returncode, 2)

    def started_alias(self):
        mark = self.win(self.mark)
        return self.win(self.bat("WindowsApps", "py.bat", f'echo started> "{mark}"\n"{self.python}" %2 %3\n'))

    def test_app_installers_redirector_is_passed_over_without_starting_it(self):
        r = self.run_ps("report", path_dirs=[self.started_alias(), self.real(), SYSTEM32], fsutil=FSUTIL_REDIRECTOR)
        self.assertEqual(self.report(r)["input"], INPUT)
        self.assertFalse(os.path.exists(self.mark))

    def test_a_packaged_pythons_alias_is_tried(self):
        r = self.run_ps("report", path_dirs=[self.started_alias(), self.real(), SYSTEM32], fsutil=FSUTIL_PACKAGED)
        self.assertEqual(self.report(r)["input"], INPUT)
        self.assertTrue(os.path.exists(self.mark))

    def test_a_python_too_old_or_a_broken_shim_is_passed_over(self):
        # Too old: a real Python that reports itself as 3.7, from a path where there is no Python.
        old = (f'"{self.python}" -c "import sys; sys.version_info = (3, 7, 0); sys.executable = '
               f"'C:/nonexistent/py37.exe'; exec(sys.argv[1])\" %3\n")
        for name, body in (("too old", old), ("a broken shim", "echo pyenv: py: command not found 1>&2\nexit /b 127\n")):
            with self.subTest(name):
                folder = self.win(self.bat(name.replace(" ", "-"), "py.bat", body))
                self.assertEqual(self.report(self.run_ps("report", path_dirs=[folder, self.real(), SYSTEM32]))["input"], INPUT)

    def test_a_shim_gets_no_input(self):
        seen = os.path.join(self.tmp.name, "seen")
        shim = self.win(self.bat("shims", "py.bat", f'findstr "^" > "{self.win(seen)}"\n"{self.python}" %2 %3\n'))
        self.assertEqual(self.report(self.run_ps("report", path_dirs=[shim, SYSTEM32]))["input"], INPUT)
        with open(seen, encoding="utf-8", errors="replace") as f:
            self.assertEqual(f.read(), "")

    def test_py_is_run_with_3(self):
        py = self.win(self.bat("w", "py.bat", f'if not "%1"=="-3" exit /b 1\n"{self.python}" %2 %3\n'))
        self.assertEqual(self.report(self.run_ps("report", path_dirs=[py, SYSTEM32]))["input"], INPUT)

    def test_a_python_under_a_folder_with_a_space(self):
        spaced = self.win(self.bat("Program Files x", "python.bat", f'"{self.python}" %*\n'))
        self.assertEqual(self.report(self.run_ps("report", path_dirs=[spaced, SYSTEM32]))["input"], INPUT)

    def test_a_packaged_pythons_alias_alone_is_used(self):
        alias = self.win(self.bat("WindowsApps", "py.bat", f'"{self.python}" %2 %3\n'))
        r = self.run_ps("report", path_dirs=[alias, SYSTEM32], fsutil=FSUTIL_PACKAGED)
        self.assertEqual(self.report(r)["input"], INPUT)

    def test_a_python_under_a_folder_with_letters_beyond_ascii(self):
        # Windows' Python writes its path in the ANSI code page, PowerShell reads it in the OEM one: a
        # path read as text would name no file, and the hook would run nothing (#17's build review).
        venv = os.path.join(self.temp, "rp17-launcher-josé")
        if not os.path.exists(os.path.join(venv, "Scripts", "python.exe")):
            subprocess.run(["powershell.exe", "-NoProfile", "-Command", f"& py -3 -m venv --without-pip '{self.win(venv)}'"],
                           capture_output=True, timeout=300, check=True)
        r = self.run_ps("report", path_dirs=[self.win(os.path.join(venv, "Scripts")), SYSTEM32])
        self.assertEqual(self.report(r)["input"], INPUT)

    def test_the_install_manager_with_no_python_installs_none(self):
        for name in ("py", "python", "python3"):
            mark = f"{self.mark}-{name}"
            body = (f'echo ran> "{self.win(mark)}-ran"\n'
                    f'if not "%PYTHON_MANAGER_AUTOMATIC_INSTALL%"=="false" echo installed> "{self.win(mark)}"\nexit /b 1\n')
            with self.subTest(name=name):
                r = self.run_ps("load", path_dirs=[self.win(self.bat("im-" + name, name + ".bat", body)), SYSTEM32])
                self.assertTrue(os.path.exists(mark + "-ran"), "the launcher did not try it")
                self.assertFalse(os.path.exists(mark), "a Python would have been installed")
                self.assertEqual(json.loads(r.stdout), OFF_JSON)

    def test_no_python_at_a_sessions_start_one_json_line(self):
        r = self.run_ps("load", path_dirs=[SYSTEM32])
        self.assertEqual(r.returncode, 0)
        self.assertEqual(json.loads(r.stdout), OFF_JSON)

    def test_no_python_a_plugin_command_says_so_and_exits_3(self):
        r = self.run_ps("check-settings", path_dirs=[SYSTEM32])
        self.assertEqual((r.returncode, r.stderr.decode("utf-8").strip()), (3, OFF))


class Shipped(unittest.TestCase):
    """The launchers keep LF endings in a Windows checkout, and run.sh is POSIX sh."""

    def test_the_launchers_and_the_copy_keep_lf_endings(self):
        for path in ("plugin/hooks/run.sh", "plugin/hooks/run.ps1", "plugin/scripts/assent-copy"):
            r = subprocess.run(["git", "-C", ROOT, "check-attr", "eol", "--", path], capture_output=True, text=True,
                               timeout=60)
            self.assertTrue(r.stdout.strip().endswith("eol: lf"), r.stdout)

    def test_the_entry_points_are_executable_and_keep_lf_endings(self):
        for name in ("check-settings", "check-keys"):
            path = f"plugin/scripts/{name}"
            mode = subprocess.run(["git", "-C", ROOT, "ls-files", "-s", path], capture_output=True, text=True,
                                  timeout=60).stdout.split(" ")[0]
            self.assertEqual(mode, "100755", f"{path} is not executable in git")
            for p in (path, f"plugin/lib/{name}.py"):
                r = subprocess.run(["git", "-C", ROOT, "check-attr", "eol", "--", p], capture_output=True, text=True,
                                   timeout=60)
                self.assertTrue(r.stdout.strip().endswith("eol: lf"), r.stdout)

    @unittest.skipIf(os.name == "nt", "a script is not run by its path alone on Windows")
    def test_each_script_runs_by_its_path_with_a_space_in_it(self):
        # As setup runs them in Claude Code (#107); outside a git project each says so, once it has started.
        with tempfile.TemporaryDirectory() as tmp:
            plugin = os.path.join(tmp, "the plugin")
            shutil.copytree(os.path.join(ROOT, "plugin"), plugin)
            env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
            for name in sorted(os.listdir(os.path.join(plugin, "scripts"))):
                args = ["core/LOOP.md", "x"] if name == "assent-copy" else []
                r = subprocess.run([os.path.join(plugin, "scripts", name), *args], cwd=tmp, capture_output=True, text=True,
                                   timeout=60, env=dict(env, PYTHONDONTWRITEBYTECODE="1"))
                self.assertIn("no git project here", r.stderr, name)

    def test_run_sh_parses_as_posix_sh(self):
        dash = shutil.which("dash")
        if not dash:
            self.skipTest("no dash here")
        r = subprocess.run([dash, "-n", os.path.join(HOOKS, "run.sh")], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
