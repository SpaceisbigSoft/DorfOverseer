"""(0.112 4.8) Do the brain and the bridge speak of the same things? Read from the source of both, no game.

    python tools/both_sides.py [actions | args | fields | unread] [report.json ...]      (the last two: real reports beside it)

  actions   an action the brain sends that the bridge has not
  args      an argument the brain sends that the action's Lua never reads (a wrong name: ignored in silence)
  fields    a report field the brain reads that the section's Lua never writes, or reads as another kind of value
  unread    a report field the Lua writes that no line of Python names

How: the Lua is cut into tokens and functions; what a function reads of its argument, and the names it writes into
tables, are followed through the functions it calls. The Python is read with `ast`: a dict with a "type" is an action
(and what is put into it later in the same function), and a value is followed from the report through `.get`, `_d`, `_l`,
loops, names and the arguments of other functions. What can't be followed is left out, never guessed: this finds faults,
it proves no innocence. tests/test_112_bridge_both_sides.py holds the result at nothing."""

from __future__ import annotations

import ast
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# --- the Lua -----------------------------------------------------------------------------------------------

_TOK = re.compile(r"""--\[(=*)\[.*?\]\1\]|--[^\n]*|\[(=*)\[(.*?)\]\2\]|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'"""
                  r"""|[A-Za-z_]\w*|0[xX][0-9a-fA-F]+|\d+\.?\d*(?:[eE][+-]?\d+)?|\.\.\.|\.\.|==|~=|<=|>=|//|<<|>>|::|\S""", re.S)
OPEN, CLOSE = {"(", "{", "["}, {")", "}", "]"}


def lua_tokens(text: str) -> list:
    out = []
    for m in _TOK.finditer(text):
        t = m.group(0)
        if t.startswith("--"):
            continue
        out.append("'" + m.group(3) if m.group(3) is not None else "'" + t[1:-1] if t[0] in "\"'" else t)
    return out


def _name(t) -> bool:
    return bool(re.match(r"[A-Za-z_]\w*$", t)) and t not in KEY


KEY = {"and", "break", "do", "else", "elseif", "end", "false", "for", "function", "goto", "if", "in", "local", "nil", "not",
       "or", "repeat", "return", "then", "true", "until", "while"}


def skip(T: list, i: int) -> int:
    """T[i] opens a bracket or a function: the index after its end."""
    depth = 0
    while i < len(T):
        t = T[i]
        if t in OPEN or t in ("function", "do", "if", "repeat"):
            depth += 1
        elif t in CLOSE or t in ("end", "until"):
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return i


def value_end(T: list, i: int) -> int:
    """The end of a table entry's value that begins at i."""
    while i < len(T) and T[i] not in (",", ";", "}"):
        i = skip(T, i) if T[i] in OPEN or T[i] == "function" else i + 1
    return i


class Fn:
    def __init__(self, file, name, params, body):
        self.file, self.name, self.params, self.body, self.also = file, name, params, body, []


class Lua:
    def __init__(self, folder: Path):
        self.files, self.fns, self.alias, self.tables = {}, defaultdict(list), defaultdict(dict), {}
        self.actions, self.sections = {}, {}
        for p in sorted(folder.glob("ai-*.lua")):
            self.files[p.stem] = lua_tokens(p.read_text(encoding="utf-8", errors="replace"))
        # (0.118) a part of another name that a hub loads into its own environment (local name = 'ai-gatewatch-split' in
        # ai-feat-gates ... loadfile(path, 't', _ENV)): each finds the other's functions
        self.part = {}
        for f, T in self.files.items():
            for i in range(len(T) - 3):
                if T[i:i + 3] == ["local", "name", "="] and T[i + 3][1:] in self.files and "loadfile" in T[i:i + 200]:
                    self.part[f], self.part[T[i + 3][1:]] = T[i + 3][1:], f
        for f, T in self.files.items():
            self._functions(f, T)
        self.bridge = {f for f in self.files if f == "ai-bridge" or f.startswith("ai-bridge-")}
        self._reads, self._writes, self._found, self.by_name = {}, {}, {}, defaultdict(list)
        for (f, n), rows in self.fns.items():
            self.by_name[n].append((f, rows))
        for f, T in self.files.items():
            self._named(f, T)

    def make(self, f, T, i, name) -> Fn:
        """T[i] is `function` (its name, if any, behind it)."""
        j = T.index("(", i)
        k = T.index(")", j)
        return Fn(f, name, [t for t in T[j + 1:k] if t != ","], T[k + 1:skip(T, i) - 1])

    def _functions(self, f, T):
        for i, t in enumerate(T):
            if t == "function":
                name = T[i + 1] if T[i + 1] != "(" else None
                j = i + 1
                while T[j] != "(":
                    name = T[j]
                    j += 1
                if name is None and T[i - 1] == "=":
                    name = T[i - 2] if T[i - 2] != "]" else T[i - 3].lstrip("'")
                if name:
                    self.fns[(f, name)].append(self.make(f, T, i, name))
            elif t == "reqscript" and i > 1 and T[i + 1:i + 2] and T[i - 1] == "=" and _name(T[i - 2]):
                m = next((x[1:] for x in T[i + 1:i + 3] if x.startswith("'")), None)
                tail = T[i + 4:i + 6] if T[i + 1] == "(" else T[i + 2:i + 4]
                if m and tail[:1] != ["."]:
                    self.alias[f][T[i - 2]] = m
                elif m:
                    self.alias[f][T[i - 2]] = (m, tail[1])
            elif t == "function" or (t == "return" and T[i + 1:i + 2] == ["reqscript"]):
                pass
            elif t == "reqscript" and T[i - 2:i] == ["pcall", "("] and T[i + 1:i + 2] == [","] and T[i + 2].startswith("'") \
                    and T[i - 3] == "=" and T[i - 5] == "," and _name(T[i - 4]):          # local ok, M = pcall(reqscript, 'ai-x')
                self.alias[f][T[i - 4]] = T[i + 2][1:]
        # local function M() return reqscript('ai-x') end
        for (ff, name), rows in list(self.fns.items()):
            if ff == f:
                for fn in rows:
                    b = fn.body
                    if not fn.params and len(b) < 8 and b[:2] == ["return", "reqscript"]:
                        m = next((x[1:] for x in b if x.startswith("'")), None)
                        if m:
                            self.alias[f][name + "()"] = m
        for i, t in enumerate(T):                            # local F = M()
            if t == "=" and i > 1 and T[i - 2] == "local" and T[i + 2:i + 4] == ["(", ")"] and T[i + 4:i + 5] not in (["."], [":"]) \
                    and T[i + 1] + "()" in self.alias[f]:
                self.alias[f].setdefault(T[i - 1], self.alias[f][T[i + 1] + "()"])

    def entries(self, f, T, i):
        """T[i] is `{`: (key, function or None) of each named entry."""
        end, i = skip(T, i) - 1, i + 1
        while i < end:
            if _name(T[i]) and T[i + 1] == "=":
                key, v = T[i], i + 2
            elif T[i] == "[" and T[i + 1].startswith("'") and T[i + 2] == "]":
                key, v = T[i + 1][1:], i + 4
            else:
                key, v = None, i
            stop = value_end(T, v)
            if key:
                yield key, self.value(f, T[v:stop], key)
            i = stop + 1

    def value(self, f, V, key):
        if not V:
            return None
        if V[0] == "function":
            return self.make(f, V, 0, key)
        if _name(V[0]) and V[1:2] == ["("] and skip(V, 1) == len(V):          # acting(place), of('ai-bodies', 'clear'): a wrapper
            wrap, out = self.find(f, V[0]), Fn(f, key, ["__a"], [])
            for w in wrap:
                i = w.body.index("function") if "function" in w.body else None
                if i is not None:
                    out.also.append(self.make(w.file, w.body, i, key))
            words = [x[1:] for x in V[2:-1] if x.startswith("'")]
            out.also += (self.find(*words[:2]) if len(words) > 1 else [])
            out.also += [self.make(f, V, 2, key)] if V[2] == "function" else [g for x in V[2:-1] if _name(x) for g in self.find(f, x)]
            return out if out.also else None
        return Fn(f, key, ["__a"], ["return"] + V + ["(", "__a", ")"])

    def _named(self, f, T):
        for i, t in enumerate(T):
            if T[i + 1:i + 3] != ["=", "{"]:
                if t in ("ACTIONS", "SECTIONS") and f in self.bridge and T[i + 1:i + 2] == ["."] and T[i + 3:i + 4] == ["="]:
                    self.actions.setdefault(T[i + 2], None) if t == "ACTIONS" else self.sections.setdefault(T[i + 2], None)
                    if t == "ACTIONS" or T[i + 4:i + 5] == ["function"]:
                        (self.actions if t == "ACTIONS" else self.sections)[T[i + 2]] = self.value(f, T[i + 4:value_end(T, i + 4)], T[i + 2])
                continue
            if t in ("ACTIONS", "SECTIONS") and f in self.bridge:
                (self.actions if t == "ACTIONS" else self.sections).update(self.entries(f, T, i + 2))
            elif t == "FEATURE":
                for key, v in self._feature(f, T, i + 2):
                    (self.actions if key == "actions" else self.sections).update(v)

    def _feature(self, f, T, i):
        end, i = skip(T, i) - 1, i + 1
        while i < end:
            stop = value_end(T, i + 2)
            if T[i] in ("actions", "sections") and T[i + 2] == "{":
                yield T[i], dict(self.entries(f, T, i + 2))
            elif T[i] in ("actions", "sections") and _name(T[i + 2]):        # (a table made above it)
                for k in range(len(T) - 2):
                    if T[k] == T[i + 2] and T[k + 1:k + 3] == ["=", "{"]:
                        yield T[i], dict(self.entries(f, T, k + 2))
                    elif T[k] == T[i + 2] and T[k + 1] == "." and T[k + 3:k + 4] == ["="]:
                        yield T[i], {T[k + 2]: self.value(f, T[k + 4:value_end(T, k + 4)], T[k + 2])}
            i = stop + 1

    # who is called at B[i] (the name before a bracket)?
    def callee(self, f, B, i) -> list:
        n = B[i]
        if not _name(n):
            return []
        if i and B[i - 1] in (".", ":"):
            m = None
            if i >= 5 and B[i - 2] == ")" and B[i - 3].startswith("'") and B[i - 5] == "reqscript":
                m = B[i - 3][1:]
            elif i >= 4 and B[i - 2] == ")" and B[i - 3] == "(":
                m = self.alias[f].get(B[i - 4] + "()")
            elif i >= 2:
                m = self.alias[f].get(B[i - 2])
            if isinstance(m, tuple) or m is None:
                own = self.fns.get((f, n))                   # (local M = {} ... M.fn)
                return own or []
            return self.find(m, n)
        a = self.alias[f].get(n)
        if isinstance(a, tuple):
            return self.find(*a)
        return self.find(f, n)

    def find(self, m, n) -> list:
        if n not in self.by_name and n not in self.alias.get(m, ()):
            return []
        if (m, n) not in self._found:
            self._found[(m, n)] = []                         # (two names for each other)
            self._found[(m, n)] = self._find(m, n)
        return self._found[(m, n)]

    def _find(self, m, n) -> list:
        own = self.fns.get((m, n), [])
        if any(g.params or len(g.body) > 30 for g in own):      # (a stub for a missing part names no arguments)
            return own
        a = self.alias[m].get(n)
        if isinstance(a, tuple) and a != (m, n):
            return self.find(*a)
        there = self.fns.get((self.part.get(m), n), [])
        if there:
            return own + there
        # parts share one environment: ai-gates and ai-gates-scan, the bridge and all its parts; a facade hands on
        base = "-".join(m.split("-")[:2])
        near = [x for ff, v in self.by_name[n] if ff == base or ff.startswith(base + "-") for x in v]
        return own + near

    def reads(self, fn, param, seen=None) -> set:
        """The fields fn reads of its argument `param`; "*" among them: it may be any."""
        if fn.also:
            return set().union(*[self.reads(g, g.params[0]) for g in fn.also if g.params])
        key = (id(fn), param)
        if key in self._reads:
            return self._reads[key]
        seen = seen or set()
        if key in seen:
            return set()
        seen = seen | {key}
        B, out, names = fn.body, set(), {param}
        for i, t in enumerate(B):                            # local b = a / a or {}
            if t in names and i > 1 and B[i - 1] == "=" and _name(B[i - 2]) and (i + 1 >= len(B) or B[i + 1] not in (".", "[", ":")):
                names.add(B[i - 2])
        strings = {x[1:] for x in B if x.startswith("'")}
        for i, t in enumerate(B):
            if t not in names or (i and B[i - 1] in (".", ":")):
                continue
            nxt = B[i + 1] if i + 1 < len(B) else ""
            if nxt == ".":
                out.add(B[i + 2])
            elif nxt == "[":
                out |= {B[i + 2][1:]} if B[i + 2].startswith("'") and B[i + 3] == "]" else strings | self.words(fn)
            elif nxt == "=" and (i == 0 or B[i - 1] not in ("==",)):
                continue
            elif i and B[i - 1] in ("(", ",") and nxt in (")", ",", "or"):
                d, j, pos = 0, i - 1, 0                      # the call it is an argument of, and its place there
                while j >= 0:
                    if B[j] in CLOSE:
                        d += 1
                    elif B[j] in OPEN:
                        if d == 0:
                            break
                        d -= 1
                    elif B[j] == "," and d == 0:
                        pos += 1
                    j -= 1
                if j < 1 or B[j] != "(":
                    out.add("*") if j >= 0 and B[j] == "{" else None
                    continue
                if B[j - 1] in ("pairs", "encode", "copyall", "clone", "deepcopy"):
                    out.add("*")
                    continue
                if B[j - 1] in ("pcall", "xpcall", "safecall") and pos:
                    f0 = B[j + 1:B.index(",", j)]
                    who, pos = (self.callee(fn.file, f0, len(f0) - 1) if f0 else []), pos - (1 if B[j - 1] == "pcall" else 2)
                else:
                    who = self.callee(fn.file, B, j - 1)
                for g in who:
                    if pos < len(g.params):
                        out |= self.reads(g, g.params[pos], seen)
        if len(seen) == 1:
            self._reads[key] = out
        return out

    def words(self, fn) -> set:
        """Every text of the file (a list of argument names kept above the function)."""
        return {x[1:] for x in self.files[fn.file] if x.startswith("'") and re.match(r"'\w+$", x)}

    def writes(self, fn, seen=None) -> set:
        """Every name written into a table by fn and by all it calls, and the texts there (names made from lists)."""
        out, todo, seen = set(), [fn] + fn.also, set()
        while todo:
            g = todo.pop()
            if id(g) in seen:
                continue
            seen.add(id(g))
            if id(g) not in self._writes:
                B, w, calls = g.body, set(), []
                for i, t in enumerate(B):
                    if t.startswith("'"):
                        w.add(t[1:])
                    elif _name(t):
                        if i + 1 < len(B) and B[i + 1] in ("=", ","):
                            w.add(t)
                        nxt = B[i + 1] if i + 1 < len(B) else ")"
                        if nxt == "(" or i and B[i - 1] in ("(", ",", ".") and nxt in (")", ","):      # (handed on too: safe(get_x))
                            calls += self.callee(g.file, B, i)
                self._writes[id(g)] = (w, calls)
            w, calls = self._writes[id(g)]
            out |= w
            todo += [c for c in calls if id(c) not in seen]
        return out


# --- the Python --------------------------------------------------------------------------------------------

# files where `s` and `state` are something else (a watcher's record, a save's folder, a drawing's rules)
OTHER = {"scenario_scenes", "scenario_brook", "scenario_dry", "scenario_short", "scenario_stair", "scenario_fetch", "scenario_waited", "scenario_thrower", "scenario_archers", "scenario_wayback", "scenario_bench", "scenario_cli", "ruler_lease", "saga", "design_rules", "morning_report", "ruler_arms"}
ROOTS = {"s", "state", "report", "before", "now_report"}            # the names the report goes by
SAME = {"_d", "_l", "dict", "list", "sorted", "reversed", "tuple", "copy", "deepcopy", "iter", "_rows"}
NUMBER = {"_int", "_n", "_num", "int", "float", "is_num", "num"}
CONTEXTS = 12           # so many ways of calling one function are followed (a helper called with every path tells nothing)


def text(n):
    return n.value if isinstance(n, ast.Constant) and isinstance(n.value, str) else None


class Py:
    """The brain's files, their functions by name, and where a value of the report goes."""

    def __init__(self, files):
        self.trees, self.fns, self.imports, self.strings = {}, defaultdict(dict), defaultdict(dict), set()
        for p in files:
            t = ast.parse(p.read_text(encoding="utf-8"))
            self.trees[p.stem] = t
            for n in ast.walk(t):
                if isinstance(n, ast.FunctionDef):
                    self.fns[p.stem].setdefault(n.name, n)
                elif isinstance(n, ast.ImportFrom) and n.module:
                    for a in n.names:
                        self.imports[p.stem][a.asname or a.name] = (n.module.split(".")[-1], a.name)
                elif isinstance(n, ast.Constant) and isinstance(n.value, str):
                    self.strings.add(n.value)
                    self.strings.update(re.findall(r"\w+", n.value) if len(n.value) < 200 else ())
        self.used = defaultdict(set)                         # path -> {(file, line, kind)}
        self.back = {}                                       # function -> the path it gives back
        self.done, self.todo, self.times = set(), [], defaultdict(int)

    def find(self, f, name, depth=0):
        if name in self.fns[f]:
            return f, self.fns[f][name]
        m = self.imports[f].get(name)
        if m and m[0] in self.trees and depth < 6:
            return self.find(m[0], m[1], depth + 1)
        star = self.imports[f].get("*")
        if star and star[0] in self.trees and depth < 6:
            return self.find(star[0], name, depth + 1)
        return None

    def run(self):
        for f, fns in self.fns.items():
            for fn in fns.values():
                names = {a.arg for a in fn.args.args}
                roots = {a: () for a in names if a in ROOTS or a == "now" and "before" in names} if f not in OTHER else {}
                if roots:
                    self.call(f, fn, roots)
        while self.todo:
            f, fn, env = self.todo.pop()
            Walk(self, f, fn, dict(env)).go()
        for f, t in self.trees.items():                      # up("a.b"), down("a.b"), share("a.b", "a.c") of the effect files
            for n in ast.walk(t):
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and self.imports[f].get(n.func.id, ("",))[0] == "_ways" \
                        and n.func.id in ("up", "down", "share"):
                    for a in n.args:
                        if text(a) and "." in text(a):
                            self.used[tuple(text(a).split("."))].add((f, n.lineno, "number"))
        return self.used

    def call(self, f, fn, env):
        key = (f, fn.name, fn.lineno, tuple(sorted(env.items())))
        n = self.times[(f, fn.name, fn.lineno)]
        if key not in self.done and n < CONTEXTS:
            self.times[(f, fn.name, fn.lineno)] = n + 1
            self.done.add(key)
            self.todo.append((f, fn, env))

    def result(self, f, fn, env, depth):
        """The path a small reader gives back (def _sec(s): ... return v)."""
        key = (f, fn.name, fn.lineno, tuple(sorted(env.items())))
        if key not in self.back:
            self.back[key] = None
            if depth < 3 and len(fn.body) < 14:
                w = Walk(self, f, fn, dict(env), depth + 1, quiet=True)
                w.go()
                got = {p for p in w.out if p is not None}
                self.back[key] = got.pop() if len(got) == 1 else None
        return self.back[key]


class Walk:
    def __init__(self, py, f, fn, env, depth=0, quiet=False):
        self.py, self.f, self.fn, self.env, self.depth, self.quiet, self.out = py, f, fn, env, depth, quiet, []

    def go(self):
        self.block(self.fn.body)

    def use(self, path, node, kind=None):
        if path and not self.quiet:
            self.py.used[path].add((self.f, node.lineno, kind))

    def path(self, n):
        """The report path of an expression, or None. Every read met on the way is put down."""
        if isinstance(n, ast.Name):
            return self.env.get(n.id)
        if isinstance(n, ast.Call):
            fn, args = n.func, n.args
            if isinstance(fn, ast.Attribute) and fn.attr in ("get", "pop", "setdefault") and args:
                base, k = self.path(fn.value), text(args[0])
                if base is None:
                    return None
                p = base + ((k,) if k is not None else ("*",))
                if fn.attr == "setdefault":
                    return None
                self.use(p, n)
                return p if len(p) < 8 else None
            if isinstance(fn, ast.Attribute) and fn.attr in ("values", "items"):
                base = self.path(fn.value)
                return base + ("*",) if base is not None else None
            if isinstance(fn, ast.Name) and fn.id in ("num", "at", "rows", "row") and len(args) > 1 and text(args[1]) \
                    and self.py.imports[self.f].get(fn.id, ("",))[0] == "_ways":              # (num(now, "military.gear.bolts"))
                base = self.path(args[0])
                if base is None or text(args[1]).startswith("_"):
                    return None
                p = base + tuple(text(args[1]).split("."))
                self.use(p, n, {"num": "number", "rows": "list", "row": "list"}.get(fn.id))
                return p + ("*",) if fn.id == "row" else p
            if isinstance(fn, ast.Name) and args:
                if fn.id in SAME:
                    p = self.path(args[0])
                    if p and fn.id in ("_d", "_l"):
                        self.use(p, n, {"_d": "dict", "_l": "list"}[fn.id])
                    return p
                if fn.id in NUMBER and len(args) == 1:
                    p = self.path(args[0])
                    if p:
                        self.use(p, n, "number")
                    return None
                got = self.py.find(self.f, fn.id)
                if got:
                    g, d = got
                    names = [a.arg for a in d.args.args]
                    env = {names[i]: p for i, a in enumerate(args[:len(names)]) if (p := self.path(a)) is not None}
                    env.update({k.arg: p for k in n.keywords if k.arg in names and (p := self.path(k.value)) is not None})
                    if env:
                        if not self.quiet:
                            self.py.call(g, d, env)
                        return self.py.result(g, d, env, self.depth)
            return None
        if isinstance(n, ast.Subscript):
            base = self.path(n.value)
            if base is None:
                return None
            if isinstance(n.slice, ast.Slice):
                return base
            k = text(n.slice)
            p = base + ((k,) if k is not None else ("*",))
            if isinstance(n.ctx, ast.Load):
                self.use(p, n)
                return p if len(p) < 8 else None
            return None
        if isinstance(n, ast.BoolOp):
            got = [p for v in n.values if (p := self.path(v)) is not None]
            return got[-1] if got and isinstance(n.op, ast.Or) and len(set(got)) == 1 else None
        if isinstance(n, ast.IfExp):
            self.path(n.test)
            a, b = self.path(n.body), self.path(n.orelse)
            return a if b is None else b if a is None or a == b else None
        if isinstance(n, (ast.ListComp, ast.GeneratorExp, ast.SetComp, ast.DictComp)):
            keep = dict(self.env)
            for g in n.generators:
                self.bind(g.target, g.iter)
                for c in g.ifs:
                    self.expr(c)
            for e in ([n.elt] if not isinstance(n, ast.DictComp) else [n.key, n.value]):
                one = self.path(e)
                if one is None:
                    self.expr(e)
            self.env = keep
            return one[:-1] if one and one[-1] == "*" and isinstance(n, (ast.ListComp, ast.GeneratorExp)) else None
        if isinstance(n, ast.NamedExpr):
            p = self.path(n.value)
            self.set(n.target, p)
            return p
        return None

    def set(self, target, p):
        if isinstance(target, ast.Name):
            if p is None:
                self.env.pop(target.id, None)
            else:
                self.env[target.id] = p
        elif isinstance(target, (ast.Tuple, ast.List)):
            for e in target.elts:
                self.set(e, None)

    def bind(self, target, it):
        """for target in it"""
        if isinstance(it, ast.Call) and isinstance(it.func, ast.Attribute) and it.func.attr == "items":
            p = self.path(it.func.value)
            self.set(target, None)
            if p is not None and isinstance(target, ast.Tuple) and len(target.elts) == 2:
                self.set(target.elts[1], p + ("*",))
            return
        if isinstance(it, ast.Call) and isinstance(it.func, ast.Attribute) and it.func.attr == "values":
            return self.set(target, self.path(it))
        if isinstance(it, ast.Call) and isinstance(it.func, ast.Name) and it.func.id == "enumerate" and it.args:
            p = self.path(it.args[0])
            self.set(target, None)
            if p is not None and isinstance(target, ast.Tuple):
                self.set(target.elts[1], p + ("*",))
            return
        p = self.path(it)
        if p is None:
            self.expr(it)
        self.set(target, p + ("*",) if p is not None and len(p) < 7 else None)

    def expr(self, n):
        """Every read below n."""
        if n is None:
            return
        if isinstance(n, ast.Compare) and len(n.ops) == 1:
            p = self.path(n.left)
            if p:
                r = n.comparators[0]
                kind = None
                if isinstance(r, ast.Constant) and isinstance(n.ops[0], (ast.Eq, ast.NotEq, ast.Is, ast.IsNot, ast.Gt, ast.Lt, ast.GtE, ast.LtE)):
                    kind = ("bool" if isinstance(r.value, bool) else "text" if isinstance(r.value, str)
                            else "number" if isinstance(r.value, (int, float)) else None)
                if kind:
                    self.use(p, n, kind)
            for c in [n.left] + n.comparators:
                self.expr(c) if self.path(c) is None else None
            return
        if self.path(n) is not None:
            return
        if isinstance(n, ast.Lambda):
            keep = dict(self.env)
            self.expr(n.body)
            self.env = keep
            return
        if isinstance(n, (ast.ListComp, ast.GeneratorExp, ast.SetComp, ast.DictComp)):
            return                                           # (path() went through it)
        for c in ast.iter_child_nodes(n):
            if isinstance(c, ast.expr):
                self.expr(c)
            elif isinstance(c, ast.keyword):
                self.expr(c.value)

    def block(self, body):
        for n in body:
            if isinstance(n, ast.Assign):
                p = self.path(n.value)
                if p is None:
                    self.expr(n.value)
                for t in n.targets:
                    if isinstance(t, ast.Tuple) and isinstance(n.value, ast.Tuple) and len(t.elts) == len(n.value.elts):
                        for a, b in [(a, self.path(b)) for a, b in zip(t.elts, n.value.elts)]:
                            self.set(a, b)
                    else:
                        self.set(t, p)
            elif isinstance(n, ast.AnnAssign):
                self.set(n.target, self.path(n.value) if n.value else None)
            elif isinstance(n, (ast.If, ast.While)):
                self.expr(n.test)
                self.block(n.body)
                self.block(n.orelse)
            elif isinstance(n, ast.For):
                self.bind(n.target, n.iter)
                self.block(n.body)
                self.block(n.orelse)
            elif isinstance(n, ast.With):
                self.block(n.body)
            elif isinstance(n, ast.Try):
                self.block(n.body)
                for h in n.handlers:
                    self.block(h.body)
                self.block(n.orelse + n.finalbody)
            elif isinstance(n, ast.Return):
                p = self.path(n.value) if n.value else None
                if n.value is not None and not isinstance(n.value, (ast.Dict, ast.Constant, ast.List)):
                    self.out.append(p)
                if p is None:
                    self.expr(n.value)
            elif isinstance(n, ast.FunctionDef):
                keep, args = dict(self.env), {a.arg for a in n.args.args}
                self.env = {k: v for k, v in self.env.items() if k not in args}
                self.block(n.body)
                self.env = keep
            elif isinstance(n, (ast.Expr, ast.AugAssign, ast.Assert, ast.Raise, ast.Delete)):
                for c in ast.iter_child_nodes(n):
                    if isinstance(c, ast.expr):
                        self.expr(c)


def brain_files(root=ROOT):
    b = root / "brain"
    return sorted(b.glob("*.py")) + sorted((b / "features").glob("*.py")) + sorted((b / "effects").glob("*.py"))


def actions_sent(py) -> list:
    """(file, line, type, {argument: line}, sure) of every action dict; sure: handed to a Proposal or to act()."""
    out = []
    for f, tree in py.trees.items():
        scopes = [tree] + [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.Lambda))]
        for scope in scopes:
            own, todo = [], list(ast.iter_child_nodes(scope))
            while todo:
                n = todo.pop()
                own.append(n)
                if not isinstance(n, (ast.FunctionDef, ast.Lambda)):
                    todo += list(ast.iter_child_nodes(n))
            sure, named, made = set(), {}, {}
            for n in own:
                if isinstance(n, ast.Call):
                    who = n.func.id if isinstance(n.func, ast.Name) else n.func.attr if isinstance(n.func, ast.Attribute) else ""
                    if who == "Proposal" and len(n.args) > 1:
                        sure.add(id(n.args[1]))
                        if isinstance(n.args[1], ast.Name):
                            sure.add(n.args[1].id)
                    elif who == "act" and n.args and isinstance(n.func, ast.Attribute):
                        sure.add(id(n.args[0]))
            for n in own:
                if not isinstance(n, ast.Dict):
                    continue
                keys = {text(k): k.lineno for k in n.keys if text(k)}
                kind = next((text(v) for k, v in zip(n.keys, n.values) if text(k) == "type"), None)
                if kind:
                    made[id(n)] = [f, n.lineno, kind, {k: v for k, v in keys.items() if k != "type"}, id(n) in sure]
                    out.append(made[id(n)])
            for n in own:
                if isinstance(n, ast.Assign) and id(n.value) in made and isinstance(n.targets[0], ast.Name):
                    named.setdefault(n.targets[0].id, []).append(made[id(n.value)])
                    if n.targets[0].id in sure:
                        made[id(n.value)][4] = True
            for n in own:                                    # act["k"] = ..., act.update(k=...)
                if isinstance(n, ast.Subscript) and isinstance(n.ctx, ast.Store) and isinstance(n.value, ast.Name) and text(n.slice):
                    who, more = n.value.id, {text(n.slice): n.lineno}
                elif (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "update"
                      and isinstance(n.func.value, ast.Name)):
                    who, more = n.func.value.id, {k.arg: n.lineno for k in n.keywords if k.arg}
                    more.update({text(k): n.lineno for a in n.args if isinstance(a, ast.Dict) for k in a.keys if text(k)})
                else:
                    continue
                rows = [r for r in named.get(who, ()) if r[1] <= n.lineno]
                for r in rows[-1:] if len({r[2] for r in rows}) > 1 else rows:
                    r[3].update(more)
    return out


# --- held against each other --------------------------------------------------------------------------------

EVERY = {"dry_run", "entrance_spot", "_n", "_v"}            # what run_action itself reads


def check_actions(lua, sent) -> list:
    return sorted({(k, f"{f}.py:{ln}") for f, ln, k, _, sure in sent if sure and k not in lua.actions})


def own_reads(py) -> set:
    """Every name the brain takes out of some dict: a mark on an action for itself is read there."""
    out = set()
    for t in py.trees.values():
        for n in ast.walk(t):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ("get", "pop") and n.args and text(n.args[0]):
                out.add(text(n.args[0]))
            elif isinstance(n, ast.Subscript) and isinstance(n.ctx, ast.Load) and text(n.slice):
                out.add(text(n.slice))
            elif isinstance(n, ast.Compare) and isinstance(n.ops[0], (ast.In, ast.NotIn)) and text(n.left):
                out.add(text(n.left))
            elif isinstance(n, (ast.Tuple, ast.Set, ast.List)):
                out |= {text(e) for e in n.elts if text(e)}
    return out


def check_args(lua, sent) -> list:
    out = set()
    for f, ln, kind, args, sure in sent:
        fn = lua.actions.get(kind)
        if fn is None:
            continue
        reads = lua.reads(fn, fn.params[0]) if fn.params else set()
        if "*" in reads:
            continue
        out |= {(kind, a, f"{f}.py:{at}", sure) for a, at in args.items() if a not in reads and a not in EVERY}
    return sorted(out)


def schema_of(reports) -> dict:
    """path -> the kinds of value real reports hold there ("*" for a row of a list, or for a key that is a number or a name)."""
    out = defaultdict(set)

    def kind(v):
        return ("bool" if isinstance(v, bool) else "number" if isinstance(v, (int, float)) else "text" if isinstance(v, str)
                else "none" if v is None else ("list" if isinstance(v, list) else "dict") if v else "empty")

    def go(p, v):
        out[p].add(kind(v))
        if len(p) > 7:
            return
        if isinstance(v, dict):
            for k, x in v.items():
                go(p + (k,), x)
        elif isinstance(v, list):
            for x in v:
                go(p + ("*",), x)
    for r in reports:
        for k, v in r.items():
            go((k,), v)
    return out


def at(schema, path) -> set | None:
    """The kinds at a path of the brain's: its "*" fits any key, a "*" of the report fits a list's row."""
    if path in schema:
        return schema[path]
    got, n = set(), len(path)
    if "*" not in path:
        return None
    for p, k in schema.items():
        if len(p) == n and all(a == b or a == "*" for a, b in zip(path, p)):
            got |= k
    return got or None


def made(py) -> set:
    """Every name the brain itself puts into a dict: a section or field of its own, laid into the report."""
    out = set()
    for t in py.trees.values():
        for n in ast.walk(t):
            if isinstance(n, ast.Dict):
                out |= {text(k) for k in n.keys if text(k)}
            elif isinstance(n, ast.Subscript) and isinstance(n.ctx, ast.Store) and text(n.slice):
                out.add(text(n.slice))
            elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "setdefault" and n.args:
                out.add(text(n.args[0]))
            elif isinstance(n, ast.Call) and (getattr(n.func, "id", "") == "dict" or getattr(n.func, "attr", "") == "update"):
                out |= {k.arg for k in n.keywords if k.arg}
            elif isinstance(n, ast.Assign) and any(isinstance(c, ast.Name) and c.id == "BOOK" for c in ast.walk(n.targets[0])):
                out |= {text(c) for c in ast.walk(n.value) if text(c)}      # (s[BOOK] = ...)
    return out


def check_fields(lua, used, schema, own=()) -> list:
    """(what is wrong, path, uses). "never written": by no line the section's Lua reaches; "written nowhere": in no Lua file."""
    out, writes = [], {}
    every = {t.lstrip("'") for T in lua.files.values() for i, t in enumerate(T[:-1]) if t.startswith("'") or T[i + 1] == "="}
    for path, uses in sorted(used.items()):
        sec = path[0]
        if sec == "*" or sec.startswith("_"):
            continue
        if sec not in lua.sections:
            if sec in own or len(path) > 1 or sec == "wall_time":        # (the tests' own clock)
                continue
            out.append(("no such section", path, uses))
            continue
        if lua.sections[sec] is None:
            continue
        seen = at(schema, path)
        kinds = {k for _, _, k in uses if k}
        if seen:
            for k in sorted(kinds):
                real = seen - {"none", "empty"}
                if real and k not in real:
                    out.append((f"read as {k}, is {'/'.join(sorted(real))}", path, {u for u in uses if u[2] == k}))
            continue
        if len(path) > 1 and path[-1] != "*":
            w = writes.get(sec)
            if w is None:
                w = writes[sec] = lua.writes(lua.sections[sec])
            if path[-1] not in w and path[-1] != "error":
                out.append(("written nowhere" if path[-1] not in every else "never written", path, uses)) if path[-1] not in own else None
    return out


def unread(py, schema) -> list:
    """The report's fields that no line of the brain names (and all above them are named)."""
    word = re.compile(r"[a-z][a-z0-9_]*$")
    return sorted(p for p in schema if p[-1] != "*" and word.match(p[-1]) and p[-1] not in py.strings
                  and all(x == "*" or x in py.strings for x in p[:-1]))


def reports():
    import gzip
    import json
    for p in sys.argv[2:]:
        yield json.loads(gzip.open(p).read() if p.endswith(".gz") else Path(p).read_text(encoding="utf-8"))


if __name__ == "__main__":
    what = sys.argv[1:2] or ["actions", "args"]
    L, P = Lua(ROOT / "lua"), Py(brain_files())
    sent = actions_sent(P)
    print(len(L.actions), "actions,", len(L.sections), "sections,", len(sent), "action dicts")
    if "actions" in what:
        print(*check_actions(L, sent), sep="\n")
    if "args" in what:
        own = own_reads(P)
        for r in check_args(L, sent):
            print("brain's own" if r[1] in own else "NOBODY'S    ", *r)
        print("any:", sorted(k for k, v in L.actions.items() if v.params and "*" in L.reads(v, v.params[0])))
    if "fields" in what:
        used, sch = P.run(), schema_of(reports())
        print(len(used), "paths read,", len(sch), "paths in the reports")
        for why, path, uses in check_fields(L, used, sch, made(P)):
            print(why, "|", ".".join(path), "|", ", ".join(sorted({f"{f}:{ln}" for f, ln, _ in uses})[:4]))
    if "unread" in what:
        for p in unread(P, schema_of(reports())):
            print(".".join(p))
