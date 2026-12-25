"""(0.112, 5.5) Besiegers who open a way of their own: seen, told, waited for behind the rock, the alarm not lowered on
them; the hole known for theirs with a gate standing open. brain/planner_siegecraft.py, lua/ai-army-kinds.lua.

    python tests/test_112_siege_craft.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

import features  # noqa: E402
import planner_alarm_held as H  # noqa: E402
import planner_defence as D  # noqa: E402
import planner_holdfast as HF  # noqa: E402
import planner_siegecraft as C  # noqa: E402
from planner_core import PLANNER_CONFIG, abs_tick  # noqa: E402
from test_110_defence_brain import Ctx, ask, fort  # noqa: E402

features.load()
DAY = 1200
TROLL = {"id": 1, "invader": True, "name": "Troll", "can_reach_dwarves": False, "layer": "upper_levels", "pos": {"x": 8, "y": 44, "z": 100}}


def squad(i, **kw):
    return dict({"id": i, "orders": 0, "members": 8, "armed": 8, "power": {"power": 9.0}}, **kw)


def dug(d=6, squads=(3, 4), t=1000, digs=True, **kw):
    s = fort(military={"squads": [squad(i) for i in squads]}, civ_alert_ready=True,
             others_on_map={"threats": [dict(TROLL)], "threats_that_can_reach_dwarves": 0}, **kw)
    s["date"]["tick"] = t
    s["defence"]["army"] = {"ok": True, "kinds": {"digger": 2, "ram": 1}, "units": [{"id": 1, "kind": "digger"}],
                            "digs": [{"x": 12, "y": 44, "z": 100, "to": {"x": 12 + d, "y": 44, "z": 100, "d": d}}] if digs else []}
    return s


def cycle(s, c):
    c.now = abs_tick(s)
    C.note(s, c.memory, c.cfg)
    got = ask(D.breach_rule, s, c)[0]
    got += ask(C.dig_rule, s, c)[0]
    for p in got:
        D.posted(p.action, {"ok": True}, c.memory, c.now)
    return got


@test("two trolls with picks cut six tiles from the inside: told once, the free squads behind that rock, once and not each cycle")
def _():
    c = Ctx()
    s = dug()
    got = cycle(s, c)
    assert [p.action for p in got] == [{"type": "guard_gate", "x": 18, "y": 44, "z": 100, "squads": [3, 4]}], got
    say = c.memory.ext["defence"]["say"]
    assert [e["what"] for e in say] == ["siege_kinds", "digging"] and "2 with picks" in say[0]["text"] and "6 tile(s)" in say[1]["text"], say
    s = dug(5, t=1100)                               # (nearer by a tile: the same place)
    s["military"]["squads"] = [squad(3, orders=1, ai_orders=1, guarding=True), squad(4)]
    s["defence"]["army"]["digs"][0]["to"]["x"] = 18
    assert [p.action["squads"] for p in cycle(s, c)] == [[4]], "the one that stands there is not sent again"
    assert len(c.memory.ext["defence"]["say"]) == 2
    s["military"]["squads"][1].update(orders=1, ai_orders=1, guarding=True)
    assert cycle(s, c) == []


@test("too far from the inside, or not read, or switched off: nobody moves; nobody cuts for half a day: it is over")
def _():
    c = Ctx()
    assert cycle(dug(11), c) == [] and not C.wait_at(c.memory)
    c = Ctx()
    s = dug()
    s["defence"]["army"] = {"ok": False}
    assert cycle(s, c) == []
    off = Ctx(defence_craft_on=False)
    assert cycle(dug(), off) == [] and not off.memory.ext["defence"].get("say")
    c = Ctx()
    cycle(dug(), c)
    cycle(dug(digs=False, t=1500), c)
    assert C.wait_at(c.memory), "a digger falls back and returns"
    cycle(dug(digs=False, t=1000 + 700), c)
    assert not C.wait_at(c.memory)


@test("at bad odds the gate's rule holds the hole too, not the gate nobody comes to: open or being cut")
def _():
    c = Ctx()
    s = dug()
    cycle(s, c)
    rows = s["others_on_map"]["threats"]
    g = HF.siege_gate(s, rows, c.memory)
    assert (g["x"], g["y"]) == (18, 44), g
    s["defence"]["breach"]["open"] = {"x": 20, "y": 44, "z": 100, "tick": 5, "tiles": 1}
    got = cycle(s, c)
    assert HF.siege_gate(s, rows, c.memory)["x"] == 20 and [p.action["x"] for p in got] == [20], got
    off = Ctx(defence_craft_on=False)
    cycle(s, off)
    assert HF.siege_gate(s, rows, off.memory)["y"] == 50


@test("the alarm is not lowered on enemies 'held off' who cut through, and goes up for them; not one the player took down")
def _():
    c = Ctx()
    s = dug()
    s["entrances"].update(scanned=True, citizens_outside=0, intruders_inside=[], armed=True)
    s["civ_alert"] = True
    cycle(s, c)
    now = c.now
    c.memory.ai_alert_raised = True
    c.memory.alarm_gov = {"on": {"tick": now - 40 * DAY, "cause": "reach"}, "held": {"since": now - 30 * DAY}}
    assert H.held_rows(s, c.cfg), "the made-up fort does hold them off"
    assert H.held_over(s, c.memory, c.cfg) == ""
    c.memory.ext["defence"].pop("dig_at")
    assert "held off" in H.held_over(s, c.memory, c.cfg)
    s["civ_alert"] = False
    c = Ctx()
    cycle(s, c)
    assert "civilians to the shelter" in C.alarm_up(s, c.memory, c.cfg)
    c.memory.alert_suppressed = [1]
    assert C.alarm_up(s, c.memory, c.cfg) == ""


def lua():
    need_lua()
    from lupa.lua53 import LuaRuntime
    L = LuaRuntime(unpack_returned_tuples=True)
    L.globals().SRC = (ROOT / "lua/ai-army-kinds.lua").read_text(encoding="utf-8")
    return L, L.execute("""
      local e = setmetatable({}, {__index = _G})
      assert(load(SRC, 'kinds', 't', e))()
      local W = {units = {}, cuts = {}, walls = {}, inside = {}, mapped = true}
      e.GAME.units = function() return W.units end
      e.GAME.attacks = function() return {[7] = W.cuts} end
      e.GAME.wall = function(p) return W.walls[p.x .. ',' .. p.y .. ',' .. p.z] ~= false end
      e.GAME.inside = function(x, y, z) if not W.mapped then return nil end return W.inside[x .. ',' .. y .. ',' .. z] == true end
      W.report, W.where = e.report, e.where
      return W""")


@test("lua: in sight and beside the rock only; the nearest tile inside; a tile cut through is none; unread is not 'nobody'")
def _():
    L, w = lua()
    t = w.report
    SCENE = """return function(W)
      W.units = {{id = 1, x = 11, y = 5, z = 9, attack = 7, pick = true, role = 'HEAVY', breaker = true}, {id = 2, x = 50, y = 5, z = 9, attack = 7, role = 'RAM'},
                 {id = 3, x = 50, y = 5, z = 9, attack = 7, role = 'ENGINEER'}, {id = 4, x = 50, y = 5, z = 9, attack = 7, role = 'MAIN_FORCE'},
                 {id = 5, x = 50, y = 5, z = 9, attack = 7, role = 'SUPPORT', breaker = true}}
      W.cuts = {{x = 12, y = 5, z = 9}, {x = 13, y = 5, z = 9}, {x = 90, y = 5, z = 9}}
      W.inside['20,5,9'] = true
      W.inside['30,5,9'] = true
    end"""
    L.execute(SCENE)(w)
    r = t()
    assert r.ok and (r.kinds.digger, r.kinds.ram, r.kinds.engineer, r.kinds.breaker) == (1, 1, 1, 1), dict(r.kinds)
    assert len(r.digs) == 1 and r.digs[1].x == 13 and (r.digs[1].to.x, r.digs[1].to.d) == (20, 7), "one a cluster, the nearest"
    assert [p.x for p in w.where().values()] == [12], "the watch's own look: where, and no way in"
    w.walls["13,5,9"] = False
    assert t().digs[1].x == 12
    w.mapped = False
    assert t().digs[1].to is None
    w.units = None
    assert t().ok is False


@test("lua: a tunnel dug while a gate stands open is the besiegers' where they were seen cutting, and nobody's where not")
def _():
    from defence_world import World
    for seen in (True, False):
        w = World()
        w.W.BR.look()
        w.W.tick += 100
        w.W.foe(5, 30, 100)
        w.W.BR.look()
        w.W.tick += 100
        put = w.lua.execute("""return function(W, on)
          W.BR.GAME.cuts = function() return on and {{x = 21, y = 44, z = 100}, {x = 27, y = 44, z = 100}} or {} end
          W.BR.GAME.solid = function(p) return W.raw(p.x, p.y, p.z).shape == 'WALL' end end""")
        put(w.W, seen)
        w.W.BR.look()
        w.W.tick += 100
        w.W.set(20, 30, 44, 44, 100, "FLOOR")
        w.W.changed()
        for _ in range(3):
            w.W.BR.look()
            w.W.tick += 100
        o = w.report()["breach"].get("open")
        assert bool(o) is seen and (not seen or (o["x"], o["y"]) == (20, 44)), (seen, o)


if __name__ == "__main__":
    finish()
