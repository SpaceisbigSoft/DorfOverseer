"""(0.118) The moods read whole by two outside readers, 26 Dec 2026: each finding that held, as a test.

    python tests/test_118_moods_round2.py
"""

from __future__ import annotations

import copy
import re
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

import planner_mood_help as MH  # noqa: E402
import planner_mood_kit as MK  # noqa: E402
import planner_moods as PM  # noqa: E402
import test_109_moodguard as TG  # noqa: E402
from deaths117_util import report  # noqa: E402
from planner import PLANNER_CONFIG as CFG, Memory  # noqa: E402
from planner_core import abs_tick  # noqa: E402

DAY = 1200


def helpers(name):
    """A test file's helpers, from its text: some call finish() when imported."""
    src = (ROOT / "tests" / f"{name}.py").read_text(encoding="utf-8")
    src = re.sub(r"(?m)^finish\(.*\)$|^if __name__ == .*$", "if False:\n    pass", src)
    mod = types.ModuleType(name)
    mod.__file__ = str(ROOT / "tests" / f"{name}.py")
    exec(compile(src, mod.__file__, "exec"), mod.__dict__)              # noqa: S102
    return mod


TH = helpers("test_item4_hospital_stock")


def fort(**stock):
    s = report("c-y253-spring")
    s["orders"] = []
    s["moods"] = {"list": []}
    s["mood_stock"] = {"careful": True, "imports": True, "wool": 0, **{k: 9 for k in MK.STOCK_KEYS.values()}, **stock}
    return s


def made(s, item, memory=None, **who):
    x = dict({"quantity": 1, "flags": [], "avail": {}}, **item)
    s["moods"]["list"] = [{"unit_id": 7, "craft": True, "missing": [x], "workshop": "Masons"}]
    return PM._mood_make(s, x, PM.mood_kind(x), memory or Memory(), CFG, mood={"name": "Urist", "unit_id": 7, **who})


def reserve(s):
    out = []
    PM._mood_reserve_rule(s, Memory(), CFG, out, [])
    return [(p.action.get("recipe") or p.action["type"], p.action.get("amount")) for p in out]


@test("Codex 8, Gemini 2: this mood's animal marked and nobody butchers: a butcher on every day of it; marked four days with a butcher: the next animal")
def _():
    s = fort()
    s["buildings"]["workshops"]["Butchers"] = 1
    s["others_on_map"]["tame_animals"] = 20
    s["herd"]["marked_waiting"] = 1
    s["provisions"] = {"butchery": {"butchers": 0, "corpses": 0, "hides": 0}}
    for days in (1, 5, 13):
        m = Memory()
        m.mood_slaughter = {"7": abs_tick(s) - days * DAY}
        MK.ext(m)["marked_since"] = abs_tick(s) - days * DAY
        acts, why = made(s, {"item": "NONE", "flags": ["bone"]}, m)
        assert why is None and [a["type"] for a, _ in acts] == ["assign_labor"], (days, acts)
    s["provisions"]["butchery"]["butchers"] = 1
    for days, want in ((1, []), (3, []), (5, ["slaughter_one"])):
        m = Memory()
        m.mood_slaughter = {"7": abs_tick(s) - days * DAY}
        MK.ext(m)["marked_since"] = abs_tick(s) - days * DAY
        assert [a["type"] for a, _ in made(s, {"item": "NONE", "flags": ["bone"]}, m)[0]] == want, days
    m = Memory()                                   # the carcass is there: waited for, as before
    m.mood_slaughter = {"7": abs_tick(s) - 5 * DAY}
    s["herd"]["marked_waiting"], s["provisions"]["butchery"]["corpses"] = 0, 1
    assert made(s, {"item": "NONE", "flags": ["bone"]}, m)[0] == []


@test("Codex 9, Gemini 6: raw glass with sand and no fuel: a wood furnace, charcoal from two logs, no more sand; with fuel the glass")
def _():
    s = fort()
    s["supplies"].update(sand_layers=["SAND_TAN"], sand_zones=1, sand_bags=2, empty_bags=3, fuel=0, wood_reach=2)
    s["buildings"]["furnaces"] = {"GlassFurnace": 1, "WoodFurnace": 1}
    glass = {"item": "ROUGH", "material": "green glass"}
    assert [a.get("recipe") for a, _ in made(s, glass)[0]] == ["make_charcoal"]
    del s["buildings"]["furnaces"]["WoodFurnace"]
    assert "WoodFurnace" in str(made(s, glass)[0])
    s["supplies"]["fuel"] = 1
    assert [a.get("recipe") for a, _ in made(s, glass)[0]] == ["raw_green_glass"]
    s["supplies"].update(fuel=0, wood_reach=0)
    assert [a.get("recipe") for a, _ in made(s, glass)[0]] == ["collect_sand"]


@test("Gemini 7, seen in C for 18 of 22 seasons: one part-used plant thread is no thread: the plants are processed; a whole one is woven")
def _():
    s = fort(plant=1)
    s["supplies"].update(thread_kinds={"plant": 1, "silk": 0, "yarn": 0}, thread_short={"plant": 1, "silk": 0, "yarn": 0}, thread_plants=6)
    assert PM._plant_cloth_route(s) == "plants"
    s["supplies"]["thread_short"]["plant"] = 0
    assert PM._plant_cloth_route(s) == "thread"
    s["buildings"]["workshops"]["Loom"] = 1
    assert reserve(s)[0] == ("weave_plant_cloth", 1), reserve(s)


@test("Gemini 5: the yarn kept: shorn first, spun once there is wool, never both in one cycle")
def _():
    s = fort(yarn=0)
    s["buildings"]["workshops"].update(Farmers=1, Loom=1)
    s["supplies"].update(shearable_ready=2, thread_kinds={"plant": 0, "silk": 0, "yarn": 0})
    assert reserve(s)[0][0] == "shear_creature" and "spin_thread" not in dict(reserve(s))
    s["mood_stock"]["wool"] = 1
    s["supplies"]["shearable_ready"] = 0
    assert reserve(s)[0][0] == "spin_thread"


@test("Codex 12, Gemini 10: a caravan is asked for what is lacking: requests of one kind added up, what is on its way taken off, the kit's gap when greater")
def _():
    s = fort()
    gem = {"item": "ROUGH", "quantity": 1, "flags": [], "avail": {}}
    silk = {"item": "CLOTH", "quantity": 3, "flags": ["silk"], "avail": {"job": 1}}
    s["moods"]["list"] = [{"unit_id": 7, "craft": True, "missing": [gem, dict(gem), silk], "workshop": "Masons"},
                          {"unit_id": 8, "craft": True, "missing": [dict(gem)], "workshop": "Masons"}]
    want = {w["key"]: w["count"] for w in PM.mood_trade_wants(s)}
    assert want["ROUGH"] == 3 and want["CLOTH:SILK"] == 2, want
    s["mood_stock"].update(silk=0)
    m = Memory()
    MK.note_cycle(s, m, CFG)
    assert {w["kind"]: w["n"] for w in m.ext["moods"]["wants"]}["CLOTH:SILK"] == 5
    silk["avail"] = {"forbidden_reach": 2, "job": 1}
    assert "CLOTH:SILK" not in {w["key"] for w in PM.mood_trade_wants(s)}


@test("Codex 10: the hospital's 'nothing of that kind' holds three days, not for good")
def _():
    s, m = fort(), Memory()
    m.mood_help = {"hosp_none": {"cloth:silk": MH._hospital_sig(s)}}
    assert MH.hospital_none_skip(s, m, "cloth", "silk")
    s = copy.deepcopy(s)
    s["date"]["tick"] += 3 * DAY
    assert not MH.hospital_none_skip(s, m, "cloth", "silk")


# --- the bridge -------------------------------------------------------------------------------------------------

@test("Codex 5, Gemini 1: a forbidden thing free_items would leave alone is no hope: counted `stuck`; the danger gone, it is one again")
def _():
    TM = helpers("test_moods")
    TM.W.reset()
    t, M = TM.t, TM.M
    lua = TM.LUA
    TM.W.item(TM.ROUGH, "gem", 2, t({"forbid": True}))
    j = TM.job([{"t": TM.ROUGH, "kind": "gem", "q": 1}])
    u = TM.W.unit(5, j)
    was = M.freeable
    M.freeable = lua.eval("function() return false end")
    try:
        a = M.mood_report(j, u)[1].avail
        assert (a.forbidden, a.forbidden_reach, a.stuck) == (1, 0, 1), dict(a)
        M.freeable = was
        M.AVAIL_CACHE = lua.table_from({})
        a = M.mood_report(j, u)[1].avail
        assert (a.forbidden_reach, a.stuck) == (1, None), dict(a)
    finally:
        M.freeable = was


@test("Codex 1: a hospital that can't be read keeps its place on the record and gets its quota back later")
def _():
    need_lua()
    L, W = TH.world()
    W.item("THREAD", 1, "plant")
    T = TH.T
    assert W.env.act_hospital_release(T(L, {"thread": 1, "kind": "plant"})).ok and W.hosp.c.desired_thread == 0
    real = W.hosp.getContents
    W.hosp.getContents = L.eval("function() error('unread') end")
    r = W.env.act_hospital_release(T(L, {"restore": True}))
    assert r.unread == 1 and len(W.site["ai-overseer/hospital-hold"].locs) == 1, dict(r)
    W.hosp.getContents = real
    r = W.env.act_hospital_release(T(L, {"restore": True}))
    assert r.restored == 1 and W.hosp.c.desired_thread == 150000


@test("Codex 2: the cap goes to none and up again while a mood holds the quota: the later one is put back")
def _():
    need_lua()
    L, W = TH.world()
    W.item("THREAD", 1, "plant")
    T = TH.T
    cap = lambda n: W.env.act_hospital_cap(T(L, {"caps": T(L, [T(L, {"id": 4, "thread": n, "cloth": n})])}))      # noqa: E731
    cap(1)
    assert W.env.act_hospital_release(T(L, {"thread": 1, "kind": "plant"})).ok
    cap(0)
    cap(2)
    assert W.hosp.c.desired_thread == 0
    assert W.env.act_hospital_release(T(L, {"restore": True})).ok and W.hosp.c.desired_thread == 30000


@test("Codex 6, Gemini 11: a record that can't be saved forgets the new jobs only: those stopped before go on after the mood")
def _():
    TG.TB.need()
    w = TG.world(left=1000)
    shop = w.W.shop(5, 110, 148, 169)
    first = w.W.job(shop, 71, 2)
    TG.look(w, 2)
    TG.later(w, 250)
    assert first.flags.suspend
    U = w.W.mods["ai-util"]
    put = U.site_put
    U.site_put = w.lua.eval("function() return false end")
    second = w.W.job(shop, 72, 2)
    TG.look(w, 3)
    U.site_put = put
    assert not second.flags.suspend
    w.W.units[TG.MAD].mood = -1
    w.W.look()
    assert not first.flags.suspend


@test("Codex 4, Gemini 9: his doors locked, a piece comes free in the fort he can't walk to now: opened; one that lay there all along: not")
def _():
    TG.TB.need()
    w = TG.world(room=True)
    lacks = lambda n: w.lua.execute("return {{item = 'CLOTH', avail = {enough = false, free = ...}}}", n)      # noqa: E731
    w.W.missing = lacks(1)
    TG.look(w, 2)
    TG.later(w, 250)
    assert TG.guard(w).shut
    TG.look(w, 2)
    assert TG.guard(w).shut
    w.W.missing = lacks(2)
    shut = []
    for _ in range(6):
        TG.look(w)
        shut.append(bool(TG.guard(w).shut))
    assert False in shut, shut          # (118m: shut again at a later count when it still lies out of his reach)


@test("Codex 3: silk put by with a danger near stays put by when a mood wants it; let go once the danger is gone, or when switched off")
def _():
    need_lua()
    TK = helpers("test_118_moods_kinds")
    lua, w, t = TK.world()
    K, M = w["ai-mood-keep"], w["ai-moods"]
    near, safe = w.item("silk", None, t({})), w.item("silk", None, t({}))
    assert K.keep(t({"silk": 2})).kept == 2
    was, M.freeable = M.freeable, lua.eval("function(it) return it.id ~= 1 end")
    w.unit(t({"id": 1, "mood": 0}))
    K.ensure()
    assert near.flags.forbid is True and safe.flags.forbid is False and list(K.ids().keys()) == ["1"]
    M.freeable = was
    K.ensure()
    assert near.flags.forbid is False and not list(K.ids().keys())
    near.flags.forbid, w.site["ai-overseer/mood-keep"] = True, t({"ids": {"1": "silk"}})
    M.freeable = lua.eval("function() return false end")
    w.units = lua.table_from([])
    lua.execute("local W = ... for k in pairs(W.units) do W.units[k] = nil end", w)
    assert K.keep(t({"release": True})).released == 1 and near.flags.forbid is False


@test("Gemini 3, three times in the night: while the surface work is kept near the gates only those trees are counted, as mood_fell marks them")
def _():
    need_lua()
    F = helpers("test_106_moods")
    L, W = F.feat_world()
    W.trees = F.table(L, [{"x": x, "y": 1, "z": 1, "where": "surface"} for x in (20, 30, 60)])
    W.mods["ai-near-gates"] = F.table(L, {"BURROW_NAME": "AI near gates"})
    def near():
        W.env.MEMO = L.table_from({})
        return W.env.stock_report().trees.near
    assert near() == 3
    W.env.df["global"].plotinfo.burrows.list = F.table(L, [{"name": "AI near gates", "units": [1]}])
    W.env.dfhack.burrows.isAssignedTile = L.eval("function(b, p) return p.x == 60 end")
    assert near() == 1
    W.env.dfhack.burrows.isAssignedTile = L.eval("function() return false end")
    assert near() == 0


@test("Gemini 4: the shelter takes the tiles of things he can walk to, none outside the gates")
def _():
    need_lua()
    TM = helpers("test_moods")
    TM.W.reset()
    for x in (3, 150):
        TM.W.item(TM.ROUGH, "gem", x)
    u = TM.W.unit(5, TM.job([{"t": TM.ROUGH, "kind": "gem", "q": 2}]))
    u.mood = 0
    assert [p.x for p in TM.M.mood_tiles(u).values()] == [3]


if __name__ == "__main__":
    sys.exit(finish())
