"""24a: the plugin installed from this repository into a fresh Claude Code configuration folder and a
fresh Codex home holds plugin/ only (#24, part 1). Run without a model; skipped where an agent's
command is not on PATH."""

import json
import os
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
NAME = "assent"


def env(**extra):
    """The environment without git's hook variables or either agent's own, plus the given ones."""
    out = {k: v for k, v in os.environ.items()
           if not k.startswith(("GIT_", "CLAUDE", "CODEX", "ANTHROPIC", "OPENAI", "PLUGIN_"))}
    out.update(extra, DISABLE_AUTOUPDATER="1")
    return out


def run(args, **extra):
    r = subprocess.run(args, capture_output=True, text=True, timeout=120, env=env(**extra), stdin=subprocess.DEVNULL)
    if r.returncode:
        raise AssertionError(f"{' '.join(args)}: exit {r.returncode}\n{r.stdout}\n{r.stderr}")
    return r.stdout


def plugin_files():
    """The plugin's tracked files, relative to plugin/: an untracked file, such as a bytecode cache,
    installed from this folder fails the check."""
    out = subprocess.run(["git", "-C", ROOT, "ls-files", "-z", "plugin"], capture_output=True, text=True,
                         timeout=60, env=env(), check=True).stdout
    return {p[len("plugin/"):] for p in out.split("\0") if p}


def installed(cache):
    """The files of the one installed copy of the plugin, relative to it: both agents install it at
    <cache>/<marketplace>/<plugin>/<version>/."""
    top = os.path.join(cache, NAME, NAME)
    roots = [os.path.join(top, v) for v in os.listdir(top)] if os.path.isdir(top) else []
    if len(roots) != 1:
        raise AssertionError(f"{len(roots)} installed copies under {top}: {roots}")
    out = set()
    for here, _, names in os.walk(roots[0]):
        out |= {os.path.relpath(os.path.join(here, n), roots[0]).replace(os.sep, "/") for n in names}
    return out


class Install(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.home = os.path.realpath(self.dir.name)

    def tearDown(self):
        self.dir.cleanup()

    def assertOnlyThePlugin(self, got):
        self.assertTrue(got, "nothing installed")
        self.assertFalse({p for p in got if p.split("/")[0] in ("tools", "drafts", "docs", "work")}, sorted(got))
        self.assertEqual(got - plugin_files(), set(), "installed files that plugin/ does not hold")
        self.assertIn("core/WORKFLOW.md", got)
        self.assertIn("LICENSE", got)

    def test_an_install_of_the_former_name_finds_the_plugin(self):  # #102: Claude Code reads the map
        with open(os.path.join(ROOT, ".claude-plugin", "marketplace.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f).get("renames"), {"reverse-ponytail": NAME})

    @unittest.skipUnless(shutil.which("claude"), "claude is not on PATH")
    def test_claude_code(self):
        config = os.path.join(self.home, "claude")
        run(["claude", "plugin", "marketplace", "add", ROOT], CLAUDE_CONFIG_DIR=config)
        run(["claude", "plugin", "install", f"{NAME}@{NAME}"], CLAUDE_CONFIG_DIR=config)
        self.assertOnlyThePlugin(installed(os.path.join(config, "plugins", "cache")))

    @unittest.skipUnless(shutil.which("codex"), "codex is not on PATH")
    def test_codex(self):
        home = os.path.join(self.home, "codex")
        os.makedirs(home)
        run(["codex", "plugin", "marketplace", "add", ROOT], CODEX_HOME=home)
        run(["codex", "plugin", "add", f"{NAME}@{NAME}"], CODEX_HOME=home)
        self.assertOnlyThePlugin(installed(os.path.join(home, "plugins", "cache")))


if __name__ == "__main__":
    unittest.main()
