"""(0.110, package 1.11) Birds answered: the leash's guard and its soldiers, escorts for hunts, loaded shooters only,
bolts and trees by budget, the woodcutters' two thresholds.

    python tests/test_110_birds_answered.py
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

import planner_birds as PB  # noqa: E402
import planner_bolts as BO  # noqa: E402
import test_1091_birds as TB  # noqa: E402
import test_106_arrivals as TA  # noqa: E402
import test_106_wood as TW  # noqa: E402
from effects import birds_answered as EF  # noqa: E402
from features import f_arrivals as FA, f_wood as FW  # noqa: E402
from planner import Memory, PLANNER_CONFIG, plan  # noqa: E402
from planner_core import abs_tick  # noqa: E402

CFG, WAS = TB.CFG, TB.WAS
SITE = {"x": 170, "y": 60, "z": 161, "n": 4, "d": 70}


def out_there(squads, birds, wild=(), sites=(SITE,), **kw):
    s = TB.fort(squads, birds, wild, **kw)
    s["arrivals"] = TA.arr(work=[dict(r) for r in sites], leash={"on": False, "v": 2})
    return s


def orders(s, m=None, cfg=CFG):
    return [(p.action["type"], p.action["squad_id"], p.action.get("x")) for p in plan(s, m or Memory(), cfg)[0]
            if p.rule == "wild_hunt"]


# --- posts and escorts ------------------------------------------------------------------------

@test("a bird in the air: no squad runs after it; the loaded crossbows stand by the four at work 70 tiles out, without "
      "them the veterans; nobody out, nobody sent; before: the kill order")
def _():
    b = TB.bird()
    strong = [TB.sq(200, 9, 10.0, 90.0, 9), TB.sq(203, 10, 116.0)]
    s = out_there(strong, [b], [TB.field(b)])
    assert orders(s) == [("squad_station", 200, 170)], orders(s)
    was = TB.wild_rule(copy.deepcopy(s), cfg=WAS, muster=False)[0]
    assert [(x.action["type"], x.action["squad_id"]) for x in was] == [("squad_orders", 200)], was
    assert orders(out_there(TB.b255(), [b], [TB.field(b)])) == [("squad_station", 203, 170)]
    for sites in ((), ({**SITE, "n": 1},)):
        assert orders(out_there(strong, [b], [TB.field(b)], sites)) == [], sites


@test("the birds 45 tiles off (no row of the field watch): a squad stands by the work all the same; with none within 60 "
      "nobody, nor with a goblin about, nor against the Rules' never")
def _():
    s = out_there(TB.b255(), [TB.bird(d=45)])
    assert orders(s) == [("squad_station", 203, 170)] and orders(s, cfg=WAS) == [], orders(s)
    assert orders(out_there(TB.b255(), [TB.bird(d=80)])) == []
    assert orders(out_there(TB.b255(), [TB.bird(d=45), dict(TB.GOB)])) == []
    s["settings"]["attack_policy"] = "never"
    assert orders(s) == []


@test("the squad goes with them: it stays while they work there, a second goes to a second place, and with two out the one "
      "whose people have left moves on, not before its 600 ticks")
def _():
    m, b = Memory(), TB.bird(d=45)
    squads = TB.on_post(m)                                              # 203 at x112
    here, far, far2 = {**SITE, "x": 114, "y": 104, "z": 169}, SITE, {**SITE, "x": 30, "y": 200}
    assert orders(out_there(squads, [b], sites=[here]), m) == []
    assert orders(out_there(squads, [b], sites=[here, far]), m)[0][:2] == ("squad_station", 206)
    one = dict(CFG, wild_flier_posts=1)
    s = out_there(squads, [b], sites=[far2])
    assert orders(s, m, one) == [], "just posted"
    s["date"]["tick"] += 700
    assert orders(s, m, one) == [("squad_station", 203, 30)], orders(s, m, one)


@test("a bird on a dwarf: strong loaded shooters get the kill order; a crossbow squad too weak or without bolts stays in")
def _():
    b = TB.bird()
    hit = [TB.field(b, **TB.HIT)]
    p, _n = TB.wild_rule(out_there([TB.sq(200, 9, 10.0, 90.0, 9)], [b], hit))
    assert [x.action["type"] for x in p] == ["squad_orders"]
    weak = [TB.sq(192, 10, 17.2), TB.sq(200, 7, 4.0, 23.4, 5)]
    p, n = TB.wild_rule(out_there(weak, [b], hit))
    assert p == [] and any("too few loaded" in x for x in n), (p, n)
    assert [x.action["squad_id"] for x in TB.wild_rule(out_there(weak, [b], hit), cfg=WAS)[0]] == [200]


@test("no hunting party after a bird (73 in the night of 24 Dec); after a flying beast that is no animal as before")
def _():
    s = TB.fort(TB.b255(), [TB.bird()])
    assert PB.not_hunted(s, {"id": 18971, "flier": True}, CFG) and not PB.not_hunted(s, {"id": 18971, "flier": True}, WAS)
    assert not PB.not_hunted(s, {"id": 5, "flier": True, "size": 20000}, CFG)
    assert not PB.not_hunted(s, {"id": 6, "flier": True, "size": 900000, "why": "hostile_wild"}, CFG)


# --- the leash --------------------------------------------------------------------------------

@test("the leash's action: the guard always, the soldiers while agitated wildlife is about; a bridge that knows neither gets "
      "the old one; switched off, exactly the old one")
def _():
    sparrow = {"id": 5, "agitated": True, "flier": True, "animal": True, "layer": "upper_levels"}
    go = lambda leash, rows=(), **cfg: TA.run(TA.st(a=TA.arr(leash=leash), pop=90, others_on_map={"threats": list(rows)}),  # noqa: E731
                                              cfg={**TA.CFG, **cfg})[0][0]
    old = {"type": "arrivals_leash", "on": True, "radius": 40, "wood": False}
    new = {"on": False, "v": 2}
    assert go(new) == {**old, "guard": True} and go({"on": False}) == old
    assert go(new, [sparrow]) == {**old, "guard": True, "soldiers": True}
    assert go(new, [sparrow], arrivals_birds_on=False, arrivals_leash_own=True) == old
    assert TA.run(TA.st(a=TA.arr(leash=new), pop=90), cfg={**TA.CFG, "arrivals_birds_on": False})[0] == []
    now = 253 * 403200 + 50000
    near = {"on": True, "radius": 40, "far": []}
    held = {"on": True, "radius": 40, "wood": False, "tick": now, "v": 2, "guard": True}
    assert TA.run(TA.st(near=near, a=TA.arr(leash=held), pop=90))[0] == []
    a, _n = TA.run(TA.st(near=near, a=TA.arr(leash=held), pop=90, others_on_map={"threats": [sparrow]}))
    assert a and a[0]["soldiers"] is True, "birds come while it is on: the soldiers at once"
    kept = {**held, "soldiers": True}
    assert TA.run(TA.st(near=near, a=TA.arr(leash=kept), pop=90))[0] == [], "gone: at the next look over it"


@test("where the felling has angered the wild the leash is 30 tiles, never as narrow as the danger's 25")
def _():
    m = Memory()
    m.ext["tree"] = {"warn": True}
    assert FA.leash_radius(TA.CFG, m) == 30 and FA.leash_radius(TA.CFG, Memory()) == 40
    assert FA.leash_radius({**TA.CFG, "arrivals_birds_on": False}, m) == 40
    assert FA.leash_radius({**TA.CFG, "arrivals_leash_angry_radius": 10}, m) == 26


SQUADS = """function(W) local q = {[4] = {orders = {}, positions = {[0] = {orders = {}}}}, [5] = {orders = {1}, positions = {}}}
  W.squads = q; W.env.df.squad = {find = function(i) return q[i] end} end"""


def leashed(L, W, **kw):
    r = W.F.FEATURE.actions.arrivals_leash(L.table_from({"on": True, "radius": 40, **kw}))
    assert r.ok, r.error
    return r


@test("lua: soldiers with no orders in the leash, their far jobs dropped; one under orders not; out within 200 ticks of an "
      "order and all of them with the leash; without the flag none")
def _():
    L, W, unit = TA.world(1000)
    L.eval(SQUADS)(W)
    idle, busy = (unit(id=i, citizen=True, squad=q, x=250, y=149, z=170, busy=True) for i, q in ((1, 4), (2, 5)))
    kid = unit(id=3, citizen=True, isChild=True, x=250, y=149, z=170, busy=True)
    for u in (idle, busy):
        u.military.squad_position = 0
    W.arm()
    leashed(L, W, guard=True)
    assert len(idle.burrows) == 0 and kid.job.current_job is not None
    W.F.FEATURE.actions.arrivals_leash(L.table_from({"on": False}))
    r = leashed(L, W, guard=True, soldiers=True)
    assert (len(idle.burrows), len(busy.burrows), len(kid.burrows)) == (1, 0, 1) and r.soldiers == 1 and r.called_in == 1
    assert kid.job.current_job is None
    leash = TA.rep(W).leash
    assert leash.v == 2 and leash.soldiers and leash.off_duty == 1 and leash.guard
    W.squads[4].orders[1] = 7
    W.run(1300)
    assert len(idle.burrows) == 0
    W.squads[4].orders[1] = None
    W.run(1500)
    assert len(idle.burrows) == 1
    W.F.FEATURE.actions.arrivals_leash(L.table_from({"on": False}))
    assert len(idle.burrows) == 0 and len(kid.burrows) == 0


@test("lua: a member still past the burrow after two days is let out and counted; one who came home, or without the guard, not")
def _():
    for guard in (True, False):
        L, W, unit = TA.world(1000)
        out, back = (unit(id=i, citizen=True, x=280, y=149, z=170) for i in (1, 2))
        W.env.dfhack.burrows.isAssignedTile = L.eval("function(W) return function(_, p) "
                                                     "return W.tiles[p.x .. ',' .. p.y .. ',' .. p.z] or p.z < 160 end end")(W)
        W.arm()
        leashed(L, W, guard=guard)
        W.run(2400)
        W.home(back)
        W.run(4000)
        assert (len(out.burrows), len(back.burrows)) == ((0, 1) if guard else (1, 1)), guard
        assert TA.rep(W).leash.stranded == (1 if guard else None)


@test("lua: where they work outside: places 12 tiles out and more, the fullest first; no soldiers, no idlers, nobody in the air")
def _():
    L, W, unit = TA.world(1000)
    W.env.dfhack.maps.getWalkableGroup = L.eval("function(p) return p.x == 60 and 0 or 1 end")
    for i, (x, busy, squad) in enumerate([(200, True, None), (205, True, None), (210, True, None), (30, True, None), (112, True, None),
                                          (260, False, None), (280, True, 4), (60, True, None)]):
        unit(id=i + 1, citizen=True, x=x, y=149, z=170, busy=busy, squad=squad)
    from lua_modules_util import LUA_DIR
    assert "K.work_sites" in (LUA_DIR / "ai-feat-arrivals.lua").read_text(encoding="utf-8")
    B = L.eval("function(W) W.env.__b = true end")
    B(W)
    sites = L.execute("local W = ...; for i = 1, 60 do local n, v = debug.getupvalue(W.F.logs_near, i); if n == '_ENV' then "
                      "n, v = 'K', nil end; if n == 'K' and v then return v.work_sites() end end; "
                      "local n, v = debug.getupvalue(W.F.logs_near, 1); return v.work_sites()", W)
    got = [(r.x, r.n, r.d) for r in sites.values()]
    assert got == [(200, 3, 92), (30, 1, 78)], got


# --- the bolts --------------------------------------------------------------------------------

def bolt(have, m=None, wood=200, bones=0, bars=60, cfg=CFG, year=254, **gear):
    s = copy.deepcopy(TB.BASE)
    s["date"]["year"], s["orders"] = year, []
    s["buildings"].setdefault("workshops", {}).update(Craftsdwarfs=1, Bowyers=1)
    s.setdefault("needs", {})["bones"] = bones
    s["military"]["squads"] = [{"id": 200, "members": 10, "ai_uniform": TB.BOWS}]
    g = {"bolts": have, "bars": {"IRON": bars}, "forges": 1, "weapon_gaps": 0, "armed": 50, "soldiers": 50, **gear}
    s["military"]["gear"] = g
    p = []
    BO.bolts_order(s, g, cfg, p, m or Memory(), 10, 500, True, wood)
    return [(x.action["recipe"], x.action["amount"]) for x in p]


def booked(every, bolts, year=254):
    m = Memory()
    m.ext["bolt_wood"] = {"year": year, "now": {"all": every, "bolts": bolts}, "ids": []}
    return m


@test("bone first, then metal, wood last; a soldier without a weapon: metal after wood; before: metal, or wood")
def _():
    assert bolt(100, bones=50) == [("bone_bolts", 10)] and bolt(100) == [("metal_bolts", 10)]
    assert bolt(150, bars=0) == [("wooden_bolts", 3)], "three lots a year whatever the share"
    assert bolt(100, booked(200, 10), weapon_gaps=2) == [("wooden_bolts", 10)]
    assert bolt(100, booked(200, 60), weapon_gaps=2) == [("metal_bolts", 10)]
    assert bolt(100, weapon_gaps=2, cfg=WAS) == [("wooden_bolts", 10)]


@test("A, year 255 (315 of 390 logs ordered were bolts): under 15% now, whatever is asked for; with nothing else none is made")
def _():
    m, made, other = Memory(), 0, 75
    s = {"date": {"year": 255, "tick": 100}, "orders": [{"id": 1, "recipe": "wooden_barrel", "amount_total": other},
                                                        {"id": 2, "recipe": "stone_door", "amount_total": 50}]}
    BO.note_wood(s, m)
    for i in range(30):
        got = bolt(150, m, bars=0, year=255)
        if not got:
            break
        made += got[0][1]
        s["orders"].append({"id": 10 + i, "recipe": "wooden_bolts", "amount_total": got[0][1]})
        BO.note_wood(s, m)
        BO.note_wood(s, m)                                                # seen again: counted once
    assert got == [] and 3 <= made and made / (made + other) < 0.15 and abs(BO.wood_share(m) - made / (made + other)) < 1e-9, made
    s["date"]["year"], s["orders"] = 256, []
    BO.note_wood(s, m)
    assert m.ext["bolt_wood"]["last"]["all"] == made + other and m.ext["bolt_wood"]["now"] == {}


@test("the range: ten bolts a soldier, the rest for the fight; eight lots a soldier a year made for it, of bone and wood; nearly "
      "out: metal down to five bars")
def _():
    s = copy.deepcopy(TB.BASE)
    s["military"]["squads"] = [{"id": 200, "members": 10, "ammo": {"wanted": 500, "reserve": 250, "raises": True}}]
    cut = lambda cfg: (lambda p: (BO.reserve_split(s, cfg, p), [x.action["reserve"] for x in p])[1])([])  # noqa: E731
    assert cut(CFG) == [400] and cut(WAS) == []
    assert bolt(420, bones=50) == [("bone_bolts", 4)] and bolt(420, booked(1000, 0)) == [("wooden_bolts", 4)]
    m = Memory()
    act = {"type": "work_order", "recipe": "wooden_bolts", "amount": 78, "practice": True}     # (0.114: a lot of bone is 5 bolts, a fifth of one)
    BO.record_practice(act, {"ok": True}, m, 254 * 403200 + 5)
    assert bolt(420, m, bones=50) == [("bone_bolts", 2)]
    BO.record_practice(act, {"ok": True}, m, 254 * 403200 + 5)
    assert bolt(420, m, bones=50) == [] and bolt(420, m, bones=50, year=255) == [("bone_bolts", 4)]
    assert bolt(50, bars=9) == [("metal_bolts", 4)] and bolt(50, bars=9, cfg=WAS) == [("wooden_bolts", 10)]


# --- the woodcutters --------------------------------------------------------------------------

def focus_year(**cfg):
    """A year in which every mark is felled within three days and the next made two days later."""
    c, m, on, turns = {**PLANNER_CONFIG, **cfg}, Memory(), False, []
    from types import SimpleNamespace
    for day in range(0, 330):
        s = TW.state(0, open=3 if day % 5 < 3 else 0, focus=1 if on else 0, trees_removed=day,
                     cutters=[{"id": 5, "axe": True, "focus": on}])
        s["date"]["tick"], s["wall_time"] = day * 1200, 1000.0 + day * 400
        s["supplies"]["wood_reach"] = 14
        FW.note_cycle(s, m, c)
        p = []
        wood, floor = TW.wood_need(s, 7, c)
        FW._focus(s, SimpleNamespace(cfg=c, memory=m), s["wood"], floor - wood, floor, wood, p, [])
        if p and p[-1].action["on"] is not on:
            on = p[-1].action["on"]
            FW.record(p[-1].action, {"ok": True}, m, abs_tick(s))
            turns.append(day)
    return turns


@test("the woodcutters: with a mark gone for two days in five the old rule turned over a hundred times a year; now it stays on")
def _():
    was, now = focus_year(arrivals_birds_on=False), focus_year()
    assert len(was) > 50 and len(now) <= 2, (len(was), now)


@test("on under three quarters of the floor, off after five days without a mark, and not on again for 28 days but at a third")
def _():
    c, now = PLANNER_CONFIG, 254 * 403200
    s = {"date": {"year": 254, "tick": 0}}
    look = lambda e, on, marked, wood, day=0: (s["date"].__setitem__("tick", day * 1200),  # noqa: E731
                                              FW._steady(s, c, e, on, marked, 100 - wood, 100, wood))[1]
    assert look({}, False, 3, 80) == (3, 0) and look({}, False, 3, 74) == (3, 26)
    e = {}
    assert look(e, True, 0, 50)[0] == 1 and look(e, True, 0, 50, 4)[0] == 1 and look(e, True, 0, 50, 5)[0] == 0
    e = {"focus_off": now}
    assert look(e, False, 3, 50, 20)[1] == 0 and look(e, False, 3, 30, 20)[1] == 70 and look(e, False, 3, 50, 29)[1] == 50


# --- the marks far out, the effects --------------------------------------------------------------

@test("marks far from the fort are lifted, not in a mood's days nor by a bridge that can't")
def _():
    import test_1091_tree_irritation as TT
    asked = lambda s, **c: [x.action for x in TT.run(s, TT.memory(), **c)[0] if x.rule == "tree_far"]  # noqa: E731
    s = TT.state(wood={"far_open": 4}, v=2)
    assert asked(s) == [{"type": "tree_far"}] and asked(s, arrivals_birds_on=False) == []
    assert asked(TT.state(wood={"far_open": 0}, v=2)) == [] and asked(TT.state(wood={"far_open": 4})) == []
    assert asked({**s, "moods": {"list": [{"unit_id": 1}]}}) == []


@test("lua: tree_far lifts the surface marks past 75 tiles; one being cut, one near, one in a cavern stay; refused in a mood")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    L = LuaRuntime(unpack_returned_tuples=True)
    L.execute("""gone = {}; mood = -1
      site = {}
      reqscript = function(n)
        if n == 'ai-util' then return {site_get = function(k, d) return site[k] or d end, site_put = function(k, v) site[k] = v return true end,
          now_tick = function() return 1000 end} end
        if n == 'ai-feat-wood' then return {FAR_TILES = 75, spots = function() return {{x = 0, y = 0, z = 10}} end,
          dist = function(sp, p) return p.x end,
          fell_jobs = function() return {{x = 80, y = 1, z = 10}, {x = 90, y = 1, z = 10, taken = true}, {x = 20, y = 1, z = 10}, {x = 99, y = 1, z = 1}} end} end
        return {tile_class = function(x, y, z) return 1, z == 10 and 'surface' or 'cavern' end} end
      dfhack = {units = {getCitizens = function() return {{mood = mood, pos = {x = 1, y = 1, z = 10}}} end}, maps = {getPlantAtTile = function(x) return x end},
        designations = {unmarkPlant = function(x) table.insert(gone, x) return true end}}""")
    L.execute((ROOT / "lua/ai-feat-tree.lua").read_text(encoding="utf-8"))
    far = L.globals().FEATURE.actions.tree_far
    assert far(L.table_from({"dry_run": True})).unmarked == 1 and list(L.globals().gone.values()) == []
    assert far(L.table()).unmarked == 1 and list(L.globals().gone.values()) == [80]
    L.execute("mood = 0")
    assert far(L.table()).rejected


@test("the effects file: every check and measure answers None on an empty report, and the right word on a real one")
def _():
    for e in EF.EFFECTS:
        assert e["check"]({}, {}, {}, {}) is None, e["what"]
    for x in EF.MEASURES:
        assert x["read"]({}) is None, x["name"]
    assert EF.SWITCH in PLANNER_CONFIG and PLANNER_CONFIG[EF.SWITCH] is True
    by = {e["what"]: e["check"] for e in EF.EFFECTS}
    st = by["the squad stands where it was sent"]
    act = {"squad_id": 3, "x": 1, "y": 2, "z": 3}
    q = lambda at: {"military": {"squads": [{"id": 3, "stationed": at}]}}  # noqa: E731
    assert st({}, q({"x": 1, "y": 2, "z": 3}), act, {}) is True and st({}, q({"x": 9, "y": 2, "z": 3}), act, {}) is False
    lea = by["the work leash holds the outdoor work"]
    assert lea({}, {"arrivals": {"leash": {"on": True}}}, {}, {}) is True and lea({}, {"arrivals": {"leash": {"failed": "x"}}}, {}, {}) is False
    json.dumps([e["what"] for e in EF.EFFECTS])


if __name__ == "__main__":
    finish()
