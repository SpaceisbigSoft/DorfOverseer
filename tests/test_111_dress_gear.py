"""(0.111 dress) Flasks handed out, metal beside leather, barracks kept in an alarm, the far weapon's answer, clothes
for the man whose given piece never comes. Evidence: fort B's first game on 0.110, 25 Dec (scn-20261225115556-d83d).

    python tests/test_111_dress_gear.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
import harness  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402

harness.finish = lambda *a: None                    # (these files end in a bare finish(): only their helpers here)
import test_1072_army as TA  # noqa: E402
import test_110_orders_armoury as TO  # noqa: E402
import test_110_stores_lua as TS  # noqa: E402
import test_military as TM  # noqa: E402
harness.finish = finish
import planner_armoury as A  # noqa: E402
import planner_gear_flasks as F  # noqa: E402
from features.f_gear import FEATURE  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import Proposal  # noqa: E402

CFG = TA.CFG


def give(day, m, cfg=CFG, **gear):
    s = TA.fort(sq=[TA.squad(9, 9)], adults=20, **gear)
    s["date"]["tick"] = 208 + int(day * 1200)
    p = []
    F.flask_give(s, NS(cfg=cfg, memory=m, traits=None), p, [])
    return [x.action for x in p]


@test("17 without, 13 free: after a day of the game's own hand-out they are given")
def _():
    g, m = dict(flask_places=60, flasks_assigned=43, flasks_free=13, flasks_fillable=13), Memory()
    assert give(0, m, **g) == [] and give(0.5, m, **g) == []
    assert give(1.1, m, **g) == [{"type": "gear_flasks", "limit": 13}]
    assert give(1.1, m, dict(CFG, gear_flasks_on=False), **g) == []
    assert give(3, m, **dict(g, flasks_fillable=0)) == [] and give(3.1, m, **g) == [], "none in reach once: a new wait"
    assert ("needs", F.flask_give) in FEATURE["rules"]


@test("lua: the nearest flask in reach goes on the place and on its list to carry; a dry squad and a marked flask are left")
def _():
    need_lua()
    lua, n, env, eq, sq7, sq8 = TM.army()
    lua.execute("""local env, eq, sq8 = ...
        local function vec(t) return setmetatable(t, getmetatable(eq.items_assigned.WEAPON)) end
        local at = {[91] = 9, [92] = 2, [93] = 5, [94] = 1}
        local list = {}
        for i, id in ipairs({91, 92, 93, 94}) do list[i - 1] = {id = id, flags = {melt = id == 94}} end
        env.df.global.world.items.other.FLASK = vec(list)
        eq.items_unassigned.FLASK, eq.items_assigned.FLASK = vec({[0] = 91, 92, 93, 94}), vec({})
        local old = env.dfhack.items.getPosition
        env.dfhack.items.getPosition = function(it) if at[it.id] then return at[it.id], 0, 0 end return old(it) end
        sq8.carry_water = 0""", env, eq, sq8)
    seq = lambda v: [v[i] for i in range(n(v))]
    r = env.flask_report()
    assert (r.flask_places, r.flasks_assigned, r.flasks_fillable) == (6, 0, 2), dict(r)     # 93 lies behind a door
    assert sq7.positions[0].equipment.flask == -1, "the count changes nothing"
    r = env.assign_flasks(False, 10)
    assert r.ok and r.assigned == 2, dict(r)
    p = sq7.positions
    assert [p[i].equipment.flask for i in range(4)] == [92, 91, -1, -1]
    assert seq(p[0].equipment.assigned_items) == [92] and seq(eq.items_assigned.FLASK) == [91, 92]
    assert seq(eq.items_unassigned.FLASK) == [93, 94] and eq.update.flask and sq7.ammo.update.flask
    assert sq8.positions[0].equipment.flask == -1
    again = env.assign_flasks(False, 10)
    assert again.rejected and "walk" in again.error, dict(again)


@test("one hide to spare and 59 without: the metal makes the rest in the same cycle, and no word that nothing can")
def _():
    hide = Proposal("flasks_order", {"type": "work_order", "recipe": "leather_waterskin", "amount": 1}, "x", 4, True)
    out, _n = TO.run(A.flask_rule, TO.fort(), out=[hide])
    assert [p.rule for p in out] == ["flasks_order", "flask_metal"], out
    old, _n = TO.run(A.flask_rule, TO.fort(), cfg={**TO.CFG, "gear_flasks_on": False}, out=[hide])
    assert old == [hide]
    notes = ["17 soldier(s) without a waterskin or flask: no leather and leather works, nor glass furnace"]
    A.flask_rule(TO.fort(), NS(memory=Memory(), cfg=TO.CFG, traits={}, citizens=9), [], notes)
    assert notes == []


@test("11:59:08: no squad changes its barracks while the alarm is up or rung, or a squad is sent out; after it, it does")
def _():
    move = {"type": "gear_barracks_move", "squad_id": 203, "from": 440, "to": 574}

    def left(s, *more, cfg=CFG):
        ps = [Proposal("gear_barracks", dict(move), "m", 5)] + [Proposal("x", a, "", 1) for a in more]
        F.calm_rooms(s, NS(cfg=cfg, memory=Memory()), ps, [])
        return move in [p.action for p in ps]
    calm, alarm = {"civ_alert": False}, {"civ_alert": True}
    assert left(calm) and not left(alarm) and left(alarm, cfg=dict(CFG, gear_calm_rooms_on=False))
    assert not left(calm, {"type": "civ_alert", "on": True}) and left(calm, {"type": "civ_alert", "on": False})
    assert not left(calm, {"type": "squad_station", "squad_id": 203}) and left(calm, {"type": "squad_orders", "clear": True})
    assert not left(calm, {"type": "squad_orders", "squad_id": 203, "kill": [19700]})
    assert FEATURE["rules"][-1] == ("filter", F.calm_rooms)


@test("lua: the gates opened since the report: no failure, the answer says so and is asked again")
def _():
    need_lua()
    _lua, _n, env, _eq, _sq7, _sq8 = TM.army()
    env.assign_weapons(False, 10)
    r = env.assign_weapons(False, 10, True)                  # (one entry stays empty here: the old refusal)
    assert r.rejected and not r.waiting and "no free weapon" in r.error, dict(r)
    env.df.squad.find = _lua.eval("function() return nil end")
    r = env.assign_weapons(False, 10, True)
    assert r.rejected and r.waiting and "walk to again" in r.error, dict(r)
    assert not env.assign_weapons(False, 10).waiting


@test("lua: trousers given and never on him: ten days, then clothes; they stay on until the piece is worn, or 56 days")
def _():
    need_lua()
    lua, w = TS.world()
    man = w.soldier(0, True)
    lua.execute("local m = ...; m.equipment.uniform.pants[1].assigned[0] = 77", man)
    stores = w.mods["stores"]
    due = lambda: stores.FEATURE.sections.stores_watch().dress.due
    act = lambda: TS.act(lua, w, "stores", "stores_dress")
    assert due() == 0
    w.tick += 11 * 1200
    assert due() == 0, "gear_on off: as before"
    mil = w.env.reqscript("ai-military")
    old = w.env.reqscript
    w.env.reqscript = lua.eval("function(old) return function(n) local m = old(n); if n == 'ai-military' then m.gear_mode = function() "
                               "return true end end return m end end")(old)
    w.tick += 1200                                           # (the report is kept half a day)
    assert mil and due() == 0
    w.tick += 6 * 1200
    assert due() == 0, "the piece is on its way"
    w.tick += 5 * 1200
    assert due() == 1
    r = act()
    assert r.ok and man.equipment.flags.replace_clothing is False
    dressed = "{{mode=2,item={id=5,getType=function() return 1 end}},{mode=2,item={id=1,getType=function() return 2 end}},{mode=2,item={id=1,getType=function() return 3 end}}}"
    w.units[10].inventory = lua.eval(dressed)
    w.tick += 20 * 1200
    assert act().rejected and man.equipment.flags.replace_clothing is False, "in his own trousers, the greaves not on him"
    w.units[10].inventory = lua.eval(dressed.replace("id=5", "id=77"))
    assert act().ok and man.equipment.flags.replace_clothing is True


finish()
