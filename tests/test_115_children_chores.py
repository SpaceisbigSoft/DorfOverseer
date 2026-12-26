"""(0.115 children) The children's chores: who is let off, by the fort's kind; what you set yourself stays; the way back.

    python tests/test_115_children_chores.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402
sys.path.insert(0, str(ROOT / "brain"))

import planner  # noqa: E402,F401
import design_rules  # noqa: E402
from features import f_health  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402

CFG = dict(PLANNER_CONFIG)

LUA = r"""
    now = 1200 * 1000
    local store = {}
    local function vec(t)
        local n = #t
        local m = {insert = function(_, i, v) table.insert(t, i + 1, v) end, erase = function(_, i) table.remove(t, i + 1) end}
        return setmetatable({}, {__len = function() return #t end, __index = function(_, k) if type(k) == 'number' then return t[k + 1] end return m[k] end})
    end
    labors = {'MINE', 'HAUL_STONE', 'HAUL_WOOD', 'HAUL_BODY', 'HAUL_REFUSE', 'HAUL_ITEM', 'HAUL_ANIMALS', 'RECOVER_WOUNDED'}
    local names = {}
    for i, l in ipairs(labors) do names[i - 1] = l; names[l] = i - 1 end
    local raw = {}
    for i = 0, 7 do raw[i] = i > 0 end
    li = {flags = {children_do_chores = true}, chores = setmetatable({}, {__len = function() return 8 end, __index = raw, __newindex = raw}), chores_exempted_children = vec({4, 90})}
    all = {}
    function kid(id, cat, more)
        local u = {id = id, cat = cat, kid = true, pos = {x = id}, job = {}}
        for k, v in pairs(more or {}) do u[k] = v end
        table.insert(all, u)
        return u
    end
    local function copy(v) if type(v) ~= 'table' then return v end local o = {} for k, x in pairs(v) do o[k] = copy(x) end return o end
    local U = {abs_tick = function() return now end, citizens = function() return all end, name_of = function(u) return 'k' .. u.id end,
               site_get = function(k, d) return store[k] and copy(store[k]) or d end, site_put = function(k, v) store[k] = copy(v) return true end}
    env = setmetatable({}, {__index = _G})
    env.reqscript = function(n)
        if n == 'ai-util' then return U end
        if n == 'ai-minds-why' then return {row = function(u) return {id = u.id, name = 'k' .. u.id, stress = 1, memories = {'Miasma 13'}} end} end
        error(n)
    end
    env.df = {unit_labor = names, job_type_class = {Hauling = 3}, job_type = {[9] = 'StoreItemInStockpile', attrs = {[7] = {labor = 5, type = 3}, [8] = {labor = -1, type = 1}, [9] = {labor = -1, type = 3}}}, global = {plotinfo = {labor_info = li}}}
    env.dfhack = {df2utf = function(s) return s end, maps = {getTileFlags = function(p) return {outside = p.out == true} end}, units = {
        getStressCategory = function(u) return u.cat end, isBaby = function(u) return u.baby == true end, isChild = function(u) return u.kid == true and not u.baby end}}
    assert(load(SRC, 'children', 't', env))()
    function free() local t = {} for i = 0, #li.chores_exempted_children - 1 do t[#t + 1] = li.chores_exempted_children[i] end return table.concat(t, ' ') end
    function does() local t = {} for i = 0, 7 do if li.chores[i] then t[#t + 1] = labors[i + 1] end end return table.concat(t, ' ') end
"""


def lua(body):
    need_lua()
    from lupa.lua53 import LuaRuntime
    rt = LuaRuntime(unpack_returned_tuples=True)
    rt.globals().SRC = (ROOT / "lua" / "ai-children.lua").read_text(encoding="utf-8")
    return dict(rt.execute(LUA + body))


@test("lua: bodies and refuse off the children's list, the unhappy let off in DF's own order; one goes back when content, or after four weeks in the middle")
def _():
    r = lua(r"""
    local a, b, c = kid(50, 2), kid(7, 0), kid(60, 4)
    kid(8, 0, {baby = true}); kid(9, 0, {kid = false})
    local ask = {spare = {'HAUL_BODY', 'HAUL_REFUSE'}, free = 'unhappy'}
    local dry = env.chores({spare = ask.spare, free = 'unhappy', dry_run = true})
    local o = {dry = #dry.let_off, untouched = free()}
    local first = env.chores(ask)
    o.free, o.does, o.taken = free(), does(), #first.spared
    o.again, o.due = env.chores(ask).nothing_to_do, env.report().due
    a.cat = 3; o.mid = env.report().due                       -- in the middle: he waits
    now = now + 27 * 1200; o.wait = env.report().due
    a.cat = 2; env.report(); a.cat = 3; env.report()           -- unhappy again: counted anew
    now = now + 27 * 1200; o.anew = env.report().due
    now = now + 1200; o.weeks = env.report().due
    b.cat = 4; o.content = env.report().due
    env.chores(ask); o.back = free()
    return o""")
    assert r == {"dry": 2, "untouched": "4 90", "free": "4 7 50 90", "does": "HAUL_STONE HAUL_WOOD HAUL_ITEM HAUL_ANIMALS RECOVER_WOUNDED", "taken": 2,
                 "again": True, "due": 0, "mid": 0, "wait": 0, "anew": 0, "weeks": 1, "content": 2, "back": "4 90"}, r


@test("lua: what you give back to them stays given, a child you send back stays; those grown up leave the list; release undoes the AI's own alone")
def _():
    r = lua(r"""
    local a, b, c = kid(50, 2), kid(7, 0), kid(60, 0)
    local ask = {spare = {'HAUL_BODY', 'HAUL_REFUSE'}, free = 'unhappy'}
    li.chores[4] = false                                      -- (refuse was off before: not the AI's to give back)
    env.chores(ask)
    li.chores[3] = true                                       -- you: bodies again
    li.chores_exempted_children:erase(1)                      -- you: 7 works again
    local o = {due = env.report().due, again = env.chores(ask).nothing_to_do, does = does(), free = free()}
    c.kid = false; o.grown = env.report().due; env.chores(ask); o.after = free()
    env.chores({release = true}); o.end_free, o.end_does, o.none = free(), does(), env.report().free == nil
    return o""")
    assert r == {"due": 0, "again": True, "does": "HAUL_STONE HAUL_WOOD HAUL_BODY HAUL_ITEM HAUL_ANIMALS RECOVER_WOUNDED", "free": "4 50 60 90",
                 "grown": 1, "after": "4 50 90", "end_free": "4 90", "end_does": "HAUL_STONE HAUL_WOOD HAUL_BODY HAUL_ITEM HAUL_ANIMALS RECOVER_WOUNDED", "none": True}, r


@test("lua: every child let off, then a harder hand: the content go back at once, the unhappy stay; no chores in the fort: nothing asked")
def _():
    r = lua(r"""
    kid(50, 2); kid(7, 5); kid(60, 3)
    env.chores({spare = {'HAUL_BODY', 'HAUL_WOOD'}, free = 'all'})
    local o = {all = free()}
    env.chores({spare = {'HAUL_BODY'}, free = 'unhappy'}); o.less, o.wood = free(), li.chores[2]
    li.flags.children_do_chores = false
    local q = env.chores({spare = {}, free = 'all'}); o.no, o.kept, o.chores = q.nothing_to_do, free(), env.report().chores
    return o""")
    assert r == {"all": "4 7 50 60 90", "less": "4 50 90", "wood": True, "no": True, "kept": "4 50 90", "chores": False}, r


@test("lua: let off with all the others and unhappy since: he stays off when only the unhappy are; the content go back")
def _():
    r = lua(r"""
    local a, b = kid(50, 5), kid(7, 5)
    env.chores({spare = {}, free = 'all'})
    a.cat = 1
    env.chores({spare = {}, free = 'unhappy'})
    local o = {free = free(), due = env.report().due}
    a.cat = 4; o.content = env.report().due
    return o""")
    assert r == {"free": "4 50 90", "due": 0, "content": 1}, r


@test("lua section: how many, who is unhappy and what he carries (the babies too), and which errands take them outside")
def _():
    r = lua(r"""
    kid(50, 2, {job = {current_job = {job_type = 7}}, pos = {out = true}}); kid(7, 5, {pos = {out = true}}); kid(6, 5, {job = {current_job = {job_type = 8}}})
    kid(8, 0, {baby = true}); kid(5, 5, {job = {current_job = {job_type = 9}}, pos = {out = true}})
    env.report(); local s = env.report()
    return {n = s.n, babies = s.babies, low = s.low, first = s.list[1].id, baby = s.list[1].baby, m = s.list[2].memories[1], item = s.seen.by.HAUL_ITEM, own = s.seen.by.other, pile = s.seen.by.StoreItemInStockpile,
            idle = s.seen.idle, out = s.seen.out, errands = s.seen.errands_out, on = #s.on, due = s.due, asked = s.free == nil}""")
    assert r == {"n": 4, "babies": 1, "low": 2, "first": 8, "baby": True, "m": "Miasma 13", "item": 2, "own": 2, "pile": 2, "idle": 2, "out": 6, "errands": 4, "on": 7,
                 "due": 0, "asked": True}, r


def asks(welfare=0, cfg=CFG, traits=None, **children):
    c = dict({"n": 4, "babies": 1, "low": 0, "chores": True, "on": [], "due": 0, "list": []}, **children)
    s = {"date": {"year": 257, "tick": 5000}, "dwarves": {"total": 98}, "children": c, "settings": {"traits": traits or {"welfare": welfare}}}
    out, notes = [], []
    f_health.minds_turn_rule(s, SimpleNamespace(cfg=cfg, memory=Memory(), now=10 ** 8, traits={}, citizens=98), out, notes)
    return [p.action for p in out if p.rule == "child_chores"], notes


@test("the kinds of fort differ: a War-hold lets off the very unhappy alone, a Garden fort and a Monastery every child; bodies nowhere")
def _():
    got = {k: asks(traits=dict(v))[0][0] for k, v in design_rules.PRESET_SLIDERS.items()}
    assert {k: a["free"] for k, a in got.items()} == {"War-hold": "very", "Monastery": "all", "Merchant city": "unhappy", "Hermit hold": "unhappy",
                                                      "Deep mine": "unhappy", "Garden fort": "all"}, got
    assert all({"HAUL_BODY", "HAUL_REFUSE"} <= set(a["spare"]) for a in got.values()) and got["War-hold"]["spare"] != got["Garden fort"]["spare"], got


@test("asked once, and again when something is due; a slider at the edge does not flap; no children, no chores or an unread section: nothing")
def _():
    a = asks(-40)[0][0]
    stands = {"free": a["free"], "spare": a["spare"]}
    assert not asks(-40, **stands)[0] and asks(-40, due=1, **stands)[0]
    full = asks(30)[0][0]
    assert full["free"] == "all" and not asks(21, free="all", spare=full["spare"])[0] and asks(20, free="all", spare=full["spare"])[0][0]["free"] == "unhappy"
    assert asks(-40, free="unhappy", spare=full["spare"])[0][0]["free"] == "very"
    assert not asks(n=0)[0] and not asks(chores=False)[0] and not asks(error="x")[0]


@test("the switch off gives the chores back once; the unhappy children are named with what they carry; the effect and the measures read the section")
def _():
    off = dict(CFG, health_children_on=False)
    assert asks(cfg=off, free="all")[0] == [{"type": "child_chores", "release": True}] and not asks(cfg=off)[0]
    notes = asks(low=1, list=[{"id": 9, "name": "Likot", "stress": 16900, "memories": ["Miasma 13"]}])[1]
    assert any("1 unhappy of 5" in n and "Likot (stress 16900, carries Miasma)" in n for n in notes), notes
    import effects.people_children as E
    want = {"free": "all"}
    assert E._done({}, {"children": {"on": [], "free": "all", "due": 0}}, want, {}) is True and E._done({}, {"children": {"on": [], "free": "very", "due": 0}}, want, {}) is False
    assert E._low({"children": {"n": 3, "babies": 1, "low": 1}}) == 25.0 and E._low({}) is None
    assert E._errands_out({"children": {"seen": {"by": {"HAUL_ITEM": 30}, "idle": 70, "errands_out": 5}}}) == 5.0
    assert "children" in f_health.FEATURE["sections"] and "child_chores" in (ROOT / "lua" / "ai-feat-health.lua").read_text(encoding="utf-8")


finish()
