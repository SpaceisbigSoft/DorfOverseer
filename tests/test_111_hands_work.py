"""(0.111 hands) A hauling crew, crafter and farmhand, no smoothing masons; a squad's month of work; the shop's dry waste;
the refuse order lost with a save. Evidence: B's first game on 0.110 and the rot-haul probes, 25 Dec 2026.

    python tests/test_111_hands_work.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
from lua_modules_util import whole_src  # noqa: E402
import test_110_orders_crew as OC  # noqa: E402
import test_110_health_bodies as HB  # noqa: E402
import test_r99_bodies_dump as RD  # noqa: E402
import planner_bench_crew as C  # noqa: E402
from features import f_health as FH  # noqa: E402
from planner_core import Memory, PLANNER_CONFIG as CFG, abs_tick  # noqa: E402

ALL = {t: 0 for t in (*C.TRADES, "hauler")}


def fort(day, jobs, want=None, haul=(0, 0), **kw):
    s = OC.fort(day, jobs, **kw)
    s["bench_crew"]["want"] = dict(ALL, **(want or {}))
    s["hauling"] = {"backlog": {"waiting": haul[0], "taken": 9, "by": {}}, "haulers": {"idle_any": haul[1], "any": 25, "civilians": 29}}
    return s


def crew(s, m, cfg=CFG):
    out = []
    C.crew_rule(s, NS(memory=m, cfg=cfg, traits={}, citizens=99), out, [])
    return {k: v for k, v in out[0].action.items() if k in ALL and v} if out else None


@test("brain: B's 127 haul jobs and no free hauler: two dwarves only haul after two days; let go a fortnight after it ends")
def _():
    m = Memory()
    assert crew(fort(100, {}, haul=(127, 0), civ=29), m) is None
    assert crew(fort(102, {}, haul=(127, 0), civ=29), m) == {"hauler": 2}
    assert crew(fort(103, {}, {"hauler": 2}, haul=(50, 3), civ=29), m) is None, "some free again: they stay"
    assert crew(fort(104, {}, {"hauler": 2}, haul=(3, 9), civ=29), m) is None
    assert crew(fort(118, {}, {"hauler": 2}, haul=(3, 9), civ=29), m) == {"hauler": 1}
    m = Memory()
    crew(fort(100, {}, haul=(127, 0), civ=10), m)
    assert crew(fort(105, {}, haul=(127, 0), civ=10), m) is None, "a small fort: everybody hauls"
    off = {**CFG, "orders_haulers_on": False}
    assert crew(fort(105, {}, {"hauler": 2}, haul=(127, 0)), Memory(), off) == {}


@test("brain: 2,984 tiles to smooth ask for no mason; the wooden bolts and the milking get hands, the longest waiting first")
def _():
    m = Memory()
    smooth = {"labor": {"adults": 29, "waiting": [{"labor": "STONECUTTER", "jobs": 2984}]}}
    for d in (100, 103):
        assert crew(fort(d, {}, civ=29, **smooth), m) is None
    m = Memory()
    crew(fort(100, {"WOOD_CRAFT": (1, 0)}, civ=29), m)
    jobs = {lab: (2, 0) for lab in ("COOK", "SMELT", "STONE_CARVER", "WEAVER", "WOOD_CRAFT", "MILK")}
    crew(fort(101, jobs, civ=29), m)
    got = crew(fort(104, jobs, civ=29), m)
    assert got["cook"] == got["crafter"] == 1 and sum(got.values()) == 3, got
    got = crew(fort(104, jobs, civ=29), m, {**CFG, "orders_crew_more_on": False})
    assert got == {"cook": 1, "mason": 1, "weaver": 1}, got


@test("lua: the crew's hauler hauls and nothing else, the least skilled; a mason holds no smoothing")
def _():
    G, E, act, _lua = OC.world()
    assert act(hauler=1).ok
    who = int(G.who().replace("hauler", ""))
    assert who not in (3, 4, 5, 6, 7, 8, 9) and "HAUL_ITEM" in G.labs(who) and "COOK" not in G.labs(who), G.who()
    act(mason=1)
    who = int(G.who().replace("mason", ""))
    assert "STONE_CARVER" in G.labs(who) and "STONECUTTER" not in G.labs(who), G.labs(who)


ROOMS = r"""
G.rooms = {{id = 50, squad_room_info = {{squad_id = 1, mode = {whole = 14}}, {squad_id = 2, mode = {whole = 14}}}},
           {id = 51, squad_room_info = {{squad_id = 1, mode = {whole = 4}}}}}
G.squads, G.routine = {[1] = {id = 1}, [2] = {id = 2}}, {'Ready', 'Constant training'}
E.GAME.squad = function(id) return G.squads[id] end
E.GAME.squads = function() return {} end
E.GAME.routine = function(sq) return G.routine[sq.id] end
E.GAME.rooms = function() return G.rooms end
E.GAME.use = function(s, z, w)
    for _, b in ipairs(G.rooms) do for i = 1, #b.squad_room_info do local r = b.squad_room_info[i]
        if b.id == z and r and r.squad_id == s then r.mode.whole = w end end end
end
"""


@test("lua: a squad on Ready lends its drill room, its gear stays; given back once it trains again or at a halt")
def _():
    G, E, _act, lua = OC.world()
    lua.execute(ROOMS)
    use = lambda i=1: G.rooms[1].squad_room_info[i].mode.whole          # noqa: E731
    free = lambda i: E.act_free(lua.table_from({"squad_id": i}))         # noqa: E731
    assert free(2).rejected and free(9).rejected
    assert free(1).ok and use() == 12 and use(2) == 14 and G.rooms[2].squad_room_info[1].mode.whole == 4
    assert E.freed(1, 50) and not E.freed(1, 51) and not E.freed(2, 50) and free(1).rejected
    E.ensure()
    assert use() == 12 and list(E.section().freed.values()) == [1]
    G.routine[1] = "Constant training"
    E.ensure()
    assert use() == 14 and not E.freed(1, 50)
    G.routine[1] = "Ready"
    free(1)
    G.halted = True
    E.ensure()
    assert use() == 14


@test("brain: the room is lent only for a turn of work, with the switch (off); not to a squad that rests")
def _():
    m, on = OC.army(), {**CFG, "orders_turns_work_on": True}
    s = OC.war()
    assert "work" not in OC.turn(s, m)[0].action
    p = OC.turn(s, m, cfg=on)[0]
    assert p.action["work"] is True
    C.record(p.action, {"ok": True}, m, abs_tick(s))
    k = p.action["squad_id"]
    s = OC.war(201)
    s["bench_crew"].update(ready={"n": 0}, freed=[])
    for q in s["military"]["squads"][:3]:
        q["routine"] = "Ready"
    assert [q.action for q in OC.turn(s, m, cfg=on) if q.rule == "bench_free"] == [{"type": "bench_free", "squad_id": k}]
    assert not [q for q in OC.turn(s, m) if q.rule == "bench_free"]
    s["bench_crew"]["freed"] = [k]
    assert not [q for q in OC.turn(s, m, cfg=on) if q.rule == "bench_free"]


@test("brain: the refuse order lost with an older save is switched on again; a player's own word stands")
def _():
    s, m = RD.st(), Memory()
    s["unattended"] = True
    now = abs_tick(s)
    m.last_fired["disposal_outside"] = now - 60 * 1200
    assert "disposal_outside" in RD.disposal(s, m)[0]
    m.last_fired["disposal_outside"] = now - 1200
    assert "disposal_outside" not in RD.disposal(s, m)[0], "not twice in two days"
    m.last_fired["disposal_outside"] = now - 60 * 1200
    m.ext["disposal"] = {"seen_on": {"gather_refuse_outside": now - 30 * 1200}}
    s["unattended"] = False
    assert "disposal_outside" not in RD.disposal(s, m)[0], "seen on, then off, with a player there"
    m.ext["disposal"] = {}
    assert "disposal_outside" in RD.disposal(s, m)[0], "never seen on: lost, not refused"
    old = dict(CFG)
    try:
        RD.CFG["disposal_again_on"] = False
        s["unattended"] = True
        assert "disposal_outside" not in RD.disposal(s, m)[0]
    finally:
        RD.CFG.clear()
        RD.CFG.update(old)


@test("brain: the bridge is told the days of a shop's waste once, an older one nothing new")
def _():
    base = {"on": True, "days": 14, "indoor_days": 3, "marked": 0}

    def told(**b):
        out = []
        FH.bodies_rule({"bodies": {**base, **b}}, NS(cfg=dict(CFG), memory=Memory(), now=1), out, [])
        return [p.action for p in out if p.rule == "bodies_mode"]
    assert told() == [] and told(dry_days=3) == []
    assert told(dry_days=0) == [{"type": "bodies_mode", "on": True, "days": 14, "indoor_days": 3, "dry_days": 3}]


@test("lua: a shop's skulls crumble after 3 days, not 14; a bone there, a skull on the ground, one in a mood's shop don't; 0 days: as before")
def _():
    for dry, gone in ((3, True), (0, False)):
        env, w, _s, add, clear, lua = HB.world()
        lua.execute("""function mkshop(mood) return {getType = function() return 2 end, jobs = mood and {{job_type = 2}} or {}} end""")
        shop, moody = lua.globals().mkshop(False), lua.globals().mkshop(True)
        env.mode(lua.table_from({"on": True, "days": 14, "indoor_days": 3, "dry_days": dry}))
        add(1, "CORPSEPIECE", 5, part="skull", dump=True, on_ground=False, shop=shop)
        add(2, "CORPSEPIECE", 5, part="skull", dump=True)
        add(3, "CORPSEPIECE", 5, part="skull", dump=True, on_ground=False, shop=moody)
        assert env.report().dry_days == dry
        w.now += 2 * 1200
        clear(days=14, indoor_days=3)
        assert not w.gone[1]
        w.now += 1200
        assert env.report().rot == int(gone)
        clear(days=14, indoor_days=3)
        assert bool(w.gone[1]) is gone and not w.gone[2] and not w.gone[3]


@test("lua: whose work bolts and crafts are, by what they are made of")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    src = whole_src("ai-labor.lua")
    a, b = src.index("JOB_SHOP_LABOR = {"), src.index("local REACTION_LABOR")
    c, d = src.index("local TYPE_LABOR = {}"), src.index("local function each_job")
    lua = LuaRuntime(unpack_returned_tuples=True)
    labor = lua.execute("""
local src = ...
local env = setmetatable({}, {__index = _G})
env.df = {unit_labor = {WOOD_CRAFT = 1, BONE_CARVE = 2, STONE_CRAFT = 3, FORGE_WEAPON = 4, STONE_CARVER = 5},
  job_type = {[1] = 'MakeAmmo', [2] = 'ConstructTable', attrs = {{skill_wood = 11, skill_stone = 13, skill_metal = 14}, {}}},
  job_skill = {attrs = {[11] = {labor = 1}, [13] = {labor = 3}, [14] = {labor = 4}}},
  item_type = {[7] = 'WOOD'}, workshop_type = {[1] = 'Craftsdwarfs', [2] = 'MetalsmithsForge', [3] = 'Masons'}}
env.dfhack = {job = {getHolder = function(j) return {type = j.shop} end}}
assert(load(src, 'labor', 't', env))()
return function(t, shop, cat, mat, item)
  return env.job_labor({job_type = t, shop = shop, material_category = cat and {[cat] = true} or {}, mat_type = mat or -1,
                        job_items = {elements = {[0] = {item_type = item}}}})
end""", src[a:b] + "\n" + src[c:d])
    assert labor(1, 1, "wood") == 1 and labor(1, 1, "bone") == 2 and labor(1, 1, None, 0) == 3 and labor(1, 2) == 4
    assert labor(1, 1, None, -1, 7) == 1 and labor(1, 1) is None and labor(2, 3) == 5


@test("lua: things in the workshops are carried too, behind the hospital's, six at a time; counted apart from the promised")
def _():
    import test_1092_carry as RC
    env, W, first = RC.game()
    env.dfhack["items"].getHolderBuilding = lambda it: NS(getType=lambda *a: 2) if it.shop else None
    env.df.building_type = NS(Workshop=2)
    W.add(1, "BAG", 5)
    for i in range(2, 11):
        W.add(i, "TOY", 5, "StoreItemInStockpile")
        W["items"][100 + i].shop = i != 10
    r = env.report()
    assert r.waiting == 1 and r.shop.waiting == 8 and r.shop.held == 0, dict(r.shop)
    assert first().asked == 1, "as before without `shops`"
    r = first(shops=True)
    assert r.asked == 6 and list(W.asked.values())[0] == 1 and env.report().shop.held == 5
    for i in list(W.asked.values()):
        W.done(i, 20)
    r = env.report()
    assert r.shop.came == 5 and r.came == 1 and r.gone == 0, (dict(r.shop), r.came)


@test("brain: the workshops' jobs asked for with the promised goods; not when it moves none, nor with the switch off")
def _():
    from test_1092_carry import ask
    c = {"waiting": 0, "by": {}, "show": 0, "held": 0, "shop": {"waiting": 25, "held": 0}}
    acts, why, _n = ask(c)
    assert acts == ["carry_first"] and "25 haul jobs" in why[0]
    assert ask(c, carry_shops_on=False)[0] == [] and ask({**c, "shop": {"waiting": 3}})[0] == []
    assert ask({**c, "shop": {"waiting": 25, "held": 5}})[0] == []
    got = ask({**c, "shop": {"waiting": 25, "gone": 24, "came": 0}})
    assert got[0] == [] and got[2]
    m = Memory()
    s = fort(100, {}, haul=(20, 0), civ=29)
    s["carry"] = c
    crew(s, m)
    s = fort(102, {}, haul=(20, 0), civ=29)
    s["carry"] = c
    assert crew(s, m) == {"hauler": 2}


if __name__ == "__main__":
    finish()
