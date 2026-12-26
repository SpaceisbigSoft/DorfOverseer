"""(0.116d people) A captain relieved: the floor of workers by the fort's type, and the army as it was when a step fails; who is
compared with the friends' places and the free days, and for how long; a record kept is written with anybody's.

    python tests/test_116d_people_counts.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402

_run, harness.finish = harness.finish, lambda *a, **k: None      # (the neighbours' worlds, not their tests)
import test_113_freetime_days as TT  # noqa: E402
import test_113_friends_table as FR  # noqa: E402
import test_116_saves_captain as SC  # noqa: E402
import test_116_saves_keep as SK  # noqa: E402
harness.RESULTS.clear()
harness.finish = _run
import planner_freetime as FT  # noqa: E402
import planner_friends as F  # noqa: E402
from effects.health_care import _friends  # noqa: E402
from harness import finish, test  # noqa: E402
from planner_core import PLANNER_CONFIG as C, Proposal  # noqa: E402

CFG = {**C, **F.CONFIG}


def ask(men, adults, militarism=0, plans=()):
    s, p = FR.report(), list(plans)
    s["needs"]["stressed"] = [{"id": 5, "stress": "miserable", "squad": True, "leader": True, "stress_now": 6}]
    s["military"]["soldiers"], s["dwarves"]["adults"], s["dwarves"]["total"] = men, adults, adults or 0
    s["settings"] = {"traits": {"militarism": militarism}}
    F.captain(s, FR.Mem(), CFG, p)
    return [x.action.get("stand_in", 0) for x in p if x.rule == "captain_relief"]


@test("civilians join for a relief only while the workers of the fort's type can spare them; five soldiers need none")
def _():
    from planner_military_squads import civilian_cap
    s = FR.report()
    for adults in (12, 14, 15, 16, 17, 20, 40):
        s["dwarves"]["adults"] = adults
        for men in (3, 4):
            assert ask(men, adults) == ([5 - men] if civilian_cap(s, CFG) >= 5 else []), (men, adults)
    assert ask(3, 40) == [2] and ask(3, 14) == [] and ask(5, 14) == [0]
    assert ask(3, None) == [], "the grown not read: nobody is drafted"
    assert ask(3, 40, plans=[Proposal("squad_fill", {"type": "squad_fill", "squad_id": 7, "count": 2}, "r", 3)]) == []


@test("the bridge drafts no more than it was told the workers can spare, and nobody untold")
def _():
    for allowed in ("", ", stand_in = 1"):
        got = SC.world(3).execute("local r = ENV.captain_relief({unit_id = 1, skill = 5%s}) return r.ok, r.waiting, ARMY(), ASKED" % allowed)
        assert got == (False, True, 3, 0), (allowed, got)


@test("a draft that breaks off after the first man: he goes again, the captain stays, the army as it was")
def _():
    got = SC.world(3).execute("""
      local old = ENV.reqscript
      ENV.reqscript = function(n) local m = old(n)
        if n == 'ai-military' then m.fill = function(sid) ENV.dfhack.military.addToSquad(21, sid, 6) error('half way') end end
        return m end""" + SC.GO)
    assert got[:4] == (False, 7, 101, 3), got


@test("a stand-in the game does not let go is told, and the next one goes in his place")
def _():
    keep = """local o = ENV.dfhack.military.removeFromSquad
      ENV.dfhack.military.removeFromSquad = function(i) if HELD[i] then return false end return o(i) end """
    go = """ local r = ENV.captain_relief({unit_id = 1, skill = 5, stand_in = 5 - ARMY()})
      return r.ok, ARMY(), r.joined and #r.joined or 0, r.joined and r.joined[1].unit_id, r.over"""
    assert SC.world(4).execute("HELD = {}" + keep + go) == (True, 4, 1, 21, None), "he fills the place"
    assert SC.world(3).execute("HELD = {[22] = true}" + keep + go) == (True, 3, 1, 22, None), "the other one goes"
    assert SC.world(4).execute("HELD = {[21] = true} REFUSES = 5 " + keep + go) == (False, 5, 1, 21, None)


SEAT = r"""
  ENV.reqscript('ai-util').site_put = function(k, d) if FAIL then return false, 'no' end SITE[k] = COPY(d) return true end
  ENV.reqscript('ai-util').site_get = function(k, d) return COPY(SITE[k]) or d end
  WATCH = function() local l = {} for k in pairs(SITE['ai-overseer/friends-watch'].open) do l[#l + 1] = k end table.sort(l) return table.concat(l) end
  for i = 1, 6 do DWARF(i) LONELY(i) end
  LIKE(1, 2, 70, 3) LIKE(2, 1, 70, 3)
  UNITS[5].military.squad_id, UNITS[6].military.squad_id = 7, 7
  SEATED = function(offered)
    local d = {members = {}, out = {}, friends = {}, soldiers = {}, place = 'hall', friend_days = 7}
    ENV.seat{d = d, now = NOW, may = function() return true end, civilians = 2, soldiers = 0, offered = offered, name = function(u) return 'd' .. u.id end,
             admit = function(u) d.members[tostring(u.id)] = NOW return true end}
    SITE['ai-overseer/recreation'] = d
    return d
  end
"""


def friends():
    rt, _env = FR.world()
    rt.execute("COPY = function(v) if type(v) ~= 'table' then return v end local o = {} for k, x in pairs(v) do o[k] = COPY(x) end return o end FAIL = false")
    rt.execute(SEAT)
    return rt


@test("friends: only a kind there were places for is compared; one given free days is no longer watched")
def _():
    out = friends().execute("""
      SEATED({civilians = true, soldiers = false}) local a = WATCH()
      SITE = {} SEATED({civilians = true, soldiers = true}) local b = WATCH()
      ENV.unwatch('5') return a, b, WATCH()""")
    assert out == ("34", "3456", "346"), out
    rt = TT.world()
    rt.execute("""OUT = {} local old = ENV.reqscript
      ENV.reqscript = function(n) if n == 'ai-feat-friends' then return {unwatch = function(id) table.insert(OUT, id) end} end return old(n) end
      MAN(1, 7, {[1] = -90000}) MAN(2, 7, {[1] = -20000}) ENV.free_days({most = 1, days = 7, dry_run = true}) assert(#OUT == 0)
      ENV.free_days({most = 1, days = 7})""")
    assert rt.eval("table.concat(OUT, ' ')") == "1"
    assert "offered = {civilians = friends > 0, soldiers = soldiers > 0}" in (ROOT / "lua" / "ai-society-burrows.lua").read_text(encoding="utf-8")


@test("friends: a verdict that could not be written is not told; one who can't be read when his week is over gives his place back unjudged")
def _():
    out = friends().execute("""
      SEATED({civilians = true})
      NOW = NOW + 7 * 1200
      FAIL = true
      local a = ENV.friends_section().others
      FAIL = false
      UNITS[3].status.current_soul = nil
      local o = ENV.friends_section().others
      return a == nil, o.n, WATCH()""")
    assert out == (True, 1, ""), out


@test("both counts begin anew after a year, so a cure given up is tried again; within the year they stand")
def _():
    out = friends().execute("""
      SITE['ai-overseer/recreation'] = {members = {}, tally = {hall = {n = 30, met = 1, need = 1}}}
      SITE['ai-overseer/friends-watch'] = {open = {}, tally = {others = {n = 40, need = 9}}}
      local a = ENV.friends_section()
      NOW = NOW + 300 * 1200 local b = ENV.friends_section()
      NOW = NOW + 40 * 1200 local c = ENV.friends_section()
      SITE['ai-overseer/recreation'].tally.hall = {n = 33, met = 3, need = 2}
      local e = ENV.friends_section()
      return a.stays.hall.n, a.others.n, b.stays.hall.n, b.others.n, c.stays == nil, c.others == nil, e.stays.hall.n, e.stays.hall.need""")
    assert out == (30, 40, 30, 40, True, True, 3, 1), out
    out = TT.world().execute("""
      SITE['ai-overseer/freetime'] = {tally = {n = 30, met = 1, need = {}}, others = {n = 40, met = 9, need = {}}}
      ENV.ensure() local a = ENV.section()
      NOW = NOW + 300 * 1200 ENV.ensure() local b = ENV.section()
      NOW = NOW + 40 * 1200 ENV.ensure() local c = ENV.section()
      return a.tally.n, b.tally.n, b.others.n, c.tally == nil, c.others == nil""")
    assert out == (30, 30, 40, True, True), out


@test("free days: compared need by need, so those who miss prayer are not held against those who miss company")
def _():
    def sec(tally, others):
        def side(rows):
            return {"n": sum(n for n, _ in rows.values()), "met": sum(m for _, m in rows.values()),
                    "need": {k: {"n": n, "met": m} for k, (n, m) in rows.items()}}
        return {"freetime": {"tally": side(tally), "others": side(others)}}
    c = FT.CONFIG
    assert FT.worth_it(sec({"PrayOrMeditate": (30, 6)}, {"Socialize": (30, 25)}), c), "nothing alike to compare with"
    assert not FT.worth_it(sec({"PrayOrMeditate": (30, 6)}, {"PrayOrMeditate": (30, 6)}), c)
    assert FT.worth_it(sec({"PrayOrMeditate": (30, 9)}, {"PrayOrMeditate": (30, 6), "Socialize": (30, 29)}), c)
    assert not FT.worth_it(sec({"PrayOrMeditate": (30, 2)}, {"Socialize": (3, 0)}), c), "under one in ten: given up as before"


@test("the ledger: no verdict from a report whose friends could not be read, or when the count began anew between")
def _():
    a, r = {"type": "recreation", "friends": 4}, {"added": ["Urist (for friends)"]}

    def rep(n=None, need=0, **kw):
        return {"friends": {"days": 7, **({"stays": {"hall": {"n": n, "need": need}}} if n is not None else {})}, **kw}
    assert _friends(rep(10, 1), rep(20, 3), a, r) is True and _friends(rep(10, 1), rep(21, 2), a, r) is False
    assert _friends(rep(), rep(5, 1), a, r) is True, "no stay judged yet: a start from zero"
    for was in ({}, {"friends": {"error": "x"}}, rep(10, 1, _errors={"friends": "x"})):
        assert _friends(was, rep(20, 3), a, r) is None, was
    assert _friends(rep(10, 1), {}, a, r) is None and _friends(rep(30, 3), rep(2, 1), a, r) is None


@test("a record kept after a failed write goes with the next write of any other key, before the map is gone")
def _():
    for speed in (False, True):
        out = SK.world(speed).execute(r"""
          U.site_put('other', {a = 1}) U.site_get('other', {})
          FAIL = true
          U.site_put('k', {a = 2}, true)
          U.site_put('taken back', {a = 3})
          FAIL = false
          U.site_put('other', {a = 1})
          U.dfhack.onStateChange['ai-util-site-held'](SC_MAP_UNLOADED)
          return STORE.k and STORE.k.a, STORE['taken back'] == nil, U.site_get('k', {}).a""")
        assert out == (2, True, 2), (speed, out)


if __name__ == "__main__":
    raise SystemExit(finish())
