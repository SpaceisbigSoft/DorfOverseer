"""(0.109.1) What the night of 24 Dec showed of the people: false recoveries, a second
newcomer hold on the heels of the first, strangers' bodies kept as the fort's own, a
merchant of the home civ called a werebeast visitor, and one booze for years.

    python tests/test_1091_society.py
"""

from __future__ import annotations

import copy
import json
import sys
from dataclasses import asdict
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import test, finish, need_lua  # noqa: E402

from planner import PLANNER_CONFIG as CFG, Memory, plan  # noqa: E402
import planner_booze as B  # noqa: E402
import planner_growth as G  # noqa: E402
import planner_recovery as R  # noqa: E402
import planner_threats as T  # noqa: E402
import planner_welfare as W  # noqa: E402

DAY, YEAR = 1200, 403200


# --- 1. recovery ------------------------------------------------------------------------

def day(d, on_map, stale, away=None):
    dw = {"total": on_map}
    if away is not None:
        dw["away"] = away
    return {"settings": {"traits": {}}, "dwarves": dw, "date": {"year": 254 + d // 336, "tick": d % 336 * DAY},
            "missions": {"squads": [{"id": 1, "away": stale}]}}


def raids(live):
    """106 citizens, 27 of them out on days 10-21 and 30-42; the missions section a cached
    copy, two days late both ways."""
    m, notes = Memory(), []
    for d in range(120):
        def out(x):
            return 27 if 10 <= x < 22 or 30 <= x < 43 else 0
        R.note_recovery(day(d, 106 - out(d), out(d - 2), out(d) if live else None), m, CFG, notes)
    return m, notes


@test("1. a squad of 27 of 106 leaves and comes home, twice: no recovery, no false high, nobody counted as a newcomer")
def _():
    m, notes = raids(True)
    assert not notes and m.recovery["peak"] == 106 and "last_rise" not in m.recovery, (notes, m.recovery)


@test("1. an older bridge (the late missions section alone): the fall lasts two days, so no recovery either")
def _():
    m, notes = raids(False)
    assert m.recovery["peak"] == 133 and not notes, (notes, m.recovery["peak"])


@test("1. a real fall by a third begins the recovery after 14 days; under the floor at once")
def _():
    m, notes = Memory(), []
    for d in range(5):
        R.note_recovery(day(d, 100, 0, 0), m, CFG, notes)
    for d in range(5, 19):
        R.note_recovery(day(d, 60, 0, 0), m, CFG, notes)
    assert not R.in_recovery(m)
    R.note_recovery(day(19, 60, 0, 0), m, CFG, notes)
    assert "fell from 100 to 60" in R.in_recovery(m)["why"]
    m = Memory()
    for d in range(5):
        R.note_recovery(day(d, 100, 0, 0), m, CFG, notes)
    R.note_recovery(day(5, 20, 0, 0), m, CFG, notes)
    assert R.in_recovery(m)


# --- 2. the newcomer hold -----------------------------------------------------------------

def moody(d, unhappy, pop=47, away=0):
    s = {"settings": {"traits": {}, "set_pop_cap": True, "fort_goal": "expand"}, "date": {"year": 255 + d // 336, "tick": d % 336 * DAY},
         "dwarves": {"total": pop, "away": away, "stress": {"unhappy": unhappy, "content": pop - unhappy}},
         "stocks": {"drink": pop * 30, "prepared_meals": pop * 20}, "society": {"pop_cap": 100},
         "buildings": {"other": {"Bed": 200}}, "farms": {"plots": 5}}
    return s


def held_days(shares, pop=47):
    m, days = Memory(), 0
    for d, n in enumerate(shares):
        s = moody(d, n, pop)
        days += bool(G.strain_hold(s, m, CFG, True, None, write=True))
    return m, days


@test("2. C: 168 days held for unhappiness, a dip just under the line (19.1%) for a few days: no second hold")
def _():
    m, first = held_days([12] * 200)                       # 25.5%
    assert 160 <= first <= 200 and m.pop_cap_hold.get("unhappy_spent"), (first, m.pop_cap_hold)
    m, days = held_days([12] * 200 + [9] * 10 + [12] * 200)
    assert days <= first + 15, (first, days)


@test("2. a fort well under the line for 28 days got over it: unhappiness may hold again")
def _():
    m, _d = held_days([12] * 200 + [2] * 27)
    assert m.pop_cap_hold.get("unhappy_spent")
    m, _d = held_days([12] * 200 + [2] * 30)
    assert not m.pop_cap_hold.get("unhappy_spent")
    m, days = held_days([12] * 200 + [2] * 40 + [12] * 60)
    assert G.strain_hold(moody(301, 12), m, CFG, True)


@test("2. the share is of the whole fort: 18 unhappy of 79 at home, 27 on a raid (17%, not 23%) hold nobody out")
def _():
    assert any("unhappy" in w for w in G.fort_strain(moody(0, 18, 79), CFG))
    assert not G.fort_strain(moody(0, 18, 79, away=27), CFG)


# --- 3. strangers' bodies -------------------------------------------------------------------

@test("3. a wild cougar man's body with DF's BURY flag is a stranger's (was: 'own_dead', left to rot); the fort's own keep theirs")
def _():
    need_lua()
    import test_r2_h6 as H
    lua, env = H.util_env()
    ctx = env.forbid_context()

    def body(race, unit, kind="CORPSE"):
        it = env.item(kind, race, unit)
        it.flags.dead_dwarf = True
        return it
    for unit in (40, 999):                                  # another civ's; its unit gone, no figure
        for kind in ("CORPSE", "CORPSEPIECE"):
            it = body(50, unit, kind)
            assert not env.fort_remains(it, kind, ctx) and env.dumpable_other_body(it, kind, ctx), (unit, kind)
            assert env.forbidden_reason(it, ctx)[0] == "other_dead"
    assert env.fort_remains(body(1, 11), "CORPSE", ctx)     # a citizen
    assert env.fort_remains(body(2, 11), "CORPSE", ctx)     # a citizen of another race
    assert env.fort_remains(body(50, 30), "CORPSE", ctx)    # of the fort's civ
    gone = body(50, 999)
    gone.hist_figure_id = 555                               # a figure nothing is known of: kept
    assert env.fort_remains(gone, "CORPSE", ctx)
    assert env.fort_remains(body(1, 999), "CORPSE", ctx)    # a dwarf's, his unit gone


@test("3. such bodies inside are marked for the dump at once; none lie there: nothing asked")
def _():
    s = {"dead": {"strangers_inside": 11}, "disposal": {"dump_zones": [{"id": 1, "inside": False}]}}
    p: list = []
    W._others_dead_rule(s, CFG, p, [])
    assert [x.rule for x in p] == ["burial_others"] and p[0].action["bodies"] is True and p[0].priority == 2
    p = []
    W._others_dead_rule({"dead": {}, "disposal": s["disposal"]}, CFG, p, [])
    assert not p


# --- 4. a merchant with the curse --------------------------------------------------------------

@test("4. the home civ's merchant with the curse (Mosus, C): no kill order, a note; a stranger still gets one")
def _():
    s = {"military": {"squads": [{"id": 180, "name": "Q", "members": 8, "size": 10, "orders": 0, "ai_orders": 0,
                                  "power": {"power": 5000, "armed": 8}}]}}
    p, notes = [], []
    T._were_outsiders(s, CFG, {"outsiders": [{"id": 18087, "name": "Mosus, Merchant", "trader": True}]}, p, notes)
    assert not p and any("Mosus" in n and "not killed" in n for n in notes), (p, notes)
    T._were_outsiders(s, CFG, {"outsiders": [{"id": 18087, "name": "Mosus, Merchant", "trader": True},
                                             {"id": 5, "name": "Thob", "visitor": True}]}, p, notes)
    assert len(p) == 1 and p[0].action["kill"] == [5], p


@test("4. of_the_fort: a dwarf of our civ here to stay is ours (the moon cells' way), a merchant or visitor not")
def _():
    need_lua()
    import test_r2_h6 as H
    lua, env = H.util_env()
    env.dfhack.units.isOwnGroup = lua.eval("function(u) return u.member == true end")

    def unit(**k):
        f1, f2 = k.pop("f1", {}), k.pop("f2", {})
        return lua.table_from(dict({"civ_id": 7, "race": 1}, flags1=lua.table_from(f1), flags2=lua.table_from(f2), **k))
    assert env.of_the_fort(unit()) and env.of_the_fort(unit(race=2, member=True))
    assert not env.of_the_fort(unit(civ_id=9)) and not env.of_the_fort(unit(race=2))
    m = unit(f1={"merchant": True})
    assert not env.of_the_fort(m) and env.own_trader(m) and not env.own_trader(unit())
    assert not env.of_the_fort(unit(f2={"visitor": True})) and not env.of_the_fort(lua.table())


# --- 5. drinks of several kinds ------------------------------------------------------------------

def farms(plots, crops):
    return {"season": "summer", "plots_underground": 30, "plots_surface": 5, "crops": crops, "plot_list": plots}


PH = {"brews": "plant", "seeds": 7, "planted": 32, "seasons": ["spring", "summer", "autumn", "winter"], "underground": True}
STRAW = {"brews": "plant", "seeds": 30, "planted": 0, "seasons": ["spring", "summer", "autumn", "winter"], "underground": False}
PIG = {"brews": "plant", "seeds": 23, "planted": 1, "seasons": ["summer", "autumn"], "underground": True, "thread": True}


def plot(i, crop, under=True, options=1, **kw):
    return dict({"id": i, "tiles": 10, "underground": under, "crops": [crop] * 4, "ai_now": True, "ok_now": True,
                 "options": 2, "brew_options": options}, **kw)


def bored(by, n=50, pop=105, **kw):
    s = {"needs": {"stress_causes": {"causes": [{"thought": "SameBooze", "citizens": n}]}}, "dwarves": {"total": pop},
         "supplies": {"drink_kinds": len(by), "drink_by_kind": by}, "stocks": {"drink": sum(by.values())}}
    s.update(kw)
    return s


@test("5. A: one unit of straw wine beside 1,304 of plump helmet is one kind, not two; F's real three are three")
def _():
    assert B.kinds_real(bored({"PH": 1304, "STRAW": 1}), CFG) == 1
    assert B.kinds_real(bored({"PH": 620, "CARROT": 71, "PIG": 34, "MILLET": 7}), CFG) == 3
    assert B.kinds_real(bored({"PH": 1304, "STRAW": 1}), dict(CFG, farms_booze_on=False)) == 2


@test("5. crops asked only when a plot can change: hemp on the one live surface plot is no straw (A: 28 of 36 changed nothing)")
def _():
    under = [plot(i, "PH", options=0) for i in range(1, 6)]
    hemp = [plot(9, "HEMP", under=False, options=11), plot(10, "", under=False, options=0, dead=True)]
    s = {"farms": farms(under + hemp, {"PH": PH, "STRAW": STRAW, "HEMP": {"seeds": 5, "seasons": ["summer"]}})}
    assert B.crop_swap(s) is None
    s["farms"]["plot_list"] = [plot(i, "PH") for i in range(1, 6)] + [plot(7, "PIG")]
    s["farms"]["crops"] = {"PH": PH, "PIG": PIG}
    assert B.crop_swap(s) == ("PH", "PIG")                     # 23 seeds sow two plots of 10, one grows it
    s["farms"]["crops"]["PIG"] = dict(PIG, seeds=9)
    assert B.crop_swap(s) is None
    assert B.crop_swap({"farms": farms([{"id": 1}], {})}) == ()


@test("5. a crop swap sorts once even when the first eligible plot cannot take a crop")
def _():
    plots = [plot(1, "PH", tiles=18), plot(2, "PH"), plot(3, "PH", options=0), plot(4, "PIG")]
    s = {"farms": farms(plots, {"PH": PH, "PIG": PIG})}
    with patch.object(B, "sorted", wraps=sorted, create=True) as by_crop:
        assert B.crop_swap(s) == ("PH", "PIG")
    assert by_crop.call_count == 1, by_crop.call_count


@test("5. crop swap preserves lexical ties, legacy replies, and the booze proposal and note")
def _():
    from planner_society import _booze_variety_rule

    m = Memory(farm_steer="crops")
    plots = [plot(1, "PH", dead=True), plot(2, "PH"), plot(3, "PH", under=False), {"id": 9, "crops": ["HEMP"] * 4}]
    s = bored({"PH": 1304}, farms=farms(plots, {"PH": PH, "STRAW": STRAW, "APPLE": STRAW}))
    initial = json.dumps((s, m.to_dict()), sort_keys=True)
    assert B.crop_swap(s) == ("PH", "APPLE")
    proposals, notes = [], []
    _booze_variety_rule(s, m, CFG, proposals, notes)
    assert [asdict(p) for p in proposals] == [{
        "rule": "booze_variety", "action": {"type": "set_farm_crops", "variety": True, "drink": False},
        "reason": "50 citizens are upset at drinking the same booze and the farms grow mostly ph this season: "
                  "a plot of apple too (another drink)", "priority": 4, "is_order": False, "guard": False,
    }]
    assert notes == [] and json.dumps((s, m.to_dict()), sort_keys=True) == initial
    s["farms"]["crops"] = {"PH": PH}
    proposals, notes = [], []
    assert B.crop_swap(s) is None
    _booze_variety_rule(s, m, CFG, proposals, notes)
    assert not proposals and notes == [
        "50 citizens are upset at drinking the same booze (1 kind(s) in store): "
        "no fruit to brew and no second brewable crop to plant; a caravan's drink would help",
    ]
    for p in plots:
        p.pop("brew_options", None)
    assert B.crop_swap(s) == ()


@test("5. a field under the sky while the surface plots are dead or few (30 straw seeds); enough tiles, few seeds, a player's farm: none")
def _():
    m = Memory()
    m.farm_steer = "crops"
    s = {"farms": farms([plot(1, "PH"), plot(2, "", under=False, dead=True, tiles=12)], {"PH": PH, "STRAW": STRAW})}
    a = B.surface_field(s, m, CFG)
    assert a == {"type": "farm_plots", "tiles": 30, "dig": False, "outside": True, "surface": True}, a
    s["farms"]["plot_list"].append(plot(3, "STRAW", under=False, tiles=30))
    assert B.surface_field(s, m, CFG) is None
    s["farms"]["plot_list"].pop()
    assert B.surface_field(s, Memory(), CFG) is None and B.surface_field(s, m, dict(CFG, farms_booze_on=False)) is None
    s["farms"]["crops"]["STRAW"] = dict(STRAW, seeds=5)
    assert B.surface_field(s, m, CFG) is None


@test("5. no field while an agitated bird is about")
def _():
    from types import SimpleNamespace as NS
    m = Memory()
    m.farm_steer = "crops"
    s = bored({"PH": 1304}, farms=farms([plot(1, "PH")], {"PH": PH, "STRAW": STRAW}))
    p, notes = [], []
    B.field_rule(s, NS(cfg=CFG, memory=m), p, notes)
    assert [x.rule for x in p] == ["farms_field"]
    s["others_on_map"] = {"threats": [{"id": 7, "name": "Agitated Giant Raven", "agitated": True, "flier": True, "size": 50000}]}
    p = []
    B.field_rule(s, NS(cfg=CFG, memory=m), p, notes)
    assert not p and any("Raven" in n for n in notes), (p, notes)


@test("5. waiting brews are asked for another plant by name; not while drink is thin, nor with kinds enough")
def _():
    from types import SimpleNamespace as NS
    ctx = NS(cfg=CFG, memory=Memory(), citizens=105)
    s = bored({"PH": 1304}, farms_watch={"brew_waiting": 3}, farms_kitchen={"brew_kinds": {"GRASS_TAIL_PIG": 22}})
    p: list = []
    B.kinds_rule(s, ctx, p, [])
    assert p and p[0].action == {"type": "farms_brew_kinds", "all": True} and "grass tail pig" in p[0].reason, p
    for t in (dict(s, stocks={"drink": 200}), dict(s, farms_kitchen={}), dict(s, farms_watch={}),
              bored({"PH": 600, "A": 90, "B": 90}, farms_watch=s["farms_watch"], farms_kitchen=s["farms_kitchen"])):
        p = []        # (0.110: with stores_fields_on a drink over 60% of the store asks too, three kinds or not)
        B.kinds_rule(t, NS(cfg=dict(CFG, stores_fields_on=False), memory=Memory(), citizens=105), p, [])
        assert not p, t


@test("5. the farms' plug-in loads with the new rules, and plan() asks for them")
def _():
    base = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
    s = copy.deepcopy(base)
    pop = s["dwarves"]["total"]
    s.update({k: v for k, v in bored({"PH": pop * 20}, n=pop, pop=pop).items() if k in ("needs",)})
    s["stocks"]["drink"] = pop * 20
    s["supplies"].update(drink_kinds=1, drink_by_kind={"PH": pop * 20})
    s["farms_watch"], s["farms_kitchen"] = {"stills": 1, "brew_waiting": 3}, {"brew_kinds": {"GRASS_TAIL_PIG": 22}}
    s["farms"] = farms([plot(1, "PH"), plot(2, "PH"), plot(3, "PH")], {"PH": PH, "STRAW": STRAW, "PIG": dict(PIG, planted=0)})
    m = Memory()
    m.farm_steer = "crops"
    got = {p.rule: p.action for p in plan(s, m)[0]}
    assert got.get("farms_kinds") == {"type": "farms_brew_kinds", "all": True} and got["farms_field"]["surface"] is True, sorted(got)
    assert got["booze_variety"]["variety"] is True


def part(name, a, b):
    t = (ROOT / "lua" / name).read_text(encoding="utf-8")
    assert a in t, f"{name}: no {a}"
    return t[t.index(a):t.index(b)]


def near_src():
    t = (ROOT / "lua" / "ai-near-gates.lua").read_text(encoding="utf-8")
    i, j = t.index("function reach("), t.index("-- A citizen's verdict")
    k, m = t.index("function gate_list("), t.index("-- The distance (x/y")
    return "local N = {} ; local NEAR_Z = 3 ; local _ENV = setmetatable(N, {__index = _G}); " + t[k:m] + t[i:j] + " return N"


def farm_world():
    import test_106_farms as F
    lua, w = F.world()
    return lua, w


@test("5. bridge: a second crop gets as many plots as its seeds sow, the first keeps half; asked again nothing flips")
def _():
    need_lua()
    lua, w = farm_world()
    plots = [w.plot(i) for i in range(8)]
    w.seeds[1] = 90
    w.set_seeds()
    w.env.set_farm_crops(lua.table(), False)
    assert [b.plant_id[0] for b in plots] == [1] * 8
    w.seeds[4] = 27                                          # three plots of 9 tiles
    w.set_seeds()
    r = w.env.set_farm_crops(lua.table_from({"variety": True}), False)
    now = [b.plant_id[0] for b in plots]
    assert now.count(4) == 3 and now.count(1) == 5, now
    r = w.env.set_farm_crops(lua.table_from({"variety": True}), False)
    assert r.changed == 0 and [b.plant_id[0] for b in plots] == now
    w.seeds[4] = 900
    w.set_seeds()
    w.env.set_farm_crops(lua.table_from({"variety": True}), False)
    assert [b.plant_id[0] for b in plots].count(4) == 4


def links(lua, w, still, *piles):
    """What brew_kinds reads of the map: the dwarves walk everywhere but x 999; the still's linked piles."""
    lua.execute("""local w, still, piles = ...
      rawset(still, 'profile', {links = {take_from_pile = piles}})
      w.env.citizen_groups = function() return {[1] = true} end
      w.env.walk_group = function(x) return x == 999 and 2 or 1 end
      w.env.dfhack.buildings = {containsTile = function(p, x, y) return x >= p.x1 and x <= p.x2 end}""",
                w, still, lua.table_from(list(piles)))


@test("5. bridge: named brews: no plant out of reach or outside the still's linked piles, never a repeat job")
def _():
    need_lua()
    lua, w = farm_world()
    b = w.still(4)
    job_items = "{elements = {{has_material_reaction_product = 'DRINK_MAT', mat_type = -1, mat_index = -1}}}"
    for i in range(1, 5):
        b.jobs[i].items, b.jobs[i].flags, b.jobs[i].job_items = lua.table(), lua.table(), lua.eval(job_items)
    mk = lua.eval("function(k, n, x) return {id = k, mat_type = 419, mat_index = k, flags = {}, pos = {x = x, y = 1, z = 169}, "
                  "getStackSize = function() return n end} end")

    def store(*rows):
        w.env.df["global"].world["items"].other.PLANT = lua.table_from([mk(*r) for r in rows])
    links(lua, w, b)
    store((1, 500, 10), (4, 5, 999))                         # the radishes out of reach
    assert w.feat.brew_kinds(lua.table()).ok is False
    links(lua, w, b, lua.eval("{x1 = 10, x2 = 12, z = 169}"))
    store((1, 500, 10), (4, 5, 40))                          # ... in a pile the still may not take from
    assert w.feat.brew_kinds(lua.table()).ok is False
    store((1, 500, 10), (4, 5, 11), (4, 5, 12), (4, 5, 12))
    for i in (1, 2, 3):
        b.jobs[i].flags["repeat"] = True
    r = w.feat.brew_kinds(lua.table())
    got = [b.jobs[i].job_items.elements[1].mat_index for i in range(1, 5)]
    assert r.ok and got == [-1, -1, -1, 4], (dict(r), got)


@test("5. bridge: a brew nobody has begun is asked for the scarcer plant by name; begun ones and half of them left alone")
def _():
    need_lua()
    lua, w = farm_world()
    b = w.still(4)
    for i in range(1, 5):
        b.jobs[i].items, b.jobs[i].flags = lua.table(), lua.table()
        b.jobs[i].job_items = lua.eval("{elements = {{has_material_reaction_product = 'x', mat_type = -1, mat_index = -1},"
                                       " {has_material_reaction_product = 'DRINK_MAT', mat_type = -1, mat_index = -1}}}")
    b.jobs[1].items = lua.eval("{{}}")                        # begun
    mk = lua.eval("function(k, n) return {mat_type = 419, mat_index = k, flags = {}, pos = {x = 113, y = 143, z = 169}, "
                  "id = 1, getStackSize = function() return n end} end")
    w.env.df["global"].world["items"].other.PLANT = lua.table_from([mk(1, 500), mk(1, 500), mk(4, 5), mk(2, 50)])
    links(lua, w, b)
    r = w.feat.brew_kinds(lua.table_from({"dry_run": True}))
    assert r.named == 1 and b.jobs[2].job_items.elements[2].mat_index == -1
    r = w.feat.brew_kinds(lua.table())
    got = [b.jobs[i].job_items.elements[2].mat_index for i in range(1, 5)]
    assert r.ok and r.kinds.RADISH == 1 and got == [-1, 4, -1, -1], (dict(r), got)       # one stack: one brew
    assert b.jobs[2].job_items.elements[1].mat_index == -1
    assert w.feat.brew_kinds(lua.table()).ok is False


@test("5. bridge: a field under the sky only where a seed in store grows (the mountain's side: no)")
def _():
    need_lua()
    lua, w = farm_world()
    w.env.plot_place = lua.eval("function(x) return {under = false, biome = x > 5 and 'MOUNTAIN' or 'FOREST'} end")
    w.raws[4].flags = lua.eval("setmetatable({SEED = true, BIOME_FOREST = true, SUMMER = true}, {__index = function() return false end})")
    ok = w.feat.surface_grows(lua.table_from({4: 30}))
    assert ok(1, 1, 1) is True and ok(9, 1, 1) is False
    assert w.feat.surface_grows(lua.table()) is None
    w.env.df["global"].cur_year_tick = 100800                  # summer
    assert w.feat.surface_grows(lua.table_from({4: 30}), True)(1, 1, 1) is True
    w.raws[2].flags = lua.eval("setmetatable({SEED = true, BIOME_FOREST = true}, {__index = function() return false end})")
    assert w.feat.surface_grows(lua.table_from({2: 30})) is None          # apple seeds: a tree has no season
    assert w.feat.surface_grows(lua.table_from({2: 30}), True)(1, 1, 1) is False
    w.raws[3].flags = w.raws[4].flags                                    # cabbage: in season, brews nothing
    assert w.feat.surface_grows(lua.table_from({3: 30}), True)(1, 1, 1) is False
    w.env.df["global"].cur_year_tick = 200 * 1200                         # autumn: the radish not before next summer
    assert w.feat.surface_grows(lua.table_from({4: 30}), True)(1, 1, 1) is False


@test("5. bridge: the field goes near a gate (within 25), not to the first fit from the corner; none near: anywhere")
def _():
    need_lua()
    lua, _w = farm_world()
    src = ((ROOT / "lua" / "ai-builder-farms.lua").read_text(encoding="utf-8") + "\n"
            + (ROOT / "lua" / "ai-builder-farms-crops.lua").read_text(encoding="utf-8"))
    src = src[src.index("FARM_MAX_SIDE"):src.index("SOIL_RADIUS = 30")]
    find = lua.execute("""local src, feat, near = ...
      return function(gx, soil_max)
        local N = {reach = nil}
        local env = setmetatable({}, {__index = _G})
        local fenv = setmetatable({reqscript = function(n)
          if n == 'ai-near-gates' then return near end
          if n == 'ai-gates' then return {GATES = {scanned = true, entrances = {{kind = 'surface', x = gx, y = 50, z = 10}}}} end
        end}, {__index = _G})
        assert(load(feat, 'f', 't', fenv))()
        env.reqscript = function(n)
          if n == 'ai-feat-farms' then return {near_gate = fenv.near_gate, surface_grows = function() return nil end} end
          error(n) end
        env.fort_scan_area = function() return {groups = {[1] = true}, levels = {{z = 10}}, x1 = 0, y1 = 0, x2 = 120, y2 = 99} end
        env.floor_material = function() return true end
        env.tile_info = function(x) return {shape = 'FLOOR', material = x <= soil_max and 'SOIL' or 'STONE', outside = true} end
        env.inside_any = function() return false end
        env.walk_group = function() return 1 end
        env.mud_at = function() return false end
        env.tile_taken = function() return false end
        env.surface_levels = function() return {10} end
        env.ez = function(z) return z end
        env.seed_stock = function() return {} end
        assert(load(src, 'b', 't', env))()
        env.SURFACE_ONLY = true
        local s = env.find_farm_spots(30, {}, true)
        return s[1] and s[1].x, s[1] and s[1].y
      end""", src, part("ai-feat-farms.lua", "NEAR_GATE = 25", "-- (0.109.1) The test for a plot's tile under"),
                       lua.execute(near_src()))
    x, y = find(80, 120)
    assert abs(x - 80) <= 25 and abs(y - 50) <= 25, (x, y)
    assert find(110, 40) == (0, 0)                             # no soil near it: the first fit


@test("5. the leash's area takes in a field past its radius with a crop set this season, not a fallow one")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    src = part("ai-leash.lua", "local function reasons(N", "-- (keep: {gates, radius}")
    n = lua.execute("""local src, near = ...
      local function plot(x, crop) return {x1 = x, y1 = 5, x2 = x + 4, y2 = 9, z = 10, plant_id = {[0] = -1, crop, -1, -1},
        getType = function() return 7 end, getBuildStage = function() return 1 end, getMaxBuildStage = function() return 1 end} end
      local env = setmetatable({df = {building_type = {FarmPlot = 7, TradeDepot = 1, Well = 2, Civzone = 3}, civzone_type = {},
          global = {cur_year_tick = 150000, world = {buildings = {all = {plot(100, 4), plot(200, -1), plot(12, 4)}}, jobs = {list = {}},
                    items = {other = {CORPSE = {}}}}}},
        dfhack = {units = {getCitizens = function() return {} end}, maps = {getTileFlags = function() return {outside = true} end}},
        utils = {listpairs = pairs}, xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end}, {__index = _G})
      local r = assert(load(src .. ' return reasons', 'r', 't', env))()(near, {{x = 10, y = 10, z = 10}}, 40)
      return #r, r[1] and r[1][1]""", src, lua.execute(near_src()))
    assert n == (1, 98), n


@test("1. bridge: off_map counts the soldiers out by id: called up but still here no, gone yes")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    src = (ROOT / "lua" / "ai-missions-report.lua").read_text(encoding="utf-8")
    src = src[src.index("function off_map()"):src.index("-- (0.104.97, 13b) A probe")]
    n = lua.execute("""local src = ...
      local units = {[1] = {flags1 = {inactive = true}}, [2] = {flags1 = {inactive = false}}}
      local env = {ipairs = ipairs, pcall = pcall, next = next, df = {unit = {find = function(i) return units[i] end}},
        new_reader = function() end, fort_ids = function() return 1, 2 end,
        fort_squads = function() return {{away = 4, away_units = {1, 2, 3}}, {away = 0, away_units = {}}} end}
      assert(load(src, 'x', 't', env))()
      return env.off_map()""", src)
    assert n == 3, n                                          # 1 gone, 3 has no unit, one unread; 2 still walks the fort
    # (0.113) the citizens the total counts are asked: 2 is not flagged gone and yet not among them (B y257: 0 away of 7)
    n = [lua.execute("""local src, has = ...
      local units = {[1] = {id = 1, flags1 = {inactive = false}}, [2] = {id = 2, flags1 = {inactive = false}}}
      local env = {ipairs = ipairs, pcall = pcall, next = next, df = {unit = {find = function(i) return units[i] end}},
        reqscript = function() return {report_citizens = function() return has and {units[1]} or {} end} end,
        new_reader = function() end, fort_ids = function() return 1, 2 end, fort_squads = function() return {{away = 2, away_units = {1, 2}}} end}
      assert(load(src, 'x', 't', env))()
      return env.off_map()""", src, has) for has in (True, False)]
    assert n == [1, 0], n


finish()
