"""(0.118 court, the outside readers of 27 Dec) An old royal suite with a citizen in one room stops no other; a suite dug for one
who died is the next one's only suite; no loose statue into another room while a fine one lies free; what lies in a chest is no
part of the room's worth; no noble is given a cell or the sleeping half of a joined home; a dead messenger's mission goes with him.

    python tests/test_118s_court.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
from planner import PLANNER_CONFIG  # noqa: E402
from planner_core import Proposal  # noqa: E402
from features import f_court as F  # noqa: E402
from test_118_halls_court import PIECES, ask, fort  # noqa: E402
from test_110_world_court import mem, queen  # noqa: E402
import test_nobles as TN  # noqa: E402
import test_noble_demands as TD  # noqa: E402
import test_r14_m1 as TM  # noqa: E402


def held(owner, unowned, day=60, **kw):
    v = {"project_id": 7, "phase": "done", "rooms": 4, "ready": True, "owner": owner, "unowned": unowned}
    return fort(day, open_=1, court={"best": 0, "fine": 0, "pieces": PIECES, "suite_read": True, "suite": v}, **kw)


@test("a citizen in one room of an old suite: no noble's suite any more, the queen gets one of her own")
def _():
    ps = ask(held(99, 3), mem())
    assert "court_suite_dig" in ps and "court_suite" not in ps, ps
    ps = ask(held(None, 4), mem())
    assert ps["court_suite"].action["unit_id"] == 5 and "court_suite_dig" not in ps, "nobody's: given, not dug"
    ps = ask(held(5, 1), mem())
    assert "court_suite" in ps and "court_suite_dig" not in ps, "hers but for one room"


@test("a suite dug for a duke who died and given to the queen: no second one is dug for her")
def _():
    m = mem()
    m.ext["court"].update(suite={"4": 100}, suite_dug={"4": [7, 100]})
    a = ask(held(None, 4), m)["court_suite"].action
    F.record(a, {"ok": True, "given": 4, "let_go": 1}, m, F.abs_tick(fort(60)))
    assert "court_suite_dig" not in ask(held(5, 0, day=61), m)
    m = mem()
    F.record(a, {"ok": False, "rejected": True}, m, 1000)
    assert "5" not in (m.ext["court"].get("suite") or {}), "not given"


@test("a fine statue lies free: none is put in another room by the way; with plain ones only, as before")
def _():
    def left(best, fine):
        m = mem()
        m.ext["court"]["zone"] = 10
        s = queen(best=best, fine=fine)
        ps = [Proposal("noble_value", {"type": "place_in_zone", "zone_id": 11, "what": "statue"}, "", 5),
              Proposal("noble_value", {"type": "polish_room", "zone_id": 11}, "", 5)]
        F.court_filter(s, NS(memory=m, cfg=PLANNER_CONFIG, traits={}), ps, [])
        return [p.action["type"] for p in ps]
    assert left(343, 2) == ["polish_room"], left(343, 2)
    assert left(25, 0) == ["place_in_zone", "polish_room"]


@test("lua: the clothes in a noble's cabinet are not the room's worth; the cabinet, a table and what a case shows are")
def _():
    lua, env = TD.game()
    lua.execute("local env = ...; for _, k in ipairs{'Cabinet', 'DisplayFurniture', 'Table', 'Statue'} do env.df.building_type[k] = k end", env)
    z = TD.zone(lua, env, 1, "Bedroom", 1, 1, 3, 3, items=(50,))
    n = len(z.contained_buildings)
    for i, (kind, items) in enumerate((("Cabinet", [(20, 2), (900, 0), (300, 1)]), ("DisplayFurniture", [(10, 2), (400, 0)]))):
        b = TD.lt(lua, {"contained_items": [{"item": {"v": v}, "use_mode": u} for v, u in items]})
        lua.execute("local b, k = ...; b.getType = function() return k end", b, kind)
        z.contained_buildings[n + 1 + i] = b
    v = env.zone_worth(z, lua.table_from({}))
    assert v[0] == 50 + 20 + 10 + 400, v


@test("lua: a noble is given no room that sleeps behind a joined home's bedroom, nor a cell")
def _():
    lua = TN.LuaRuntime(unpack_returned_tuples=True)
    env = lua.execute(TN.ROOMS_FAKE.replace("return env, manager", """
        zones[2].spec_sub_flag = {active = false}
        table.insert(zones, 1, z(20, 0))
        env.reqscript = function(n) assert(n == 'ai-feat-mansions') return {GAME = {taken = function() return {[20] = true} end}} end
        env.wake = function() zones[3].spec_sub_flag.active = true end
        return env"""), TN.SRC)
    f = env.rooms_survey().free
    assert (f.office, f.bedroom) == (0, 1), dict(f)
    assert not env.give_room(5, "office", False).ok and env.give_room(5, "bedroom", True).zone == 1
    env.wake()
    assert env.give_room(5, "office", False).zone == 2


@test("lua: a dead messenger's post filled again: the new one is on none of his missions")
def _():
    setup = "W.unit(18, 6); W.hold(18, 7); W.unit(19, 4); W.UNITS[18].flags2.killed = true"
    env = TM.world(setup)
    a = env.W.FORT.positions.assignments[7]
    env.W.CTLS[5] = TM._table(env, {"id": 5, "entity_id": 50, "goal": 25})
    a.assigned_army_controller_id = 5
    TM._run(env, "local c = W.CTLS[5]; c.assigned_squads = W.ivec({}); c.assigned_epp_epp_id = W.ivec({W.FORT.positions.assignments[7].id}); "
                 "df.global.world.armies = {all = W.ivec({})}")
    r = TM.free_stale(env)
    assert r.ok is True and r.unit_id == 19 and a.histfig == 909, dict(r)
    assert a.assigned_army_controller_id == -1, a.assigned_army_controller_id


if __name__ == "__main__":
    finish()
