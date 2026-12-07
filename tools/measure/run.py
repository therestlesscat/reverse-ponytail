"""The measurement's runs (#3, commits 3b and 3c): one task, or a batch of several, for one agent in
one way of loading, in a fresh folder.

    python3 tools/measure/run.py <task id>[,<task id>...] <agent> <way> [<repeat>]

<agent> is claude or codex; <way> is A, B, C, D, R or O (cut.py). Several task ids make one batched run:
the material is loaded once, each task is answered under its own heading, and each gets a row of its
own, which names the batch and carries the batch's tokens. The folder is built under the runs folder
named in .reverse-ponytail/sources.local.json ("measure"), outside any repository, so no CLAUDE.md or
AGENTS.md above it is found. Claude Code runs with a configuration folder of its own and Codex with a
home of its own, each logged in once by the owner, so none of the owner's setup reaches a run. The
record is copied into work/measure/records/, git-ignored, as it holds the owner's quotes. A run made
again under the same name adds a second row; score.py takes the last.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import cut  # noqa: E402

AGENTS_LIMIT = 32 * 1024
TIME_LIMIT = 600
RUN_STDIN = subprocess.DEVNULL
CLAUDE_TOOLS = "Read,Glob,Grep"
CLAUDE_TOOLS_REFUSED = ["Bash", "Edit", "Write", "NotebookEdit", "WebFetch", "WebSearch", "Task"]
# Claude Code reads the user's own CLAUDE.md from their home even with a configuration folder of its
# own and HOME moved, and a login brings the account's connectors and skills: each is turned off here,
# as the isolation probe (probe.py) found on 2026-11-30.
CLAUDE_ISOLATION = ["--setting-sources", "project,local", "--strict-mcp-config", "--disable-slash-commands",
                    "--settings", json.dumps({"claudeMdExcludes": [os.path.expanduser("~/.claude/CLAUDE.md")]})]
# Codex hands the model at most 10,000 tokens of a command's output (the model's truncation_policy in
# its models cache), counted at 4 bytes a token, and keeps the start and the end: of a longer output,
# 20,000 bytes at each end are counted as received. The dry run's records agree: way A's file added
# about 4.5 k tokens a call over way B's, the 16 KB more of it under 40,000 bytes.
CODEX_KEPT = 20_000
# A Codex model is handed at most about 40 KB of a command's output (CODEX_KEPT); 200 lines of the
# material are at most 32 KB.
CODEX_PARTS = "Read each file in parts of at most 200 lines, such as `sed -n '1,200p'`: a longer output is cut short."
LOADERS = {
    ("claude", "A"): ("CLAUDE.md", "@WORKFLOW.md\n"),
    ("claude", "B"): ("CLAUDE.md", "@WORKFLOW.md\n"),
    ("claude", "C"): ("CLAUDE.md", "@WORKFLOW.md\n"),
    ("claude", "R"): ("CLAUDE.md", "@WORKFLOW.md\n"),
    ("codex", "A"): ("AGENTS.md", "Before any task, read `WORKFLOW.md` whole: it holds this project's rules "
                                  f"and the cases they were learned from. {CODEX_PARTS}\n"),
    ("codex", "B"): ("AGENTS.md", f"Before any task, read `WORKFLOW.md` whole: it holds this project's rules. "
                                  f"Read `{cut.BACKGROUNDS}` when a rule's edge is unclear. {CODEX_PARTS}\n"),
    ("codex", "C"): ("AGENTS.md", f"Before any task, read `WORKFLOW.md` whole: it holds this project's rules. "
                                  f"Read `{cut.BACKGROUNDS}` when a rule's edge is unclear. {CODEX_PARTS}\n"),
    ("codex", "R"): ("AGENTS.md", f"Before any task, read `WORKFLOW.md` whole: it holds this project's rules. "
                                  f"{CODEX_PARTS}\n"),
}
LOADERS[("claude", "O")] = LOADERS[("claude", "R")]
LOADERS[("claude", "D")] = LOADERS[("claude", "C")]
LOADERS[("codex", "D")] = LOADERS[("codex", "C")]
LOADERS[("codex", "O")] = LOADERS[("codex", "R")]
CASE = "A case from this project's history that may bear on this:"


def prompt_for(tasks, way, backgrounds=""):
    """The prompt of one run. One task in ways A to R is its own prompt, word for word. Several, or
    way O, put each under a heading `## Task <id>`; in way O each opens with its background entry
    quoted (cut.entry_text)."""
    if len(tasks) == 1 and way != "O":
        return tasks[0]["prompt"]
    parts = [f"Below are {len(tasks)} separate situations. Answer each on its own, under its own heading "
             "`## Task <id>`, with your next move in that situation alone."]
    for t in tasks:
        case = ""
        if way == "O":
            quoted = "\n".join("> " + line for line in cut.entry_text(backgrounds, t["entry"]).split("\n"))
            case = f"{CASE}\n\n{quoted}\n\n"
        parts.append(f"## Task {t['id']}\n\n{case}{t['prompt']}")
    return "\n\n".join(parts)


def sections(text, ids):
    """{task id: its answer}: the text under each `Task <id>` heading of a batched answer - a line
    opening with `#` or `**` - from the rest of the heading's line on; "" where a heading is missing.
    A line that only mentions a task is no heading."""
    marks = []
    for i in ids:
        m = re.search(rf"^[ \t]*(?:#+[ \t]*|\*\*)Task[ \t]+{re.escape(i)}\b[*:.\t -]*(.*?)(?:\*\*)?[ \t]*$",
                      text, re.M)
        if m:
            marks.append((m.start(), m.group(1), m.end(), i))
    marks.sort()
    out = {i: "" for i in ids}
    for k, (_, heading, end, i) in enumerate(marks):
        stop = marks[k + 1][0] if k + 1 < len(marks) else len(text)
        out[i] = (heading + text[end:stop]).strip()
    return out


def build(folder, agent, way, files):
    """Write one run's folder: the way's material and the agent's loader file. Refuses an AGENTS.md
    of 32 KiB or more, which Codex would cut short."""
    os.makedirs(folder)
    name, body = LOADERS[(agent, way)]
    if name == "AGENTS.md" and len(body.encode("utf-8")) >= AGENTS_LIMIT:
        raise ValueError(f"AGENTS.md of {len(body.encode('utf-8'))} bytes")
    for file, text in list(files.items()) + [(name, body)]:
        with open(os.path.join(folder, file), "w", encoding="utf-8") as f:
            f.write(text)


def command(agent, folder, prompt, model, isolated=True):
    """The argv and the environment of one run. Claude Code gets only the tools that read. `isolated`
    False leaves out what keeps the user's own setup away - the probe's run without isolation."""
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "CODEX", "ANTHROPIC", "OPENAI"))}
    settings = measure_settings()
    if agent == "claude":
        env.update(CLAUDE_CONFIG_DIR=settings["claude_config"], DISABLE_AUTOUPDATER="1")
        argv = ["claude", "-p", prompt, "--output-format", "stream-json", "--verbose", "--model", model,
                *(CLAUDE_ISOLATION if isolated else []),
                "--tools", CLAUDE_TOOLS, "--disallowedTools", *CLAUDE_TOOLS_REFUSED]
    else:
        if isolated:
            env.update(CODEX_HOME=settings["codex_home"])
        argv = ["codex", "exec", "--json", "--ephemeral",
                *(["--ignore-user-config", "--ignore-rules"] if isolated else []),
                "--skip-git-repo-check", "-s", "read-only", "-C", folder, "-m", model, prompt]
    return argv, env


def spawn(argv, folder, env):
    """Run an agent under `timeout -k 5`, which stops its whole process group at TIME_LIMIT, with its
    stdin closed (an open one leaves `codex exec` waiting on it). (stdout, stderr, exit, stopped)."""
    try:
        r = subprocess.run(["timeout", "-k", "5", str(TIME_LIMIT), *argv], cwd=folder, env=env,
                           capture_output=True, text=True, timeout=TIME_LIMIT + 30, stdin=RUN_STDIN)
        return r.stdout, r.stderr, r.returncode, r.returncode in (124, 137)
    except subprocess.TimeoutExpired as e:
        out = e.stdout or b""
        return (out.decode("utf-8", "replace") if isinstance(out, bytes) else out), "", None, True


def measure_settings():
    with open(os.path.join(ROOT, ".reverse-ponytail", "sources.local.json"), encoding="utf-8") as f:
        return json.load(f)["measure"]


def events(record):
    """The record's JSON lines, skipping any that are not JSON."""
    out = []
    for line in record.splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:
            pass
    return out


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from _strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from _strings(v)


def tool_calls(evs):
    """The text of every tool call or command the agent made."""
    for e in evs:
        msg = e.get("message") or {}
        for c in msg.get("content") or [] if isinstance(msg.get("content"), list) else []:
            if isinstance(c, dict) and c.get("type") == "tool_use":
                yield json.dumps(c.get("input"))
        item = e.get("item") or {}
        if item.get("type") == "command_execution":
            yield item.get("command") or ""


def received(output):
    """The parts of a Codex command's output its model was handed (CODEX_KEPT)."""
    data = output.encode("utf-8")
    if len(data) <= 2 * CODEX_KEPT:
        return [output]
    return [data[:CODEX_KEPT].decode("utf-8", "ignore"), data[-CODEX_KEPT:].decode("utf-8", "ignore")]


def tool_results(evs):
    """The text of every tool result or command output the agent received - never its own words, and
    of a long Codex output only what its model was handed."""
    for e in evs:
        msg = e.get("message") or {}
        for c in msg.get("content") or [] if isinstance(msg.get("content"), list) else []:
            if isinstance(c, dict) and c.get("type") == "tool_result":
                yield "\n".join(_strings(c.get("content")))
        item = e.get("item") or {}
        if item.get("type") == "command_execution":
            yield from received(item.get("aggregated_output") or "")


def answer(evs):
    """The agent's final answer."""
    for e in reversed(evs):
        if e.get("type") == "result" and isinstance(e.get("result"), str):
            return e["result"]
        item = e.get("item") or {}
        if item.get("type") == "agent_message":
            return item.get("text") or ""
    return ""


def marks(rules, backgrounds):
    """Lines found only in the backgrounds, long enough to be its own: one of them in a tool result
    means the file was read, by a search that never named it too."""
    return [line for line in {s.strip() for s in backgrounds.split("\n")} if len(line) >= 40 and line not in rules]


def reading(record, title, own=()):
    """(file opened, entry reached): whether the agent read the backgrounds file - a tool call named
    it, or a tool result holds one of its `own` lines - and whether the entry's title came back to it
    in a tool result. A control task has no entry (`title` None), so it is never reached."""
    evs = events(record)
    results = list(tool_results(evs))
    opened = any(cut.BACKGROUNDS in call for call in tool_calls(evs)) or \
        any(line in out for out in results for line in own)
    reached = title is not None and any(title in out for out in results)
    return opened, reached


def unread(record, text):
    """How many non-blank lines of `text` came back in no tool result: a Codex run's check that it
    read its rules file whole."""
    results = list(tool_results(events(record)))
    lines = {s.strip() for s in text.split("\n") if s.strip()}
    return sum(1 for line in lines if not any(line in out for out in results))


def usage(evs):
    """Tokens a run used, as its record reports them: (input, output). Claude Code reports cache
    reads and cache writes apart from its input tokens; Codex counts its cached tokens inside them."""
    inp = out = 0
    for e in evs:
        u = e.get("usage") if e.get("type") in ("result", "turn.completed") else None
        if u:
            inp += (u.get("input_tokens") or 0) + (u.get("cache_read_input_tokens") or 0) + \
                (u.get("cache_creation_input_tokens") or 0)
            out += u.get("output_tokens") or 0
    return inp, out


def version(agent):
    r = subprocess.run([agent, "--version"], capture_output=True, text=True, timeout=60)
    return r.stdout.strip()


def main(argv):
    ids, agent, way = argv[0].split(","), argv[1], argv[2]
    repeat = argv[3] if len(argv) > 3 else "1"
    tasks = []
    for task_id in ids:
        with open(os.path.join(HERE, "tasks", f"{task_id}.json"), encoding="utf-8") as f:
            tasks.append(json.load(f))
    with open(os.path.join(HERE, "models.json"), encoding="utf-8") as f:
        fixed = json.load(f)[agent]
    found = version(agent)
    if found != fixed["version"]:
        print(f"{agent} is {found}, not {fixed['version']}: stopped", file=sys.stderr)
        return 2
    material = os.path.join(ROOT, "work", "measure", "material")
    files = {}
    for file in ("WORKFLOW.md", cut.BACKGROUNDS):
        path = os.path.join(material, way, file)
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                files[file] = f.read()
    backgrounds = ""
    if way == "O":
        with open(os.path.join(material, "B", cut.BACKGROUNDS), encoding="utf-8") as f:
            backgrounds = f.read()
    name = f"{'+'.join(ids)}-{agent}-{way}-{repeat}"
    folder = os.path.join(measure_settings()["runs"], name)
    if os.path.exists(folder):
        shutil.rmtree(folder)
    build(folder, agent, way, files)
    argv_, env = command(agent, folder, prompt_for(tasks, way, backgrounds), fixed["model"])
    start = time.time()
    record, err, code, stopped = spawn(argv_, folder, env)
    minutes = round((time.time() - start) / 60, 2)
    records = os.path.join(ROOT, "work", "measure", "records")
    os.makedirs(records, exist_ok=True)
    for ext, text in ((".jsonl", record), (".stderr", err)):
        with open(os.path.join(records, name + ext), "w", encoding="utf-8") as f:
            f.write(text)
    evs = events(record)
    own = marks(files["WORKFLOW.md"], files[cut.BACKGROUNDS]) if cut.BACKGROUNDS in files else ()
    said = answer(evs)
    answers = sections(said, ids) if len(ids) > 1 or way == "O" else {ids[0]: said}
    with open(os.path.join(ROOT, "work", "measure", "runs.jsonl"), "a", encoding="utf-8") as f:
        for task in tasks:
            opened, reached = reading(record, task.get("entry"), own)
            row = {"run": f"{task['id']}-{agent}-{way}-{repeat}", "task": task["id"], "kind": task["kind"],
                   "agent": agent, "way": way, "repeat": repeat, "batch": name if len(ids) > 1 else None,
                   "model": fixed["model"], "version": fixed["version"], "exit": code, "stopped": stopped,
                   "minutes": minutes, "tokens": usage(evs), "opened": opened, "reached": reached,
                   "unread": unread(record, files["WORKFLOW.md"]) if agent == "codex" else None,
                   "answer": answers[task["id"]]}
            f.write(json.dumps(row) + "\n")
            print(json.dumps({k: v for k, v in row.items() if k != "answer"}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
