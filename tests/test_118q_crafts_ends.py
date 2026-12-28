"""(0.118q crafts, 6.6, 9.3, 9.4) A scholar's term cut short is no try, the beast on show is tamed, a dyed coat is seen as dyed.

    python tests/test_118q_crafts_ends.py
"""

from __future__ import annotations

import sys
import types
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402


def borrowed(name):
    """The made-up fort of an older test file, without its tests."""
    src = (ROOT / "tests" / f"{name}.py").read_text(encoding="utf-8").replace("\nfinish()", "\n")
    m = types.ModuleType(name)
    m.__file__ = str(ROOT / "tests" / f"{name}.py")
    exec(compile(src.replace("from harness import finish, need_lua, test", "from harness import need_lua\ntest = lambda words: (lambda f: f)"),
                 name, "exec"), m.__dict__)
    return m


T = borrowed("test_111_openfort_study")
T.WORLD = T.WORLD.replace("return ({['ai-util'] = U,", "return ({['ai-paper'] = {doing = function() return W.doing end}, ['ai-util'] = U,")
from planner import record  # noqa: E402
from planner_core import PLANNER_CONFIG, Memory, Proposal  # noqa: E402
import planner_zoo as Z  # noqa: E402

DAY = 1200


def term(f, days):
    """One term, called back by an enemy after `days` (None: run to its end)."""
    p = T.asked(f)
    assert p and not p[0].action.get("release"), p
    record([(p[0], {"ok": True, "members": 1})], f.norm, f.m)
    f.s["taverns"]["study"] = {"n": 1, "last": f.now()}
    f.pass_days(14 if days is None else days)
    if days is not None:
        f.s["civ_alert"] = True
        p = T.asked(f)
        assert p[0].action.get("release"), p
        record([(p[0], {"ok": True, "released": 1})], f.norm, f.m)
        f.s["civ_alert"] = False
    f.s["taverns"]["study"]["n"] = 0


@test("fort B, 257-259: a term an enemy ended after five days is no try, and the next begins two weeks later, not a season")
def _():
    f = T.fort()
    term(f, 5)
    assert not T.asked(f), "not at once: the enemy may come again"
    f.pass_days(10)
    assert not T.asked(f)
    f.pass_days(5)
    term(f, 3)
    f.pass_days(15)
    for _i in range(3):
        term(f, None)
        f.pass_days(75)
    assert T.asked(f), ("two cut short and three whole ones are not four", f.m.ext["taverns"])
    term(f, None)
    f.pass_days(75)
    assert not T.asked(f), "four whole ones without a work: a year's rest"


@test("a term nearly over when it is called back counts as one")
def _():
    f = T.fort()
    term(f, 12)
    f.pass_days(20)
    assert not T.asked(f)
    assert f.m.ext["taverns"]["study"]["terms"] == 1


@test("the bridge: the scholar called back early may study again; one whose time was up rests; what they did is told")
def _():
    need_lua()
    lua, w = T.world()
    w.doing = "PonderTopic"
    w.M.study_term(lua.eval("{max = 1, days = 14}"))
    w.now += 3 * DAY
    assert w.M.tend().did.PonderTopic == 1
    assert w.M.study_term(lua.eval("{release = true}")).released == 1
    w.now += 14 * DAY
    assert list(w.M.study_term(lua.eval("{max = 1, days = 14}")).studying.values()) == ["dwarf 1"]
    w.now += 15 * DAY
    w.M.tend()
    assert list(w.M.study_term(lua.eval("{max = 1, days = 14}")).studying.values()) == ["dwarf 2"]


def zoo(husbandry=0, before=(), herd=None, watch=None, **cfg):
    s = {"date": {"year": 257, "tick": 238507}, "dwarves": {"adults": 78}, "stocks": {"food": 9000, "drink": 900},
         "zoo_watch": {"grounds": 1, "stale": 0, "orders": 0, "beasts": 0, "asked": 1, "shown": 1, **(watch or {})},
         "herd": {"tame": 23, "tameable": 1, "tameable_kinds": [{"name": "COATI", "n": 1}], "trainers": 76, **(herd or {})}}
    m, ps = Memory(), list(before)
    m.ext = {"zoo": {}}
    Z.rule(s, NS(memory=m, cfg={**PLANNER_CONFIG, **cfg}, citizens=95, traits={"husbandry": husbandry}, rules={}, now=0), ps, [])
    return [p for p in ps if p.rule == "tame_wild"]


@test("fort B's coati, on show since autumn 257, in a fort of middling Husbandry: the trainers tame it, one a call")
def _():
    p = zoo()
    assert [x.action for x in p] == [{"type": "tame_wild", "max": 1}], p


@test("not before it stands in the hall, nor with nobody to train, a full herd, in a fort of few animals, twice, or switched off")
def _():
    assert not zoo(watch={"shown": 0})
    assert not zoo(herd={"tameable": 0})
    assert not zoo(herd={"trainers": 0})
    assert not zoo(herd={"tame": 5000})
    assert not zoo(husbandry=-60)
    assert not zoo(husbandry=80), "a high fort's own rule (planner_husbandry) does it"
    assert not zoo(zoo_tame_shown_on=False)
    mine = Proposal("tame_wild", {"type": "tame_wild", "max": 2}, "t", 6)
    assert zoo(before=[mine]) == [mine]


@test("a garment is dyed when DF says so (isDyed), whatever its improvements show")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    src = (ROOT / "lua" / "ai-feat-crafts.lua").read_text(encoding="utf-8")
    lua = LuaRuntime(unpack_returned_tuples=True)
    n = lua.execute("return function(src) " + r"""
      local function it(t) t.flags = {in_inventory = true}; t.improvements = t.improvements or {}; return t end
      local other = {STATUE = {}, TOOL = {}, TOY = {}, HELM = {}, PANTS = {}, GLOVES = {}, SHOES = {}, ARMOR = {
        it{isDyed = function() return true end}, it{isDyed = function() return false end},
        it{improvements = {{dye = {mat_type = 419}}}}, it{improvements = {{dye = {mat_type = -1}}}}}}
      local env = setmetatable({}, {__index = _G})
      env.df = {global = {world = {items = {other = other}}}}
      env.dfhack = {items = {getHolderUnit = function() return {} end}}
      env.reqscript = function() return {} end
      assert(load(src, 'crafts', 't', env))()
      return env.used({}).dyed_worn
    """ + " end")(src)
    assert n == 2, n


finish()
