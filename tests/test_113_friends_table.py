"""(0.113 friends) The recreation burrow filled by who knows whom; its stays judged; a miserable captain relieved.

    python tests/test_113_friends_table.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
import planner_friends as F  # noqa: E402
from effects import friends_table as EF  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402
from planner_core import Proposal  # noqa: E402

DAY = 1200
CFG = {**F.CONFIG, "friends_places_on": True, "homes_danger_longterm": 10000, "guard_min_soldiers": 3, "health_on": True, "health_people_on": True,
       "gear_floor_by_type_on": False}
SRC = (ROOT / "lua" / "ai-feat-friends.lua").read_text(encoding="utf-8")


class Mem:
    def __init__(self):
        self.ext = {}
        self.refusals = {}


WORLD = r"""
      SITE, NOW, UNITS, HF, SQ = {}, 1000 * 1200, {}, {}, {id = 7, leader_assignment = 3, orders = {}, positions = {}, cur_routine_idx = 0}
      FORT = {id = 1, positions = {own = {{id = 5, code = 'MILITIA_CAPTAIN'}}, assignments = {{id = 3, position_id = 5, histfig = -1}}}}
      TAKES = true
      local function dwarf(id, cat, pos)
        local u = {id = id, cat = cat or 4, mood = -1, skill = id, hist_figure_id = 100 + id, military = {squad_id = pos and 7 or -1, squad_position = pos or -1},
                   job = {}, syndromes = {active = {}}, status = {current_soul = {personality = {needs = {{id = 9, focus_level = 400}}}}}}
        UNITS[id], HF[100 + id] = u, {unit_id = id, entity_links = {}, info = {relationships = {hf_visual = {}}}}
        if pos then SQ.positions[pos] = {occupant = 100 + id} end
        return u
      end
      DWARF = dwarf
      LONELY = function(id) UNITS[id].status.current_soul.personality.needs[1].focus_level = -20000 end
      LIKE = function(a, b, love, n) table.insert(HF[100 + a].info.relationships.hf_visual, {histfig_id = 100 + b, core = {love = love}, meet_count = n or 1}) end
      local env = setmetatable({}, {__index = _G})
      local U = {abs_tick = function() return NOW end, site_get = function(k, d) return SITE[k] or d end, fort_entity = function() return FORT end}
      env.reqscript = function(n)
        if n == 'ai-util' then return U end
        if n == 'ai-military' then return {draft_bar = function(u) return u.bar end, seat_leader = function(u, sq)
          if not TAKES and u.id ~= 1 then return false end
          sq.positions[0].occupant, u.military.squad_id, u.military.squad_position = u.hist_figure_id, 7, 0 return true end} end
        if n == 'ai-nobles' then return {write_appointment = function(_f, a, _i, _p, u) a.histfig = u.hist_figure_id return true end,
                                        undo_appointment = function(a) a.histfig = -1 end} end
        if n == 'ai-feat-homes' then return {soldiers = function() return SOLDIERS or 5 end, MIN_SOLDIERS = 3, unquiet = function() return LOUD end} end
        if n == 'ai-army' then return {on_mission = function() return AWAY == true end} end
        return {were_cursed = function() return false end, is_held = function(u) return u.held == true end}
      end
      env.df = {need_type = {[9] = 'BeWithFriends'}, job_skill = setmetatable({}, {__index = function(_, k) return k end}),
                historical_figure = {find = function(i) return HF[i] end}, unit = {find = function(i) return UNITS[i] end},
                squad = {find = function() return SQ end}, global = {plotinfo = {alerts = {routines = {[0] = {name = 'Constant training'}, [1] = {name = 'Ready'}}}}}}
      env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
      env.dfhack = {df2utf = function(s) return s end, buildings = {containsTile = function() return true end},
        maps = {getWalkableGroup = function(p) return p.x == 3 and 0 or 1 end},
        military = {removeFromSquad = function(i) local u = UNITS[i]; local p = u.military.squad_position
                      SQ.positions[p].occupant = -1
                      if p == 0 then FORT.positions.assignments[1].histfig = -1 end
                      u.military.squad_id, u.military.squad_position = -1, -1 return true end,
                    addToSquad = function(i, _s, p) UNITS[i].military.squad_id, UNITS[i].military.squad_position = 7, p; SQ.positions[p].occupant = 100 + i return true end},
        units = {getStressCategory = function(u) return u.cat end, isCitizen = function() return true end, isAdult = function() return true end,
                 getNoblePositions = function(u) return u.noble and {1} or nil end, getReadableName = function(u) return 'd' .. u.id end,
                 getNominalSkill = function(u, k) return k == 'AXE' and u.skill or 0 end,
                 getCitizens = function() local l = {} for i = 1, 40 do if UNITS[i] then table.insert(l, UNITS[i]) end end return l end}}
      assert(load(SRC , 'friends', 't', env))()
      ENV = env
      return env
"""


def world():
    need_lua()
    from lupa.lua53 import LuaRuntime
    rt = LuaRuntime(unpack_returned_tuples=True)
    rt.globals().SRC = SRC
    return rt, rt.execute(WORLD)


@test("the table: friends of the lonely before strangers who miss friends more; one alone sits with nobody")
def _():
    rt, _env = world()
    out = rt.execute(r"""
      local function p(id, f, love, sol) return {id = id, lonely = f, love = love or {}, soldier = sol} end
      local people = {p(1, -90000), p(2, -20000, {[3] = 60, [4] = 55}), p(3, nil, {[2] = 60}), p(4, -15000, {[2] = 55}, true), p(5, nil)}
      local r, ids = ENV.choose(people, {}, 2, 1), {}
      for i, x in ipairs(r) do ids[i] = x.id end
      return table.concat(ids, ' '), #ENV.choose({p(1, -90000)}, {}, 4, 0), #ENV.choose({p(1, -90000), p(2, -90000)}, {}, 4, 0),
             #ENV.choose({p(5, nil), p(6, nil)}, {}, 4, 4)
    """)
    assert out == ("2 4 3", 0, 2, 0), out


@test("a seat: civilians and soldiers off duty at one table, the stay booked; who stays out as before is not asked")
def _():
    rt, _env = world()
    out = rt.execute(r"""
      for i = 1, 5 do DWARF(i) end
      LONELY(1) LONELY(2) LONELY(4)
      LIKE(1, 2, 70, 3) LIKE(2, 1, 70, 3) LIKE(1, 5, 80, 9)
      UNITS[2].military.squad_id = 7
      local d = {members = {}, out = {['4'] = NOW}, friends = {}, soldiers = {}, place = 'close'}
      local nc, ns, names = ENV.seat{d = d, now = NOW, may = function() return true end, admit = function(u) d.members[tostring(u.id)] = NOW return true end,
        name = function(u) return 'd' .. u.id end, civilians = 4, soldiers = 4}
      return nc, ns, table.concat(names, '|'), d.stays['1'].met, d.soldiers['2'], d.friends['4'] == nil, d.stays['5'] == nil
    """)
    assert out[:2] == (2, 1) and out[3:] == (12, 7, True, True), out
    assert "d2 (soldier off duty)" in out[2] and "d5 (a friend of one inside)" in out[2], out


@test("a stay is judged by talks with friends and by the need, the short one not; a meal bars nobody for a month")
def _():
    rt, _env = world()
    out = rt.execute(r"""
      for i = 1, 3 do DWARF(i) end
      LONELY(1) LONELY(2)
      LIKE(1, 3, 60, 2) LIKE(2, 3, 60, 2)
      local d = {days = 28, stays = {['1'] = {at = NOW - 5 * 1200, met = 1, talks = 1, friends = 0, place = 'close'},
                                     ['2'] = {at = NOW - 600, met = 1, talks = 1, friends = 1, place = 'close'}}}
      local a = ENV.left(d, '1', UNITS[1], NOW, 'time')
      local b = ENV.left(d, '2', UNITS[2], NOW, 'thirsty or hungry')
      local t = d.tally.close
      return (a + 28 * 1200 - NOW) // 1200, (b + 28 * 1200 - NOW) // 1200, t.n, t.met, t.made, t.need, next(d.stays) == nil
    """)
    assert out == (14, 3, 1, 1, 1, 0, True), out


@test("the circle: strangers who sat together are asked together again, and the friendless sooner")
def _():
    rt, _env = world()
    out = rt.execute(r"""
      for i = 1, 8 do DWARF(i) LONELY(i) end
      local d = {members = {}, out = {}, friends = {}, soldiers = {}, place = 'close', days = 28}
      local function round(may)
        d.members, d.stays = {}, {}
        ENV.seat{d = d, now = NOW, may = may, admit = function(u) d.members[tostring(u.id)] = NOW return true end, name = tostring_id or function(u) return u.id end, civilians = 3, soldiers = 0}
        local l = {} for i = 1, 8 do if d.members[tostring(i)] then table.insert(l, i) end end
        return table.concat(l, ' ')
      end
      local first = round(function(u) return u.id >= 6 end)
      local again = round(function() return true end)
      d.out, d.circles['6'], d.circles['7'], d.circles['8'] = {}, nil, nil, nil
      local before = round(function() return true end)
      local e = {at = NOW - 9 * 1200, met = 0, talks = 0, friends = 0, place = 'close'}
      d.stays = {['1'] = e}
      return first, again, before, (ENV.left(d, '1', UNITS[1], NOW, 'time') + 28 * 1200 - NOW) // 1200
    """)
    assert out == ("6 7 8", "6 7 8", "1 2 3", 14), out


@test("the place: the corner and the whole hall by turns, then the better; the corner is standable and in one piece")
def _():
    rt, _env = world()
    out = rt.execute(r"""
      local P = ENV.place_next
      local t = ENV.close_tiles({{x1 = 1, x2 = 7, y1 = 1, y2 = 5, z = 9}}, 12)
      local wall = 0
      for _, c in ipairs(t) do if c.x == 3 then wall = wall + 1 end end
      return P(nil), P({close = {n = 3}, hall = {n = 1}}), P({close = {n = 12, need = 1, met = 2}, hall = {n = 12, need = 4, met = 4}}),
             P({close = {n = 12, need = 1, met = 2}, hall = {n = 12, need = 0, met = 0}}), #t, wall, ENV.close_tiles({{x1 = 1, x2 = 2, y1 = 1, y2 = 2, z = 9}}, 12) == nil
    """)
    assert out == ("close", "hall", "hall", "close", 12, 0, True), out


@test("the week's count: who talked, who met a friend, who had a free moment, by group")
def _():
    rt, _env = world()
    out = rt.execute(r"""
      DWARF(1) DWARF(2) DWARF(3, 4, 1) DWARF(4)
      LONELY(1) LONELY(3)
      LIKE(1, 2, 60, 1) LIKE(2, 1, 20, 1)
      UNITS[4].noble = true
      UNITS[2].job.current_job = {}
      local a = ENV.friends_section()
      NOW = NOW + 7 * 1200
      HF[101].info.relationships.hf_visual[1].meet_count = 4
      local r = ENV.friends_section()
      local w, s, o = r.groups.worker, r.groups.soldier, r.groups.office
      return a.groups.worker.seen == nil, w.n, w.lonely, w.none, w.met, w.talked, w.lonely_met, w.free, s.n, s.lonely, s.free, o.n, r.days
    """)
    assert out == (True, 2, 1, 1, 1, 1, 1, 50, 1, 1, 0, 1, 7), out


@test("a captain is relieved by the best soldier fit for it; refused when none is, on orders, at war, for a content one")
def _():
    rt, _env = world()
    out = rt.execute(r"""
      DWARF(1, 1, 0) DWARF(2, 4, 1) DWARF(9, 1, 2) DWARF(5, 4, 3) DWARF(8, 4, 4)
      UNITS[8].noble = true
      FORT.positions.assignments[1].histfig = 101
      local R, o = ENV.captain_relief, {}
      o[1] = R({unit_id = 1, skill = 6})
      SQ.orders = {1} o[2] = R({unit_id = 1}) SQ.orders = {}
      LOUD = 'the alarm is up' o[3] = R({unit_id = 1}) LOUD = nil
      SOLDIERS = 3 o[4] = R({unit_id = 1}) SOLDIERS = 5
      AWAY = true o[5] = R({unit_id = 1}) AWAY = false
      o[6] = R({unit_id = 5})
      FORT.positions.own[1].code = 'CAPTAIN_OF_THE_GUARD' o[7] = R({unit_id = 1}) FORT.positions.own[1].code = 'MILITIA_CAPTAIN'
      for i = 1, 7 do assert(o[i].rejected == true, i) end
      local dry = R({unit_id = 1, dry_run = true})
      assert(dry.ok and dry.deputy_id == 5 and UNITS[1].military.squad_id == 7)
      TAKES = false
      local bad = R({unit_id = 1})
      local kept = bad.ok == false and bad.restored == true and SQ.positions[0].occupant == 101 and FORT.positions.assignments[1].histfig == 101
                   and SQ.positions[3].occupant == 105 and UNITS[5].military.squad_position == 3
      TAKES = true
      local r = R({unit_id = 1, skill = 5})
      return o[1].waiting, kept, r.ok, r.deputy_id, SQ.positions[0].occupant, SQ.positions[3].occupant, FORT.positions.assignments[1].histfig, UNITS[1].military.squad_id
    """)
    assert out == (True, True, True, 5, 105, -1, 105, -1), out


@test("the burrow itself: with `near` friends go in together, out for a meal is no month's bar, and off again it is as before")
def _():
    need_lua()
    from types import SimpleNamespace
    names = {"__file__": str(ROOT / "tests" / "test_111_openfort_friends.py"), "__name__": "o"}
    exec((ROOT / "tests" / "test_111_openfort_friends.py").read_text(encoding="utf-8").split("@test(")[0], names)
    O = SimpleNamespace(**names)
    rt, env, units, inside, g = O.world(friends=[(6, 1), (1, 6)])
    for u in units.values():
        u.counters2 = rt.table(thirst_timer=0, hunger_timer=0, sleepiness_timer=0)
    rt.execute(r"""
      local env, src = ...
      local old = env.reqscript
      local mod = setmetatable({}, {__index = env})
      mod.reqscript = function(n) if n == 'ai-util' then return old(n) end return old(n) end
      env.reqscript = function(n) if n == 'ai-feat-friends' then return mod end return old(n) end
      env.dfhack.units.getCitizens = env.dfhack.units.getCitizens or function() return env.report_citizens(true) end
      assert(load(src, 'friends', 't', mod))()
    """, env, SRC)

    def go(near, friends=2):
        return env.recreation_tick(8, 28, False, None, friends, 7, False, False, 0, 5, True, near)
    r = go(True)
    assert O.who(inside) == {6, 1}, (O.who(inside), dict(r), r.added and list(r.added.values()))
    us = {u.id: u for u in units.values()}
    us[1].counters2.thirst_timer = 30000
    env.recreation_status(None)
    assert O.who(inside) == {6}, O.who(inside)
    us[1].counters2.thirst_timer = 0
    g.cur_year_tick = g.cur_year_tick + 1200
    go(True)
    assert not inside[1], "a day later: not yet"
    g.cur_year_tick = g.cur_year_tick + 3 * 1200
    r = go(True, 4)
    assert inside[1], (O.who(inside), dict(r))
    # the switch off: the old rule at the next tick, its month's bar too
    us[1].counters2.thirst_timer = 30000
    go(False)
    us[1].counters2.thirst_timer = 0
    g.cur_year_tick = g.cur_year_tick + 3 * 1200
    go(False)
    assert not inside[1]


def report(stays=None, lonely=30, soldiers=8, **stress):
    return {"date": {"year": 250, "tick": 1000}, "dwarves": {"total": 100, "in_squads": 40, "stress": stress},
            "needs": {"needs": {"BeWithFriends": {"badly": lonely + soldiers, "badly_soldiers": soldiers}}, "stressed": []},
            "friends": {"stays": stays} if stays else {}, "society": {"recreation": {"members": 0}},
            "others_on_map": {"threats_that_can_reach_dwarves": 0}, "civ_alert": False, "military": {"soldiers": 40}}


def rec(**kw):
    return Proposal("recreation", {"type": "recreation", "max": 8, "days": 28, **kw}, "r", 4)


@test("the planner: more places and friends together; none once the judged stays show they are of no use; off = as before")
def _():
    p, notes = [rec(friends=4, friend_days=7, soldiers=5, soldier_days=5)], []
    F.table(report(), CFG, p, notes)
    assert p[0].action["near"] is True and p[0].action["friends"] == 10 and p[0].action["soldier_days"] == 7, p[0].action
    p = [rec(friends=4, friend_days=7)]
    F.table(report(), {**CFG, "friends_table_on": False}, p, notes)
    assert p[0].action == rec(friends=4, friend_days=7).action and not notes
    bad = {"close": {"n": 12, "met": 3, "need": 1}, "hall": {"n": 12, "met": 1, "need": 1}}
    p = [rec(friends=4, friend_days=7)]
    F.table(report(bad), CFG, p, notes)
    assert p == [] and "24 stays" in notes[0], (p, notes)
    p = [rec(friends=4, friend_days=7)]
    F.table(report(bad, miserable=1), CFG, p, notes)
    assert p[0].action == rec().action, p[0].action
    p = [rec(friends=4, friend_days=7)]
    F.table(report({"close": {"n": 24, "met": 9, "need": 6}}), CFG, p, notes)
    assert p[0].action.get("near") is True
    p = [Proposal("recreation", {"type": "recreation", "release": True, "max": 1}, "r", 4)]
    F.table(report(), CFG, p, notes)
    assert "near" not in p[0].action


@test("the captain: asked for with a trained deputy, after a season whoever is best; one a month; never in danger")
def _():
    m, s = Mem(), report()
    s["needs"]["stressed"] = [{"id": 5, "name": "Cap", "stress": "miserable", "squad": True, "leader": True, "stress_now": 60000}]

    def ask(day):
        s["date"]["tick"] = 1000 + day * DAY
        p = []
        F.captain(s, m, CFG, p)
        return [x.action for x in p]
    assert ask(0) == [{"type": "captain_relief", "unit_id": 5, "skill": 5}]
    assert ask(90)[0]["skill"] == 0
    s["civ_alert"] = True
    assert ask(90) == []
    s["civ_alert"] = False
    F.record({"type": "captain_relief", "unit_id": 5}, {"ok": True}, m, 250 * 403200 + 1000 + 90 * DAY)
    assert ask(100) == [] and ask(120)
    s["needs"]["stressed"][0]["leader"] = None
    assert ask(130) == [] and m.ext["friends"]["ask"] == {}


@test("the week told once, the measures and the captain's effect")
def _():
    m = Mem()
    s = {"friends": {"at": 5, "days": 7, "groups": {"worker": {"n": 9, "seen": 8, "met": 2, "free": 4, "lonely": 5, "none": 3}},
                     "stays": {"close": {"n": 4, "need": 1}}}}
    said = F.note(s, m, CFG)
    assert "free 4% of the time, 2 of 8 met a friend" in said[0] and F.note(s, m, CFG) == []
    assert F.journal(m)[0]["kind"] == "friends" and F.journal(m) == []
    assert (EF._met(s), EF._free(s), EF._stays(s)) == (25.0, 4, 25.0) and EF._met({}) is None and EF._stays({}) is None
    now = {"needs": {"stressed": []}, "military": {"squads": [{"id": 7, "members": 9}]}}
    a = {"type": "captain_relief", "unit_id": 5}
    assert EF._relieved({}, now, a, {"squad_id": 7}) is True and EF._relieved({}, {}, a, {}) is None
    now["needs"]["stressed"] = [{"id": 5, "squad": True}]
    assert EF._relieved({}, now, a, {"squad_id": 7}) is False


if __name__ == "__main__":
    finish()
