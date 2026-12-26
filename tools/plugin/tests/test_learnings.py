"""5c: the learnings skill (#5, part 4), read against the plugin it ships in: only the owner starts it, it
names the core's keys and repeats none of its steps, and the repository it files proposals in is the one
the plugin's manifest names (issue5.question.1)."""

import json
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
PLUGIN = os.path.join(ROOT, "plugin")
LEARNINGS = os.path.join(PLUGIN, "skills", "learnings")
sys.path.insert(0, os.path.join(PLUGIN, "lib"))
import keycheck  # noqa: E402


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


SKILL = read(os.path.join(LEARNINGS, "SKILL.md"))
CORE = read(os.path.join(PLUGIN, "core", "WORKFLOW.md"))
CORE_KEYS = {d.key for d in keycheck.definitions("core/WORKFLOW.md", CORE)}
MANIFEST = json.loads(read(os.path.join(PLUGIN, ".claude-plugin", "plugin.json")))


def front(text):
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    return dict(line.split(": ", 1) for line in m.group(1).splitlines()) if m else {}


class Skill(unittest.TestCase):
    def test_only_the_owner_starts_it_in_either_agent(self):
        meta = front(SKILL)
        self.assertEqual(meta.get("name"), "learnings")
        self.assertEqual(meta.get("disable-model-invocation"), "true")
        self.assertTrue(meta.get("description"))
        self.assertEqual(read(os.path.join(LEARNINGS, "agents", "openai.yaml")),
                         "policy:\n  allow_implicit_invocation: false\n")

    def test_each_core_key_it_names_is_defined_and_it_defines_none(self):
        named = {r.key for r in keycheck.references("SKILL.md", SKILL)}
        self.assertTrue({"rule.learnings", "rule.proposecore"} <= named)
        self.assertEqual(sorted(named - CORE_KEYS), [])
        self.assertEqual(keycheck.definitions("SKILL.md", SKILL), [])

    def test_it_files_proposals_in_the_repository_the_manifest_names(self):
        url = MANIFEST.get("repository")
        self.assertRegex(url or "", r"^https://github\.com/[^/\s]+/[^/\s]+$")
        self.assertIn(url, SKILL)
        self.assertIn(f"--repo {url[len('https://github.com/'):]}", SKILL)

    def test_the_core_itself_says_where_and_by_what_check_a_rule_is_proposed(self):
        # The owner can ask with no skill started, so the rule alone holds the address and the check.
        rule = re.search(r'\*\*rule\.proposecore:\*\* (.*)', CORE).group(1)
        self.assertIn(f"{MANIFEST['repository']} are searched", rule)
        self.assertIn("(#rule.corefit)", rule)
        self.assertIn("rule.corefit", CORE_KEYS)
        self.assertIn('"Proposed for core: assent#N."', rule)
        # What goes public is seen first, mid-task too.
        self.assertIn("quoted whole with the local rule's text, and posted only once the owner says yes", rule)

    def test_nothing_is_proposed_for_the_core_unless_the_owner_asks(self):
        # Until core 0.28.4.169 a learnings round drafted the issue unasked, and one yes wrote the lessons and posted it.
        def rule(key):
            return re.search(rf'\*\*{re.escape(key)}:\*\* (.*)', CORE).group(1)
        self.assertIn("is proposed for the core only when the owner asks for that: the agent does not offer it", rule("rule.proposecore"))
        self.assertIn("written on the same yes, where it is not there yet, and ends", rule("rule.proposecore"))
        self.assertIn("is proposed for the core only when the owner asks", rule("rule.learnings"))
        self.assertIn("A lesson of the loop is not such a finding", rule("rule.ownfinding"))
        self.assertIn("is proposed for the core only when the owner asks for that, as `rule.proposecore` says: do not offer it", SKILL)
        self.assertNotIn("core", front(SKILL)["description"].replace("the core's rule.learnings", ""))
        readme = read(os.path.join(ROOT, "README.md"))
        self.assertIn("You can separately ask at any time to propose a shared core rule", readme)
        for text in (CORE, SKILL, readme):
            self.assertNotIn("also proposed for the core", text)

    def test_it_follows_the_local_rules_that_change_the_core_rule(self):
        # A local rule may change rule.learnings, as this repository's localrule.11.noremoval does (#5's build review).
        self.assertIn("as any rule of the local workflow that changes it says", SKILL)
        self.assertNotIn("nothing else", SKILL)

    def test_it_repeats_none_of_the_rules_steps(self):
        rule = re.search(r'\*\*rule\.learnings:\*\* (.*)', CORE).group(1)
        sentences = [s for s in re.split(r"(?<=[.;]) ", rule) if len(s) > 40]
        self.assertTrue(sentences)
        for s in sentences:
            self.assertNotIn(s, SKILL)

    def test_the_core_names_the_skill_and_setup_and_the_readme_name_how_to_start_it(self):
        self.assertIn("The plugin's learnings skill runs these steps, in both agents.", CORE)
        for path in (os.path.join(PLUGIN, "skills", "setup", "SKILL.md"), os.path.join(ROOT, "README.md")):
            text = read(path)
            self.assertIn("`/assent:learnings`", text, path)
            self.assertIn("`$assent:learnings`", text, path)


if __name__ == "__main__":
    unittest.main()
