"""(0.109 x3) The bench of 0.108.1, 23 Dec 22:38 (were_inside): 11 dwarves, 4 miners with 4 of the
6 picks in hand, nobody idle. The tavern stood at 55 of 118 for 45 days, at priority 1 too, its
jobs "Dig, no worker" on open, dry, cold rock; 17 vaults were dug in the 10 days the alarm
stopped the other work, and nothing after it. Now some miners are kept to digging meanwhile.

    python tests/test_109_x3-digs.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, make_test, test  # noqa: E402

import test_106_weres as W6  # noqa: E402
from planner import Memory, record  # noqa: E402
from planner_building_rooms import _dig_stall_rule  # noqa: E402
from planner_core import PLANNER_CONFIG, TICKS_PER_DAY  # noqa: E402
from planner_upkeep import NO_CHANGE  # noqa: E402
from test_109_berserk import need  # noqa: E402

lua_test = make_test(before=need)
CFG = PLANNER_CONFIG
OPEN = "x140 y141 z169: Dig, no worker (dessource, priority 1)"          # the run's own words


def raises(days=30, cfg=CFG, waiting=(OPEN,), miners=4, queued=9, **labor):
    m, out = Memory(), []
    for day in range(days):
        s = {"date": {"year": 251, "tick": 10660 + day * TICKS_PER_DAY}, "labor": dict({"miners": miners}, **labor),
             "stocks": {"drink": 900, "prepared_meals": 900}}      # (0.110: food not counted is no food)
        lv = {"id": 17, "kind": "tavern", "phase": "dig", "urgent": True,
              "dig": {"dug": 55, "total": 118, "digging": 0, "queued": queued, "waiting": list(waiting)}}
        ps = []
        _dig_stall_rule(s, m, cfg, [lv], ps, [])
        ps = [p for p in ps if p.action["type"] == "prioritize_dig"]
        record([(p, {"ok": True, "priority": p.action["priority"], "tiles": 63}) for p in ps], s, m)
        out += [(day, p.action.get("miners"), p.reason) for p in ps]
    return out


@test("brain: the tavern that stood 45 days: from a week on two of its four miners are kept to digging, what they do is told")
def _():
    now = [{"id": 1, "job": "SmoothFloor", "pick": True}, {"id": 2, "job": "StoreItemInStockpile", "pick": False},
           {"id": 3, "job": "Dig", "pick": True, "only": True, "kept": True}]
    got = raises(miners_now=now)
    kept = [(d, n) for d, n, _r in got if n]
    assert kept and kept[0][0] <= 9 and {n for _d, n in kept} == {2}, got          # (old code: never)
    assert all(n is None for d, n, _r in got if d < 7), got                        # not at the first raise
    assert "SmoothFloor, StoreItemInStockpile with no pick, Dig (kept)" in got[-1][2], got[-1]


@test("brain: never where the miners can't help, half of them at most, and 0 turns it off")
def _():
    n = lambda **kw: {x for _d, x, _r in raises(**kw)}  # noqa: E731
    for bar in ("beside ground the dwarves can't reach", "no open ground beside it", "warm stone", "damp (water or an aquifer beside it)"):
        assert n(waiting=(OPEN + ", " + bar,)) == {None}, bar
    assert n(waiting=("x1 y1 z1: Dig by Udil",), queued=0) == {None}
    assert n(miners=0) == {None} and 1 in n(miners=1) and 1 in n(miners=3) and 2 in n(miners=12)
    assert n(cfg=dict(CFG, dig_keep_miners=0)) == {None}


@test("brain: a raise that keeps miners is no \"nothing changed\" (it would be held past the fortnight)")
def _():
    a, r = {"type": "prioritize_dig"}, {"already": True, "tiles": 0, "renewed": 0}
    assert NO_CHANGE["prioritize_dig"](a, r) and not NO_CHANGE["prioritize_dig"](a, dict(r, kept=2))


def world():
    w = W6.World()
    w.x("""
        for i = 2, 5 do G.unit(i, 'Miner', 20 + i) end
        for i, u in pairs(G.cit) do
            u.mood = -1; u.flags4 = {only_do_assigned_jobs = false}; u.status = {labors = {[1] = i >= 2}} end
        E.df.unit_labor = {MINE = 1}
        E.dfhack.units.isAdult = function() return true end
        G.levels = {{id = 17, phase = 'dig'}}
        E.W.VAULT_DO.tick = F.GAME.tick
        E.reqscript0 = E.reqscript
        E.reqscript = function(n) if n == 'ai-builder' then return {load_projects = function() return {list = G.levels} end,
            prioritize_project = function(id, pri, dry) return {ok = true, priority = G.pri or pri, dry_run = dry or nil} end,
            yield_dig = function() return {} end, renew_dig_at = function() end} end return E.reqscript0(n) end""")
    marks = lambda: [i for i in range(1, 6) if w.G.cit[i].flags4.only_do_assigned_jobs]  # noqa: E731
    return w, marks


@lua_test("lua: kept for the time asked with nobody cursed; the mark off when it is up, when nothing is dug any more, and when halted")
def _():
    w, marks = world()
    w.start(0, 1000)
    keep = lambda: w.x("G.n = E.W.miners_on(2, E.W.VAULT_DO.tick() + 5000)")  # noqa: E731
    keep()
    assert marks() == [2, 3] and w.G.n == 2, (marks(), w.G.n)
    w.run(1000 + 4000)
    assert marks() == [2, 3], "a vault watcher with nothing to dig leaves them"
    w.run(1000 + 6000)
    assert marks() == [], marks()
    keep()
    w.x("G.levels[1].phase = 'furnish'")
    w.run(1000 + 7000)
    assert marks() == [], marks()
    w.x("G.levels[1].phase = 'dig'")
    keep()
    w.x("G.halted = true")
    w.run(1000 + 8000)
    assert marks() == [], marks()


@lua_test("lua: the raise keeps them (never dry, never for the ruler's level at 4, never unasked)")
def _():
    w, marks = world()
    w.start(0, 1000)
    src = ((ROOT / "lua" / "ai-bridge-actions.lua").read_text(encoding="utf-8") + "\n"
            + (ROOT / "lua" / "ai-bridge-actions-lore.lua").read_text(encoding="utf-8"))
    cut = "DIG_KEEP_TICKS = " + src.split("DIG_KEEP_TICKS = ", 1)[1].split("\n-- (0.105.35) an AI level's marker", 1)[0]
    w.G.src = cut
    w.x("""
        local e = setmetatable({project_id = function(a) return a.project_id end, int_in = function(v) return v end,
            reqscript = function(n) if n == 'ai-werecells' then return E.W end
                if n == 'ai-util' then return {abs_tick = E.W.VAULT_DO.tick} end return E.reqscript(n) end}, {__index = _G})
        assert(load(G.src, 'act', 't', e))()
        G.act = e.act_prioritize_dig""")
    act = lambda **kw: w.G.act(w.lua.table_from(dict({"project_id": 17, "priority": 1}, **kw)))  # noqa: E731
    act()
    act(miners=2, dry_run=True)
    w.G.pri = 4
    act(miners=2)
    assert marks() == []
    w.G.pri = None
    assert act(miners=2).kept == 2 and marks() == [2, 3]


@lua_test("lua: the report tells each miner's job, whether a pick is in his hands, and whether he is kept to digging")
def _():
    import test_labor as TL
    g = TL.game(TL.SEVEN, [TL.PICK], TL.DETAILS, dig=60)
    g["lua"].execute("""local g, b = ...
        b[1].job.current_job = {job_type = 1}; b[1].flags4 = {only_do_assigned_jobs = true}
        b[1].inventory = {{item = {}}, {item = {subtype = {skill_melee = g.df.job_skill.MINING}}}}""", g["env"], g["by_id"])
    rows = [dict(r) for r in g["env"].survey().miners_now.values()]
    assert rows == [{"id": 1, "job": "BrewDrink", "pick": True, "only": True}], rows
    g["lua"].execute("local b = ... b[1].job.current_job = nil; b[1].flags4 = nil; b[1].inventory = {}", g["by_id"])
    assert [dict(r) for r in g["env"].survey().miners_now.values()] == [{"id": 1, "job": "none", "pick": False}]


@lua_test("lua: a boulder in hand (no subtype: reading it throws) hides no pick")
def _():
    import test_labor as TL
    g = TL.game(TL.SEVEN, [TL.PICK], TL.DETAILS, dig=60)
    g["lua"].execute("""local g, b = ...
        local boulder = setmetatable({}, {__index = function(_, k) error('Cannot read field item_boulderst.' .. k .. ': not found.') end})
        b[1].inventory = {{item = {subtype = {skill_melee = g.df.job_skill.MINING}}}, {item = boulder}}""", g["env"], g["by_id"])
    rows = [dict(r) for r in g["env"].survey().miners_now.values()]
    assert rows == [{"id": 1, "job": "none", "pick": True}], rows


@lua_test("lua: the mark on or off, and the labours worked out anew each time (the mark alone changes none)")
def _():
    w, marks = world()
    w.start(0, 1000)
    w.x("""G.again = {}
        E.dfhack.units.setAutomaticProfessions = function(u) table.insert(G.again, u.flags4.only_do_assigned_jobs) end
        E.W.miners_on(2, E.W.VAULT_DO.tick() + 5000)""")
    assert marks() == [2, 3] and list(w.G.again.values()) == [True, True]
    w.x("E.W.miners_back(true)")
    assert marks() == [] and list(w.G.again.values()) == [True, True, False, False]


if __name__ == "__main__":
    finish()
