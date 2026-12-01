"""Score the answers to one task, or to several (#3, commits 3b and 3c): a fresh scorer, run as Claude
Code with the measurement's own configuration folder and no material, given each task's answers
shuffled with every file name taken out, so it cannot tell which way of loading wrote which.

    python3 tools/measure/score.py <task id> [<task id>...] [--way <way>[,<way>...]]

Several task ids are judged by one scorer, each task on its own; --way scores only those ways' runs.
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


def prompt_many(blocks):
    """One scorer's prompt for several tasks: score.md's opening, each task's part under `# Task <id>`,
    then how to score, with each verdict naming its task. `blocks` is [(task, answers)]."""
    with open(os.path.join(HERE, "score.md"), encoding="utf-8") as f:
        template = f.read()
    opening, rest = template.split("## The task", 1)
    body, rules = ("## The task" + rest).split("## How to score", 1)
    rules = rules.split("Reply with JSON", 1)[0]
    parts = [opening.replace("answers to one task", f"answers to {len(blocks)} tasks, each scored on its own").strip()]
    for task, answers in blocks:
        listed = "\n\n".join(f"### Answer {i}\n\n{redact(a)}" for i, a in enumerate(answers, 1))
        part = body
        for field, value in (("prompt", task["prompt"]), ("right", task["right"]), ("wrong", task["wrong"]),
                             ("answers", listed)):
            part = part.replace("{" + field + "}", value)
        parts.append(f"# Task {task['id']}\n\n{part.strip()}")
    parts.append("## How to score" + rules.rstrip())
    parts.append('Reply with JSON only, one object per answer of every task:\n\n'
                 '[{"task": "<task id>", "answer": 1, "right": true, "reason": "one sentence"}, ...]')
    return "\n\n".join(parts) + "\n"


def verdicts_many(text, counts):
    """{task id: its verdicts}, checked to hold one verdict for each answer of each task."""
    start, end = text.find("["), text.rfind("]")
    rows = json.loads(text[start:end + 1])
    out = {i: [r for r in rows if r.get("task") == i] for i in counts}
    for i, count in counts.items():
        if sorted(r["answer"] for r in out[i]) != list(range(1, count + 1)):
            raise ValueError(f"{i}: {len(out[i])} verdicts for {count} answers")
    return out


def verdicts(text, count):
    """The scorer's JSON list, checked to hold one verdict for each answer."""
    start, end = text.find("["), text.rfind("]")
    rows = json.loads(text[start:end + 1])
    if sorted(r["answer"] for r in rows) != list(range(1, count + 1)):
        raise ValueError(f"{len(rows)} verdicts for {count} answers")
    return rows


def main(argv):
    ways = None
    if "--way" in argv:
        k = argv.index("--way")
        ways, argv = set(argv[k + 1].split(",")), argv[:k] + argv[k + 2:]
    ids, root = argv, run.ROOT
    tasks, last = {}, {i: {} for i in ids}
    for task_id in ids:
        with open(os.path.join(HERE, "tasks", f"{task_id}.json"), encoding="utf-8") as f:
            tasks[task_id] = json.load(f)
    with open(os.path.join(root, "work", "measure", "runs.jsonl"), encoding="utf-8") as f:
        for r in map(json.loads, f):
            if r["task"] in last and (ways is None or r["way"] in ways):
                last[r["task"]][r["run"]] = r
    failed = [n for rows in last.values() for n, r in rows.items()
              if not r["stopped"] and (r.get("exit") not in (0, None) or not r["answer"].strip())]
    if failed:
        print(f"{', '.join(ids)}: failed runs, to be made again: {', '.join(sorted(failed))}", file=sys.stderr)
        return 2
    stopped = [r for rows in last.values() for r in rows.values() if r["stopped"]]
    shown = {}
    for task_id in ids:
        rows = [r for r in last[task_id].values() if not r["stopped"]]
        order = list(range(len(rows)))
        random.Random(task_id).shuffle(order)
        shown[task_id] = [rows[k] for k in order]
    if len(ids) == 1:
        text = prompt(tasks[ids[0]], [r["answer"] for r in shown[ids[0]]])
    else:
        text = prompt_many([(tasks[i], [r["answer"] for r in shown[i]]) for i in ids])
    with open(os.path.join(HERE, "models.json"), encoding="utf-8") as f:
        fixed = json.load(f)["claude"]
    with tempfile.TemporaryDirectory(dir=run.measure_settings()["runs"]) as folder:
        argv_, env = run.command("claude", folder, text, fixed["model"])
        out, _, code, timed_out = run.spawn(argv_, folder, env)
    records = os.path.join(root, "work", "measure", "records")
    os.makedirs(records, exist_ok=True)
    with open(os.path.join(records, f"score-{'+'.join(ids)}.jsonl"), "w", encoding="utf-8") as f:
        f.write(out)
    if code != 0 or timed_out:
        print(f"{', '.join(ids)}: the scorer ended with exit {code}{', stopped' if timed_out else ''}", file=sys.stderr)
        return 2
    evs = run.events(out)
    said = run.answer(evs)
    if len(ids) == 1:
        found = {ids[0]: verdicts(said, len(shown[ids[0]]))}
    else:
        found = verdicts_many(said, {i: len(shown[i]) for i in ids})
    with open(os.path.join(root, "work", "measure", "scores.jsonl"), "a", encoding="utf-8") as f:
        for task_id, vs in found.items():
            for v in vs:
                row = shown[task_id][v["answer"] - 1]
                f.write(json.dumps({"run": row["run"], "right": v["right"], "reason": v["reason"],
                                    "scorer_tokens": run.usage(evs)}) + "\n")
        for r in stopped:
            f.write(json.dumps({"run": r["run"], "right": False, "reason": "stopped at the time limit",
                                "scorer_tokens": None}) + "\n")
    print(f"{', '.join(ids)}: {sum(len(v) for v in shown.values())} answers scored, "
          f"{len(stopped)} stopped runs counted wrong")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
