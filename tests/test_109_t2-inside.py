"""(0.109) The bench of 23 Dec 20:12, were_inside on 0.107.0: thirteen walled cells marked,
none dug in five days, 3 dead (0.106.2 had walled all three in). The tavern (project 17, 57
of 118 tiles) had been raised to dig priority 1 on 18 Granite, the vaults' own priority; the
curse came on 20 Granite; DF's miners take the nearest of one priority (memory at the end:
the tavern 79 dug, the vaults 0). Numbers and sites below are the run's.

    python tests/test_109_t2-inside.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "brain" / "features"))
from harness import test, finish  # noqa: E402

import f_weres as FW  # noqa: E402
import planner  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import PLANNER_CONFIG as CFG  # noqa: E402

try:
    import test_106_weres as W6  # noqa: E402
    import test_r37_dig_jobs as D37  # noqa: E402
    LUA, B, W = D37.LUA, D37.B, D37.W
except ImportError:
    LUA = None

STAGED = 101226614 % 403200          # (the 0.106.2 run's; 0.107.0's within a day of it)


def need_lua():
    assert LUA is not None, "lupa is not installed"


def bench(tavern_pri):
    """A corridor with miners who dig one tile every 200 ticks, the lowest priority number
    first, among one priority the nearest first (the tavern's 61 tiles, by the stair)."""
    w = W6.World()
    w.x("""
        G.tavern = a; G.left = 61; G.queue = {}; G.asked = 0
        E.W.dig = function(cells, z) for _, c in ipairs(cells) do G.prio = c.text
            local key = c.x .. ',' .. c.y
            if not G.marked[key] then G.marked[key] = true; table.insert(G.queue, {x = c.x, y = c.y, z = z, pri = tonumber(c.text:sub(2))}) end
          end return #cells end
        local old = E.reqscript
        E.reqscript = function(n)
            if n == 'ai-builder' then return {yield_dig = function(pri)
                G.asked = G.asked + 1
                if G.tavern < pri then G.tavern = pri return {17} end return {} end} end
            return old(n) end
        function G.mine(t)
            G.turn = (G.turn or 0) + 1
            if G.turn % 2 ~= 0 then return end
            local q = G.queue[1]
            if q and not (G.left > 0 and G.tavern <= q.pri) then
                table.remove(G.queue, 1)
                table.insert(G.jobs, {at = t, what = 'dig', x = q.x, y = q.y, z = q.z})
            elseif G.left > 0 then G.left = G.left - 1 end
        end""", tavern_pri)
    w.start(0, STAGED)
    for i in (1, 2, 3):
        w.x("if a > 1 then G.unit(a, 'Dwarf', 20 + a) end; G.cit[a].cursed = true", i)
    return w


@test("lua: were_inside as on the bench: the tavern raised to 1 before the curse goes behind the vaults; all three walled in when they change")
def _():
    need_lua()
    w = bench(1)
    w.run(30200, w.G.mine)                        # (they changed at 30315)
    assert w.G.tavern == 2 and len(w.log("dig_yields")) == 1, w.log()
    assert all(w.held(i) for i in (1, 2, 3)), w.log()       # (old code: no vault dug)


@test("lua: told not to (weres_dig_first_on off): the old way, nobody held; the tavern at 2, as 0.106.2 had it: held either way")
def _():
    need_lua()
    for pri, want in ((1, False), (2, True)):
        w = bench(pri)
        r = w.F.act_watch(w.lua.table_from({"on": True, "dig_first": False}))
        assert r.ok and w.F.report().dig_first is False
        w.run(30200, w.G.mine)
        assert w.G.asked == 0 and all(w.held(i) for i in (1, 2, 3)) is want, (pri, w.log())


@test("lua: all the vaults wanted are begun in one look (the brain saw 2 of 3 and began a 40-tile drawbridge level); nobody cursed: one a look, nothing yields")
def _():
    need_lua()
    w = bench(1)
    w.run(STAGED + 400, w.G.mine)
    assert len(list(w.state().vaults.values())) == 4, w.log()        # one each and one over
    w = W6.World()
    w.x("G.asked = 0; E.W.others_wait = function(v) for _ in pairs(v) do G.asked = G.asked + 1 end return {} end")
    w.start(3)
    w.run(200)
    assert len(list(w.state().vaults.values())) == 1 and w.G.asked == 0


@test("lua: the builder unable to answer: said, the vaults begun all the same")
def _():
    need_lua()
    w = W6.World()
    w.x("G.cit[1].cursed = true")
    w.start(0, STAGED)
    w.run(STAGED + 200)
    assert w.log("dig_yield_failed") and len(list(w.state().vaults.values())) == 2


@test("lua: yield_dig: a level raised to 1 is at 2 again, its idle job renewed; one at 2, one never raised and a well are left")
def _():
    need_lua()
    W.reset()
    g = D37.lua_setup()
    D37.level()
    assert B.prioritize_project(1, 1).priority == 1 and W.get(50, 50, 20).dig_text == "d1"
    g.set_jobs(LUA.table_from({1: D37.job(50, 50, 20)}))
    assert list(B.yield_dig(2).values()) == [1]
    assert W.get(50, 50, 20).dig_text == "d2" and len(g.JOBS) == 0
    assert B.load_projects().list[1].dig_pri == 2
    assert not list(B.yield_dig(2).values())
    W.reset()
    D37.lua_setup()
    p = D37.level(dig_done="open")
    p["dig_pri"] = 1
    assert not list(B.yield_dig(2).values()) and B.load_projects().list[1].dig_pri == 1


@test("brain: the tavern stalled a second week is not raised to 1 while a cursed dwarf's vault is still to be dug; else it is")
def _():
    day = 1200
    tavern = {"id": 17, "kind": "tavern", "phase": "dig", "dig": {"dug": 57, "total": 118, "digging": 0, "queued": 9}}

    def pri(list_, phase, **cfg):
        m = Memory()
        m.dig_seen = {"17": {"dug": 57, "tick": 251 * 403200 + 10 * day, "raised_ok": 251 * 403200 + 10 * day, "raised_pri": 2}}
        s = {"date": {"year": 251, "tick": 18 * day, "season": "spring"}, "threats": {"were": {"list": list_}},
             "werewatch": {"on": True, "armed": True, "rows": [{"key": "vault:108,146,167", "phase": phase}]}}
        out = []
        planner._dig_stall_rule(s, m, dict(CFG, **cfg), [tavern], out, [])
        return [p.action["priority"] for p in out if p.rule == "dig_first"]
    who = [{"id": 16782}]
    assert pri(who, "dig") == [2]                                          # (old code: 1)
    assert pri(who, "ready") == [1] and pri([], "dig") == [1]
    assert pri(who, "dig", weres_dig_first_on=False) == [1]


@test("brain: the game told when the switch and it differ; an older script not asked for ever")
def _():
    def ask(told, **cfg):
        class C:
            pass
        ctx = C()
        ctx.cfg = dict(CFG, **cfg)
        v = {"on": True, "armed": True}
        if told is not None:
            v["dig_first"] = told
        out = []
        FW.watch_rule({"werewatch": v}, ctx, out, [])
        return [p.action for p in out]
    assert ask(True) == [] and ask(None) == [] and ask(None, weres_dig_first_on=False) == []
    assert ask(True, weres_dig_first_on=False) == [{"type": "weres_watch", "on": True, "dig_first": False}]
    assert ask(False)[0]["dig_first"] is True


if __name__ == "__main__":
    finish()
