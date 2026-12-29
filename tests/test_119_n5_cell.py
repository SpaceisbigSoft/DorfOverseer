"""(0.119 n5) A killer is kept in his cell. Old fort A, night of 29 Dec 2026, unit 17795: locked in 70 times in two and a half years, out
again by the next look nearly each time (his door unlocked with no write of ours), then two days of waiting anew; after 80 asks a year the
loop brake left him free for 28 days, 16 times; his pile empty for want of haulers, or carried back to the pile that still claimed the barrel.

    python tests/test_119_n5_cell.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, make_test, need_lua  # noqa: E402
import test_119_n4_cell as N  # noqa: E402
import test_i114_killer_cell as K  # noqa: E402
from planner import Memory, PLANNER_CONFIG, Proposal  # noqa: E402

test = make_test()
DAY = 1200
IN, OUT = {"x": 21, "y": 21, "z": 100}, {"x": 10, "y": 10, "z": 100}


def fort(drink=25, food=30, **kw):
    """N.loose, with the real ai-cell-stock over a fort that has one barrel of drink and one lot of meals (0: none)."""
    lua, env, w, u, d = N.loose(**kw)
    src = (ROOT / "lua" / "ai-cell-stock.lua")
    w.fort = lua.table_from({"DRINK": drink, "FOOD": food})
    lua.execute("""local env, w, src = ...
        local old = env.reqscript
        local M = setmetatable({reqscript = function(n) return env.reqscript(n) end, df = env.df, dfhack = env.dfhack}, {__index = _G})
        if src then
            assert(load(src, 'ai-cell-stock', 't', M))()
            M.GAME.sources = function(kind) return w.fort[kind] > 0 and {{it = {id = 9, kind = kind}, units = w.fort[kind]}} or {} end
            M.GAME.move = function(it, at) if w.unmovable then return false end
                w.sets = (w.sets or 0) + 1
                for _, p in ipairs(w.piles) do
                    if at.x >= p.x1 and at.x <= p.x2 and at.y >= p.y1 and at.y <= p.y2 then
                        w.contents[p.id] = w.contents[p.id] or {}
                        table.insert(w.contents[p.id], w.item(it.kind == 'DRINK' and 1 or 2, w.fort[it.kind])) end end
                return true end
            M.GAME.unclaim, M.GAME.told = function() end, function() end
        end
        env.reqscript = function(n) if n == 'ai-cell-stock' then return src and M or error('none') end return old(n) end""",
                env, w, src.read_text(encoding="utf-8") if src.exists() else None)
    w.fed = 0
    return lua, env, w, u, d


def slip(lua, u, d):
    d.door_flags.forbidden, u.pos = False, K.T(lua, OUT)


def inside(u):
    return (u.pos.x, u.pos.y, u.pos.z) == (21, 21, 100)


def tick(env):
    return env.df["global"].cur_year * 403200 + env.df["global"].cur_year_tick


def beat(env, n=100):
    K.advance(env, n)
    env.doors_look(tick(env))


def locked(lua, env, w, u, d):
    K.advance(env, DAY + 10)
    r = K.cell(lua, env, [3])
    assert r["locked"] == ["Dent"] and inside(u) and d.door_flags.forbidden is True, r


@test("lua: an empty pile, no hauler: locked in after a day, not two, and drink and meals stand in it; no door opens for more, no load is ordered")
def _():
    lua, env, w, u, d = fort()
    locked(lua, env, w, u, d)
    r = N.row(env)
    assert r["drink"] == 25 and r["food"] == 30 and r["stocked"] == 1 and w.fed == 0, (r, w.fed)
    w.contents[701] = None                                # all of it gone, months on
    K.advance(env, 60 * DAY)
    assert env.fed_held() == 0 and N.row(env)["drink"] == 25 and d.door_flags.forbidden is True and w.sets == 4 and w.fed == 0


@test("lua: out of his locked cell, his door unlocked: back in it in the same beat; what it looked like is kept")
def _():
    lua, env, w, u, d = fort()
    locked(lua, env, w, u, d)
    K.advance(env, 300)
    slip(lua, u, d)
    beat(env)
    assert inside(u) and d.door_flags.forbidden is True, (u.pos.x, d.door_flags.forbidden)
    r = N.row(env)
    assert r["locked"] is True and r["slips"] == 1 and r["slip"]["by"] == "not the AI" and r["slip"]["after"] == 400, r
    assert len(list(env.state().cells["3"].doors)) == 1


@test("lua: the moment is wrong when he slips (a patient): left where he is; well again he is taken in at the next ask, with no days of waiting")
def _():
    lua, env, w, u, d = fort()
    locked(lua, env, w, u, d)
    slip(lua, u, d)
    w.care = "hospital"
    beat(env)
    assert not inside(u) and N.row(env)["move_error"] == "he is in a hospital" and N.row(env)["idle"] is True
    w.care = None
    K.advance(env, DAY + 10)
    assert not N.row(env).get("idle") and K.cell(lua, env, [3])["locked"] == ["Dent"] and inside(u)


@test("lua: a room that loses him four times in three days is given up for another, and he is locked into that by the same action; nowhere to go: set back each time, the fifth too")
def _():
    for other in (True, False):
        lua, env, w, u, d = fort()
        locked(lua, env, w, u, d)
        for _i in range(4):
            slip(lua, u, d)
            beat(env, 200)
            assert inside(u)
        if other:
            d2 = N.second(lua, w, 1)
            assert N.row(env)["leaks"] is True
            r = K.cell(lua, env, [3])
            assert r["locked"] == ["Dent"] and u.pos.x == 31 and d2.door_flags.forbidden is True and d.door_flags.forbidden is False, r
            K.cell(lua, env, [3])                         # its pile made, and filled
            K.cell(lua, env, [3])
            assert N.row(env)["drink"] == 25 and N.row(env)["slips"] == 4
        else:
            assert not N.row(env).get("leaks")
            n = w.moves
            for _i in range(6):                           # the fifth, the sixth...: in again each time
                slip(lua, u, d)
                beat(env)
                assert inside(u) and d.door_flags.forbidden is True
            assert w.moves == n + 6


@test("lua: raging in his locked cell with an empty pile: it is filled all the same, no door opens")
def _():
    lua, env, w, u, d = fort()
    locked(lua, env, w, u, d)
    w.contents[701] = None
    N.rage(lua, env, u)
    u.counters2.thirst_timer = 21000
    K.advance(env, DAY)
    env.fed_held()
    assert N.row(env)["drink"] == 25 and d.door_flags.forbidden is True


@test("lua: nothing to set down, or it will not move: as before (the haulers, the let-out at 20000), said why; no meals: let out hungry, no door opened for haulers")
def _():
    lua, env, w, u, d = fort()
    w.unmovable = True
    locked(lua, env, w, u, d)
    assert "would not move" in N.row(env)["stock_error"]
    u.counters2.thirst_timer = 21000
    env.fed_held()
    assert d.door_flags.forbidden is False and N.row(env)["out"] is True
    lua, env, w, u, d = fort(food=0)
    lua.execute("local env = ...; env.fort_meals = function() return 5 end", env)
    locked(lua, env, w, u, d)
    K.advance(env, 4 * DAY)
    assert not K.cell(lua, env, [3]).get("stocking") and d.door_flags.forbidden is True
    u.counters2.hunger_timer = env.HUNGER_OUT + 10
    env.fed_held()
    assert N.row(env)["out"] is True


@test("lua: switched off: as 0.119 n4 did it; the brain puts the save right")
def _():
    lua, env, w, u, d = fort()
    env.cell(K.T(lua, {"units": [3], "sure": True, "hold": False}), False)
    K.advance(env, DAY + 10)
    assert not K.cell(lua, env, [3])["locked"] and K.py(env.report())["hold_off"] is True
    K.advance(env, DAY)
    assert K.cell(lua, env, [3])["locked"] == ["Dent"] and not w.sets
    slip(lua, u, d)
    beat(env)
    assert not inside(u) and not N.row(env).get("locked")
    s = K.state([K.krow(5, "Dent", ago=5 * DAY)], cells=[K.empty_cell(5, drink=5, food=5)])
    assert not K.run(s, Memory())[0]
    s["killers"]["hold_off"] = True
    assert K.run(s, Memory())[0]
    import planner_killers as PK
    props: list = []
    PK._killer_rule(N.state(), dict(PLANNER_CONFIG, cell_hold_on=False), props, [], Memory())
    assert props[0].action["hold"] is False


@test("lua: the barrel is off the list of the pile it came from; the smallest that is enough; the book says who set it down")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    got = lua.execute("""local src = ...
        local function vec(t) return setmetatable({erase = function(_, i) table.remove(t, i + 1) end}, {__len = function() return #t end, __index = function(_, i) return t[i + 1] end}) end
        local st = {container_item_id = vec{5, 9, 7}, container_type = vec{1, 2, 3}, container_x = vec{1, 2, 3}, container_y = vec{1, 2, 3}}
        local got = {}
        local env = setmetatable({df = {global = {world = {buildings = {other = {STOCKPILE = {{id = 1, storage = st}}}}}}}, xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end,
            dfhack = {items = {moveToGround = function(it, p) got.at = p.x .. ',' .. p.y got.it = it.id return true end}},
            reqscript = function(n) if n == 'ai-store-watch' then return {hand = function(it, how) got.how = how end} end
                return {home_group = function() end, FILL = {free = function() return {} end, sources = function() return {{it = {id = 4}, units = 60}, {it = {id = 9}, units = 12}, {it = {id = 3}, units = 2}} end}} end},
            {__index = _G})
        assert(load(src, 'ai-cell-stock', 't', env))()
        local out = env.fill({{kind = 'DRINK', b = {id = 2, x1 = 20, y1 = 21, z = 1}}})
        got.n, got.left, got.second, got.xs = out.DRINK, #st.container_item_id, st.container_item_id[1], #st.container_x
        return got""", (ROOT / "lua" / "ai-cell-stock.lua").read_text(encoding="utf-8"))
    got = dict(got)
    assert got == {"at": "20,21", "it": 9, "how": "set", "n": 12, "left": 2, "second": 7, "xs": 2}, got


@test("brain: 80 asks in a year do not leave a killer free for 28 days; switched off: the brake as before")
def _():
    import planner_core_refusals as CR
    p = Proposal("killer", {"type": "killer_cell", "units": [3]}, "x", 1)
    m = Memory()
    m.action_log = {CR.refusal_key(p): [10 ** 6 - i * 100 for i in range(500)]}
    assert CR._loop_count(m, p, 10 ** 6) is None
    CR.PLANNER_CONFIG["cell_hold_on"] = False
    try:
        assert CR._loop_count(m, p, 10 ** 6)
    finally:
        CR.PLANNER_CONFIG["cell_hold_on"] = True


@test("brain: a slip is said the first three times, then at each doubling; what keeps him out once")
def _():
    m, said = Memory(), []
    for n in range(1, 30):
        said += [x for x in K.run(N.state(slips=n, slip={"after": 400, "by": "not the AI", "job": "none"}), m)[1] if "got out of his locked cell" in x]
    assert len(said) == 6 and "opened by: not the AI" in said[0], said
    said = [x for _i in range(3) for x in K.run(N.state(move_error="he is held"), Memory() if _i == 0 else m)[1] if "not in his cell yet: he is held" in x]
    assert len(said) == 2, said


@test("brain: a chronic case taken in at a tantrum stays 28 days, not one look; one with a cell is not convicted")
def _():
    t = {"id": 41, "name": "Raging", "year": 5, "stress": "unhappy", "now": False, "ticks": [], "unmet": [], "posts": []}
    for days, stay in ((2, True), (30, False)):
        s = K.state([], cells=[K.empty_cell(41, days=days, drink=5, food=5)], tantrums=[t])
        cells = K.run(s, Memory())[0]
        assert any(41 not in p.action["units"] for p in cells) != stay, (days, [p.action for p in cells])
    from planner_tantrums import _convict_blockers
    for lock in (41, 7):
        s = {"settings": {}, "killers": {"cells": [{"unit_id": lock}]}}
        assert ("has a cell of the AI's" in _convict_blockers(s, dict(PLANNER_CONFIG), t)) == (lock == 41)


def mate(lua, w, at=IN):
    return w.unit(K.T(lua, {"id": 8, "name": "Urist", "citizen": True, "pos": at}))


@test("lua: out of it though his door reads locked: back in; the moment wrong: tried again by the watch until he is in, no brain asked")
def _():
    lua, env, w, u, d = fort()
    locked(lua, env, w, u, d)
    u.pos = K.T(lua, OUT)
    beat(env)
    assert inside(u) and d.door_flags.forbidden is True and N.row(env)["slips"] == 1
    other = mate(lua, w)
    slip(lua, u, d)
    for _i in range(8):
        beat(env)
        assert not inside(u) and not N.row(env).get("locked")
    other.pos = K.T(lua, {"x": 1, "y": 1, "z": 100})
    for _i in range(7):
        beat(env)
    assert inside(u) and d.door_flags.forbidden is True


@test("lua: one of the fort's own locked in with him: opened until he is alone, then locked again; no beast opens it")
def _():
    lua, env, w, u, d = fort()
    locked(lua, env, w, u, d)
    pet = w.unit(K.T(lua, {"id": 9, "name": "Cat", "pos": IN}))
    beat(env)
    assert d.door_flags.forbidden is True
    pet.pos = K.T(lua, OUT)
    other = mate(lua, w)
    beat(env)
    assert d.door_flags.forbidden is False and not N.row(env).get("locked") and not N.row(env).get("slips")
    other.pos = K.T(lua, OUT)
    for _i in range(7):
        beat(env)
    assert d.door_flags.forbidden is True and N.row(env)["locked"] is True


def floor(lua, env, w, tiles, stairs=()):
    """What can be walked on level 100 beside the cell; everything else is rock."""
    w.walk = lua.table_from({f"{x},{y}": 2 if (x, y) in stairs else 1 for x, y in tiles})
    lua.execute("""local env, w = ...
        env.df.tiletype_shape = setmetatable({}, {__index = function(_, k) return k end})
        env.dfhack.maps.getWalkableGroup = function(p) return w.walk[p.x .. ',' .. p.y] and 1 or 0 end
        env.df.tiletype.attrs[3] = {shape = 'STAIR_UPDOWN'}
        local old = env.dfhack.maps.getTileType
        env.dfhack.maps.getTileType = function(x, y, z) if w.walk[x .. ',' .. y] == 2 then return 3 end return old(x, y, z) end""", env, w)


@test("lua: a neighbour whose only way out is a door on the cell's rim, or one in the doorway, is not shut in; with a stair on his side it is locked")
def _():
    side = {(x, y) for x in (24, 25) for y in (20, 21, 22)}
    for at, stairs, shut in (((25, 21), (), False), ((25, 21), {(24, 20)}, True), ((23, 21), (), False), ((40, 40), (), True),
                             ((24, 22), {(24, 20), "two"}, False)):        # (two spaces at one door, the open fort the other)
        lua, env, w, u, d = fort()
        floor(lua, env, w, {(24, 20), (24, 22)} if "two" in stairs else side, {p for p in stairs if p != "two"} if stairs else stairs)
        mate(lua, w, {"x": at[0], "y": at[1], "z": 100})
        K.advance(env, DAY + 10)
        r = K.cell(lua, env, [3])
        assert (d.door_flags.forbidden is True) == shut == bool(r["locked"]), (at, stairs, r)


@test("lua: another room, but he can't be moved now (a patient, the move refused): the old one stays locked, he in it")
def _():
    for how in ("care", "stuck"):
        lua, env, w, u, d = fort()
        locked(lua, env, w, u, d)
        for _i in range(4):
            slip(lua, u, d)
            beat(env)
        N.second(lua, w, 1)
        w[how] = "hospital" if how == "care" else True
        r = K.cell(lua, env, [3])
        assert inside(u) and d.door_flags.forbidden is True and N.row(env)["locked"] is True and env.state().cells["3"].zone == 500, (how, r)


@test("lua: into the other room with its pile made and filled before anybody could let him out for thirst")
def _():
    lua, env, w, u, d = fort()
    locked(lua, env, w, u, d)
    for _i in range(4):
        slip(lua, u, d)
        beat(env)
    N.second(lua, w, 1)
    K.cell(lua, env, [3])
    r = N.row(env)
    assert u.pos.x == 31 and r["locked"] is True and r["drink"] == 25, r


@test("lua: four escapes in three days count wherever the first of them lies")
def _():
    lua, env, w, u, d = fort()
    locked(lua, env, w, u, d)
    N.second(lua, w, 1)
    for n, gap in enumerate((100, 2900, 400, 400, 400)):
        slip(lua, u, d)
        beat(env, gap)
        assert bool(N.row(env).get("leaks")) == (n >= 4), n


@test("lua: the drink gone an hour after the meals were set down: filled again, no door opened; what failed is tried again after the gap, across a load of the save")
def _():
    lua, env, w, u, d = fort()
    locked(lua, env, w, u, d)
    K.advance(env, 4 * DAY)
    env.state().cells["3"].stock_at = tick(env)
    w.contents[701] = lua.table_from([w.item(2, 5)])
    r = K.cell(lua, env, [3])
    assert not r.get("stocking") and d.door_flags.forbidden is True and N.row(env)["drink"] == 25, r
    # nothing to be had, tried in vain, and then a barrel comes within the gap: the door stays shut, it is set down at the next try
    w.contents[701], w.fort["DRINK"] = None, 0
    env.fed_held()
    at = env.state().cells["3"].stock_at
    assert at == tick(env) and N.row(env)["stock_error"]
    env.state().cells["3"].stock_error = None
    w.fort["DRINK"] = 25
    K.advance(env, 100)
    K.cell(lua, env, [3])
    assert d.door_flags.forbidden is True


@test("lua: what a failed try leaves in the books is saved by the watch, or every beat would look through all the piles again")
def _():
    lua, env, w, u, d = fort(food=0)
    locked(lua, env, w, u, d)
    lua.execute("""local env, w = ...; local old = env.dfhack.persistent.saveSiteData
        env.dfhack.persistent.saveSiteData = function(k, v) w.saves = (w.saves or 0) + 1 return old(k, v) end""", env, w)
    K.advance(env, 700)
    w.saves = 0
    env.fed_held()
    assert w.saves == 1
    env.fed_held()
    assert w.saves == 1


@test("brain: no meals to be had for a locked cell with drink: not asked for every cycle")
def _():
    c = dict(K.empty_cell(5, locked=True), drink=20)
    s = K.state([K.krow(5, "Dent", ago=5 * DAY)], cells=[c])
    assert K.run(s, Memory())[0]
    c["no_meals"] = True
    assert not K.run(s, Memory())[0]


@test("brain: the 28 days hold when a tantrum of his leaves the year, or he is on no list; not for the law, a werebeast or a vampire")
def _():
    t = {"id": 41, "name": "Raging", "year": 2, "stress": "unhappy", "now": False, "ticks": [], "unmet": [], "posts": []}
    def kept(rows, tant, **kw):
        cells = K.run(K.state(rows, cells=[K.empty_cell(41, days=2, **dict({"drink": 5, "food": 5}, **kw))], tantrums=tant), Memory())[0]
        return not any(41 not in p.action["units"] for p in cells)
    assert kept([], [t]) and kept([], [])
    assert not kept([K.krow(41, "Raging", kind="werebeast", people=0)], [t]) and not kept([K.krow(41, "Raging", law=True)], [t]) and not kept([], [], foodless=True)


if __name__ == "__main__":
    finish()
