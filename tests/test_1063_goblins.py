"""(0.106.3) Armed invaders beside the workers: the game's own watch raises the alarm.

The bench's goblins of 23 Dec (scn-20261223142116-4b34, fort B's copy, ticks of
251): placed about 3050, first told to the brain at 3099 (the arrival event),
alarm by the brain's cycle of 3146; dead at 3294 (x85 y138) and 3453 (x77 y130),
the gate (a lever's hatch, x108 y149) shut by 3206 with both outside.

    python tests/test_1063_goblins.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, skip, test  # noqa: E402
import test_106_arrivals as TA  # noqa: E402
import test_r29_siege as TS  # noqa: E402
import test_r32_gate_lead as TG  # noqa: E402
from planner import PLANNER_CONFIG  # noqa: E402,F401
from features import f_arrivals as FA  # noqa: E402

PLACED, BRAIN = 3050, 3146
# (unit, x, y, z) as the journal's arrival events have them
GOBLINS = [(17055, 85, 163, 169), (17056, 84, 164, 169), (17057, 84, 168, 169), (17058, 79, 171, 169), (17059, 83, 168, 169)]
DEAD = [(16783, 85, 138, 169), (16786, 77, 130, 169)]
MORE = r"""
local W = ...
local D = W.env.dfhack.units
for _, n in ipairs({'isInvader', 'isMerchant', 'isDiplomat'}) do D[n] = function(u) return u[n] == true end end
D.isActive = function(u) return u.away ~= true end
W.env.df.inv_item_role_type = {Weapon = 1, Worn = 2}
W.env.df.item_type = {WEAPON = 24, ARMOR = 25}
W.env.dfhack.maps.getWalkableGroup = function(p) return W.groups and W.groups(p) or 1 end
function W.gear(u, what, guest)
  u.flags2 = {visitor = guest == true, visitor_uninvited = false}
  if what == 'unread' then return u end
  local function item(kind, mode) return {mode = mode, item = {getType = function() return kind end}} end
  u.inventory = what == 'sword' and {item(25, 2), item(24, 1)} or {item(25, 2)}
  return u
end
function W.move(u, x, y) u.pos.x, u.pos.y = x, y end
"""


def world(tick=PLACED - 100):
    if TA.LuaRuntime is None:
        skip("needs the lupa package (pip install lupa)")
    L, W, unit = TA.world(tick)
    L.execute(MORE, W)
    return L, W, unit


def foe(W, unit, i=900, x=85, y=163, z=169, what="sword", guest=False, **kw):
    return W.gear(unit(**{"id": i, "x": x, "y": y, "z": z, "isInvader": True, "isDanger": True, "name": "Goblin", **kw}),
                  what, guest)


def rows(W):
    return list(TA.rep(W).seen.values())


@test("the bench's goblins replayed: the alarm within one beat (50 ticks) of the placing, before the brain's cycle; one "
      "row for the five; the jobs of both dropped, the recruit's without a weapon too; the gate watcher armed")
def _():
    L, W, unit = world()
    a, b = (unit(id=i, citizen=True, busy=True, x=x, y=y, z=z) for i, x, y, z in DEAD)
    W.gear(b, "none").military.squad_id = 192
    W.arm()
    W.run(PLACED - 1)
    for g in GOBLINS:
        foe(W, unit, *g)
    W.run(PLACED + 50)
    r = rows(W)
    assert W.alarms == 1 and len(r) == 1 and r[0].count == 5 and r[0].kind == "invaders", r
    came = 251 + 1                                               # (the fake's year)
    assert r[0].alarm_tick - came * 403200 <= PLACED + 50 < BRAIN and r[0].near == 25, r[0].near
    assert W.dropped == 2 and r[0].called_in == 2 and "4 more" in r[0].name
    W.run(PLACED + 100)
    assert W.G.GATES.armed and rows(W)[0].gates_over == "left to the gate watcher" and W.alarms == 1


@test("an armed soldier outside is no reason for the alarm, and keeps his orders")
def _():
    L, W, unit = world()
    W.gear(unit(id=1, citizen=True, busy=True, squad=5, x=85, y=138, z=169), "sword")
    W.arm()
    W.run(PLACED)
    foe(W, unit)
    W.run(PLACED + 200)
    assert W.alarms == 0 and W.dropped == 0


@test("no false alarm: a guest, a trader, an envoy, a prisoner, a tame one, a beast, an unarmed one, one hidden, far, behind "
      "water, in a cavern, or there when the watch began; nobody outside; switched off")
def _():
    cases = [dict(guest=True), dict(isMerchant=True), dict(isDiplomat=True), dict(caged=True), dict(isTame=True),
             dict(isAnimal=True), dict(what="none"), dict(isHidden=True), dict(x=20), dict(z=130, y=138), dict(isInvader=False),
             dict(isFortControlled=True), dict(isOwnCiv=True), dict(away=True), "early", "inside", "water", "off", "halted"]
    for c in cases:
        L, W, unit = world()
        her = unit(id=1, citizen=True, busy=True, x=85, y=138, z=169)
        if c == "inside":
            W.home(her)
        if c == "water":
            W.groups = L.eval("function(p) return p.y > 150 and 2 or 1 end")
        if c == "early":
            foe(W, unit)
        W.arm()
        if c == "off":
            r = W.F.FEATURE.actions.arrivals_set(L.table_from({"watch": True, "invaders": False, "curfew": False, "gates": True,
                                                               "curfew_min": 1, "curfew_radius": 25}))
            assert r.ok and TA.rep(W).invaders is False
        W.halted = c == "halted"
        W.run(PLACED)
        if c != "early":
            foe(W, unit, **(c if isinstance(c, dict) else {}))
        W.run(PLACED + 2500)
        assert W.alarms == 0 and not rows(W) and not W.G.GATES.armed and TA.rep(W).errors == 0, (c, TA.rep(W).error)


@test("unknown is no 'unarmed' and no 'out of reach'; one hidden shows itself, a prisoner breaks loose, a far one comes near: "
      "the alarm then")
def _():
    for how in ("unread", "groups", "hidden", "caged", "far"):
        L, W, unit = world()
        unit(id=1, citizen=True, x=85, y=138, z=169)
        W.arm()
        W.run(PLACED)
        if how == "groups":
            W.groups = L.eval("function() error('unread') end")
        u = foe(W, unit, what="unread" if how == "unread" else "sword", isHidden=how == "hidden", caged=how == "caged",
                x=300 if how == "far" else 85)
        W.run(PLACED + 60)
        assert W.alarms == (1 if how in ("unread", "groups") else 0), how
        u.isHidden, u.flags1.caged = False, False
        W.move(u, 85, 163)
        W.run(PLACED + 1200)
        assert W.alarms == 1, how


@test("told once: an alarm the planner lowers with the same invaders about stays down; new ones raise it again")
def _():
    L, W, unit = world()
    unit(id=1, citizen=True, x=85, y=138, z=169)
    W.arm()
    W.run(PLACED)
    foe(W, unit)
    W.run(PLACED + 100)
    alerts = W.env.df["global"].plotinfo.alerts
    alerts.civ_alert_idx = 0
    W.run(PLACED + 2500)
    assert W.alarms == 1
    foe(W, unit, 901)
    W.run(PLACED + 2600)
    assert W.alarms == 2 and len(rows(W)) == 2


@test("the gate watcher is given where they stood a beat ago, so the hatch does not shut on a guessed pace")
def _():
    L, W, unit = world()
    unit(id=1, citizen=True, x=100, y=149, z=170)
    W.arm()
    W.run(PLACED - 1)
    u = foe(W, unit, x=80, y=149)
    seen = L.table()
    W.G.check = L.eval("function(W, seen) return function() local G = W.G.GATES; local p = G.danger_prev and G.danger_prev[900]; "
                       "seen[#seen + 1] = p and p.x or 'none' end end")(W, seen)
    W.run(PLACED + 30)
    assert not W.G.GATES.armed and W.alarms == 1
    W.move(u, 85, 149)
    W.run(PLACED + 80)
    assert W.G.GATES.armed and W.G.GATES.danger_prev[900].x == 80
    # 20 tiles from a gate or nearer: armed at once
    L, W, unit = world()
    unit(id=1, citizen=True, x=100, y=149, z=170)
    W.arm()
    W.run(PLACED - 1)
    foe(W, unit, x=88, y=149, z=170)
    W.run(PLACED + 30)
    assert W.G.GATES.armed


@test("gate watcher: a hatch with people out waits for one look's walk, not two, and still shuts over 12 tiles off; a guessed "
      "pace, a bridge, nobody out, or no word from the arrivals watch: as before")
def _():
    def shuts_at(first, known=True, bridge=False, outside=3, watch=True, step=10):
        L, M = TG.world()
        L.globals()["OUTSIDE"] = outside
        G = M.GATES
        if bridge:
            assert not M.shuts_at_once(L.eval("{equipment = {{kind = 'hatch'}, {kind = 'bridge'}}}"))
            G.entrances[1].equipment[1].kind = "bridge"
            G.entrances[1].equipment[1].lever_id = 5
            L.eval("B")[7] = L.eval("{id = 7, jobs = {}, gate_flags = {raised = false, raising = false, lowering = false}}")
        tick = 403200 + 5000
        look, make = L.eval("LOOK"), L.eval("function(x) return {{1, x, 50}} end")
        x = 20 - first
        now = L.eval("df.global")
        if known:
            G.danger_prev = L.eval("function(x) return {[1] = {x = x, y = 50, z = 0}} end")(x - step)
            G.danger_prev_tick = tick
        while x < 20:
            if watch:
                G.foe_watch = now.cur_year * 403200 + now.cur_year_tick + 50
            look(make(x))
            if G.closed[1]:
                return 20 - x
            x += step
        return None
    assert shuts_at(33) == 13 and shuts_at(32) == 22                 # (33 -> 23 -> 13: 13 - 10 is within 12)
    assert shuts_at(23, watch=False) == 23 and shuts_at(23) == 13
    assert shuts_at(23, known=False) == 23
    assert shuts_at(23, bridge=True) == 23
    assert shuts_at(55, outside=0) == 55
    for step in (5, 10, 14, 20, 29):                                 # never let come within 12 first
        for first in range(13, 60):
            assert shuts_at(first, step=step) > 12, (first, step)


@test("the raid's place (Lua): an edge tile that walks to the depot, midway by distance; the war party's farthest one as before; "
      "no way from the edge: none")
def _():
    if TA.LuaRuntime is None:
        skip("needs the lupa package (pip install lupa)")
    env, w = TS._lua()
    far = env.edge_spot()
    assert (far.x, far.y) == (17, 19)
    depot = TS.lua_tbl({"x": 3, "y": 3, "z": 5})
    at = env.edge_spot(depot, True)
    assert (at.x in (0, 19) or at.y in (0, 19)) and at.z == 5 and at.d is None, dict(at)
    assert 3 < at.distance < far.distance, (at.distance, far.distance)
    env.dfhack.maps.getWalkableGroup = lambda p: 4 if (p.x, p.y) == (3, 3) else 7
    assert env.edge_spot(depot, True) is None
    env.dfhack.maps.getWalkableGroup = lambda p: 0
    assert env.edge_spot(depot, True) is None


@test("the brain: the switch goes to a game side that knows it, only when it differs; the alarm is adopted as the AI's")
def _():
    cfg = {**TA.CFG, **FA.CONFIG}
    assert TA.run(TA.st(a=TA.arr(), pop=30), cfg=cfg)[0] == []        # an older game side
    assert TA.run(TA.st(a=TA.arr(invaders=True), pop=30), cfg=cfg)[0] == []
    a = TA.run(TA.st(a=TA.arr(invaders=True), pop=30), cfg={**cfg, "arrivals_invaders_on": False})[0]
    assert a[0]["type"] == "arrivals_set" and a[0]["invaders"] is False, a
    m = TA.Memory()
    s = TA.st(a=TA.arr(alarm={"tick": 251 * 403200 + 3100, "name": "Goblin and 4 more", "kind": "invaders", "id": 17055}),
              civ_alert=True)
    assert FA.adopt_alarm(s, m) and m.ai_alert_raised is True


if __name__ == "__main__":
    finish()
