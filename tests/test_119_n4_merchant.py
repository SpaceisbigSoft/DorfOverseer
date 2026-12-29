"""(0.119 n4) The Monastery, y251-254 (28 Dec): a caravan's wagon was taken to the map's edge and left, one of its yaks stayed one
tile from the border on ground with no way, and for 886 days the AI only told the absent player so. That people sent no caravan
again and another one's, long gone, was never dismissed. Now the AI ends it in bounded steps: its own gate opened (never with an
enemy near), a way dug, last the move to the edge its fellows got.

    python tests/test_119_n4_merchant.py
"""
from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import make_test, finish, need_lua  # noqa: E402
import harness  # noqa: E402
_keep = {k: (v.copy() if hasattr(v, "copy") else v) for k, v in vars(harness).items() if isinstance(v, (int, list, dict))}
with contextlib.redirect_stdout(io.StringIO()):
    import test_r97_stuck_caravan as R  # noqa: E402
    import test_r1_g2 as G2  # noqa: E402
for _k, _v in _keep.items():
    setattr(harness, _k, _v)
from lua_modules_util import module_src  # noqa: E402
from planner import Memory, NEEDS_YOU  # noqa: E402
import planner_outside as O  # noqa: E402

test = make_test()
CFG, DAY = R.CFG, R.DAY


def yak(**kw):
    """The state of 251-winter: entity 312, 1 merchant, can_leave 0, x1 y77 z168; with what the report now says of it."""
    return {"entity": 312, "state": "Stuck", "days_left": 0, "leaving": True, "merchants": 1, "can_leave": 0, "shut": 1,
            "shut_in": [{"id": 17702, "race": "YAK", "x": 1, "y": 77, "z": 168, "group": 0, "ground": "EMPTY", "wagon": "gone"}], **kw}


def play(days, at, answer):
    """A cycle a day; the rule's cooldown begins at a done action only, as in planner_record."""
    m, log = Memory(), []
    for d in range(days):
        s, props, notes, now = R.b_fort(d * DAY, at(d) if callable(at) else at), [], [], 251 * R.YEAR + d * DAY
        O.note_outside(s, m, CFG)
        O._drought_rule(s, m, CFG, props, notes)
        for p in props:
            r = answer(p)
            O.note_caravan_try(p, r, m, now)
            if r.get("ok"):
                m.last_fired["stuck_caravan"] = now
        log.append((d, props, notes))
    return log, m


def asks(notes):
    return [n for n in notes if n.startswith(NEEDS_YOU)]


@test("the Monastery: the one shut in is taken to the edge after four weeks, nothing asked of the player; gone, it is over")
def _():
    gone = []
    def ans(p):
        gone.append(p)
        return {"ok": True, "step": "lift", "moved": 1}
    log, m = play(120, lambda d: [] if gone else [yak()], ans)
    assert [s for _, s in R.steps(log)] == ["lift"], R.steps(log)
    assert CFG["caravan_lift_days"] <= R.steps(log)[0][0] <= 30, R.steps(log)
    p = gone[0]
    assert p.rule == "stuck_caravan" and p.action == {"type": "free_caravan", "entity": 312, "step": "lift"}, p.action
    assert "yak at x1 y77 z168" in p.reason and not any(asks(n) for _, _, n in log), p.reason
    assert not log[-1][2], log[-1][2]


@test("bounded: gate, dig, two moves, two weeks apart; only then the Needs you, with what was tried")
def _():
    log, m = play(200, [yak(shut_ours=True, shut_dig=True)], lambda p: {"ok": True, "opened": 1, "dug": 3, "moved": 1})
    st = R.steps(log)
    assert [s for _, s in st] == ["open", "dig", "lift", "lift"] and all(b[0] - a[0] >= 14 for a, b in zip(st, st[1:])), st
    first = next(d for d, _, n in log if asks(n))
    assert first >= st[-1][0], (first, st)
    a = asks(log[-1][2])
    assert len(a) == 1 and "without a way 2 time(s)" in a[0] and "x1 y77" in a[0], a


@test("an enemy near: the step waits, is asked again two days later, and no try is spent")
def _():
    log, m = play(40, [yak(shut_ours=True)], lambda p: {"ok": False, "rejected": True, "waiting": True, "error": "a great danger is in sight"})
    st = R.steps(log)
    assert {s for _, s in st} == {"open"} and all(b[0] - a[0] == O.HELD_DAYS for a, b in zip(st, st[1:])) and len(st) > 5, st
    assert not m.outside["stuck"]["312"]["tries"] and not any(asks(n) for _, _, n in log)


@test("his fellows go first (walk, walk, edge); one spent caravan does not hold up the next; the switch off: as before")
def _():
    some = yak(merchants=12, can_leave=11)
    log, m = play(90, [some], lambda p: {"ok": True, "moved": 11, "shut": 1})
    assert [s for _, s in R.steps(log)][:4] == ["walk", "walk", "edge", "lift"], R.steps(log)
    log, m = play(200, [yak(), R.car(entity=296)], lambda p: {"ok": True, "moved": 1})
    who = [(p.action["entity"], p.action.get("step", "walk")) for _, ps, _ in log for p in ps]
    assert (296, "walk") in who and (296, "edge") in who and who.count((312, "lift")) == 2, who
    was, CFG["caravan_shut_in_on"] = CFG["caravan_shut_in_on"], False
    try:
        log, m = play(60, [yak()], lambda p: {"ok": True})
    finally:
        CFG["caravan_shut_in_on"] = was
    assert not R.steps(log) and "open the way out" in asks(log[-1][2])[0]


FAKE = r"""
local src = ...
local W = {tp = {}, opened = {}, dangers = {}, busy = {}, groups = {}, dug = {}}
local env = setmetatable({}, {__index = _G})
env.CR_OK = 0
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
local function k(x, y, z) return x .. ',' .. y .. ',' .. z end
-- 20 x 10, one level under the sky (2), a cavern below (0): the west border is ground, the unit's tile is not
for y = 0, 9 do W.groups[k(0, y, 2)] = 7; W.groups[k(0, y, 0)] = 7 end
local function unit(id, race, x, y, z)
  return {id = id, civ_id = 312, race = race, pos = {x = x, y = y, z = z}, animal = {leave_countdown = 0}, opponent = {unit_id = -1},
          relationship_ids = {[8] = -1},
          flags1 = {merchant = true, left = false, inactive = false, forest = false, caged = false, chained = false, rider = false}}
end
W.yak = unit(17702, 3, 1, 5, 2); W.yak.relationship_ids[8] = 900; W.yak.flags1.rider = true
W.wagon = unit(900, 2, 5, 5, 2)
W.units = {W.yak}
W.byid = {}
W.riders = {}
local all = setmetatable({}, {__len = function() return #W.riders end, __index = function(_, i)
  if i == 'erase' then return function(_, j) table.remove(W.riders, j + 1) end end
  return W.riders[i + 1] end})
W.riders[1] = W.yak
W.car = {entity = 312, trade_state = 4, time_remaining = 0, flags = {tribute = false}}
W.gate = {id = 70, x1 = 10, x2 = 10, y1 = 4, y2 = 4, z = 2}
env.df = {global = {timed_events = {}, plotinfo = {civ_id = 300, caravans = {W.car}},
            world = {units = {active = W.units, other = {ANY_RIDER = all}}, map = {x_count = 20, y_count = 10, z_count = 3},
                     buildings = {other = {TRADE_DEPOT = {{x1 = 14, x2 = 18, y1 = 3, y2 = 7, z = 2}}}}}},
          unit = {find = function(id) return W.byid[id] end}, building = {find = function(id) return id == 70 and W.gate or nil end},
          unit_relationship_type = {RiderMount = 8},
          creature_raw = {find = function(r) return {creature_id = ({'DWARF', 'EQUIPMENT_WAGON', 'YAK'})[r]} end},
          caravan_state = {T_trade_state = {'Approaching', 'AtDepot', 'Leaving', 'Stuck'}}, timed_event_type = {Migrants = 2},
          historical_entity = {find = function(id) return {id = id} end}}
env.dfhack = {findScript = function() return nil end,
  units = {isDead = function() return false end, isDanger = function(u) return u.foe == true end, isInvader = function() return false end,
           getPosition = function(u) return u.pos.x, u.pos.y, u.pos.z end, getContainer = function() return nil end,
           teleport = function(u, p) table.insert(W.tp, k(p.x, p.y, p.z)); u.pos = {x = p.x, y = p.y, z = p.z}; return true end},
  maps = {getWalkableGroup = function(p) return W.groups[k(p.x, p.y, p.z)] or 0 end,
          getTileFlags = function(x, y, z) return {outside = z == 2, hidden = false, flow_size = 0, liquid_type = false},
              {unit = W.busy[k(x, y, z)] or false, unit_grounded = false, building = 0} end}}
env.reqscript = function(name)
  if name == 'ai-way-out' then return {edge_groups = function() return {[7] = true} end, EDGE = {z = {0, 2}},
      shut_by = function() return W.shut or {}, false end,
      open_way = function(id, o)
        if #W.dangers > 0 then return {ok = false, waiting = true, error = 'an enemy is 5 tiles from this entrance'} end
        if not o.dry_run then table.insert(W.opened, id) end
        return {ok = true, opened = 1, waiting = 0} end} end
  if name == 'ai-gates' then return {lever_links = function() return {} end} end
  if name == 'ai-thirst' then return {open_way = function(id, dry, n, goal)
      W.dug[1] = id; W.goal = goal.groups[7]; return {ok = true, rock = 4} end} end
  error('no module ' .. tostring(name))
end
assert(load(src, 'ai-recovery', 't', env))()
return env, W
"""


def lua():
    need_lua()
    from lupa.lua53 import LuaRuntime
    rt = LuaRuntime(unpack_returned_tuples=True)
    env, w = rt.execute(FAKE, module_src("ai-recovery.lua"))
    return env, w, rt


def one(env):
    return list(env.caravans().values())[0]


@test("lua: the report says where he stands; he is moved to a free border tile under the sky, let go of the wagon that left, told to go")
def _():
    env, w, rt = lua()
    c = one(env)
    r = list(c.shut_in.values())[0]
    assert c.shut == 1 and c.can_leave == 0 and not c.shut_dig and not c.shut_ours, dict(c)
    assert (r.id, r.race, r.x, r.y, r.z, r.group, r.wagon) == (17702, "YAK", 1, 5, 2, 0, "gone"), dict(r)
    w.busy["0,5,2"] = True
    assert env.free_caravan(312, True, "lift").ok and not list(w.tp.values())
    d = env.free_caravan(312, False, "lift")
    assert d.ok and d.moved == 1 and list(w.tp.values())[0] in ("0,4,2", "0,6,2"), (dict(d), list(w.tp.values()))
    f = w.yak.flags1
    assert f.forest and w.yak.animal.leave_countdown == 2 and not f.rider and w.yak.relationship_ids[8] == -1 and not list(w.riders.values())
    assert one(env).shut is None and one(env).can_leave == 1


@test("lua: a danger at the edge, a fight, a cage: not moved; the danger only waits")
def _():
    env, w, rt = lua()
    w.units[2] = rt.eval("{id = 5, foe = true, pos = {x = 0, y = 5, z = 2}, flags1 = {}}")     # (the real ai-util reads it)
    d = env.free_caravan(312, False, "lift")
    assert not d.ok and d.waiting and not list(w.tp.values()), dict(d)
    w.units[2] = None
    w.yak.opponent.unit_id = 5
    assert not env.free_caravan(312, False, "lift").ok and one(env).shut is None
    w.yak.opponent.unit_id, w.yak.flags1.caged = -1, True
    assert not env.free_caravan(312, False, "lift").ok and not list(w.tp.values())


@test("lua: the animal before a wagon still here is neither cut off from the depot, nor moved without it")
def _():
    env, w, rt = lua()
    w.byid[900] = w.wagon
    w.units[2] = w.wagon
    w.units[3] = rt.eval("function(W) local u = {} for k, v in pairs(W.wagon) do u[k] = v end "
                         "u.id, u.race, u.pos = 3, 1, {x = 15, y = 5, z = 2} return u end")(w)
    w.groups["5,5,2"] = 7
    w.groups["15,5,2"] = 7
    w.car.trade_state = 2
    w.car.time_remaining = 5000
    assert one(env).cut_off is None, dict(one(env))
    w.car.trade_state = 3
    assert one(env).shut is None and not env.free_caravan(312, False, "lift").ok
    d = env.free_caravan(312, False, "edge")
    assert d.ok and d.moved == 2 and d.team == 1 and d.shut is None, dict(d)


@test("lua: behind the AI's own shut gate: its lever, never with an enemy near, never a gate that is not the AI's or not beside him")
def _():
    env, w, rt = lua()
    w.yak.pos.x, w.yak.pos.y = 9, 4
    w.groups["9,4,2"] = 5
    w.shut = rt.eval("{{entrance = 2, id = 70, ai = false}}")
    assert not one(env).shut_ours and one(env).shut_dig
    w.shut = rt.eval("{{entrance = 2, id = 70, ai = true}}")
    assert one(env).shut_ours
    w.dangers[1] = rt.eval("{x = 9, y = 9, z = 2}")
    d = env.free_caravan(312, False, "open")
    assert not d.ok and d.waiting and not list(w.opened.values()), dict(d)
    w.dangers[1] = None
    assert env.free_caravan(312, False, "open").ok and list(w.opened.values()) == [2] and w.yak.flags1.forest
    d = env.free_caravan(312, False, "dig")
    assert d.ok and d.dug == 4 and list(w.dug.values()) == [17702] and w.goal is True, dict(d)
    w.gate.x1 = w.gate.x2 = 15
    assert not one(env).shut_ours and not env.free_caravan(312, False, "open").ok


@test("lua: the dig is ai-thirst's own way, rock only: round a wall of the AI's, never through it; not with an enemy on the way")
def _():
    def way(foe=False):
        lua, env, w = G2.f_fort("wall")
        if foe:
            w.unit(G2.T(lua, {"id": 99, "danger": True, "citizen": False, "pos": {"x": 112, "y": 150, "z": 170}}))
        goal = lua.table_from({"groups": lua.table_from({1: True}), "word": "the map's edge"})
        return G2.py(env.open_way(16787, False, None, goal)), w
    r, w = way()
    assert r["ok"] and r["walls"] == 0 and r["rock"] >= 1 and not list(w.done.remove.values()) and list(w.done.dig.values()), r
    r, w = way(True)
    assert not r["ok"] and "danger" in r["error"] and not list(w.done.dig.values()), r


finish()
