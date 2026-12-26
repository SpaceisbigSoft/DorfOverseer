"""(0.113 mend people) What the review found: the captain's second office kept, 45% at work with the friends' places too, a
call back that waits for nothing, the temple kept for the unhappiest, no soldier taken out of his free days.

    python tests/test_113_mend_people.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import planner  # noqa: E402,F401
import features  # noqa: E402
import planner_freetime as FT  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402
from planner_core import PLANNER_CONFIG as CFG, Memory, Proposal  # noqa: E402
from planner_select import select  # noqa: E402

features.load()
from features import f_friends as FF  # noqa: E402


def lua(name):
    return (ROOT / "lua" / name).read_text(encoding="utf-8")


def part(src, name):
    return re.search(rf"^function {name}\(.*?^end$", src, re.S | re.M).group(0)


def head(path, fake="WORLD"):
    """The names of another test file, up to its first test."""
    names = {"__file__": str(path), "__name__": "o"}
    exec(path.read_text(encoding="utf-8").split("\n@test(")[0], names)
    return names


# --- the captain, with DFHack's own removal (library/modules/Military.cpp, 53.17-r1) and our own appointment code
CAPTAIN = r"""
  POS, SQD = {kind = 'pos'}, {kind = 'sq'}
  local function isa(t) return {is_instance = function(_, l) return l.kind == t.kind end} end
  local df, M, U = ENV.df, ENV.dfhack.military, ENV.dfhack.units
  df.histfig_entity_link_positionst, df.histfig_entity_link_squadst = isa(POS), isa(SQD)
  LINKS = function(l)       -- a DF vector: from 0, insert and erase
    local v = {n = 0}
    v.insert = function(self, _, x) self[self.n], self.n = x.new and {kind = x.new == df.histfig_entity_link_positionst and 'pos' or 'sq',
        entity_id = x.entity_id, assignment_id = x.assignment_id, squad_id = x.squad_id} or x, self.n + 1 end
    v.erase = function(self, i) for k = i, self.n - 1 do self[k] = self[k + 1] end self.n = self.n - 1 end
    for _, x in ipairs(l) do v:insert('#', x) end
    return setmetatable(v, {__len = function(s) return s.n end})
  end
  local as = FORT.positions.assignments
  as[1].squad_id, as[2] = 7, {id = 4, position_id = 6, histfig = 101, squad_id = -1}
  table.insert(FORT.positions.own, {id = 6, code = 'MANAGER'})
  as[1].histfig = 101
  for id, u in pairs(UNITS) do HF[100 + id].id, HF[100 + id].entity_links = 100 + id, LINKS{} end
  HF[101].entity_links = LINKS{{kind = 'pos', entity_id = 1, assignment_id = 4}, {kind = 'pos', entity_id = 1, assignment_id = 3}, {kind = 'sq', squad_id = 7}}
  OFFICES_OF = function(id)
    local o, l = {}, HF[100 + id].entity_links
    for i = 0, #l - 1 do if l[i].kind == 'pos' then for _, a in ipairs(as) do
      if a.id == l[i].assignment_id and a.histfig == 100 + id then table.insert(o, a.id) end end end end
    table.sort(o) return table.concat(o, ' ')
  end
  STALE = function(id) local n, l = 0, HF[100 + id].entity_links for i = 0, #l - 1 do
    if l[i].kind == 'sq' and l[i].squad_id == 7 or l[i].kind == 'pos' and l[i].assignment_id == 3 then n = n + 1 end end return n end
  M.removeFromSquad = function(i)
    if KEEPS == i then return false end
    local u, hf = UNITS[i], HF[100 + i]
    local p = u.military.squad_position
    SQ.positions[p].occupant, u.military.squad_id, u.military.squad_position = -1, -1, -1
    if p ~= 0 then return true end
    local mine
    for _, a in ipairs(as) do if a.histfig == 100 + i and a.squad_id == 7 and OFFICES_OF(i):find(a.id) then mine = a a.histfig = -1 end end
    if mine then for k = 0, #hf.entity_links - 1 do local l = hf.entity_links[k]
      if l.kind == 'pos' and not (l.assignment_id ~= mine.id and l.entity_id ~= 1) then hf.entity_links:erase(k) break end end end
    return true
  end
  local env = setmetatable({U = {fort_entity = function() return FORT end}, own_mission_controller = function() end, clear_slot_links = function() end,
    sync_held = function() end, add_event = function() end, holds = function(u, code) return not (REFUSES == u.id) and OFFICES_OF(u.id):find('3') ~= nil end},
    {__index = ENV})
  env.df = setmetatable({global = {cur_year = 250}}, {__index = df})
  assert(load(NOBLES, 'nobles', 't', env))()
  local old = ENV.reqscript
  ENV.reqscript = function(n) if n == 'ai-nobles' then return env end return old(n) end
"""


def captain():
    need_lua()
    T = head(ROOT / "tests" / "test_113_friends_table.py")
    rt, env = T["world"]()
    src = lua("ai-nobles.lua")
    rt.globals().NOBLES = part(src, "undo_appointment") + "\n" + part(src, "write_appointment")
    rt.execute("DWARF(1, 1, 0) DWARF(5, 4, 3) DWARF(4, 4, 1) DWARF(2, 4, 2)")
    rt.execute(CAPTAIN)
    return rt


SEE = """return r.ok, r.restored, OFFICES_OF(1), OFFICES_OF(5), STALE(1), UNITS[1].military.squad_id, UNITS[5].military.squad_position,
              SQ.positions[0].occupant, FORT.positions.assignments[1].histfig, FORT.positions.assignments[2].histfig"""


@test("a captain who is manager too goes home with that office; his captaincy and his links to the squad are gone, the deputy leads")
def _():
    out = captain().execute("local r = ENV.captain_relief({unit_id = 1, skill = 5}) " + SEE)
    assert out == (True, None, "4", "3", 0, -1, 0, 105, 105, 101), out


@test("the game refuses the deputy, or keeps the captain: all as it was, the squad with its leader and its office")
def _():
    was = (False, True, "3 4", "", 7, 3, 101, 101, 101)
    for how in ("REFUSES = 5", "KEEPS = 1"):
        out = captain().execute(how + " local r = ENV.captain_relief({unit_id = 1, skill = 5}) " + SEE)
        assert out[:4] + out[5:] == was, (how, out)


@test("no deputy trained yet: looked at again in two days, not after a refusal's growing pause")
def _():
    from planner_core import _refused_wait, note_refusal
    rt = captain()
    r = dict(rt.execute("return ENV.captain_relief({unit_id = 1, skill = 9})"))
    assert r["ok"] is False, r
    m, p = Memory(), Proposal("captain_relief", {"type": "captain_relief", "unit_id": 1, "skill": 9}, "r", 2)
    for i in range(12):
        note_refusal(m, p, r, i * 2400)
    assert _refused_wait(m, p, 11 * 2400 + 100) <= 2, m.refusals


# --- 45% of the adults at work -----------------------------------------------------------------------

def fort(adults=95, soldiers=30, stressed=(), rec=None, **kw):
    return {"date": {"year": 250, "tick": 1000}, "dwarves": {"total": adults + 4, "adults": adults, "stress": {}},
            "military": {"soldiers": soldiers, "soldiers_all": soldiers}, "society": {"recreation": {"members": 0, **(rec or {})}},
            "needs": {"needs": {"BeWithFriends": {"badly": 60, "badly_soldiers": 20}}, "stressed": [{"stress": x} for x in stressed]}, **kw}


def table(s, cfg=None, **kw):
    p = [Proposal("recreation", {"type": "recreation", "max": 8, "days": 28, "friend_days": 7, **kw}, "r", 4)]
    notes = []
    FF._table(s, SimpleNamespace(cfg={**CFG, "gear_floor_by_type_on": False, **(cfg or {})}, memory=SimpleNamespace(ext={})), p, notes)
    return (p[0].action if p else None), notes


@test("the friends' places never take the workers under 45% of the adults, whatever else holds civilians off work")
def _():
    assert table(fort(), friends=6)[0]["friends"] == 10                       # 65 outside the squads, 43 needed
    for soldiers, stressed, rec, more, want in (
            (47, (), None, {}, 5), (47, ("miserable", "very_unhappy"), None, {}, 3),
            (47, (), {"members": 6, "for_friends": 2, "for_soldiers": 1}, {}, 2),
            (47, (), None, {"taverns": {"study": {"n": 2}}}, 3)):
        a, notes = table(fort(95, soldiers, stressed, rec, **more), friends=6)
        assert a["friends"] == want and "45%" in notes[-1], (soldiers, stressed, rec, a)
        assert 95 - soldiers - want - len(stressed) - (3 if rec else 0) - (2 if more else 0) >= 0.45 * 95
    a, _n = table(fort(95, 52), friends=6, soldiers=4)                        # none to spare: the soldiers' places stay
    assert "friends" not in a and "friend_days" not in a and a["soldiers"] == 4, a
    assert table(fort(95, 66), friends=6)[0] is None                          # and nobody else to be there: not asked
    assert table(fort(95, 66, rec={"members": 1}), friends=6)[0]["max"] == 8  # one inside: he is let out by it
    assert table(fort(95, 66), {"gear_afford_on": False}, friends=6)[0]["friends"] == 10


@test("the friends' places given up: the plain unhappy the burrow was asked for still get theirs")
def _():
    s = fort(friends={"stays": {"hall": {"n": 24, "met": 0, "need": 0}}})
    assert table(s, friends=4)[0] is None
    s["dwarves"]["stress"] = {"unhappy": 9}
    assert table(s, friends=4)[0] is None
    a, _n = table(s, friends=4, unhappy=True)
    assert a and a["unhappy"] is True and "friends" not in a, a


# --- free days ---------------------------------------------------------------------------------------

@test("the soldiers are called back the same day, though free days were given an hour ago")
def _():
    s = fort(civ_alert=True, others_on_map={"threats_that_can_reach_dwarves": 1}, freetime={"out": [{"id": 5}]})
    mem, out = Memory(), []
    FT.rule(s, SimpleNamespace(cfg=CFG, memory=mem), out, [])
    now = planner.abs_tick(s)
    mem.last_fired["free_days"] = now - 50
    assert [p.action for p in out] == [{"type": "free_days", "release": True}]
    got = select(out, s, mem, CFG)
    assert [p.action for p in got[0]] == [{"type": "free_days", "release": True}], got


@test("nobody fit for free days is no success; the leave that ended then is on record; nor is the burrow offered one on leave")
def _():
    rt = head(ROOT / "tests" / "test_113_freetime_days.py")["world"]()
    out = rt.execute(r"""
      MAN(1, 7, {[1] = -90000}) MAN(2, 7, {[3] = -90000})
      ENV.free_days({most = 3, days = 7})
      local a, b = ENV.on_leave(UNITS[1]), ENV.on_leave(UNITS[2])
      NOW = NOW + 8 * 1200
      local r = ENV.free_days({most = 3, days = 7})
      return a, b, r.ok, r.waiting, LABS(1), next(SITE['ai-overseer/freetime'].list) == nil
    """)
    assert out == (True, False, False, True, "0111", True), out


# --- the burrow and the noble's rooms ------------------------------------------------------------------

def burrow():
    need_lua()
    O = head(ROOT / "tests" / "test_111_openfort_friends.py")
    rt, env, units, inside, g = O["world"]()
    rt.globals().ENV, rt.globals().UNITS = env, units
    rt.execute(r"""
      NEAR, ASKED, LEAVE = nil, 0, {}
      local old = ENV.reqscript
      ENV.reqscript = function(n)
        if n == 'ai-feat-friends' then return {place_next = function() return 'close' end, close_tiles = function() NEAR = true return {{x = 1, y = 1, z = 10}} end,
            left = function(_d, _i, _u, now) return now end, seat = function(a)
              OFFERED = {} for i, u in pairs(UNITS) do if u.military.squad_id ~= -1 then OFFERED[i] = a.may(u, true) end end return 0, 0, {} end} end
        if n == 'ai-feat-freetime' then return {on_leave = function(u) return LEAVE[u.id] == true end} end
        return old(n)
      end
      ENV.df.abstract_building_type = {[3] = 'INN_TAVERN'}
      ENV.dfhack.world.getCurrentSite = function() return {buildings = {{id = 6, getType = function() return 3 end,
        getContents = function() return {building_ids = {50}} end}}} end
      ENV.df.building = {find = function() return {} end}
    """)
    return rt, env, units, g


def go(env, soldiers=2):
    return env.recreation_tick(8, 28, False, None, 2, 7, False, False, soldiers, 5, True, True)


@test("the corner of the tavern only while nobody is in the burrow for his misery: he needs the temple too, at once")
def _():
    rt, env, units, g = burrow()
    for u in units.values():
        u.cat = 4
    go(env)
    assert rt.globals().NEAR is True
    rt.globals().NEAR = None
    units[2].cat = 0                                    # the next day one is miserable: no waiting for the week's refill
    g.cur_year_tick = g.cur_year_tick + 1200
    r = go(env)
    assert rt.globals().NEAR is None and r.tiles and r.members == 1, dict(r)
    g.cur_year_tick = g.cur_year_tick + 1200
    assert go(env).tiles is None, "filled once, not each day"


@test("the burrow takes no soldier out of his free days")
def _():
    rt, env, units, _g = burrow()
    rt.execute(r"""UNITS[3].cat = 4
      ENV.df.squad = {find = function() return {orders = {}, cur_routine_idx = 1} end}
      ENV.df.global.plotinfo.alerts = {routines = {[1] = {name = 'Off duty'}}}""")
    go(env)
    assert rt.eval("OFFERED[3]") is True, "the fake: he may come"
    rt.execute("LEAVE[3] = true")
    go(env)
    assert rt.eval("OFFERED[3]") is False


@test("a cabinet whose haul cannot be stopped: the next one is set in the room")
def _():
    need_lua()
    names = head(ROOT / "tests" / "test_111_court_suite.py")
    rt, W, E, _put = names["world"]()
    rt.globals().W, rt.globals().E = W, E
    out = rt.execute(r"""
      W.unit(5) W.room('Bedroom', 1, 3, 5)
      local a, b = W.item('CABINET', 90), W.item('CABINET', 10)
      E.GAME.let_go = function(i) return i ~= a end
      local r = W.furnish{unit_id = 5, what = 'Cabinet'}
      return r.ok, r.item_id == b.id, #W.built
    """)
    assert out == (True, True, 1), out


finish()
