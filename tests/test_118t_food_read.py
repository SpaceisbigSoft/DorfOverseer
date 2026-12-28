"""(0.118t food) Food and drink read whole by Codex and Gemini.

    python tests/test_118t_food_read.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import harness  # noqa: E402
from harness import test, finish  # noqa: E402

_keep, _end = list(harness.RESULTS), harness.finish
harness.finish = lambda *a: None
import test_113_brew_vessels as B  # noqa: E402
import test_i2_thirst as I  # noqa: E402
import test_r1_g2 as G  # noqa: E402
import test_y1_kitchen_siege as Y  # noqa: E402
harness.finish = _end
harness.RESULTS[:] = _keep

import planner_farms as PF  # noqa: E402
import planner_farms_supply as FS  # noqa: E402
import planner_thirst as PT  # noqa: E402
from planner_core import PLANNER_CONFIG, Memory, Proposal  # noqa: E402

RETRY = PLANNER_CONFIG["thirst_retry_ticks"]


# --- the water that is there ----------------------------------------------------------------

@test("a well over 2/7 of water gives none (26 Dec: 'Well dry' x105 beside two bucket cisterns, 10 of 22 parched)")
def _():
    I.need_lua()
    src = (ROOT / "lua/ai-society-burrows-hospital.lua").read_text(encoding="utf-8")
    depth = re.search(r"^HOSP_WELL_DEPTH = \d+", src, re.M).group(0)
    fn = src[src.index("function well_gives_water(b)"):src.index("-- The nearest drink pile, food pile and well")]
    lua = I.LuaRuntime(unpack_returned_tuples=True)
    gives = lua.execute("""
        xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
        df = {building_type = {}, tiletype = {attrs = {{shape = 1, material = 1}}}, tiletype_shape = {'EMPTY'}, tiletype_material = {'AIR'}}
        dfhack = {buildings = {findAtTile = function() end},
                  maps = {getTileType = function() return 1 end,
                          getTileFlags = function(p) return {flow_size = p.z == 98 and D or 0, liquid_type = false} end}}
        """ + depth + "\n" + fn + """
        return function(d) D = d; return well_gives_water({x1 = 5, y1 = 5, z = 100,
            getBuildStage = function() return 1 end, getMaxBuildStage = function() return 1 end}) end""")
    assert [gives(d) for d in (0, 2, 3, 7)] == [False, False, True, True]


def pond(lua, w, mat="AIR", flow=7, salt=False):
    """A pool of 3 by 3 at level 99, its banks on level 100 where the dwarves walk."""
    lua.globals().WW = w
    env = pond.env
    lua.globals().ENV = env
    lua.execute("""
        local mat, flow, salt = ...
        table.insert(WW.zones, {x1 = 20, x2 = 22, y1 = 20, y2 = 22, z = 99})
        ENV.df.tiletype = {attrs = {{shape = 1, material = 1}}}
        ENV.df.tiletype_material = {mat}
        ENV.dfhack.maps.getTileType = function() return 1 end
        ENV.dfhack.maps.getTileFlags = function(p) return {flow_size = flow, liquid_type = false, water_salt = salt} end
        """, mat, flow, salt)


def pond_row(**kw):
    lua, env, w = I.world()
    pond.env = env
    pond(lua, w, **kw)
    I.dwarf(lua, w, 1, 40000)
    r, by = I.rows(env)
    return r["water_zones"], by[1]["water_group"], by[1]["reason"]


@test("a water zone: reached from the bank a level above the pool; frozen, dry or salt it is no water")
def _():
    I.need_lua()
    assert pond_row() == (1, 1, "unknown"), pond_row()
    for bad in ({"mat": "FROZEN_LIQUID"}, {"flow": 0}, {"salt": True}):
        assert pond_row(**bad) == (0, 0, "no_drink"), (bad, pond_row(**bad))


@test("interrupted two days ago is no reason today: what holds them now is told")
def _():
    I.need_lua()
    for days, want in ((0.5, "interrupted"), (2, "no_drink")):
        lua, env, w = I.world()
        env.df["global"].cur_year_tick = 100000
        now = 300 * 403200 + 100000
        I.dwarf(lua, w, 1, 40000, nm="Urist Mc")
        w.cancels = I.T(lua, [{"text": "Urist Mc cancels Drink: Interrupted by Kea.", "tick": now - int(days * 1200), "n": 1}])
        assert I.rows(env)[1][1]["reason"] == want, (days, I.rows(env)[1][1])


# --- the remedies ---------------------------------------------------------------------------

def run(rows, answers=None, n=1, m=None):
    m, acts, notes = m or Memory(), [], []
    for i in range(n):
        p, notes = G.cycle(G.state(rows, tick=2000 + RETRY * i), m, answers)
        acts += [x.action["type"] for x in p]
    return acts, notes


@test("a Drink job dropped again and again (Well dry x86): looked into, then the player's")
def _():
    r = G.row(1, "cancelled", timer=60000, cancel={"why": "Well dry", "n": 86}, x=83, y=100, z=161)
    acts, notes = run([r], {"thirst_probe": {"ok": True, "acted": 0, "findings": ["nothing found in the way"]}}, 5)
    assert acts == ["thirst_probe"] * PLANNER_CONFIG["g2_thirst_probe_tries"], acts
    assert any(x.startswith("[you] ") for x in notes), notes


@test("no path, with drink in their own walk group: what holds them is looked for, no way is opened to where they are")
def _():
    assert run([G.row(1, "no_path", timer=40000, drink_group=9)])[0] == ["thirst_probe"]
    assert run([G.row(1, "no_path", timer=40000, drink_elsewhere=9)])[0] == ["join_levels"]


@test("a way refused for a danger, or not searched to the end, is asked for again")
def _():
    r = [G.row(1, "no_path", timer=40000, drink_elsewhere=9)]
    join = {"join_levels": {"ok": True, "joined": 0}}
    for no in ({"ok": False, "error": "opened, the way would join the fort to a danger at x5 y5 z100"},
               {"ok": False, "capped": True, "error": "no way to drink found on their level within 40 tiles"}):
        assert run(r, {**join, "thirst_way": no}, 3)[0].count("thirst_way") == 2, no
    never = {"ok": False, "error": "no way to drink found on their level within 40 tiles"}
    assert run(r, {**join, "thirst_way": never}, 3)[0].count("thirst_way") == 1


@test("a second way to the surface holds up nobody's way to drink")
def _():
    ex = PT._existing([Proposal("way_in", {"type": "dig_way_in", "second": True}, "", 5)])
    r = {"id": 1, "reason": "no_path", "timer": 40000}
    assert PT._remedy_old(r, {}, PLANNER_CONFIG, ex)[0] == {"type": "join_levels"}
    ex = PT._existing([Proposal("way_in", {"type": "dig_way_in"}, "", 5)])
    assert PT._remedy_old(r, {}, PLANNER_CONFIG, ex)[0] is None


@test("a patient lying on the floor with sound legs is carried to a bed too (26 Dec: 31 of 37 answers, none carried)")
def _():
    got = {"thirst_patient": {"ok": True, "can_stand": True, "in_bed": False, "resting": False, "give_water_for_them": 0,
                              "give_water_jobs": 0, "carriers": 17, "carriers_free": 3, "buckets_free": 9}}
    m, jobs = Memory(), []
    for i in range(2):
        p, _n = G.cycle(G.state([G.row(1, "injured", timer=52000)], tick=2000 + RETRY * i), m, got)
        jobs += [x.action.get("job") for x in p]
    assert "RECOVER_WOUNDED" in jobs, jobs


# --- barrels and the kitchen ----------------------------------------------------------------

def pots(left, drink=3, held=0, empty=0):
    s = B.f_250(empty, left)
    s["dwarves"]["total"] = 7
    s["stocks"].update(drink=drink, wood=60, boulders=60)
    s["supplies"].update(brewable_plants=left, wood_reach=60)
    s["farms_watch"] = {"barrels_free": empty, "barrels_held": held}
    s["buildings"].setdefault("workshops", {})["Still"] = 1

    class C:
        cfg, memory, citizens = PLANNER_CONFIG, Memory(), 7
    out = []
    FS.containers_rule(s, C, out, [])
    return [p.action["amount"] for p in out]


@test("seven dwarves nearly dry, four brews ordered and every empty barrel a pile's: barrels are made, few as they are")
def _():
    assert pots(4, held=4, empty=4) == [4] and pots(1, held=4, empty=4) == [3]
    assert pots(4, drink=42, held=4, empty=4) == []          # six a head: no haste
    assert pots(4, empty=8) == []                            # barrels for each brew


@test("under two drinks a head the cooks leave the brewable plants alone, many or few")
def _():
    def ban(drink, plants):
        s = B.f_250(4, 0)
        s["dwarves"]["total"] = 7
        s["stocks"].update(drink=drink, prepared_meals=5)
        s["supplies"].update(brewable_plants=plants, brewable_growths=0)
        out = []
        PF._kitchen_rule(s, Memory(), PLANNER_CONFIG, out)
        return any(p.action == {"type": "kitchen_brewables", "ban": True} for p in out)
    assert ban(3, 20) and ban(3, 2) and not ban(30, 20)


@test("cavern plots: a way in named beyond the fort's walls is refused, not sown")
def _():
    I.need_lua()
    TP = Y.provisions()
    lua, env, w = TP.world()
    TP.cave_floor(w, 20, 20, 25, 25)
    for x in range(20, 26):
        for y in range(20, 26):
            w.group[f"{x},{y},80"] = 2
    ask = lambda: TP.py(env.cavern_farm(TP.T(lua, {"at": {"x": 21, "y": 21, "z": 80}, "tiles": 12}), True))
    assert ask().get("rejected") and "not where the citizens can walk" in ask()["error"], ask()
    w.cit_groups = lua.table_from({2: True})
    assert ask()["ok"], ask()


if __name__ == "__main__":
    finish()
