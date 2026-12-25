"""24f: the adapters and the new local workflow's template (#24, parts 5 and 7).

The key check over the adapters: each key of the core an adapter names is defined in the plugin's
copy of the core, an adapter defines none, and each settings value it names is one the key table
gives its adapter. The template, a project's first local workflow, passes the project key check
against the copy and keeps the core's version, steps and settings."""

import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
PLUGIN = os.path.join(ROOT, "plugin")
sys.path.insert(0, os.path.join(PLUGIN, "lib"))
import keycheck  # noqa: E402
import settings  # noqa: E402

ADAPTERS = os.path.join(PLUGIN, "adapters")
SETTING = re.compile(r"`(adapters\.[a-z]+(?:\.[a-z]+)*)`")


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def adapters():
    """{(kind, name): text} of each adapter the plugin carries."""
    out = {}
    for file in sorted(os.listdir(ADAPTERS)):
        kind, _, name = file[:-len(".md")].partition("-")
        out[(kind, name)] = read(os.path.join(ADAPTERS, file))
    return out


CORE = read(os.path.join(PLUGIN, "core", "WORKFLOW.md"))
CORE_KEYS = {d.key for d in keycheck.definitions("core/WORKFLOW.md", CORE)}
RETIRED = set(re.findall(r"\*\*([a-z0-9.]+):\*\* Retired", CORE))
TEMPLATE = read(os.path.join(PLUGIN, "templates", "WORKFLOW.md"))


class Adapters(unittest.TestCase):
    def test_the_plugin_carries_each_adapter_the_key_table_names_and_no_other(self):
        self.assertEqual(sorted(adapters()), sorted(settings.ADAPTER_KEYS))

    def test_each_core_key_an_adapter_names_is_defined_in_the_core(self):
        for (kind, name), text in adapters().items():
            refs = keycheck.references(f"{kind}-{name}.md", text)
            self.assertTrue(refs, f"{kind}-{name} names no key of the core")
            self.assertEqual([r.key for r in refs if r.target is not None], [], f"{kind}-{name}: a link, not a key")
            self.assertEqual(sorted({r.key for r in refs} - CORE_KEYS), [], f"{kind}-{name}")

    def test_an_adapter_defines_no_key(self):
        for (kind, name), text in adapters().items():
            self.assertEqual(keycheck.definitions(f"{kind}-{name}.md", text), [], f"{kind}-{name}")

    def test_each_settings_value_an_adapter_names_is_its_own_in_the_key_table(self):
        for (kind, name), text in adapters().items():
            own = {f"adapters.{kind}.{k}" for k in settings.ADAPTER_KEYS[(kind, name)]}
            self.assertEqual(sorted(set(SETTING.findall(text)) - own), [], f"{kind}-{name}")
            for need in settings.ADAPTER_NEEDS.get((kind, name), ()):
                self.assertIn(f"`adapters.{kind}.{need}`", text, f"{kind}-{name} does not name a value it needs")


class Template(unittest.TestCase):
    def test_it_names_the_cores_version(self):
        version = re.match(r"<!-- reverse-ponytail core (\S+) -->", CORE).group(1)
        self.assertIn(f"\nCore: {version}, ", TEMPLATE)

    def test_it_holds_the_cores_steps_in_order(self):
        # The core's headings carry a name before the title (#98); a project's own file does not.
        steps = re.findall(r"^## (\w+\. )loop\.[a-z]+ - (.+)$", CORE, re.M)
        self.assertEqual(len(steps), 10)
        self.assertEqual(re.findall(r"^## (.+)$", TEMPLATE, re.M), ["Settings"] + [n + title for n, title in steps])

    def test_it_names_each_setting_and_adapter_of_the_core(self):
        named = {r.key for r in keycheck.references(".reverse-ponytail/WORKFLOW.md", TEMPLATE)}
        wanted = {k for k in CORE_KEYS - RETIRED if k.startswith(("setting.", "adapter."))} | {"rule.plandoc"}
        self.assertEqual(sorted(wanted - named), [])

    def test_a_project_holding_it_and_the_copy_passes_the_key_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
            subprocess.run(["git", "init", "-q", tmp], check=True, timeout=60, env=env)
            os.makedirs(os.path.join(tmp, ".reverse-ponytail", "core", "adapters"))
            for name in ("WORKFLOW.md", "WORKFLOW-BACKGROUND.md", "CHANGES.md"):
                shutil.copy(os.path.join(PLUGIN, "core", name), os.path.join(tmp, ".reverse-ponytail", "core"))
            for file in os.listdir(ADAPTERS):
                shutil.copy(os.path.join(ADAPTERS, file), os.path.join(tmp, ".reverse-ponytail", "core", "adapters"))
            shutil.copy(os.path.join(PLUGIN, "templates", "WORKFLOW.md"), os.path.join(tmp, ".reverse-ponytail"))
            r = subprocess.run(["sh", os.path.join(PLUGIN, "bin", "check-keys")], cwd=tmp,
                               capture_output=True, text=True, timeout=60, env=env)
            self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)


if __name__ == "__main__":
    unittest.main()
