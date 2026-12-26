"""(0.109.2) What the audits left open: the cistern's relink and back-off (the
bridge's side: test_fix148_cistern), the siege workshop's entrance, the refusals
kept under an opening's old tile, a killer's cell pile that is fed, and the numbers
that stood outside PLANNER_CONFIG.

    python3 tests/test_1092_water.py
"""

from __future__ import annotations

import ast
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import test, finish, need_lua  # noqa: E402
from lua_modules_util import module_src  # noqa: E402

from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_core import Proposal, note_refusal, refusal_key  # noqa: E402
from planner_core_refusals import _refused_wait  # noqa: E402
import planner_wells as PW  # noqa: E402
import planner_gate_fails as GF  # noqa: E402
from planner_siege_spot import shop_entrance  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None

CFG = dict(PLANNER_CONFIG)
DAY = 1200
NOW = 300 * 403200 + 100 * DAY
SHUT = {"type": "cistern_step", "shut": True}
RELINK = {"type": "cistern_step", "relink": True}


def crule(cfg=CFG, **st):
    cs = dict({"stage": "done", "v": 2, "depth": 4, "gate": "shut", "source": "lake"}, **st)
    s = {"date": {"year": NOW // 403200, "tick": NOW % 403200}, "water": {"cistern_status": cs}, "orders": []}
    props, notes = [], []
    PW._cistern_rule(s, Memory(), cfg, props, notes, {})
    return props, notes


# --- 1. the cistern -------------------------------------------------------------------------

@test("cistern: a lost lever is placed, then linked; waited on while built or linked; its mechanisms ordered; off: noted only")
def _():
    p, _ = crule(lever_linked=False, mechanisms_free=0)
    assert [x.action for x in p if x.rule == "cistern"] == [RELINK] and "place its lever" in p[0].reason, p
    assert [(x.action["recipe"], x.action["amount"]) for x in p if x.rule == "cistern_parts"] == [("mechanisms", 3)], p
    p, _ = crule(lever_linked=False, lever="built", mechanisms_free=2)
    assert [x.action for x in p] == [RELINK] and "link its lever" in p[0].reason
    for st in ({"lever": "planned"}, {"lever": "built", "link_pending": True}):
        p, n = crule(lever_linked=False, mechanisms_free=2 if "link_pending" in st else 3, **st)
        assert p == [] and any("lever is being" in x for x in n), (st, p, n)
    assert crule(lever_linked=True)[0] == [] and crule()[0] == []          # linked; an older bridge
    p, n = crule(dict(CFG, cistern_relink_done_on=False), lever_linked=False, depth=1)
    assert p == [] and any("no lever" in x for x in n)


@test("cistern: a link lost again waits 7 days, 14, ... at most 84")
def _():
    for n, days, asked in ((1, 6, False), (1, 7, True), (2, 13, False), (2, 14, True), (9, 83, False), (9, 84, True)):
        p, notes = crule(lever_linked=False, lever="built", mechanisms_free=2, relinks=n, relink_days=days)
        assert bool(p) is asked, (n, days, p)
        assert asked or any("lost again" in x for x in notes)


@test("cistern: water over it with the floodgate open is shut at once, at every stage; with no lever linked the "
      "relink comes first and no shut is refused")
def _():
    for stage in ("filling", "well", "done"):
        p, _ = crule(stage=stage, gate="open", sealed_now=True, leak_now="x1 y2 elevation 3")
        assert p[0].action == SHUT and p[0].priority == 0 and p[0].rule == PW.CISTERN_SHUT_RULE, (stage, p)
    p, _ = crule(gate="open", sealed_now=False, lever_linked=False, lever="built", mechanisms_free=2)
    assert [x.action for x in p] == [RELINK] and p[0].priority == 3, p


@test("back-off: the cistern's same answer to wait waits 2, 4, 8 days (no more); its shut books no wait when the "
      "pull fails, and shares no record with the step")
def _():
    m, step = Memory(), Proposal("cistern", {"type": "cistern_step", "prefs": {}}, "next", 4)
    waits = []
    for _ in range(4):
        note_refusal(m, step, {"ok": False, "waiting": True, "error": "the river beside the plug is frozen"}, NOW)
        waits.append(_refused_wait(m, step, NOW))
    assert waits == [2, 4, 8, 8], waits
    for rule in ("cistern", PW.CISTERN_SHUT_RULE):
        shut = Proposal(rule, dict(SHUT), "shut it", 0)
        assert refusal_key(shut) != refusal_key(step) and _refused_wait(m, shut, NOW) is None
        note_refusal(m, shut, {"ok": False, "error": "lever pull failed"}, NOW)
        assert _refused_wait(m, shut, NOW) is None, rule
        note_refusal(m, shut, {"ok": False, "rejected": True, "error": "the floodgate is already shut"}, NOW)
        assert _refused_wait(m, shut, NOW) == 1, rule
    assert _refused_wait(m, Proposal("cistern", dict(RELINK), "relink", 4), NOW) is None


# --- 2. the siege workshop's entrance, the old keys -------------------------------------------

@test("siege shop: the night's entrances (C, 24 Dec): the great gate with its posts, not the lowest stair")
def _():
    row = lambda i, posts, x, y, z, **kw: dict({"id": i, "kind": "surface", "sealed": True, "posts": posts,  # noqa: E731
                                                "engines_near": 0, "x": x, "y": y, "z": z}, **kw)
    ents = [row(1, 0, 114, 178, 168), row(2, 0, 133, 169, 169), row(3, 3, 108, 149, 170)]
    assert shop_entrance(ents)["id"] == 3
    assert shop_entrance(ents[:2])["id"] == 1                                      # equals: the first
    ents[1]["engine_spot"] = {"x": 1, "y": 1, "z": 169}
    assert shop_entrance(ents)["id"] == 2                                          # where an engine can stand
    ents[0]["engines_near"] = 1
    assert shop_entrance(ents)["id"] == 1 and shop_entrance([]) is None            # where one stands
    src = (ROOT / "brain" / "planner_siege.py").read_text(encoding="utf-8")
    assert '"entrance_id": by["id"]' in src and "ents[0]" not in src


@test("gate refusals: one under the opening's old tile follows it, with its date and its doubled wait; two "
      "openings near, or water: left; a very old one dropped")
def _():
    m = Memory()
    m.gate_failures = {"133,126,165": "a stair up", "traps:133,126,165": "no floor", "40,50,160": "refused",
                       "70,70,160": "liquid 7/7", "cut:1,1,1": "old", "lever:5>6": "old too", "lever:7>8": "new"}
    m.gate_failure_ticks = {k: NOW - 5 * DAY for k in m.gate_failures}
    m.gate_failure_ticks["cut:1,1,1"] = m.gate_failure_ticks["lever:5>6"] = NOW - 700 * DAY
    m.repeat_book = {"retry_fails": {"133,126,165": {"n": 3, "at": NOW - 5 * DAY}}}
    s = {"entrances": {"entrances": [{"x": 133, "y": 127, "z": 165}, {"x": 39, "y": 50, "z": 160},
                                     {"x": 42, "y": 50, "z": 160}, {"x": 71, "y": 70, "z": 160}]}}
    assert GF.rekey(s, m, NOW) == 4
    assert set(m.gate_failures) == {"133,127,165", "traps:133,127,165", "40,50,160", "70,70,160", "lever:7>8"}
    assert set(m.gate_failure_ticks) == set(m.gate_failures)
    assert m.repeat_book["retry_fails"] == {"133,127,165": {"n": 3, "at": NOW - 5 * DAY}}
    assert GF.rekey(s, m, NOW) == 0
    m.gate_failures["133,126,165"], m.gate_failure_ticks["133,126,165"] = "older", NOW - 9 * DAY
    GF.rekey(s, m, NOW)
    assert m.gate_failures["133,127,165"] == "a stair up" and "133,126,165" not in m.gate_failures
    assert "rekey(s, memory, now)" in (ROOT / "brain" / "planner_gates.py").read_text(encoding="utf-8")


# --- 3. a killer's cell pile --------------------------------------------------------------------

def _const(name, var):
    tree = ast.parse((ROOT / "tests" / name).read_text(encoding="utf-8"))
    return next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) and n.targets[0].id == var)


LARDER = r"""
local env, W = ...
env.LARDER_SPLIT_ON = true
env.df.global.world.items = {other = {FOOD = {}}}
local function vec()                 -- a 0-based vector of pointers, as DFHack's
    local d = {}
    return setmetatable({}, {__len = function() return #d end,
        __index = function(_, i)
            if i == 'insert' then return function(_, at, v) table.insert(d, at + 1, v) end end
            if i == 'erase' then return function(_, at) table.remove(d, at + 1) end end
            return d[i + 1]
        end})
end
function W.link(b) b.links = {take_from_pile = vec(), give_to_pile = vec()} return b end
function W.store(id, x, kind, own)
    local b = W.link({id = id, x1 = x, y1 = 50, x2 = x, y2 = 50, z = 100, name = 'food ' .. id, own = own,
                      settings = W.new_settings(), storage = {max_barrels = 9, max_bins = 0},
                      getType = function() return 'Stockpile' end})
    table.insert(W.piles, b)
    W.contents[id] = kind == 1 and {W.item(3, 1, {W.item(1, 25)})} or {W.item(kind, 1)}
    return b
end
local req = env.reqscript
env.reqscript = function(name)
    if name == 'ai-pile-links' then return {own_set = function() return {} end, is_own = function(b) return b.own end, unlink_pile = function(b)
        local from, n = b.links.take_from_pile, #b.links.take_from_pile
        for i = n - 1, 0, -1 do local g = from[i].links.give_to_pile; for k = #g - 1, 0, -1 do if g[k] == b then g:erase(k) end end; from:erase(i) end
        return n end} end
    if name == 'ai-defence-audit' then return {fill = function(c, rows, dry, class) table.insert(W.fills or {}, {rows = rows, class = class})
        return W.fill or {made = 0, heading = 0, why = "drink 0 of 1: the fort's own piles hold none"} end} end
    if name == 'ai-builder' then
        return {qf_try = function(...)
            local ok = req('ai-builder').qf_try(...)
            for _, b in ipairs(W.piles) do if not b.links then W.link(b) end end
            return ok
        end}
    end
    return req(name)
end
function W.meals(n)
    local l = env.df.global.world.items.other.FOOD
    for i = 1, n do l[i] = W.item(2, 1) end
end
local u = W.unit({id = 3, name = 'Degel', citizen = true, pos = {x = 10, y = 10, z = 100}})
W.bedrooms[1] = {id = 500, x1 = 20, y1 = 20, x2 = 22, y2 = 22, z = 100, assigned_unit_id = -1}
W.door({id = 600, x = 23, y = 21, z = 100})
W.bed(20, 20, 100)
W.meals(4)
function W.go() return env.cell({units = {3}}, false) end
function W.named(n) for _, b in ipairs(W.piles) do if b.name == n then return b end end end
function W.cell_() return W.site['ai-overseer/killers'].cells['3'] end
function W.adv(t) env.df.global.cur_year_tick = env.df.global.cur_year_tick + t end
function W.start() W.go(); u.pos.x, u.pos.y = 21, 21; W.go(); return W.named('AI cell larder 3'), W.named('AI cell larder meals 3') end
"""


def larder(case):
    need_lua()
    lua = LuaRuntime(unpack_returned_tuples=True)
    src = module_src("ai-killers.lua")
    env, w = lua.execute(re.search(r'FAKE = r"""(.*?)"""',
                                   (ROOT / "tests/test_item3_killers.py").read_text(encoding="utf-8"), re.S).group(1), src)
    lua.execute(_const("test_r97_cell_drink.py", "EXTRA"), env, w)
    lua.execute(LARDER, env, w)
    assert lua.execute("local env, W = ...\n" + case + "\nreturn 'ok'", env, w) == "ok"


@test("cell pile: two tiles are two piles, one for drink and one for meals, no empty barrel sent for; both counted, both gone with the cell")
def _():
    larder("""
local d, m = W.start()
assert(d and m and #W.piles == 2, 'a pile each')
assert(d.settings.food.drink_plant[0] == true and d.settings.food.prepared_meals == false, 'drink only')
assert(m.settings.food.drink_plant[0] == false and m.settings.food.prepared_meals == true, 'meals only')
assert(m.settings.food.meat[0] == false and d.settings.food.meat[0] == false, 'nothing else')
assert(d.storage.max_barrels == 0 and m.storage.max_barrels == 0, 'no barrel takes the tile')
m.settings.food.drink_plant[0] = true; m.storage.max_barrels = 1
env.report()
assert(m.settings.food.drink_plant[0] == false and m.storage.max_barrels == 0, 'kept right each cycle')
W.contents[d.id] = {W.item(3, 1, {W.item(1, 20)})}; W.contents[m.id] = {W.item(2, 3)}
local row = env.report().cells[1]
assert(row.drink == 20 and row.food == 3, 'both counted')
env.cell({units = {}}, false)
assert(#W.piles == 0, 'both gone')
""")


@test("(0.113) cell pile: linked to nothing, an older version's links taken off both sides; one load of each ordered while the doors are open, none when shut")
def _():
    larder("""
W.fills = {}
W.fill = {made = 2, heading = 0, why = 'drink 0 of 1: 1 load(s) on their way, 0 in hand'}
local src = W.store(10, 90, 1, true)
local d, m = W.start()
assert(#d.links.take_from_pile == 0 and #src.links.give_to_pile == 0, 'no link made')
local f = W.fills[#W.fills]
assert(#f.rows == 2 and f.rows[1].b == d and f.rows[1].kind == 'DRINK' and f.rows[2].b == m and f.rows[2].kind == 'FOOD', 'a load of each')
assert(f.rows[1].want == 1 and f.rows[1].bare and f.rows[1].keep == 0 and f.class == 'cells')
assert(env.report().cells[1].feed_error == nil, 'on its way is no error')
d.links.take_from_pile:insert(0, src); src.links.give_to_pile:insert(0, d)
W.adv(400); W.go()
assert(#d.links.take_from_pile == 0 and #src.links.give_to_pile == 0, 'the old link off')
local n = #W.fills
W.cell_().locked, W.cell_().restock = true, nil
W.adv(400); env.larder_feed(W.cell_(), 10 ^ 9, {})
assert(#W.fills == n, 'nobody is sent to a shut door')
W.cell_().restock = 10 ^ 9 + 10; env.larder_feed(W.cell_(), 10 ^ 9 + 10, {})
assert(#W.fills == n + 1, 'the door open: at once, not after the gap')
""")


@test("cell pile (review): the drink's pile alone lost: made again, the meals' own not doubled, none left when the cell goes")
def _():
    larder("""
local d, m = W.start()
for i, b in ipairs(W.piles) do if b == d then table.remove(W.piles, i) break end end
W.adv(400); W.go()
local n = 0
for _, b in ipairs(W.piles) do if b.name == 'AI cell larder meals 3' then n = n + 1 end end
assert(n == 1 and W.named('AI cell larder 3') and W.named('AI cell larder 3') ~= d, 'one meals pile: ' .. n)
env.cell({units = {}}, false)
assert(#W.piles == 0, 'both gone')
""")


@test("cell pile: no own pile holds any: said in the row; the switch off: linked to nothing")
def _():
    larder("""
W.store(13, 23, 1, false)
W.start()
local row = env.report().cells[1]
assert(row.feed_error:find('hold none', 1, true), tostring(row.feed_error))
""")
    larder("""
env.LARDER_FEED_ON = false
W.store(11, 40, 1, true)
local d = W.start()
assert(#d.links.take_from_pile == 0 and env.report().cells[1].feed_error == nil)
""")


# --- 4. the numbers ---------------------------------------------------------------------------

@test("config: the switches', the weather's, the leash's and the map facts' numbers are in planner_config itself")
def _():
    keys = ["switch_hold_seconds", "switch_hold_cycles", "switch_emergency_tiles", "weather_burrow_hold_s",
            "weather_out_absent_s", "weather_cap_min_s", "near_gates_hold_s", "near_gates_standing_on",
            "near_gates_plain_off_days", "map_fact_hold_days", "map_fact_real_hours", "water_survey_real_hours",
            "cistern_relink_done_on"]
    code = ("import sys; sys.path.insert(0, sys.argv[1])\nfrom planner_config import PLANNER_CONFIG as C\n"
            "print([k for k in sys.argv[2:] if k not in C])")
    r = subprocess.run([sys.executable, "-c", code, str(ROOT / "brain")] + keys, capture_output=True, text=True, timeout=60)
    assert r.stdout.strip() == "[]", r.stdout + r.stderr
    import planner_near_gates
    import planner_switch
    import planner_water_facts
    import planner_weather
    assert planner_switch.SWITCH_CONFIG == {"switch_hold_seconds": 120, "switch_hold_cycles": 2, "switch_emergency_tiles": 12}
    assert planner_weather.WEATHER_SWITCH_CONFIG["weather_burrow_hold_s"] == 600
    assert planner_near_gates.NEAR_GATES_SWITCH_CONFIG["near_gates_quiet_s"] == 30
    assert planner_water_facts.WATER_SURVEY_REAL_HOURS == 6.0


finish(None if LuaRuntime is not None else "the bridge's tests need the lupa package (pip install lupa)")
