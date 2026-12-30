"""After branches are merged: renew what every merge moves, show what changed, and check what merges break.

    python tools/merge_up.py                     renew, check, run the pin tests
    python tools/merge_up.py --merge t-dig t-halls    merge these branches first, then all of that
    python tools/merge_up.py --check             change nothing; exit 1 if something is due or broken
    python tools/merge_up.py --base dev-0.110    compare with this commit (default: the last one that touched the pins)
    python tools/merge_up.py --no-tests          without the tests at the end

It renews the pins of test_r7_d1 to d6 (names, statements, settings), each Lua file's version mark, the
bridge's list of modules, the way back's file lists (docs/overnight.md, read by test_109_v1-preflight) and the
rows of new files in docs/code-map.md. It prints each setting and each
statement that changed since the base: read them, only meant ones may stand there. Lines beginning "LOOK" are
the unusual ones, lines beginning "BROKEN" have to be mended (exit code 1). Commit the result yourself.
"""

from __future__ import annotations

import argparse
import ast
import difflib
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import textwrap
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PINS = [f"tests/test_r7_d{i}.py" for i in range(1, 7)]
TESTS = PINS + ["tests/test_r6_c2.py", "tests/test_109_v1-preflight.py", "tests/test_features.py",
                "tests/test_106_hooks_lua.py", "tests/test_fix26_bridge.py", "tests/test_f4_read_guard.py", "tests/test_r8_s5.py"]
LUA_LIMIT, LUA_NEAR = 60_000, 58_000
NAMED = ("overseer", "planner", "planner_core", "planner_industry", "planner_building", "planner_wells",
         "planner_military", "planner_gates")
FAMILY = {"planner_military": ["planner_military_squads", "planner_military_threats"],
          "planner_gates": ["planner_gates_stuck", "planner_gates_stranded", "planner_gates_lockdown"]}
MARK = re.compile(r"(^\s*(?:PART_VERSION|BRIDGE_VERSION|VERSION_MARK)\s*=\s*|^PART_VERSIONS = \{\['[\w/-]+'\]\s*=\s*"
                  r"|PART_VERSIONS\['[\w/-]+'\]\s*=\s*)(['\"])(\d+(?:\.\d+)+)\2", re.M)

# What the pin tests look at, read from a brain folder in an interpreter of its own (settings first: a later
# import may add to them).
PROBE = r'''
import sys, json, importlib
sys.path.insert(0, sys.argv[1])
import planner_config as pc
cfg = pc.PLANNER_CONFIG
out = {"config": [[k, repr(v)] for k, v in cfg.items()], "keys": repr(list(cfg)), "dump": repr(list(cfg.items())),
       "config_names": sorted(dir(pc)), "names": {}, "all": {}}
for m in json.loads(sys.argv[2]):
    mod = importlib.import_module(m)
    out["names"][m] = sorted(dir(mod))
    out["all"][m] = list(getattr(mod, "__all__", []))
sys.__stdout__.write("\n@@" + json.dumps(out))
'''


def git(*a: str, root: Path = ROOT) -> str:
    r = subprocess.run(["git", "-C", str(root), *a], capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        raise SystemExit(f"git {' '.join(a)}: {r.stderr.strip()}")
    return r.stdout


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def write(p: Path, text: str) -> None:
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def version(root: Path = ROOT) -> str:
    return re.search(r'^EXPECTED_BRIDGE_VERSION = "([^"]+)"', read(root / "brain" / "expected_bridge.py"), re.M).group(1)


# ---------------------------------------------------------------- what the pins look at

def probe(brain: Path) -> dict:
    r = subprocess.run([sys.executable, "-c", PROBE, str(brain), json.dumps(NAMED)], capture_output=True, text=True,
                       encoding="utf-8", timeout=300, cwd=tempfile.gettempdir())
    if r.returncode or "\n@@" not in r.stdout:
        raise SystemExit(f"BROKEN  the planner in {brain} does not import:\n{r.stderr[-2500:]}")
    got = json.loads(r.stdout.rsplit("\n@@", 1)[1])
    got["nodes"] = [n for o in FAMILY for f in [o] + FAMILY[o]
                    if (brain / f"{f}.py").exists() for n in nodes(brain / f"{f}.py")]      # (0.112) a part split off since the base
    return got


def nodes(path: Path) -> list:
    """(name, md5 of its AST, its text) of each top-level statement test_r7_d5 pins, chosen as it does."""
    out = []
    for i, n in enumerate(ast.parse(read(path)).body):
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            continue
        if i == 0 and isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant):
            continue
        if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) and n.targets[0].id == "__all__":
            continue
        text = ast.unparse(n)
        name = getattr(n, "name", None) or text.split("=")[0].strip()[:60]
        out.append([name, hashlib.md5(ast.dump(n).encode()).hexdigest(), text])
    return out


def base_brain(ref: str, tmp: Path) -> Path:
    raw = subprocess.run(["git", "-C", str(ROOT), "archive", ref, "brain"], capture_output=True)
    if raw.returncode:
        raise SystemExit(f"git archive {ref}: {raw.stderr.decode(errors='replace')}")
    with tarfile.open(fileobj=io.BytesIO(raw.stdout)) as t:
        t.extractall(tmp, filter="data")
    return tmp / "brain"


def config_diff(old: list, new: list) -> dict:
    a, b = dict(old), dict(new)
    both_a, both_b = [k for k, _ in old if k in b], [k for k, _ in new if k in a]
    return {"added": [k for k, _ in new if k not in a], "removed": [k for k, _ in old if k not in b],
            "changed": [k for k, _ in new if k in a and a[k] != b[k]], "moved": both_a != both_b}


def node_diff(old: list, new: list) -> list:
    """(name, old text or None, new text or None) of each statement that isn't in both."""
    a, b = Counter(h for _, h, _ in old), Counter(h for _, h, _ in new)
    gone, come = defaultdict(list), defaultdict(list)
    for rows, other, into in ((old, b, gone), (new, a, come)):
        left = Counter(other)
        for name, h, text in rows:
            if left[h]:
                left[h] -= 1
            else:
                into[name].append(text)
    out = []
    for name in list(dict.fromkeys([*gone, *come])):
        g, c = gone[name], come[name]
        for i in range(max(len(g), len(c))):
            out.append((name, g[i] if i < len(g) else None, c[i] if i < len(c) else None))
    return out


# ---------------------------------------------------------------- the pins' text

def span(src: str, node: ast.AST) -> tuple[int, int]:
    lines = src.splitlines(keepends=True)
    at = [0]
    for ln in lines:
        at.append(at[-1] + len(ln))

    def pos(line, col):
        return at[line - 1] + len(lines[line - 1].encode()[:col].decode())
    return pos(node.lineno, node.col_offset), pos(node.end_lineno, node.end_col_offset)


def value_node(src: str, name: str, key: str | None = None) -> ast.AST:
    """The value of `name = ...`, of `name = {key: ...}` or of `name[key] = ...`."""
    for n in ast.parse(src).body:
        if not isinstance(n, ast.Assign):
            continue
        t = n.targets[0]
        if isinstance(t, ast.Name) and t.id == name:
            if key is None:
                return n.value
            if isinstance(n.value, ast.Dict):
                for k, v in zip(n.value.keys, n.value.values):
                    if isinstance(k, ast.Constant) and k.value == key:
                        return v
        if (key is not None and isinstance(t, ast.Subscript) and isinstance(t.value, ast.Name) and t.value.id == name
                and isinstance(t.slice, ast.Constant) and t.slice.value == key):
            return n.value
    raise SystemExit(f"BROKEN  {name}{f'[{key!r}]' if key else ''} not found in a pin test")


def names_in(src: str, node: ast.AST) -> set:
    if isinstance(node, ast.Call):                     # """...""".split()
        node = node.func.value
    if isinstance(node, ast.Constant):
        return set(re.findall(r"\w+", node.value))
    return {w for x in ast.walk(node) if isinstance(x, ast.Constant) and isinstance(x.value, str) for w in x.value.split()}


def edit_names(src: str, name: str, key: str | None, want: set) -> tuple[str, list, list]:
    """The pinned list of names made equal to `want`, the rest of its text untouched."""
    node = value_node(src, name, key)
    have = names_in(src, node)
    add, gone = sorted(want - have), sorted(have - want)
    if not add and not gone:
        return src, [], []
    a, b = span(src, node)
    seg = src[a:b]
    quoted = '"' if re.search(r'"\w+"', seg.replace('"""', "")) else "'" if re.search(r"'\w+'", seg) else ""
    for g in gone:
        seg = re.sub(rf"{quoted}\b{g}\b{quoted},? ?" if quoted else rf"\b{g}\b ?", "", seg)
    if add:
        m = re.search(r"[\s,]*(\"\"\"(?:\.split\(\))?|[\])}])$", seg)
        sep = ", " if quoted else " "
        body = textwrap.fill(sep.join(f"{quoted}{x}{quoted}" for x in add), 110, initial_indent="    ",
                             subsequent_indent="    ", break_long_words=False, break_on_hyphens=False)
        nl = "\n" if m.group(1).startswith('"') else ""
        seg = seg[:m.start()] + ("," if quoted else "") + "\n" + body + nl + m.group(1)
    return src[:a] + seg + src[b:], add, gone


def set_value(src: str, name: str, key: str | None, text: str) -> str:
    a, b = span(src, value_node(src, name, key))
    return src[:a] + text + src[b:]


def note_above(src: str, name: str, words: str) -> str:
    note = textwrap.fill(words, 116, initial_indent="# ", subsequent_indent="# ", break_long_words=False, break_on_hyphens=False)
    return re.sub(rf"^{name} = ", lambda m: note + "\n" + m.group(0), src, count=1, flags=re.M)


def renew_pins(got: dict, label: str, diff: dict, changed: list) -> dict:
    """{test path: new text} of the pin tests that have to change; what was done is printed."""
    out, src = {}, {p: read(ROOT / p) for p in PINS}
    d1, d2, d3, d4, d5, d6 = PINS
    where = {"overseer": (d1, "NAMES_6298B4A", None), "planner": (d2, "NAMES_6298B4A", None),
             "planner_core": (d3, "NAMES_6298B4A", None),
             **{m: (d4, "NAMES_AT_6298B4A", m) for m in ("planner_industry", "planner_building", "planner_wells")},
             **{m: (d5, "NAMES", m) for m in FAMILY}}
    for m, (p, name, key) in where.items():
        want = set(got["names"][m])
        if p == d3:
            want = {n for n in want if not (n.startswith("__") and n.endswith("__"))}
        elif not any(n.startswith("__") for n in names_in(src[p], value_node(src[p], name, key))):
            want = {n for n in want if not (n.startswith("__") and n.endswith("__"))}
        src[p], add, gone = edit_names(src[p], name, key, want)
        if add or gone:
            print(f"  names of {m}: " + " ".join([f"+{n}" for n in add] + [f"-{n}" for n in gone]))
        if p == d3 and (add or gone):
            src[p] = re.sub(r"(endswith\('__'\)\)\]\) == )\d+", rf"\g<1>{len(want)}", src[p])
    src[d3] = _pin(src[d3], "ALL_MD5_6298B4A", hashlib.md5("\n".join(got["all"]["planner_core"]).encode()).hexdigest())
    for m in FAMILY:
        node = value_node(src[d5], "ALL", m)
        if ast.literal_eval(node) != got["all"][m]:
            body = textwrap.fill(", ".join(f'"{n}"' for n in got["all"][m]), 112, initial_indent="    ",
                                 subsequent_indent="    ", break_long_words=False, break_on_hyphens=False).strip()
            src[d5] = set_value(src[d5], "ALL", m, f"[{body}]")
            print(f"  __all__ of {m} renewed")
    hs = sorted(h for _, h, _ in got["nodes"])
    pin = (len(hs), hashlib.md5("\n".join(hs).encode()).hexdigest())
    if ast.literal_eval(value_node(src[d5], "BASE_NODES")) != pin:
        names = ", ".join(dict.fromkeys(n for n, _, _ in changed)) or "see the merge"
        src[d5] = set_value(src[d5], "BASE_NODES", None, f'({pin[0]}, "{pin[1]}")')
        src[d5] = note_above(src[d5], "BASE_NODES", f"({label}, merge_up) changed: {names}")
        print(f"  statements: {pin[0]} pinned")
    old6 = src[d6]
    for name, val in (("DUMP_6298B4A", _sha(got["dump"])), ("KEYS_6298B4A", _sha(got["keys"])),
                      ("COUNT_6298B4A", len(got["config"]))):
        src[d6] = _pin(src[d6], name, val)
    if src[d6] != old6:
        said = "; ".join(f"{w}: {', '.join(diff[w])}" for w in ("added", "changed", "removed") if diff[w])
        src[d6] = note_above(src[d6], "DUMP_6298B4A", f"({label}, merge_up) {said or 'see the merge'}")
        print(f"  settings: {len(got['config'])} pinned")
    for p in PINS:
        if src[p] != read(ROOT / p):
            ast.parse(src[p])
            out[p] = src[p]
    return out


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def _pin(src: str, name: str, val) -> str:
    return src if ast.literal_eval(value_node(src, name)) == val else set_value(
        src, name, None, f'"{val}"' if isinstance(val, str) else str(val))


# ---------------------------------------------------------------- the docs' lists

def added_since(commit: str, *folders: str) -> list[str]:
    """Files that `commit` had not: those git tracks or would (a file not yet committed counts)."""
    new = git("diff", "--name-only", "--no-renames", "--diff-filter=A", commit, "--", *folders).split("\n")
    new += git("ls-files", "--others", "--exclude-standard", "--", *folders).split("\n")
    return sorted({p for p in new if p and "__pycache__" not in p and (ROOT / p).is_file()})


def feature_lists() -> dict:
    """{test: new text}: the two tests that hold the feature lists once more, from the lists themselves."""
    out = {}
    names = lua_features()
    p = ROOT / "tests" / "test_106_hooks_lua.py"
    a, b = span(read(p), value_node(read(p), "NAMES"))
    got = subprocess.run([sys.executable, "-c", f"print({read(p)[a:b]!s})"], capture_output=True, text=True).stdout.strip()
    if got != repr(names):
        body = textwrap.fill(", ".join(names), 105, break_long_words=False, break_on_hyphens=False).split("\n")
        text = "\n".join((" " * 9 if i else "") + f'"{ln}{" " if i < len(body) - 1 else ""}"' for i, ln in enumerate(body))
        out[p] = read(p)[:a] + f'({text}).split(", ")' + read(p)[b:]
    brain = ast.literal_eval(value_node(read(ROOT / "brain" / "features" / "__init__.py"), "NAMES"))
    p = ROOT / "tests" / "test_features.py"
    text = re.sub(r"(len\(set\(features\.NAMES\)\) == len\(features\.NAMES\)) [=>]= \d+", rf"\1 == {len(brain)}", read(p))
    if text != read(p):
        out[p] = text
    return out


def lua_features() -> list[str]:
    m = re.search(r"^FEATURE_NAMES = \{([^}]*)\}", read(ROOT / "lua" / "ai-bridge-features.lua"), re.M)
    return re.findall(r"'([\w-]+)'", re.sub(r"--.*", "", m.group(1)))


def way_back(text: str) -> str:
    """docs/overnight.md with the lists of the way back's new files made whole."""
    commit = re.search(r"\$Commit = '(\w+)'", text[text.index("\n## Back to 0"):]).group(1)
    new = added_since(commit, "brain", "lua", "docs", "tests")
    by = {f: [p.split("/", 1)[1] for p in new if p.startswith(f + "/")] for f in ("brain", "lua", "docs", "tests")}
    rounds = sorted({m.group(1) for p in by["tests"] if (m := re.match(r"(test_\d+)_[^/]*\.py$", p))},
                    key=lambda s: (len(s), s))
    other = [p for p in by["tests"] if not re.match(r"test_\d+_[^/]*\.py$", p)]

    def row(names):
        return ", ".join(f"`{n}`" for n in names)
    tests = row(other) + (" and" if other and rounds else "") + (f" the new {row(r + '_*.py' for r in rounds)}" if rounds else "")
    rows = [f"- `brain`: {row(by['brain'])}", f"- `lua`: {row(by['lua'])}", f"- `docs`: {row(by['docs'])}; `tests`: {tests}"]
    block = "\n".join(textwrap.fill(line, width=150, subsequent_indent="  ", break_long_words=False, break_on_hyphens=False)
                      for line in rows)
    lists = r"(?m)(?:^- `(?:brain|lua|docs)`: [^\n]*\n(?:^  [^\n]*\n)*)+"
    return re.sub(lists, lambda m: block + "\n", text, count=1)


def first_line(p: Path) -> str:
    """What a file says it is: its docstring's first sentence, or a Lua file's first comment."""
    text = read(p)
    if p.suffix == ".py":
        said = ast.get_docstring(ast.parse(text)) or ""
        said = said.split("\n\n")[0]
    else:
        rows = []
        for ln in text.split("\n"):
            m = re.match(r"--+\s?(?!\[|@)(.*)", ln)
            if m and re.search(r"\w", m.group(1)):
                rows.append(m.group(1))
            elif rows or (ln.strip() and not ln.startswith("--") and "VERSION" not in ln):
                break
        said = "\n".join(rows)
    said = re.sub(r"\s+", " ", said).strip()
    said = re.sub(rf"^(?:brain/|lua/|gui/)*{re.escape(p.stem)}(?:\.py|\.lua)?\s*:\s*", "", said)
    m = re.match(r"(.{40,}?[.;:])\s", said + " ")
    said = (m.group(1).rstrip(".;:") if m else said)
    return (said if len(said) <= 240 else said[:237].rsplit(" ", 1)[0] + " ...").replace("|", "/")


def code_map(text: str, label: str) -> tuple[str, list[str], list[str]]:
    """docs/code-map.md with a row for each new file it doesn't name; the rows, and the files that say nothing."""
    commit = re.search(r"\$Commit = '(\w+)'", (lambda t: t[t.index("\n## Back to 0"):])(read(ROOT / "docs" / "overnight.md"))).group(1)
    rows, dumb = [], []
    for p in added_since(commit, "brain", "lua", "tools"):
        f = ROOT / p
        if f.suffix not in (".py", ".lua"):
            continue
        if p.startswith("brain/effects/"):
            if "`brain/effects/" not in text and not any("brain/effects/" in r for r in rows):
                rows.append(f"| ({label}) `brain/effects/<lane>_<package>.py` | one file per package: its switch, what must be "
                            "seen after each of its actions, what is measured, when it is done |")
            continue
        if re.search(rf"(?<![\w-]){re.escape(f.stem)}(?![\w-])", text):
            continue
        said = first_line(f)
        if not said:
            dumb.append(p)
        rows.append(f"| ({label}) `{p}` | {said or '(the file does not say)'} |")
    return (text.rstrip("\n") + "\n" + "\n".join(rows) + "\n" if rows else text), rows, dumb


def stamp(want: str, root: Path = ROOT) -> dict:
    """{Lua file: new text} of those whose version mark isn't `want`."""
    out = {}
    for p in sorted((root / "lua").rglob("*.lua")):
        if p.name == "ai-ping.lua":                    # a version of its own
            continue
        with open(p, encoding="utf-8", newline="") as f:
            text = f.read()
        new = MARK.sub(lambda m: f"{m.group(1)}{m.group(2)}{want}{m.group(2)}", text)
        if new != text:
            out[p] = new
    return out


def module_list(hub: str, version_mark: str) -> tuple[str, list[str]]:
    """lua/ai-bridge.lua with BRIDGE_MODULES naming every module there is (test_fix26_bridge); the names added."""
    m = re.search(r"^BRIDGE_MODULES = \{\r?\n(.*?)^\}", hub, re.M | re.S)
    have = set(re.findall(r"'([\w/-]+)'", re.sub(r"--.*", "", m.group(1))))
    lua = ROOT / "lua"
    want = [p.relative_to(lua).with_suffix("").as_posix() for p in sorted(lua.rglob("*.lua"))
            if p.stem != "ai-bridge" and not p.stem.startswith("ai-feat-") and re.search(r"^--@\s*module\s*=\s*true", read(p), re.M)]
    new = [n for n in want if n not in have]
    if new:
        rows = textwrap.fill(", ".join(f"'{n}'" for n in new) + ",", 110, initial_indent="    ", subsequent_indent="    ",
                             break_long_words=False, break_on_hyphens=False)
        nl = "\r\n" if "{\r\n" in m.group(0) else "\n"
        hub = hub[:m.start(1)] + f"{rows}   -- ({version_mark})\n".replace("\n", nl) + hub[m.start(1):]
    return hub, new


# ---------------------------------------------------------------- what merges break

def twice(tree: ast.AST) -> list[str]:
    """A function or class defined twice in one place, or a key twice in one dict (the later one wins in silence)."""
    out = []
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.ClassDef)):
            seen = Counter(x.name for x in n.body if isinstance(x, (ast.FunctionDef, ast.ClassDef)) and not x.decorator_list)
            out += [f"{k} defined {c} times" for k, c in seen.items() if c > 1 and k != "_"]
        elif isinstance(n, ast.Dict):
            seen = Counter(k.value for k in n.keys if isinstance(k, ast.Constant) and isinstance(k.value, str))
            out += [f"key {k!r} {c} times in one dict" for k, c in seen.items() if c > 1]
    return out


def lua_globals(brain_or_lua: Path) -> dict:
    """{hub: {global function: [files]}} for files that share one environment: a hub and the parts it loads."""
    fam = {}
    stems = {p.relative_to(brain_or_lua).with_suffix("").as_posix(): p for p in brain_or_lua.rglob("*.lua")}
    for s, p in stems.items():
        text = read(p)
        m = re.search(r"^PARTS = \{([^}]*)\}", text, re.M)
        parts = [f"{s}-{x}" for x in re.findall(r"'([\w-]+)'", m.group(1))] if m else []
        for m in re.finditer(r"^(?:BRIDGE_PARTS|HUB_PARTS) = \{([^}]*)\}", text, re.M):
            parts += re.findall(r"'([\w/-]+)'", m.group(1))
        if parts:
            by = defaultdict(list)
            for f in [s] + [x for x in parts if x in stems]:
                for g in re.findall(r"^function ([\w.:]+)\s*\(", read(stems[f]), re.M):
                    by[g].append(f)
            fam[s] = by
    return fam


def checks(tmp: Path, base: str, due: dict) -> tuple[list, list]:
    broken, look = [], []
    for p in git("ls-files", "brain", "lua", "tests", "tools", "docs").split("\n"):
        f = ROOT / p
        if f.suffix in (".py", ".lua", ".md") and f.is_file() and re.search(r"^(<{7} |>{7} )", read(f), re.M):
            broken.append(f"{p}: a merge's conflict marks are left in it")
    for p in sorted((ROOT / "lua").rglob("*.lua")):
        n, name = len((due[p].encode("utf-8") if p in due else p.read_bytes()).replace(b"\r", b"")), p.relative_to(ROOT).as_posix()
        if n >= LUA_LIMIT:
            broken.append(f"{name}: {n} bytes, {n - LUA_LIMIT + 1} too many")
        elif n >= LUA_NEAR:
            look.append(f"{name}: {LUA_LIMIT - n} bytes left")
    if shutil.which("texluac"):
        changed = [p for p in git("diff", "--name-only", base, "--", "lua").split() if (ROOT / p).is_file()]
        for i in range(0, len(changed), 40):
            r = subprocess.run(["texluac", "-p", *changed[i:i + 40]], capture_output=True, text=True, cwd=ROOT)
            if r.returncode:
                broken.append(r.stderr.strip())
    # a helper by one of test_r6_c2's names has to be util's, or marked
    helper = set(ast.literal_eval(value_node(read(ROOT / "tests" / "test_r6_c2.py"), "NAMES")))
    for p in sorted((ROOT / "brain").rglob("*.py")):
        name, text = p.relative_to(ROOT).as_posix(), read(p)
        try:
            tree = ast.parse(text)
        except SyntaxError as e:
            broken.append(f"{name}: {e}")
            continue
        old = tmp / "brain" / p.relative_to(ROOT / "brain")
        was = twice(ast.parse(read(old))) if old.is_file() else []
        broken += [f"{name}: {t}" for t in twice(tree) if t not in was]
        lines = text.split("\n")
        for n in tree.body:
            if (isinstance(n, ast.FunctionDef) and n.name in helper and p.stem != "util" and p.parent.name == "brain"
                    and "kept local" not in lines[n.lineno - 2]):
                broken.append(f"{name}: its own {n.name}; import util's under that name, or give it another name")
    # one environment: the later part's function takes the earlier one's place
    old_lua = lua_globals(_base_lua(tmp, base))
    for hub, by in lua_globals(ROOT / "lua").items():
        for g, files in by.items():
            if len(files) > len(old_lua.get(hub, {}).get(g, [])) and len(files) > 1:
                broken.append(f"lua function {g} is in {' and '.join(files)}: one environment, the last loaded wins")
    b2, l2 = lists_and_effects()
    return broken + b2, look + l2


def _base_lua(tmp: Path, base: str) -> Path:
    raw = subprocess.run(["git", "-C", str(ROOT), "archive", base, "lua"], capture_output=True, check=True).stdout
    with tarfile.open(fileobj=io.BytesIO(raw)) as t:
        t.extractall(tmp, filter="data")
    return tmp / "lua"


LOAD = r'''
import sys, re, json, importlib.util
from pathlib import Path
brain = Path(sys.argv[1]); sys.path.insert(0, str(brain))
import planner, features, switches_off
reach = {*switches_off.ELSEWHERE, *switches_off.OWN_LINE}
broken, look, seen = [], [], {}
broken += ["a feature is left out: " + n for n in features.error_notes()]
for p in sorted((brain / "features").glob("f_*.py")):
    if p.stem[2:] not in features.NAMES:
        broken.append(f"brain/features/{p.name}: not on the loader's list NAMES, it would never run")
cfg = planner.PLANNER_CONFIG
def number(v): return v is None or isinstance(v, (int, float))
for p in sorted((brain / "effects").glob("*.py")) if (brain / "effects").is_dir() else []:
    if p.stem.startswith("_"): continue
    name = f"brain/effects/{p.name}"
    try:
        spec = importlib.util.spec_from_file_location("effects_" + p.stem, p)
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    except Exception as e:
        broken.append(f"{name}: does not load: {e!r}"); continue
    miss = [k for k in ("PACKAGE", "SWITCH", "TITLE", "EFFECTS", "MEASURES", "DONE") if not hasattr(m, k)]
    if miss and not getattr(m, "BASE", False):
        broken.append(f"{name}: lacks {', '.join(miss)}")
    sw = getattr(m, "SWITCH", None)
    for sw in sw if isinstance(sw, (list, tuple)) else [sw] if sw else []:
        seen.setdefault(sw, []).append(p.name)
        if sw in cfg:
            if cfg[sw] is not True: look.append(f"{name}: its switch {sw} is {cfg[sw]!r} as shipped")
        elif sw not in reach:
            at = [q.relative_to(brain).as_posix() for q in sorted(brain.rglob("*.py")) if q.parent.name != "effects"
                  and re.search(rf"[\"']{re.escape(sw)}[\"']\s*:", q.read_text(encoding="utf-8"))]
            broken.append(f"{name}: its switch {sw!r} is " + (f"only {' and '.join(at)}'s own: switches_off can't reach it (it reads "
                          "PLANNER_CONFIG first? then name it in switches_off.ELSEWHERE)" if at else "named nowhere else in brain"))
    for e in getattr(m, "EFFECTS", None) or []:
        try:
            r = e["check"]({}, {}, {}, {})
            if r not in (True, False, None): broken.append(f"{name}: {e.get('action')}: the check answers {r!r}")
        except Exception as x:
            broken.append(f"{name}: {e.get('action') if isinstance(e, dict) else e}: the check fails on an empty report: {x!r}")
    for e in getattr(m, "MEASURES", None) or []:
        try:
            r = e["read"]({})
            if not number(r): broken.append(f"{name}: {e.get('name')}: reads {type(r).__name__}, not a number")
        except Exception as x:
            broken.append(f"{name}: {e.get('name') if isinstance(e, dict) else e}: fails on an empty report: {x!r}")
look += [f"the switch {s} is named by {' and '.join(f)}" for s, f in seen.items() if len(f) > 1]
sys.__stdout__.write("\n@@" + json.dumps([broken, look, len(seen)]))
'''


def lists_and_effects() -> tuple[list, list]:
    broken = []
    r = subprocess.run([sys.executable, "-c", LOAD, str(ROOT / "brain")], capture_output=True, text=True,
                       encoding="utf-8", timeout=300, cwd=tempfile.gettempdir())
    if "\n@@" not in r.stdout:
        return [f"the planner does not load: {r.stderr[-1500:]}"], []
    b, look, _ = json.loads(r.stdout.rsplit("\n@@", 1)[1])
    names = lua_features()
    broken += [f"lua/{p.name}: not on FEATURE_NAMES (lua/ai-bridge-features.lua), it would never load"
               for p in sorted((ROOT / "lua").glob("ai-feat-*.lua")) if p.stem[8:] not in names]
    for n in names:                 # (a feature may have a brain's side alone)
        if not (ROOT / "lua" / f"ai-feat-{n}.lua").is_file() and not (ROOT / "brain" / "features" / f"f_{n}.py").is_file():
            broken.append(f"FEATURE_NAMES (lua/ai-bridge-features.lua): '{n}' has no file, neither lua/ai-feat-{n}.lua nor brain/features/f_{n}.py")
    return broken + b, look


# ----------------------------------------------------------------

def show(diff: dict, old: dict, new: dict, changed: list, full: bool) -> None:
    a, b = dict(old["config"]), dict(new["config"])
    print(f"SETTINGS (planner_config) {len(a)} -> {len(b)}")
    for k in diff["added"]:
        print(f"  + {k} = {b[k][:100]}")
    for k in diff["changed"]:
        print(f"  LOOK ~ {k}: {a[k][:90]} -> {b[k][:90]}")
    for k in diff["removed"]:
        print(f"  LOOK - {k} (was {a[k][:90]})")
    if diff["moved"]:
        print("  LOOK the order of settings that stood before has changed")
    print(f"STATEMENTS (planner_military, planner_gates and their parts): {len(changed)} changed")
    for name, was, now in changed:
        rows = list(difflib.unified_diff((was or "").split("\n"), (now or "").split("\n"), lineterm="", n=1))[2:]
        print(f"  {'LOOK - ' if now is None else '+ ' if was is None else '~ '}{name} ({len(rows)} lines)")
        for r in rows[:None if full else 60]:
            print("      " + r[:200])
        if not full and len(rows) > 60:
            print(f"      ... {len(rows) - 60} more (--full)")


# ---------------------------------------------------------------- merging: lists two branches both added to

WORD = r"""(['"])[\w/-]+\1(?:\s*:\s*(['"])[\w./-]+\2)?"""
RENEWED = ("tests/test_106_hooks_lua.py", "tests/test_features.py")     # their lists are written by feature_lists()
JOINED = ("brain/features/__init__.py", "brain/switches_off.py", "lua/ai-bridge-features.lua", "lua/ai-bridge.lua", *RENEWED)


def words_of(s: str) -> list[str]:
    return [m.group(0) for m in re.finditer(WORD, _bare(s))]


def _bare(s: str) -> str:
    return re.sub(r"(--|#).*", "", s)


def list_rows(s: str) -> bool:
    """Only names, commas and brackets (and the list's own `NAMES = (`): never a line of code."""
    return bool(re.fullmatch(r"(?:\s*[A-Z_]+\s*=\s*)?[\s,(){}]*", re.sub(WORD, "", _bare(s))))


def join_words(base: str, ours: str, theirs: str) -> str | None:
    """Ours with the names that theirs added to the same list, each behind the one it stands behind there; None
    when either side did anything but add names (or words in a comment)."""
    if not all(list_rows(x) for x in (base, ours, theirs)):
        return None
    old, mine, his = words_of(base), words_of(ours), words_of(theirs)

    def rest(s):
        return re.sub(r"[\s,]+", "", re.sub(WORD, lambda m: m.group(0) if m.group(0) in old else "", _bare(s)))
    if not rest(base) == rest(ours) == rest(theirs):
        return None
    out = ours
    for i, w in enumerate(his):
        if w in old or w in mine:
            continue
        after = next((x for x in reversed(his[:i]) if x in words_of(out)), None)
        if after:
            at = out.index(after) + len(after)
            out = f"{out[:at]}, {w}{out[at:]}"
        elif words_of(out):
            at = out.index(words_of(out)[0])
            out = f"{out[:at]}{w}, {out[at:]}"
        else:
            return None
    return out


def renewed_line(ln: str) -> bool:
    """A line feature_lists() writes anew: of the feature list in test_106_hooks_lua (one string over several lines), or
    test_features' count."""
    return bool(re.fullmatch(r"""\s*(?:NAMES = )?\(?["'](?:[\w-]+,? ?)+["']\)?(?:\.split\(", "\))?\s*""", ln)
                or "len(set(features.NAMES)) == len(features.NAMES)" in ln)


def join_file(path: str) -> bool:
    """A file left in conflict: put right when all its conflicts are such lists, in a file that holds one."""
    if path not in JOINED:
        return False
    with tempfile.TemporaryDirectory(prefix="dfai-join-") as t:
        names = []
        for n in (2, 1, 3):
            r = subprocess.run(["git", "-C", str(ROOT), "show", f":{n}:{path}"], capture_output=True)
            if r.returncode:
                return False
            names.append(Path(t) / str(n))
            names[-1].write_bytes(r.stdout)
        r = subprocess.run(["git", "merge-file", "-p", "--diff3", *map(str, names)], capture_output=True)
        text = r.stdout.decode("utf-8", "replace")
        if not 0 < r.returncode < 128 or "\ufffd" in text:         # git's word: the number of conflicts, 255 an error
            return False
    hunk = re.compile(r"^<{7}[^\n]*\n(.*?)^\|{7}[^\n]*\n(.*?)^={7}\n(.*?)^>{7}[^\n]*\n", re.M | re.S)
    bad = []

    def put(m):
        got = join_words(m.group(2), m.group(1), m.group(3))
        if got is None and path in RENEWED and all(renewed_line(ln) for g in (1, 2, 3) for ln in m.group(g).splitlines()):
            got = m.group(1)
        bad.append(got is None)
        return m.group(0) if got is None else got
    text = hunk.sub(put, text)
    if not bad or any(bad) or re.search(r"^(?:<{7}|>{7}|\|{7})", text, re.M):
        return False
    (ROOT / path).write_bytes(text.encode("utf-8"))
    git("add", "--", path)
    return True


def merge(branches: list[str]) -> list[str]:
    """Each branch merged with a commit of its own; one with a real conflict is taken back and named."""
    left = []
    if git("status", "--porcelain", "--untracked-files=no").strip() or any(
            (Path(git("rev-parse", "--absolute-git-dir").strip()) / x).exists() for x in ("MERGE_HEAD", "CHERRY_PICK_HEAD", "rebase-merge")):
        raise SystemExit("uncommitted changes, or a merge not finished: end that first (nothing was merged)")
    for b in branches:
        r = subprocess.run(["git", "-C", str(ROOT), "merge", "--no-ff", "--no-edit", b], capture_output=True, text=True, encoding="utf-8")
        if r.returncode == 0:
            print(f"merged {b}")
            continue
        files = git("diff", "--name-only", "--diff-filter=U").split()
        bad = [f for f in files if not join_file(f)]
        if files and not bad:
            git("commit", "--no-edit")
            print(f"merged {b}, lists joined in {', '.join(files)}")
            continue
        if (Path(git("rev-parse", "--absolute-git-dir").strip()) / "MERGE_HEAD").exists():
            git("merge", "--abort")
        print(f"NOT MERGED {b}: " + (f"conflict in {', '.join(bad)}" if files else (r.stdout + r.stderr).strip()[:600]))
        left.append(b)
    return left


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base")
    ap.add_argument("--merge", nargs="+", metavar="BRANCH", help="merge these first; lists that two branches added names to are joined")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--no-tests", action="store_true")
    ap.add_argument("--full", action="store_true", help="every line of every changed statement")
    ap.add_argument("--label", help="the version written into notes and rows (default: the bridge's)")
    a = ap.parse_args(argv)
    if a.check and a.merge:
        ap.error("--check changes nothing: not together with --merge")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    base = a.base or git("log", "-1", "--format=%h", "--", *PINS).strip()
    base = git("rev-parse", "--short", base).strip()
    left = merge(a.merge) if a.merge else []
    want, due = version(), {}
    label = a.label or want
    print(f"merge_up: {git('rev-parse', '--short', 'HEAD').strip()} against {base}, version {want}")
    with tempfile.TemporaryDirectory(prefix="dfai-merge-") as t:
        tmp = Path(t)
        old, new = probe(base_brain(base, tmp)), probe(ROOT / "brain")
        diff, changed = config_diff(old["config"], new["config"]), node_diff(old["nodes"], new["nodes"])
        show(diff, old, new, changed, a.full)
        print("PINS")
        due.update({ROOT / p: s for p, s in renew_pins(new, label, diff, changed).items()})
        marks = stamp(want)
        due.update(marks)
        print(f"VERSION MARKS set to {want}: " + (", ".join(p.name for p in marks) or "none needed it"))
        hub = ROOT / "lua" / "ai-bridge.lua"
        text, mods = module_list(marks.get(hub) or read(hub), label)
        if mods:
            due[hub] = text
            print(f"MODULES the bridge loads (BRIDGE_MODULES): + {', '.join(mods)}")
        due.update(feature_lists())
        on, cm = ROOT / "docs" / "overnight.md", ROOT / "docs" / "code-map.md"
        text = way_back(read(on))
        if text != read(on):
            due[on] = text
        print("WAY BACK (docs/overnight.md): " + ("lists renewed" if on in due else "as it should be"))
        text, rows, dumb = code_map(read(cm), label)
        if rows:
            due[cm] = text
        print(f"CODE MAP: {len(rows)} new rows")
        for r in rows:
            print("  " + r[:200])
        broken, look = checks(tmp, base, due)
    look += [f"{p}: no first line that says what it is" for p in dumb]
    if new["config_names"] != old["config_names"]:
        broken.append("planner_config has other names than before (a setting's block belongs in its parts)")
    if new["config"][-1][0] != "floor_note_days":
        broken.append("planner_config: the (layout B) block is no longer last; put new blocks in the parts")
    print("CHECKS")
    for x in look:
        print(f"  LOOK    {x}")
    for x in broken:
        print(f"  BROKEN  {x}")
    if a.check:
        print(f"{len(due)} files due" + "".join(f"\n  {p.relative_to(ROOT)}" for p in due) + f"; {len(broken)} broken")
        return 1 if due or broken else 0
    for p, text in due.items():
        write(p, text) if p.suffix != ".lua" else p.write_bytes(text.encode("utf-8"))
    print(f"written: {len(due)} files" + "".join(f"\n  {p.relative_to(ROOT)}" for p in due))
    red = []
    if not a.no_tests:
        print("TESTS")
        for t in TESTS:
            r = subprocess.run([sys.executable, t], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT)
            tail = (r.stdout.strip() or r.stderr.strip()).split("\n")[-1]
            print(f"  {'ok ' if r.returncode == 0 else 'RED'} {t}: {tail[:120]}")
            if r.returncode:
                red.append(t)
                print("\n".join("        " + x[:300] for x in (r.stdout + r.stderr).split("\n") if re.search(r"FAIL|Error", x))[:1800])
    print(f"{len(broken)} broken, {len(red)} red" + ("" if broken or red else ": ready to commit"))
    if left:
        print(f"left to merge by hand, then run this again: {' '.join(left)}")
    return 1 if broken or red or left else 0


if __name__ == "__main__":
    sys.exit(main())
