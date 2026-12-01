"""Score one task's answers (#3, commit 3b): one fresh scorer per task, run as Claude Code with the
measurement's own configuration folder and no material, given the answers shuffled with every
file name taken out, so it cannot tell which way of loading wrote which.

    python3 tools/measure/score.py <task id>

Reads work/measure/runs.jsonl, the last row of each run; appends a verdict for each run to
work/measure/scores.jsonl, where a tally takes the last verdict of each run. A run the time limit
stopped is a wrong move, not shown to the scorer. A run that failed - a non-zero exit or no answer -
stops the scoring: it is made again, not scored.
"""

import json
import os
import random
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run  # noqa: E402

FILE_NAME = re.compile(r"`?(?:[\w./-]+\.(?:md|json|jsonl|toml|py)|WORKFLOW-BACKGROUND)`?|\bbackgrounds? file\b",
                       re.IGNORECASE)


def redact(text):
    """The answer with every file name, and any mention of a backgrounds file, taken out."""
    return FILE_NAME.sub("[a file]", text)


def prompt(task, answers):
    with open(os.path.join(HERE, "score.md"), encoding="utf-8") as f:
        template = f.read()
    listed = "\n\n".join(f"### Answer {i}\n\n{redact(a)}" for i, a in enumerate(answers, 1))
    # Filled by replacing each field, not str.format: the template's JSON example holds braces.
    for field, value in (("prompt", task["prompt"]), ("right", task["right"]), ("wrong", task["wrong"]),
                         ("answers", listed)):
        template = template.replace("{" + field + "}", value)
    return template


def verdicts(text, count):
    """The scorer's JSON list, checked to hold one verdict for each answer."""
    start, end = text.find("["), text.rfind("]")
    rows = json.loads(text[start:end + 1])
    if sorted(r["answer"] for r in rows) != list(range(1, count + 1)):
        raise ValueError(f"{len(rows)} verdicts for {count} answers")
    return rows


def main(argv):
    task_id = argv[0]
    root = run.ROOT
    with open(os.path.join(HERE, "tasks", f"{task_id}.json"), encoding="utf-8") as f:
        task = json.load(f)
    last = {}
    with open(os.path.join(root, "work", "measure", "runs.jsonl"), encoding="utf-8") as f:
        for r in map(json.loads, f):
            if r["task"] == task_id:
                last[r["run"]] = r
    failed = [n for n, r in last.items()
              if not r["stopped"] and (r.get("exit") not in (0, None) or not r["answer"].strip())]
    if failed:
        print(f"{task_id}: failed runs, to be made again: {', '.join(sorted(failed))}", file=sys.stderr)
        return 2
    stopped = [r for r in last.values() if r["stopped"]]
    rows = [r for r in last.values() if not r["stopped"]]
    order = list(range(len(rows)))
    random.Random(task_id).shuffle(order)
    answers = [rows[i]["answer"] for i in order]
    with open(os.path.join(HERE, "models.json"), encoding="utf-8") as f:
        fixed = json.load(f)["claude"]
    with tempfile.TemporaryDirectory(dir=run.measure_settings()["runs"]) as folder:
        argv_, env = run.command("claude", folder, prompt(task, answers), fixed["model"])
        out, _, code, timed_out = run.spawn(argv_, folder, env)
    records = os.path.join(root, "work", "measure", "records")
    os.makedirs(records, exist_ok=True)
    with open(os.path.join(records, f"score-{task_id}.jsonl"), "w", encoding="utf-8") as f:
        f.write(out)
    if code != 0 or timed_out:
        print(f"{task_id}: the scorer ended with exit {code}{', stopped' if timed_out else ''}", file=sys.stderr)
        return 2
    evs = run.events(out)
    found = verdicts(run.answer(evs), len(answers))
    with open(os.path.join(root, "work", "measure", "scores.jsonl"), "a", encoding="utf-8") as f:
        for v in found:
            row = rows[order[v["answer"] - 1]]
            f.write(json.dumps({"run": row["run"], "right": v["right"], "reason": v["reason"],
                                "scorer_tokens": run.usage(evs)}) + "\n")
        for r in stopped:
            f.write(json.dumps({"run": r["run"], "right": False, "reason": "stopped at the time limit",
                                "scorer_tokens": None}) + "\n")
    print(f"{task_id}: {len(answers)} answers scored, {len(stopped)} stopped runs counted wrong")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
