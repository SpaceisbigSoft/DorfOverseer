"""(hooks) brain/features: the loader and plan()'s five stages.

  * the real feature files: each loads, nothing clashes with the base or another,
    no base key changes, every rule and action it names is classed, actions have words;
  * two dummy features in a temporary folder: merged, run stage by stage, their
    memory, record, note_cycle and journal hooks, switched off, taken back;
  * a missing, broken, clashing or unlisted file never stops the planner and is said;
  * with no feature file plan() gives what it gave without the loader.

    python tests/test_features.py
"""

from __future__ import annotations

import ast
import copy
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402
sys.path.insert(0, str(ROOT / "brain"))

import digest  # noqa: E402
import features  # noqa: E402
import hold_classes as H  # noqa: E402
import memstore  # noqa: E402
import overseer_words  # noqa: E402
import planner  # noqa: E402
import planner_core_base as base  # noqa: E402
import read_guard  # noqa: E402
from planner import PLANNER_CONFIG as CFG, Memory, Proposal, note_cycle, plan, record  # noqa: E402

FORT = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
REAL_ERRORS = dict(features.ERRORS)
REAL = {n: f for n, f in features.FEATURES.items()}
TABLES = {"config": CFG, "rule": H.RULE_CLASS, "action": H.ACTION_CLASS, "sections": digest.SECTION_DEFAULTS,
          "words": overseer_words.SHORT_WORDS, "themes": planner.AGENDA_THEMES}
SETS = (base.EMERGENCY, base.NO_COOLDOWN, base.LIMIT_EXEMPT, base.STEER_PROTECTED)


def state():
    return copy.deepcopy(FORT)


def snap():
    return copy.deepcopy(TABLES), [set(x) for x in SETS]


ONE = '''
from planner_core import Proposal
SEEN = []
def early(s, ctx, proposals, notes):
    SEEN.append(("safety", ctx.now, ctx.citizens, bool(ctx.cfg), ctx.rules is not None))
    ctx.memory.ext["one"]["n"] = ctx.memory.ext["one"].get("n", 0) + 1
    proposals.append(Proposal("one_shut", {"type": "one_act"}, "why", 0))
def late(s, ctx, proposals, notes):
    SEEN.append(("late", len(proposals)))
    assert any(p.rule == "one_shut" for p in proposals)
    s["one_view"]["seen"] = True
def last(s, ctx, proposals, notes):
    SEEN.append(("filter",))
    proposals[:] = [p for p in proposals if p.rule != "two_grow"]
    notes.append("one: filtered")
def cyc(s, memory, cfg):
    memory.ext["one"]["cycles"] = memory.ext["one"].get("cycles", 0) + 1
    return ["one: a cycle"]
def rec(action, reply, memory, now):
    memory.ext["one"]["last"] = [action["type"], reply.get("ok"), now]
def jour(s, memory):
    return [{"text": "hello"}, {"kind": "own", "text": "x"}]
FEATURE = {"name": "one", "config": {"one_on": True, "one_shut_cooldown_ticks": 7},
           "rules": [("safety", early), ("late", late), ("filter", last)],
           "classes": {"one_shut": "defence", "one_act": "defence"}, "sections": {"one_view": {}},
           "words": {"one_act": "do the one thing"}, "themes": {"one_shut": "one thing"},
           "emergency": ["one_shut"], "no_cooldown": ["one_shut"],
           "note_cycle": cyc, "record": rec, "journal": jour}
'''
TWO = '''
from planner_core import Proposal
ORDER = []
def need(s, ctx, proposals, notes):
    ORDER.append("needs")
def work(s, ctx, proposals, notes):
    ORDER.append("works")
    proposals.append(Proposal("two_grow", {"type": "two_act"}, "why", 6))
    proposals.append("no proposal")
def boom(s, ctx, proposals, notes):
    proposals.clear()
    raise RuntimeError("two broke")
FEATURE = {"name": "two", "config": {"two_on": True}, "rules": [("works", work), ("needs", need), ("filter", boom)],
           "classes": {"two_grow": "expansion", "two_act": "expansion"}, "limit_exempt": ["two_grow"],
           "record": boom}
'''


class dummies:
    """The dummy files loaded in place of the real ones; the real ones back at the end."""

    def __init__(self, names, **files):
        self.names, self.files = names, files

    def __enter__(self):
        self.tmp = tempfile.TemporaryDirectory()
        for n, src in self.files.items():
            (Path(self.tmp.name) / f"f_{n}.py").write_text(src, encoding="utf-8")
        features.reset(self.names, self.tmp.name)
        self.err, sys.stderr = sys.stderr, open(Path(self.tmp.name) / "err.txt", "w+", encoding="utf-8")
        features.load()
        return self

    def said(self):
        sys.stderr.flush()
        return (Path(self.tmp.name) / "err.txt").read_text(encoding="utf-8")

    def __exit__(self, *a):
        sys.stderr.close()
        sys.stderr = self.err
        features.reset()
        features.load()
        self.tmp.cleanup()


def dump(out):
    return json.dumps([[vars(p) for p in out[0]], out[1]], sort_keys=True, default=str)


# ---- the real files -------------------------------------------------------------------------

@test("every feature file there loads, on the list, with no clash")
def _():
    assert not REAL_ERRORS, REAL_ERRORS
    there = {p.stem[2:] for p in (ROOT / "brain" / "features").glob("f_*.py")}
    assert there == set(REAL), there ^ set(REAL)
    assert len(set(features.NAMES)) == len(features.NAMES) == 26


@test("the features change no base entry: the tables without them are the tables with them, less what they added")
def _():
    with_, sets_with = snap()
    added = copy.deepcopy(features.ADDED)
    features.reset(names=())
    without, sets_without = snap()
    features.reset()
    features.load()
    for t in with_:
        a = added.get({"rule": "classes", "action": "classes"}.get(t, t), {})
        for k, v in without[t].items():
            assert with_[t][k] == v, (t, k)
        assert set(with_[t]) - set(without[t]) <= set(a), t
    assert not set(added.get("config", {})) & set(without["config"])
    for a, b in zip(sets_without, sets_with):
        assert a <= b
    assert snap() == (with_, sets_with)            # and back again, the same


@test("every rule and action a feature file names is classed; its own new actions have words; no emergency is expansion")
def _():
    bad = []
    for n, f in REAL.items():
        src = (ROOT / "brain" / "features" / f"f_{n}.py").read_text(encoding="utf-8")
        for node in ast.walk(ast.parse(src)):
            if isinstance(node, ast.Call) and getattr(node.func, "id", getattr(node.func, "attr", "")) == "Proposal":
                a = node.args[0] if node.args else None
                if isinstance(a, ast.Constant) and a.value not in H.RULE_CLASS:
                    bad.append(f"{n}: rule {a.value} in no class")
                if len(node.args) > 1 and isinstance(node.args[1], ast.Dict):
                    for k, v in zip(node.args[1].keys, node.args[1].values):
                        if getattr(k, "value", None) == "type" and isinstance(v, ast.Constant):
                            if v.value not in H.ACTION_CLASS:
                                bad.append(f"{n}: action {v.value} in no class")
                            elif (features.ADDED.get("classes", {}).get(v.value) == n
                                  and v.value not in overseer_words.SHORT_WORDS):
                                bad.append(f"{n}: action {v.value} has no words")
        bad += [f"{n}: emergency {r} is expansion" for r in f.get("emergency") or ()
                if H.RULE_CLASS.get(r) == H.EXPANSION]
    assert not bad, bad


@test("a fort planned with the real features: none of them fails")
def _():
    m = Memory()
    s = state()
    notes = note_cycle(s, m)
    notes += plan(s, m)[1]
    assert not [x for x in notes if "feature" in x and "failed" in x], notes
    assert not [k for k in m.guard_fails if k.startswith("feature_")], m.guard_fails


# ---- two dummy features ------------------------------------------------------------------------

@test("two dummies: merged into every table, run in their stages, guarded, taken back")
def _():
    features.reset(names=())
    clean = snap()
    bare = plan(state(), Memory())
    with dummies(("one", "gone", "two"), one=ONE, two=TWO):
        assert not features.ERRORS and list(features.FEATURES) == ["one", "two"]
        assert CFG["one_shut_cooldown_ticks"] == 7 and H.RULE_CLASS["one_shut"] == H.ACTION_CLASS["one_act"] == "defence"
        assert overseer_words.short({"type": "one_act"}) == "do the one thing"
        assert planner.AGENDA_THEMES["one_shut"] == "one thing"
        assert digest.normalize({})["one_view"] == {}
        assert planner.emergency and planner.limit_exempt("one_shut") and planner.steer_protected("one_shut")
        assert "one_shut" in base.EMERGENCY and "one_shut" in base.NO_COOLDOWN and planner.limit_exempt("two_grow")
        assert "two_grow" not in base.EMERGENCY
        one, two = sys.modules["features.f_one"], sys.modules["features.f_two"]
        m = Memory()
        s = state()
        props, notes = plan(s, m)
        assert [x[0] for x in one.SEEN] == ["safety", "late", "filter"], one.SEEN
        assert one.SEEN[0][1:] == (planner.abs_tick(s), s["dwarves"]["total"], True, True)
        assert two.ORDER == ["needs", "works"], two.ORDER
        assert props[0].rule == "one_shut" and "one: filtered" in notes
        # two's filter raised after clearing the list: the list is as it was before it
        assert len(props) == len(bare[0]) + 1, (len(props), len(bare[0]))
        assert [n for n in notes if n.startswith("rule feature_two_boom failed (RuntimeError: two broke)")], notes
        assert [n for n in notes if n.startswith("rule feature_two_work failed (1 thing(s)")], notes
        # the memory: its own dict, there and back
        assert {k: m.ext[k] for k in ("one", "two")} == {"one": {"n": 1}, "two": {}}
        assert Memory.from_dict(json.loads(json.dumps(m.to_dict()))).ext == m.ext
        # the hooks
        notes = note_cycle(state(), m)
        assert "one: a cycle" in notes and m.ext["one"]["cycles"] == 1
        record([(props[0], {"ok": False, "error": "no"}), (props[0], {"ok": True})], state(), m)
        assert m.ext["one"]["last"] == ["one_act", True, planner.abs_tick(state())]
        assert m.guard_fails["feature_two_record"]["n"] == 1, m.guard_fails
        assert features.journal(state(), m, CFG) == [{"kind": "one", "text": "hello"}, {"kind": "own", "text": "x"}]
        # switched off: nothing of it runs, and its failure isn't standing any more
        off = dict(CFG, one_on=False, two_on=False)
        m2 = Memory()
        props, notes = plan(state(), m2, off)
        notes = [n for n in notes if "features.f_arrivals" not in n]      # (the dummies' folder has no f_arrivals.py)
        assert dump((props, notes)) == dump(bare) and not {"one", "two"} & set(m2.ext)
        note_cycle(state(), m, off)
        assert "feature_two_record" not in m.guard_fails
        assert features.journal(state(), m, off) == []
    features.reset(names=())
    assert snap() == clean and dump(plan(state(), Memory())) == dump(bare)
    features.reset()
    features.load()


@test("a broken, a clashing, a wrong and an unlisted file are left out and said; the good one still runs")
def _():
    two = TWO.replace('("filter", boom)', '("needs", need)')
    clash = ONE.replace('"name": "one"', '"name": "dup"').replace('"one_on"', '"dup_on"')
    over = 'FEATURE = {"name": "over", "config": {"drink_per_dwarf": 1, "over_on": True}, "classes": {"gates": "expansion"},' \
           ' "words": {"work_order": "x"}, "sections": {"dwarves": {}}, "emergency": ["build"]}'
    features.reset(names=())               # the base alone: the real files' keys aren't there beside the dummies
    before = snap()
    with dummies(("bad", "one", "two", "dup", "over", "none", "gone"), bad="import nosuch_module\n", one=ONE, two=two,
                 dup=clash, over=over, none="X = 1\n", typo="FEATURE = {'name': 'typo'}\n") as d:
        assert list(features.FEATURES) == ["one", "two"]
        e = features.ERRORS
        assert set(e) == {"bad", "dup", "over", "none", "typo"}, e
        assert "nosuch_module" in e["bad"] and "no FEATURE" in e["none"] and "not on the list" in e["typo"]
        assert "taken by the feature one" in e["dup"], e["dup"]
        assert "drink_per_dwarf" in e["over"] and "sections: dwarves is taken by the base" in e["over"], e["over"]
        assert "build is a base rule" in e["over"], e["over"]
        assert "over_on" not in CFG and "dup_on" not in CFG                      # whole or not at all
        assert "feature bad not loaded: ModuleNotFoundError" in d.said()
        props, notes = plan(state(), Memory())
        assert any(p.rule == "one_shut" for p in props)
        import health_check
        said = [n for n in notes if n.startswith("rule feature_bad failed (")]
        assert said and health_check.FAIL_NOTE.match(said[0]), notes
        for k, v in before[0]["config"].items():
            assert CFG[k] == v, k


@test("the checks: a key without the feature's prefix, an unknown stage, class or key, a wrong name")
def _():
    def chk(**kw):
        return " | ".join(features.check("x", {"name": "x", **kw}))
    fn = len
    assert chk() == "" and chk(config={"x_a": 1}, classes={"x_r": "survival"}, rules=[("late", fn)]) == ""
    assert chk(classes={"zz_r": "survival"}, config={"zz_r_cooldown_ticks": 5}) == ""
    assert "doesn't start with x_" in chk(config={"y_a": 1})
    assert "stage" in chk(rules=[("early", fn)]) and "stage" in chk(rules=[("late", None)])
    assert "not survival" in chk(classes={"x_r": "defense"})
    assert "unknown key 'rulez'" in chk(rulez=[]) and "note_cycle is a list" in chk(note_cycle=[])
    assert "in no class" in chk(emergency=["x_r"])
    assert "classed expansion" in chk(emergency=["x_r"], classes={"x_r": "expansion"})
    assert "its name is" in " ".join(features.check("y", {"name": "x"}))
    assert chk(emergency=["gates"] if "gates" in base.EMERGENCY else ["flood"]) == ""      # already so: nothing to say


@test("a feature's memory: over the cap or not JSON-safe, the last good copy is saved; a bad part of a save dropped")
def _():
    m = Memory()
    m.ext = {"one": {"a": 1}, "two": {"b": 2}}
    assert m.to_dict()["ext"] == m.ext
    m.ext["one"]["big"] = "x" * features.EXT_BYTES
    m.ext["two"] = {"b": {1, 2}}
    assert m.to_dict()["ext"] == {"one": {"a": 1}, "two": {"b": 2}}
    assert m.ext["one"]["big"], "the live memory is left alone"
    json.dumps(m.to_dict())
    note_cycle(state(), m)                       # written past the loader: the live memory is what the save holds
    assert m.ext == m.to_dict()["ext"] and m.ext["one"] == {"a": 1} and m.ext["two"] == {"b": 2}, m.ext
    m.ext = {"one": {"a": "x" * (features.EXT_WARN + 10)}}
    assert m.to_dict()["ext"] == m.ext and any("should stay under" in n for n in note_cycle(state(), m))
    back = Memory.from_dict({"ext": {"one": {"a": 1}, "two": [1], "big": {"x": "y" * features.EXT_BYTES}}})
    assert back.ext == {"one": {"a": 1}}
    assert Memory.from_dict({"ext": [1]}).ext == {} and Memory.from_dict({}).ext == {}
    # through the store: in the working kind, text and back
    from tokens import TokenBank
    data = memstore.split(back, TokenBank())
    assert data["working"]["ext"] == {"one": {"a": 1}}
    m3, _bank = memstore.join({k: memstore.decode(k, memstore.encode(k, v, "f")) for k, v in data.items()})
    assert m3.ext == {"one": {"a": 1}}


@test("the same guard as the base's rules: a feature's step on a failed section is held")
def _():
    src = '''
from planner_core import Proposal
def r(s, ctx, proposals, notes):
    if not s["orders"]:
        proposals.append(Proposal("x_r", {"type": "x_a"}, "why", 4))
FEATURE = {"name": "x", "rules": [("needs", r)], "classes": {"x_r": "survival", "x_a": "survival"}}
'''
    with dummies(("x",), x=src):
        s = state()
        s["orders"] = []
        assert any(p.rule == "x_r" for p in plan(s, Memory())[0])
        s = state()
        s["orders"] = {"error": "broke"}
        props, notes = plan(s, Memory())
        assert not any(p.rule == "x_r" for p in props) and "held: x_r read failed section orders" in notes, notes
        assert read_guard.call


@test("a feature file imported first, itself importing planner, is still taken; planner alone loads the features")
def _():
    src = "import planner\nFEATURE = {'name': 'late', 'config': {'late_on': True}}\n"
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "f_late.py").write_text(src, encoding="utf-8")
        for first in ("import features.f_late", "import planner", "import overseer"):
            code = (f"import sys; sys.path.insert(0, {str(ROOT / 'brain')!r})\n"
                    f"import features; features.reset(('late',), {d!r})\n{first}\n"
                    "features.load(); from planner import PLANNER_CONFIG\n"
                    "assert PLANNER_CONFIG['late_on'] is True and not features.ERRORS, features.ERRORS\n")
            r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120)
            assert r.returncode == 0, (first, r.stderr[-600:])


FAILS = '''
from planner_core import Proposal
GOT = []
def shut(s, ctx, proposals, notes):
    proposals.append(Proposal("bk_r", {"type": "bk_a", "on": True}, "the alarm", 0))
def lower(s, ctx, proposals, notes):
    for p in proposals:
        if p.rule == "bk_r":
            p.action["on"], p.priority = False, 9
    proposals.append(Proposal("bk_r", {"type": "bk_a", "n": 2}, "its own step, made before it failed", 1))
    del proposals[0]
    s["no such section"]["x"]
def empty(s, ctx, proposals, notes):
    proposals.append(Proposal("bk_r", {}, "no type", 0))
    proposals.append(Proposal("bk_r", {"type": "bk_a", "n": 3}, None, 0))
def rec(action, reply, memory, now):
    GOT.append(reply["ok"])
FEATURE = {"name": "bk", "rules": [("safety", shut), ("STAGE", lower), ("late", empty)],
           "classes": {"bk_r": "defence", "bk_a": "defence"}, "record": rec}
'''


@test("a rule that fails half way: the others' steps are as they were (a changed one, a dropped one); a filter's own go too")
def _():
    features.reset(names=())
    bare = len(plan(state(), Memory())[0])
    for stage, mine in (("filter", [None]), ("late", [None, 2])):
        with dummies(("bk",), bk=FAILS.replace("STAGE", stage)):
            assert not features.ERRORS, features.ERRORS
            m = Memory()
            props, notes = plan(state(), m)
            got = [p for p in props if p.rule == "bk_r"]
            assert [p.action.get("n") for p in got] == mine, (stage, [vars(p) for p in got])
            assert got[0].action["on"] is True and got[0].priority == 0, vars(got[0])
            assert len(props) == bare + len(mine)
            assert [n for n in notes if n.startswith("rule feature_bk_lower failed (KeyError")], notes
            # a step without an action type or a reason never reaches the dispatch
            assert [n for n in notes if n.startswith("rule feature_bk_empty failed (2 thing(s)")], notes
            # an answer without "ok" is unknown (None), and the hook can read it
            record([(got[0], {"error": "incomplete"}), (got[0], {"ok": True}), (got[0], {"ok": "?"})], state(), m)
            assert sys.modules["features.f_bk"].GOT == [None, True, None]
        features.reset(names=())


@test("a base rule gains no exemption through a feature, whatever class it repeats; a merge that fails changes nothing")
def _():
    rule = next(r for r in sorted(H.RULE_CLASS) if r not in base.NO_COOLDOWN and r not in base.LIMIT_EXEMPT
                and r not in features.ADDED.get("classes", {}))
    for table in ("no_cooldown", "limit_exempt", "emergency"):
        got = features.check("x", {"name": "x", "classes": {rule: H.RULE_CLASS[rule]}, table: [rule]})
        assert any("is a base rule" in b for b in got), (table, got)
    src = '''
class R:
    __name__ = None
    def __call__(self, s, ctx, proposals, notes):
        raise ValueError("x")
FEATURE = {"name": "x", "config": {"x_on": True}, "rules": [("late", R())], "classes": {"x_r": "survival"},
           "no_cooldown": ["x_r"]}
'''
    with dummies(("x",), x=src):
        assert not features.ERRORS and "x_r" in base.NO_COOLDOWN
        assert any("rule feature_x_rule failed" in n for n in plan(state(), Memory())[1])
    real, features._rule = features._rule, lambda *a: 1 / 0
    try:
        with dummies(("x",), x=src):
            assert "x" in features.ERRORS and "x_on" not in CFG and "x_r" not in base.NO_COOLDOWN
            assert "x_r" not in H.RULE_CLASS
            features._rule = real                    # before the real files are loaded again
    finally:
        features._rule = real


@test("a NaN in a feature's memory is no JSON: the last good copy is saved")
def _():
    m = Memory()
    m.ext = {"one": {"a": 1.5}}
    m.to_dict()
    m.ext["one"]["a"] = float("nan")
    assert m.to_dict()["ext"] == {"one": {"a": 1.5}}


@test("a feature's switch can't differ between note_cycle's config and the plan's: effective_config never touches it")
def _():
    from planner_core import effective_config
    import calibrate
    with dummies(("one",), one=ONE):
        assert "one_on" not in planner.ADJUST_BOUNDS
        m = Memory()
        cfg = effective_config({"one_on": 0, "drink_per_dwarf": 9}, calibration=calibrate.values(m))
        assert cfg["one_on"] is CFG["one_on"] is True and cfg["drink_per_dwarf"] == 9


BIG = '''
def rule(s, ctx, proposals, notes):
    m = ctx.memory.ext["big"]
    m["rule"] = m.get("rule", 0) + 1
    if s.get("grow") == "rule":
        m["x"] = "y" * 40000
def cyc(s, memory, cfg):
    memory.ext["big"]["cyc"] = memory.ext["big"].get("cyc", 0) + 1
    if s.get("grow") == "cycle":
        memory.ext["big"]["x"] = {1}
def rec(action, reply, memory, now):
    memory.ext["big"]["last"] = "z" * 40000 if action.get("n") == 2 else action.get("n")
FEATURE = {"name": "big", "rules": [("late", rule)], "note_cycle": cyc, "record": rec}
'''


@test("(cross round) a function that grows its memory past the cap: refused at once, so live and saved never part; said")
def _():
    with dummies(("big",), big=BIG):
        m = Memory()

        def same():
            back = Memory.from_dict(json.loads(json.dumps(m.to_dict()))).ext
            assert back == m.ext, (str(back)[:200], str(m.ext)[:200])
        s = state()
        note_cycle(s, m)
        plan(s, m)
        assert m.ext["big"] == {"cyc": 1, "rule": 1}, m.ext
        same()
        plan(dict(state(), grow="rule"), m)
        assert m.ext["big"] == {"cyc": 1, "rule": 1} and "feature_big_memory" in m.guard_fails
        same()
        notes = note_cycle(dict(state(), grow="cycle"), m)     # says the plan's; its own is refused too
        assert any(n.startswith("rule feature_big_memory failed (ValueError: its memory is 40") for n in notes), notes
        assert m.ext["big"] == {"cyc": 1, "rule": 1} and "JSON" in m.guard_fails["feature_big_memory"]["why"]
        ask = [Proposal("big", {"type": "x", "n": n}, "", 1) for n in (1, 2)]
        record([(p, {"ok": True}) for p in ask], state(), m)
        assert m.ext["big"]["last"] == 1                       # the good answer's update kept, the runaway one not
        same()
        note_cycle(state(), m)
        assert "feature_big_memory" not in m.guard_fails and m.ext["big"]["cyc"] == 2
        # over the contract's 4 KB, under the cap: kept live and saved whole
        m.ext["big"]["y"] = "y" * 9000
        assert any("should stay under" in n for n in note_cycle(state(), m)) and len(m.ext["big"]["y"]) == 9000
        same()


if __name__ == "__main__":
    finish()
