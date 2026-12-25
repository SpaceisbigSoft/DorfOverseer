"""(0.110, package 1.11, second round) An empty bolt store filled fast, last year's hold on the felling let go, stone
for wood in old forts, trees farther out when none is near, posts of use, the leash and the orders apart.

    python tests/test_110_birds_round2.py
"""

from __future__ import annotations

import copy
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

import dfhack  # noqa: E402
import features  # noqa: E402
import planner_birds as PB  # noqa: E402
import planner_bolts as BO  # noqa: E402
import planner_tree as pt  # noqa: E402
import test_106_arrivals as TA  # noqa: E402
import test_106_wood as TW  # noqa: E402
import test_1091_birds as TB  # noqa: E402
import test_1091_tree_irritation as TT  # noqa: E402
import test_110_birds_answered as T1  # noqa: E402
from features import f_arrivals as FA  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_core import Proposal  # noqa: E402

CFG, bolt, booked = TB.CFG, T1.bolt, T1.booked
Y = 403200


# --- the bolts --------------------------------------------------------------------------------

@test("an empty store: wood up to one fill of the fight's bolts a year whatever the share, with 14 logs or 8 bones in the "
      "fort too; from half of the bolts on, the share again")
def _():
    full = booked(400, 60)                                                # the share is used up
    assert bolt(0, full, bars=0) == [], "60 lots this year are more than a fill"
    spent = booked(400, 4)
    spent.ext["bolt_wood"]["last"] = {"all": 0, "bolts": 90}
    assert bolt(0, spent, bars=0) == [("wooden_bolts", 10)] and bolt(260, spent, bars=0) == []
    assert bolt(0, spent, bars=0, wood=9) == [("wooden_bolts", 5)] and bolt(0, spent, bars=0, wood=4) == []
    assert bolt(0, bones=8, bars=0, wood=0) == [("bone_bolts", 8)] and bolt(260, bones=8, bars=0, wood=0) == []


@test("an order that goes past the fight's bolts makes no more than they lack: the range's share stays the range's")
def _():
    m = Memory()
    m.ext["bolt_practice"] = {"year": 254, "lots": 80}        # (0.112: eight a soldier)
    assert bolt(375, m) == [("metal_bolts", 1)] and bolt(400, m, bones=90) == []


@test("the wood book: an order done before the next report is counted, one in the report not twice, 300 open orders not again")
def _():
    m, now = Memory(), 254 * Y + 100
    s = {"date": {"year": 254, "tick": 100}, "orders": [{"id": i, "recipe": "wooden_bed", "amount_total": 2} for i in range(300)]}
    BO.note_wood(s, m)
    BO.note_wood(s, m)
    assert m.ext["bolt_wood"]["now"] == {"all": 600}, m.ext["bolt_wood"]["now"]
    act = {"type": "work_order", "recipe": "wooden_bolts", "amount": 3}
    FA._record(act, {"ok": True, "order_id": 900, "amount": 3}, m, now)
    FA._record(act, {"ok": False, "order_id": 901}, m, now)
    FA._record({**act, "recipe": "metal_bolts"}, {"ok": True, "order_id": 902}, m, now)
    assert m.ext["bolt_wood"]["now"] == {"all": 603, "bolts": 3}
    s["orders"].append({"id": 900, "recipe": "wooden_bolts", "amount_total": 3})
    BO.note_wood(s, m)
    assert m.ext["bolt_wood"]["now"] == {"all": 603, "bolts": 3}


# --- the trees --------------------------------------------------------------------------------

@test("a fort at the minimum, five years: its three trees a year do fall (last year's hold held them for ever)")
def _():
    m, felled = TT.memory(6), 0
    trees = 100
    for year in range(250, 255):
        for day in range(0, 330, 30):
            s = TT.state(counter=4000, trees=trees)
            s["date"].update(year=year, tick=day * 1200)
            got = TT.kept(s, m, dict(TT.FELL))
            if got:
                trees += got[0]["count"]
                felled += got[0]["count"]
    assert felled == 5 * PLANNER_CONFIG["tree_least_year"], felled


@test("three marks, two of them cut off by a beast: their room is given back in the same year, after the hold's week")
def _():
    m = TT.memory(6)
    look = lambda day, trees, open_: (lambda s: (s["date"].__setitem__("tick", day * 1200), TT.kept(s, m, dict(TT.FELL)))[1])(  # noqa: E731
        TT.state(counter=4000, trees=trees, wood={"near_open": open_}))
    assert look(10, 100, 0) and look(12, 100, 3) == [] and look(14, 101, 0) == []
    assert look(20, 101, 0) == [{"type": "fell_near", "count": 2}]


def spare(props, wood=60, usable=200, fuel=5, shops=None, orders=(), year=250, **cfg):
    s = TT.state(counter=1000, trees=50)
    s["date"]["year"], s["supplies"]["wood_reach"], s["supplies"]["fuel"] = year, wood, fuel
    s["dwarves"]["total"], s["stone_use"], s["orders"] = 100, {"usable": usable}, list(orders)
    s["buildings"].setdefault("workshops", {}).update(shops or {"Masons": 1, "Craftsdwarfs": 1})
    s["stocks"]["boulders"] = usable
    c, m = {**PLANNER_CONFIG, **cfg}, TT.memory(4)
    m.ext["tree"] = {}
    pt.note(s, m, c)
    p = [Proposal(rule, {"type": "work_order", "recipe": r, "amount": n}, "x", 3) for rule, r, n in props]
    pt.keep(s, features.context(s, m, c, {}, 100, {}), p, [])
    return [(x.action["recipe"], x.action["amount"]) for x in p]


@test("an old fort short of logs: tables, barrels and trinkets of stone, beds and bins of wood; not with stone short, wood in "
      "plenty, a mandate for wood, the stone one on order already, or switched off")
def _():
    want = [("buildtime", "wooden_table", 4), ("containers", "wooden_barrel", 5), ("trinket_orders", "wood_crafts", 5),
            ("furniture", "wooden_bed", 3), ("mandate", "wooden_chair", 1)]
    assert spare(want) == [("stone_table", 4), ("stone_large_pot", 5), ("stone_crafts", 5), ("wooden_bed", 3), ("wooden_chair", 1)], spare(want)
    was = [(r, n) for _x, r, n in want]
    assert spare(want, usable=10) == was and spare(want, wood=900) == was and spare(want, arrivals_birds_on=False) == was
    assert spare(want, tree_wood_spare_on=False) == was
    on = [{"id": 1, "recipe": "stone_table", "amount_left": 4, "amount_total": 4, "by_ai": True}]
    assert spare(want[:1], orders=on) == [], "not a second time"


@test("the charcoal burner leaves 30 logs; with no fuel at all two are burnt all the same")
def _():
    coal = [("fuel", "make_charcoal", 10)]
    assert spare(coal) == [("make_charcoal", 10)] and spare(coal, wood=34) == [("make_charcoal", 4)]
    assert spare(coal, wood=25) == [] and spare(coal, wood=25, fuel=0) == [("make_charcoal", 2)]
    assert spare(coal, wood=25, arrivals_birds_on=False) == [("make_charcoal", 10)]


@test("no tree near the fort: the two nearest beyond are marked, once logs are under half; not with an agitated bird about, "
      "an older bridge, or two marked already")
def _():
    def ask(birds=(), **w):
        s = TW.state(**{"near_trees": 0, "v": 2, **w})
        s["others_on_map"]["threats"] = list(birds)
        return TW.acts(TW.props(s)[0], "fell_near")
    assert ask() == [{"type": "fell_near", "count": 2, "wide": True}], ask()
    assert ask([TB.bird()]) == [] and ask(v=None) == [] and ask(wide_open=2) == [] and ask(wide_all=6) == [] and ask(near_open=1) == []
    assert ask(near_trees=5) == [{"type": "fell_near", "count": 3}]


@test("lua: fell_near wide takes a tree 90 tiles out and writes it down; tree_far leaves it, a builder's and the one a dwarf "
      "is stuck in, and lifts the rest")
def _():
    lua, _e, _w, feat = TW.fort()[:4]
    env = lua.eval("""function(feat) site = {}
      local e = setmetatable({}, {__index = _G})
      e.reqscript = function() return {site_get = function(k, d) return site[k] or d end, now_tick = function() return 5 end,
        site_put = function(k, v) site[k] = v return true end} end
      return e end""")(feat)
    lua.eval("function(text, e) assert(load(text, 'ai-feat-tree', 't', e))() end")(
        (ROOT / "lua/ai-feat-tree.lua").read_text(encoding="utf-8"), env)
    env.own_add(90, 1, 10, "wide")
    env.own_add(95, 1, 10, "site")
    assert len(list(env.own().keys())) == 2
    lua.execute("""local e = ...
      gone = {}
      local U = e.reqscript('ai-util')
      e.reqscript = function(n)
        if n == 'ai-util' then return U end
        if n == 'ai-feat-wood' then return {FAR_TILES = 75, spots = function() return {{x = 0, y = 0, z = 10}} end, dist = function(_, p) return p.x end,
          fell_jobs = function() return {{x = 80, y = 1, z = 10}, {x = 90, y = 1, z = 10}, {x = 95, y = 1, z = 10}, {x = 120, y = 1, z = 10}} end} end
        return {tile_class = function() return 1, 'surface' end} end
      e.dfhack = {units = {getCitizens = function() return {{mood = -1, pos = {x = 122, y = 2, z = 14}}} end}, maps = {getPlantAtTile = function(x) return x end},
        designations = {unmarkPlant = function(x) table.insert(gone, x) return true end}}""", env)
    assert env.far(lua.table()).unmarked == 1 and list(lua.globals().gone.values()) == [80], list(lua.globals().gone.values())


@test("lua: a wide look finds the tree past 40 tiles, the ordinary one doesn't")
def _():
    lua, _e, w, feat = TW.fort()[:4]
    w.dwarf(1, lua.table_from([]))
    TW.tree(lua, w, 95)
    near = TW.call(lua, feat.fell_near, count=1, dry_run=True)
    wide = TW.call(lua, feat.fell_near, count=1, dry_run=True, wide=True)
    TW.call(lua, feat.fell_near, count=1, wide=True)
    w.job(95, 5)
    r = feat.report()
    assert r.far_open == 1 and r.wide_open == 0, "no record of it here: somebody else's"
    assert not near.ok and wide.ok and wide.nearest > 40, (near.error, wide.error)


# --- the posts --------------------------------------------------------------------------------

@test("one bird on a dwarf, two in the air: the kill order names the one; veterans stand where it struck, and go at it only when no place is known")
def _():
    a, b = TB.bird(), TB.bird(i=18972)
    hit = [TB.field(a, attacking=True), TB.field(b)]
    p, _n = TB.wild_rule(T1.out_there([TB.sq(200, 9, 10.0, 90.0, 9)], [a, b], hit))
    assert [x.action["kill"] for x in p] == [[18971]], p
    vets = [TB.sq(203, 10, 116.0)]
    p, _n = TB.wild_rule(T1.out_there(vets, [a, b], [TB.field(a, **TB.HIT), hit[1]]))
    assert [(x.action["type"], x.action.get("x")) for x in p] == [("squad_station", 112)], p
    p, _n = TB.wild_rule(T1.out_there(vets, [a, b], hit))
    assert [x.action["kill"] for x in p] == [[18971]], "no place known and a dwarf in its claws: at that one"


@test("a bird that struck and is 40 tiles off again: the kill order is no longer held for it, a post is; near still, both are")
def _():
    far, near = (TB.fort([], [TB.bird(d=d)]) for d in (40, 20))
    assert not PB.near_bird(far, CFG, {18971}, True) and PB.near_bird(far, CFG) and PB.near_bird(near, CFG, {18971}, True)
    assert PB.near_bird(far, TB.WAS, {18971}, True), "switched off: as before"


def shooting(held):
    """The crossbow squad 200 on its post at the work, with so many loaded crossbows left."""
    m, q = Memory(), TB.sq(200, 9, 10.0, 90.0, 9)
    s = T1.out_there([q, TB.sq(203, 10, 116.0)], [TB.bird(d=45)])
    [p] = [p for p in T1.plan(s, m, CFG)[0] if p.rule == "wild_hunt"]
    TB.sent(m, p, s)
    at = {k: p.action[k] for k in "xyz"}
    q = dict(TB.sq(200, 9, 10.0, 90.0, held), ai_orders=1, orders=1, stationed=at)
    s = T1.out_there([q, TB.sq(203, 10, 116.0)], [TB.bird(d=45)])
    s["date"]["tick"] += 700
    props = T1.plan(s, m, CFG)[0]
    return [(p.rule, p.action["squad_id"]) for p in props if p.rule in ("wild_hunt", "squad_recall")]


@test("a crossbow squad on its post with its bolts shot is called home and the veterans take its place; two left: it stays")
def _():
    assert shooting(2) == [], shooting(2)
    assert sorted(shooting(1)) == [("squad_recall", 200), ("wild_hunt", 203)], shooting(1)


@test("a post on a terrace twelve levels under the work is no guard of it")
def _():
    m = Memory()
    squads = TB.on_post(m)                                                # x112 y101 z169
    here = {**T1.SITE, "x": 112, "y": 101}
    assert T1.orders(T1.out_there(squads, [TB.bird(d=45)], sites=[{**here, "z": 169}]), m) == []
    assert T1.orders(T1.out_there(squads, [TB.bird(d=45)], sites=[{**here, "z": 157}]), m) == [("squad_station", 206, 112)]


# --- the leash --------------------------------------------------------------------------------

@test("the birds' burrow let go because people went thirsty in it: the fort's own leash is not drawn in its place, for a week")
def _():
    now = 254 * Y + 50000
    s = TA.st(a=TA.arr(leash={"on": False, "v": 2}), pop=90, year=254)
    book = {"birds_rest": {"at": now - 1200, "why": "3 let out of it thirsty"}}
    assert "thirsty" in FA.leash_stop(s, TA.CFG, book) and FA.leash_stop(s, {**TA.CFG, "arrivals_birds_on": False}, book) == ""
    assert "thirsty" in FA.leash_stop(s, TA.CFG, {"leash_rest": book["birds_rest"]}, True)
    old = {"at": now - 8 * 1200, "why": "x"}
    assert FA.leash_stop(s, TA.CFG, {"birds_rest": old}) == "" and FA.leash_stop(s, TA.CFG, {"leash_rest": old}, True) == ""


@test("config.json: a false with the old example's words is taken as copied, one without as meant; both are said once a year")
def _():
    was = dfhack.CONFIG_PATH
    old = "true = the work leash in this fort: civilians' work outside stays within 40 tiles"
    try:
        with tempfile.TemporaryDirectory() as d:
            dfhack.CONFIG_PATH = Path(d) / "config.json"

            def read(**kw):
                dfhack.CONFIG_PATH.write_text(json.dumps(kw), encoding="utf-8")
                return FA._own_word({"arrivals_leash_on": True, "arrivals_birds_on": True})
            copied, meant = read(arrivals_leash_on=False, _arrivals_leash_on=old), read(arrivals_leash_on=False)
            new = json.loads((ROOT / "config.example.json").read_text(encoding="utf-8"))["_arrivals_leash_on"]
            assert read(arrivals_leash_on=False, _arrivals_leash_on=new)["arrivals_leash_on"] is False
            assert FA.leash_asked(copied) and not FA.leash_asked(meant) and FA.leash_asked(read())
            assert not FA.leash_asked({**copied, "arrivals_birds_on": False}), "switched off: off, as ever"
            for cfg, word in ((copied, "leash is on"), (meant, "leash is off")):
                m, s = Memory(), {"date": {"year": 254, "tick": 5}}
                assert [word in x for x in FA._leash_said(s, m, cfg)] == [True] and FA._leash_said(s, m, cfg) == []
            assert FA._leash_said(s, Memory(), read()) == []
    finally:
        dfhack.CONFIG_PATH = was


def guarded(tick=1000):
    L, W, unit = TA.world(tick)
    L.eval(T1.SQUADS)(W)
    man = unit(id=1, citizen=True, squad=4, x=110, y=149, z=170)
    man.military.squad_position = 0
    W.arm()
    return L, W, unit, man


@test("lua: a soldier in the leash who is given an order is out of it within one look (50 ticks)")
def _():
    L, W, unit, man = guarded()
    T1.leashed(L, W, guard=True, soldiers=True)
    assert len(man.burrows) == 1
    W.run(1100)
    W.squads[4].orders[1] = 7
    W.run(1160)
    assert len(man.burrows) == 0


@test("lua: a leashed soldier let out for a recall is out and not taken in again at the next look; cut off for two days: let out")
def _():
    L, W, unit, man = guarded()
    T1.leashed(L, W, guard=True, soldiers=True)
    K = L.execute("local W = ...; for i = 1, 60 do local n, v = debug.getupvalue(W.F.logs_near, i); if n == 'K' then return v end end; "
                  "local n, v = debug.getupvalue(W.F.logs_near, 1); return v.K", W)
    assert K.free_from_leash(L.table(man)) == 1 and len(man.burrows) == 0
    W.run(1900)
    assert len(man.burrows) == 0, "left alone"
    W.run(4000)
    assert len(man.burrows) == 1
    W.env.dfhack.burrows.isAssignedTile = L.eval("function() return false end")
    W.run(7000)
    assert len(man.burrows) == 0 and TA.rep(W).leash.stranded == 1


@test("lua: birds come while the leash stands already: those at work far out are called in then too")
def _():
    L, W, unit = TA.world(1000)
    W.arm()
    T1.leashed(L, W, guard=True)
    kid = unit(id=3, citizen=True, isChild=True, x=250, y=149, z=170, busy=True)
    assert T1.leashed(L, W, guard=True, soldiers=True).called_in == 1 and kid.job.current_job is None
    kid.job.current_job = L.table_from({"job_type": 1, "pos": kid.pos})
    assert T1.leashed(L, W, guard=True, soldiers=True).called_in is None, "the same again: nobody is disturbed"


@test("lua: halted, and the burrow can't be let go: the leash stays on record and is let go at a later look")
def _():
    L, W, unit = TA.world(1000)
    man = unit(id=1, citizen=True, x=110, y=149, z=170)
    W.arm()
    T1.leashed(L, W, guard=True)
    L.eval("function(W) W.real = W.N.set; W.N.set = function(on, ...) if not on then return {ok = false, error = 'no'} end return W.real(on, ...) end end")(W)
    W.halted = True
    W.run(1300)
    assert len(man.burrows) == 1 and TA.rep(W).leash.let_go_failed == "no"
    L.eval("function(W) W.N.set = W.real end")(W)
    W.run(1500)
    assert len(man.burrows) == 0 and TA.rep(W).leash.let_go is not None


if __name__ == "__main__":
    finish()
