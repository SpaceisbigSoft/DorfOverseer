"""(0.118 mend, defence) What the two outside readers found true in the joined 0.118: one test for each finding mended.

    python3 tests/test_118m_defence_readers.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
import test_118_siege_round2 as R2  # noqa: E402
import test_118_weres_outside as WO  # noqa: E402
import test_1072_army as A72  # noqa: E402
import test_110_army_kinds as AK  # noqa: E402
import test_r1_g4 as R1  # noqa: E402



def rig(name: str) -> SimpleNamespace:
    """Another test file without its tests and its last line, a bare finish() that would end this run."""
    f = ROOT / f"tests/{name}.py"
    space = {"__name__": name, "__file__": str(f)}
    exec(compile(f.read_text(encoding="utf-8").rsplit("\nfinish()", 1)[0], str(f), "exec"), space)  # noqa: S102
    return SimpleNamespace(**space)


AW, GW = rig("test_118_army_whole"), rig("test_118_gates_whole")
F, H, S, K, SEAL, W = R2.F, R2.H, R2.S, WO.K, WO.S, WO.W


@test("posts: a wall beside the tunnel before a gate moved in is not dug out: the tunnel is outside, though on the inside's map")
def _():
    need_lua()
    lua, env, w = S.world()
    w.thick()
    e = w.G.GATES.entrances[1]

    def digs():
        return {(c["x"], c["y"]) for c in S.py(env.survey(e, w.inside, env.tile, lua.table())[1])["dig"]}
    assert (18, 9) in digs()
    w.set(17, 8, S.T(lua, {"shape": "FLOOR", "material": "STONE", "walk": True}))
    k = (int(e.z) * 4096 + 8) * 4096 + 17
    w.inside[k] = True
    w.G.GATES.entrances[2] = lua.table_from({"porch": lua.table_from({k: True})})       # (another entrance's counts too)
    assert (18, 9) not in digs() and (24, 9) in digs(), digs()


@test("hole: its walls all ordered, the other gate shut by another hand: they come off, the hole is kept; ordered again once it opens")
def _():
    w = H.hole()
    assert w.act("defence_mend", fast=True)["ok"]
    H.look(w, 2)
    w.lua.execute("W.old = W.BR.GAME.way_out W.BR.GAME.way_out = function() return 'held' end")
    H.look(w, 8)
    b = w.report()["breach"]["open"]
    assert not list(w.W.orders.values()) and "not the AI's to open" in b["why"], b
    w.lua.execute("W.BR.GAME.way_out = W.old")
    H.look(w, 2)
    assert len(list(w.W.orders.values())) == 1


@test("hole: another siege before the first one's hole is walled: what is cut now is written down too, the old hole is no way in of the fort's")
def _():
    w = H.hole()
    H.look(w, 1)                                                          # (that siege is over)
    w.W.foe(5, 30, 100)
    w.lua.execute("""W.BR.GAME.cuts = function() return {{x = 20, y = 56, z = 100}} end
                     W.BR.GAME.solid = function(p) return W.raw(p.x, p.y, p.z).shape == 'WALL' end""")
    H.look(w, 2)
    w.W.set(20, 30, 56, 56, 100, "FLOOR")
    w.W.changed()
    H.look(w, 15)
    b = w.report()["breach"]
    assert b["open"]["y"] == 44 and b["open"].get("more") == 1 and b["known"] == 1, b


@test("cells: his room is no good, or he is wanted no more, and its door will not be unlocked: he stays on record till it is")
def _():
    need_lua()
    for how in ("not wanted", "no door found"):
        lua, env, w = K.world()
        _u, d = K.locked_in(lua, env, w)
        U = env.reqscript("ai-util")
        old = U.lock_door
        U.lock_door = lua.eval("function(b, on) if not on then return false, false end b.door_flags.forbidden = true return true, true end")
        if how == "no door found":
            env.state().cells["3"].zone = 9999                            # (its zone gone)
            K.cell(lua, env, [3])
        else:
            K.cell(lua, env, [])
        c = env.state().cells["3"]
        assert c is not None and len(list(c.doors.values())) == 1 and d.door_flags.forbidden, (how, c)
        U.lock_door = old
        K.cell(lua, env, [])
        assert env.state().cells["3"] is None and not d.door_flags.forbidden, how


@test("seal: a door it took on and that is broken before the next look is told as lost; a new one ordered there is no door yet")
def _():
    need_lua()
    w = SEAL.World()
    w.F.door_at(w.G.blds[1267])
    rec = w.G.td.sealed["all caverns"]
    w.G.blds[1267] = None
    w.G.by["15,25,5"] = None
    w.F.doors_lost(rec, w.lua.table_from([]))
    rec.ids = w.lua.table_from([])
    assert [(r["door"], r["state"]) for r in w.look()] == [(1267, "lost")]
    w.G.door(1400, 15, 25)
    b = w.G.blds[1400]
    b.door_flags.forbidden = True
    b.getBuildStage, b.getMaxBuildStage = w.lua.eval("function() return 0 end"), w.lua.eval("function() return 1 end")
    assert [(r["door"], r["state"]) for r in w.look()] == [(1267, "lost")]
    b.getBuildStage = w.lua.eval("function() return 1 end")
    assert not w.look()


@test("seal: the locking of a door tells where it stands")
def _():
    L, E = WO.G.lua_rig()
    told = L.table()
    E.G.mods["ai-feat-seal"] = L.eval("function(t) return {door_at = function(b) t[#t + 1] = b.id end} end")(told)
    WO.G.seal(L, E, {})
    ids = list(E.load_state().sealed["all caverns"].ids.values())
    assert ids and sorted(told.values()) == sorted(ids), (list(told.values()), ids)


@test("shelter: less the beast's level only when most civilians can come to what is left, and not by the beast")
def _():
    PS, was = R1.PS, R1.PS._line_levels
    PS._line_levels = lambda s, near=True: {160}
    try:
        def ask(**kw):
            sp = R1.splan([R1.cand(160, 5, wells=1), R1.cand(161, 9, wells=1, **kw)], R1.titan_inside(3), current=[160, 161])
            p, n = [], []
            assert PS._less_beast_level(R1.state(sp), sp, R1.CFG, [160, 161], 20, p, n)
            return SimpleNamespace(p=[x.action["levels"] for x in p], n=n)
        assert ask(civ_unreached=0).p == [[161]] and ask(civ_exposed=4).p == [[161]]
        for bad in ({"reached": 3, "civ_unreached": 17}, {"civ_exposed": 15}):
            r = ask(**bad)
            assert not r.p and "stays as it is" in r.n[0], (bad, r)
    finally:
        PS._line_levels = was


@test("the 12 tiles count from the gate itself, at the end of a long tunnel")
def _():
    t = GW.LUA.table_from
    e = t({"outs": t({GW.KEY(20, 5, 1): True}), "equipment": t({1: t({"id": 9, "x1": 50, "x2": 50, "y1": 4, "y2": 6, "z": 1})})})
    assert GW.M.distance_to(e, t({"x": 45, "y": 5, "z": 1})) == 5


@test("the watcher fails: one bridge is up, the other was refused: that one is asked again at once, the first is not pulled down")
def _():
    B, t = GW.B0, GW.B0["LUA"].table_from
    E, G = B["bridge_rig"]()
    G.units[1] = B["unit"](G, 100, 149, 171, own=False, danger=True) or G.units[1]
    G.blds[10] = t({"id": 10, "x1": 108, "y1": 151, "x2": 108, "y2": 151, "z": 171, "jobs": t({}),
                    "gate_flags": t({"raised": False, "raising": False, "lowering": False})})
    E.GATES.entrances[1].equipment[2] = t({"id": 10, "kind": "bridge", "lever_id": 138, "x1": 108, "y1": 151, "x2": 108, "y2": 151, "z": 171})
    E.GATES.entrances[1].outer = t({})
    E.bridge_hold = B["LUA"].eval("function(b) if b.id == 10 then return true, 'own on it' end return false end")
    E.dfhack.run_command_silent = B["LUA"].eval("""function(G) return function(_, _, _, id)
        table.insert(G.pulled, tonumber(id)); return '', CR_OK end end""")(G)     # (taken, nothing moved yet)
    E.close_threatened_gates(False)
    first = list(G.pulled.values())
    assert first == [137], first
    E.bridge_hold = B["LUA"].eval("function() return false end")
    E.close_threatened_gates(False)
    assert list(G.pulled.values()) == [137, 138], list(G.pulled.values())
    E.close_threatened_gates(False)
    assert list(G.pulled.values()) == [137, 138]


@test("call: two ready men over the river are no company for him: his order stands; on his side they are")
def _():
    for river, orders in ((True, 1), (False, 0)):
        L, C, g = F.world(F.FOE + "SHUT = true man(7, 1, -10, 4) man(7, 2, -12, 4) man(7, 3, -14, 4)")
        L.globals().OLD = C.dfhack.maps.getWalkableGroup
        if river:
            C.dfhack.maps.getWalkableGroup = L.eval("function(p) if p.x == -12 or p.x == -14 then return 9 end return OLD(p) end")
        C.set(True)
        L.execute("kill(7)")
        g.beat()
        g.beat(300)
        assert g.own(7, 1)[0] == orders, (river, g.own(7, 1))


@test("call: told to stand and pushed a step off his tile by the one who came: he fights")
def _():
    L, C, g = F.world(F.FOE + "MODS['ai-past-beast'].instead = function() return nil end " + "SHUT = true man(7, 1, -10, 4) kill(7)")
    C.set(True)
    assert g.own(7, 1)[0] == 1
    g.UNITS[1].x = -11
    L.execute("FOES[1].pos.x = -13")
    g.beat()
    assert g.own(7, 1)[0] == 0


@test("vaults: dead behind his wall, the watcher gone, the wall's removal refused: asked again the next time")
def _():
    need_lua()
    w, _u = W.guard_world()
    uid = next(iter(w.state().inside.keys()))
    w.x("rawset(_G, 'ai_weres_watch', nil)")
    w.G.cit[int(uid)].dead = True
    w.x("G.real = E.W.VAULT_DO.remove; E.W.VAULT_DO.remove = function() return false end")
    w.E.W.vault_rescue()
    assert w.state().inside[uid], w.log()
    w.x("E.W.VAULT_DO.remove = G.real")
    n = w.G.removals or 0
    w.E.W.vault_rescue()
    assert w.state().inside[uid] is None and (w.G.removals or 0) == n + 1


@test("a small fort's guard of two is drafted whatever the arms; soldiers away with the adults unread still count")
def _():
    s = A72.fort(sq=[A72.squad(1, 0)])
    rules_ = A72.player_rules(s)
    old = A72.off("gear_any_weapon_on")
    assert A72.GA.draft_pace(s, A72.Memory(), old, rules_, 11, [A72.squad(1, 0)])[0] == 2
    import planner_recovery as PR
    was, PR.soldiers_away = PR.soldiers_away, lambda _s: 4
    try:
        s["dwarves"]["adults"] = None
        assert A72.GA.draft_pace(s, A72.Memory(), old, rules_, 12, [A72.squad(1, 0)])[0] == 3
    finally:
        PR.soldiers_away = was


@test("a mace squad with bare men and not one weapon lying free: its maces are ordered; spares not told apart: no guess")
def _():
    from planner import Memory
    from planner_gear_state import gear_mem
    for row in ("none", "empty", "not told"):
        s = AK.fort()
        q = next(q for q in s["military"]["squads"] if q["id"] == 211)
        q["ai_uniform"], q["power"]["armed"] = "Melee, metal armor |weapon:" + AK.MACE, 6
        g = s["military"]["gear"]
        g["spare_weapons"] = []
        if row != "empty":
            g.pop("spare_weapons")
        if row == "not told":
            g["spare"]["weapons"] = 3
        m = Memory()
        gear_mem(m)["kinds"] = {"211": "mace"}
        a, _p = AK.got(s, m)
        assert (a[:1] == [{"type": "work_order", "recipe": "metal_mace", "amount": 4, "material": "INORGANIC:STEEL"}]) is (row != "not told"), (row, a)


@test("lua: the volunteer who comes to lead the training squad keeps his axe; another squad's leader puts it down")
def _():
    need_lua()
    from lua_modules_util import module_src
    from lupa.lua53 import LuaRuntime
    head = AW.DRAFT.split("-- nine men whose captain died")[0] + """
        local TRAIN = false
        local before = env.reqscript
        env.reqscript = function(n)
            if n == 'ai-training-squad' then return {marks = function() return TRAIN and {['10'] = true} or {} end} end
            return before(n)
        end
        for _, train in ipairs({true, false}) do
            TRAIN = train
            empty_seat(3, 2); citizens = {}
            for i = 11, 15 do citizens[#citizens + 1] = person(i, {labors = {'CUTWOOD'}}) end
            env.fill(10, 1, tostring)
            assert(sq.positions[0].occupant == 11, 'seated')
            assert((dropped[11] == nil) == train, tostring(train) .. ': ' .. tostring(dropped[11]))
        end
        return 'ok'"""
    assert LuaRuntime(unpack_returned_tuples=True).execute(head, module_src("ai-military.lua")) == "ok"


if __name__ == "__main__":
    finish()
