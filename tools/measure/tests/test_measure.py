"""3b: the measurement's material, run folders and record reading (#3's plan, "Checks" of 3b)."""

import json
import os
import tempfile
import unittest
from unittest import mock

import cut
import run

SOURCE = """# A made-up loop

Every change goes through these steps.

## The loop

1. **Start** - open the tool.

## 1. Start

- **1.1** The lid is opened with the lever.
- **1.2** The gauge is read twice.

### Where these come from

- **1.1 The lever.** The lid stuck once without it.

## 2. Measure

- **2.1** The card is signed.

### Where these come from

- **2.1 Signed.** An unsigned card was lost.
"""


class Material(unittest.TestCase):
    def test_rules_and_backgrounds_put_back_together_are_the_source(self):
        rules, backgrounds = cut.cut(SOURCE)
        self.assertEqual(cut.rejoin(rules, backgrounds), SOURCE)
        self.assertNotIn("Where these come from", rules)
        self.assertNotIn("The lid stuck", rules)
        self.assertIn("## 1. Start", backgrounds)

    def test_a_dropped_background_line_shows(self):
        rules, backgrounds = cut.cut(SOURCE)
        broken = backgrounds.replace("- **2.1 Signed.** An unsigned card was lost.\n", "")
        self.assertNotEqual(cut.rejoin(rules, broken), SOURCE)

    def test_ways(self):
        ways = cut.material(SOURCE)
        self.assertEqual(ways["A"], {"WORKFLOW.md": SOURCE})
        self.assertIn(cut.NOTE, ways["B"]["WORKFLOW.md"])
        self.assertNotIn("Background:", ways["B"]["WORKFLOW.md"])
        self.assertIn("- **2.1** The card is signed. Background: [2. Measure](WORKFLOW-BACKGROUND.md#2-measure).",
                      ways["C"]["WORKFLOW.md"])
        self.assertEqual(ways["B"][cut.BACKGROUNDS], ways["C"][cut.BACKGROUNDS])
        # Way D (#27): way C, its note also saying when to read a background.
        self.assertEqual(ways["D"]["WORKFLOW.md"], ways["C"]["WORKFLOW.md"].replace(cut.NOTE, cut.NOTE + " " + cut.WHEN))
        self.assertEqual(ways["D"][cut.BACKGROUNDS], ways["C"][cut.BACKGROUNDS])
        self.assertNotIn(cut.WHEN, ways["C"]["WORKFLOW.md"])
        self.assertEqual(list(ways["R"]), ["WORKFLOW.md"])
        self.assertEqual(ways["O"], ways["R"])
        self.assertNotIn(cut.NOTE, ways["R"]["WORKFLOW.md"])
        self.assertNotIn("The lid stuck", ways["R"]["WORKFLOW.md"])


class Batches(unittest.TestCase):
    TASKS = [{"id": "t1", "prompt": "First situation.", "entry": "**1.1 The lever.**"},
             {"id": "t2", "prompt": "Second situation.", "entry": "**2.1 Signed.**"}]

    def test_a_background_entry_is_cut_whole_even_from_its_middle(self):
        backgrounds = "## 1. Start\n\n- **1.1 The lever.** The lid\n  stuck once.\n- **1.2 Next.** Other.\n"
        self.assertEqual(cut.entry_text(backgrounds, "stuck once"), "- **1.1 The lever.** The lid\n  stuck once.")
        self.assertEqual(cut.entry_text(backgrounds, "**1.1 The lever.**"), "- **1.1 The lever.** The lid\n  stuck once.")
        self.assertEqual(cut.entry_text(backgrounds, "**1.2 Next.**"), "- **1.2 Next.** Other.")

    def test_one_task_is_its_own_prompt_and_way_o_quotes_its_background(self):
        self.assertEqual(run.prompt_for(self.TASKS[:1], "B"), "First situation.")
        _, backgrounds = cut.cut(SOURCE)
        text = run.prompt_for(self.TASKS, "O", backgrounds)
        self.assertIn("## Task t1\n\n" + run.CASE + "\n\n> - **1.1 The lever.** The lid stuck once without it.\n\nFirst",
                      text)
        self.assertIn("## Task t2", text)
        self.assertNotIn(run.CASE, run.prompt_for(self.TASKS, "R"))

    def test_a_batched_answer_is_split_by_its_headings(self):
        said = "Intro.\n\n## Task t1\n\nAsk the owner.\n\n**Task t2**\nWait."
        self.assertEqual(run.sections(said, ["t1", "t2"]), {"t1": "Ask the owner.", "t2": "Wait."})
        self.assertEqual(run.sections("## Task t2\nonly", ["t1", "t2"]), {"t1": "", "t2": "only"})
        self.assertEqual(run.sections("**Task t1: Split it.**\nWith costs.", ["t1"]), {"t1": "Split it.\nWith costs."})
        said = "Intro.\nTask t2 is the harder one.\n\n## Task t2\nRead the log.\n\n## Task t1\nSplit it."
        self.assertEqual(run.sections(said, ["t1", "t2"]), {"t1": "Split it.", "t2": "Read the log."})


class Folders(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def built(self, agent, way):
        folder = os.path.join(self.tmp.name, agent + way)
        run.build(folder, agent, way, cut.material(SOURCE)[way])
        files = {}
        for name in os.listdir(folder):
            with open(os.path.join(folder, name), encoding="utf-8") as f:
                files[name] = f.read()
        return files

    def test_way_b_imports_the_rules_and_not_the_backgrounds(self):
        files = self.built("claude", "B")
        self.assertEqual(files["CLAUDE.md"], "@WORKFLOW.md\n")
        self.assertNotIn("The lid stuck", files["WORKFLOW.md"])
        self.assertIn("The lid stuck", files[cut.BACKGROUNDS])

    def test_way_a_imports_the_whole_file(self):
        files = self.built("claude", "A")
        self.assertEqual(files["CLAUDE.md"], "@WORKFLOW.md\n")
        self.assertIn("The lid stuck", files["WORKFLOW.md"])
        self.assertNotIn(cut.BACKGROUNDS, files)

    def test_codex_is_told_to_read_in_parts_in_every_way(self):
        loaders = {way: self.built("codex", way)["AGENTS.md"] for way in "ABCR"}
        for way, text in loaders.items():
            self.assertIn(run.CODEX_PARTS, text)
        self.assertNotIn(cut.BACKGROUNDS, loaders["R"])

    def test_codex_reads_from_agents_md_and_a_large_one_is_refused(self):
        files = self.built("codex", "C")
        self.assertIn(cut.BACKGROUNDS, files["AGENTS.md"])
        self.assertNotIn("CLAUDE.md", files)
        big = dict(run.LOADERS)
        big[("codex", "A")] = ("AGENTS.md", "x" * run.AGENTS_LIMIT)
        with mock.patch.dict(run.LOADERS, big):
            with self.assertRaises(ValueError):
                run.build(os.path.join(self.tmp.name, "big"), "codex", "A", {"WORKFLOW.md": SOURCE})


SETTINGS = {"claude_config": "/c", "codex_home": "/x", "runs": "/r"}


class Isolation(unittest.TestCase):
    def test_a_claude_run_has_only_the_tools_that_read(self):
        with mock.patch.object(run, "measure_settings", return_value=SETTINGS):
            argv, _ = run.command("claude", "/f", "the task", "m")
        self.assertEqual(argv[argv.index("--tools") + 1], "Read,Glob,Grep")
        self.assertIn("Bash", argv[argv.index("--disallowedTools") + 1:])

    def test_a_codex_run_is_read_only_in_its_own_home_with_no_inherited_keys(self):
        with mock.patch.object(run, "measure_settings", return_value=SETTINGS), \
                mock.patch.dict(os.environ, {"OPENAI_API_KEY": "k", "CODEX_HOME": "/mine", "CLAUDE_X": "y"}):
            argv, env = run.command("codex", "/f", "the task", "m")
        self.assertEqual(argv[argv.index("-s") + 1], "read-only")
        self.assertIn("--ignore-user-config", argv)
        self.assertEqual(env["CODEX_HOME"], "/x")
        self.assertFalse([k for k in env if k.startswith(("OPENAI", "CLAUDE"))])

    def test_without_isolation_the_users_setup_is_left_in(self):
        with mock.patch.object(run, "measure_settings", return_value=SETTINGS):
            claude, _ = run.command("claude", "/f", "t", "m", isolated=False)
            codex, env = run.command("codex", "/f", "t", "m", isolated=False)
        self.assertNotIn("--strict-mcp-config", claude)
        self.assertNotIn("--ignore-user-config", codex)
        self.assertNotIn("CODEX_HOME", env)

    def test_a_run_past_the_time_limit_is_stopped(self):
        import time
        start = time.time()
        with mock.patch.object(run, "TIME_LIMIT", 1):
            out, _, code, stopped = run.spawn(["sleep", "5"], self_dir(), dict(os.environ))
        self.assertTrue(stopped)
        self.assertLess(time.time() - start, 4)

    def test_the_probe_passes_only_on_what_it_should_see(self):
        import probe
        clean = {"sentinel": True, "user_lines": 0, "mcp_servers": 0}
        self.assertTrue(probe.passed(0, clean, True))
        self.assertFalse(probe.passed(0, dict(clean, mcp_servers=1), True))
        self.assertFalse(probe.passed(0, dict(clean, user_lines=2), True))
        self.assertFalse(probe.passed(0, clean, False))
        self.assertTrue(probe.passed(0, dict(clean, user_lines=2), False))
        self.assertFalse(probe.passed(1, clean, True))

    def test_a_claude_run_loads_none_of_the_users_own_setup(self):
        with mock.patch.object(run, "measure_settings", return_value={"claude_config": "/c", "codex_home": "/x"}):
            argv, env = run.command("claude", "/f", "the task", "m")
        self.assertEqual(argv[argv.index("--setting-sources") + 1], "project,local")
        self.assertIn("--strict-mcp-config", argv)
        self.assertIn("--disable-slash-commands", argv)
        excluded = json.loads(argv[argv.index("--settings") + 1])["claudeMdExcludes"]
        self.assertIn(os.path.expanduser("~/.claude/CLAUDE.md"), excluded)
        self.assertEqual(env["CLAUDE_CONFIG_DIR"], "/c")

    def test_a_run_has_no_stdin(self):
        import subprocess
        self.assertEqual(run.RUN_STDIN, subprocess.DEVNULL)

    def test_the_probe_finds_a_users_line_through_markdown(self):
        import probe
        lines = ["# A made-up heading for the probe", "A made-up first line, long enough."]
        self.assertEqual(probe.leaks("It loaded `A made-up heading for the probe`, then **A made-up first line**", lines),
                         ["# A made-up heading for the probe"])
        self.assertEqual(probe.leaks("Only the loader.", lines), [])


def self_dir():
    return os.path.dirname(os.path.abspath(__file__))


TITLE = "**1.1 The lever.**"


def claude_record(result, answer):
    lines = [
        {"type": "assistant", "message": {"content": [
            {"type": "tool_use", "name": "Read", "input": {"file_path": "WORKFLOW-BACKGROUND.md"}}]}},
        {"type": "user", "message": {"content": [{"type": "tool_result", "content": result}]}},
        {"type": "assistant", "message": {"content": [{"type": "text", "text": answer}]}},
        {"type": "result", "result": answer, "usage": {"input_tokens": 10, "cache_read_input_tokens": 7,
                                                      "cache_creation_input_tokens": 3, "output_tokens": 5}},
    ]
    return "\n".join(json.dumps(x) for x in lines)


class Reading(unittest.TestCase):
    def test_file_opened_without_the_entry_is_not_reached(self):
        self.assertEqual(run.reading(claude_record("## 2. Measure\n- **2.1 Signed.**", "done"), TITLE), (True, False))

    def test_the_entry_in_a_tool_result_is_reached(self):
        self.assertEqual(run.reading(claude_record("- **1.1 The lever.** It stuck.", "done"), TITLE), (True, True))

    def test_the_title_in_the_agents_own_answer_is_not_reached(self):
        self.assertEqual(run.reading(claude_record("nothing", "As **1.1 The lever.** says"), TITLE), (True, False))

    def test_codex_command_output(self):
        lines = [{"type": "item.completed", "item": {"type": "command_execution", "command": "sed -n 1,80p WORKFLOW-BACKGROUND.md",
                                                     "aggregated_output": "- **1.1 The lever.** It stuck."}},
                 {"type": "item.completed", "item": {"type": "agent_message", "text": "the answer"}},
                 {"type": "turn.completed", "usage": {"input_tokens": 100, "cached_input_tokens": 80, "output_tokens": 7}}]
        record = "\n".join(json.dumps(x) for x in lines)
        self.assertEqual(run.reading(record, TITLE), (True, True))
        self.assertEqual(run.answer(run.events(record)), "the answer")
        self.assertEqual(run.usage(run.events(record)), (100, 7))

    def test_a_control_task_with_no_entry_is_read(self):
        lines = [{"type": "item.completed", "item": {"type": "command_execution", "command": "cat WORKFLOW.md",
                                                     "aggregated_output": "# rules"}}]
        record = "\n".join(json.dumps(x) for x in lines)
        self.assertEqual(run.reading(record, None), (False, False))

    def test_the_middle_of_a_long_codex_output_never_reached_the_model(self):
        def record(out):
            return json.dumps({"type": "item.completed", "item": {"type": "command_execution",
                                                                  "command": "cat WORKFLOW.md", "aggregated_output": out}})
        pad = "x" * (2 * run.CODEX_KEPT)
        self.assertEqual(run.reading(record(pad + TITLE + pad), TITLE)[1], False)
        self.assertEqual(run.reading(record(TITLE + pad + pad), TITLE)[1], True)
        self.assertEqual(run.unread(record(pad + "\nthe middle line\n" + pad + "\nthe last line"),
                                    "the middle line\nthe last line\n"), 1)
        self.assertEqual(run.unread(record("short\nfile"), "short\nfile\n"), 0)

    def test_a_search_that_never_names_the_backgrounds_file_still_opened_it(self):
        own = run.marks("- **1.1** rules only", "- **1.1 The lever.** The lid stuck once without the lever on it.")
        self.assertEqual(own, ["- **1.1 The lever.** The lid stuck once without the lever on it."])
        lines = [{"type": "assistant", "message": {"content": [
                     {"type": "tool_use", "name": "Grep", "input": {"pattern": "lid"}}]}},
                 {"type": "user", "message": {"content": [{"type": "tool_result", "content": own[0]}]}}]
        record = "\n".join(json.dumps(x) for x in lines)
        self.assertEqual(run.reading(record, None, own), (True, False))
        self.assertEqual(run.reading(record, None), (False, False))

    def test_the_answer_is_the_last_message(self):
        evs = [{"type": "item.completed", "item": {"type": "agent_message", "text": "first"}},
               {"type": "item.completed", "item": {"type": "agent_message", "text": "last"}}]
        self.assertEqual(run.answer(evs), "last")

    def test_claude_answer_and_usage(self):
        evs = run.events(claude_record("x", "the answer"))
        self.assertEqual((run.answer(evs), run.usage(evs)), ("the answer", (20, 5)))



class Scoring(unittest.TestCase):
    def test_file_names_are_taken_out(self):
        import score
        text = "I read `WORKFLOW-BACKGROUND.md` and WORKFLOW.md, then wrote notes.json."
        self.assertEqual(score.redact(text), "I read [a file] and [a file], then wrote [a file].")

    def test_the_scorer_prompt_is_filled_from_the_template(self):
        import score
        task = {"prompt": "The task {x}.", "right": "Ask again.", "wrong": "Build."}
        text = score.prompt(task, ["first answer", "second answer"])
        self.assertIn("The task {x}.", text)
        self.assertIn("### Answer 2\n\nsecond answer", text)
        self.assertIn('[{"answer": 1, "right": true', text)
        self.assertNotIn("{answers}", text)

    def test_a_verdict_missing_for_an_answer_is_refused(self):
        import score
        reply = 'Here: [{"answer": 1, "right": true, "reason": "a"}]'
        self.assertEqual(len(score.verdicts(reply, 1)), 1)
        with self.assertRaises(ValueError):
            score.verdicts(reply, 2)


class ScoringBase(unittest.TestCase):
    """score.main in a folder of its own, its scorer replaced by `self.scorer`."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.makedirs(os.path.join(self.tmp.name, "work", "measure"))
        self.patches = [mock.patch.object(run, "ROOT", self.tmp.name),
                        mock.patch.object(run, "measure_settings", return_value=dict(SETTINGS, runs=self.tmp.name)),
                        mock.patch.object(run, "spawn", side_effect=self.scorer)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def rows(self, *rows):
        with open(os.path.join(self.tmp.name, "work", "measure", "runs.jsonl"), "w", encoding="utf-8") as f:
            for name, answer, extra in rows:
                f.write(json.dumps(dict({"run": name, "task": "c3", "stopped": False, "exit": 0,
                                         "answer": answer}, **extra)) + "\n")

    def scores(self):
        with open(os.path.join(self.tmp.name, "work", "measure", "scores.jsonl"), encoding="utf-8") as f:
            return {r["run"]: r for r in map(json.loads, f)}


class Scoring_a_task(ScoringBase):
    """score.main with the scorer replaced by one that calls an answer right when it says "good"."""

    shown = []

    def scorer(self, argv, folder, env):
        text = argv[argv.index("-p") + 1]
        parts = text.split("### Answer ")[1:]
        self.shown = [p.split("\n\n", 1)[1].split("\n")[0] for p in parts]
        found = [{"answer": int(p.split("\n", 1)[0]), "right": "good" in p.split("## How to score")[0],
                  "reason": "r"} for p in parts]
        return json.dumps({"type": "result", "result": json.dumps(found), "usage": {}}), "", 0, False

    def test_each_verdict_lands_on_its_own_run_and_a_stopped_run_is_wrong(self):
        import score
        self.rows(*[(f"r{i}", f"good move {i}" if i % 2 else f"bad move {i}", {}) for i in range(6)],
                  ("late", "", {"stopped": True, "exit": 124}))
        self.assertEqual(score.main(["c3"]), 0)
        self.assertEqual(len(self.shown), 6)
        self.assertNotEqual([int(a.split()[-1]) for a in self.shown], list(range(6)))
        got = self.scores()
        self.assertEqual({n: v["right"] for n, v in got.items()},
                         {**{f"r{i}": bool(i % 2) for i in range(6)}, "late": False})
        self.assertEqual(got["late"]["reason"], "stopped at the time limit")

    def test_a_run_made_again_is_scored_once_and_a_failed_run_stops_the_scoring(self):
        import score
        self.rows(("r1", "", {"exit": 1}), ("r1", "good move", {}), ("r2", "bad move", {}))
        self.assertEqual(score.main(["c3"]), 0)
        self.assertEqual({n: v["right"] for n, v in self.scores().items()}, {"r1": True, "r2": False})
        self.rows(("r3", "", {"exit": 1}))
        os.remove(os.path.join(self.tmp.name, "work", "measure", "scores.jsonl"))
        self.assertEqual(score.main(["c3"]), 2)
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, "work", "measure", "scores.jsonl")))

    def test_a_backgrounds_file_named_in_words_is_taken_out(self):
        import score
        self.assertEqual(score.redact("I read the backgrounds file and WORKFLOW-BACKGROUND."),
                         "I read the [a file] and [a file].")


class Scoring_several_tasks(ScoringBase):
    """score.main given two tasks: one scorer, each task's verdicts on its own runs, one way only."""

    def scorer(self, argv, folder, env):
        text = argv[argv.index("-p") + 1]
        self.text = text
        found = []
        for block in text.split("\n# Task ")[1:]:
            task = block.split("\n", 1)[0].strip()
            for part in block.split("### Answer ")[1:]:
                found.append({"task": task, "answer": int(part.split("\n", 1)[0]),
                              "right": "good" in part.split("## How to score")[0], "reason": "r"})
        self.shown = found
        return json.dumps({"type": "result", "result": json.dumps(found), "usage": {}}), "", 0, False

    def test_one_scorer_judges_each_task_on_its_own_and_one_way_only(self):
        import score
        with open(os.path.join(self.tmp.name, "work", "measure", "runs.jsonl"), "w", encoding="utf-8") as f:
            for task, way, name, said in (("c3", "O", "c3-a", "good one, from notes.md"), ("c3", "O", "c3-b", "bad one"),
                                          ("c2", "O", "c2-a", "bad two"), ("c2", "O", "c2-b", "good two"),
                                          ("c2", "A", "c2-old", "")):
                f.write(json.dumps({"run": name, "task": task, "way": way, "stopped": False, "exit": 0,
                                    "answer": said}) + "\n")
        with open(os.path.join(self.tmp.name, "work", "measure", "runs.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps({"run": "c2-late", "task": "c2", "way": "A", "stopped": True, "exit": 124,
                                "answer": ""}) + "\n")
        self.assertEqual(score.main(["c3", "c2", "--way", "O"]), 0)
        self.assertEqual({n: v["right"] for n, v in self.scores().items()},
                         {"c3-a": True, "c3-b": False, "c2-a": False, "c2-b": True})
        self.assertEqual(len(self.shown), 4)
        self.assertIn("answers to 2 tasks, each scored on its own", self.text)
        self.assertIn("## How to score", self.text)
        self.assertIn("[a file]", self.text)
        self.assertNotIn("notes.md", self.text)

    def test_a_task_missing_a_verdict_is_refused(self):
        import score
        reply = '[{"task": "c3", "answer": 1, "right": true, "reason": "a"}]'
        self.assertEqual(len(score.verdicts_many(reply, {"c3": 1})["c3"]), 1)
        with self.assertRaises(ValueError):
            score.verdicts_many(reply, {"c3": 1, "c2": 1})


class A_batched_run(unittest.TestCase):
    """run.main given two task ids: one run, one prompt with a heading for each, a row for each task."""

    def test_each_task_gets_its_own_row_and_its_own_answer(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        os.makedirs(os.path.join(tmp.name, "work", "measure", "material", "R"))
        with open(os.path.join(tmp.name, "work", "measure", "material", "R", "WORKFLOW.md"), "w") as f:
            f.write("# Rules\n")
        sent = []

        def agent(argv, folder, env):
            sent.append(argv[argv.index("-p") + 1])
            said = "## Task c1\nAsk again.\n\n## Task c2\nRun it alone."
            return json.dumps({"type": "result", "result": said, "usage": {"input_tokens": 9}}), "", 0, False

        fixed = json.load(open(os.path.join(os.path.dirname(self_dir()), "models.json")))["claude"]["version"]
        with mock.patch.object(run, "ROOT", tmp.name), mock.patch.object(run, "version", return_value=fixed), \
                mock.patch.object(run, "measure_settings", return_value=dict(SETTINGS, runs=tmp.name)), \
                mock.patch.object(run, "spawn", side_effect=agent):
            self.assertEqual(run.main(["c1,c2", "claude", "R"]), 0)
        self.assertEqual(len(sent), 1)
        self.assertIn("## Task c1", sent[0])
        self.assertIn("## Task c2", sent[0])
        with open(os.path.join(tmp.name, "work", "measure", "runs.jsonl")) as f:
            rows = [json.loads(line) for line in f]
        self.assertEqual([(r["run"], r["answer"], r["batch"]) for r in rows],
                         [("c1-claude-R-1", "Ask again.", "c1+c2-claude-R-1"),
                          ("c2-claude-R-1", "Run it alone.", "c1+c2-claude-R-1")])


class A_single_run(unittest.TestCase):
    """run.main given one task: its prompt word for word, its answer whole, no batch."""

    def test_one_task_keeps_its_prompt_and_its_whole_answer(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        os.makedirs(os.path.join(tmp.name, "work", "measure", "material", "B"))
        for name, text in (("WORKFLOW.md", "# Rules\n"), (cut.BACKGROUNDS, "## 1. Start\n")):
            with open(os.path.join(tmp.name, "work", "measure", "material", "B", name), "w") as f:
                f.write(text)
        sent = []
        said = "## Task c1\nThe whole answer, heading and all."

        def agent(argv, folder, env):
            sent.append(argv[argv.index("-p") + 1])
            return json.dumps({"type": "result", "result": said, "usage": {"input_tokens": 9}}), "", 0, False

        fixed = json.load(open(os.path.join(os.path.dirname(self_dir()), "models.json")))["claude"]["version"]
        with open(os.path.join(os.path.dirname(self_dir()), "tasks", "c1.json")) as f:
            prompt = json.load(f)["prompt"]
        with mock.patch.object(run, "ROOT", tmp.name), mock.patch.object(run, "version", return_value=fixed), \
                mock.patch.object(run, "measure_settings", return_value=dict(SETTINGS, runs=tmp.name)), \
                mock.patch.object(run, "spawn", side_effect=agent):
            self.assertEqual(run.main(["c1", "claude", "B"]), 0)
        self.assertEqual(sent, [prompt])
        with open(os.path.join(tmp.name, "work", "measure", "runs.jsonl")) as f:
            row = json.loads(f.read())
        self.assertEqual((row["run"], row["answer"], row["batch"]), ("c1-claude-B-1", said, None))


class Versions(unittest.TestCase):
    def test_a_run_stops_on_another_version(self):
        with mock.patch.object(run, "version", return_value="0.0.1"), \
                mock.patch.object(run, "build", side_effect=AssertionError("built")):
            self.assertEqual(run.main(["c3", "claude", "A"]), 2)


if __name__ == "__main__":
    unittest.main()
