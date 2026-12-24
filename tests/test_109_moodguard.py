"""(0.109) A strange mood in its last day (lua/ai-mood-guard.lua, run by ai-berserk's look): two
armed soldiers near, the workshops round him still, his door locked only when he cannot
succeed; all let go when the mood is over; nobody harmed who is not berserk.

    python tests/test_109_moodguard.py
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import make_test, test, finish  # noqa: E402

import test_109_berserk as TB  # noqa: E402
from planner_core import PLANNER_CONFIG  # noqa: E402

MAD, MIL, POT = TB.MAD, TB.MIL, TB.POT
lua_test = make_test(before=TB.need)

SETUP = r"""
local W, src = ...
local env = W.env
local move = {is_instance = function(_, o) return o.pos ~= nil end}
function move:new() return {pos = {}, delete = function() end} end
env.df.squad_order_movest = move
env.df.job_type = {[1] = 'StrangeMoodCrafter', [2] = 'WeaveCloth', [3] = 'ConstructBuilding', Rest = 9, PickupEquipment = 10}
W.M.SHELTER_THIRST, W.M.SHELTER_HUNGER = 25000, 50000
W.M.assign_weapons = function() W.handed = (W.handed or 0) + 1 return {ok = true, assigned = 1} end
W.shops = {}
env.df.global.world.buildings = {other = {WORKSHOP_ANY = W.shops, FURNACE_ANY = {}}}
local doors = env.df.building.find
env.df.building.find = function(id) for _, b in ipairs(W.shops) do if b.id == id then return b end end return doors(id) end
env.dfhack.job = {getHolder = function(j) return j.shop end, removeWorker = function(j) j.worker = nil return true end}
W.mods['ai-moods'] = {mood_report = function() if W.unread then error('no') end return W.missing or {} end}
function W.places(id)
  for i = 0, 9 do
    local o = {n = 0}
    W.squads[id].positions[i].orders = setmetatable({}, {__len = function() return o.n end, __index = function(_, k)
      if k == 'insert' then return function(_, _, v) o[o.n] = v; o.n = o.n + 1 end end
      if k == 'erase' then return function(_, j) for x = j, o.n - 1 do o[x] = o[x + 1] end o.n = o.n - 1 end end
      return o[k] end})
  end
end
function W.shop(id, x, y, z) local b = {id = id, centerx = x, centery = y, z = z, jobs = {}}; table.insert(W.shops, b) return b end
function W.job(b, id, kind, first) local j = {id = id, job_type = kind, worker = 1, flags = {suspend = false, do_now = first == true}}; table.insert(b.jobs, j) return j end
for _, u in pairs(W.units) do u.counters2 = {thirst_timer = 0, hunger_timer = 0} end
local G = setmetatable({}, {__index = env})
assert(load(src, 'ai-mood-guard', 't', G))()
W.mods['ai-mood-guard'], W.G = G, G
"""


def world(left=1000, lacking=True, squad=True, **kw):
    w = TB.World(**kw)
    w.lua.execute(SETUP, w.W, (ROOT / "lua" / "ai-mood-guard.lua").read_text(encoding="utf-8"))
    if squad:
        w.squad(MIL, POT)
        w.W.places(192)
    u = w.W.units[MAD]
    u.mood = 1
    u.job = w.lua.execute("local t = ... return {mood_timeout = t, current_job = {shop = {}}}", left)
    lack(w, lacking)
    return w


def lack(w, yes):
    w.W.missing = w.lua.execute("return {{item = 'CLOTH', avail = {enough = %s}}}" % ("false" if yes else "true"))


def look(w, n=1, halted=False):
    """n looks; his clock runs with the ticks."""
    for _ in range(n):
        j = w.W.units[MAD].job
        j.mood_timeout = max(0, j.mood_timeout - 25)
        w.W.look(1, halted)


def later(w, left):
    w.W.units[MAD].job.mood_timeout = left + 25
    w.W.t = w.W.t + 200
    look(w)


def posted(w, sid=192):
    at = w.lua.eval("function(p) local o = p.orders if #o == 0 then return nil end return o[0].pos.x, o[0].pos.y, o[0].pos.z end")
    pos, out = w.W.squads[sid].positions, {}
    for i in range(10):
        got = at(pos[i])
        if got:
            out[pos[i].occupant] = got
    return out


def guard(w):
    return w.B.report().guard


@lua_test("his last day: two armed soldiers stand near, not beside him; a mood with days left: nobody")
def _():
    w = world(left=5000)
    look(w, 8)
    assert posted(w) == {} and guard(w).id is None
    later(w, 1200)
    p = posted(w)
    assert set(p) == {MIL, POT}, p
    assert all(z == 169 and 4 <= 116 - x <= 14 for x, _, z in p.values()), p
    look(w, 10)
    assert posted(w) == p and guard(w).left < 1200 and w.targets() == []
    assert not w.W.alarm_at and w.B.report().guard_error is None, w.B.report().guard_error


@lua_test("the mood succeeds: soldiers, workshops and door let go at the very next look")
def _():
    w = world(left=1000, room=True)
    shop = w.W.shop(5, 110, 148, 169)
    j = w.W.job(shop, 71, 2)
    look(w, 4)
    assert all(y >= 148 for _, y, _ in posted(w).values()) and len(posted(w)) == 2, ("past the door", posted(w))
    assert w.W.doors[59].door_flags.forbidden is False and j.flags.suspend is False
    later(w, 290)
    assert w.W.doors[59].door_flags.forbidden is True and j.flags.suspend is True and j.worker is None, dict(guard(w))
    look(w, 3)
    w.W.units[MAD].mood = -1
    w.W.look()
    assert posted(w) == {} and w.W.doors[59].door_flags.forbidden is False and j.flags.suspend is False
    assert guard(w).id is None and w.targets() == []


@lua_test("he turns berserk: the two are at him within two looks, the door still shut until they go")
def _():
    w = world(left=1000, room=True)
    look(w, 2)
    later(w, 200)
    assert w.W.doors[59].door_flags.forbidden is True
    w.W.units[MAD].job.mood_timeout = 0
    w.mad()
    w.W.look()
    assert w.W.doors[59].door_flags.forbidden is True and posted(w) == {} and w.W.alarm_at
    w.W.look()
    assert w.targets() == [[MAD]] and w.row().state == "hunted" and w.W.doors[59].door_flags.forbidden is False, dict(w.row())


@lua_test("he turns melancholy, raving or catatonic: nobody is sent, no alarm, everything let go")
def _():
    for mood in (5, 6, 9):
        w = world(left=1000, room=True)
        look(w, 2)
        later(w, 200)
        w.mad(mood=mood)
        w.W.look(4)
        assert w.targets() == [] and not w.W.alarm_at and posted(w) == {} and w.W.doors[59].door_flags.forbidden is False, mood


@lua_test("a mood that can still succeed is never locked in; nor one that can't be read; opened when the material comes")
def _():
    for kw, unread in (({"lacking": False}, False), ({}, True)):
        w = world(left=1000, room=True, **kw)
        w.W.unread = unread
        look(w, 2)
        later(w, 200)
        assert w.W.doors[59].door_flags.forbidden is False and len(posted(w)) == 2, dict(guard(w))
    w = world(left=1000, room=True)
    look(w, 2)
    later(w, 280)
    lack(w, False)
    look(w, 5)
    assert w.W.doors[59].door_flags.forbidden is False
    lack(w, True)
    look(w, 5)
    assert w.W.doors[59].door_flags.forbidden is False, "not to and fro"


@lua_test("the workshops near stand still, not another mood's job, one done first, a building's, nor those far off or stopped before")
def _():
    w = world(left=1000)
    near, far = w.W.shop(5, 110, 148, 169), w.W.shop(6, 60, 149, 169)
    jobs = [w.W.job(near, 71, 2), w.W.job(near, 72, 1), w.W.job(near, 73, 2, True), w.W.job(near, 74, 3), w.W.job(far, 75, 2), w.W.job(near, 76, 2)]
    jobs[5].flags.suspend = True
    look(w, 2)
    later(w, 200)
    assert [j.flags.suspend for j in jobs] == [True, False, False, False, False, True] and guard(w).jobs == 1
    w.W.units[MAD].mood = -1
    w.W.look()
    assert [j.flags.suspend for j in jobs] == [False] * 5 + [True]


@lua_test("a squad called to something else, a thirsty soldier, an alarm: let off; the player's squad never taken")
def _():
    w = world()
    look(w, 2)
    w.W.units[POT].counters2.thirst_timer = 30000
    look(w)
    assert set(posted(w)) == {MIL}
    w.W.squads[192].orders[1] = w.lua.table_from({"title": "mine"})
    look(w, 20)
    assert posted(w) == {} and len(w.W.squads[192].orders) == 1
    w = world()
    look(w, 2)
    w.W.env.df["global"].plotinfo.alerts.civ_alert_idx = 1
    look(w)
    assert posted(w) == {} and guard(w).why == "the alarm is up"


@lua_test("halted, switched off, or the save loaded in the middle of it: nothing is left behind")
def _():
    for how in ("halted", "off", "loaded"):
        w = world(room=True)
        j = w.W.job(w.W.shop(5, 110, 148, 169), 71, 2)
        look(w, 2)
        later(w, 200)
        assert len(posted(w)) == 2 and j.flags.suspend
        if how == "off":
            w.W.G.set(False)
        if how == "loaded":
            w.B.reset()
            w.W.units[MAD].mood = -1
        w.W.look(2, how == "halted")
        assert posted(w) == {} and not j.flags.suspend and not w.W.doors[59].door_flags.forbidden, how


@lua_test("a fort of eleven with no soldiers: two drafted half a day before, armed, posted; home again when the mood succeeds")
def _():
    w = world(left=1000, squad=False, soldiers=None)
    TB.give(w, 16785, "ITEM_WEAPON_PICK")
    made = w.W.M.make_squad
    w.W.M.make_squad = lambda *a: (made(*a), w.W.places(192))[0]
    look(w, 3)
    assert all(u.military.squad_id == -1 for u in w.W.units.values()) and "no armed" in guard(w).why
    later(w, 590)
    assert {i for i, u in w.W.units.items() if u.military.squad_id == 192} == {16785, 16787}
    assert set(posted(w)) == {16785, 16787}, dict(guard(w))
    w.W.units[MAD].mood = -1
    w.W.look()
    assert posted(w) == {} and len(list(w.W.log.values())) == 1, list(w.W.log.values())
    w = world(left=1000, squad=False, soldiers=None, lacking=False)
    look(w, 2)
    later(w, 500)
    assert all(u.military.squad_id == -1 for u in w.W.units.values()), "a mood that may succeed: nobody drafted"


@lua_test("an error in the look: the posts are let go and the berserk look goes on")
def _():
    w = world()
    look(w, 2)
    w.W.env.dfhack.buildings.findAtTile = None
    w.W.units[POT].dead = True
    w.W.t = w.W.t + 400
    look(w, 2)
    assert w.B.report().guard_error and posted(w) == {}


def spared(guard):
    return {"insane_spared": {"watching": True, "berserk": {"on": True, "rows": [], "guard": guard}}}


@test("brain, the whole plan: the switch told when the game has it otherwise (off too); the guard said in the notes")
def _():
    from planner import Memory, plan
    real = json.loads((ROOT / "tests" / "fixtures" / "f106" / "deaths_5dec.json").read_text(encoding="utf-8"))["d_berserk"]

    def ask(g, **cfg):
        s = copy.deepcopy(real)
        s["wall_time"] = 1e6
        s.update(spared(g))
        props, notes = plan(s, Memory(), dict(PLANNER_CONFIG, **cfg))[:2]
        return [p.action for p in props if p.action["type"] == "mood_guard"], [n for n in notes if "strange mood ends in" in n]
    assert PLANNER_CONFIG["mood_guard_on"] is True
    assert ask({"on": True}) == ([], [])
    assert ask({"on": False})[0] == [{"type": "mood_guard", "on": True}]
    assert ask({"on": True}, mood_guard_on=False)[0] == [{"type": "mood_guard", "on": False}]
    n = ask({"on": True, "id": 7, "name": "Urist", "left": 500, "hopeless": True, "posts": [1, 2], "shut": True})[1]
    assert len(n) == 1 and "500 ticks" in n[0] and "2 armed soldier(s)" in n[0] and "locked" in n[0], n
    assert "no armed soldier free" in ask({"on": True, "id": 7, "left": 5, "posts": [], "why": "no armed soldier free"})[1][0]


if __name__ == "__main__":
    sys.exit(finish())
