"""(0.116 refuge) The refuge's links and loads are put away while the alarm is up and put back a day after it; a full pile says what
stands on it; what guards the fort is asked for at the second look, not after half a day of waiting.

    python tests/test_116_refuge_alarm.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import test_112_fill_refuge as TF  # noqa: E402
import test_113_barrels_links as TB  # noqa: E402
import test_114_refstore_watch as TS  # noqa: E402
import test_115_latebuild_hours as TH  # noqa: E402
import test_115_refloads_hands as TR  # noqa: E402
from defence_world import back  # noqa: E402
from harness import finish, test  # noqa: E402

DAY = 1200
FILE = ROOT / "lua" / "ai-refuge-alarm.lua"

# the real links (ai-pile-links) of a refuge pile fed by two of the fort's, under the real books of the alarm
WORLD = r"""
local src = ...
AL, NOW, SITE, ON, JOBS, GONE = false, 1000, {}, true, {}, {}
local function copy(x) if type(x) ~= 'table' then return x end local o = {} for k, v in pairs(x) do o[k] = copy(v) end return o end
A1, A2, R = food(1, 1, 9), food(2, 10, 9), food(3, 20, 9)
R.name = 'AI refuge drink'
ENV.link_piles(A1, R) ENV.link_piles(A2, R)
local U = {abs_tick = function() return NOW end, site_get = function(k, d) return copy(SITE[k]) or d end, site_put = function(k, v) SITE[k] = copy(v) return true end}
RA = setmetatable({reqscript = function(n) return n == 'ai-util' and U or n == 'ai-pile-links' and ENV or error('no ' .. n) end}, {__index = _G})
RA._G = RA
assert(load(src, 'refuge-alarm', 't', RA))()
RA.GAME.alarm = function() if AL == nil then error('unread') end return AL end
RA.GAME.on = function() return ON end
RA.GAME.pile = function(id) for _, p in ipairs({A1, A2, R}) do if p.id == id and not GONE[id] then return p end end end
RA.GAME.loads = function() return {table.unpack(JOBS)} end
RA.GAME.cancel = function(j) for i, x in ipairs(JOBS) do if x == j then table.remove(JOBS, i) end end return true end
function look(n) for _ = 1, n do NOW = NOW + 50 RA.step(NOW, {{id = 3, name = R.name, b = R}}) end end
function ties() return #R.links.take_from_pile, #A1.links.give_to_pile + #A2.links.give_to_pile, R.storage.max_barrels end
"""


def world():
    lua = TB.links_world()
    lua.execute(WORLD, FILE.read_text(encoding="utf-8"))
    return lua, lua.globals()


@test("the alarm goes up: links off on both sides, no barrel asked for; down for a whole day: all as it was; a short calm brings nothing back")
def _():
    lua, g = world()
    lua.execute("look(3)")
    assert g.ties() == (2, 2, 9) and g.RA.may_link() is True and g.RA.report() is None
    lua.execute("AL = true look(1)")
    assert g.ties() == (0, 0, 0) and g.RA.may_link() is False, g.ties()
    assert back(g.RA.report())["last"] == {"tick": 1200, "links": 2, "loads": 0}
    for _ in range(4):                                       # (birds: the alarm down for half a day, and up again)
        lua.execute("AL = false look(12)")
        assert g.ties() == (0, 0, 0) and g.RA.may_link() is False
        lua.execute("AL = true look(2)")
    assert back(g.RA.report())["down"] == 2
    lua.execute("AL = false look(24)")
    assert g.ties() == (0, 0, 0)
    lua.execute("look(2)")
    assert g.ties() == (2, 2, 9) and g.RA.may_link() is True and back(g.RA.report())["back"]["links"] == 2, g.ties()


@test("a load nobody has in his hands is cancelled once, and told to the fill once; an alarm that can't be read changes nothing")
def _():
    lua, g = world()
    lua.execute("JOBS = {{id = 1}, {id = 2}} AL = nil look(5)")
    assert g.ties() == (2, 2, 9) and len(g.JOBS) == 2 and g.RA.may_link() is False
    lua.execute("AL = true look(1)")
    assert len(g.JOBS) == 0 and g.RA.called_off(g.R) == 2 and g.RA.called_off(g.R) == 0
    lua.execute("JOBS = {{id = 3}} look(9)")
    assert len(g.JOBS) == 1, "not hunted down at every look"


@test("kept over a load of the save; a pile gone, the refuge switched off, or links given up meanwhile are not brought back")
def _():
    for change, want in (("", (2, 2, 9)), ("GONE[1] = true", (1, 1, 9)), ("ON = false", (0, 0, 0)), ("RA.forget(R)", (0, 0, 0))):
        lua, g = world()
        lua.execute("AL = true look(2) RA.unload() look(2) AL = false look(2) RA.unload() " + change + " look(30)")
        assert g.ties() == want and not back(g.RA.report()).get("error"), (change, g.ties(), back(g.RA.report()))


@test("DF's own jobs: only the hauls to this pile that nobody holds")
def _():
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    n = lua.execute("""local src = ...
        local function job(id, kind, x, held) return {id = id, job_type = kind, pos = {x = x, y = 5, z = 90}, items = {{item = {held = held}}}} end
        local list
        for _, j in ipairs({job(1, 1, 3), job(2, 1, 4, {}), job(3, 2, 3), job(4, 1, 99)}) do list = {item = j, next = list} end
        local e = setmetatable({df = {job_type = {'StoreItemInStockpile', 'Drink'}, global = {world = {jobs = {list = {next = list}}}}},
                                dfhack = {items = {getHolderUnit = function(it) return it.held end}}}, {__index = _G})
        assert(load(src, 'x', 't', e))()
        local l = e.GAME.loads({x1 = 1, x2 = 8, y1 = 5, y2 = 5, z = 90})
        return #l * 10 + l[1].id""", FILE.read_text(encoding="utf-8"))
    assert n == 11, n


def with_alarm(f):
    """The fill's fort with the alarm's books beside it."""
    f.lua.execute(r"""local W = ...
        W.up, W.may, W.off = false, true, 0
        local was = W.A.reqscript
        W.A.reqscript = function(n)
            if n == 'ai-refuge-alarm' then return {alarm = function() return W.up end, may_link = function() return W.may end, forget = function() W.forgot = true end,
                called_off = function() local k = W.off; W.off = 0; return k end} end
            return was(n)
        end""", f.W)
    return f


@test("the fill under the alarm orders nothing, links nothing, counts nothing as lost; loads the alarm cancelled are no loads in vain")
def _():
    f = with_alarm(TR.crew())
    f.W.up, f.W.may = True, False
    r = f.fill()
    assert r["made"] == 0 and "the alarm is up" in r["why"] and not f.W.links, r
    f.W.up = False
    f.W.drop = True
    for _ in range(3):
        f.fill(meals=0)
        f.W.haul(99)
        f.W.tick += DAY
    f.W.up = True
    f.fill(meals=0)
    assert not f.W.links and not f.w.fill.drink.gave
    f.W.up, f.W.off = False, 4
    f.fill(meals=0)
    assert not f.W.links and not f.w.fill.drink.gave, "four of the twelve were the alarm's doing"
    f.W.haul(99)
    f.W.tick += DAY
    f.fill(meals=0)                                         # (twelve in vain now, but the alarm was up within the day)
    assert f.w.fill.drink.gave and not f.W.links
    f.W.may = True
    f.fill(meals=0)
    assert f.W.links == 1


@test("the store watch asks for it before it reads the loads, each look; and keeps an error of it to itself")
def _():
    h = TS.Hall()
    h.W.M.load(r"""local W = ...
        W.n = 0
        W.M.GAME.alarm_step = function(t, list) W.n, W.piles = W.n + 1, #list; error('x') end""", "t", "t", h.W.M)(h.W)
    h.W.run(500)
    assert h.W.n >= 9 and h.W.piles == 1 and h.total()["start"] == 60


@test("a pile with no free tile says what stands on it: barrels, the emptiest, empty ones, a boulder")
def _():
    f = TF.Fort()
    for x in range(1, 9):
        b = f.W.item("BARREL", 1, x, 9, 90)
        if x < 6:
            f.W.item("DRINK", 3 + x, x, 9, 90, b)
    f.W["items"][len(f.W["items"])].kind = "PLANT"
    why = f.fill(meals=0)["why"]
    assert "5 with drink (the least 4), 2 empty barrel(s), 1 other" in why, why


@test("a trap whose last part came is asked for at the second look (a quarter of a day), not at the third")
def _():
    lua, W = TH.sim()
    lua.globals().W = W
    lua.execute("b, j = W.piece(1411, 'WeaponTrap', {planned = true}); W.pass(3); b.planned = false; j.flags.suspend = false; W.pass(1)")
    assert len(W.wants) == 0, "one look is no wait"
    lua.execute("W.pass(1)")
    assert len(W.wants) == 1 and W.wants[1]["class"] == "guard"


@test("the log says once what an alarm put away, and nothing when there was nothing")
def _():
    from types import SimpleNamespace as NS
    import planner_store_watch as SW
    ctx = NS(memory=NS(ext={}))
    s = {"defence": {"stores": {"rows": [], "alarm": {"up": True, "last": {"tick": 5, "links": 4, "loads": 3}}}}}
    notes = []
    for _ in range(2):
        SW.stores_rule(s, ctx, [], notes)
    assert len(notes) == 1 and "4 link(s)" in notes[0] and "3 load(s)" in notes[0], notes
    s["defence"]["stores"]["alarm"]["last"] = {"tick": 9, "links": 0, "loads": 0}
    SW.stores_rule(s, ctx, [], notes)
    SW.stores_rule({}, ctx, [], notes)
    assert len(notes) == 1


if __name__ == "__main__":
    finish()
