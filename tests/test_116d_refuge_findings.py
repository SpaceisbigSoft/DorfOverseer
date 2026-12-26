"""(0.116d refuge) What the reviewers' second reading found of the refuge: let go with as many in as out and nowhere better to go; loads
DF sent while the links could not be written down; no link and no load for two weeks; a way to send a hauler that can't be set; the
verdict of a scene read after its beast was gone; and a vampire's wall taken down for a guest.

    python tests/test_116d_refuge_findings.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import test_110_defence_brain as TD  # noqa: E402
import test_115_vampwall_cells as V  # noqa: E402
import test_116_refuge_alarm as TA  # noqa: E402
import test_116b_hatch_scenes as TH  # noqa: E402
import test_116b_refuge_send as TS  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402

DAY = 1200


@test("six in, six on their way past a minotaur: kept, unless another level holds all and is reached by all; one in and six out: let go")
def _():
    good = {"z": 95, "civ_reached": 50, "d_threat": 90, "civ_p90": 20, "civ_exposed": 0, "tiles": 900, "drink": 900, "wells": 2, "food": 900}

    def ask(inside, *cands):
        plan = {"current": {"refuge": True, "levels": [90]}, "dangers": [{"id": 9, "inside": True, "x": 36, "y": 50, "z": 100}],
                "current_walk": {"z": 90, "civ_exposed": 6}, "candidates": [{**good, "z": 90}, *cands]}
        ok, out, notes = TD.pick(TD.refuge(inside=inside), plan)
        assert not out and notes
        return ok
    assert ask(6) is True, "the refuge's own level is no other place"
    assert ask(6, good) is False
    for worse in ({"civ_exposed": 3}, {"drink": 0, "wells": 0}, {"food": 0}, {"d_threat": 10}):
        assert ask(6, {**good, **worse}) is True, worse
    assert ask(1) is False and ask(0) is False and ask(7, good) is True


@test("the links could not be written down at first: loads DF sent for them meanwhile are cancelled when they come off, and at each look till then")
def _():
    lua, g = TA.world()
    lua.execute("""FAIL = true
        local u = RA.reqscript('ai-util')
        local put = u.site_put
        u.site_put = function(k, v, keep) if FAIL then return false, 'no' end return put(k, v) end
        JOBS = {{id = 1}} AL = true look(1) JOBS = {{id = 2}} look(1)""")
    assert g.ties() == (2, 2, 9) and len(g.JOBS) == 0, len(g.JOBS)
    lua.execute("JOBS = {{id = 3}} FAIL = false look(1)")
    assert g.ties() == (0, 0, 0) and len(g.JOBS) == 0


@test("a meal on its way into a barrel of the refuge's pile is a load too")
def _():
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    n = lua.execute("""local src = ...
        local function job(kind, x, held) return {job_type = kind, pos = {x = x, y = 5, z = 90}, items = {{item = {held = held}}}} end
        local list
        for _, j in ipairs({job(1, 3), job(2, 4), job(2, 5, {}), job(2, 99), job(3, 3)}) do list = {item = j, next = list} end
        local e = setmetatable({df = {job_type = {'StoreItemInStockpile', 'StoreItemInBarrel', 'Drink'}, global = {world = {jobs = {list = {next = list}}}}},
                                dfhack = {items = {getHolderUnit = function(it) return it.held end}}}, {__index = _G})
        assert(load(src, 'x', 't', e))()
        return #e.GAME.loads({x1 = 1, x2 = 8, y1 = 5, y2 = 5, z = 90})""", TA.FILE.read_text(encoding="utf-8"))
    assert n == 2, n


@test("twelve in vain and no pile to link: loads again after a day, not after two weeks")
def _():
    f = TS.crew()
    f.lua.execute("local W = ...; W.A.FILL.open = function() return 0 end", f.W)
    f.W.drop = True
    for _i in range(3):
        f.fill(meals=0)
        f.W.haul(99)
        f.W.tick += DAY
    assert f.fill(meals=0)["made"] == 0
    f.W.tick += DAY
    assert f.fill(meals=0)["made"] > 0


@test("the way chosen can't be set on this load: he is sent the other way, and that one is counted")
def _():
    f = TS.crew()
    f.fill(meals=0)
    f.lua.execute(r"""local W = ...
        local set = W.A.dfhack.units.setPathGoal
        W.A.dfhack.units.setPathGoal = function(u, p, g) if g == 57 then error('no such goal') end return set(u, p, g) end""", f.W)
    assert [r["way"] for r in TS.give(f).values()] == ["store", "store"]


@test("the verdict: how many are in is no word on the refuge when it can't be read")
def _():
    s = {"kind": "refuge", "sent_at": 100, "inside_at": 1900, "gone_at": 6700, "taken_off": True, "inside": 1, "hiders": 45, "hid": 38,
         "waited": 2400, "near_ticks": 0, "in_most": 41, "in_most_of": 46, "in_most_at": 2500, "inside_gone": 1, "hiders_gone": 45}
    assert TH.judged(s, 6800)[0] == "fail"
    assert TH.judged({**s, "inside_gone": None}, 6800)[0] == "void"


@test("(lua) the beast gone, they come out: the scene's count of who was in stays what it was while it was about")
def _():
    need_lua()
    s, _r, beast = TH.borrow("test_113_refscene_refuge")["staged"]()
    s.X.works[1].inside, s.X.works[1].hiders = 7, 8
    s.W.run(200)
    t = s.told()["scene"]
    assert t["inside"] == 7 and "gone_at" not in t, t
    for _i in range(400):
        s.W.run(100)
        if "gone_at" in s.told()["scene"]:
            break
    assert "gone_at" in s.told()["scene"]
    s.X.works[1].inside = 0
    s.W.run(200)
    assert s.told()["scene"]["inside"] == 7, s.told()["scene"]


@test("(lua) a guest in the vampire's cell who can't be moved: the wall stays, he is out once he can be; in an empty cell the wall comes down as before")
def _():
    for kept in (True, False):
        g, him = V.world(cell=False)
        g.run(68000)
        if kept:
            key = g.E.L.wall_in(him)
            assert isinstance(key, str) and g.held(9), (key, g.log())
        else:
            key = next(iter(g.state().vaults.keys()))
        v, was = g.state().vaults[key], g.G.removals or 0
        g.x("""local all = F.GAME.citizens          -- (a guest is none of the fort's)
            F.GAME.citizens = function() local o = {} for _, u in ipairs(all()) do if not u.guest then table.insert(o, u) end end return o end""")
        g.x("G.refuse = function(u) return u.name == 'Cat' end G.unit(30, 'Cat', 30, {guest = true}).pos = {x = a, y = b, z = c}", v.x, v.y, v.z)
        g.run(69000)
        if kept:
            assert g.held(9) and (g.G.removals or 0) == was and g.state().vaults[key].phase == "ready", g.log()
            g.x("G.refuse = nil")
            g.run(69600)
            cat = g.G.cit[30]
            assert g.held(9) and (cat.pos.x, cat.pos.y) != (v.x, v.y), g.log()
        else:
            assert (g.G.removals or 0) > was, g.log()


if __name__ == "__main__":
    finish()
