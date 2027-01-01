"""(0.112) What the outside reader found between the fighting's branches: a cell locked on a passer-by, squads counted at a
hole they were never sent to, a tunnel's last tile hidden for a day, old bolt thrower refusals, traps with a job crowded out.

    python tests/test_112_mend_fight.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

import features  # noqa: E402
import planner_siegecraft as C  # noqa: E402
import test_112_cell_shut as J  # noqa: E402
import test_112_refuge_alarms as T  # noqa: E402
import test_112_siege_craft as S  # noqa: E402
from defence_world import World, back  # noqa: E402

DAY = 1200


@test("lua: a cell's door found unlocked is locked on him alone: not on a passer-by with him, and not at all once he is out")
def _():
    lua, env, w, u, doors, ask, cell = J.jail()
    w.apart = True
    ask(), ask(), ask()
    door = doors[0].door_flags
    door.forbidden = False
    other = w.unit(J.K.T(lua, {"id": 8, "name": "Urist", "citizen": True, "pos": {"x": 90, "y": 162, "z": 164}, "flags1": {}}))
    env.doors_look(5)
    assert door.forbidden is False and cell()["locked"] is True, "somebody else is in there"
    other.pos.x = 119
    env.doors_look(6)
    assert door.forbidden is True and cell()["locked"] is True and cell()["relocked"] == 1
    door.forbidden = False
    u.pos.x, other.pos.x = 119, 90
    env.doors_look(7)
    assert door.forbidden is False and not cell().get("locked"), "he walked out: the cell action has him back"


@test("the breach asks free squads and leaves fixed gate guards and archers at their posts")
def _():
    c = S.Ctx()
    s = S.dug()
    first, second = S.squad(3), S.squad(4)
    s["military"]["squads"] = [first, second, S.squad(5, orders=1, ai_orders=1, guarding=True)]

    def ask(t):
        s["date"]["tick"] = t
        c.now = S.abs_tick(s)
        C.note(s, c.memory, c.cfg)
        return [p.action for p in S.ask(C.dig_rule, s, c)[0]]

    def answer(a, r):
        features.record(a, r, c.memory, c.now, c.cfg, "defence_breach")
    a = ask(1000)[0]
    assert a["squads"] == [3, 4]
    assert ask(1100) == [a], "never sent: asked again"
    answer(a, {"ok": False, "error": "no inside floor"})
    assert ask(1200) == [a], "refused: asked again"
    answer(a, {"ok": True, "squads": [3]})
    first.update(orders=1, guarding=True, gate_guard_used=True)
    assert [x["squads"] for x in ask(1300)] == [[4]], "one took it"
    answer(dict(a, squads=[4]), {"ok": True, "squads": [4]})
    second.update(orders=1, guarding=True, gate_guard_used=True)
    assert ask(1400) == []
    assert ask(1500 + DAY) == [], "both still hold their fixed post"
    first.update(orders=0, guarding=False, gate_guard_used=False)
    assert [x["squads"] for x in ask(1600 + DAY)] == [[3]], "one guard was released"


@test("lua: a tunnel eleven tiles long, its mouth through and mapped at once: the last tile is news within 400 ticks, not a day")
def _():
    w = World()
    w.W.BR.look()
    w.W.tick += 100
    w.W.foe(5, 30, 100)
    w.W.BR.look()
    w.lua.execute("""return function(W)
      W.pick = 20
      W.BR.GAME.cuts = function() return W.pick <= 30 and {{x = W.pick, y = 44, z = 100}} or {} end
      W.BR.GAME.solid = function(p) return W.raw(p.x, p.y, p.z).shape == 'WALL' end end""")(w.W)
    maps = w.W.maps
    for x in range(20, 31):
        w.W.pick = x
        w.W.tick += 50
        w.W.BR.look()
        w.W.set(x, x, 44, 44, 100, "FLOOR")
        w.W.changed()
    assert not w.report()["breach"].get("open")
    w.W.pick, ticks = 31, 0
    while not w.report()["breach"].get("open") and ticks < 2000:
        w.W.tick += 100
        ticks += 100
        w.W.BR.look()
    o = w.report()["breach"].get("open")
    assert o and (o["x"], o["y"]) == (20, 44) and ticks <= 400, (o, ticks)
    assert w.W.maps - maps <= 4, w.W.maps - maps
    w.W.foe(None)
    w.W.BR.look()
    d = back(w.W.site["ai-overseer/defence-breach"])
    assert not {"cut", "at", "due"} & set(d), d


@test("lua: a bolt thrower refused before 0.112 for quickfort's nine tiles is refused no more in the report either; other refusals stand")
def _():
    w = World()
    w.lua.execute("""return function(W) local d = W.WK.GAME.load(); d.no = {
      ['bolts:20,50,100'] = {why = 'build_unsuitable: 5', tick = W.tick, n = 4},
      ['bolts:20,70,100'] = {why = 'build_unsuitable: 5', tick = W.tick, n = 1, v = 2},
      ['room:20,50,100'] = {why = 'build_unsuitable: 5', tick = W.tick, n = 1}}; W.WK.GAME.save(d) end""")(w.W)
    assert set(w.report()["refused"]) == {"bolts:20,70,100", "room:20,50,100"}, w.report()["refused"]


@test("lua: nine old cage traps with no cage don't hide the one trap whose job nobody took")
def _():
    lua, W = T.traps()
    L = lua.table_from
    for i in range(1, 10):
        W.trap(i, 3, 0, L([2]))
    W.trap(10, 1, 1, L([2]), 1, 99)                 # a mechanic is on his way
    W.T.traps_report()
    W.tick = W.tick + DAY
    W.trap(11, 1, 1, L([2]), 1)
    W.T.traps_report()
    W.tick = W.tick + 8 * DAY
    waits = back(W.T.traps_report())["waits"]
    assert [x["id"] for x in waits] == [11, 1, 2, 3, 4, 5, 6, 7], waits
    acts, notes = T.ask(waits)
    assert acts == [{"type": "defence_traps", "days": 7}], (acts, notes)


if __name__ == "__main__":
    finish()
