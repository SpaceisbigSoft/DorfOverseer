"""(0.118 weres, second round) What the two outside readers found true in the vaults, the seal and the killers' cells.

    python tests/test_118_weres_outside.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
import test_106_weres as W  # noqa: E402
import test_110_beasts_seal as S  # noqa: E402
import test_i114_killer_cell as K  # noqa: E402
import test_r140_g7 as G  # noqa: E402


# --- the vaults

@test("vaults: the rock round one cursed is dug away under the full moon: into the other cell that beat, his six days counted on; none ready: no longer on the books as walled in")
def _():
    need_lua()
    for other in (True, False):
        w = W.World()
        W.one_inside(w)
        uid = "4"
        key, tick = w.state().inside[uid].key, w.state().inside[uid].tick
        if not other:
            for k, v in w.state().vaults.items():
                if k != key:
                    v.phase = "dig"
        v = w.state().vaults[key]
        w.G.tiles[f"{int(v.x) + 1},{int(v.y)},10"] = "FLOOR"
        w.run(int(w.G.t) + 200)
        now = w.state().inside[uid]
        if other:
            assert now and now.key != key and now.tick == tick and w.held(int(uid)), w.log()
            assert w.E.TH.load_state().cells[uid].zone == now.key          # (the record the squads' rules read)
        else:
            assert now is None and w.G.moon and len(list(w.G.moon.values())), w.log()      # (moon_cell asked for him)
        assert w.state().vaults[key].phase == "bad" and w.log("not_shut")


@test("vaults: a vampire whose state can't be read stays behind his wall, in the watcher's look and in the last resort; one dead there with the watcher gone: his wall comes down")
def _():
    need_lua()
    w, _u = W.guard_world()
    uid = next(iter(w.state().inside.keys()))
    w.x("F.load_state().inside[a].mad = 'vampire'", uid)
    w.x("E.df.mood_type = {Berserk = 7}; local r = E.reqscript; E.reqscript = function(n) if n == 'ai-lurkers' then error('not read') end return r(n) end")
    w.run(int(w.G.t) + 12000)
    assert w.state().inside[uid], w.log()
    w.x("rawset(_G, 'ai_weres_watch', nil)")
    w.E.W.vault_rescue()
    assert w.state().inside[uid], w.log()
    w.G.cit[int(uid)].dead = True
    n = w.G.removals or 0
    w.E.W.vault_rescue()
    assert w.state().inside[uid] is None and (w.G.removals or 0) == n + 1


# --- the seal

@test("seal: the report's own look every 100 ticks does not put the watcher's off: a wall plan that went is ordered again")
def _():
    need_lua()
    w = S.World()
    w.seal([1267], destroyer="Paddlecrevice")
    w.F.beat()
    assert len(w.walls()) == 3 and w.G.placed == 3
    w.G.by["14,24,5"] = None
    for _i in range(20):
        w.G.t += 100
        w.F.report()
        w.F.beat()
    assert w.G.placed == 4


@test("seal: its door broken and off the seal's record: told as lost till a door is locked there again; one shut by its lever alone is told; a plan given anew still knows the beast breaks doors")
def _():
    need_lua()
    w = S.World()
    w.look()
    rec = w.G.td.sealed["all caverns"]
    w.G.blds[1267] = None
    w.G.by["15,25,5"] = None
    w.F.doors_lost(rec, w.lua.table_from([]))
    rec.ids = w.lua.table_from([])
    assert [(r["door"], r["state"], r["x"]) for r in w.look()] == [(1267, "lost", 15)]
    r = w.F.act_keep(w.lua.table_from({"on": True}))
    assert r.holds is False
    w.G.door(1400, 15, 25)
    w.G.blds[1400].door_flags.forbidden = True
    rec.ids = w.lua.table_from([1400])
    assert [r["door"] for r in w.look()] == [1400]
    w = S.World()
    w.seal([], destroyer="Paddlecrevice", pulled=w.lua.table_from({"1267": 118}))
    w.G.blds[1267].door_flags.closed = True
    r = w.look()[0]
    assert r["state"] == "lever" and "its lever alone" in r["why"] and not w.walls(), r
    w.F.act_keep(w.lua.table_from({"on": True}))
    assert w.G.td.seal_plan.destroyer == "Paddlecrevice"


def bridged(L, E):
    G.place(L, E, [G.HOME, G.BEAST])
    b = E.G.tiles["113,154,134"] = L.table_from({"id": 700, "lever": 118, "jobs": L.table_from([]),
                                                 "gate_flags": L.table_from({"raised": False, "raising": False, "lowering": False})})
    E.G.entrances[1] = G.T(L, {"id": 1, "kind": "cavern", "equipment": [{"id": 609, "kind": "door"}],
                               "outer": [{"id": 700, "kind": "bridge", "lever_id": 118}]})
    return E.G.tiles["113,154,134"]


@test("seal: a drawbridge it raised and that stands down again is raised once more, not within 300 ticks of the pull; on its way up at the opening: kept for the next")
def _():
    L, E = G.lua_rig()
    b = bridged(L, E)
    assert G.seal(L, E, {"destroyer": "Crawledace"}).raised == 1 and b.gate_flags.raised
    b.gate_flags.raised = False
    n = len(E.G.pulls)
    G.seal(L, E, {"destroyer": "Crawledace"})
    assert len(E.G.pulls) == n
    E.df["global"].cur_year_tick = 400
    G.seal(L, E, {"destroyer": "Crawledace"})
    assert len(E.G.pulls) == n + 1 and b.gate_flags.raised is True
    b.gate_flags.raised, b.gate_flags.raising = False, True
    r = E.seal_cavern("all caverns", G.T(L, []), True, False)
    assert r.bridges_held and E.load_state().sealed["all caverns"].raised["700"] == 118


@test("seal: a new beast while a bridge of the last seal is still up: a seal again (no `opening`), its days from now, the bridge still its own; the last one's rest is no seal in place")
def _():
    L, E = G.lua_rig()
    b = bridged(L, E)
    G.seal(L, E, {"destroyer": "Crawledace"})
    E.G.mods["ai-gates"].bridge_hold = L.eval("function() return true end")
    assert E.seal_cavern("all caverns", G.T(L, []), True, False).bridges_held
    assert E.load_state().sealed["all caverns"].opening is True
    from planner_seal_proof import _sealed
    assert _sealed({"threats": {"sealed": {"all caverns": {"doors": 0, "opening": True}}}}) is False
    assert _sealed({"threats": {"sealed": {"all caverns": {"doors": 1}}}}) is True
    E.df["global"].cur_year_tick = 5000
    assert G.seal(L, E, {"destroyer": "Crawledace"}).ok
    rec = E.load_state().sealed["all caverns"]
    assert rec.opening is None and rec.tick >= 5000 and rec.raised["700"] == 118 and b.gate_flags.raised
    # its door broken between two beats: not "in place"
    E.G.tiles["111,154,134"] = None
    E.df["global"].cur_year_tick = 5050
    r = E.seal_watch_beat()
    assert r.skipped != "in place" and r.open_or_lost and r.open_or_lost[1].why == "lost", dict(r)


# --- the killers' cells

@test("cells: the doors opened for the haulers: the loads are ordered in that very call")
def _():
    need_lua()
    lua, env, w = K.world()
    seen = []
    old = env.larder_feed
    env.larder_feed = lambda c, *a: (seen.append((c.locked, c.restock is not None)), old(c, *a))[1]
    _u, d = K.locked_in(lua, env, w)
    seen.clear()
    r = K.cell(lua, env, [3])
    assert r["stocking"] == ["Dent"] and d.door_flags.forbidden is False
    assert seen[-1] == (False, True), seen


@test("cells: one in were form at the last thirst: the report feeds him behind his lock; a calm one is let out; a door that won't be unlocked keeps him on record and fed")
def _():
    need_lua()
    for case in ("were", "calm", "refused"):
        lua, env, w = K.world()
        u, d = K.locked_in(lua, env, w)
        if case == "were":
            u.race, u.enemy.normal_race = 1301, 1
        if case == "refused":
            U = env.reqscript("ai-util")
            U.lock_door = lua.eval("function(b, on) if not on then return false, false end b.door_flags.forbidden = true return true, true end")
        u.counters2.thirst_timer = 46000
        env.report()
        c = env.state().cells["3"]
        if case == "calm":
            assert d.door_flags.forbidden is False and c.out, dict(c)
        else:
            assert d.door_flags.forbidden is True and c.locked and u.counters2.thirst_timer == 0 and len(list(c.doors.values())) == 1, (case, dict(c))
            assert (c.unlock_error is not None) is (case == "refused")


@test("cells: a room with a door first, for a murderer too; his door broken: another room, the old one's pile not taken for the new one's; twelve suspects more push no prisoner off the list")
def _():
    need_lua()
    lua, env, w = K.world()
    w.dungeons[1] = K.T(lua, {"id": 490, "x1": 11, "y1": 11, "x2": 12, "y2": 12, "z": 100, "assigned_unit_id": -1})      # a jail with no door, nearer
    u, d = K.locked_in(lua, env, w)
    c = env.state().cells["3"]
    assert c.zone == 500 and c.locked and d.door_flags.forbidden
    pile = c.pile
    w.bedrooms[2] = K.T(lua, {"id": 501, "x1": 40, "y1": 20, "x2": 42, "y2": 22, "z": 100, "assigned_unit_id": -1})
    w.door(K.T(lua, {"id": 601, "x": 43, "y": 21, "z": 100}))
    w.doors[1] = w.doors[2]
    w.doors[2] = None
    env.doors_look(env.df["global"].cur_year_tick)
    assert not env.state().cells["3"].locked
    K.cell(lua, env, [3])
    c = env.state().cells["3"]
    assert c.zone == 501 and c.pile != pile and not c.locked, dict(c)
    src = (ROOT / "lua/ai-killers-cell.lua").read_text(encoding="utf-8")
    assert "if not out.list[i].cell then table.remove(out.list, i) end" in src


@test("cells: another gone berserk is put away: the brain's word on the first killer stands")
def _():
    need_lua()
    lua, env, w = K.world()
    _u, d = K.locked_in(lua, env, w)
    K.cell(lua, env, [3], urgent=[3])
    env.cell(K.T(lua, {"units": [3, 77], "urgent": [77], "keep_urgent": True}), False)
    assert d.door_flags.forbidden is True and env.state().cells["3"].urgent_brain
    K.cell(lua, env, [3])
    assert env.state().cells["3"].urgent_brain is None
    import planner_killers as PK
    row = K.krow(5, "Turned", conf="certain", changed=True)
    assert PK._urgent_holds(K.state([row]), None, [5], K.cfg) == {5: "is transformed"}


if __name__ == "__main__":
    finish()
