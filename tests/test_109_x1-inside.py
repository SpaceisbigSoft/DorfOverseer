"""(0.109) The bench of 0.108.1, 23 Dec: berserk (22:51: staged at tick 3294, alarm 3300, the
first dead 3324, the second look not before 3325) and were_inside (22:38: twelve vaults
marked from 23500 on, none dug by the change at 29984; three recruits at three beasts).

    python tests/test_109_x1-inside.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import make_test, test, finish  # noqa: E402

import planner_military_weres as PW  # noqa: E402
import test_106_weres as W6  # noqa: E402
from features import f_safety as F  # noqa: E402
from planner_core import PLANNER_CONFIG, Proposal  # noqa: E402
from lua_modules_util import donow  # noqa: E402
from test_1071_bench import lua_world  # noqa: E402
from test_109_berserk import MAD, MIL, POT, World, need  # noqa: E402

lua_test = make_test(before=need)
STAGED = 23414


@lua_test("lua: the look: read once, it is read again 3 ticks after and the squad ordered: 9 ticks after the staging, not 31")
def _():
    from lupa.lua53 import LuaRuntime
    w = World()
    w.squad(MIL, POT)
    lua = LuaRuntime(unpack_returned_tuples=True)
    src = (ROOT / "lua" / "ai-feat-safety.lua").read_text(encoding="utf-8")
    E = lua.execute(r"""
        local src, look, unsure = ...
        G = {waits = {}}
        local e = setmetatable({}, {__index = _G})
        e.df = {global = {cur_year = 0, cur_year_tick = 1000}}
        e.dfhack = {isMapLoaded = function() return true end, timeout = function(n, _, fn) table.insert(G.waits, n); G.fn = fn return 1 end,
                    timeout_active = function() end}
        e.reqscript = function(n)
            if n == 'ai-berserk' then return {look = look, unsure = unsure, report = function() end} end
            if n == 'ai-status' then return {is_halted = function() return false end} end
            if n == 'ai-military' then return {} end
            if n == 'ai-util' then return {fort_entity = function() end} end
            error(n)
        end
        assert(load(src, 'safety', 't', e))()
        G.start = e.start
        return G""", src, lambda h: w.B.look(False), lambda: bool(w.B.unsure()))
    E.start()
    w.mad()
    t0 = w.W.t
    for _i in range(3):
        w.W.t += E.waits[len(E.waits)]
        E.fn()
    assert list(E.waits.values()) == [25, 3, 25, 25], list(E.waits.values())
    assert w.targets() == [[MAD]] and w.W.t - t0 <= 25 + 3 + 25


@lua_test("lua: two miners kept to digging while a cursed dwarf's vault is rock (nobody dug for five days); the mark off again, only ours")
def _():
    w = W6.World()
    w.x("""
        G.dug = 0
        E.W.others_wait0 = E.W.others_wait
        for i = 2, 6 do G.unit(i, 'Miner', 20 + i) end
        for i, u in pairs(G.cit) do
            u.mood = -1; u.flags4 = {only_do_assigned_jobs = false}; u.status = {labors = {[1] = i >= 2}} end
        G.cit[1].cursed = true; G.cit[2].cursed = true; G.cit[6].military.squad_id = 7
        E.df.unit_labor = {MINE = 1}
        E.dfhack.units.isAdult = function() return true end
        E.reqscript0 = E.reqscript
        E.reqscript = function(n) if n == 'ai-builder' then return {yield_dig = function() return {} end, renew_dig_at = function() end} end return E.reqscript0(n) end
        G.dig_after = 10 ^ 9                       -- nobody digs of himself""")
    marks = lambda: [i for i in range(1, 7) if w.G.cit[i].flags4.only_do_assigned_jobs]  # noqa: E731
    w.start(0, STAGED)
    w.run(STAGED + 400)
    assert marks() == [3, 4], marks()              # (old code: none)
    w.G.cit[3].military.squad_id = 7               # drafted: another in his place
    w.run(STAGED + 800)
    assert marks() == [4, 5], marks()              # (clash: the drafted one let go)
    w.x("G.halted = true")                         # the AI halted: everybody as before
    w.run(STAGED + 1200)
    assert marks() == []
    w.x("G.halted = false; G.cit[4].flags4.only_do_assigned_jobs = true")      # the player's own mark is not lifted
    w.run(STAGED + 1600)
    assert marks() == [4, 5]
    w.x("G.cit[1].cursed = false; G.cit[2].cursed = false")
    w.run(STAGED + 2000)
    assert marks() == [4], marks()


def beasts(held=3, on=None, near=(0, 2, 1)):
    ids = [16782, 16783, 16784]
    q = {"id": 192, "name": "The Recruits", "members": 3, "power": {"armed": held, "in_hand": held, "soldiers": 3, "armored": 2, "skill": 0}}
    if on:
        q.update(ai_orders=1, kill_ids=on)
    s = {"hazards": {"berserk": [{"id": i, "name": f"w{i}", "changed": True} for i in ids]}, "military": {"squads": [q]},
         "werewatch": {"armed": True, "on": True, "loose": [{"id": i, "own": True, "outside": False, "near": n} for i, n in zip(ids, near)]}}
    props, notes = [Proposal("squad_attack", {"type": "squad_orders", "squad_id": 192, "kill": ids}, "x", 0)], []
    PW.were_fight_filter(s, dict(PLANNER_CONFIG), props, notes)
    return [p.action["kill"] for p in props], notes


@test("brain: three soldiers, three beasts: all at the one with most civilians by it, not one each; kept at it; six armed: all three")
def _():
    got, notes = beasts()
    assert got == [[16783]] and any("together at 1" in n for n in notes), (got, notes)      # (old code: all three)
    assert beasts(on=[16784])[0] == [], "at one already: left at it"
    assert beasts(held=6)[0] == [[16782, 16783, 16784]]


@test("brain: what the look did goes into the journal, each line once")
def _():
    row = {"tick": 101206500, "what": "alarm", "text": "x has gone berserk"}
    s = {"insane_spared": {"berserk": {"on": True, "rows": [], "log": [row]}}}
    m = NS(ext={})
    assert F.journal(s, m) == [{"kind": "berserk", "at": 101206500, "what": "alarm", "text": "x has gone berserk"}]
    s["insane_spared"]["berserk"]["log"].append({"tick": 101206503, "what": "sent", "text": "squad 192"})
    assert [r["what"] for r in F.journal(s, m)] == ["sent"] and F.journal(s, m) == []


@lua_test("bench: the one staged berserk is the civilian farthest from anybody, not the first of the list")
def _():
    ask, w, to = lua_world()
    u = w.units
    x, y, z = u[2].pos.x, u[2].pos.y, u[2].pos.z
    for i in range(1, 60):
        if u[i] is not None and i not in (2, 3, 4):
            u[i].pos.x, u[i].pos.y = x, y
    u[3].pos.x, u[3].pos.y, u[3].pos.z = x, y, z
    u[4].pos.x, u[4].pos.y, u[4].pos.z = x + 4, y, z
    r = ask("berserk")
    assert r["ok"] and r["units"] == [4] and r["room"] == 4, r


BUSY = """
    -- a fort where everybody is busy: a job is done only once it is set to be done before the rest
    G.dig_after = 10 ^ 9; G.wall_after = 10 ^ 9
    E.df.job_type = {Dig = 1, ConstructBuilding = 2}
    E.dfhack.job.getWorker = function(j) return j.src.worker end
    E.df.global.world.jobs = setmetatable({}, {__index = function(_, key)
        if key ~= 'list' then return nil end
        local head = {}
        local last = head
        for _, j in ipairs(G.jobs) do
            j.flags = j.flags or {do_now = false}
            if not j.id then G.last_id = (G.last_id or 0) + 1; j.id = G.last_id end
            last.next = {item = {id = j.id, src = j, job_type = j.what == 'dig' and 1 or 2, pos = {x = j.x, y = j.y, z = j.z}, flags = j.flags}}
            last = last.next
        end
        return head
    end})
    G.unit(2, 'Two', 24); G.unit(3, 'Three', 28)
    for i = 1, 3 do G.cit[i].cursed = true end"""
PUSH = "for _, j in ipairs(G.jobs) do if j.flags and j.flags.do_now and j.at > 10 ^ 8 then j.at = G.t + 900 end end"


def busy(first=None):
    w = W6.World()
    w.x(BUSY)
    d = donow(w.lua)                               # the real ledger, 8 workers: four at once
    w.x('''local D = a; local rq = E.reqscript
        D.GAME.tick = function() return E.F.GAME.tick() end
        D.GAME.jobs = function() local by, l = {}, E.df.global.world.jobs.list.next
            while l do by[tostring(l.item.id)] = l.item; l = l.next end return by end
        E.W.reqscript = function(n) if n == 'ai-feat-donow' then return D end return rq(n) end''', d)
    if first is not None:
        w.F.act_watch(w.lua.table_from({"on": True, "dig_first": first}))
    w.start(0, STAGED)
    seen = []

    def each(_t):
        seen.append(int(w.x("local n = 0; for _, j in ipairs(G.jobs) do if j.flags and j.flags.do_now then n = n + 1 end end return n")))
        w.x(PUSH)
    return w, each, seen


@lua_test("lua: everybody busy with other work: the vaults' digging and walls done first, three cursed walled in at the change (the bench: no cell in 5.6 days)")
def _():
    w, each, seen = busy()
    w.run(29984, each)                             # the change of 23 Dec
    assert [w.held(i) for i in (1, 2, 3)] == [True] * 3, w.log()      # (old code: nobody)
    assert w.ready() >= 3
    assert 0 < max(seen) <= 4, seen                # half of eight workers, no more
    r = w.F.report()
    assert r.jobs is None or r.jobs.wait == 0


@lua_test("lua: hurried only as many as are wanted, a late one after a fresh one; not with weres_dig_first_on off; other jobs left alone")
def _():
    w, _each, _seen = busy()
    w.x("table.insert(G.jobs, {at = 10 ^ 9, what = 'wall', x = 20, y = 50, z = 10})")
    w.run(STAGED + 2 * 1200 + 700)                 # nobody works at all: the first four late, others begun
    jobs = w.x("local o = {} for _, j in ipairs(G.jobs) do table.insert(o, tostring(j.x) .. ',' .. tostring(j.y) .. '=' .. tostring(j.flags and j.flags.do_now)) end return table.concat(o, ' ')")
    assert "20,50=false" in jobs, jobs
    vs = list(w.state().vaults.values())
    assert len(vs) == 8 and jobs.count("=true") == 4, jobs           # (16 before the ledger: more than the fort has hands)
    assert w.F.report().jobs.wait == 8
    w, each, seen = busy(first=False)
    w.run(29984, each)
    assert max(seen) == 0 and not any(w.held(i) for i in (1, 2, 3)), seen


if __name__ == "__main__":
    finish()
