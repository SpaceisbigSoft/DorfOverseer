"""(0.116) Rules that can never act: what the brain waits for, held against what the bridge can give.

    python tools/dead_rules.py          # every hit not on ALLOWED, by kind; exit 1 with any
    python tools/dead_rules.py --all    # those looked at and found right too, with why

Read from the source alone (no game, no Lua run; some 20 s). The kinds:

  section  a section of the report the brain reads that neither the bridge nor the brain makes
  field    a field of a section that the scripts behind it never write (and the brain doesn't put there)
  value    a field held against a text that is in no Lua file and is no name of DF 53.17's (tests/fixtures/df-names.json)
  action   an action the brain sends that the bridge has not
  param    a field of an action that no script behind the action names, and the brain itself never reads back
  setting  a setting of the planner nobody reads
  function a function in brain/ that nothing names: a rule written and never asked
  feature  a lua/ai-feat-*.lua on no list, never loaded

What it can't see: a condition whose parts all exist but never come together, a wrong type, a field written into
another table of the same scripts. `replay_states.py --reach` says which rules no saved report made ask; the switches
sent to the game and read back are run for real in tests/test_116_deadrules_tool.py.
"""

from __future__ import annotations

import argparse
import ast
import functools
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# (kind, name) -> why it is right as it is. A line here is a claim someone checked by hand.
ALLOWED: dict = {
    ("field", "buildings.halls.next_tiles"): "an older bridge's name for next_blocks",
    ("field", "stocks.leather_free"): "ai-bridge-report-civic builds the name (FREE_STOCKS .. '_free')",
    ("field", "health.needs_counts.crutch"): "the names are DF's rq_* flags, cut at run time (ai-bridge-report-fort)",
    ("field", "defence.stores.rows.[].last.lost.nobody took it"): "keyed by the reason's own words",
    ("field", "stone_use.economic.KAOLINITE"): "keyed by the stone's raw id",
    ("field", "dwarves.professions.Glassmaker"): "keyed by DF's own name of the profession (seen in fort A's reports)",
    ("section", "order_hands"): "planner_order_hands puts it there (s[BOOK])",
    ("section", "order_life"): "memory.ext's, looked at by an effect (effects/orders_3_1)",
    ("section", "survey"): "ai-bridge's own command `survey`, not a part of the report",
    ("section", "wall_time"): "a replay's and the tests' clock",
}

STATE_NAMES = {"s", "state", "report"}
SAME = {"_d", "_l", "_dict", "_list", "dict", "list", "sorted", "tuple", "reversed", "_rows", "deepcopy", "enumerate"}
# not the running planner: the benches, probes and tools speak of made-up reports
NOT_BRAIN = re.compile(r"^(scenario|probe|selftest|night_|tools/|calibrate|new_version|setup_check|check_)")


# ---- the Lua side ------------------------------------------------------------------------------

LUA_TOKEN = re.compile(r"--\[(=*)\[.*?\]\1\]|--[^\n]*|'(?:\\.|[^'\\\n])*'|\"(?:\\.|[^\"\\\n])*\"|\[\[.*?\]\]|[A-Za-z_]\w*|==|[^\s\w]", re.S)
WORD = re.compile(r"[A-Za-z_]\w*")


@functools.lru_cache(maxsize=None)
def lua_file(path: Path) -> dict:
    """What a Lua file writes (keys `k =`, members, texts), names in all, and the scripts it calls."""
    toks = [m.group(0) for m in LUA_TOKEN.finditer(path.read_text(encoding="utf-8"))]
    toks = [t for t in toks if not t.startswith("--")]
    keys, words, texts, calls = set(), set(), [], set()
    for i, t in enumerate(toks):
        after = toks[i + 1] if i + 1 < len(toks) else ""
        if t[0] in "'\"[" and len(t) > 1:
            body = t[2:-2] if t[0] == "[" else t[1:-1]
            texts.append(body)
            words.update(WORD.findall(body))
            keys.update(WORD.findall(body))            # (a list of names walked over, a pattern taken apart)
            if re.fullmatch(r"ai-[\w-]+", body):
                calls.add(body)
        elif t[0].isalpha() or t[0] == "_":
            words.add(t)
            before = toks[i - 1] if i else ""
            if after == "=" or after in (",", ")") or before == "function" or (before == "." and after == "["):
                keys.add(t)                             # `a.x, a.y = ...` too
    return {"keys": keys, "words": words, "texts": texts, "calls": calls}


class Lua:
    def __init__(self, root: Path):
        self.files = {p.stem: lua_file(p) for p in sorted((root / "lua").glob("*.lua"))}
        self.words = set().union(*(f["words"] for f in self.files.values()))
        self.keys = set().union(*(f["keys"] for f in self.files.values()))
        self.texts = [t for f in self.files.values() for t in f["texts"]]
        self.root = root
        self.sections = self._sections()

    def _sections(self) -> dict:
        """section -> the scripts that make it: SECTIONS' own, and each feature file's."""
        out: dict = {}
        src = (self.root / "lua" / "ai-bridge-sections.lua").read_text(encoding="utf-8")
        src = re.sub(r"--[^\n]*", "", src)
        hub = {n for n in self.files if n.startswith("ai-bridge")}
        for m in re.finditer(r"^    (\w+) = function\(.*?(?=^    \w+ = function\(|^\})", src, re.S | re.M):
            out[m[1]] = set(re.findall(r"reqscript\('(ai-[\w-]+)'\)", m[0])) | hub
        for n in self.files:
            if n.startswith("ai-feat-"):
                text = re.sub(r"--[^\n]*", "", (self.root / "lua" / f"{n}.lua").read_text(encoding="utf-8"))
                for m in re.finditer(r"\bsections\s*=\s*\{(.*?)\n?\s*\}?,?\s*(?:pulse|on_load|ensure|on_unload|\}\s*$)", text, re.S):
                    for k in re.findall(r"(\w+)\s*=\s*(?:function|\w)", m[1]):
                        out.setdefault(k, set()).add(n)
        return out

    @functools.cache
    def behind(self, section: str) -> frozenset:
        """The keys written by the scripts of a section, their parts (ai-x-*) and those they call."""
        todo, seen = set(self.sections.get(section) or ()), set()
        for _ in range(3):
            more = {n for n in self.files for t in todo if n == t or (n.startswith(t + "-") and t != "ai-bridge")}
            seen |= more
            todo = set().union(set(), *(self.files[n]["calls"] for n in more)) - seen
        return frozenset(set().union(set(), *(self.files[n]["keys"] for n in seen if n in self.files)))

    def near(self, scripts) -> set:
        """Every word of these scripts, their parts and those they call."""
        todo, seen = set(scripts), set()
        for _ in range(2):
            more = {n for n in self.files for t in todo if n == t or (n.startswith(t + "-") and t != "ai-bridge")}
            seen |= more
            todo = set().union(set(), *(self.files[n]["calls"] for n in more)) - seen
        return set().union(set(), *(self.files[n]["words"] for n in seen))


# ---- the brain's side --------------------------------------------------------------------------

REPORT = {"scenario", "sections_extra", "stale_parts", "features", "tier"}      # beside SECTIONS (ai-bridge.lua's build_state, F3a)


def const(n):
    return n.value if isinstance(n, ast.Constant) and isinstance(n.value, str) else None


class Brain:
    def __init__(self, root: Path):
        self.trees = {}
        for p in sorted((root / "brain").rglob("*.py")):
            self.trees[p.relative_to(root / "brain").as_posix()] = ast.parse(p.read_text(encoding="utf-8"))
        self.funcs = defaultdict(list)                  # name -> [(file, node)]
        self.strings, self.docs, self.idents = defaultdict(int), set(), defaultdict(int)
        self.pieces: list = []                          # every text, f-string parts too
        self.written = set()
        self.compared = defaultdict(list)               # (path, text) -> where a report field is held against a text
        self.consts = {}                                # (file, NAME) -> what the module sets it to
        for f, t in self.trees.items():
            for n in t.body:
                if isinstance(n, (ast.Assign, ast.AnnAssign)) and n.value is not None:
                    for x in n.targets if isinstance(n, ast.Assign) else [n.target]:
                        if isinstance(x, ast.Name):
                            self.consts[(f, x.id)] = n.value
            for n in ast.walk(t):
                if isinstance(n, (ast.FunctionDef, ast.ClassDef, ast.Module)) and ast.get_docstring(n, clean=False) is not None:
                    self.docs.add(id(n.body[0].value))
                if isinstance(n, ast.FunctionDef):
                    self.funcs[n.name].append((f, n))
                elif isinstance(n, ast.Name):
                    self.idents[n.id] += 1
                elif isinstance(n, ast.Attribute):
                    self.idents[n.attr] += 1
                elif isinstance(n, ast.alias):
                    self.idents[n.name.split(".")[-1]] += 1
                elif isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in self.docs:
                    self.strings[n.value] += 1
                    self.pieces.append(n.value)
                self._writes(n)

    def _writes(self, n) -> None:
        if isinstance(n, ast.Dict):
            self.written |= {const(k) for k in n.keys if k is not None}
        elif isinstance(n, ast.keyword) and n.arg:
            self.written.add(n.arg)
        elif isinstance(n, ast.Subscript) and isinstance(n.ctx, ast.Store):
            self.written.add(const(n.slice))
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "setdefault" and n.args:
            self.written.add(const(n.args[0]))

    def listed(self, f, e) -> list:
        """The texts of a set, tuple, list or dict written out here, or of the module's constant of that name."""
        if isinstance(e, ast.Name):
            here = self.consts.get((f, e.id))
            there = [v for (_, n), v in self.consts.items() if n == e.id]
            e = here if here is not None else there[0] if len(there) == 1 else None
        if isinstance(e, ast.Call) and e.args and getattr(e.func, "id", "") in ("frozenset", "set", "tuple"):
            e = e.args[0]
        return [const(x) for x in (e.keys if isinstance(e, ast.Dict) else getattr(e, "elts", [])) if x is not None]

    def paths(self) -> dict:
        """(section, key, key...) -> where read. A light following of names: a variable or an argument that is
        a part of the report carries its path; "[]" is a row of it."""
        seen: dict = defaultdict(list)
        given: dict = defaultdict(set)                  # function node id -> {(param, path)}
        returns: dict = {}
        kinds = (ast.Assign, ast.For, ast.comprehension, ast.NamedExpr, ast.Return, ast.Call, ast.Subscript, ast.Compare)
        funcs = [(f, n, [x for x in ast.walk(n) if isinstance(x, kinds)])
                 for f, t in self.trees.items() if not NOT_BRAIN.match(f) for n in ast.walk(t) if isinstance(n, ast.FunctionDef)]
        for turn in range(3):
            before = sum(map(len, given.values()))
            for f, fn, nodes in funcs:
                self._follow(f, fn, nodes, given, returns, seen)
            if turn and before == sum(map(len, given.values())):
                break
        return seen

    def _follow(self, f, fn, nodes, given, returns, seen) -> None:
        env: dict = defaultdict(set)
        params = [a.arg for a in fn.args.posonlyargs + fn.args.args]
        if params and params[0] in STATE_NAMES or "state" in params:
            env[next(p for p in params if p in STATE_NAMES)].add(())
        for p, path in given[id(fn)]:
            env[p].add(path)

        def at(e) -> set:
            if isinstance(e, ast.Name):
                return env.get(e.id, set())
            if isinstance(e, ast.BoolOp):
                return set().union(*(at(v) for v in e.values))
            if isinstance(e, ast.IfExp):
                return at(e.body) | at(e.orelse)
            if isinstance(e, ast.NamedExpr):
                return at(e.value)
            if isinstance(e, ast.Subscript):
                k = const(e.slice)
                return {p + (k,) for p in at(e.value)} if k else {p + ("[]",) for p in at(e.value)}
            if isinstance(e, (ast.ListComp, ast.GeneratorExp)) and isinstance(e.elt, ast.Name):
                for g in e.generators:
                    bind(g.target, {p + ("[]",) for p in at(g.iter)})
                return {p[:-1] for p in at(e.elt) if p and p[-1] == "[]"}
            if isinstance(e, ast.Call):
                name = getattr(e.func, "id", getattr(e.func, "attr", ""))
                if isinstance(e.func, ast.Attribute) and name in ("get", "pop") and e.args:
                    k = const(e.args[0])
                    return {p + (k or "[]",) for p in at(e.func.value) if k or p}
                if isinstance(e.func, ast.Attribute) and name in ("values", "items", "copy"):
                    return at(e.func.value)
                if name in SAME and e.args:
                    return at(e.args[0])
                if name in ("min", "max", "next") and e.args:
                    return {p + ("[]",) for p in at(e.args[0])}
                to = self.funcs.get(name) or []
                to = [x for x in to if x[0] == f] or to
                if len(to) == 1:
                    node = to[0][1]
                    names = [a.arg for a in node.args.posonlyargs + node.args.args]
                    for i, a in [*enumerate(e.args), *((k.arg, k.value) for k in e.keywords if k.arg)]:
                        w = i if isinstance(i, str) else names[i] if i < len(names) else None
                        if w:
                            given[id(node)] |= {(w, p) for p in at(a) if len(p) < 7}
                    return returns.get(id(node), set())
            return set()

        def bind(target, paths) -> None:
            if not paths:
                return
            if isinstance(target, ast.Name):
                env[target.id] |= {p for p in paths if len(p) < 7}
            elif isinstance(target, ast.Tuple) and len(target.elts) == 2:
                bind(target.elts[1], paths)             # k, v in x.items(); i, row in enumerate(...)

        out = returns.setdefault(id(fn), set())
        for _ in range(2):
            for n in nodes:
                if isinstance(n, ast.Assign):
                    v = at(n.value)
                    for t in n.targets:
                        bind(t, v)
                elif isinstance(n, (ast.For, ast.comprehension)):
                    bind(n.target, {p + ("[]",) for p in at(n.iter)})
                elif isinstance(n, ast.NamedExpr):
                    bind(n.target, at(n.value))
                elif isinstance(n, ast.Return) and n.value is not None:
                    out |= at(n.value)
                elif isinstance(n, ast.Call):
                    at(n)
        for n in nodes:
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "get" or \
                    isinstance(n, ast.Subscript) and isinstance(n.ctx, ast.Load):
                for p in at(n):
                    if p and p[-1] != "[]":
                        seen[p].append(f"{f}:{n.lineno}")
            elif isinstance(n, ast.Compare) and len(n.ops) == 1:
                a, b = n.left, n.comparators[0]
                if isinstance(n.ops[0], (ast.Eq, ast.NotEq)) and const(a):
                    a, b = b, a
                texts = [const(b)] if isinstance(n.ops[0], (ast.Eq, ast.NotEq)) else \
                    self.listed(f, b) if isinstance(n.ops[0], (ast.In, ast.NotIn)) else []
                for v in filter(None, texts):
                    for p in at(a):
                        if p:
                            self.compared[(p, v)].append(f"{f}:{n.lineno}")


    def reads(self) -> set:
        """Every text used as a key or looked for: x.get("k"), x["k"], "k" in x."""
        out = set()
        for t in self.trees.values():
            for n in ast.walk(t):
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ("get", "pop") and n.args:
                    out.add(const(n.args[0]))
                elif isinstance(n, ast.Subscript) and isinstance(n.ctx, ast.Load):
                    out.add(const(n.slice))
                elif isinstance(n, ast.Compare):
                    out.add(const(n.left))
        return out

    def built_names(self) -> list:
        """The patterns of the names put together at run time: f"gates_{k}_on", "crisis_deaths" + k + "_share"."""
        def shape(n):
            if isinstance(n, ast.JoinedStr):
                return "".join(re.escape(v.value) if isinstance(v, ast.Constant) else r"\w+" for v in n.values)
            if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add):
                return shape(n.left) + shape(n.right)
            return re.escape(n.value) if const(n) is not None else r"\w*"
        out = set()
        for t in self.trees.values():
            for n in ast.walk(t):
                if isinstance(n, ast.JoinedStr) or isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add):
                    p = shape(n)
                    if re.match(r"[a-z]\w{3,}", p) and " " not in p:
                        out.add(p)
        return [re.compile(p) for p in out]

    def settings(self) -> dict:
        """The planner's settings where they are set: a dict of a FEATURE's "config", of CONFIG, or given to setdefault or update."""
        out: dict = {}
        for f, t in self.trees.items():
            if NOT_BRAIN.match(f) or not re.match(r"(planner|features/|crisis)", f):
                continue
            for n in ast.walk(t):
                d = None
                if isinstance(n, ast.Assign) and re.search(r"CONFIG$", getattr(n.targets[0], "id", "")):
                    d = n.value
                elif isinstance(n, ast.Dict):
                    d = next((v for k, v in zip(n.keys, n.values) if const(k) == "config"), None)
                if isinstance(d, ast.Dict):
                    out.update({const(k): f"{f}:{k.lineno}" for k in d.keys if k is not None and const(k)})
        return out

    def sent(self) -> dict:
        """action type -> {field: where}, from every dict with a "type" written out."""
        out: dict = defaultdict(dict)
        for f, t in self.trees.items():
            if NOT_BRAIN.match(f) or f in ("backends.py", "strategist.py"):      # (a model's messages, not the bridge's)
                continue
            for n in ast.walk(t):
                if isinstance(n, ast.Dict):
                    d = {const(k): v for k, v in zip(n.keys, n.values) if k is not None}
                    v = d.get("type")
                    for a in filter(None, map(const, [v.body, v.orelse] if isinstance(v, ast.IfExp) else [v])):
                        for k in d:
                            out[a].setdefault(k, f"{f}:{n.lineno}")
        return out


# ---- the two held together ---------------------------------------------------------------------

def actions(lua: Lua) -> dict:
    """action -> the scripts behind it (the catalog's line, act_* wherever it stands, a feature file's `actions`)."""
    src = {n: re.sub(r"--[^\n]*", "", (lua.root / "lua" / f"{n}.lua").read_text(encoding="utf-8")) for n in lua.files}
    makers = defaultdict(set)
    for n, t in src.items():
        for h in re.findall(r"function (act_\w+)", t):
            makers[h].add(n)
    out: dict = {}
    cat = src["ai-bridge-catalog"]
    heads = [m for m in re.finditer(r"(?:^    |, )(\w+) = (?=act_|function)", cat, re.M)]
    for m, after in zip(heads, [*heads[1:], None]):
        body = cat[m.start():after.start() if after else len(cat)]
        out[m[1]] = {"ai-bridge-catalog"} | set(re.findall(r"'(ai-[\w-]+)'", body)) | set().union(set(), *(makers[h] for h in re.findall(r"act_\w+", body)))
    for n, t in src.items():
        if n.startswith("ai-feat-"):
            for m in re.finditer(r"\bactions\s*=\s*\{", t):
                stop = re.search(r"\n    \},?|\bdry_ok\b", t[m.end():])
                for a in re.findall(r"(\w+)\s*=", t[m.end():m.end() + (stop.start() if stop else 4000)]):
                    out.setdefault(a, set()).add(n)
    return out


def hits(root: Path = ROOT) -> dict:
    """(kind, name) -> where."""
    lua, brain, out = Lua(root), Brain(root), {}
    paths = brain.paths()
    for p, where in sorted(paths.items()):
        if p[0] == "[]" or p[0] not in lua.sections:
            if len(p) == 1 and p[0] not in brain.written | REPORT and not p[0].startswith("_"):
                out[("section", p[0])] = where
        elif len(p) > 1 and p[-1] not in brain.written and p[-1] not in lua.behind(p[0]):
            out[("field", ".".join(p))] = where
    # the same field by a longer guess at its path ("[].[]") is said once, by the shortest
    for k in [k for k in out if k[0] == "field"]:
        if any(o != k and o[0] == "field" and o[1].split(".")[-1] == k[1].split(".")[-1] and len(o[1]) < len(k[1]) and set(out[k]) <= set(out[o])
               for o in out):
            del out[k]
    names = set(WORD.findall((root / "tests" / "fixtures" / "df-names.json").read_text(encoding="utf-8")))
    texts = "\0".join(set(lua.texts))
    said = set()
    for (p, v), where in sorted(brain.compared.items()):
        if p[0] in lua.sections and p[-1] not in brain.written and v not in names and v not in lua.words and v not in texts \
                and (p[-1], v) not in said:
            said.add((p[-1], v))
            out[("value", f"{'.'.join(p)}={v}")] = where
    acts, reads = actions(lua), brain.reads()
    for a, fields in sorted(brain.sent().items()):
        if a not in acts:
            out[("action", a)] = [fields["type"]]
            continue
        words = lua.near(acts[a])
        for k, where in fields.items():
            if k and k != "type" and k not in words and k not in reads:
                out[("param", f"{a}.{k}")] = [where]
    built = [*brain.built_names(), *(re.compile(re.escape(Path(f).stem[2:]) + "_on") for f in brain.trees if f.startswith("features/f_"))]
    for k, where in sorted(brain.settings().items()):
        # (once where it is set; a rule's cooldown is read by the rule's name)
        if brain.strings[k] < 2 and not k.endswith("_cooldown_ticks") and not any(b.fullmatch(k) for b in built):
            out[("setting", k)] = [where]
    tools = {w for d in ("tools", "tests") for f in (root / d).rglob("*.py") for w in WORD.findall(f.read_text(encoding="utf-8"))}
    for n, at in sorted(brain.funcs.items()):
        for f, node in at:
            if n not in brain.idents and n not in brain.strings and n not in tools and not re.match(r"__|do_[A-Z]|visit_|log_message|doRollover", n):
                out[("function", n)] = [f"{f}:{node.lineno}"]
    listed = set(lua.texts)
    for n in lua.files:
        if n.startswith("ai-feat-") and n[8:] not in listed:
            out[("feature", n)] = [f"lua/{n}.lua"]
    return out


def main(argv: list) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--all", action="store_true", help="those on ALLOWED too, with why they are right")
    a = ap.parse_args(argv)
    found = hits()
    bad = {k: v for k, v in found.items() if k not in ALLOWED}
    for (kind, name), where in sorted(bad.items()):
        print(f"{kind:9}{name}: {', '.join(sorted(set(where))[:3])}")
    if a.all:
        for k in sorted(set(found) & set(ALLOWED)):
            print(f"allowed  {k[0]} {k[1]}: {ALLOWED[k]}")
    for k in sorted(set(ALLOWED) - set(found)):
        print(f"no longer a hit, take it off ALLOWED: {k[0]} {k[1]}")
    print(f"{len(bad)} hit(s), {len(set(found) & set(ALLOWED))} allowed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
