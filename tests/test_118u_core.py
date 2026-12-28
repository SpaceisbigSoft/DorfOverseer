"""(0.118u) What Codex and Gemini found in the joined evening, core: each checked against the code first.

    python tests/test_118u_core.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402
from harness import finish, test  # noqa: E402

_keep, _end = list(harness.RESULTS), harness.finish
harness.finish = lambda *a: None
import test_110_world_mandates as WM  # noqa: E402
import test_112_dress_metal as DM  # noqa: E402
import test_118d_bait_alone as T  # noqa: E402
import test_118q_crafts_ends as CE  # noqa: E402
import test_118s_crafts_readers as CR  # noqa: E402
import test_disposal_census as DC  # noqa: E402
import test_i2_thirst as I  # noqa: E402
import test_r47_welfare as TW  # noqa: E402
harness.finish = _end
harness.RESULTS[:] = _keep

import planner_bait_leave as BL  # noqa: E402
import planner_bolts as BO  # noqa: E402
from bridge import Bridge  # noqa: E402
from planner_core import Memory  # noqa: E402


def pool(at, floor=None):
    """A pool of 3 by 3 at level 99 under open air; the walk groups by tile; `floor`: rock over it at level 100."""
    lua, env, w = I.world()
    w.zgroup[100] = 0
    lua.execute("""
        local W, ENV, at, floor = ...
        table.insert(W.zones, {x1 = 20, x2 = 22, y1 = 20, y2 = 22, z = 99})
        for k, g in pairs(at) do W.gmap[k] = g end
        local function wet(p) return p.z == 99 and p.x >= 20 and p.x <= 22 and p.y >= 20 and p.y <= 22 end
        ENV.df.tiletype = {attrs = {{shape = 1, material = 1}, {shape = 2, material = 1}}}
        ENV.df.tiletype_material, ENV.df.tiletype_shape = {'AIR'}, {'EMPTY', 'FLOOR'}
        ENV.dfhack.maps.getTileType = function(p)
            return p.z == 100 and not floor and wet({x = p.x, y = p.y, z = 99}) and 1 or 2 end
        ENV.dfhack.maps.getTileFlags = function(p) return {flow_size = wet(p) and 7 or 0, liquid_type = false} end
        """, w, env, lua.table_from(at), floor)
    I.dwarf(lua, w, 1, 40000)
    r, by = I.rows(env)
    return r["water_zones"], by[1]["water_group"]


@test("thirst: water is in reach of who stands beside it, not of a room over the pool's roof, nor of one behind a wall")
def _():
    I.need_lua()
    dwarf = {"10,10,100": 5}
    assert pool({**dwarf, "19,20,100": 5}) == (1, 1), "the bank, a level above"
    assert pool({**dwarf, "23,21,99": 5}) == (1, 1), "the shore, on its level"
    assert pool({**dwarf, "21,21,100": 5}, floor=True) == (1, 0), "a room over it, a floor between"
    assert pool({**dwarf, "19,20,100": 5}, floor=True) == (1, 0), "and beside that floor"


@test("thirst: one who stands and walks is no patient for a job once dropped as injured; who lies, or is not known to stand, is")
def _():
    I.need_lua()
    lua, env, _w = I.world()
    c = lambda **f: env.classify(I.T(lua, {"drink_group": 5, "cancel": {"why": "Too injured"}, **f}))  # noqa: E731
    assert (c(can_stand=True), c(can_stand=True, lying=True), c(), c(can_stand=False)) == ("cancelled", "injured", "injured", "injured")


@test("bait: the squads let at a beast are not called back within the quarter day, long unseen or not")
def _():
    m, t = T.memory(), 100 * T.DAY
    go = lambda rows, at: len(T.run(T.state(rows), m, now=t + at)[0])  # noqa: E731
    assert [go([T.ROW], 0), go([], 250), go([], BL.AGAIN), go([T.ROW], BL.AGAIN + 1)] == [0, 1, 1, 1]
    assert go([T.ROW], 250 + BL.AGAIN) == 0


@test("a soldier's piece kept back far outside (ai-gear-far) is no dead enemy's: it is not melted")
def _():
    lua, env = DC.world()
    why = lua.eval("""function(env, kept, id)
        env.UTIL.site_get = function(k, d) return kept and k == 'ai-overseer/gear-far' and {ids = {['77']= 1}} or d end
        local it = {id = id, flags = {forbid = true, foreign = true, on_ground = true}, pos = {x = 30, y = 60, z = 10}}
        return (env.UTIL.forbidden_reason(it, {race = 1, cistern = {}, corpse_tiles = {}, in_stockpile = function() return false end},
                                          'ARMOR', 30, 60, 10))
    end""")
    assert (why(env, False, 77), why(env, True, 77), why(env, True, 78)) == ("other_dead", "ai", "other_dead")


@test("barony: a child picked by the same first name does not stay picked")
def _():
    W, env, G, _b = WM.meeting()
    d = getattr(env.df, "global").game.main_interface.diplomacy
    d.selecting_land_holder_position = True
    G.words = W.LUA.table_from({"Urist903": W.LUA.table_from([W.LUA.table_from([10, 10])])})
    G.on_click = lambda: d.land_holder_assigned_hfid.__setitem__(0, 999)           # (none of those it may be)
    r = env.answer_meeting(W.LUA.table_from({"barony": True}))
    assert r.step == "scrolled" and d.land_holder_assigned_hfid[0] == -1, (dict(r), d.land_holder_assigned_hfid[0])


@test("bolts nobody can be given are no fight's: what is made for want of them is not the range's")
def _():
    s = DM.fort(iron=40)
    g = s["military"]["gear"]
    m, need = Memory(), 10 * (DM.CFG["bolts_per_soldier"] - int(BO._n(DM.CFG, "bolts_practice_per_soldier")))
    g.update(bolts=need + 50, forges=1)
    ask = lambda: BO._thrifty(s, g, DM.CFG, m, 10, [("bone_bolts", 2, {}, "of bone bolts")], g["bars"], 5, False)[2]  # noqa: E731
    assert ask() is True
    m.ext["bolt_idle"] = {"low": need, "was": need}
    assert ask() is False


@test("the save's memory asked for twice: the old single table of the first answer is not lost with the second")
def _():
    U, old = {"unread": True}, {"fort": "a#1", "memory": {}}
    b = Bridge.__new__(Bridge)
    left = [{"kinds": {"working": U}, "legacy": old}, {"kinds": {"working": {"fort": "a#1", "text": "a"}}}]
    b._load_memory = lambda: left.pop(0)
    got = b.load_memory()
    assert got["legacy"] == old and got["kinds"]["working"]["text"] == "a"


@test("zoo: the beasts on show all tame, no other is tamed for the show")
def _():
    assert CE.zoo(watch={"shown": 1, "shown_tame": 0}) and not CE.zoo(watch={"shown": 1, "shown_tame": 1})


@test("zoo: a beast whose cage lies in the store again takes no place on show; one being built does")
def _():
    for flags, want in (("in_building", (1, 1)), ("in_job", (1, 0)), ("other", (0, 0))):
        lua, w = CR.zoo()
        w.site["ai-overseer/zoo-shown"] = lua.eval("{1}")
        lua.execute("local f = ...; W.env.dfhack.units.getContainer = function() return {flags = {[f] = true}} end", flags)
        rep = w.mods["zoo"].FEATURE.sections.zoo_watch()
        assert (rep.asked, rep.shown) == want, (flags, dict(rep))


@test("a tomb of two empty coffins: the one he can be carried to is told of, whatever the order")
def _():
    if not TW.need_lua():
        return
    lua, env, w = TW.lua_world()
    state_of = lua.eval("""function(env, W, shut)
        local list = {}
        for i = 1, 2 do
            list[i] = {centerx = i, centery = 1, z = 1, contained_items = {}, getType = function() return 'Coffin' end,
                       getBuildStage = function() return 1 end, getMaxBuildStage = function() return 1 end}
            W.unreach[i .. ',1,1'] = i == shut or nil
        end
        env.df.global.world.buildings.other.ZONE_TOMB = {{assigned_unit_id = 4, contained_buildings = list}}
        return env.tomb_state_of({unit_id = 4, pos = {x = 5, y = 5, z = 1}})
    end""")
    assert state_of(env, w, 1) == state_of(env, w, 2) == ("empty", True), (state_of(env, w, 1), state_of(env, w, 2))


if __name__ == "__main__":
    finish()
