"""(0.115) A vampire who won't leave is walled in for good (the owner, 25 Dec 21:57).

Game 3, twice: Inod, taken back, stood locked in a jail cell for twelve days and DF walked out of it all the while. Game 4: behind rock
on day 18, only because a werebeast's cell happened to be to spare. Now: a cell of his own from the day he is known, he in
it when it is ready, and nothing but hunger or a cured curse lets him out.

    python tests/test_115_vampwall_cells.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish, need_lua  # noqa: E402
import test_106_weres as W  # noqa: E402
import test_110_beasts_rare as R  # noqa: E402
import test_112_cell_shut as C  # noqa: E402
import test_i114_killer_cell as K  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
import planner_lurkers as P  # noqa: E402

OFF = {"lurkers_wall_on": False}

SETUP = r"""local e, src = ...
local old, KD = e.reqscript, {cells = {}, seen = {}}
e.KD = KD
local un = e.dfhack.units
un.isBloodsucker = function(u) return u.vamp == true end
un.getCitizens = function() local o = {} for _, u in pairs(e.G.cit) do if not u.guest then table.insert(o, u) end end return o end
un.isCitizen = function(u) return not u.guest end
un.isActive, un.isChild = function() return true end, function() return false end
for _, n in ipairs{'isHidden', 'isMerchant', 'isDiplomat', 'isInvader'} do un[n] = function(u) return u[n] == true end end
e.dfhack.maps.getWalkableGroup = function(p) return e.W.walk_group(p.x, p.y, p.z) or 0 end
e.df.mood_type = {Berserk = 7}
local UT = old('ai-util')
UT.now_tick = function() return e.F.GAME.tick() end
UT.drop_job = function(u) u.dropped = true return true end
UT.abs_tick = UT.now_tick
local L
-- (the killers' side: as ai-killers-cell to_walls does it, the real one is played below)
local KL = {state = function() return KD end, doors_look = function() end}
function KL.to_walls()
    for uid, c in pairs(KD.cells) do
        local u = e.G.cit[tonumber(uid)]
        if c.kind ~= 'vault' then
            local key, why = L.wall_in(u)
            e.why = why
            if key then c.kind, c.zone = 'vault', key end
        end
    end
end
e.reqscript = function(n)
    if n == 'ai-killers' then return KL end
    if n == 'ai-lurkers' then return L end
    if n == 'makeown' then return {make_own = function(u) u.guest = nil end} end
    return old(n) end
L = setmetatable({}, {__index = e})
assert(load(src, 'ai-lurkers', 't', L))()
e.L = L
"""


def world(want=2, known=True, cell=True, t=60000):
    need_lua()
    g = W.World()
    g.lua.execute(SETUP, g.E, (ROOT / "lua" / "ai-lurkers.lua").read_text(encoding="utf-8"))
    g.x("G.unit(9, 'Inod', 30, {vamp = true, mood = -1, occupations = {}, social_activities = {}})")
    if known:
        g.x("E.KD.seen['9'] = {confidence = 'certain', tick = 0}")
    if cell:
        g.x("E.KD.cells['9'] = {kind = 'jail', locked = true}")
    g.start(want=want, t=t)
    return g, g.G.cit[9]


def cells(g):
    return len(list(g.state().vaults.values()))


@test("lua: from the day he is known a cell more is dug, first of all digging; gone again: it is one of the spare ones; the switch off: none")
def _():
    g, him = world(want=0, cell=False)
    g.run(61500)
    assert cells(g) == 1 and g.G.prio == "d1" and g.F.watch().vampires == 1, g.log()
    g.run(68000)
    assert g.ready() == 1 and not g.held(9), "dug and walled while he is still being sent away"
    g.x("G.cit[9] = nil")
    g.run(75000)
    assert g.ready() == 1 and cells(g) == 1 and not g.held(9) and g.F.watch().vampires == 0
    g, him = world(want=2)
    g.F.act_watch(g.lua.table_from({"on": True, "walls": False}))
    g.run(75000)
    assert cells(g) == 2 and not g.held(9)
    r = g.F.report()
    assert r["walls"] is False


@test("lua: out of the cell with a door as soon as his is ready; there for months, the moon, a brain that forgot him, a watcher that stopped, a player's `force`")
def _():
    g, him = world(want=0)
    g.x("G.cit[9].military.squad_id = 4")
    g.run(68000)
    assert g.held(9) and g.E.L.in_wall(him) is True and g.E.L.apart(him) is True, (g.E.why, g.log())
    assert him.military.squad_id == -1 and dict(g.E.L.walled_ids()) == {9: True}
    assert any("for good" in t and "berserk" not in t for _a, _b, t in g.log("in")), g.log("in")
    g.x("E.KD.cells, E.KD.seen = {}, {}")              # (forgotten by everybody)
    g.run(68000 + 3 * 31015)
    assert g.held(9) and not g.log("out") and not g.log("fed"), g.log()
    r = g.F.act_open(g.lua.table_from({"force": True}))
    assert g.held(9) and r["ok"] is False, dict(r)
    g.G.t = g.G.t + 20000                                    # no beat for 17 days: the rescue of last resort
    g.E.W.VAULT_DO.unit = g.lua.eval("function(E) return function(id) return E.G.cit[id] end end")(g.E)
    g.E.W.VAULT_DO.tick = g.F.GAME.tick
    g.E.W.VAULT_DO.citizens = g.lua.eval("function(E) return function() return {E.G.cit[9]} end end")(g.E)
    g.E.W.VAULT_DO.teleport = g.F.GAME.teleport
    assert g.E.W.vault_rescue() == 0 and g.held(9)
    key = g.state().inside["9"].key
    g.x("E.KD.cells['9'] = {kind = 'vault', zone = a} F.load_state().inside['9'] = nil", key)
    g.E.W.vault_rescue()
    assert g.held(9) and g.state().inside["9"].mad == "vampire", "his record lost: on it again"
    g.x("F.load_state().inside['9'] = nil")
    g.run(g.G.t + 400)
    assert g.held(9) and g.log("adopted"), g.log()


@test("lua: he hungers, or the curse is gone: out at once; one who hungered is never walled in again")
def _():
    g, him = world()
    g.run(68000)
    assert g.held(9)
    g.x("G.cit[9].vamp = false")
    g.run(68200)
    assert not g.held(9) and g.log("out"), g.log()
    g, him = world()
    g.run(68000)
    him.counters2.thirst_timer = 30000
    g.run(68200)
    assert g.held(9) and him.counters2.thirst_timer == 30000, "not watered in secret: it would never show"
    him.counters2.thirst_timer = 41000
    g.run(68400)
    assert not g.held(9) and g.E.L.hungered(9) is True
    him.counters2.thirst_timer = 0
    g.x("E.KD.cells['9'] = {kind = 'jail', locked = true}")
    g.run(80000)
    assert not g.held(9) and "hungers" in g.E.why, g.E.why


@test("lua: one cursed too: the cursed have theirs at the full moon, he his own; none is taken they need")
def _():
    g, him = world(want=0, t=40000)
    g.x("G.cit[1].cursed = true")
    n = W.start_of(27)
    while n < 60000:
        n += 31015
    bad = []

    def each(t):
        free = [v for k, v in g.state().vaults.items() if v.phase == "ready" and k not in {r.key for r in g.state().inside.values()}]
        if g.held(9) and not g.held(1) and len(free) < 1:
            bad.append(int(t))
    g.run(n + 200, each)
    assert g.held(1) and g.held(9) and not bad, (bad, g.log())
    assert g.state().inside["1"].key != g.state().inside["9"].key
    g.x("G.cit[1].cursed = false")


@test("lua: nobody in with him: one asleep on the tile, no; one there the moment he is moved: he is out again")
def _():
    g, him = world(cell=False)
    g.run(68000)
    g.x("""local i = 20 for _, v in pairs(F.load_state().vaults) do G.unit(i, 'Cat', 30, {guest = true}) G.cit[i].pos = {x = v.x, y = v.y, z = v.z} i = i + 1 end""")
    got = g.E.L.wall_in(him)
    assert isinstance(got, tuple) and got[0] is None, got
    g, him = world(cell=False)
    g.run(68000)
    g.x("F.GAME.occupied = function() return false end for _, v in pairs(F.load_state().vaults) do local n = #G.units G.unit(20 + n, 'Cat', 30, {guest = true}) G.cit[20 + n].pos = {x = v.x, y = v.y, z = v.z} end")
    got = g.E.L.wall_in(him)
    assert isinstance(got, tuple) and "somebody else" in got[1] and not g.held(9), got


@test("lua: one who went and is here again, a guest: taken back in; a trader is not, nor anyone with the switch off")
def _():
    g, him = world(known=False, cell=False)
    him.guest = True
    him.flags2, him.animal = g.lua.table_from({}), g.lua.table_from({"leave_countdown": 0})
    g.x("local t = F.GAME.tick() G.saved['ai-overseer/expelled'] = {who = {['9'] = {tick = t - 90000, went = t - 60000, any = false, name = 'Inod'}}}")
    name = g.lua.eval("function(u) return u.name end")
    rows = list(g.E.L.leaving(name).values())
    assert len(rows) == 1 and rows[0]["back"] is True, rows
    him.isMerchant = True
    assert len(g.E.L.leaving(name)) == 0
    him.isMerchant = None
    r = g.E.L.step(g.lua.table_from({"unit_id": 9, "step": "walk"}), False)
    assert r["ok"] is False
    r = g.E.L.step(g.lua.table_from({"unit_id": 9, "step": "take_back"}), False)
    assert r["ok"] is True and g.E.L.kept(9) is True, dict(r)
    out, notes = [], []
    s = {"date": {"year": 252, "tick": 60000}, "killers": {"leaving": [{"id": 9, "name": "Inod", "back": True, "ticks": 60000}]}}
    ctx = SimpleNamespace(cfg=dict(PLANNER_CONFIG), memory=Memory())
    P.leaving_rule(s, ctx, out, notes)
    assert out[0].action == {"type": "expel_dwarf", "unit_id": 9, "step": "take_back"} and "come back" in notes[0], (out, notes)
    P.leaving_rule(s, SimpleNamespace(cfg=dict(PLANNER_CONFIG, **OFF), memory=Memory()), out, [])
    assert len(out) == 1


@test("lua, the real cells: the watcher's to_walls takes him out of the jail cell; a brain that no longer names him lets nobody out; berserk: he stays")
def _():
    lua, env, w, u, doors, ask, cell = C.jail()
    env.W2 = w
    L = env.reqscript("ai-lurkers")
    lua.execute("local L, w = ... L.walls_on = function() return true end L.hungered = function() return false end "
                "L.walled = function() return not w.free end L.walled_ids = function() return w.free and {} or {[3] = true} end", L, w)
    ask(), ask(), ask()
    assert env.to_walls(5) == 0 and cell()["kind"] == "jail"
    w.key = "vault:128,158,169"
    assert env.to_walls(5) == 1 and cell()["kind"] == "vault" and doors[0].door_flags.forbidden is False
    assert env.to_walls(5) == 0
    env.cell(K.T(lua, {"units": []}), False)
    assert w.out is None and cell()["kind"] == "vault"
    assert env.let_berserk_go(u) is False and w.out is None
    w.free = True                                           # (he hungers)
    env.cell(K.T(lua, {"units": []}), False)
    assert w.out is True


@test("lua: his office is taken off him, one DF alone can pass on is not; no other's; the switch off: none")
def _():
    lua, env, w, u, _doors, ask, _cell = C.jail()
    ask()
    lua.execute(r"""local env, w = ...
        local old, L = env.reqscript, env.reqscript('ai-lurkers')
        L.walls_on, L.hungered = function() return not w.off end, function() return false end
        w.ent = {positions = {own = {{id = 1, code = 'MANAGER'}, {id = 2, code = 'MAYOR'}, {id = 3, code = 'BROKER'}},
                              assignments = {{position_id = 1, histfig = 77}, {position_id = 2, histfig = 77}, {position_id = 3, histfig = 5}}}}
        old('ai-util').fort_entity = function() return w.ent end
        env.df.historical_figure = {find = function(id) return id == 77 and {id = 77} or nil end}
        local N = {MILITARY_OFFICES = {}, appointable = function(_, p) return p.code ~= 'MAYOR' end, sync_held = function() end,
                   undo_appointment = function(a) a.histfig = -1 end}
        env.reqscript = function(n) if n == 'ai-nobles' then return N end return old(n) end""", env, w)
    u.hist_figure_id = 77
    hf = lambda: [a.histfig for a in w.ent.positions.assignments.values()]
    w.off = True
    env.keep_apart(u, None, False)
    assert hf() == [77, 77, 5]
    w.off = False
    assert "manager" in str(env.keep_apart(u, None, False)) and hf() == [-1, 77, 5], hf()


@test("lua: no place in the counts: the adults, the moods and the needs, a labour's hands, the gates' wait, the sick")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    import re
    def src(n):
        return (ROOT / "lua" / n).read_text(encoding="utf-8")
    fn = re.search(r"\nfunction citizens_outside\(strict\).*?\nend\n", src("ai-gates-watch.lua"), re.S).group(0)
    n = LuaRuntime().execute("""local e = setmetatable({GATES = {inside = {[1] = true}}, key = function(x) return x end,
        reqscript = function() return {kept_ids = function() return {[9] = true} end} end,
        dfhack = {units = {getCitizens = function() return {{id = 9, pos = {x = 5}}, {id = 2, pos = {x = 5}}, {id = 3, pos = {x = 1}}} end}}}, {__index = _G})
        e.ours = function() return e.dfhack.units.getCitizens(true) end   -- the hub's (ai-gates.lua) fallback
        return assert(load((...) .. ' return citizens_outside()', 'g', 't', e))()""", fn)
    assert n == 1, n
    fn = re.search(r"\nlocal function report_citizens\(\.\.\.\).*?\nlocal function patients\(\.\.\.\).*?\nend\n", src("ai-health.lua"), re.S).group(0)
    n = LuaRuntime().execute("""local e = setmetatable({U = {report_citizens = function() return {{id = 9}, {id = 2}} end},
        reqscript = function() return {walled_ids = function() return {[9] = true} end} end}, {__index = _G})
        return assert(load((...) .. ' return #patients()', 'h', 't', e))()""", fn)
    assert n == 1
    fn = re.search(r"\nlocal WALLED, WALLED_AT.*?\nlocal function in_squad", src("ai-labor.lua"), re.S).group(0).replace("local function in_squad", "")
    n = LuaRuntime().execute("""local e = setmetatable({df = {global = {cur_year_tick = 5}}, dfhack = {units = {isChild = function() return false end, isBaby = function() return false end}},
        reqscript = function() return {walled_ids = function() return {[9] = true} end} end}, {__index = _G})
        return assert(load((...) .. ' return grown({id = 9}) == false and grown({id = 2}) == true', 'l', 't', e))()""", fn)
    assert n is True
    rep = src("ai-bridge-report.lua")
    assert "summary.walled_in = (summary.walled_in or 0) + 1" in rep and "if okn and needs and not walled[u.id] then" in rep


@test("brain: behind the wall: left alone and said so; berserk or missing from the list: he stays; the Rules switch off: walled in at once; the lane's switch off: as before")
def _():
    row = dict(R.vamp(), kept=True)
    cell = {"unit_id": 1, "locked": True, "foodless": True, "let_outs": 0, "kind": "vault", "shut": True}
    for r in (row, dict(row, berserk=True), dict(row, kept=None, seen_ticks=5)):
        got, notes = R.ask([r], [cell])
        assert got == [] and any("behind a built wall" in n for n in notes), (got, notes)
    assert R.ask([], [cell])[0] == []
    assert R.ask([], [cell], cfg=OFF)[0] == [{"type": "killer_cell", "units": []}]
    assert R.ask([], [dict(cell, shut=False)])[0] == [{"type": "killer_cell", "units": []}], "out of it already: the record goes"
    _g, notes = R.ask([row], [dict(cell, kind="jail")])
    assert any("until the walled cell being dug" in n for n in notes), notes
    s = K.state([R.vamp(seen_ticks=0)])
    s["settings"] = {"expel_vampires": False}
    import planner_killers as PK
    for cfg, want in (({}, 1), (OFF, 0)):
        out = []
        PK._killer_rule(s, dict(PLANNER_CONFIG, **cfg), out, [], Memory())
        assert len(out) == want, (cfg, out)
    from planner_military_weres import loose_berserk
    s = {"hazards": {"berserk": [{"id": 1}, {"id": 2}]}, "killers": {"cells": [cell]}}
    assert [b["id"] for b in loose_berserk(s)] == [2]
    from effects import lurkers as E
    assert E.behind_a_door(s) == 0 and E.behind_a_door({"killers": {"cells": [dict(cell, kind="jail")]}}) == 1


@test("brain: the watcher is told of the switch, once; an older game script is asked nothing")
def _():
    from features.f_weres import watch_rule
    def ask(v, **cfg):
        out = []
        watch_rule({"werewatch": dict({"on": True, "armed": True, "dig_first": True, "pen": True}, **v)}, SimpleNamespace(cfg=dict(PLANNER_CONFIG, weres_on=True, **cfg)), out, [])
        return [p.action for p in out]
    assert ask({"walls": True}) == [] and ask({}, **OFF) == [] and ask({"walls": False}, **OFF) == []
    assert ask({"walls": True}, **OFF)[0]["walls"] is False and ask({"walls": False})[0]["walls"] is True


@test("bench: behind a wall three days: passed; apart but behind a door or a shut gate: not yet, and at the end a fail")
def _():
    import test_111_lurkers_bench as B
    v = B.row(id=B.INOD, citizen=True, reach=False)
    got = B.run("vampire", 5, dict(v, walled=True))
    assert got[0] == "pass" and "built wall" in got[1][0], got
    assert B.run("vampire", 5, dict(v, walled=False)) is None
    got = B.run("vampire", 20, dict(v, walled=False))
    assert got[0] == "fail" and "no built wall" in got[1][0], got


@test("game 6, twice: he stood at the map's edge, off DF's active list: he had gone; not told again, not 'taken back' on paper; the bench: left, not 'walks among the others'")
def _():
    import test_113_vampgone_sent as V
    _lua, w, step = V.world()
    units = _lua.eval("{active = {}}")
    w.env.df["global"].world.units = units
    units.active[1] = w.u
    w.L.sent(w.u, True, "Inod")
    w.tick = w.tick + 1300
    assert len(w.L.leaving(V.name)) == 1 and w.L.tally()["went"] == 0
    units.active[1] = None                              # (his unit is found yet, isActive says yes: tick 169325 of the second run)
    w.u.pos.x, w.u.vamp = 0, False
    assert len(w.L.leaving(V.name)) == 0
    t = V.py(w.L.tally())
    assert (t["went"], t["kept"]) == (1, 0), t
    r = step(step="take_back")
    assert r["ok"] is False and r["gone"] is True and w.u.citizen is False, r
    import re
    from lupa.lua53 import LuaRuntime
    src = (ROOT / "lua" / "ai-feat-scenario.lua").read_text(encoding="utf-8")
    fn = re.search(r"\nlocal function off_list\(id\).*?\nend\n", src, re.S).group(0)
    lua = LuaRuntime()
    got = lua.execute("""local e = setmetatable({try = function(f) local ok, v = pcall(f) if ok then return v end end}, {__index = _G})
        local f = assert(load((...) .. ' return off_list', 'o', 't', e))()
        local unread = f(9)
        e.df = {global = {world = {units = {active = {{id = 9}}}}}}
        return {unread, f(9), f(8)}""", fn)
    assert [got[1], got[2], got[3]] == [False, False, True] and "off_list(id) then row.active, row.off_list = false, true" in src
    import test_111_lurkers_bench as B
    got = B.run("vampire", 3, B.row(id=B.INOD, citizen=False, active=False))
    assert got[0] == "pass" and "left" in got[1][0], got


@test("the scene's clock, had he stayed (games 4 and 6: seven cells ready): taken back on day 3 or 4, behind his wall within a day, three days there: well inside 20")
def _():
    g, him = world(want=2, cell=False)
    g.run(68000)                                          # (two cells kept before anybody was bitten)
    assert g.ready() == 3 and not g.held(9)
    g.x("E.KD.cells['9'] = {kind = 'jail', locked = true}")      # the brain's killer_cell, the cycle after he is taken back
    t = g.G.t
    g.run(t + 400)
    assert g.held(9), "the very next look of the watcher"
    g, him = world(want=0, cell=True, t=60000)               # and a fort with no cell at all
    while not g.held(9) and g.G.t < 80000:
        g.run(g.G.t + 100)
    assert g.held(9) and g.G.t - 60000 <= 5 * 1200, g.G.t


if __name__ == "__main__":
    finish()
