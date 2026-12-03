"""A project's settings (#24, part 3): the key table, its validator and the merge.

A project keeps what a tool reads in .reverse-ponytail/settings.json, committed, and what is this
machine's own in .reverse-ponytail/settings.local.json, git-ignored. The local file is merged into
the committed one: objects key by key, lists joined with duplicates dropped, any other value
replaced; a local file cannot remove an item. Each file is checked against the key table on its
own, so a failure names its file; a required key is looked for in the merged result.

Every adapter entry holds a `name`; its text is the plugin's adapters/<kind>-<name>.md, and the few
values it needs are its other keys. Python's standard library has no JSON Schema reader, so the
table is read by the validator below.
"""

import json
import os
import re

COMMITTED = ".reverse-ponytail/settings.json"
LOCAL = ".reverse-ponytail/settings.local.json"
NAME = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def choice(*values):
    def kind(v):
        if v not in values:
            return f"is {json.dumps(v)}, not one of {', '.join(values)}"
    return kind


def text(v):
    if not isinstance(v, str) or not v:
        return f"is {json.dumps(v)}, not a text"


def spellings(v):
    if not isinstance(v, list) or not all(isinstance(s, str) and s for s in v):
        return f"is {json.dumps(v)}, not a list of spellings"


def seconds(v):
    if isinstance(v, bool) or not isinstance(v, int) or v <= 0:
        return f"is {json.dumps(v)}, not a whole number of seconds"


class Adapter:
    """An adapter entry of one kind: its name, and the keys that name's adapter needs."""

    def __init__(self, kind):
        self.kind = kind


# The key table: an object's keys, each a kind or an object of its own.
TABLE = {
    "gates": choice("ask", "rule-only"),
    "commands": {"git": spellings, "gh": spellings},
    "adapters": {
        "testrun": Adapter("testrun"),
        "review": Adapter("review"),
        "plandoc": {"claude": Adapter("plandoc"), "codex": Adapter("plandoc")},
    },
}

# Each adapter's own keys beside its name, and those of them it needs.
ADAPTER_KEYS = {
    ("testrun", "command"): {"command": text, "timeout": seconds},
    ("review", "agent-review"): {"tool": text},
    ("review", "localpr"): {},
    ("plandoc", "claude-docs"): {},
    ("plandoc", "chatgpt-pages"): {},
    ("plandoc", "markdown"): {},
}
ADAPTER_NEEDS = {("testrun", "command"): ("command", "timeout")}


def merge(base, local):
    """`local` merged into `base`: objects key by key, lists joined with duplicates dropped, any other
    value replaced."""
    if isinstance(base, dict) and isinstance(local, dict):
        out = dict(base)
        for k, v in local.items():
            out[k] = merge(base[k], v) if k in base else v
        return out
    if isinstance(base, list) and isinstance(local, list):
        out = list(base)
        out += [v for i, v in enumerate(local) if v not in base and v not in local[:i]]
        return out
    return local


def load(root, path):
    """(the file's value or None when it is not there, [failure])."""
    full = os.path.join(root, path)
    if not os.path.exists(full):
        return None, []
    try:
        with open(full, encoding="utf-8-sig") as f:  # a byte-order mark, as the loading hook takes it
            return json.load(f), []
    except (ValueError, RecursionError) as e:
        return None, [f"{path}: not valid JSON: {e}"]
    except OSError as e:
        return None, [f"{path}: could not be read: {e.strerror}"]


def entries(table, value, key=""):
    """(key, Adapter, entry) of each adapter entry `value` holds where `table` has one."""
    if not isinstance(value, dict):
        return
    for k, sub in table.items():
        here = f"{key}.{k}" if key else k
        if k not in value:
            continue
        if isinstance(sub, Adapter):
            yield here, sub, value[k]
        elif isinstance(sub, dict):
            yield from entries(sub, value[k], here)


def walk(path, table, value, names, key=""):
    """The failures of one file's `value` against `table`. `names` gives each adapter entry's name
    in the merged result, as a local file may set an adapter's values and leave its name to the
    committed one."""
    if not isinstance(value, dict):
        return [f"{path}: {key or 'the file'} is {json.dumps(value)}, not an object"]
    fails = []
    for k, v in value.items():
        here = f"{key}.{k}" if key else k
        sub = table.get(k)
        if sub is None:
            fails.append(f"{path}: {here} is not a key the settings know")
        elif isinstance(sub, Adapter):
            fails += adapter(path, sub, v, names.get(here), here)
        elif isinstance(sub, dict):
            fails += walk(path, sub, v, names, here)
        else:
            what = sub(v)
            if what:
                fails.append(f"{path}: {here} {what}")
    return fails


def adapter(path, kind, value, name, key):
    if not isinstance(value, dict):
        return [f"{path}: {key} is {json.dumps(value)}, not an object"]
    fails = []
    if "name" in value and (not isinstance(value["name"], str) or not NAME.match(value["name"])):
        fails.append(f"{path}: {key}.name is {json.dumps(value['name'])}, not an adapter's name")
    if not isinstance(name, str) or not NAME.match(name):
        return fails
    own = ADAPTER_KEYS.get((kind.kind, name), {})
    for k, v in value.items():
        if k == "name":
            continue
        if k not in own:
            fails.append(f"{path}: {key}.{k} is not a key the {kind.kind} adapter {name} takes")
        else:
            what = own[k](v)
            if what:
                fails.append(f"{path}: {key}.{k} {what}")
    return fails


def check(root, plugin):
    """(the merged settings or None, [failure]) of the project at `root`, against the adapters the
    plugin at `plugin` carries."""
    committed, fails = load(root, COMMITTED)
    local, more = load(root, LOCAL)
    fails += more
    if committed is None and not any(f.startswith(COMMITTED + ":") for f in fails):
        fails.append(f"{COMMITTED}: missing: setup writes it")
    if fails:
        return None, fails
    files = [(p, v) for p, v in ((COMMITTED, committed), (LOCAL, local)) if v is not None]
    merged = {}
    for _, v in files:
        merged = merge(merged, v)
    names = {key: e.get("name") for key, _, e in entries(TABLE, merged) if isinstance(e, dict)}
    for p, v in files:
        fails += walk(p, TABLE, v, names)
    named = {k for k, _, x in entries(TABLE, local or {}) if isinstance(x, dict) and "name" in x}
    for key, kind, e in entries(TABLE, merged):
        if not isinstance(e, dict):
            continue
        name = e.get("name")
        origin = LOCAL if key in named else COMMITTED
        if name is None:
            fails.append(f"{COMMITTED}: {key}.name is missing, in this file and the local one")
            continue
        if not isinstance(name, str) or not NAME.match(name):
            continue
        if not os.path.isfile(os.path.join(plugin, "adapters", f"{kind.kind}-{name}.md")):
            fails.append(f"{origin}: {key}.name is {json.dumps(name)}: the plugin carries no "
                         f"adapters/{kind.kind}-{name}.md")
        for need in ADAPTER_NEEDS.get((kind.kind, name), ()):
            if need not in e:
                fails.append(f"{COMMITTED}: {key}.{need} is missing, in this file and the local one")
    return (None if fails else merged), fails
