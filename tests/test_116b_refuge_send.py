"""(0.116b refuge) Game 7: 32 loads given to haulers, two came: the job named the thing and the dwarf, and nothing told
him to fetch it (inferred). He is sent now (two ways, the one that brings loads kept); where he went is told; the meals no longer rest two weeks.

    python tests/test_116b_refuge_send.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import test_112_fill_refuge as TF  # noqa: E402
import test_115_refloads_hands as TR  # noqa: E402
import test_116_refuge_alarm as TA  # noqa: E402
from defence_world import back  # noqa: E402
from harness import finish, test  # noqa: E402

DAY = 1200


def crew(**kw):
    """The fill's fort, with DFHack's setPathGoal and DF's 0-based list of a job's things."""
    f = TR.crew(**kw)
    f.lua.execute(r"""local W = ...
        W.A.df.unit_path_goal = {GrabJobResources = 57, SeekItemForStorage = 88}
        W.A.dfhack.units.setPathGoal = function(u, p, g) u.goal, u.dest = g, p end
        function W.zero() for _, j in ipairs(W.jobs) do j.flags = j.flags or {}; j.items[1].flags = {}; j.items[0] = j.items[1] end end""", f.W)
    return f


def give(f, ways=None):
    f.W.zero()
    got = back(f.W.A.hand_out(f.W.rows(), f.lua.table_from({k: f.lua.table_from(v) for k, v in (ways or {}).items()})))
    return got if isinstance(got, dict) else {}


@test("a hauler given a load is sent to the thing: his way, the job's `fetching` and the thing's `is_fetching`; the next one the other way")
def _():
    f = crew()
    f.fill(meals=0)
    got = sorted(give(f).values(), key=lambda r: r["way"])
    assert [r["way"] for r in got] == ["fetch", "store"], got
    seen = {}
    for j in f.W.jobs.values():
        if j.worker:
            it = j["items"][1].item
            u = j.worker
            assert u.dest and (u.dest.x, u.dest.z) == (it.pos.x, it.pos.z), "to where the thing lies, not to the pile"
            seen[u.goal] = (bool(j.flags.fetching), bool(j["items"][1].flags.is_fetching))
    assert seen == {57: (True, True), 88: (False, False)}, seen


@test("the way that brings loads is kept; one that stops bringing them is left again")
def _():
    f = crew()
    f.fill(meals=0)
    assert [r["way"] for r in give(f, {"fetch": {"n": 6, "came": 0}, "store": {"n": 6, "came": 5}}).values()] == ["store", "store"]
    f = crew()
    f.fill(meals=0)
    assert [r["way"] for r in give(f, {"fetch": {"n": 40, "came": 2}, "store": {"n": 6, "came": 0}}).values()] == ["store", "store"]


@test("a DFHack without the call: the load is given as before, and told apart")
def _():
    f = crew()
    f.fill(meals=0)
    f.W.A.dfhack.units.setPathGoal = None
    assert {r["way"] for r in give(f).values()} == {"bare"}


@test("the watch counts what each way brought, and tells where the hauler of a lost load went")
def _():
    def hall():
        h = TR.hall()
        h.W.M.load(r"""local W = ...
            local was = W.M.GAME.hands
            W.M.df.unit_path_goal = {[88] = 'SeekItemForStorage'}
            W.M.GAME.hands = function(rows, ways)
                W.ways = ways
                local out = was(rows)
                for id, r in pairs(out) do r.way = 'store' end
                for _, r in ipairs(rows) do local w = W.items[r.it].job.worker; w.pos, w.path = {x = 14, y = 5, z = 100}, {goal = 88} end
                return out
            end""", "t", "t", h.W.M)(h.W)
        return h
    h = hall()
    b, _d = h.load()
    h.W.run(120)
    h.W.put(b, 9, 90)
    h.W.run(50)
    rep = back(h.W.M.report())
    assert rep["ways"] == {"store": {"n": 1, "came": 1}} and rep["rows"][0]["last_came"]["how"] == "store", rep
    h = hall()
    b, _d = h.load()
    h.W.run(80)
    b.job.worker.pos.x, b.job.worker.pos.z = 9, 90            # (at his place in the pile, empty-handed; the barrel lies at x4 z100)
    h.W.run(20)
    h.W.free(b)
    h.W.run(60)
    rep = back(h.W.M.report())
    fate = rep["rows"][0]["fates"][0]
    assert (fate["how"], fate["near"], fate["off"], fate["goal"]) == ("store", 10, 0, "SeekItemForStorage") and rep["ways"]["store"]["came"] == 0, rep
    import planner_store_watch as SW
    day = fate["tick"] // DAY
    row = {**rep["rows"][0], "last": {"day": day, "start": 60, "asked": 1, "given": 1, "lost": {"dropped": 1}}, "today": {"day": day + 1, "start": 60}}
    assert "sent by 'store', came within 10 of it, ended 0 from its place in the pile (going: SeekItemForStorage)" in SW.day_words(row), SW.day_words(row)

    class Ctx:
        class memory:
            ext = {}
    notes = []
    SW.stores_rule({"defence": {"stores": {"rows": [row], "ways": rep["ways"]}}}, Ctx, [], notes)
    assert any("'store' 0 of 1 came" in n for n in notes), notes


@test("DF hauls the thing by a job of its own instead: that is no load of our hauler's")
def _():
    h = TR.hall()
    b, _d = h.load()
    h.W.run(60)
    h.W.job(b, "StoreItemInStockpile", "Kol", 9, 90)
    h.W.run(50)
    h.W.put(b, 9, 90)
    h.W.run(50)
    t, r = h.total(), h.row()
    assert t["anew"] == 1 and t["arrived"] == 1 and r["last_came"]["by"] == "Kol" and r["last_came"]["way"] == "taken", (t, r["last_came"])


@test("twelve in vain where a link would leave the fort short: loads again after a day, not after two weeks; the count stays true")
def _():
    f = crew()
    f.lua.execute("local W = ...; W.A.FILL.leaves = function() return false end", f.W)
    f.W.drop = True
    for _ in range(3):
        f.fill(meals=0)
        f.W.haul(99)
        f.W.tick += DAY
    r = f.fill(meals=0)
    assert r["made"] == 0 and "12 loads were ordered and none came" in r["why"] and "linked" not in r["why"], r
    f.W.tick += DAY // 2
    assert f.fill(meals=0)["made"] == 0
    f.W.tick += DAY // 2
    f.W.drop = False
    assert f.fill(meals=0)["made"] > 0


@test("linked, and it moves: the words keep the number of loads that came to nothing, not 0")
def _():
    f = crew()
    f.W.drop = True
    for _ in range(3):
        f.fill(meals=0)
        f.W.haul(99)
        f.W.tick += DAY
    f.fill(meals=0)
    f.W["items"][1].inside, f.W["items"][1].pos = None, f.lua.table_from({"x": 1, "y": 9, "z": 90})
    f.W.tick += DAY
    r = f.fill(meals=0)
    assert "12 loads were ordered" in r["why"] and "linked to" in r["why"], r


@test("links an alarm took off and nobody could put back: the pile is given up as linked, its barrels right, loads ordered")
def _():
    f = TA.with_alarm(crew())
    f.lua.execute(r"""local W = ...
        local was = W.A.reqscript
        W.A.reqscript = function(n)
            local t = was(n)
            if n == 'ai-refuge-alarm' then t.bare = function() return (W.links or 0) == 0 end end
            return t
        end""", f.W)
    f.w.fill = f.lua.table_from({"drink": f.lua.table_from({"ordered": 12, "had": 0, "gave": f.W.tick, "linked": f.W.tick, "feeds": 4, "hands": True})})
    r = f.fill(meals=0)
    assert r["made"] > 0 and "linked" not in r["why"], r


@test("a danger between the refuge and a few stragglers: kept for the many who are in; let go when those outside are as many, or the count is unread")
def _():
    import test_110_defence_brain as TD
    way = {"current": {"refuge": True, "levels": [90]}, "dangers": [{"id": 9, "inside": True, "x": 36, "y": 50, "z": 100}],
           "current_walk": {"z": 90, "civ_exposed": 4}}
    for inside, kept in ((37, True), (5, True), (4, False), (2, False), (None, False)):
        ok, out, notes = TD.pick(TD.refuge(inside=inside), way)
        assert ok is kept and not out and notes, (inside, ok, notes)
    assert TD.pick(TD.refuge(inside=37, meals=0), way)[0] is False, "nothing to eat: let go all the same"


if __name__ == "__main__":
    finish()
