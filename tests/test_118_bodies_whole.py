"""(0.118, second round) The wounded and the dead read whole by two reviewers: what of it held.

    python tests/test_118_bodies_whole.py
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

need_lua()
import test_115_lostfar_rescue as LF  # noqa: E402
import test_106_caverns as C6  # noqa: E402
import test_110_health_bodies as TB  # noqa: E402
import test_disposal_actions as TD  # noqa: E402
import test_i5_bedrest as TI  # noqa: E402
import test_item20_repeats as T20  # noqa: E402
import test_item8_dump_near as T8  # noqa: E402
import test_society as TS  # noqa: E402
from features import f_health as FH  # noqa: E402
from lua_modules_util import module_src  # noqa: E402
from planner_health import _doctor_patient_rule  # noqa: E402
from planner_industry_disposal import _disposal_rules  # noqa: E402
from planner_core import abs_tick  # noqa: E402


# --- the doctors and the beds ---------------------------------------------------------------

@test("a cursed doctor who is a patient too is never the one who keeps his post")
def _():
    s = {"health": {"patients": [{"id": 1, "name": "Fath", "needs": ["suture"]}, {"id": 2, "name": "Zon", "needs": ["surgery", "suture"]}],
                    "hospital": [{"id": 3, "staff": [{"unit_id": 1, "post": "DOCTOR"}, {"unit_id": 2, "post": "SURGEON"}]}]},
         "threats": {"were": {"list": [{"id": 1, "name": "Fath"}]}}}
    props = []
    _doctor_patient_rule(s, props)
    assert [p.action["unit_id"] for p in props] == [1] and "curse" in props[0].reason and "suture" in props[0].reason, props


@test("(lua) the cursed is no diagnoser and isn't made one")
def _():

    lua = TI.LuaRuntime(unpack_returned_tuples=True)
    pure = lua.execute("local src = ...; local e = setmetatable({}, {__index = _G}); assert(load(src, 'h', 't', e))(); return e", TI.HEALTH)

    def c(**kw):
        return lua.table_from({"id": 1, "rq": lua.table_from([]), **kw})
    assert pure.able_diagnoser(c(diagnoser=True)) and not pure.able_diagnoser(c(diagnoser=True, cursed=True))
    assert pure.healer_pick(lua.table_from([c(cursed=True, skill=9)])) is None
    assert pure.healer_pick(lua.table_from([c(cursed=True, skill=9), c(id=2)])).id == 2


@test("(lua) a wounded dwarf who can walk to no free bed doesn't hold the place of one who can")
def _():
    rows = [{"id": 1, "x": 50, "z": 9, "rq": ["rq_surgery"], "load": 200}, {"id": 2, "x": 50, "rq": ["rq_suture"]}, TI.DOC]
    env, *_ = TI.health(rows, walls=True)
    b = env.survey().bed
    assert b.ready_treat == 1 and "no free hospital bed" in {w.id: w.why for w in b.who.values()}[1], dict(b)
    r = env.bed_rest(1, False, None, 3, 2, False)
    assert r.ok and TI.sent_ids(r) == [2], dict(r)


@test("(lua) the two bed rules share one cap whichever goes first; a thirsty one is not counted as ready")
def _():
    rows = [{"id": i, "x": 50, "rq": ["rq_suture"]} for i in (1, 2, 3)] + [{"id": i, "x": 50, "infected": True, "load": 100} for i in (4, 5)] + [TI.DOC]
    beds = [(x, y, 0) for x in range(1, 8) for y in (1, 3)]
    env, *_ = TI.health(rows, beds=beds)
    assert len(TI.sent_ids(env.bed_rest(3, False, None, 3, 2, False))) == 3
    r = env.rest_infected(2, False, None, 3, 2)
    assert not r.ok and "3 of the AI's sleepers" in r.error, dict(r)
    env, *_ = TI.health([{"id": 4, "x": 50, "infected": True, "load": 100, "thirst": 21000}, TI.DOC])
    assert env.survey().idle_untreated == 0


@test("the traction bench is ordered once its parts are there, not while the table is still being made")
def _():
    from planner import Memory, plan
    import test_planner as TP
    s = TP.fort()
    s["orders"] = [{"id": 1, "recipe": "stone_table", "amount_left": 1, "amount_total": 1, "by_ai": True}]
    s["buildings"].setdefault("workshops", {})["Mechanics"] = 1
    s["health"] = {"hospital": [{"id": 1, "staff": [], "zones": [{"id": 355, "type": "MeetingHall", "beds": 4, "traction": 0, "traction_planned": 0}]}]}
    s["supplies"].update(traction_benches=0, tables=0, ropes=1)
    s["stocks"]["mechanisms"] = 3

    def asked():
        return [p.action["recipe"] for p in plan(copy.deepcopy(s), Memory())[0] if p.rule == "traction_parts"]
    assert asked() == []
    s["supplies"]["tables"] = 1
    assert asked() == ["traction_bench"]
    s["supplies"]["tables"], s["stocks"]["mechanisms"] = 0, 0
    assert asked() == ["mechanisms"], "the next part meanwhile"


# --- the hospital burrow -----------------------------------------------------------------------

def hosp():
    lua = TS.LuaRuntime(unpack_returned_tuples=True)
    env, w = lua.execute(TS.HOSP_FAKE, module_src("ai-society.lua"))
    return lua, env, w


@test("(lua) one in a hospital bed is let out of the burrow when no well gives water, though drink is stocked; one on his feet stays")
def _():
    lua, env, w = hosp()
    assert env.hospital_burrow_tick(30, 10, False).members == 2
    lua.execute("local W = ...; W.at_tile['1,0,10'] = {getType = function() return 'Bed' end} "
                "W.units[2].job.current_job = {job_type = 'Rest'}", w)
    w.day(0.1)
    s = env.hospital_burrow_status()
    assert s.members == 1 and list(s.released_now.values()) == ["dwarf 2"], dict(s)
    w.day(0.2)
    assert env.hospital_burrow_tick(30, 10, False).members == 1


@test("(lua) the report counts outside whom the action takes: one in the weather's shelter yes, one let out to drink no")
def _():
    lua, env, w = hosp()
    assert env.hospital_burrow_status().outside == 1
    lua.execute("local W = ...; W.units[1].counters2 = {thirst_timer = 26000, hunger_timer = 0}", w)
    assert env.hospital_burrow_status().outside == 0
    src = module_src("ai-society.lua")
    body = src[src.index("function hospital_burrow_status"):src.index("function hospital_burrow_tick")]
    assert "local sid = shelter_id()" in body and "rec_id, sid)" in body


# --- quotas and dumps -----------------------------------------------------------------------------

@test("hospital_stock: a quota not lowered yet goes out as it stands, and none of it counts as surplus")
def _():
    now = abs_tick(T20.fort())
    assert T20.hosp_rule(T20.hosp_fort(3, 2, quota=3, cap_at=now - 600)) == []
    p, = T20.hosp_rule(T20.hosp_fort(5, 2, quota=3, cap_at=now - 600))
    assert p.action["caps"][0]["thread"] == 3 and p.action["set_out"] == {"thread": 2}, p.action


@test("(lua) beside the dump: sound helms and meat nobody forbade are left, rags, rot, bodies and what DF dumped are taken")
def _():
    lua, env, w = T8.fort(ramps=())
    at = (9, 9, 149)
    left = [TD.mk(lua, w, kind=k, pos=at) for k in ("HELM", "MEAT", "PLANT")]
    took = [TD.mk(lua, w, kind="MEAT", flags={"rotten": True}, pos=at), TD.mk(lua, w, kind="ARMOR", wear=2, pos=at),
            TD.mk(lua, w, kind="ARMOR", flags={"forbid": True}, pos=at), TD.mk(lua, w, kind="CORPSE", race=2, pos=at)]
    assert env.report().dump_zones[1].near_refuse == 4
    r = env.mark_dump(TD.opts(lua, near=True), False)
    assert r.near == 4 and all(i.flags.dump for i in took) and not any(i.flags.dump for i in left), dict(r)
    assert TD.skipped(r)["sound"] == 3


@test("(lua) the report counts what empty_dump would take; the planner asks by that")
def _():
    lua, env, w = T8.fort(ramps=())
    TD.mk(lua, w, kind="ARMOR", flags={"forbid": True}, pos=(11, 11, 150))
    TD.mk(lua, w, kind="ARMOR", pos=(11, 11, 150))
    r = env.report()
    assert (r.dumped_items, r.dumped_removable) == (2, 1), dict(r)
    s = T8.st({"items": 400}, dumped_items=400, dumped_removable=3)
    assert not [r for r in T8.disposal(s)[0] if r == "disposal_empty"]
    s = T8.st({"items": 400}, dumped_items=400, dumped_removable=200)
    assert [r for r in T8.disposal(s)[0] if r == "disposal_empty"]


@test("(lua) silk put by for a mood is not unforbidden, though the player's things may be")
def _():
    lua, env, w = TD.world()
    old = env.reqscript
    env.reqscript = lua.eval("function(old) return function(n) if n == 'ai-mood-keep' then return {ids = function() return PUT end} end "
                             "return old(n) end end")(old)
    cloth, other = (TD.mk(lua, w, kind="CLOTH", flags={"forbid": True}, pos=(40, 40, 150)) for _ in range(2))
    lua.globals().PUT = lua.table_from({str(cloth.id): "silk"})
    env.unforbid_items(TD.opts(lua, reasons=["unknown"], player_items=True), False)
    assert cloth.flags.forbid and not other.flags.forbid


@test("a siege: the order to gather from outside, the AI's own, goes back off at once; the player's stays")
def _():
    s = T8.st({"items": 1}, siege=True)
    s["dead"] = {"standing": {"gather_refuse_outside": 1, "gather_refuse": 1}}
    now = abs_tick(s)

    def ask(fired):
        props = []
        _disposal_rules(copy.deepcopy(s), T8.CFG if hasattr(T8, "CFG") else FH_CFG, props, [], SimpleNamespace(last_fired=fired, census={}))
        return [p.action for p in props if p.rule == "disposal_outside_off"]
    assert ask({"disposal_outside": now - 100}) == [{"type": "set_standing_orders", "orders": {"gather_refuse_outside": 0}}]
    assert ask({}) == [] and ask({"disposal_outside": now - 100, "disposal_outside_off": now - 50}) == []


from planner import PLANNER_CONFIG as FH_CFG  # noqa: E402


@test("a dump inside that dwarves reach is reached: none is made outside in its place; one asked for already is enough")
def _():
    b = dict(TB.BODIES, reach=0, dumps=[{"id": 1, "outside": False, "reach": True}])
    m = SimpleNamespace(ext={})
    FH.note_cycle(TB.real(bodies=b), m, FH_CFG)
    assert "no_dump" not in m.ext["health"]
    props = [SimpleNamespace(action={"type": "place_dump", "inside": True}, rule="disposal_place_dump")]
    s = TB.real(bodies=dict(TB.BODIES, reach=0, dumps={}))
    FH.bodies_rule(s, SimpleNamespace(cfg=dict(FH_CFG), memory=m, now=FH.abs_tick(s)), props, [])
    assert [p.rule for p in props].count("bodies_dump") == 0, props


# --- the rescues ---------------------------------------------------------------------------------------

@test("(lua) a beast right under the locked hatch is outside: the door opens for those in the lock; one on the hatch's tile holds it")
def _():
    for dz, over in ((-1, True), (0, False)):
        f = LF.Lock()
        first, h = f.to_break()
        f.at(("Fikod", 180, 131, 137), ("Momuz", *first[1][:3]))
        f.beat()
        f.dig_new()
        f.beat()
        top = f.p.rescue_far.shut_by
        f.at(("Fikod", 134, 131, 143), ("Momuz", 134, 131, 150))
        f.w.dangers = C6.T(f.L, [{"name": "Crundle", "x": top.x, "y": top.y, "z": top.z + dz}])
        r = f.beat()
        assert (r.stage == "over") is over and f.door.locked is not over and h.locked, (dz, dict(r))


@test("(lua) digging the game does not take is called off: no way up on the books")
def _():
    f = LF.Lock()
    f.L.execute("""local w = ... local B = w.F.reqscript('ai-builder') local q, n = B.quickfort_apply, 0
        w.off = {}
        B.quickfort_apply = function(m, d, z, x, y, c, dry) if not dry then n = n + 1 if n == 2 then return {} end end return q(m, d, z, x, y, c, dry) end
        local far, old = w.F.reqscript('ai-far-rescue'), w.F.reqscript
        far.reqscript = function(n) if n == 'ai-waterworks' then return {undesignate = function(l) w.off = l end, cancel_dig_jobs = function() end} end return old(n) end""", f.w)
    r = f.start()
    assert not r.ok and "did not take" in r.error and f.p.rescue_far is None and len(f.w.off) >= 2, dict(r)


if __name__ == "__main__":
    raise SystemExit(finish())
