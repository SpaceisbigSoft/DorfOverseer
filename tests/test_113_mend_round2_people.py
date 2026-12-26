"""(0.113, second review) The guard of three through a captain's relief, an unread mission or curse, the rotation of captains;
free days: on record before a labour is touched, fewer places, unread needs; one sent away is on record first.

    python tests/test_113_mend_round2_people.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402


def head(name):
    path = ROOT / "tests" / name
    names = {"__file__": str(path), "__name__": "o"}
    src = path.read_text(encoding="utf-8")
    exec(src.split("\n@test(")[0], names)
    for more in re.findall(r"^def (?!_\().*?(?=^\S)", src[src.index("\n@test("):], re.S | re.M):       # its helpers further down
        exec(more, names)
    return names


P = head("test_113_mend_people.py")
FR, FT = head("test_113_friends_table.py"), head("test_113_freetime_days.py")
WAS = (False, True, "3 4", "", 7, 3, 101, 101, 101)


@test("captain: four soldiers are too few (two are out for a moment) with no civilian to join first; five are enough")
def _():
    for n, ok in ((4, False), (5, True)):
        got = P["captain"]().execute(f"SOLDIERS = {n} local r = ENV.captain_relief({{unit_id = 1, skill = 5}}) return r.ok, UNITS[5].military.squad_id")
        assert got == (ok, 7), (n, got)
    s, m = FR["report"](), FR["Mem"]()
    s["needs"]["stressed"] = [{"id": 5, "stress": "miserable", "squad": True, "leader": True, "stress_now": 6}]
    for n, want in ((2, 0), (5, 1)):          # (0.116: three and four, test_116_saves_captain)
        s["military"]["soldiers"], p = n, []
        FR["F"].captain(s, m, FR["CFG"], p)
        assert len(p) == want, (n, p)


@test("captain: an error at any step of the change, and all is as it was; what is not is not called restored")
def _():
    go = " local r = ENV.captain_relief({unit_id = 1, skill = 5}) " + P["SEE"]
    nob = "local N = ENV.reqscript('ai-nobles') local o = N.%s N.%s = function(a, b, ...) if not HIT then HIT = true %s end return o(a, b, ...) end"
    mil = "local M = ENV.dfhack.military local o = M.removeFromSquad M.removeFromSquad = function(i) if i == %d and not HIT then HIT = true error('x') end return o(i) end"
    seat = """local old = ENV.reqscript ENV.reqscript = function(n) local m = old(n) if n ~= 'ai-military' then return m end
      local s = m.seat_leader m.seat_leader = function(u, sq) local r = s(u, sq) if u.id == 5 then error('half way') end return r end return m end"""
    for how in (nob % ("undo_appointment", "undo_appointment", "error('x')"), nob % ("undo_appointment", "undo_appointment", "a.histfig = -1 error('x')"),
                nob % ("write_appointment", "write_appointment", "error('x')"), mil % 1, mil % 5, seat):
        out = P["captain"]().execute(how + go)
        assert out[:4] + out[5:] == WAS, (how, out)
    out = P["captain"]().execute("REFUSES = 5 ENV.dfhack.military.addToSquad = function() return false end" + go)
    assert out[:2] == (False, False) and out[7] == 101, out


@test("captain: a mission, a curse or a cell that could not be read refuses, and nothing is touched")
def _():
    for mod, fn in (("ai-army", "on_mission = function() return nil end"), ("ai-army", "on_mission = function() error('x') end"),
                    ("ai-threats", "were_cursed = function() error('x') end"),
                    ("ai-killers", "were_cursed = function() return false end, is_held = function() error('x') end")):
        out = P["captain"]().execute(f"""local old = ENV.reqscript ENV.reqscript = function(n) if n == '{mod}' then return {{{fn}}} end return old(n) end
          local r = ENV.captain_relief({{unit_id = 1, skill = 0}}) return r.ok, r.rejected, UNITS[1].military.squad_position, UNITS[5].military.squad_position""")
        assert out == (False, True, 0, 3), (mod, fn, out)
    out = P["captain"]().execute("for _, u in pairs(UNITS) do u.syndromes = nil end return ENV.captain_relief({unit_id = 1, skill = 0}).rejected, UNITS[5].military.squad_id")
    assert out == (True, 7), out


@test("on_mission: true, false, and nil when not read")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    rt = LuaRuntime(unpack_returned_tuples=True)
    rt.execute(P["part"](P["lua"]("ai-army.lua"), "on_mission"))
    got = rt.execute("""return on_mission({assigned_army_controller_id = 3}), on_mission({assigned_army_controller_id = -1}), on_mission({})""")
    assert got == (True, False, None), got


@test("captains: who could not be relieved comes after the others, and in his turn again; the month's rest is only for a success")
def _():
    F, m, s, got = FR["F"], FR["Mem"](), FR["report"](), []
    s["needs"]["stressed"] = [{"id": i, "stress": "miserable", "squad": True, "leader": True, "stress_now": 100 - i} for i in (5, 6)]
    for day in (0, 2, 4, 6):
        s["date"]["tick"], p = 1000 + day * 1200, []
        F.captain(s, m, FR["CFG"], p)
        got.append(p[0].action["unit_id"])
        F.record(p[0].action, {"ok": False, "rejected": True, "waiting": True}, m, 250 * 403200 + s["date"]["tick"])
    assert got == [5, 6, 5, 6], got
    s["needs"]["stressed"] = []
    F.captain(s, m, FR["CFG"], [])
    assert m.ext["friends"]["tried"] == {}


SAVES = """local U = ENV.reqscript('ai-util') local put = U.site_put
  N = 0 U.site_put = function(k, d) N = N + 1 if FAIL and FAIL(N) then return false, 'x' end return put(k, d) end """


@test("free days: no labour goes off that is not on record; a call back not saved is no success")
def _():
    out = FT["world"]().execute(SAVES + """
      MAN(1, 7, {[1] = -90000})
      local seen = {}
      local U = ENV.reqscript('ai-util') local put2 = U.site_put
      U.site_put = function(k, d) table.insert(seen, LABS(1) .. ':' .. table.concat((d.list['1'] or {off = {}}).off, ' ')) return put2(k, d) end
      FAIL = function() return true end
      local r = ENV.free_days({most = 1, days = 7})
      local a = LABS(1)
      FAIL = nil
      ENV.free_days({most = 1, days = 7})
      local b = LABS(1)
      UNITS[1].status.labors[0] = true         -- a new one from the work details, and the save fails
      FAIL = function() return true end NOW = NOW + 1200 ENV.ensure()
      local c = LABS(1)
      FAIL = nil NOW = NOW + 1200 ENV.ensure()
      local d = LABS(1)
      FAIL = function() return true end
      local back = ENV.free_days({release = true})
      FAIL = nil
      local again = ENV.free_days({release = true})
      return r.ok, a, seen[2], b, c, d, back.ok, again.ok, LABS(1)
    """)
    assert out == (False, "0111", "0111:HAUL_ITEM BREWER", "0010", "1010", "0010", False, True, "1111"), out


@test("free days: fewer places than are on leave: who misses it least goes back; none at all calls everybody back")
def _():
    out = FT["world"]().execute("""
      for i = 1, 4 do MAN(i, 7, {[1] = -20000 * i}) end
      ENV.free_days({most = 4, days = 7})
      local dry = ENV.free_days({most = 2, days = 7, dry_run = true})
      local r = ENV.free_days({most = 2, days = 7})
      return dry.released, LABS(1) == '0111', r.released, r.members, r.unchanged == nil, LABS(1) .. LABS(2) .. LABS(3) .. LABS(4), #ENV.section().out
    """)
    assert out == (2, True, 2, 2, True, "0111" "0111" "0010" "0010", 2), out
    small = {"total": 9, "adults": 9, "in_squads": 5}
    assert FT["ask"](FT["report"](dwarves=small, freetime={"out": [{"id": 5}]})) == [{"type": "free_days", "release": True}]
    assert FT["ask"](FT["report"](dwarves=small)) == []


@test("needs that could not be read: the leave ends, the stay is over, and neither counts as judged")
def _():
    out = FT["world"]().execute("""
      MAN(1, 7, {[1] = -90000})
      ENV.free_days({most = 1, days = 7})
      UNITS[1].status.current_soul = nil
      NOW = NOW + 3 * 1200 ENV.ensure()
      local s = ENV.section()
      return s.tally == nil, s.why.unread, LABS(1), #s.out
    """)
    assert out == (True, 1, "0111", 0), out
    rt, _env = FR["world"]()
    out = rt.execute("""DWARF(1) UNITS[1].status.current_soul = nil
      local d = {days = 28, stays = {['1'] = {at = NOW - 5 * 1200, met = 0, talks = 0, friends = 0, place = 'close'}}}
      ENV.left(d, '1', UNITS[1], NOW, 'time') return d.tally == nil, d.stays['1'] == nil""")
    assert out == (True, True), out


@test("one sent away is on record before he is let go; not saved: nobody goes; DF refuses: off the record; not held to it: said")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    run = """
      local how, src = ...
      local log, u = {}, {id = 9, citizen = true, status = {}}
      df = {global = {plotinfo = {civ_id = 1}}}
      U = {fort_entity = function() return {entity_links = {[0] = {target = 1}}} end}
      dfhack = {units = {getReadableName = function() return 'Inod' end, isCitizen = function(x) return x.citizen end}}
      report_citizens = function() return {u} end
      local function say(w) return function() table.insert(log, w) if how == w then error('x') end return how ~= 'unsaved' or w ~= 'book' end end
      local L = {kept = function() return false end, family = function() return false end, book = say('book'), unbook = say('unbook'), free = say('free'), hold = say('hold')}
      local em = {canLeave = function() return true end, desert = function(x) table.insert(log, 'desert') if how == 'desert' then error('x') end x.citizen = false end}
      reqscript = function(n) return n == 'emigration' and em or L end
      assert(load(src))()
      local r = expel_one(nil, nil, false, true)
      return r.ok, table.concat(log, ' '), r.follow_error ~= nil
    """
    src = P["part"](P["lua"]("ai-society-needs.lua"), "expel_one")
    for how, want in (("", (True, "book free desert hold", False)), ("unsaved", (False, "book", False)), ("book", (False, "book", False)),
                      ("desert", (False, "book free desert unbook", False)), ("free", (False, "book free unbook", False)),
                      ("hold", (True, "book free desert hold", True))):
        got = LuaRuntime(unpack_returned_tuples=True).execute(run, how, src)
        assert got == want, (how, got)


if __name__ == "__main__":
    finish()
