"""(0.105.152 moods) Failed strange moods near zero: the nine failures of the
5 Dec run (and two near misses) replayed from their journals, the standing kit,
the first unmet request, the counts, the animals, the refusal loops, the bridge.

Fixture: tests/fixtures/f106/moods_replay.json, trimmed from the six forts'
journals (each mood's requests and counts, by day) and the season report before
each mood. The trees in reach are not in those reports: the replay assumes 20.

    python tests/test_106_moods.py
"""

from __future__ import annotations

import copy
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "brain" / "features"))
from harness import test, finish  # noqa: E402

import f_moods as F  # noqa: E402
import planner_mood_help as MH  # noqa: E402
import planner_mood_kit as MK  # noqa: E402
import planner_moods as PM  # noqa: E402
from digest import normalize  # noqa: E402
from planner import PLANNER_CONFIG as CFG, Memory, select  # noqa: E402
from planner_core import Proposal, abs_tick  # noqa: E402

LUA = ROOT / "lua"
RUNS = json.loads((ROOT / "tests" / "fixtures" / "f106" / "moods_replay.json").read_text(encoding="utf-8"))
DAY = 1200


def case(name):
    return next(o for o in RUNS if name in o["name"])


def state(o, day, on, trees=20, since=None):
    t = o["year"] * 403200 + o["tick"] + day * DAY
    s = normalize(copy.deepcopy(o["state"]))
    s["date"] = {"year": t // 403200, "tick": t % 403200}
    if o["name"].startswith("Th"):               # F's alarm as the journal has it: down from day 8.6 to 12.7
        s["civ_alert"] = not 9 <= day <= 12
    row = [r for r in o["days"] if r[0] <= day][-1]
    s["moods"] = {"list": [{"unit_id": o["unit_id"], "name": o["name"], "mood": o["mood"], "skill": o["skill"],
                            "craft": True, "workshop": row[1], "items_have": row[2], "items_needed": o["needed"],
                            "missing": copy.deepcopy(row[3])}]}
    if on:
        s["mood_stock"] = {"trees": {"near": trees, "marked": 0},
                           "clocks": {str(o["unit_id"]): 50000 - (t - (since if since is not None else t))}}
    return s, t, row


def replay(name, on=True, reply=None):
    """[(day, action)] of the mood rules over the mood's days, every action answered ok (or `reply`)."""
    o, out = case(name), []
    CFG["moods_on"] = on
    try:
        m, have, since, uid = Memory(), None, 0, str(o["unit_id"])
        for day in range(o["last_day"] + 1):
            s, t, row = state(o, day, on, since=since or None)
            if row[2] != have:
                have, since = row[2], t
            m.moods_seen = {uid: o["year"] * 403200 + o["tick"]}
            m.mood_progress = {uid: {"have": have, "since": since}}
            MK.note_cycle(s, m, CFG)
            props = []
            PM._mood_rules(s, m, CFG, props, [])
            for p in props:
                r = reply(p.action) if reply else {"ok": True}
                out.append((day, p.action))
                if p.action["type"] == "slaughter_one" and r.get("ok"):
                    m.mood_slaughter[uid] = t
                MH.note_mood_help(p, r, s, m, t)
            if day == 0:
                wants = [w["kind"] for w in MK.ext(m).get("wants") or []]
        return out, (wants if on else [w["key"] for w in PM.mood_trade_wants(state(o, 0, False)[0])])
    finally:
        CFG["moods_on"] = True


def first_day(acts, **want):
    return next((d for d, a in acts if all(a.get(k) == v for k, v in want.items())), None)


# --- the replay ------------------------------------------------------------------------------

@test("replay, logs: D's Zas and F's Thikut: trees felled on day 0, or once the alarm is down (was: no action in 41, 39 days)")
def _():
    for name, day in (("Zas ", 0), ("Zithisgusil", 9)):
        assert replay(name, on=False)[0] == [], name
        acts, _ = replay(name)
        assert first_day(acts, type="mood_fell") == day and acts[0][1]["limit"] >= 3, (name, acts[:3])


@test("replay, B's Udib: the bar's fuel too: a wood furnace beside the smelter on day 0 (was: the smelter alone)")
def _():
    old, _ = replay("Udib", on=False)
    assert first_day(old, kind="Smelter") == 0 and not any("WoodFurnace" in str(a) for _, a in old)
    acts, wants = replay("Udib")
    assert first_day(acts, type="mood_place_shop", kind="WoodFurnace") == 0 == first_day(acts, kind="Smelter")
    assert wants[0] == "BAR:METAL", wants
    # the furnace stands, the smelter not yet: the charcoal is burnt meanwhile; both and fuel: the ore
    s, t, _ = state(case("Udib"), 5, True)
    s["buildings"]["furnaces"] = {"WoodFurnace": 1}
    m, who = Memory(), {"name": "Udib", "unit_id": 17009, "stalled": 3}
    m.mood_help = {"shop_placed": {"Smelter": t - DAY}}
    x = {"item": "BAR", "quantity": 1, "flags": ["metal"], "avail": {}}
    acts, why = PM._mood_make(s, x, "bar", m, CFG, mood=who)
    assert [a.get("recipe") for a, _ in acts if a["type"] == "work_order"] == ["make_charcoal"], (acts, why)


@test("replay, animals: Zutthan and Udil on day 0 the best one (`big`), the next after 4 days (was: day 1, 9, 17)")
def _():
    for name in ("Zutthan", "Udil"):
        acts, _ = replay(name)
        assert first_day(acts, type="slaughter_one", big=True) == 0, (name, acts[:4])
        days = [d for d, a in acts if a["type"] == "slaughter_one"]
        assert days[1] == 4, days
        assert not [a for _, a in replay(name, on=False)[0] if a.get("big")]


@test("replay, D's silk and yarn, E's and F's raw glass: asked of the caravans from day 0, the mood's first")
def _():
    for name, key in (("Mebzuth", "CLOTH:SILK"), ("Gethsazir", "CLOTH:YARN"), ("Fikod Ogg", "ROUGH:GLASS:GREEN"),
                      ("Adasdastot", "ROUGH:GLASS:GREEN")):
        wants = replay(name)[1]
        assert wants[0] == key, (name, wants)
    assert "ROUGH:GLASS:GREEN" not in replay("Fikod Ogg", on=False)[1]        # the old list waited for the workshop


@test("replay, near misses: a bar on hand, never fetched, leather lacking further down: made again from day 5")
def _():
    acts, _ = replay("Dastot Ogr")
    old, _ = replay("Dastot Ogr", on=False)
    # no more fetched after day 2; three days on (was: a week, and only when nothing later lacked)
    assert first_day(acts, recipe="smelt_ore") == 5 < first_day(old, recipe="smelt_ore"), (acts[:6], old[:6])


# --- the first unmet request, urgency, the refusal loops -------------------------------------------

def fort(citizens=60):
    s, _, _ = state(case("Udil"), 0, True)
    s["dwarves"]["total"] = citizens
    s["moods"] = {"list": []}
    s["mood_stock"] = {"bars": 9, "plant": 9, "silk": 9, "yarn": 9, "leather": 9, "logs": 9, "bones": 9, "rough": 9,
                       "cut": 9, "blocks": 9, "glass": 9, "clocks": {}}
    s["civ_alert"] = False
    return s


def bar(**av):
    return {"item": "BAR", "quantity": 1, "flags": ["metal"], "avail": av}


def leather(**av):
    return {"item": "SKIN_TANNED", "quantity": 1, "flags": [], "avail": av}


def materials(s, missing, m=None, **kw):
    props, notes = [], []
    PM._mood_materials(s, "Fath", "Fey", missing, kw.pop("days", 6), props, notes, dict(CFG, **kw.pop("cfg", {})),
                       memory=m or Memory(), unit_id=7, **kw)
    return props, notes


@test("a stalled first request is made again though a later one lacks; off: the old rule; not stalled: left alone")
def _():
    s = fort()
    missing = [bar(free=1, reach=1), leather()]
    made = lambda ps: [p.action for p in ps if p.action.get("recipe") == "smelt_ore"]       # noqa: E731
    s["buildings"]["furnaces"], s["supplies"]["fuel"] = {"Smelter": 1}, 5
    assert made(materials(s, missing, stalled=4)[0]), "the bar he looks for"
    assert not made(materials(s, missing, stalled=2)[0])
    CFG["moods_on"] = False
    try:
        assert not made(materials(s, missing, stalled=9)[0])          # the old fault: "and not blockers"
    finally:
        CFG["moods_on"] = True


@test("DF's own clock: under 15 days left is urgent, said, and written in the journal")
def _():
    s = fort()
    s["mood_stock"]["clocks"] = {"7": 12 * DAY}
    props, notes = materials(s, [leather(), bar()], stalled=1)
    assert props and all(p.priority == 0 for p in props), [(p.priority, p.action) for p in props]
    assert any("12.0 days left on DF's clock" in n for n in notes), notes
    s["mood_stock"]["clocks"] = {"7": 40 * DAY}
    assert not any("DF's clock" in n for n in materials(s, [leather()], stalled=1)[1])
    s["moods"] = {"list": [{"unit_id": 7, "name": "Fath", "craft": True, "workshop": "Masons", "missing": [
        dict(leather(free=1, reach=1), avail={"free": 1, "reach": 1, "spots": [{"id": 5, "x": 1, "y": 2, "z": 3}]})]}]}
    e = PM.mood_journal(s, Memory())[0]
    assert e["clock_days"] == 40.0 and e["requests"][0]["spots"][0]["id"] == 5, e


@test("a refused animal is not asked for again till the herd changes (Udil: 'no animal to spare' five times)")
def _():
    no = {"ok": False, "rejected": True, "error": "no tame animal to spare even for a strange mood (only pets...)"}
    acts, _ = replay("Udil", reply=lambda a: no if a["type"] == "slaughter_one" else {"ok": True})
    assert len([a for _, a in acts if a["type"] == "slaughter_one"]) == 1, acts
    s, m = fort(), Memory()
    MK.ext(m)["no_animal"] = MK.herd_mark(s)
    acts = []
    assert not PM._mood_slaughter(s, m, CFG, acts, "x", mood={"unit_id": 7}) and not acts
    s["herd"]["kinds"][0]["n"] = 99
    assert PM._mood_slaughter(s, m, CFG, acts, "x", mood={"unit_id": 7}) and acts


@test("an animal marked four days and not butchered holds no other (Zutthan: nothing went for 21 days)")
def _():
    s, m = fort(), Memory()
    s["herd"]["marked_waiting"] = 1
    MK.note_cycle(s, m, CFG)
    acts = []
    assert PM._mood_slaughter(s, m, CFG, acts, "x", mood={"unit_id": 7}) and not [a for a, _ in acts
                                                                               if a["type"] == "slaughter_one"]
    s["date"]["tick"] += 4 * DAY
    MK.note_cycle(s, m, CFG)
    acts = []
    PM._mood_slaughter(s, m, CFG, acts, "x", mood={"unit_id": 7})
    assert acts and acts[0][0]["force"] is True, acts


@test("mood_free_items: not asked with nothing forbidden counted, nor again for the free count moving")
def _():
    ps, _ = materials(fort(), [leather(free=1, reach=1)], stalled=9)
    assert not [p for p in ps if p.action["type"] == "mood_free_items"]
    a, b = [leather(forbidden=1, forbidden_reach=1, reach=0)], [leather(forbidden=1, forbidden_reach=1, reach=3)]
    assert MH.free_items_sig(a) == MH.free_items_sig(b)


@test("a shop claimed by nobody: another placed on free floor on day 2; then it is on its way, not asked again")
def _():
    s, m = fort(), Memory()
    s["buildings"]["workshops"]["Craftsdwarfs"] = 3
    s["moods"] = {"list": [{"unit_id": 7, "name": "Fath", "mood": "Fey", "craft": True, "skill": "STONECRAFT",
                            "workshop": None, "missing": []}]}
    m.moods_seen = {"7": abs_tick(s) - 2 * DAY}
    props = []
    PM._mood_rules(s, m, CFG, props, [])
    assert [p.action for p in props] == [{"type": "place_mood_shop", "kind": "Craftsdwarfs"}], props
    MH.note_mood_help(props[0], {"ok": True}, s, m, abs_tick(s))
    props, notes = [], []
    PM._mood_rules(s, m, CFG, props, notes)
    assert not props and any("another Craftsdwarfs is placed" in n for n in notes), (props, notes)


@test("yarn: shorn first, spun once there is wool (ordered together DF cancelled the spinning)")
def _():
    s = fort()
    s["supplies"].update(shearable=2, shearable_ready=2)
    s["mood_stock"]["wool"] = 0
    x = {"item": "CLOTH", "quantity": 1, "flags": ["yarn"], "avail": {}}
    who = {"name": "onul", "unit_id": 7}
    assert [a["recipe"] for a, _ in PM._mood_make(s, x, "cloth", Memory(), CFG, mood=who)[0]] == ["shear_creature"]
    s["mood_stock"]["wool"], s["supplies"]["shearable_ready"] = 1, 0
    farm = s["buildings"]["workshops"].pop("Farmers")                # shorn already and nowhere to spin
    acts = [a for a, _ in PM._mood_make(s, x, "cloth", Memory(), CFG, mood=who)[0]]
    assert {"type": "mood_place_shop", "kind": "Farmers"} in acts, acts
    s["buildings"]["workshops"]["Farmers"] = farm
    assert [a["recipe"] for a, _ in PM._mood_make(s, x, "cloth", Memory(), CFG, mood=who)[0]] == ["spin_thread"]


# --- counts and the kit ----------------------------------------------------------------------------------

@test("counts: B's 62 'bars' without the coal, D's 12 logs with none in reach; the bridge's own count first")
def _():
    o = next(o for o in RUNS if o["fort"] == "D" and "Zas " in o["name"])
    s = normalize(copy.deepcopy(o["state"]))
    c = PM.mood_reserve_counts(s)
    assert c["bars"] == 118 - 48 and c["logs"] == 0, c
    old = PM.mood_reserve_counts(s, dict(CFG, moods_on=False))
    assert old["bars"] == 118 and old["logs"] == 12, old
    s["mood_stock"] = {"bars": 2, "logs": 1}
    assert PM.mood_reserve_counts(s)["bars"] == 2
    s["mood_stock"]["error"] = "not read"                      # a failed read is no count
    assert PM.mood_reserve_counts(s)["bars"] == 70


@test("the kit: its sizes; none under 15 citizens; a reserve set to 0 stays off; every material held, not only leather")
def _():
    want = lambda k, n, base=2: MK.kit_want(fort(n), CFG, k, base)          # noqa: E731
    assert [want(k, 60) for k in ("plant_cloth", "silk_cloth", "yarn_cloth", "leather", "bones", "bars", "logs")] \
        == [3, 5, 3, 5, 4, 3, 5]             # (0.110 1.12) silk 3 -> 5: three are put by for the moods
    assert want("leather", 30) == 3 and want("leather", 14) == 2 and want("leather", 60, 0) == 0
    s = fort()
    s["mood_stock"].update(bars=3, logs=5, bones=4, glass=3)
    for r in ("metal_helm", "wooden_bolts", "make_charcoal", "bone_bolts", "glass_table"):
        allowed, held = select([Proposal("arms", {"type": "work_order", "recipe": r, "amount": 2}, r, 4, True)],
                               s, Memory())
        assert not allowed and any("strange moods" in h for h in held), (r, held)
    for r in ("wooden_bed", "metal_chain", "wooden_bucket"):          # life first
        assert r not in PM.reserve_room(s, CFG), r
    s["civ_alert"] = True                                             # soldiers' gear under the alarm
    assert "metal_helm" not in PM.reserve_room(s, CFG)
    assert "metal_helm" not in PM.reserve_room(fort(12), CFG)


@test("a mood's bar nearly the last: gear orders held though it reads on hand; with plenty of bars they go on")
def _():
    s = fort()
    s["moods"] = {"list": [{"unit_id": 7, "craft": True, "missing": [bar(free=1, reach=1)]}]}
    s["mood_stock"]["bars"] = 2
    assert "metal_helm" in PM.mood_blocked(s)[0]
    s["mood_stock"]["bars"] = 60
    assert "metal_helm" not in PM.mood_blocked(s)[0]


@test("the caravans' list: the kit's gaps with counts, raw glass while there is no sand, before the food")
def _():
    from planner_trade import trade_wants
    s, m = fort(), Memory()
    s["mood_stock"].update(silk=0, yarn=1, plant=2, leather=1, bars=0, glass=0)
    MK.note_cycle(s, m, CFG)
    wants = {w["kind"]: w["n"] for w in m.ext["moods"]["wants"]}
    assert wants["CLOTH:SILK"] == 5 and wants["CLOTH:YARN"] == 2 and wants["CLOTH:PLANT"] == 1, wants
    assert wants["BAR:METAL"] == 3 and wants["ROUGH:GLASS:GREEN"] == 4 and wants["SKIN_TANNED"] >= 4, wants
    assert all(w["why"] for w in m.ext["moods"]["wants"]) and len(json.dumps(m.ext)) < 4000
    keys = [w["key"] for w in trade_wants(s, CFG, 60)]
    assert "FOOD" not in keys or keys.index("ROUGH:GLASS:GREEN") < keys.index("FOOD"), keys
    s["supplies"]["sand_layers"] = ["SAND_TAN"]                # (0.109.1) sand or none: a caravan's costs 12
    assert "ROUGH:GLASS:GREEN" in [w["key"] for w in MK.stock_wants(s, CFG)]


@test("the feature: logs short and trees in reach -> felled, then not again for 3 days; the mood's jobs rushed")
def _():
    s, m = fort(), Memory()
    s["mood_stock"].update(logs=0, trees={"near": 12, "marked": 0}, rush=2, careful=False)
    ctx = SimpleNamespace(memory=m, cfg=CFG, now=abs_tick(s))
    run = lambda fn: (lambda out: (fn(s, ctx, out, []), [p.action["type"] for p in out])[1])([])      # noqa: E731
    assert run(F.mood_kit_logs_rule) == ["mood_fell"]
    F.record({"type": "mood_fell"}, {"ok": True}, m, abs_tick(s))
    assert run(F.mood_kit_logs_rule) == []
    s["date"]["tick"] += 3 * DAY
    assert run(F.mood_kit_logs_rule) == ["mood_fell"]
    del s["mood_stock"]["trees"]
    assert run(F.mood_kit_logs_rule) == []                       # the trees unread: nothing asked
    assert run(F.mood_first_rule) == ["mood_rush"] and run(F.mood_opts_rule) == ["mood_opts"]
    assert set(F.FEATURE["config"]) and all(k.startswith("moods_") for k in F.FEATURE["config"])


# --- the bridge -----------------------------------------------------------------------------------------------

@test("a refusal over a passing danger ('left alone', a fire near the hide) is asked again; 'nothing forbidden' is not")
def _():
    s, m = fort(), Memory()
    x = leather(forbidden=1, forbidden_reach=1)
    s["moods"] = {"list": [{"unit_id": 7, "craft": True, "missing": [x]}]}
    p = Proposal("mood", {"type": "mood_free_items", "unit_id": 7, "max": 10}, "", 1)
    MH.note_mood_help(p, {"ok": False, "error": "the forbidden items the mood can use are left alone (1 a danger)"}, s, m, 1)
    assert not MH.free_items_skip(m, 7, [x])
    MH.note_mood_help(p, {"ok": False, "error": "nothing forbidden or dumped within the walk"}, s, m, 1)
    assert MH.free_items_skip(m, 7, [x])


@test("the kit takes no slot from the fort's defence: over the old reserve its steps come after the traps; planning writes nothing")
def _():
    s, m = fort(), Memory()
    s["others_on_map"]["tame_animals"] = 30
    s["herd"]["kinds"] = [{"name": "GOAT", "f": 5, "m": 3, "n": 8, "protected": 0}]
    for bones, prio in ((3, 8), (1, 5)):
        s["mood_stock"]["bones"] = bones
        ps = []
        PM._mood_reserve_rule(s, m, CFG, ps, [])
        assert [p.priority for p in ps if p.action["type"] == "slaughter_one"] == [prio], (bones, ps)
    PM._mood_slaughter(s, m, CFG, [], "x", mood={"unit_id": 7})
    assert not getattr(m, "ext", None), m.ext


@test("cross: the last rough gem another mood waits for is not cut, nor its last log burnt; spare ones are")
def _():
    s = fort()
    s["buildings"]["workshops"]["Jewelers"] = 1
    s["trade"] = {"rough_gem": {"n": 1, "token": "INORGANIC:AGATE"}}
    cut = {"item": "SMALLGEM", "quantity": 1, "flags": [], "avail": {}}
    one = lambda i, item: {"unit_id": i, "craft": True, "missing": [                                  # noqa: E731
        {"item": item, "quantity": 1, "flags": [], "avail": {"free": 1, "reach": 1}}]}
    s["moods"] = {"list": [one(8, "ROUGH"), {"unit_id": 9, "craft": True, "missing": [cut]}]}
    make = lambda x, k: [a.get("recipe") for a, _ in PM._mood_make(s, x, k, Memory(), CFG,             # noqa: E731
                                                                  mood={"name": "Kib", "unit_id": 9})[0]]
    s["mood_stock"]["rough"] = 1
    assert "cut_gems" not in make(cut, "cut_gem")
    s["mood_stock"]["rough"] = s["trade"]["rough_gem"]["n"] = 2
    assert "cut_gems" in make(cut, "cut_gem")
    s["moods"]["list"][0] = one(8, "WOOD")
    s["buildings"]["furnaces"], s["supplies"]["fuel"] = {"Smelter": 1, "WoodFurnace": 1}, 0
    s["supplies"]["wood_reach"], s["stocks"]["wood"] = 1, 1
    assert "make_charcoal" not in make(bar(), "bar")
    s["supplies"]["wood_reach"], s["stocks"]["wood"] = 2, 2
    assert "make_charcoal" in make(bar(), "bar")


@test("cross: under the alarm iron weapons are forged though a mood waits on an iron bar; crafts and furniture wait")
def _():
    s = fort()
    s["moods"] = {"list": [{"unit_id": 7, "craft": True, "missing": [dict(bar(), material="iron")]}]}

    def goes(recipe):
        p = Proposal("arms", {"type": "work_order", "recipe": recipe, "amount": 1, "material": "INORGANIC:IRON"},
                     "x", 4, True)
        return bool(select([p], s, Memory())[0])
    assert not goes("metal_battle_axe")
    s["civ_alert"] = True
    assert goes("metal_battle_axe") and not goes("metal_crafts") and not goes("metal_table")


@test("cross: reserve orders proposed and never placed (slots full) are no failures; placed and fruitless ones are")
def _():
    s = fort()
    s["mood_stock"].update(plant=1, yarn=9)
    s["supplies"].update(thread_plants=30, thread_brewable_plants=0, brewable_plants=500,
                         thread_kinds={"plant": 0, "silk": 0, "yarn": 0})
    s["buildings"]["workshops"].update(Farmers=1, Loom=1)
    m = Memory()

    def ask():
        ps = []
        PM._mood_reserve_rule(s, m, CFG, ps, [])
        return [p for p in ps if p.action.get("recipe") == "process_plants"]
    for _ in range(6):
        assert ask(), m.reserve_process                            # held each time: asked again, nothing judged
    assert not m.reserve_process.get("fruitless") and "paused_until" not in m.reserve_process
    for _ in range(3):
        MH.note_mood_help(ask()[0], {"ok": True}, s, m, abs_tick(s))
    MH.note_mood_help(Proposal("mood_reserve", {"type": "work_order", "recipe": "process_plants"}, "", 5),
                      {"ok": False, "error": "no"}, s, m, abs_tick(s))
    assert not ask() and isinstance(m.reserve_process.get("paused_until"), int), m.reserve_process


def lua():
    from harness import need_lua
    need_lua()
    from lupa.lua53 import LuaRuntime
    return LuaRuntime(unpack_returned_tuples=True)


def table(L, x):
    if isinstance(x, dict):
        return L.table_from({k: table(L, v) for k, v in x.items()})
    return L.table_from([table(L, v) for v in x]) if isinstance(x, list) else x


@test("lua, the animal: a dog before a kid goat before a cat before birds; chicks last; a last pair when need be")
def _():
    L = lua()
    env = L.eval("setmetatable({}, {__index = _G})")
    L.eval("function(s, e) assert(load(s, 'ai-mood-animals', 't', e))() end")(
        (LUA / "ai-mood-animals.lua").read_text(encoding="utf-8"), env)

    def a(i, race, size, adult=True, male=False, kept=False):
        return {"id": i, "race": race, "size": size, "adult": adult, "male": male, "born": i, "kept": kept}

    def pick(*rows, mates=()):
        p = env.pick(table(L, list(rows)), table(L, list(mates)))
        return p and p[0] and p[0].id
    guinea = [a(i, "BIRD_GUINEAFOWL", 300, adult=False) for i in (1, 2, 3)]
    kid, cat, dog = a(4, "GOAT", 21000, adult=False), a(5, "CAT", 5000), a(6, "DOG", 30000)
    assert pick(*guinea, cat, kid, dog) == 6
    assert pick(*guinea, cat, kid) == 4 and pick(*guinea, cat) == 5          # Zutthan's herd: the kid on day 0
    # Udil's: two goslings, and grown pairs: one of a pair goes, not a gosling
    geese = [a(1, "BIRD_GOOSE", 200, adult=False), a(2, "BIRD_GOOSE", 200, adult=False, male=True)]
    turkeys = [a(7, "BIRD_TURKEY", 6000), a(8, "BIRD_TURKEY", 6000, male=True)]
    assert pick(*geese, *turkeys) == 7
    # a kept breeder before a bird, but after a spare beast; the size unread: a grown beast still
    assert pick(*turkeys, a(9, "DOG", 30000, kept=True)) == 9 and pick(cat, a(9, "DOG", 30000, kept=True)) == 5
    assert pick(*guinea, a(9, "YAK", None)) == 9 and pick() is None


FAKE = re.search(r'FAKE = r"""(.*?)"""', (ROOT / "tests" / "test_moods.py").read_text(encoding="utf-8"), re.S).group(1)


def moods_world():
    from lua_modules_util import module_src
    L = lua()
    W = L.execute(FAKE, module_src("ai-moods.lua"))
    W.reset()
    L.execute("""local W = ...
      W.saved = {}
      W.env.dfhack.persistent = {getSiteData = function(k, d) return W.saved[k] or d end,
                                 saveSiteData = function(k, v) W.saved[k] = v end}
      W.env.dfhack.job.getHolder = function() return {id = 1} end
      W.env.STRUCK, W.env.CAREFUL, W.env.WATCH = nil, nil, {}
      function W.later(n) W.env.df.global.cur_year_tick = W.env.df.global.cur_year_tick + n end""", W)
    return L, W, W.env


@test("lua, passed by: an item on hand three days and never fetched counts no more for that request; nothing saved")
def _():
    L, W, M = moods_world()
    for _ in range(3):
        W.item(4, "iron", 150)                                   # the three first told, all out of reach
    W.item(4, "pig iron", 91)
    j = W.job(table(L, [{"t": 4, "q": 1}]), table(L, []))
    u = W.unit(5, j)
    a = M.mood_report(j, u)[1].avail
    assert a.enough and a.reach == 1
    W.later(2 * DAY)
    assert M.mood_report(j, u)[1].avail.enough
    W.later(DAY)
    a = M.mood_report(j, u)[1].avail
    assert not a.enough and a.reach == 0 and a.struck == 1, dict(a)
    assert list(W.saved.keys()) == []                            # a report writes nothing to the save
    j2 = W.job(table(L, [{"t": 4, "q": 1}]), table(L, []))
    assert M.mood_report(j2, W.unit(6, j2))[1].avail.enough      # another mood counts it
    M.WATCH[6], M.AVAIL_CACHE = None, L.table_from({})
    W.item(4, "iron", 2)                                         # another made: counted, its own three days
    W.later(700)
    assert M.mood_report(j, u)[1].avail.enough
    M.set_careful(False)                                         # the switch: the old counting
    assert M.mood_report(j, u)[1].avail.reach >= 1


@test("lua, no strike before a workshop is claimed, nor for an item that arrived yesterday")
def _():
    L, W, M = moods_world()
    j = W.job(table(L, [{"t": 4, "q": 1}]), table(L, []))
    u = W.unit(5, j)
    W.item(4, "iron", 2)
    M.dfhack.job.getHolder = L.eval("function() return nil end")
    for _ in range(6):
        W.later(DAY)
        assert M.mood_report(j, u)[1].avail.enough
    M.dfhack.job.getHolder = L.eval("function() return {id = 1} end")
    M.mood_report(j, u)
    W.later(2 * DAY)
    M.mood_report(j, u)
    assert M.mood_report(j, u)[1].avail.enough


@test("lua, the count dropped at once when its item is taken (it read 'enough' for half a day)")
def _():
    L, W, M = moods_world()
    hide = W.item(5, "leather", 2)
    j = W.job(table(L, [{"t": 5, "q": 1}]), table(L, []))
    u = W.unit(5, j)
    assert M.mood_report(j, u)[1].avail.enough
    hide.flags.in_job = True                                     # the quiver order's job took it
    a = M.mood_report(j, u)[1].avail
    assert not a.enough and a.job == 1, dict(a)
    hide.flags.in_job = False
    W.later(700)
    assert M.mood_report(j, u)[1].avail.enough
    hide.flags.forbid = True                                     # and forbidden: no more "enough" either
    a = M.mood_report(j, u)[1].avail
    assert not a.enough and a.forbidden_reach == 1, dict(a)


@test("lua, free_items: two hides and one wanted, one free and two forbidden: both freed (the free one answers once)")
def _():
    L, W, M = moods_world()
    W.item(5, "leather", 2)
    shut = [W.item(5, "leather", x, table(L, {"forbid": True})) for x in (3, 4)]
    W.unit(7, W.job(table(L, [{"t": 5, "q": 2}, {"t": 5, "q": 1}]), table(L, [])))
    r = M.free_items(7, False, 10)
    assert r.ok and r.freed == 2 and not any(h.flags.forbid for h in shut), dict(r)


@test("lua, one item, one request: neither two of a mood's nor two moods' count on it")
def _():
    L, W, M = moods_world()
    W.item(5, "leather", 2)
    j1 = W.job(table(L, [{"t": 5, "q": 1}, {"t": 5, "q": 1}]), table(L, []))
    j2 = W.job(table(L, [{"t": 5, "q": 1}]), table(L, []))
    u1, u2 = W.unit(5, j1), W.unit(6, j2)
    r = M.mood_report(j1, u1)
    assert r[1].avail.enough and not r[2].avail.enough
    assert not M.mood_report(j2, u2)[1].avail.enough


def feat_world():
    from lua_modules_util import donow
    L = lua()
    return L, L.execute(r"""local src, donow = ...
    local function vec(l) return l end
    local W = {saved = {}, jobs = {}, marked = {}, units = {}}
    local env = setmetatable({}, {__index = _G})
    env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
    local other = setmetatable({}, {__index = function(t, k) t[k] = {} return t[k] end})
    W.other = other
    env.df = {job_type = {[1] = 'TanX', [2] = 'CustomReaction', [3] = 'FellTree', [4] = 'ButcherAnimal'},
              furnace_type = {[1] = 'WoodFurnace'}, workshop_type = {[1] = 'Farmers'},
              unit = {find = function(id) return W.units[id] end},
              global = {world = {items = {other = other}, buildings = {other = other}, jobs = {list = W.jobs}},
                        plotinfo = {burrows = {list = {}}, alerts = {civ_alert_idx = 0}}}}
    env.dfhack = {matinfo = {decode = function(it) return {getToken = function() return it.tok end} end},
      items = {getPosition = function(it) return it.x, 1, 1 end},
      units = {getPosition = function(u) return u.x, 1, 1 end},
      maps = {getWalkableGroup = function(p) return p.x < 100 and 1 or 2 end,
              getPlantAtTile = function(x) return {x = x} end},
      designations = {markPlant = function(p) W.marked[#W.marked + 1] = p.x return true end},
      burrows = {}}
    env.require = function() return {listpairs = ipairs} end
    local mods = {}
    W.mods = mods
    mods['ai-util'] = {abs_tick = function() return W.tick end, citizens = function() return W.cits end,
      danger_spots = function() return W.dangers or {} end,
      near_danger = function(l, x) for _, d in ipairs(l) do if math.abs(d.x - x) < 25 then return true end end return false end,
      site_get = function(k, d) return W.saved[k] or d end, site_put = function(k, v) W.saved[k] = v end,
      deep_copy = function(v) local function c(x) if type(x) ~= 'table' then return x end
                              local o = {} for k, y in pairs(x) do o[k] = c(y) end return o end return c(v) end}
    mods['ai-moods'] = {CLOTH_DIM = 10000, careful = function() return true end, struck_items = function() return W.struck or {} end,
      cloth_kind = function(it) return it.kind end, item_standing = function(it) return it.st or 'free' end,
      mood_report = function() return W.missing or {} end}
    mods['ai-mood-help'] = {gathering_moods = function() return W.moody or {} end}
    mods['ai-forestry'] = {FOREST_KEY = 'f', census = function() return {trees = W.trees} end,
      census_sliced = function() return {trees = W.trees} end, unsafe_zs = function() return {[9] = true} end}
    mods['ai-siege'] = {MOOD_SHOP_KEYS = {}, place_mood_shop = function(k, dry) return {ok = true, kind = k} end}
    mods['ai-feat-donow'] = donow
    env.reqscript = function(n) return mods[n] or error('no ' .. n) end
    W.tick = 1000
    W.cits = {{x = 5}, {x = 6}, {x = 150}}
    assert(load(src, 'ai-feat-moods', 't', env))()
    W.env = env
    return W""", (LUA / "ai-feat-moods.lua").read_text(encoding="utf-8"), donow(L))


def item(L, tok="", x=2, n=1, dim=10000, **kw):
    it = L.eval("function(tok, x, n, dim) return {tok = tok, x = x, getStackSize = function() return n end, "
                "getTotalDimension = function() return dim end} end")(tok, x, n, dim)
    for k, v in kw.items():
        it[k] = table(L, v)
    return it


@test("lua, mood_stock: metal bars without coal, whole cloth by fibre, only what lies in the fort's walk; the clock")
def _():
    L, W = feat_world()
    W.other.BAR = L.table_from([item(L, "INORGANIC:IRON"), item(L, "COAL:COKE", n=30), item(L, "SOAP"),
                                item(L, "INORGANIC:PIG_IRON"), item(L, "INORGANIC:COPPER", st="hospital")])
    W.other.CLOTH = L.table_from([item(L, kind="silk"), item(L, kind="silk", dim=6000), item(L, kind="plant", x=150)])
    W.other.WOOD = L.table_from([item(L, x=150), item(L, x=160)])
    W.trees = table(L, [{"x": 20, "y": 1, "z": 1, "where": "surface"}, {"x": 150, "y": 1, "z": 1, "where": "surface"},
                        {"x": 30, "y": 1, "z": 9, "where": "cavern"}])
    W.moody = L.table_from([L.eval("{id = 7, job = {mood_timeout = 14400, current_job = {}}}")])
    W.missing = L.table_from([])
    r = W.env.stock_report()
    assert not r.error, r.error
    assert (r.bars, r.pig_iron, r.silk, r.plant, r.logs, r.far.logs) == (1, 1, 1, 0, 0, 2), dict(r)
    assert r.trees.near == 1 and r.clocks["7"] == 14400
    W.cits = L.table_from([])                                    # nobody stands anywhere: unknown, not zero
    W.env.MEMO = L.table_from({})
    r = W.env.stock_report()
    assert r.error and r.bars is None


@test("lua, mood_fell: the nearest reachable trees, none near a danger, in the grove or cut off; a second call waits")
def _():
    L, W = feat_world()
    W.trees = table(L, [{"x": x, "y": 1, "z": 1, "where": "surface"} for x in (90, 40, 12, 10, 8, 150)])
    W.saved.f = L.eval("{grove = {x1 = 12, x2 = 12, y1 = 1, y2 = 1, z = 1}}")
    fell = W.env.FEATURE.actions.mood_fell
    assert "burrows" in fell(table(L, {})).error                  # unread: no tree outside
    W.mods["ai-near-gates"] = table(L, {"BURROW_NAME": "AI near gates"})
    r = fell(table(L, {"limit": 3, "dry_run": True}))
    assert r.ok and r.marked == 3 and not list(W.marked.values())
    r = fell(table(L, {"limit": 3}))
    assert r.ok and list(W.marked.values()) == [8, 10, 40], (dict(r), list(W.marked.values()))
    r = fell(table(L, {"limit": 3}))
    assert not r.ok and r.waiting
    W.dangers = table(L, [{"x": 20, "y": 1, "z": 1}])
    assert list(W.marked.values())[-1] == 40 and fell(table(L, {"limit": 1})).ok and list(W.marked.values())[-1] == 90
    alerts = W.env.df["global"].plotinfo.alerts
    W.dangers = table(L, [])
    W.trees = table(L, [{"x": 30, "y": 1, "z": 1, "where": "surface"}, {"x": 60, "y": 1, "z": 1, "where": "surface"}])
    for idx in (1, None):                                         # the alarm up, or unread: none
        alerts.civ_alert_idx = idx
        assert "alarm" in fell(table(L, {})).error
    alerts.civ_alert_idx = 0
    W.env.df["global"].plotinfo.burrows.list = table(L, [{"name": "AI near gates", "units": [1]}])
    W.env.dfhack.burrows.isAssignedTile = L.eval("function(b, p) return p.x == 60 end")
    n = len(list(W.marked.values()))
    assert fell(table(L, {})).ok and list(W.marked.values())[n:] == [60]      # only near the gates
    W.env.dfhack.burrows.isAssignedTile = L.eval("function() return false end")
    W.trees = table(L, [{"x": 30, "y": 1, "z": 1, "where": "surface"}])
    assert "near the gates" in fell(table(L, {})).error
    # (cross round) the leash let a cutter go for scarce wood: the far tree is felled; not under the curfew
    W.env.df.unit_labor = table(L, {"CUTWOOD": 10})
    W.env.dfhack.units.isDead = L.eval("function() return false end")
    W.units[44] = L.eval("{id = 44, burrows = {}, status = {labors = {[10] = true}}}")
    arr = L.eval("{leash = {on = true, wood = true, exempt = {44}}, moon = {on = true}}")
    W.mods["ai-feat-arrivals"] = table(L, {"report": L.eval("function(a) return function() return a end end")(arr)})
    assert not fell(table(L, {})).ok
    arr.moon.on = False
    W.units[44].burrows = table(L, [1])
    assert not fell(table(L, {})).ok
    W.units[44].burrows = table(L, [])
    assert fell(table(L, {})).ok and list(W.marked.values())[-1] == 30
    W.trees = table(L, [])
    assert fell(table(L, {})).rejected


@test("lua, mood_rush: the hide's tanning and the butchering done now, another job left alone; mood_place_shop")
def _():
    L, W = feat_world()
    W.moody = L.table_from([L.eval("{id = 7, job = {current_job = {}}}")])
    W.missing = table(L, [{"item": "SKIN_TANNED", "avail": {"reach": 0}}])
    W.env.df["global"].world.jobs.list = table(L, [{"job_type": 2, "reaction_name": "TAN_A_HIDE", "flags": {}},
                                                   {"job_type": 4, "flags": {}}, {"job_type": 3, "flags": {}}])
    r = W.env.FEATURE.actions.mood_rush(table(L, {}))
    jobs = W.env.df["global"].world.jobs.list
    assert r.ok and r.jobs == 2 and jobs[1].flags.do_now and jobs[2].flags.do_now and not jobs[3].flags.do_now
    assert W.env.FEATURE.actions.mood_rush(table(L, {})).rejected
    place = W.env.FEATURE.actions.mood_place_shop
    assert place(table(L, {"kind": "WoodFurnace"})).ok and W.mods["ai-siege"].MOOD_SHOP_KEYS.WoodFurnace == "ew"
    assert place(table(L, {"kind": "Still"})).rejected


@test("lua, slaughter_one: `big` takes the dog, `force` passes a marked one by, a marked chick holds nothing; without: old")
def _():
    from lua_modules_util import bridge_part_src
    src = (ROOT / "tests" / "test_item13_mood_butcher.py").read_text(encoding="utf-8")
    act_env = re.search(r'ACT_ENV = r"""(.*?)"""', src, re.S).group(1)
    act_env = act_env.replace("find = function() return {creature_id = 'PEAFOWL'} end",
                              "find = function(r) return {creature_id = r == 2 and 'DOG' or 'BIRD_GUINEAFOWL'} end")
    act_env = act_env.replace("u.race = 1;", "u.race = u.dog and 2 or 1; u.body = {size_info = {size_cur = u.size}};")
    act_env = act_env.replace("isAdult = function() return true end", "isAdult = function(u) return u.young ~= true end")
    act_env = act_env.replace("    error('no ' .. name)", "    if name == 'ai-mood-animals' then return ANIMALS end\n"
                              "    error('no ' .. name)")
    L = lua()
    animals = L.eval("setmetatable({}, {__index = _G})")
    L.eval("function(s, e) assert(load(s, 'ai-mood-animals', 't', e))() end")(
        (LUA / "ai-mood-animals.lua").read_text(encoding="utf-8"), animals)
    L.globals().ANIMALS = animals

    def act(units, **a):
        env = L.execute(act_env, bridge_part_src("ai-bridge-actions"), table(L, units))
        return dict(env.act_slaughter_one(table(L, dict({"mood": True, "mood_unit": 5}, **a))))
    chicks = [{"id": i, "born": i, "size": 200, "young": True} for i in range(1, 5)]
    dog = {"id": 9, "born": 9, "size": 30000, "dog": True}
    assert act(chicks + [dog], big=True)["unit_id"] == 9 and act(chicks + [dog], big=True)["tier"] == 3
    grown = [{"id": i, "born": i, "size": 1600} for i in range(1, 5)]
    assert act(grown + [dog])["unit_id"] == 1                      # the old choice: the most numerous kind
    marked = dict(dog, id=8, marked=True)
    assert act([marked, dog], big=True).get("waiting") and act([marked, dog], big=True, force=True)["unit_id"] == 9
    # a marked dog is no breeder left: the other of the pair is the last one, a cat-sized beast goes first
    pair = [dict(marked, male=True), dict(dog, male=False), dict(dog, id=10, male=True)]
    r = act(pair + [{"id": 20, "born": 20, "size": 1600}], big=True, force=True)
    assert r.get("last_pair") is True, r
    assert act([dict(chicks[0], marked=True), dog], big=True)["unit_id"] == 9
    assert act([dict(chicks[0], marked=True), dog]).get("waiting")


@test("lua, hard stone: a plain boulder answers '2 stones (hard)' (27 requests read none on 5 Dec, all fetched)")
def _():
    L, W, M = moods_world()
    M.df.item_type[6], M.df.item_type.BOULDER = "BOULDER", 6
    M.df.items_other_id.BOULDER = "BOULDER"
    M.dfhack.matinfo.decode = L.eval("function() return {toString = tostring, material = {flags = {IS_STONE = true}}} end")
    M.dfhack.job.isSuitableMaterial = L.eval("function(ji) return ji.flags3.hard ~= true end")
    stone = L.eval("function() return {id = 77, x = 2, flags = {}, getType = function() return 6 end, "
                   "getSubtype = function() return -1 end, getMaterial = function() return 0 end, "
                   "getMaterialIndex = function() return 3 end, getStackSize = function() return 1 end} end")()
    M.df["global"].world["items"].other.BOULDER = L.eval("function(s) return {[0] = s} end")(stone)
    j = W.job(table(L, [{"t": 6, "q": 1, "mt": 0}]), table(L, []))
    j.job_items[0].flags3.hard = True
    u = W.unit(5, j)
    assert M.mood_report(j, u)[1].avail.enough
    M.set_careful(False)
    assert not M.mood_report(j, u)[1].avail.enough


@test("files: Lua compiles, each under 60,000 bytes; the DF names used exist in 53.17")
def _():
    L = lua()
    for n in ("ai-feat-moods", "ai-mood-animals", "ai-moods", "ai-bridge-actions-works"):
        b = (LUA / f"{n}.lua").read_bytes()
        assert len(b) < 60000, (n, len(b))
        ok = L.eval("function(s) local f, e = load(s, 'x', 't') return f ~= nil or e end")(b.decode("utf-8"))
        assert ok is True, (n, ok)
    names = (ROOT / "tests" / "fixtures" / "df-names.json").read_text(encoding="utf-8")
    src = (LUA / "ai-feat-moods.lua").read_text(encoding="utf-8")
    block = src[src.index("local FIBRE_JOBS"):src.index("-- the units gathering")]
    for j in set(re.findall(r"'([A-Z][A-Za-z]+)'", block)):
        assert f'"{j}"' in names, j


if __name__ == "__main__":
    finish()
