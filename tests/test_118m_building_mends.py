"""(0.118, the joined code read by Codex and Gemini, building) What of it held.

    python tests/test_118m_building_mends.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, need_lua, test  # noqa: E402
from planner import PLANNER_CONFIG  # noqa: E402
from planner_core import Proposal  # noqa: E402


@test("a gallery found over the frames: a stair tile under its top reserved, or the rock beside it dug, meanwhile: looked for again")
def _():
    need_lua()
    from test_builder import B, LUA, W
    W.reset()
    src = (ROOT / "lua" / "ai-slices.lua").read_text(encoding="utf-8").replace("--@module = true", "")
    old = LUA.eval("reqscript")
    spec = LUA.execute("""local src, old, B = ...
        local S = setmetatable({}, {__index = _G})
        assert(load(src, 'ai-slices', 't', S))()
        S.hunt = function(_, spec) S.spec = spec return 'looking', 1 end
        reqscript = function(n) if n == 'ai-slices' then return S end return old(n) end
        RES = {}
        B.gallery_hunt(RES, {max = 80, toward = {{x = 20, y = 20, z = 10}}})
        reqscript = old
        return S.spec""", src, old, B)
    spot = LUA.eval("{x = 20, y = 20, z = 40, rock = 5, side = {x = 21, y = 20}, gallery = {{x = 23, y = 20}, {x = 22, y = 20}}}")
    spot.seen = LUA.eval("function(x, y, z) return {shape = 'WALL'} end")
    assert spec.check(spot)
    LUA.execute("RES[1] = {x1 = 21, y1 = 20, x2 = 21, y2 = 20, z = 37}")
    assert not spec.check(spot), "reserved meanwhile"
    LUA.execute("RES[1] = nil")
    assert spec.check(spot)
    W.set(22, 20, 36, LUA.table_from({"shape": "FLOOR"}))
    assert not spec.check(spot), "open beside the stairs"


@test("a surface hall gone on with its roof stair still planned: the way out stays open, and gets its stair down once the stair stands")
def _():
    need_lua()
    import test_halls as G
    B, W, T = G.B, G.W, G.T
    keep, B.now_tick = B.now_tick, G.LUA.eval("function() return W_NOW end")

    def to_roof():
        G._reset()
        G.LUA.execute("W_NOW = 1000000")
        G.field(40, 40, 80, 80)
        step = lambda: B.place_hall("field_hall", False)  # noqa: E731
        assert step().stage == "walls"
        G.build_all(80, ("Cw",), G.SHAPE.get)
        assert step().stage == "floor"
        up = G.placed("build", "Cu")[0]
        W.set(up.x, up.y, 80, T({"building": True}))
        assert step().waiting
        G.LUA.execute("W_NOW = W_NOW + 61 * 1200")
        r = step()
        assert r.stage == "roof" and r.roof > 0, dict(r)
        assert not [c for c in G.placed("build") if c.z == 81 and (c.x, c.y) == (up.x, up.y)], "floored over its own stair"
        assert not B.halls_status().wait_over
        for c in G.placed("build", "Cf"):
            W.set(c.x, c.y, c.z, T({"building": True}))
        return step, up
    try:
        for shape, text in (("STAIR_UP", "Cd"), ("FLOOR", "Cf")):
            step, up = to_roof()
            assert step().waiting
            W.set(up.x, up.y, 80, T({"building": False, "shape": shape}))
            assert B.halls_status().wait_over, "the brain is to ask on"
            step()
            top = [c.text for c in G.placed("build") if c.z == 81 and (c.x, c.y) == (up.x, up.y)]
            assert top == [text], top
            W.set(up.x, up.y, 81, T({"building": True}))
            assert step().waiting and not B.halls_status().wait_over, "the roof has its own days from now on"
    finally:
        B.now_tick = keep


@test("a lost tile the game refuses rests three days before the next try, whatever goes well elsewhere; one it takes goes back at once")
def _():
    import test_118_digb_marks as D
    D._reset()
    B, LUA, W = D.B, D.LUA, D.W
    old, now = B.way_in_gates, B.now_tick
    try:
        LUA.execute("M_NOW = 500000")
        B.now_tick = LUA.eval("function() return M_NOW end")
        p = D.way()
        D.armed(False)
        LUA.execute("""local B = ... KEPT_QF = B.quickfort_apply
            B.quickfort_apply = function() return {dig_designated = {value = 0}} end""", B)
        for _i in range(2):
            B.redig_projects()
            LUA.execute("M_NOW = M_NOW + 1200")
        assert p.redug["90,90,60"] == 1, dict(p.redug)
        d = B.dig_progress(p)
        assert d.redig_due is None and d.stuck == 0, dict(d)          # (not asked for, and not given up either)
        LUA.execute("M_NOW = M_NOW + 2 * 1200")
        assert B.dig_progress(p).redig_due == 1
        LUA.execute("local B = ... B.quickfort_apply = KEPT_QF", B)
        assert B.redig_projects().ok and W.get(90, 90, 60).designated
    finally:
        B.way_in_gates, B.now_tick = old, now


@test("a way in marked only: not made real while the gates are watched")
def _():
    import test_118_digb_marks as D
    D._reset()
    B = D.B
    old = B.way_in_gates
    try:
        p = D.way()
        D.W.set(90, 90, 60, D.LUA.table_from({"marked": True, "designated": True}))
        D.armed(True)
        r = B.unmark_project_dig(p.id, True)
        assert not r.ok and "armed" in r.error, dict(r)
        D.armed(False)
        assert B.unmark_project_dig(p.id, True).ok
    finally:
        B.way_in_gates = old


@test("a level given up as out of reach stays on the list as long as its spot is barred, however many are given up after it")
def _():
    need_lua()
    import test_r32_wayin as R
    import test_118_oldforts_kept as K
    R.LUA.execute("df = df or {} df.global = df.global or {} WAS_YEAR = df.global.cur_year df.global.cur_year = 250")
    try:
        got, _old, _r = K.levels([{"phase": "cancelled", "unreached": True, "cancelled_year": 247},
                                  {"phase": "cancelled", "unreached": True, "cancelled_year": 244}] + [{"phase": "cancelled"}] * 30)
        assert 1 in got and 2 not in got and len(got) == 21, sorted(got)
    finally:
        R.LUA.execute("df.global.cur_year = WAS_YEAR")


@test("a mansion whose table is refused: the lord who moved into the royal suite meanwhile keeps the room, the next sleeper gets it not")
def _():
    import test_110_halls_mansions as G
    lua, W, E = G.world()
    assert E.begin(lua.table()).ok
    G.go(lua, W, E)
    W.refuse = "build"
    assert G.go(lua, W, E).waiting
    z = next(q for q in W.zones.values() if q.kind == "DiningHall")
    assert z.assigned_unit_id == 1
    W.units[2] = lua.table_from({"id": 2, "name": "Dodok"})
    home = next(q for q in W.zones.values() if q.kind == "Bedroom" and q.assigned_unit_id == 1)
    E.GAME.courts = lua.eval("function(z) return z.assigned_unit_id == 1 end")
    for sleeper in (2, -1):
        home.assigned_unit_id = sleeper
        r = G.go(lua, W, E)
        assert r.waiting and z.assigned_unit_id == 1, (sleeper, dict(r))
    E.GAME.courts = lua.eval("function() return false end")
    home.assigned_unit_id = 2
    G.go(lua, W, E)
    assert z.assigned_unit_id == 2, "no court: the home's two rooms stay one"


@test("another hall in hand whose marks all lie there already: the finishing crew's first tiles are that one's")
def _():
    import test_110_halls_show as H
    import test_118_halls_crew as C
    from features import f_showhalls as F
    s, m = H.state(), H.mem()
    F.note(s, m, PLANNER_CONFIG)
    assert H.rules(s, m)["showhalls_crew"]["zone_id"] == 933
    lua, g = C.crew_world("{{id = 5, smooth = true}}")
    C.begin(lua, g)
    assert g.at == 933
    d = g.H.hall_crew(lua.eval("{want = 2, days = 7, first = true, zone_id = 12345}"))
    assert d.ok and g.at == 933, "no hall of the AI's: as before"
    lua.execute("""local g = ... local was = g.H.GAME.zones
        g.H.GAME.zones = function() local l = was() local o = {}
            for i, h in ipairs(l) do o[i] = h end
            local z = {} for k, v in pairs(l[1].z) do z[k] = v end z.id = 934
            local n = {} for k, v in pairs(l[1]) do n[k] = v end n.id, n.z = 934, z
            table.insert(o, n) return o end""", g)
    assert g.H.hall_crew(lua.eval("{want = 2, days = 7, first = true, zone_id = 934}")).ok
    assert g.at == 934, g.at
    from planner_loop_rests import facts_of
    ask = {"type": "hall_crew", "want": 2, "zone_id": 933}
    assert facts_of(s, ask) != facts_of(s, dict(ask, zone_id=13)), "asked at once for another hall"


@test("a fort young again with a hall in hand: others may polish, for nothing is asked for the hall; grown: the hall alone")
def _():
    import test_110_halls_show as H
    from features import f_showhalls as F
    s, m = H.state(), H.mem()
    F.note(s, m, PLANNER_CONFIG)
    young = H.state(dwarves={"total": 14}, stocks={"drink": 6, "prepared_meals": 10})
    assert "showhalls_work" not in H.rules(young, m)
    for at, left in ((young, 1), (s, 0)):
        ps = [Proposal("polish", {"type": "polish"}, "", 7)]
        F.polish_filter(at, H.ctx(m), ps, [])
        assert len(ps) == left


@test("a noble's room that takes no artifact or no fine cabinet says nothing of another room of its kind")
def _():
    from features import f_court as F
    m, now = NS(ext={"court": {}}), 1000
    for more in ({"artifact": 77}, {}):
        a = {"type": "court_furnish", "unit_id": 5, "what": "Cabinet", "room": "bedroom", "zone_id": 11, **more}
        F.record(a, {"ok": False, "error": "no free floor"}, m, now)
    e = m.ext["court"]
    for key in ("art|77|", "5|Cabinet|"):
        assert F._shut(e, key + "11", now, PLANNER_CONFIG) and not F._shut(e, key + "12", now, PLANNER_CONFIG), e
        assert not F._shut(e, key + "bedroom", now, PLANNER_CONFIG)
    F.record({"type": "court_furnish", "unit_id": 5, "what": "Cabinet", "room": "office"}, {"ok": False, "error": "x"}, m, now)
    assert F._shut(e, "5|Cabinet|office", now, PLANNER_CONFIG), "what DF demands of a kind of room: as before"


@test("the bridge: `starving` leaves an animal with a name of its own alone, as a mood does; the AI's own old marks are none")
def _():
    need_lua()
    import embark_world as EW
    E = EW.Embark("glacier")
    B = E.mod("ai-bridge")  # noqa: F841
    E.lua.execute(r"""
local W, S = ...
local D = dfhack.units
BEAST = {id = 101, race = 5, birth_year = 90, birth_time = 0, name = {nickname = 'Daisy', has_name = false}, flags1 = {caged = false},
    flags2 = {slaughter = false}, pos = {x = 1, y = 1, z = 60}}
df.global.world.units.active = W.vec({BEAST})
local yes, no = function() return true end, function() return false end
D.isAnimal, D.isTame, D.isFortControlled, D.isPet, D.isWar, D.isHunter, D.isAdult, D.isMale = yes, yes, yes, no, no, no, yes, yes
df.creature_raw = {find = function() return {creature_id = 'YAK'} end}
S.unpastured_grazers = function() return {BEAST} end
reqscript('ai-herd').butcher_shops = function() return {1} end
reqscript('ai-herd').reaches_butcher = yes""", E.W, E.mod("ai-society"))
    for any_ in (False, True):
        assert not E.act("slaughter_one", starving=True, any=any_, dry_run=True)["ok"], any_
    E.lua.execute("BEAST.name.nickname, BEAST.name.has_name = '', true")
    assert not E.act("slaughter_one", starving=True, dry_run=True)["ok"]
    for nick in ("", "Breeder", "Mouser"):
        E.lua.execute("BEAST.name.nickname, BEAST.name.has_name = ..., false", nick)
        assert E.act("slaughter_one", starving=True, dry_run=True)["ok"], nick


@test("the grand plan's years: a ring begun after a level is cut before it, a later level not with an earlier one")
def _():
    need_lua()
    import os
    import tempfile
    os.environ["DFAI_LOG_DIR"] = tempfile.mkdtemp(prefix="dfai-plan-")
    import grandplan_years as Y
    import play_forward as PF
    seen, was = [], PF.play

    def play(state, memory, *_a):
        f = PF.Fort.__new__(PF.Fort)
        f.asked, day = 0, [0]
        type(f).days = property(lambda self: day[0])
        first = f.act({"type": "start_project", "kind": "bedrooms", "rooms": 4, "room_size": 3})
        day[0] = 18
        second = f.act({"type": "start_project", "kind": "dining", "tables": 8})
        assert first["ok"] and second["ok"], (first, second)
        f.begun(22)                                      # (a ring's days)
        due = lambda: sorted(d for d, *_ in f.due)  # noqa: E731
        PF.Fort.__mro__[1].state = lambda self, *a, **k: {}
        f.at, f.first = 0, {}
        for d in (19, 20, 22, 37, 38):
            day[0] = d
            f.state()
            seen.append((d, due()))
        return []
    base = PF.Fort.state
    PF.play = play
    try:
        Y.run([PF.read(ROOT / "tests/fixtures/f110/states/f-y253-summer.json.gz")], None, 0.2, 3, 20, 2, say=lambda x: None)
    finally:
        PF.play, PF.Fort.state = was, base
    assert seen == [(19, [20, 22, 38]), (20, [22, 38]), (22, [38]), (37, [38]), (38, [])], seen


if __name__ == "__main__":
    sys.exit(finish())
