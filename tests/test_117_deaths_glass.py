"""(0.117) A glassmaker's strange mood on a map without sand: three of three went mad and died (24 Dec 2026: A 253, F 252, B 254).
The draft takes the glassmakers first (lua/ai-glass-draft.lua, features/f_moods.glass_draft_rule).

    python tests/test_117_deaths_glass.py
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402
from lua_modules_util import module_src  # noqa: E402

import planner_mood_kit as MK  # noqa: E402
from features import f_moods as FM  # noqa: E402
from planner import PLANNER_CONFIG as CFG  # noqa: E402
from deaths117_util import report, sent  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None


def drafts(s, **cfg):
    was = {k: CFG.get(k) for k in cfg}
    CFG.update(cfg)
    try:
        return [a for _d, a, _r in sent(s, (0,)) if a["type"] in ("squad_fill", "squad_swap")]
    finally:
        CFG.update(was)


@test("C, spring of 253 (real report): one glassmaker, no sand, no raw glass: the draft asks for the glassmakers first; the same number, switched off as before")
def _():
    s = report("c-y253-spring")
    assert s["dwarves"]["professions"]["Glassmaker"] == 1
    a, b = drafts(s), drafts(s, moods_glass_draft_on=False)
    assert a and a[0]["glass_first"] is True and b and "glass_first" not in b[0], (a, b)
    assert {k: v for k, v in a[0].items() if k != "glass_first"} == b[0]


@test("not where sand is, nor with three raw green glass in store, nor for the places of the keen alone")
def _():
    from types import SimpleNamespace

    def asked(change=lambda s: None, **act):
        s = copy.deepcopy(BASE)
        change(s)
        p = [SimpleNamespace(action={"type": "squad_fill", **act}, reason="")]
        FM.glass_draft_rule(s, SimpleNamespace(cfg=CFG), p, [])
        return p[0].action.get("glass_first")
    BASE = report("c-y253-spring")
    assert asked() is True and asked(keen_only=True) is None
    assert asked(lambda s: s["supplies"].update(sand_layers=["SAND_RED"])) is None
    assert asked(lambda s: s["dwarves"]["professions"].pop("Glassmaker")) is True      # (0.117 mendD: the game knows whose mood it would be)
    for n, want in ((2, True), (3, None)):
        def stock(s, n=n):
            s["supplies"]["green_glass"] = n
            s.setdefault("mood_stock", {}).pop("error", None)
            s["mood_stock"]["glass"] = n
        assert asked(stock) is want, n
    assert MK.CONFIG["moods_glass_draft_on"] is True


WORLD = r"""
local src, glass = ...
local site = {}
local env = setmetatable({}, {__index = _G})
local function vec(t) return setmetatable(t, {__len = function(v) local k = 0
    while rawget(v, k) ~= nil do k = k + 1 end return k end}) end
local function zl(...) local t = {}; for i, v in ipairs({...}) do t[i - 1] = v end return vec(t) end
env.ipairs = function(t)
    if getmetatable(t) then return function(v, i) i = i + 1; if rawget(v, i) ~= nil then return i, v[i] end end, t, -1 end
    return ipairs(t)
end
local units = {}
-- 1 the keenest; 2 a glassmaker; 3 a glassmaker who is a better mason; 4 a glassmaker who had his mood; 5 nobody much
local function man(id, focus, had, ...)
    units[id] = {id = id, mood = -1, flags1 = {had_mood = had}, military = {squad_id = -1}, relationship_ids = {Mother = -1}, occupations = zl(),
        status = {labors = {}, current_soul = {skills = zl(...), personality = {needs = zl({id = 5, focus_level = focus})}}}}
end
local G, M = 7, 8
man(1, -20000, false); man(2, 0, false, {id = G, rating = 5}, {id = M, rating = 5}); man(3, 0, false, {id = G, rating = 5}, {id = M, rating = 6})
man(4, 0, true, {id = G, rating = 9}); man(5, 0, false)
local sq = {id = 202, orders = zl(), positions = zl({occupant = 99}, {occupant = -1}, {occupant = -1}, {occupant = -1})}
local added = {}
env.df = {squad = {find = function(id) return id == 202 and sq or nil end}, job_skill = {[7] = 'GLASSMAKER', [8] = 'MASONRY'}, unit_labor = {},
    need_type = {[5] = 'MartialTraining'}, unit = {find = function(i) return units[i] end},
    historical_figure = {find = function(i) return units[i] and {unit_id = i} end},
    global = {plotinfo = {group_id = 1}}, historical_entity = {find = function() return {squads = zl(202)} end}}
env.dfhack = {units = {getCitizens = function() return {units[1], units[2], units[3], units[4], units[5]} end, isAdult = function() return true end,
        isBaby = function() return false end, isCitizen = function() return true end, getNoblePositions = function() return {} end,
        getNominalSkill = function() return 0 end,
        getStressCategory = function() return 4 end, getReadableName = function(u) return 'd' .. u.id end},
    military = {addToSquad = function(id, _, place) table.insert(added, id); units[id].military.squad_id = 202; sq.positions[place].occupant = id return true end,
                removeFromSquad = function() return true end}}
local real = reqscript
local GD
env.reqscript = function(n) if n == 'ai-glass-draft' then return GD end return real(n) end
local genv = setmetatable({}, {__index = env})
genv.reqscript = function() return {site_get = function(k, d) return site[k] or d end, site_put = function(k, v) site[k] = v return true end} end
assert(load(glass, 'ai-glass-draft', 't', genv))()
GD = genv
assert(load(src, 'ai-military', 't', env))()
return {env = env, added = added, units = units, GD = GD, site = site}
"""


def world():
    need_lua()
    lua = LuaRuntime(unpack_returned_tuples=True)
    return lua, lua.execute(WORLD, module_src("ai-military.lua"), (ROOT / "lua" / "ai-glass-draft.lua").read_text(encoding="utf-8"))


@test("lua fill: the glassmaker before the keenest, one place; a better mason and one who had his mood are no risk; not asked: the keenest")
def _():
    for glass, want in ((True, [2, 1]), (False, [1, 2])):
        lua, w = world()
        r = w.env.fill(202, 1, w.env.tostring, lua.table_from({}), False, False, None, False, glass)
        assert r.ok and list(w.added.values()) == want[:1], (glass, dict(r), list(w.added.values()))
        assert r.glass == (1 if glass else None)
        r = w.env.fill(202, 1, w.env.tostring, lua.table_from({}), False, False, None, False, glass)
        assert r.ok and list(w.added.values())[:2] == want if glass else r.ok, list(w.added.values())
        assert not w.GD.risk(w.units[3]) and not w.GD.risk(w.units[4]) and not w.GD.risk(w.units[5])


@test("lua trim: no trim sends him home, whoever else goes; with another craft his best, or his mood behind him, he may")
def _():
    lua, w = world()
    assert w.env.fill(202, 3, w.env.tostring, lua.table_from({}), False, False, None, False, True).ok
    assert 2 in list(w.added.values()) and dict(w.GD.kept()) == {2: True}
    w.env.skilled_soldiers = lua.eval("function() return {} end")
    gone = lambda: [x.unit_id for x in w.env.trim(5, True, w.env.tostring, False, False).removed.values()]  # noqa: E731
    assert 2 not in gone() and gone(), gone()
    w.units[2].flags1.had_mood = True
    assert 2 in gone() and dict(w.GD.kept()) == {}


@test("lua: the bridge passes the word on, a swap never releases him; the file is one of the bridge's")
def _():
    src = (ROOT / "lua" / "ai-bridge-actions-civic.lua").read_text(encoding="utf-8")
    assert src.count("a.glass_first == true") == 2 and "reqscript('ai-glass-draft').kept()[id]" in src
    assert "'ai-glass-draft'" in (ROOT / "lua" / "ai-bridge.lua").read_text(encoding="utf-8")


if __name__ == "__main__":
    finish()
