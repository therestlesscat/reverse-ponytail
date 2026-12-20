"""The core names no other project and no specific program (reverse-ponytail#83).

A project's copy of the core holds the rules, their backgrounds and the changelog. They name neither project the loop
was taken from, nor a specific program or its world, and the backgrounds hold no bare issue number, which a reader
would take for their own project's (issue83.decision.1, issue83.decision.5, issue83.decision.7, issue83.decision.10).
Generic technology, the agents and plan doc tools the plugin runs on, and this repository's own `reverse-ponytail#N`
stay.
"""

import glob
import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
FILES = sorted(glob.glob(os.path.join(ROOT, "plugin", "core", "*.md")) +
               glob.glob(os.path.join(ROOT, "plugin", "adapters", "*.md")))
BACKGROUNDS = os.path.join(ROOT, "plugin", "core", "WORKFLOW-BACKGROUND.md")

# The two projects, by every name they went by, and one project's own review tool.
PROJECTS = re.compile(r"sd-webui-forge-model-manager|model[- ]manager|agent-review(?:\.nvim)?|\blocalpr\b", re.I)
# Specific programs and their world: two with their capitals, as the same words are also plain English.
PROGRAMS = re.compile(r"\bWebUIs?\b|\bForge\b")
PROGRAMS_ANY_CASE = re.compile(r"(?<![\w.-])(?:Gradio|Civitai|ControlNet|LoRAs?|img2img|ESRGAN|VAE|DPM\+\+|AutoV\d*"
                               r"|Hires fix|Neovims?|nvim|noice)(?!\w)", re.I)
# A bare issue number, in code too, with or without the export's backslash; `reverse-ponytail#N` is no bare one.
BARE = re.compile(r"(?<![\w#/&-])\\?#\d+\b")


def hits(path, *patterns):
    found = []
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            for rx in patterns:
                for m in rx.finditer(line):
                    found.append(f"{os.path.relpath(path, ROOT)}:{n}: {m.group(0)}")
    return found


class NoOtherProjects(unittest.TestCase):
    def test_files_are_found(self):
        names = {os.path.basename(p) for p in FILES}
        self.assertTrue({"WORKFLOW.md", "WORKFLOW-BACKGROUND.md", "CHANGES.md"} <= names, names)

    def test_no_project_names(self):
        found = [h for p in FILES for h in hits(p, PROJECTS)]
        self.assertEqual(found, [], "another project named in the core")

    def test_no_specific_programs(self):
        found = [h for p in FILES for h in hits(p, PROGRAMS, PROGRAMS_ANY_CASE)]
        self.assertEqual(found, [], "a specific program named in the core")

    def test_no_bare_issue_numbers_in_the_backgrounds(self):
        self.assertEqual(hits(BACKGROUNDS, BARE), [], "a bare issue number in the backgrounds")


if __name__ == "__main__":
    unittest.main()
