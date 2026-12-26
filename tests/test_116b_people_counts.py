"""(0.116b people) Who counts as untouched beside the free days and the friends' places; the refuge's links and barrels when a save fails
or no feeder is left; a type's first level and the hospital never meet.

    python tests/test_116b_people_counts.py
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
import test_115_refloads_hands as TR  # noqa: E402
import test_116_refuge_alarm as TA  # noqa: E402
harness.RESULTS.clear()
harness.finish = _run
from defence_world import back  # noqa: E402
from harness import finish, test  # noqa: E402
from planner_core import PLANNER_CONFIG as C, young_fort  # noqa: E402

DAY = 1200


@test("free days: who was in the burrow, is hurt, held, mad or dead, or was called back with all, is not judged as untouched; the rest are")
def _():
    out = TT.world().execute(r"""
      local dead = {}
      ENV.dfhack.units.isCitizen = function(u) return not dead[u.id] end
      local function go(what, undo)
        SITE, UNITS, BURROW, HALT, dead = {}, {}, {}, false, {}
        for i = 1, 3 do MAN(i, 7, {[1] = -90000 + i}) end
        ENV.free_days({most = 1, days = 7})
        what()
        UNITS[2].status.current_soul.personality.needs[1].focus_level = 400
        NOW = NOW + 200 ENV.ensure()
        local d = SITE['ai-overseer/freetime']
        return (d.others.n or 0) .. (d.watch['2'] and 'w' or '-') .. (d.watch['3'] and 'w' or '-')
      end
      return table.concat({go(function() end), go(function() BURROW = {[2] = true} end), go(function() UNITS[2].health = {flags = {needs_healthcare = true}} end),
        go(function() UNITS[2].held = true end), go(function() dead[2] = true end), go(function() HALT = true end)}, ' ')
    """)
    assert out == "1-w 0-w 0-w 0-w 0-w 0--", out


@test("friends: who was in the burrow between two reports, and who died, is not judged as left at his work; the third is")
def _():
    rt, _env = FR.world()
    out = rt.execute(r"""
      ENV.reqscript('ai-util').site_put = function(k, d) SITE[k] = d return true end
      local dead = {}
      ENV.dfhack.units.isCitizen = function(u) return not dead[u.id] end
      for i = 1, 6 do DWARF(i) end
      for i = 1, 5 do LONELY(i) end
      LIKE(1, 2, 70, 3) LIKE(2, 1, 70, 3)
      local d = {members = {}, out = {}, friends = {}, soldiers = {}, place = 'hall', friend_days = 7}
      ENV.seat{d = d, now = NOW, may = function() return true end, civilians = 2, soldiers = 0, name = function(u) return 'd' .. u.id end,
               admit = function(u) d.members[tostring(u.id)] = NOW return true end}
      SITE['ai-overseer/recreation'] = d
      local open = SITE['ai-overseer/friends-watch'].open
      local all = open['3'] and open['4'] and open['5'] and true
      NOW = NOW + 3 * 1200
      d.members['3'] = NOW                                  -- in, and out again before the next report
      d.members['3'] = nil
      ENV.left(d, '3', UNITS[3], NOW + 100, 'need met')
      UNITS[3].status.current_soul.personality.needs[1].focus_level = 400
      dead[4] = true
      NOW = NOW + 5 * 1200
      local o = ENV.friends_section().others
      return all, o.n, o.need, next(SITE['ai-overseer/friends-watch'].open) == nil
    """)
    assert out == (True, 1, 0, True), out


@test("the record can't be written: the links stay on, tried at each look; off once it can; back a day after the alarm, over a load too")
def _():
    lua, g = TA.world()
    lua.execute(r"""FAIL = true
        local u = RA.reqscript('ai-util')
        local put = u.site_put
        u.site_put = function(k, v, keep) if FAIL then return false, 'no' end return put(k, v) end
        JOBS = {{id = 1}} AL = true look(3)""")
    assert g.ties() == (2, 2, 9) and len(g.JOBS) == 0 and g.RA.may_link() is False, g.ties()
    lua.execute("JOBS = {{id = 2}} FAIL = false look(1)")
    assert g.ties() == (0, 0, 0) and len(g.JOBS) == 0, (g.ties(), "(0.116d) the load DF sent meanwhile for a link still on goes too")
    lua.execute("RA.unload() AL = false look(30)")
    assert g.ties() == (2, 2, 9)
    lua, g = TA.world()                                     # (the alarm over before it could be written: nothing was touched)
    lua.execute("RA.reqscript('ai-util').site_put = function() return false end AL = true look(2) AL = false look(30)")
    assert g.ties() == (2, 2, 9) and g.RA.may_link() is True


def linked():
    """The fill with its drink pile linked after twelve loads in vain, the pile's real side of the links in f.W.pile_links."""
    f = TA.with_alarm(TR.crew())
    f.W.drop = True
    for _ in range(4):
        f.fill(meals=0)
        f.W.haul(99)
        f.W.tick += DAY
    f.fill(meals=0)
    assert f.W.links == 1 and f.w.fill.drink.linked, back(f.w.fill)
    return f


@test("booked as linked and no link left (feeders gone, or not put back): loads by hand again at once; one link left: as it was")
def _():
    for n, may in ((0, True), (1, True), (0, False)):
        f = linked()
        f.lua.execute(r"""local W, n = ...
            for _, b in pairs(W.by) do b.links = {take_from_pile = {}} for i = 1, n do b.links.take_from_pile[i] = {} end end""", f.W, n)
        f.W.may, f.W.drop = may, False
        r = f.fill(meals=0)
        free = n == 0 and may
        assert bool(f.w.fill.drink.linked) is not free and (r["made"] > 0) is free, (n, may, r, back(f.w.fill))


@test("a type's own first level never stands before a hospital of the ladder: that asks for a fort no longer young, or for the hurt")
def _():
    assert C["young_fort"] <= C["min_dwarves_for_hospital"]
    assert not young_fort({"dwarves": {"total": C["min_dwarves_for_hospital"]}, "stocks": {}}, C)


if __name__ == "__main__":
    raise SystemExit(finish())
