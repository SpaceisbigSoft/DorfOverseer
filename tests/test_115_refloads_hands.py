"""(0.115 refloads) The refuge's loads: DF's job board never shows a job of ours, so a free hauler is given each; what became of
one that was in a hand, to the tick; and when none came, the players' way: the pile linked, barrels let in, for two weeks at most.

    python tests/test_115_refloads_hands.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import test_112_fill_refuge as TF  # noqa: E402
import test_114_refstore_watch as TS  # noqa: E402
from defence_world import back  # noqa: E402
from harness import finish, test  # noqa: E402

DAY = 1200

# the fill's fort with DF's own rule: a job with no building is taken by nobody unless it is given
CREW = r"""
local W = ...
local env = W.A
local T = env.df
T.specific_ref_type, T.burrow = {JOB = 5}, {find = function(id) return W.burrows[id] end}
T.item = {find = function(id) return W.items[id] end}
W.burrows = {}
env.dfhack.df2utf = function(s) return s end
env.dfhack.items.getSpecificRef = function(it) for _, j in ipairs(W.jobs) do if j.items[1].item == it then return {data = {job = j}} end end end
env.dfhack.units = {isAdult = function(u) return not u.child end, isJobAvailable = function(u) return u.job == nil end}
env.dfhack.burrows = {isAssignedTile = function(b, p) return b.z[p.z] == true end}
env.dfhack.job.addWorker = function(j, u) if u.job then return false end u.job, j.worker = j, u; return true end
local link, n = env.dfhack.job.linkIntoWorld, 100
env.dfhack.job.linkIntoWorld = function(j) n = n + 1; j.id = n; link(j) end
local was = env.reqscript
env.reqscript = function(m)
    local t = was(m)
    if m == 'ai-util' then t.name_of = function(u) return u.name end end
    if m == 'ai-pile-links' then
        t.link_piles = function(a, b) W.links = (W.links or 0) + 1; return true end
        t.unlink_pile = function() local k = W.links or 0; W.links = 0; return k end
    end
    return t
end
for i, u in ipairs(W.folk) do
    u.name, u.mood, u.military, u.status, u.burrows = 'U' .. u.id, -1, {squad_id = -1}, {labors = {[13] = true}}, {}
    u.counters, u.counters2 = {unconscious = 0}, {thirst_timer = 0, hunger_timer = 0, sleepiness_timer = 0}
end
function W.rows() local o = {} for _, j in ipairs(W.jobs) do table.insert(o, {id = j.id, it = j.items[1].item.id}) end return o end
"""


def crew(**kw):
    f = TF.Fort(**kw)
    # (ai-util is read once by the script: its name_of must be there before)
    f.lua.execute(CREW, f.W)
    f.lua.execute(r"""local W = ...
        for i = 1, 60 do local n, v = debug.getupvalue(W.A.hand_out, i); if n == 'U' then v.name_of = function(u) return u.name end end end""", f.W)
    return f


def given(f):
    got = back(f.W.A.hand_out(f.W.rows()))
    return got if isinstance(got, dict) else {}


def hall():
    """The watch's hall, with hands to give and DF's flags and cancellations to read."""
    h = TS.Hall()
    h.W.asked = 0
    ex = h.W.M.load(r"""local W = ...
        local env = W.M
        env.df.announcement_type = {CANCEL_JOB = 9}
        env.df.global.world.status = {reports = setmetatable({}, {__len = function() return W.said and 1 or 0 end, __index = function(_, i) return i == 0 and W.said or nil end})}
        env.dfhack.job.getWorker = function(j) return j.worker end
        env.GAME.hands = function(rows)
            local out = {}
            for _, r in ipairs(rows) do
                local it = W.items[r.it]
                W.asked = W.asked + 1
                it.job.worker = {name = 'Urist McHauler', id = 70}
                it.job.flags = {do_now = true, working = false}
                out[r.id] = {id = 70, name = 'Urist McHauler'}
            end
            return out
        end
        env.GAME.tired = function(id) W.tired = id end""", "t", "t", h.W.M)
    ex(h.W)
    return h


@test("a load of the refuge's is given to the nearest free hauler, two a look; one who holds it is left alone")
def _():
    f = crew()
    assert f.fill()["made"] == 8
    f.W.folk[7].pos.x = 9                                   # (the first load, a barrel at x1: all stand at x1 but him)
    a = given(f)
    assert len(a) == 2 and all(f.W.jobs[i].worker for i in (1, 2)) and not f.W.jobs[3].worker, a
    assert f.W.jobs[1].worker.name != "U6"
    b = given(f)
    assert len(b) == 2 and len({r["id"] for r in [*a.values(), *b.values()]}) == 4, (a, b)
    assert f.fill()["taken"] == 4


@test("never a child, a soldier, one who hauls no food, is hurt, parched, at work, cut off, or kept to a burrow without the refuge")
def _():
    f = crew(folk=9)
    f.fill()
    f.lua.execute("""local W = ...
        local F = W.folk
        F[1].child = true; F[2].military.squad_id = 4; F[3].status.labors[13] = false; F[4].health = {flags = {needs_healthcare = true}}
        F[5].counters2.thirst_timer = 30000; F[6].job = {}; F[7].burrows = {1}; F[8].mood = 3; F[9].counters.unconscious = 2
        W.burrows[1] = {z = {[100] = true}}""", f.W)
    assert given(f) == {}
    f.lua.execute("local W = ...; W.burrows[1].z[90] = true", f.W)
    assert [r["name"] for r in given(f).values()] == ["U6"]
    f = crew()
    f.fill()
    f.W.cut = True
    assert given(f) == {}


@test("one whose load came to nothing is not asked again for a day")
def _():
    f = crew(folk=1)
    f.fill(drink=0)
    f.W.A.tired(0)
    assert given(f) == {}
    f.W.tick += DAY
    assert len(given(f)) == 1


@test("twelve ordered and none come: the pile is linked and lets barrels in; full, or two weeks on, the links are off and loads ordered anew")
def _():
    def dropped():
        f = crew()
        f.W.drop = True
        for _ in range(3):
            f.fill(meals=0)
            f.W.haul(99)
            f.W.tick += DAY
        r = f.fill(meals=0)
        return f, r
    f, r = dropped()
    assert "none came: the game dropped them" in r["why"] and "linked to 1 of the fort's piles" in r["why"] and r["made"] == 0, r
    assert f.W.links == 1 and f.d.storage.max_barrels == 8
    f.W["items"][1].inside, f.W["items"][1].pos = None, f.lua.table_from({"x": 1, "y": 9, "z": 90})      # (a load by DF's own hand)
    f.W.tick += DAY
    f.fill(meals=0)
    assert f.W.links == 1, "it moves: kept"
    f.W.tick += 14 * DAY
    f.W.drop = False
    r = f.fill(meals=0)
    assert f.W.links == 0 and f.d.storage.max_barrels == 0 and r["made"] > 0, r
    f, r = dropped()
    f.fill(drink=0, meals=0)
    assert f.W.links == 0 and f.d.storage.max_barrels == 0


@test("a pile given up by 0.114, when nobody was ever given a load, is ordered for at once: not linked, not left for two weeks")
def _():
    f = crew()
    f.w.fill = f.lua.table_from({"drink": f.lua.table_from({"ordered": 12, "had": 0, "gave": 900})})
    r = f.fill(meals=0)
    assert r["made"] == 4 and not f.W.links, r


@test("a cell's one tile is never linked, and no hauler is sent into a cell or into an alarm")
def _():
    f = crew()
    f.W.drop = True
    rows = f.lua.table_from([f.lua.table_from({"n": "drink", "kind": "DRINK", "b": f.d, "want": 80, "bare": True})])
    for _ in range(5):
        f.W.A.fill(f.w, rows, False, "cells")
        f.W.haul(99)
        f.W.tick += DAY
    assert not f.W.links and f.d.storage.max_barrels == 0
    for name, alarm, n in (("AI refuge drink", 0, 1), ("AI refuge drink", 1, 0), ("AI cell drink", 0, 0)):
        h = hall()
        h.d.name = name
        h.W.alarm = alarm
        h.load()
        h.W.run(100)
        assert h.W.asked == n, (name, alarm, h.W.asked)


@test("which way a load came by: given by the AI, or taken off DF's own board; how long it took")
def _():
    h = hall()
    b, _d = h.load()
    b.job.flags = h.W.M.load("return {}")()
    b.job.posting_index = -1
    h.W.run(60)
    assert h.W.asked == 1 and h.total()["given"] == 1 and h.row()["in_hand"] == 1
    h.W.run(100)
    h.W.put(b, 9, 90)
    h.W.run(50)
    t, r = h.total(), h.row()
    assert t["arrived"] == 1 and "taken" not in t and "posted" not in t and r["last_came"]["way"] == "given" and 95 <= r["last_came"]["ticks"] <= 170, r
    assert "fates" not in r
    h = hall()
    b, _d = h.load()
    b.job.flags, b.job.posting_index = h.W.M.load("return {}")(), 4
    b.job.worker = h.W.M.load("return {name = 'Kol', id = 3}")()
    h.W.run(60)
    h.W.put(b, 9, 90)
    h.W.run(50)
    t = h.total()
    assert t["taken"] == 1 and t["posted"] == 1 and "given" not in t and h.row()["last_came"]["way"] == "taken" and h.W.asked == 0, t


@test("a load lost from the hand: the tick, the last holder, the job's flags the tick before, where it lay, DF's own word; and in the log")
def _():
    h = hall()
    b, _d = h.load()
    b.job.flags = h.W.M.load("return {}")()
    h.W.run(80)
    b.job.flags.fetching = True
    h.W.run(33)
    end = h.W.tick
    h.W.said = h.W.M.load("local t = ... return {year = 0, time = t, type = 9, text = 'Urist McHauler cancels Store Item in Stockpile: Item inaccessible.'}")(end)
    h.W.free(b)
    h.W.run(60)
    r = h.row()
    f = r["fates"][0]
    assert f["tick"] == end + 1 and f["by"] == "Urist McHauler" and f["way"] == "given" and "fetching" in f["flags"] and "working" not in f["flags"], f
    assert f["why"] == "dropped" and "Item inaccessible" in f["said"] and (f["x"], f["z"]) == (4, 100) and h.W.tired == 70, f
    import planner_store_watch as SW
    day = f["tick"] // DAY
    words = SW.day_words({**r, "last": {"day": day, "start": 60, "asked": 1, "given": 1, "lost": {"dropped": 1}}, "today": {"day": day + 1, "start": 60}})
    assert "1 given to a hauler by the AI, 0 taken off DF's own job board" in words and "Item inaccessible" in words and "fetching" in words, words
    words = SW.day_words({**r, "fates": None, "last": {"day": day, "start": 60, "asked": 6, "lost": {"nobody took it": 6}}, "today": {"start": 60}})
    assert "none of them ever stood on DF's job board" in words, words


@test("he is off it and the job stands: another is given it")
def _():
    h = hall()
    b, _d = h.load()
    b.job.flags = h.W.M.load("return {}")()
    h.W.run(60)
    b.job.worker = None
    h.W.run(60)
    assert h.W.asked == 2 and h.W.tired == 70 and h.total()["given"] == 2


@test("link_piles writes both sides; the refuge's links are no warning of bound barrels")
def _():
    import test_113_barrels_links as TB
    lua = TB.links_world()
    assert lua.execute("""local a, b = food(1, 1, 9), food(2, 10, 9)
        assert(ENV.link_piles(a, b) and not ENV.link_piles(a, b))
        assert(a.links.give_to_pile[0] == b and b.links.take_from_pile[0] == a and ENV.bound().n == 1)
        b.name = 'AI refuge drink'
        return ENV.bound().n""") == 0


@test("feed(): links the fill made itself stay while it waits for them")
def _():
    from defence_world import World
    w = World()
    w.build("refuge", n=14)
    w.W.stock.DRINK = 0
    w.lua.eval("""function(W) W.off = 0
        W.WK.GAME.unlink = function() W.off = W.off + 1 return 0 end
        W.WK.GAME.fill = function(w) w.fill = {drink = {linked = 5}}; return {made = 0, heading = 0, taken = 0, why = 'x'} end end""")(w.W)
    w.step("refuge", n=14)
    n = w.W.off
    w.step("refuge", n=14)
    assert n == 2 and w.W.off == 3, (n, w.W.off)


if __name__ == "__main__":
    finish()
