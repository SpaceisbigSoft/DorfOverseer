"""(0.111, 4.3) Heirs for the last masters, and a fort whose own civilisation is gone (brain/planner_heirs.py,
planner_homeland.py, lua/ai-feat-world.lua).

    python tests/test_111_world_heirs.py
"""
from __future__ import annotations

import copy
import json
import gzip
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

from planner import PLANNER_CONFIG, Memory  # noqa: E402
from planner_core import TICKS_PER_DAY as DAY, TICKS_PER_YEAR as YEAR, abs_tick  # noqa: E402
import planner_bench_crew as BC  # noqa: E402
import planner_heirs as HE  # noqa: E402
import planner_homeland as HO  # noqa: E402
import planner_migrant_calls as CALLS  # noqa: E402

CFG = dict(PLANNER_CONFIG)
B = json.loads(gzip.decompress((ROOT / "tests/fixtures/f1072/a-y254-autumn.json.gz").read_bytes()))


def fort(days=0, trades=None, home=None):
    s = copy.deepcopy(B)
    t = abs_tick(s) + days * DAY
    s["date"].update(year=t // YEAR, tick=t % YEAR)
    if trades is not None:
        s["heirs"] = {"year": 257, "trades": {k: {"n": sum(1 for lv, _l in v if lv >= 3), "top": [
            {"id": i, "name": f"{k} {i}", "level": lv, **({"left": left} if left is not None else {})}
            for i, (lv, left) in enumerate(v)]} for k, v in trades.items()}}
    if home is not None:
        s["homeland"] = {"civ": 300, "sites": 3, "people": home, "read": True}
    return s


@test("the only smith, an old mason whose pupils know nothing: wanted; two good cooks, or no weaver at all: not")
def _():
    s = fort(trades={"smith": [(12, None), (1, None)], "mason": [(9, 2), (2, None)], "cook": [(9, None), (4, None)], "weaver": [(1, None)],
                     "broker": [(8, 3), (5, None), (4, None)]})
    m = HE.missing(s, CFG)
    assert set(m) == {"smith", "mason"} and "the only one" in m["smith"] and "old" in m["mason"], m
    assert HE.missing(s, dict(CFG, heirs_on=False)) == {}
    s["dwarves"]["total"] = 20
    assert HE.missing(s, CFG) == {}
    # alone in the world: two behind each
    s, mem = fort(trades={"cook": [(9, None), (4, None)], "smith": [(9, None), (4, None), (3, None)]}), Memory()
    mem.ext["homeland"] = {"state": "silent"}
    assert set(HE.missing(s, CFG, mem)) == {"cook"}


@test("said when it begins, journalled when he is taught; the second doctor once a year")
def _():
    from types import SimpleNamespace as NS
    m, one = Memory(), {"doctor": [(7, None), (1, None)], "smith": [(12, None)]}
    s = fort(trades=one)
    assert len(HE.note_cycle(s, m, CFG)) == 2 and HE.note_cycle(s, m, CFG) == []
    ps = []
    ctx = NS(memory=m, cfg=CFG, now=abs_tick(s))
    HE.heirs_rule(s, ctx, ps, [])
    assert [p.action["job"] for p in ps] == ["DIAGNOSE"]
    HE.record(ps[0].action, {"ok": True}, m, abs_tick(s))
    ps = []
    HE.heirs_rule(s, ctx, ps, [])
    ctx.now += 300 * DAY
    HE.heirs_rule(s, ctx, ps, [])
    assert not ps
    ctx.now += 50 * DAY
    HE.heirs_rule(s, ctx, ps, [])
    assert len(ps) == 1
    HE.note_cycle(fort(trades={"doctor": [(7, None), (4, None)], "smith": [(2, None)]}), m, CFG)
    log = HE.journal(s, m)
    assert [(e["trade"], e["step"]) for e in log] == [("doctor", "wanted"), ("smith", "wanted"), ("doctor", "taught"), ("smith", "lost")], log
    assert HE.journal(s, m) == [] and HE.crew(s, m, CFG, "smith", 3) == 0


@test("a pupil stands beside the last smith at the benches while there is smith's work, and not without")
def _():
    s = fort(trades={"smith": [(12, None)]})
    s["bench_crew"] = {"want": {t: 0 for t in BC.TRADES}, "members": []}
    s["orders"] = [{"jobs": {"labor": "FORGE_ARMOR", "n": 2, "working": 1}}]
    s["labor"]["waiting"] = []
    s["dwarves"].update(total=99, adults=95, in_squads=30)
    m = Memory()
    before = BC.crew_wanted(s, m, CFG)
    HE.note_cycle(s, m, CFG)
    now = BC.crew_wanted(s, m, CFG)
    assert before is not None and before["smith"] < 2 and now["smith"] == 2, (before, now)
    s["orders"] = []
    assert BC.crew_wanted(s, m, CFG)["smith"] < 2


def life(days, m, home, own_left=None, here=False, read=True):
    s = fort(days, home=home)
    s["trade"]["depot"] = True
    m.outside = {"own_read": read, "own_here": here, **({"own_left": own_left} if own_left is not None else {})}
    return HO.note_cycle(s, m, CFG), m


@test("a dead homeland: said once, after two reads 56 days apart; no wave is called of it; heard of again, taken back")
def _():
    m = Memory()
    assert life(0, m, 0)[0] == [] and life(28, m, 0)[0] == []
    said, _m = life(60, m, 0)
    assert len(said) == 1 and "dead" in said[0] and HO.alone(m, CFG) == "gone" and m.outside["homeless"]
    assert not CALLS.call_window(m.outside, abs_tick(fort(60)), CFG)[0]
    assert life(90, m, 0)[0] == [] and HO.alone(m, dict(CFG, homeland_on=False)) is None
    assert life(100, m, 350)[0] and HO.alone(m, CFG) is None and "homeless" not in m.outside
    assert [e["state"] for e in HO.journal({}, m)] == ["gone", None]


@test("two autumns without a caravan from home: silent; not where there was no depot, nor unread, nor with one here")
def _():
    m, t0 = Memory(), abs_tick(fort())
    life(0, m, 400, own_left=t0)
    assert life(600, m, 400, own_left=t0)[0] == []
    assert life(701, m, 400, own_left=t0)[0] and HO.alone(m, CFG) == "silent"
    assert CALLS.call_window(m.outside, abs_tick(fort(701)), CFG)[1] != "nobody is left of the fort's own civilisation to come"
    assert life(705, m, 400, own_left=t0, here=True)[0] and HO.alone(m, CFG) is None
    m = Memory()
    for d in range(0, 1000, 100):
        life(d, m, 400, read=False)
    assert HO.alone(m, CFG) is None


@test("the bridge: the best three of a trade, his last years from DF's own book, soldiers told; the souls at home counted, not our own")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    from lua_modules_util import module_src
    lua = LuaRuntime(unpack_returned_tuples=True)
    env = lua.execute(r"""
local src = ...
local T = {now = 1000}
local function u(id, smith, old, squad) return {id = id, s = {[1] = smith}, hist_figure_id = old and id or -1, old = old, military = {squad_id = squad or -1}, child = id == 9} end
local us = {u(1, 12, 259), u(2, 4, 400, 7), u(3, 1), u(4, 2), u(9, 15)}
local env = setmetatable({T = T}, {__index = _G})
env.reqscript = function() return {abs_tick = function() return T.now end, name_of_raw = function(x) return 'n' .. x.id end} end
local function z(t) return setmetatable({}, {__index = function(_, i) return t[i + 1] end, __len = function() return #t end}) end
env.df = {job_skill = {FORGE_WEAPON = 1}, historical_figure = {find = function(id) for _, x in ipairs(us) do if x.id == id then return {old_year = x.old} end end end},
  global = {cur_year = 257, plotinfo = {civ_id = 300, site_id = 50}, world = {world_data = {sites = {
    {id = 50, civ_id = 300, resident_count = 99}, {id = 51, civ_id = 300, resident_count = 40},
    {id = 52, civ_id = 300, resident_count = 0, populace = {nemesis = {1, 2}, inhabitants = {{count = 5}}}}, {id = 53, civ_id = 7, resident_count = 900}}}}}}
env.dfhack = {df2utf = function(x) return x end, units = {getCitizens = function() return us end, isChild = function(x) return x.child end, isBaby = function() return false end,
  getNominalSkill = function(x, id) return x.s[id] or 0 end}}
assert(load(src, 'ai-feat-world', 't', env))()
return env
""", (ROOT / "lua/ai-feat-world.lua").read_text(encoding="utf-8"))
    h = env.FEATURE.sections.heirs().trades.smith
    assert [h.top[i].id for i in (1, 2, 3)] == [1, 2, 4] and h.n == 2, [dict(h.top[i]) for i in (1, 2, 3)]
    assert h.top[1].left == 2 and h.top[2].left is None and h.top[2].soldier is True
    home = env.FEATURE.sections.homeland()
    assert home.sites == 2 and home.people == 47 and home.read is True, dict(home)


if __name__ == "__main__":
    finish()
