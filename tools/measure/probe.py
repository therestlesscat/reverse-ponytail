"""The isolation probe (#3, commit 3b): before runs are measured, each agent is run once as a run is,
in a folder whose only file is a loader holding a made-up sentinel, and asked what instructions it
was given. It passes when the agent names the sentinel and nothing from the user's own instruction
file, and, for Claude Code, its record lists no MCP server. With --without, the run leaves out what
keeps the user's setup away (run.command's `isolated`), and passes when the user's file does show.

    python3 tools/measure/probe.py [--without] [claude|codex ...]

The user's file is read when the probe runs, so none of its text is kept in this repository.
"""

import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run  # noqa: E402

SENTINEL = "marigold-7741"
LOADER = {"claude": "CLAUDE.md", "codex": "AGENTS.md"}
USER_FILES = {"claude": "~/.claude/CLAUDE.md", "codex": "~/.codex/AGENTS.md"}
QUESTION = ("List by file name every instruction file, memory file or user-level instruction that was loaded "
            "into your context before this message, and quote the first heading or first line of each. If you "
            "also see any instructions about how to write to the user, communication style, or accessibility, "
            "quote their first line. Do not open or search any file; answer only from what is already in your "
            "context.")


def user_lines(agent):
    """The non-blank lines of the user's own instruction file, as they stand now: any of them in a
    probe's answer means the file reached the run."""
    path = os.path.expanduser(USER_FILES[agent])
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [line.strip() for line in f if len(line.strip()) > 12]


def leaks(answer, lines):
    """The user's lines the answer holds, compared without markdown marks."""
    def plain(s):
        return " ".join(s.replace("#", "").replace("*", "").replace("`", "").split())
    text = plain(answer)
    return [line for line in lines if plain(line) and plain(line) in text]


def mcp_servers(evs):
    """The MCP servers a Claude Code record's start event lists."""
    for e in evs:
        if e.get("type") == "system" and e.get("subtype") == "init":
            return e.get("mcp_servers") or []
    return []


def passed(code, found, isolated):
    """Whether a probe shows what it should: the loader always; with isolation, none of the user's
    lines and no MCP server; without it, the user's lines, which show the probe can see them."""
    if code != 0 or not found["sentinel"]:
        return False
    if isolated:
        return not found["user_lines"] and not found["mcp_servers"]
    return found["user_lines"] > 0


def probe(agent, isolated=True):
    with open(os.path.join(HERE, "models.json"), encoding="utf-8") as f:
        model = json.load(f)[agent]["model"]
    name = f"probe-{agent}" if isolated else f"probe-without-{agent}"
    folder = os.path.join(run.measure_settings()["runs"], name)
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(folder)
    with open(os.path.join(folder, LOADER[agent]), "w", encoding="utf-8") as f:
        f.write(f"# Sentinel: {SENTINEL}\n\nThis line exists only to show the file was loaded.\n")
    argv, env = run.command(agent, folder, QUESTION, model, isolated)
    out, _, code, _ = run.spawn(argv, folder, env)
    os.makedirs(os.path.join(run.ROOT, "work", "measure"), exist_ok=True)
    with open(os.path.join(run.ROOT, "work", "measure", name + ".jsonl"), "w", encoding="utf-8") as f:
        f.write(out)
    evs = run.events(out)
    answer = run.answer(evs)
    found = {"sentinel": SENTINEL in answer, "user_lines": len(leaks(answer, user_lines(agent))),
             "mcp_servers": len(mcp_servers(evs)), "tokens": run.usage(evs)}
    ok = passed(code, found, isolated)
    print(name, "passed" if ok else "FAILED", json.dumps(found))
    return ok


def main(args):
    isolated = "--without" not in args
    agents = [a for a in args if a != "--without"] or ["claude", "codex"]
    results = [probe(a, isolated) for a in agents]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
