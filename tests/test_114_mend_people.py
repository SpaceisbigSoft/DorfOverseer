"""(0.114 mend) Free time, the gate's guard and the bones: what a review of the merged lanes found.

    python tests/test_114_mend_people.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
import planner_freetime as F  # noqa: E402
from defence_world import World, back  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402


def freetime():
    """The world of test_113_freetime_days (that file ends in finish(), so it is not imported)."""
    f = ROOT / "tests" / "test_113_freetime_days.py"
    ns = {"__file__": str(f), "__name__": "helpers"}
    head = f.read_text(encoding="utf-8").split("\n@test(")[0]
    exec(compile(head, str(f), "exec"), ns)  # noqa: S102
    return ns["world"]()


SET = "local function set(id, f) UNITS[id].status.current_soul.personality.needs[1].focus_level = f end "


@test("all called back from their free days: nobody waits for one any more; a dry run changes nothing")
def _():
    out = freetime().execute(r"""
      MAN(1, 7, {[1] = -20000})
      local o = {}
      local function say() table.insert(o, tostring(ENV.prays_first(UNITS[1]))) end
      ENV.free_days({most = 1, days = 7, pray = true}) say()
      ENV.free_days({release = true, dry_run = true}) say()
      ENV.free_days({release = true}) say()
      return table.concat(o, ' ')
    """)
    assert out == "true true false", out


@test("the prayers of a group that is empty at the week's last look are told")
def _():
    out = freetime().execute(SET + r"""
      MAN(1, 7, {[1] = -20000}) MAN(2, 8, {[1] = -300})
      ENV.section() NOW = NOW + 1200 set(1, 400) ENV.section()
      SQ[7].cur_routine_idx = 0
      NOW = NOW + 1200 ENV.section()
      NOW = NOW + 5 * 1200
      local p = ENV.section().week.prayer
      return p.resting and p.resting.men, p.resting and p.resting.prayed, p.duty.men, p.duty.prayed
    """)
    assert out == (0, 1, 2, 0), out
    week = {"at": 5, "days": 7, "duty": {"n": 9, "drill": 80}, "prayer": {"leave": {"men": 0, "bad": 0, "prayed": 3}, "duty": {"men": 2, "bad": 1, "prayed": 0}}}
    said = F.note({"freetime": {"out": [], "week": week}}, SimpleNamespace(ext={}), {})[0]
    assert "soldiers on free days: 3 prayers seen" in said and "soldiers on duty: 1 of 2 badly miss it" in said, said


@test("an earlier save loaded, in the same week or before it: the later needs are no measure, nobody has prayed")
def _():
    for back_to in (1, 30):
        out = freetime().execute(SET + r"""
          MAN(1, 7, {[1] = -300})
          local t0 = NOW
          ENV.section() NOW = t0 + 3 * 1200 set(1, -9000) ENV.section()
          NOW = t0 + (%d) * 1200 set(1, -400) ENV.section()
          NOW = NOW + 7 * 1200 ENV.section()
          return ENV.section().week.prayer.resting.prayed
        """ % (1 if back_to == 1 else -back_to))
        assert out == 0, (back_to, out)


def guard(w, x, y, z):
    """ai-society-animals' guard_gate on the drawn fort: the burrow's tiles, or why not."""
    src = (ROOT / "lua" / "ai-society-animals.lua").read_text(encoding="utf-8")
    part = re.search(r"(?ms)^GUARD_NAME = .*?^function guard_gate\(.*?^end$", src).group(0)
    run = w.lua.eval("""function(src, W, SW)
      local got = {}
      local function key(p) return ('%d,%d,%d'):format(p.x, p.y, p.z) end
      local env = setmetatable({
        xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end,
        find_burrow = function() return {id = 5} end,
        dfhack = {maps = {getTileFlags = function(p) return {outside = p.x < 20, flow_size = 0} end,
                          getWalkableGroup = function(p) return W.group(p.x, p.y, p.z) end},
                  burrows = {listBlocks = function() return {} end,
                             setAssignedTile = function(_, p) table.insert(got, key(p)) end,
                             isAssignedTile = function(_, p) return key(p) == got[#got] end}},
        reqscript = function(n)
          if n == 'ai-gates' then return {GATES = {scanned = true, entrances = {}}} end
          if n == 'ai-siege-way' then return SW end
          if n == 'ai-military' then return {gate_guard_check = function(ids) return ids, {} end,
                                             defend = function() return {ok = true} end} end
          return {send_home = function() return 0 end}
        end}, {__index = _G})
      assert(load(src, 'guard', 't', env))()
      return function(x, y, z, r) local a = env.guard_gate({3}, x, y, z, r); return a.ok, got, a.error end
    end""")(part, w.W, w.W.SW)
    ok, tiles, err = run(x, y, z, 2)
    return ok, back(tiles), err


@test("all the ground by the gate lies before the second line: the squads stand behind its bridge, never before it")
def _():
    need_lua()
    w = World(on=("line", "siegeway"))
    w.build("line")
    f = set(back(w.W.SW.fronts()))
    gate = (20, 50, 100)
    ok, tiles, err = guard(w, *gate)
    behind = w.row("line")["way"]["behind"]
    assert ok is True, err
    assert f"{behind['x']},{behind['y']},{behind['z']}" in tiles and not set(tiles) & f, (tiles, behind)
    assert w.W.SW.behind_near(200, 200, 100, 5) is None, "a gate elsewhere has no part in it"


@test("the bones: a list that cannot be read is no count of their units")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    src = (ROOT / "lua" / "ai-society-needs.lua").read_text(encoding="utf-8")
    rt = LuaRuntime(unpack_returned_tuples=True)
    out = rt.execute("""
        SOCIETY_PART_LOCALS = {}
        df = {global = {world = {items = {other = {}}}}}
        assert(load(...))()
        return free_bones(9), tostring(free_bones(9, true))
    """, src)
    assert out == (0, "nil"), out


if __name__ == "__main__":
    finish()
