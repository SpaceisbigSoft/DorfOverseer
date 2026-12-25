"""(0.110 3.5) Works that finish: lua/ai-feat-works_finish.lua, brain/features/f_works_finish.py, on what the night of
24 Dec did: C's irrigation dug 220 days, then "the plug waits: a workshop in the way at x116 y165"; B's 290 days at
"digging" with 35 tiles left.

    python tests/test_110_dig_works.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, make_test, test  # noqa: E402

import planner  # noqa: E402,F401
import features  # noqa: E402
from effects import dig_works as E  # noqa: E402
from features import f_works_finish as F  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import PLANNER_CONFIG, TICKS_PER_DAY  # noqa: E402

CFG = dict(PLANNER_CONFIG, **F.CONFIG)
NOW = 10 ** 8


def state(left=35, stage="digging", mode=True, first=(), **row):
    return {"civ_alert": False, "labor": {"miners": 8, "picks": 9}, "dwarves": {"total": 90},
            "stocks": {"drink": 900, "prepared_meals": 900}, "dig_crew": {"waiting": 40, "reach": 30},
            "works_finish": {"mode": mode, "tiles": 88, "first": list(first)},
            "waterworks": {"works": {"irrigation": dict({"kind": "irrigation", "stage": stage, "dig_left": left}, **row)}, "refused": {}}}


def ask(s, m, now=NOW, **cfg):
    m.ext.setdefault("works_finish", {})
    ps, notes = [], []
    F.finish_rule(s, NS(cfg=dict(CFG, **cfg), memory=m, now=now), ps, notes)
    return [p.action for p in ps], notes


@test("brain: B's irrigation: after a week with no tile dug it is said in one line and dug before all else; a tile dug, and its clock begins anew")
def _():
    m = Memory()
    assert ask(state(), m) == ([], [])
    acts, notes = ask(state(), m, NOW + 7 * TICKS_PER_DAY)
    assert acts == [{"type": "works_mode", "on": True, "first": ["irrigation"]}], acts
    assert notes == ["the muddied farm level: digging, 35 left, nothing moved for 7 days: no miner has taken its tiles"], notes
    assert ask(state(first=["irrigation"]), m, NOW + 8 * TICKS_PER_DAY)[0] == [], "told once"
    acts, notes = ask(state(left=34, first=["irrigation"]), m, NOW + 9 * TICKS_PER_DAY)
    assert acts == [{"type": "works_mode", "on": True, "first": []}] and notes == []


@test("brain: the blocker by name: the alarm, no pick, food, a mark taken off, a part nobody has, what the bridge says; one journal line at 28 days")
def _():
    def why(**kw):
        s = state(**{k: v for k, v in kw.items() if k in ("left", "stage", "why", "dig_again", "build_wait", "build_left", "floodgates_free", "shut")})
        s.update({k: v for k, v in kw.items() if k in ("civ_alert", "labor", "stocks", "dig_crew")})
        return F.works(s, CFG)[0]["blocker"]
    assert "alarm" in why(civ_alert=True) and "pick" in why(labor={"miners": 2, "picks": 0}) and "short" in why(stocks={"drink": 1, "prepared_meals": 9})
    assert "mark off 4" in why(dig_again=4) and "reach" in why(dig_crew={"waiting": 5, "reach": 0})
    assert why(stage="building", build_wait=["Floodgate", "Lever"], build_left=2, floodgates_free=0) == "no floodgate free for it"
    assert why(stage="building", build_wait=["Lever"], build_left=1) == "nobody has built its lever"
    assert why(stage="held", why="a workshop in the way at x116 y165") == "a workshop in the way at x116 y165"
    assert F.works(state(stage="done"), CFG) == [] == F.works({"waterworks": {"works": []}}, CFG)
    m = Memory()
    ask(state(), m)
    s = state()
    ask(s, m, NOW + 28 * TICKS_PER_DAY)
    got = F.journal(s, m)
    assert len(got) == 1 and got[0]["days"] == 28 and F.journal(s, m) == [], got


@test("brain: a well, the cistern, the way into the cavern and the stair each have their line; a section not read keeps its clock")
def _():
    def s(**kw):
        return {"civ_alert": False, "labor": {"miners": 2, "picks": 2}, "dwarves": {"total": 9}, "stocks": {"drink": 900, "prepared_meals": 900},
                "projects": {"open": [{"id": 89, "kind": "well", "phase": "dig", "dig": {"dug": 49, "total": 59}},
                                      {"id": 90, "kind": "storage", "phase": "dig", "dig": {"dug": 0, "total": 9}}]},
                "water": {"cistern_status": {"stage": "digging", "dig_left": 12}}, "cavern_way": {"state": "hatch_building"},
                "descent": {"state": "working", "steps": 4, "steps_done": 1}, **kw}
    rows = {r["id"]: (r["stage"], r["left"], r["blocker"]) for r in F.works(s(), CFG)}
    assert rows == {"well:89": ("dig", 10, "no miner has taken its tiles"), "cistern": ("digging", 12, "no miner has taken its tiles"),
                    "cavern_way": ("hatch_building", None, "its hatch is not built"), "descent": ("working", 3, "no miner has taken its tiles")}, rows
    m = Memory()
    ask(s(), m)
    ask(s(water={"error": "x"}), m, NOW + 5 * TICKS_PER_DAY)
    assert any(n.startswith("the cistern: digging, 12 left, nothing moved for 9 days") for n in ask(s(), m, NOW + 9 * TICKS_PER_DAY)[1])


@test("brain: the switch: told to the game once, an older script only gets the lines, off takes it back; the feature is loaded; the effect is a tile dug")
def _():
    assert ask(state(mode=False), Memory())[0] == [{"type": "works_mode", "on": True, "first": []}]
    s = state()
    del s["works_finish"]
    assert ask(s, Memory())[0] == []
    ps = []
    F.off(state(), None, ps, [])
    assert ps[0].action == {"type": "works_mode", "on": False}
    features.load()
    assert "works_finish" in features.FEATURES, features.ERRORS
    a = {"first": ["irrigation"]}
    assert E.tiles_fall(state(), state(left=30), a, {}) is True and E.tiles_fall(state(), state(), a, {}) is False
    assert E.tiles_fall(state(), {}, a, {}) is None and E.tiles_fall(state(), state(), {"first": []}, {}) is None


@test("brain: a work given up behind a room of the fort's own is planned again after three days, its ground kept free now; off: the old wait")
def _():
    from planner_water import _waterworks_rule
    import planner_water as PW
    was = PW.irrigation_wanted
    PW.irrigation_wanted = lambda *a, **k: "more fields are wanted"
    try:
        def asked(why, days, on):
            s = state()
            s.update(date={"year": 255, "tick": 50000}, waterworks={"works": {}, "refused": {"irrigation": {
                "tick": 255 * 403200 + 50000 - days * TICKS_PER_DAY, "why": why, "retired": 1}}})
            s["settings"] = {}
            ps = []
            _waterworks_rule(s, Memory(), dict(CFG, works_finish_on=on, young_fort_days=0), ps, [])
            return any(p.action.get("kind") == "irrigation" for p in ps)
        w = "retired: the plug waited 14 days on a workshop in the way: given up"
        assert asked(w, 4, True) and not asked(w, 1, True) and not asked("retired: it leaked", 4, True)
        assert not asked(w, 4, False)
    finally:
        PW.irrigation_wanted = was


try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None

lua_test = make_test(before=lambda: LuaRuntime is not None)

WORLD = r"""
local src = ...
G = {site = {}, tick = 5000, reads = 0}
G.works = {irrigation = {stage = 'digging', plan = {tiles = {{x = 10, y = 10, z = 5}, {x = 11, y = 10, z = 5}, {x = 12, y = 10, z = 5}},
    gate = {x = 12, y = 11, z = 5}, lever = {x = 30, y = 30, z = 7}, plug = {x = 12, y = 12, z = 5},
    builds = {{x = 40, y = 40, z = 6, text = 'ga(3x2)', kind = 'Bridge'}}}},
  moat = {stage = 'retired', plan = {tiles = {{x = 90, y = 90, z = 5}}}}}
local env = setmetatable({}, {__index = _G})
local mods
mods = {
  ['ai-util'] = {site_get = function(k, d) return G.site[k] or d end, site_put = function(k, v) if G.full then return false end G.site[k] = v return true end,
                 abs_tick = function() return G.tick end},
  ['ai-waterworks'] = {load_state = function() G.reads = G.reads + 1 if G.broken then error('x') end return {works = G.works} end},
  ['ai-builder'] = {cistern_data = function() return G.cis end},
  ['ai-cavern-way'] = {SITE_KEY = 'way', plan_cells = function(p) return p.cells end},
  ['ai-descent'] = {SITE_KEY = 'des'},
  ['ai-lake-cistern'] = {HALF = 1, load_state = function() return G.lake or {} end, boxes = function() return {{x1 = 1, y1 = 1, x2 = 2, y2 = 2, z = 1}} end}}
env.reqscript = function(n) return mods[n] or error(n) end
assert(load(src, 'works', 't', env))()
E = env
"""


def world():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(WORLD, (ROOT / "lua" / "ai-feat-works_finish.lua").read_text(encoding="utf-8"))
    return lua, lua.globals().G, lua.globals().E


@lua_test("lua: every tile of a work under way is its own, a retired one's is free; off: none is, and nothing is read")
def _():
    lua, G, E_ = world()
    assert E_.at(10, 10, 5) is None and G.reads == 0 and dict(E_.section()) == {"mode": False} and len(E_.boxes()) == 0
    assert lua.eval("E.act({on = true, first = {'irrigation'}})").ok
    got = [E_.at(*t) for t in ((10, 10, 5), (12, 11, 5), (12, 12, 5), (30, 30, 7), (42, 41, 6), (90, 90, 5), (13, 10, 5), (10, 10, 6))]
    assert got == ["irrigation"] * 5 + [None] * 3, got
    assert G.reads == 1 and E_.rank(10, 10, 5) == 1 and E_.rank(1, 1, 1) is None
    lua.execute("G.works.irrigation.stage = 'retired'")
    assert E_.at(10, 10, 5) == "irrigation"
    E_.forget()                                                      # (ai-waterworks save_state)
    assert E_.at(10, 10, 5) is None
    lua.execute("G.broken = true; E.forget()")
    assert list(E_.section().unread.values()) == ["waterworks"] and E_.at(10, 10, 5) is None


@lua_test("lua: the boxes hold every tile and one of rock round it, few for a room; the cistern, the way and the stair too")
def _():
    lua, G, E_ = world()
    lua.execute("""G.cis = {stage = 'dig', plan = {cistern = {x1 = 50, y1 = 50, x2 = 54, y2 = 54, z = 3}, tunnel_path = {{x = 55, y = 52}, {x = 56, y = 52}},
        floodgate = {x = 55, y = 52}, plug = {x = 57, y = 52}, well = {x = 52, y = 52, z = 6}, lever = {x = 60, y = 60}}}
        G.site.way = {plan = {cells = {{x = 70, y = 70, z = 9}, {x = 70, y = 70, z = 8}}}} G.site.des = {x = 80, y = 80, z_start = 9}
        E.act({on = true})""")
    at = E_.at
    assert at(50, 50, 3) == at(57, 52, 3) == at(52, 52, 5) == at(60, 60, 6) == "cistern" and at(70, 70, 8) == "cavern_way" and at(80, 80, 7) == "descent"
    b = [(x.x1, x.y1, x.x2, x.y2, x.z) for x in E_.boxes().values()]
    assert (49, 49, 55, 52, 3) in b or (49, 49, 55, 55, 3) in b or len([x for x in b if x[4] == 3]) <= 4, b
    for x, y, z in ((50, 50, 3), (49, 49, 3), (58, 53, 3), (9, 9, 5), (13, 13, 5)):
        assert any(q[0] <= x <= q[2] and q[1] <= y <= q[3] and q[4] == z for q in b), (x, y, z)
    assert len(b) < 25 and (1, 1, 2, 2, 1) in b, len(b)


@lua_test("lua: the sealed cistern by the lake has its tiles too, dug first when it stands (Gemini's review)")
def _():
    lua, G, E_ = world()
    lua.execute("""G.lake = {stage = 'dig', plan = {x = 20, y = 20, zr = 2, zw = 5, tunnel = {{x = 22, y = 20}}, stair = {x = 21, y = 20}}}
        E.act({on = true, first = {'lake_cistern'}})""")
    assert [E_.at(*t) for t in ((19, 21, 2), (22, 20, 2), (20, 20, 4), (21, 20, 5), (23, 23, 2))] == ["lake_cistern"] * 4 + [None]
    assert E_.rank(19, 21, 2) == 1
    lua.execute("G.lake.stage = 'capped'; E.forget()")
    assert E_.at(19, 21, 2) is None


@lua_test("lua: a mark the game took off a work's tile is put back at its next step, and told in the report; off: as before, for the magma hall alone")
def _():
    import test_waterworks as W_
    for on in (True, False):
        env, W = W_.irrigation_world()
        env.marks_again = lambda: on
        W_.step(env, "irrigation")
        W_.step(env, "irrigation")
        p = W.saved["ai-overseer/waterworks"].works.irrigation.plan
        W_.LUA.globals().P_, W_.LUA.globals().W_ = p, W
        W_.LUA.execute("for i, c in ipairs(P_.dig) do if i > 2 then W_.set(c.x, c.y, c.z, {designated = true}) end end")
        n = len(W.designated)
        assert "left to dig" in W_.step(env, "irrigation").error
        assert len(W.designated) - n == (2 if on else 0), (on, len(W.designated) - n)
        assert env.report().works.irrigation.dig_again == (2 if on else None)


@lua_test("lua: C's workshop: neither the builder's searches nor the shop search take a work's tile; the record not saved is said")
def _():
    import re
    lua, G, E_ = world()
    src = (ROOT / "lua" / "ai-builder.lua").read_text(encoding="utf-8")
    fns = src[src.index("function tile_taken("):src.index("-- (13c) The rest of the builder lives")]
    fns = fns[:fns.rindex("end\n") + 4]
    lua.execute("""local s = ...
        B = setmetatable({building_at = function() return false end, zone_types = function() return {} end,
            reqscript = function(n) return n == 'ai-feat-works_finish' and E or error(n) end}, {__index = _G})
        assert(load(s, 'b', 't', B))()""", fns)
    assert not lua.eval("B.tile_taken(12, 12, 5)")
    lua.eval("E.act({on = true})")
    assert lua.eval("B.tile_taken(12, 12, 5)") and not lua.eval("B.tile_taken(12, 14, 5)")
    assert len(lua.eval("B.add_work_boxes({})")) > 2
    for f, n in (("ai-builder-projects", 1), ("ai-builder-projects-start", 1), ("ai-builder-farms", 2), ("ai-builder-surface", 1), ("ai-builder-landmarks", 1)):
        assert len(re.findall(r"add_work_boxes\(", (ROOT / "lua" / f"{f}.lua").read_text(encoding="utf-8"))) == n, f
    assert "if not out.occupied and on_work(x, y, z) then out.occupied = true end" in (ROOT / "lua" / "ai-siege.lua").read_text(encoding="utf-8")
    lua.execute("G.full = true")
    assert not lua.eval("E.act({on = false})").ok and lua.eval("E.act({})").rejected


if __name__ == "__main__":
    sys.exit(finish())
