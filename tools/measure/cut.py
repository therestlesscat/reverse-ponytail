"""The measurement's material (#3, commit 3b): model-manager's WORKFLOW.md at its pin, cut into its
rules and its backgrounds, for the three ways of loading the measurement compares.

    A  the file whole
    B  the rules, opening with a note naming the backgrounds file; the backgrounds apart
    C  as B, each rule ending with a pointer to its step's backgrounds
    D  as C, its note also saying when to read a background (#27, issue27.question.1): the sentence
       the core's opening carries
    R  the rules alone, with no backgrounds anywhere: not a layout, but a check that a background task
       needs its background - one answered right in R by both agents cannot tell the layouts apart
    O  as R, with the task's own background entry quoted in its prompt (run.py): not a layout either,
       but a check that the background, once read, leads to the right move

A step's backgrounds are its "### Where these come from" section, from that heading to the next
"## " heading. Everything else is rules: the opening, the loop summary and each step's rules.
"""

import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "retention"))
import split  # noqa: E402

BACKGROUNDS = "WORKFLOW-BACKGROUND.md"
STEP = re.compile(r"^## ((\d+|A)\. .+)$")
WHERE = "### Where these come from"
RULE = re.compile(r"^- \*\*(\d+|A)\.\d+\*\*")
NOTE = (f"The backgrounds - the case each rule was learned from - are in `{BACKGROUNDS}`, under the same "
        "step headings. Read a step's backgrounds when a rule's edge is unclear.")
# Way D's sentence, as the core's opening has it since 0.3.0 (#27).
WHEN = ("Before acting on a case a rule's words leave open, or asking the owner about one, read that rule's "
        "background: its cases show where the rule's edge is.")


def cut(text):
    """(rules, backgrounds): the rules' lines, and each step's backgrounds under its step heading.
    Every line of `text` lands in exactly one of the two, in order."""
    rules, backgrounds = [], []
    step, inside = None, False
    for line in text.split("\n"):
        m = STEP.match(line)
        if m:
            step, inside = line, False
        elif line.startswith("## "):
            step, inside = None, False
        if line == WHERE:
            inside = True
            backgrounds.append(step)
        if inside:
            backgrounds.append(line)
        else:
            rules.append(line)
    return "\n".join(rules), "\n".join(backgrounds)


def rejoin(rules, backgrounds):
    """The source again, from cut()'s two halves: each step's backgrounds go back at the end of its
    step, before the next "## " heading. A check that cut() drops and moves no line."""
    sections, step = {}, None
    for line in backgrounds.split("\n"):
        if STEP.match(line) and line not in sections:
            step = line
            sections[step] = []
        else:
            sections[step].append(line)
    out, step = [], None
    for line in rules.split("\n"):
        if line.startswith("## ") and step in sections:
            out += sections.pop(step)
        if line.startswith("## "):
            step = line if STEP.match(line) else None
        out.append(line)
    if step in sections:
        out += sections.pop(step)
    return "\n".join(out)


def anchor(heading):
    """GitHub's anchor of a heading: lower case, punctuation dropped, spaces to hyphens."""
    return re.sub(r"[^a-z0-9 -]", "", heading.lower()).replace(" ", "-")


def with_note(rules, note=NOTE):
    """The rules with the note after the title, as ways B to D open."""
    title, rest = rules.split("\n", 1)
    return f"{title}\n\n{note}\n{rest}"


def with_pointers(rules):
    """Way C: each rule line ends with a pointer sentence to its step's backgrounds."""
    out, step = [], None
    for line in rules.split("\n"):
        m = STEP.match(line)
        if m:
            step = m.group(1)
        if RULE.match(line) and step:
            line += f" Background: [{step}]({BACKGROUNDS}#{anchor(step)})."
        out.append(line)
    return "\n".join(out)


def material(text):
    """{way: {file name: text}} for the three ways."""
    rules, backgrounds = cut(text)
    return {
        "A": {"WORKFLOW.md": text},
        "B": {"WORKFLOW.md": with_note(rules), BACKGROUNDS: backgrounds},
        "C": {"WORKFLOW.md": with_pointers(with_note(rules)), BACKGROUNDS: backgrounds},
        "D": {"WORKFLOW.md": with_pointers(with_note(rules, NOTE + " " + WHEN)), BACKGROUNDS: backgrounds},
        "R": {"WORKFLOW.md": rules},
        "O": {"WORKFLOW.md": rules},
    }


def entry_text(backgrounds, entry):
    """The whole background bullet that holds `entry`: from its "- " line to the line before the next
    bullet, heading, "*Backs" line or blank line."""
    lines = backgrounds.split("\n")
    i = next(k for k, line in enumerate(lines) if entry in line)
    start = i
    while start > 0 and not lines[start].startswith("- "):
        start -= 1
    end = i + 1
    while end < len(lines) and lines[end].strip() and not lines[end].startswith(("- ", "#", "*Backs")):
        end += 1
    return "\n".join(lines[start:end])


def main(out):
    """Write the material of each way under `out`/<way>/, read at the source's pin."""
    import json
    root = os.path.dirname(os.path.dirname(HERE))
    with open(os.path.join(root, split.SETTINGS), encoding="utf-8") as f:
        clone = json.load(f)["sources"]["model-manager"]
    src = split.SOURCES["model-manager"]
    for way, files in material(split.read_source(clone, src["pin"], src["file"])).items():
        os.makedirs(os.path.join(out, way), exist_ok=True)
        for name, body in files.items():
            with open(os.path.join(out, way, name), "w", encoding="utf-8") as f:
                f.write(body)
        print(way, {name: len(body.encode("utf-8")) for name, body in files.items()})
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else os.path.join("work", "measure", "material")))
