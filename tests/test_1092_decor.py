"""(0.109.2 decor) A hall is dug, furnished, smoothed, then engraved, each stage read from its tiles; the rooms
people use first; what a hall is worth in the report; a kiln in a workshop hall when no building slot is free.

    python tests/test_1092_decor.py
"""

from __future__ import annotations

import sys
import time
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, have_lua, make_test, need_lua, test  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_core import Proposal  # noqa: E402

DAY = 1200
LUA = B = W = TB = None
if have_lua():
    import test_builder as TB  # noqa: E402  (its fake fort)
    LUA, B, W = TB.LUA, TB.B, TB.W

# the smoothing's record and the map's engravings beside the fake fort; jobs a tile, as DF keeps them (no mark)
MODS = r"""
local rq, H = reqscript, {later = {}, engr = {}, walks = 0, items = {}, tick = 100000}
_G.reqscript = function(n)
    if n == 'ai-feat-smooth' then return {later_tiles = function() return H.later end, keep_off = function(c) return c end} end
    if n == 'ai-noble-demands' then return {engraving_value = function(q) return 10 * (q + 1) end,
        engravings_on = function() H.walks = H.walks + 1 return H.engr end} end
    return rq(n)
end
H.reads = 0
return H
"""
H = LUA.execute(MODS) if LUA is not None else None


def _before():
    need_lua()
    TB._reset(False)
    H.later, H.engr, H.walks, H.tick = LUA.table(), LUA.table(), 0, 100000
    B.HALLS = LUA.table()
    B.rock_jobs = LUA.eval("function(W) return function() return W.rock or {} end end")(W)
    W.rock = LUA.table()
    B.now_tick = LUA.eval("function(H) return function() return H.tick end end")(H)
    B.furnish_progress = LUA.eval("function() return {placed = 0, done = 0, waiting = {}} end")
    B.buildings_on = LUA.eval("function() return {} end")


lua_test = make_test(before=_before)


def to_jobs():
    """DF makes a job of each mark and clears the mark."""
    for k, t in list(W.tiles.items()):
        if t.smoothing:
            t.smoothing = False
            W.rock[k] = "e" if t.smoothed else "s"


def work(n=10 ** 6):
    """The dwarves do n of the jobs."""
    for k, what in list(W.rock.items())[:n]:
        if what == "s":
            W.tiles[k].smoothed = True
        else:
            H.engr[k] = LUA.table_from({"q": 1})
        W.rock[k] = None


def hall(kind="dining", **style):
    r = TB.start(kind=kind, tables=8, style=LUA.table_from(style)) if style else TB.start(kind=kind, tables=8)
    assert r.ok, r.error
    TB.finish_digging()
    return r.project_id


def proj(i=1):
    return W.persist["ai-overseer/projects"].list[i]


# ---- the stages, from the tiles ---------------------------------------------------------------

@lua_test("a hall whose smoothing marks have become jobs is not smooth: nothing engraved until the rock is; then all of it")
def _():
    pid = hall(smooth=3)
    B.furnish_project(pid, True)
    B.finish_project(pid)
    to_jobs()
    r = B.projects_report().decorating[1]
    assert not r.next and r.decor.smooth_waiting == r.decor.smooth_total > 50 and r.decor.smooth_done == 0, dict(r.decor)
    assert B.engrave_project(pid).ok is False
    work(20)
    assert not B.projects_report().decorating[1].next
    work()
    assert B.projects_report().decorating[1].next == "engrave"
    e = B.engrave_project(pid)
    assert e.ok and e.engraved == len([c for c in proj().cells.engrave.values()]) > 10 and proj().phase == "done"


@lua_test("tiles set aside by the cap are waited for; those dropped with nobody asked are marked again, three times at most")
def _():
    pid = hall(smooth=3)
    B.furnish_project(pid, True)
    B.finish_project(pid)
    to_jobs()
    keys = list(W.rock.keys())
    W.rock = LUA.table()
    H.later[keys[0]] = LUA.table_from({"k": "s"})
    r = B.projects_report().decorating[1]
    assert not r.next and r.decor.smooth_waiting == 1 and r.decor.smooth_lost == len(keys) - 1
    H.later[keys[0]] = None
    for _i in range(3):
        assert B.projects_report().decorating[1].next == "engrave"
        e = B.engrave_project(pid)
        assert e.step == "smooth" and e.designated == len(keys) and e.engraved == 0, dict(e)
        to_jobs()
        assert not B.projects_report().decorating[1].next
        W.rock = LUA.table()
    e = B.engrave_project(pid)
    assert e.ok and e.step is None and proj().phase == "done", "given up"


@lua_test("smoothing slower than 60 days: what is smooth is engraved, the rest waited for again; done after the third time")
def _():
    pid = hall(smooth=3)
    B.furnish_project(pid, True)
    B.finish_project(pid)
    to_jobs()
    work(120)
    H.tick += 60 * DAY
    assert B.projects_report().decorating[1].next == "engrave"
    e = B.engrave_project(pid)
    assert e.ok and e.engraved > 0 and e.left > 0 and proj().phase == "decorate"
    assert not B.projects_report().decorating[1].next, "no second order the same day"
    for i in range(2):
        H.tick += 60 * DAY
        assert B.engrave_project(pid).ok and proj().phase == ("decorate" if i == 0 else "done")


@lua_test("not counted: soil, what is built, a floor under furniture")
def _():
    pid = hall()
    p = proj()
    a, z = p.anchor, p.z
    cells = LUA.table_from([LUA.table_from({"x": x, "y": 0, "e": True}) for x in range(4)])
    for x, t in enumerate(({"material": "SOIL"}, {"material": "CONSTRUCTION"}, {"building": True}, {})):
        W.set(a.x + 30 + x, a.y, z, LUA.table_from({"shape": "FLOOR", "material": "STONE", "designated": False, **t}))
    m = B.rock_count(cells, z, LUA.table_from({"x": a.x + 30, "y": a.y}), LUA.eval("{jobs = {}, later = {}, engraved = {}}"))
    assert m.tiles == 1 and len(m.rough) == 1 and pid == 1, dict(m)


# ---- polish -----------------------------------------------------------------------------------

@lua_test("polish: a hall an older version took for engraved is found rough and done; walls too, its corridor not")
def _():
    hall()
    p = proj()
    p.phase, p.polish = "done", LUA.table_from({"step": "engraved", "at": 1})
    own = B.layouts.tiles_from_dig(p.cells.dig)
    x0 = next(iter(own.keys()))
    y0 = next(iter(own[x0].keys()))
    p.links = LUA.table_from([LUA.table_from({"x": x0, "y": y0})])
    assert B.projects_report().polish == "smooth"
    r = B.polish_next(False)
    assert r.ok and r.step == "smooth"
    marked = [t for t in W.tiles.values() if t.smoothing]
    assert {t.shape for t in marked} == {"FLOOR", "WALL"} and len(marked) == r.tiles
    assert not W.get(p.anchor.x + x0, p.anchor.y + y0, p.z).smoothing
    to_jobs()
    assert B.projects_report().polish == "wait"
    work()
    H.tick += 4 * DAY
    assert B.projects_report().polish == "engrave"
    assert B.polish_next(False).designated == r.designated
    to_jobs()
    work()
    H.tick += 4 * DAY
    assert B.projects_report().polish == "none"
    h = B.halls_report()
    row = h.list[1]
    assert (row.smooth, row.engraved, row.state, h.finished, h.unread) == (100, 100, "finished", 1, 0), dict(row)
    assert row.value == 20 * r.designated == h.value, (row.value, r.designated)


@lua_test("polish: smoothing never done holds the other halls up 8 weeks at most; asked three times in vain, a season's rest")
def _():
    step = lambda pol, now, **m: B.hall_step(LUA.table_from({**dict(rough=0, waiting=0, marked=0, plain=0, engraving=0), **m}),  # noqa: E731
                                             LUA.table_from(pol) if pol else None, now)
    assert step({"at": 0}, 55 * DAY, waiting=3, plain=9) == "wait"
    assert step({"at": 0}, 56 * DAY, waiting=3, plain=9) == "engrave"
    assert step({"at": 0, "smooth_n": 3}, 10 * DAY, rough=5) == "left" and step({"at": 0, "smooth_n": 3}, 84 * DAY, rough=5) == "smooth"
    assert step(None, 0) == "finished" and step(None, 0, engraving=1, plain=4) == "engraving"
    ps = LUA.table_from([LUA.table_from({"id": i, "kind": k, "phase": "done"}) for i, k in ((1, "dining"), (2, "bedrooms"))])
    hs = LUA.eval("{[1] = {rough = 0, waiting = 9, marked = 0, plain = 0, engraving = 0}, [2] = {rough = 5, waiting = 0, marked = 0, plain = 0, engraving = 0}}")
    p, what = B.polish_pick(ps, 0, hs)
    assert p.id == 2 and what == "smooth", "the style's own smoothing holds no other hall up"


@lua_test("the order: nobles, dining, temple, tavern, bedrooms; stores, farms, workshops, tombs and cells never")
def _():
    order = dict(B.POLISH_ORDER)
    assert sorted(order, key=order.get)[:5] == ["suites", "dining", "temple", "tavern", "bedrooms"]
    assert not {"storage", "farms", "workshops", "tombs", "were_cells", "well", "way_in", "stairwell"} & set(order)


# ---- the readings' cost -----------------------------------------------------------------------

@lua_test("the halls are read a few a report, one walk of the engravings each time, and kept three days")
def _():
    hall("dining")
    proj().phase = "done"
    LUA.execute("""local W = ...
        local l = W.persist['ai-overseer/projects']
        for i = 2, 20 do local q = {} for k, v in pairs(l.list[1]) do q[k] = v end q.id = i; l.list[i] = q end""", W)
    ti = B.tile_info
    B.tile_info = LUA.eval("function(f, H) return function(...) H.reads = H.reads + 1 return f(...) end end")(ti, H)
    try:
        seen, unread, ms = [], [], []
        for _i in range(12):
            H.reads = 0
            t = time.perf_counter()
            B.projects_report()
            ms.append((time.perf_counter() - t) * 1000)
            seen.append(H.reads)
            unread.append(B.halls_report().unread)
        t = time.perf_counter()
        B.halls_report()
        section = (time.perf_counter() - t) * 1000
    finally:
        B.tile_info = ti
    print(f"    tiles read a report: {seen}; ms {[round(x, 1) for x in ms]}; the halls section {section:.2f} ms")
    assert 0 < max(seen) <= 3000 and unread[0] < 20 and unread[-1] == 0 and seen[-1] == 0, (seen, unread)
    assert H.walks == sum(1 for n in seen if n), (H.walks, seen)


# ---- the capped smoothing by worth ------------------------------------------------------------

DECOR = r"""
local src, B, G = ...
local U = {abs_tick = function() return G.tick end, report_citizens = function() return {} end}
local e = setmetatable({reqscript = function(n) return n == 'ai-util' and U or n == 'ai-builder' and B or n == 'ai-siege' and G.S or error(n) end},
                       {__index = _G})
assert(load(src, 'ai-feat-decor', 't', e))()
e.GAME.noble_rooms = function() return G.nobles or {} end
e.GAME.unbuilt = function(k) return G.unbuilt == k end
return e
"""


def decor(**g):
    G = LUA.table_from({"tick": 1000, **g})
    return LUA.execute(DECOR, (ROOT / "lua" / "ai-feat-decor.lua").read_text(encoding="utf-8"), B, G), G


@lua_test("worth: a dining hall's floor and wall above a store's; its corridor, a noble's room, nobody's rock")
def _():
    hall("dining")
    r = TB.start(kind="storage", piles=LUA.table_from(["food"]))
    assert r.ok, r.error
    d, s = proj(1), proj(2)
    E, G = decor()

    def tile(p, shape):
        own = B.layouts.tiles_from_dig(p.cells.dig)
        for x, col in own.items():
            for y in col.keys():
                for dx in (0, 1, -1):
                    if (own[x + dx] is None or own[x + dx][y] is None) == (shape == "WALL"):
                        return p.anchor.x + x + dx, p.anchor.y + y, p.z
    rank = E.ranker()
    assert rank(*tile(d, "FLOOR")) == rank(*tile(d, "WALL")) == 2 and rank(*tile(s, "FLOOR")) == 22 and rank(1, 1, 1) == 14
    x, y, z = tile(s, "FLOOR")
    G.nobles = LUA.table_from([LUA.table_from({"x1": x, "y1": y, "x2": x, "y2": y, "z": z})])
    G.tick += DAY
    assert E.ranker()(x, y, z) == 1 and rank(*tile(d, "FLOOR")) == 2


@lua_test("smooth_tidy by worth: the store's jobs set aside before the dining hall's older ones, the dining hall's back first; off: by age")
def _():
    import test_1091_loops as L
    for worth in (True, False):
        G, act, sec = L.smooth()
        G.E.load("""local e = ...
            local rq, D = e.reqscript, {GOOD = 12, ranker = function() return function(x, y) return y == 1 and 2 or 22 end end}
            e.reqscript = function(n) if n == 'ai-feat-decor' then return D end return rq(n) end""")(G.E)
        for i in range(1, 51):
            G.job(i, i, 1, 4)                       # the dining hall, asked for first
        for i in range(51, 101):
            G.job(i, i, 9, 4)                       # the store
        assert sec()["good"] == 50
        r = act(cap=40) if worth else act(cap=40, worth=False)
        ys = [j.y for j in G.jobs.values()]
        assert r.over == 60 and ys == ([1] * 40 if worth else [9] * 40), (worth, ys)
        for _i in range(20):
            G.E.GAME.drop(G.jobs[1].id)
        assert act(cap=40).back == 20
        got = [k.split(",")[1] for k in G.put.values()]
        assert got == ["1"] * 10 + ["9"] * 10 if worth else got == ["1"] * 20, (worth, got)


@test("smoothing: a store's backlog holds no polish up, a used room's does; smooth_worth_on off, or an older bridge: any backlog")
def _():
    from features import f_smooth as F
    from planner_core import Proposal

    def left(on=True, **sec):
        ps = [Proposal("polish", {"type": "polish"}, "x", 7)]
        F.polish_filter({"smoothing": sec, "labor": {"adults": 30}}, NS(cfg={**PLANNER_CONFIG, "smooth_worth_on": on}), ps, [])
        return len(ps)
    assert left(open=100, later=3000, good=20) == 1 and left(open=100, later=3000, good=120) == 0
    assert left(on=False, open=100, later=3000, good=20) == 0 == left(open=100, later=3000)
    out = []
    F.tidy_rule({"smoothing": {"open": 999}, "labor": {"adults": 30}}, NS(cfg={**PLANNER_CONFIG, "smooth_worth_on": False, "finished_on": False}), out, [])
    assert out[0].action == {"type": "smooth_tidy", "cap": 120, "worth": False}


@test("polish: a hall the bridge finds unfinished is asked for though every level was once 'polished'")
def _():
    from planner_core import levels_done
    import test_item39_refusals as T
    s = T._idle("engrave")
    m = Memory()
    m.polished_upto = levels_done(s)
    m.polish_seen = {"n": 4, "tick": T.plan.__globals__["abs_tick"](s) if "abs_tick" in T.plan.__globals__ else 0}
    assert T.by_rule(T.plan(s, m)[0], "polish")
    s = T._idle(None)
    m = Memory()
    m.polished_upto = levels_done(s)
    assert not T.by_rule(T.plan(s, m)[0], "polish")


# ---- a kiln without a slot --------------------------------------------------------------------

def slots(n_open=3, cap=2, cfg=None, freeing=False, halls=None, **action):
    from planner_core import Proposal
    from planner_slots import cap_full_pass
    s = {"projects": {"max_open": cap, "open": [{"id": i, "kind": "temple", "phase": "dig"} for i in range(n_open)]},
         "halls": {"finished": 1} if halls is None else halls}
    ps = [Proposal("kiln", {"type": "start_project", "kind": "workshops", "shops": ["Kiln"], **action}, "why", 6)]
    if freeing:
        ps.append(Proposal("project", {"type": "finish_project", "project_id": 1}, "x", 3))
    notes = []
    cap_full_pass(s, ps, notes, {**PLANNER_CONFIG, **(cfg or {})})
    return [p.action["type"] for p in ps], notes, ps


@test("the slots full: a kiln, or a kiln and a tanner's, go into a workshop hall; a slot free, a big or odd level, no hall: as before")
def _():
    got, notes, ps = slots(shops=["Kiln", "Tanners"])
    assert got == ["shop_in_hall"] and ps[0].action == {"type": "shop_in_hall", "shops": ["Kiln", "Tanners"]} and not notes
    assert slots(freeing=True)[0] == ["shop_in_hall", "finish_project"], "C's 12: refused while another level finished"
    assert slots(n_open=1)[0] == ["start_project"]
    for kw in ({"shops": ["Siege"]}, {"shops": ["Kiln", "Loom", "Still", "Masons"]}, {"kind": "temple"}, {"join": False},
               {"halls": {"no_shop_room": True}}, {"halls": {}}, {"cfg": {"decor_on": False}}):
        got, notes, _p = slots(**kw)
        assert got == [] and "wait for one to finish" in notes[0], kw
        # three open, one ends this cycle: still two of two; with two open the start takes the freed slot
        assert slots(freeing=True, **kw)[0] == ["finish_project"], kw
        assert slots(n_open=2, freeing=True, **kw)[0] == ["start_project", "finish_project"], kw


SIEGE = r"""
local e = setmetatable({reqscript = function() return {} end, dfhack = {},
    xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end,
    df = {global = {world = {buildings = {all = {}, other = {WORKSHOP_ANY = {}}}}}}}, {__index = _G})
assert(load(..., 'ai-siege', 't', e))()
return e
"""


@lua_test("lua place_hall_shop: the middle of an empty workshop room; not where a level being dug will build, nor in a store")
def _():
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    S = lua.execute(SIEGE, (ROOT / "lua" / "ai-siege.lua").read_text(encoding="utf-8"))
    G = lua.execute(r"""local S = ...
        local G = {projects = {}, built = {}, busy = {}}
        local function key(x, y, z) return (z * 4096 + y) * 4096 + x end
        local inside = {}
        G.room = function(x, y) for i = x - 1, x + 1 do for j = y - 1, y + 1 do inside[key(i, j, 5)] = true end end
            inside[key(x, y + 2, 5)] = true end       -- a 3x3 room and its door
        S.tile = function(x, y, z) local i = inside[key(x, y, z)]
            return {shape = i and 'FLOOR' or 'WALL', walk = i or false, occupied = G.busy[x .. ',' .. y] or false} end
        S.gates = function() return {GATES = {inside = inside}, fort_anchor_starts = function() return {{x = 0, y = 0, z = 5}} end} end
        S.shop_context = function() local c = {taken = {}, rooms = {}, starts = {{x = 0, y = 0, z = 5}}}
            for _, p in ipairs(G.projects) do table.insert(p.kind == 'workshops' and c.rooms or c.taken, p.area) end return c end
        S.builder = function() return {load_projects = function() return {list = G.projects} end, anchor_of = function(p) return p.anchor end,
            cells_of = function(p, k) return p.cells and p.cells[k] or {} end,
            qf_try = function(mode, cells, z, ax, ay, dry) for _, c in ipairs(cells) do
                if not dry then table.insert(G.built, c.text .. '@' .. c.x .. ',' .. c.y .. ',' .. z) end end
                return true end} end
        return G""", S)
    fd = (ROOT / "lua" / "ai-feat-decor.lua").read_text(encoding="utf-8")
    hall_shop = lua.execute("""local src, S = ...
        local e = setmetatable({reqscript = function(n) return n == 'ai-siege' and S or {} end}, {__index = _G})
        assert(load(src, 'ai-feat-decor', 't', e))() return e""", fd, S).place_hall_shop
    add = lambda src: G.projects.__setitem__(len(G.projects) + 1, lua.eval(src))  # noqa: E731
    G.room(10, 10)
    G.room(20, 10)
    G.room(30, 10)
    assert hall_shop("Kiln", "ek", False).none is True, "no workshop hall at all"
    add("{kind = 'storage', phase = 'done', area = {x1 = 8, y1 = 8, x2 = 12, y2 = 12, z = 5}}")
    add("{kind = 'workshops', phase = 'done', area = {x1 = 18, y1 = 8, x2 = 32, y2 = 12, z = 5}}")
    add("{kind = 'workshops', phase = 'dig', z = 5, area = {x1 = 18, y1 = 8, x2 = 22, y2 = 12, z = 5}, anchor = {x = 20, y = 10}, "
        "cells = {build = {{x = 0, y = 0, text = 'wm'}}}}")
    r = hall_shop("Kiln", "ek", True)
    assert r.ok and (r.at.x, r.at.y, r.at.z) == (30, 10, 5) and len(G.built) == 0, dict(r.at)
    r = hall_shop("Kiln", "ek", False)
    assert r.ok and list(G.built.values()) == ["ek@30,10,5"], list(G.built.values())
    G.busy["30,10"] = True
    assert hall_shop("Kiln", "ek", False).none is True


@lua_test("lua shop_in_hall: each placed; one waiting to be built: no second; no room: not looked for again for three days, and the report says so")
def _():
    E, G = decor()
    E.place_hall_shop = LUA.eval("""function(G) return function(k, key, dry) G.asked = (G.asked or 0) + 1
        if G.full then return {ok = false, rejected = true, none = true, error = 'none'} end
        return {ok = true, at = {x = G.asked, y = 2, z = 3}} end end""")(G)
    act = lambda *shops, **kw: E.shop_in_hall(LUA.table_from({"shops": LUA.table_from(list(shops)), **kw}))  # noqa: E731
    r = act("Kiln", "Tanners")
    assert r.ok and [p.kind for p in r.placed.values()] == ["Kiln", "Tanners"]
    G.unbuilt = "Kiln"
    assert act("Kiln").waiting and act("Siege").ok is False and act().ok is False and G.asked == 2
    G.full = True
    assert act("Loom").ok is False and G.asked == 3 and E.section().no_shop_room is True
    assert act("Loom").ok is False and G.asked == 3
    G.tick, G.full = G.tick + 3 * DAY, False
    assert E.section().no_shop_room is None and act("Loom").ok


@test("a shop put in a hall and not built yet: no second one a day later when a slot is free (soap, looms and smelters were)")
def _():
    from features import f_decor
    m, now = NS(ext={"decor": {}}), 1000 * 1200
    act = lambda *shops, **kw: Proposal("soap", {"type": "start_project", "kind": "workshops", "shops": list(shops), **kw}, "", 5)  # noqa: E731
    f_decor.record({"type": "shop_in_hall", "shops": ["Ashery", "SoapMaker"]},
                   {"ok": True, "placed": [{"kind": "Ashery"}, {"kind": "SoapMaker"}]}, m, now)
    f_decor.record({"type": "shop_in_hall", "shops": ["Loom"]}, {"ok": False}, m, now)

    def left(days, shops, *ps, read=True):
        s = {"built_watch": {"n": 1, "list": [], **({"shops": shops} if shops else {})}} if read else {}
        ps, notes = list(ps), []
        f_decor.placed_filter(s, NS(memory=m, now=now + days * 1200, cfg={}), ps, notes)
        return [p.action["shops"] for p in ps], notes
    both = {"Ashery": 1, "SoapMaker": 1}
    got, notes = left(1, both, act("Ashery", "SoapMaker"), act("Loom"), act("Ashery", "Kiln"), act("SoapMaker", mood=True),
                      act("Ashery", "Still", added_shops=["Still"]))
    assert got == [["Loom"], ["Kiln"], ["SoapMaker"]] and "Ashery and SoapMaker" in notes[0], (got, notes)
    assert left(2, {"SoapMaker": 1}, act("Ashery"))[0] == [["Ashery"]], "gone or built: asked for as ever"
    assert left(3, None, act("SoapMaker"), read=False)[0] == [] and left(28, both, act("SoapMaker"))[0] == [["SoapMaker"]]
    assert m.ext["decor"]["placed"] == {}


if __name__ == "__main__":
    finish()
