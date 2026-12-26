"""A grown fort played for a year without a game (0.114): which rules undo each other, over time.

    python tools/loop_sim.py [--states <report .json[.gz]> ...] [--tree <checkout>] [--days 336] [--jobs 2] [--json out.json]
                             [--calm] [--base <older checkout>]
    python tools/loop_sim.py --journal <journal.jsonl> ...        the same lists read from what a real game did

tools/replay_answers.py asks "what if the game does nothing?" of a report that stands still. Here everything works, and
takes its time: the planner's own cycle (note_cycle, plan, select, never gate, record, the effect ledger) every game
day, and once more half a day later while steps wait for a slot (a real fort: 1 to 3 cycles a day), on saved reports (STATES: forts B and C, and game 4), while
  * an order is worked off in days, uses its stuff and fills the stock; people drink, eat and wear cloth and wood down
  * a level is dug at 9 tiles a miner and day, furnished in 12 days; anything built stands after DELAY days
  * squads move and change at once; while the alarm keeps people in their burrow no order and no digging goes on
  * migrants, a caravan, frost, idle weeks and busy ones, petitions, two bands of goblins (--calm: none)
Lists: rules that UNDO each other (the value one wrote back to what it was, or a number moved the other way, within
BACK days), what was done over MANY times with no effect to see, what eats the SLOTS, rules without a TURN.

What it can't show: walking, refusals, who does the work, whether an "ok" was true. An action type marked "no model"
changes nothing here because nobody wrote it down (replay_answers.WRITERS, MORE below): it says nothing about the rule.
So check each finding against a journal of a real game (--journal) and the code.
"""

from __future__ import annotations

import argparse
import gzip
import json
import math
import os
import pickle
import random
import subprocess
import sys
import tempfile
import time
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.append(str(HERE))
import levels_stand as LS  # noqa: E402
import replay_answers as RA  # noqa: E402
from replay_answers import _add, _at, _row, _rows  # noqa: E402

FIX = HERE.parent / "tests" / "fixtures"
STATES = [FIX / "f110" / "states" / "g-y257-autumn.json.gz", FIX / "f110" / "states" / "c-y254-winter.json.gz",
          FIX / "f114" / "states" / "game4-y257-autumn.json.gz"]
STEP, DAY, BACK, MANY, WARM = 1, 1200, 28, 8, 14      # (WARM: the first days with an empty memory count for nothing)
AGAIN = 12                                            # so many orders of one thing by one rule a year are listed
SMALL_SHARE = 0.02                                    # a number moved by less than this share is no quarrel
RAIDS = ((60, 8, 6), (220, 6, 14))                    # (first day, days, goblins)
PETITIONS = (20, 45, 90, 150, 215, 290)

# recipe (a part of its name) -> (what it fills, each; what it uses, each)
MADE = (("brew_drink", {"stocks.drink": 25}, {"stocks.plants": 5}),
        ("meal", {"stocks.prepared_meals": 8, "supplies.good_meals": 4}, {"stocks.plants": 3}),
        ("cut_gems", {"stocks.cut_gems": 1}, {"stocks.rough_gems": 1}), ("encrust", {}, {"stocks.cut_gems": 1}),
        ("bolts", {"stocks.ammo": 25}, {"stocks.metal_bars": 0.5}), ("barrel", {"stocks.barrels": 1, "stocks.barrels_free": 1}, {"stocks.wood": 1}),
        ("large_pot", {"stocks.barrels": 1, "stocks.barrels_free": 1, "supplies.empty_pots": 1}, {"stocks.boulders": 1}),
        ("bin", {"stocks.bins": 1, "stocks.bins_free": 1}, {"stocks.wood": 1}), ("blocks", {"stocks.blocks": 4, "stocks.blocks_free": 4}, {"stocks.boulders": 1}),
        ("mechanisms", {"stocks.mechanisms": 1, "stocks.mechanisms_free": 1}, {"stocks.boulders": 1}),
        ("chain", {"stocks.chains": 1, "stocks.chains_free": 1}, {"stocks.metal_bars": 1}), ("rope", {"stocks.chains": 1, "stocks.chains_free": 1}, {"stocks.cloth": 1}),
        ("_bed", {"supplies.beds": 1}, {"stocks.wood": 1}), ("door", {"supplies.doors": 1}, {"stocks.boulders": 1}),
        ("table", {"supplies.tables": 1}, {"stocks.boulders": 1}), ("chair", {"supplies.chairs": 1}, {"stocks.boulders": 1}),
        ("chest", {"supplies.chests": 1}, {"stocks.boulders": 1}), ("cabinet", {"supplies.cabinets": 1}, {"stocks.boulders": 1}),
        ("bucket", {"supplies.buckets": 1}, {"stocks.wood": 1}), ("crutch", {"supplies.crutches": 1}, {"stocks.wood": 1}),
        ("bag", {"supplies.empty_bags": 1, "supplies.bag_use.empty": 1, "supplies.bag_use.bags": 1}, {"stocks.cloth": 1}),
        ("flask", {"military.gear.flasks_free": 3}, {"stocks.metal_bars": 1}), ("waterskin", {"military.gear.flasks_free": 1}, {"stocks.leather": 1}),
        ("weave", {"stocks.cloth": 1}, {"stocks.thread": 1}), ("process_plants", {"stocks.thread": 1}, {"stocks.plants": 1}),
        ("mill_plants", {"supplies.flour": 5}, {"stocks.plants": 1}), ("milk_creature", {"supplies.milk": 1}, {}), ("cheese", {"stocks.cheese": 1}, {"supplies.milk": 1}),
        ("coke", {"supplies.fuel": 3}, {}), ("charcoal", {"supplies.fuel": 1}, {"stocks.wood": 1}), ("ash", {"supplies.ash": 1}, {"stocks.wood": 1}),
        ("soap", {"supplies.soap": 1}, {}), ("smelt", {"stocks.metal_bars": 4}, {}), ("steel", {"stocks.metal_bars": 1}, {}), ("pig_iron", {"stocks.metal_bars": 1}, {}),
        ("shear", {"stocks.thread": 1}, {}), ("webs", {"stocks.thread": 1}, {}), ("slab", {"supplies.memorial_slabs": 1}, {"stocks.boulders": 1}))
# days until what was asked for stands
DELAY = {"place_well": 14, "place_traps": 8, "fortify_entrance": 14, "build_gatehouse": 21, "place_gate_lever": 6, "link_lever": 6, "fortify_post": 8,
         "place_siege_shop": 8, "farm_plots": 6, "place_mood_shop": 6, "food_pile": 2, "were_vault": 14, "place_display": 6, "coffins_anywhere": 6,
         "house_dwarves": 6, "cavern_way": 6, "clear_miasma": 2, "mark_dump": 0, "entomb_dead": 4, "bodies_clear": 0, "carry_first": 4,
         "library_first": 4, "polish_room": 14, "quarry": 8, "fell_near": 4, "mood_fell": 4, "inner_depot": 14, "assign_kit": 4, "assign_weapons": 4,
         "assign_quivers": 2, "assign_bolts": 4, "fix_gear_gaps": 4, "gear_flasks": 4, "engrave_project": 0, "answer_petition": 0}


def _num(v) -> float:
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else 0


# ---- what more actions do to the report (over replay_answers.WRITERS) ---------------------------------------------

def _petition(w, a, r):
    for way in ("petitions.pending", "needs.petitions", "meetings.requests"):
        head, _, last = way.rpartition(".")
        d = _at(w, head, False)
        if isinstance(d, dict) and isinstance(d.get(last), list):
            gone = [q for q in d[last] if isinstance(q, dict) and q.get("id") == a.get("id")]
            d[last] = [q for q in d[last] if q not in gone]
            if way == "petitions.pending" and a.get("accept") and isinstance(d.get("agreed"), list):
                d["agreed"] += [{**{k: v for k, v in q.items() if k in ("id", "loc", "profession", "tier")}, "days": 0} for q in gone]


def _hospital_cap(w, a, r):
    """Its piece carried out; the doctors fetch no more than the new mark."""
    for k, n in (a.get("set_out") or {}).items():
        _add(w, f"supplies.hospital.{k}", -_num(n), 0)
        _add(w, f"stocks.{k}", _num(n))


def _first(*ways):
    def do(w, a, r):
        ids = set(a.get("orders") or a.get("ids") or [])
        for way in ways:
            for q in _rows(w, way):
                if q.get("id") in ids:
                    q["_fast"] = True
                    if isinstance(q.get("jobs"), dict):
                        q["jobs"].update(first=1, working=1)
    return do


def _flasks(w, a, r):
    g = _at(w, "military.gear", False)
    if isinstance(g, dict):
        n = min(int(a.get("limit") or 1), int(_num(g.get("flasks_free"))))
        g["flasks_free"] = _num(g.get("flasks_free")) - n
        for k in ("flasks_assigned", "flasks_carried"):
            g[k] = _num(g.get(k)) + n
        g["flasks_fillable"] = max(0, _num(g.get("flasks_fillable")) - n)


def _brew_kinds(w, a, r):
    q = _at(w, "farms_kitchen", False)
    if isinstance(q, dict):
        q["_kinds"] = True
    kinds = _at(w, "supplies.drink_by_kind", False)
    if isinstance(kinds, dict) and kinds:                     # the brews are of other plants from now on
        few = sorted((k for k in kinds if isinstance(kinds[k], int)), key=lambda k: kinds[k])[:3]
        for k in few:
            kinds[k] += 25


def _halls(w, a, r):
    for q in _rows(w, "show_halls.halls"):
        if q.get("zone") == a.get("zone_id"):
            if a.get("step") == "engrave":
                q.update(engraved=_num(q.get("engraved")) + _num(q.get("smooth")), smooth=0, plain=0, to_engrave=0, waiting=0, value=_num(q.get("value")) + 10 * _num(q.get("tiles")))
            else:
                q.update(smooth=_num(q.get("smooth")) + _num(q.get("rough")), rough=0)


def _terms(w, a, r):
    q = _at(w, "trade", False)
    if isinstance(q, dict):
        q["terms"] = {k: v for k, v in a.items() if k != "type"}


def _haulers(w, a, r):
    """On the haulers' detail; off it (relieved), or back on it."""
    n = int(a.get("count") or 1)
    if a.get("type") == "add_haulers" or a.get("back"):
        _add(w, "hauling.haulers.any", n)
        if a.get("back"):
            _add(w, "hauling.haulers.relieved", -n, 0)
            _add(w, "hauling.haulers.relieved_stale", -n, 0)
    else:
        _add(w, "hauling.haulers.any", -n, 0)
        _add(w, "hauling.haulers.relieved", n)
    ck = _at(w, "supplies.cooks", False)
    if isinstance(ck, dict) and isinstance(a.get("cooks"), list) and "staffed" in ck:
        ck["staffed"] = list(a["cooks"])
        for q in _rows(w, "supplies.cooks.free"):
            if q.get("id") in ck["staffed"]:
                q.update(cook=True, hauls=False, away_days=0)


def _wood_alone(w, a, r):
    q, on = _at(w, "wood", False), a.get("on") is True
    if isinstance(q, dict):
        for c in _rows(w, "wood.cutters"):
            c["focus"] = on
        q.update(focus=len(_rows(w, "wood.cutters")) if on else 0, focus_stale=0)


def _vein(w, a, r):
    """A tunnel to a vein or into the dark: tiles to dig, then gems."""
    n = int(a.get("count") or 39)
    _add(w, "labor.dig", n)
    x = _at(w, "labor")
    x["_vein"] = [*x.get("_vein", []), [n, "stocks.rough_gems" if a.get("metal") == "GEM" else None]]


def _tree_far(w, a, r):
    for k in ("far_open", "far_lift", "wide_all", "wide_open"):
        if isinstance((_at(w, "wood") or {}).get(k), int):
            w["wood"][k] = 0


def _site(w, a, r):
    if a.get("kind") == "depot":
        _add(w, "buildings.other.TradeDepot", 1)
    if a.get("kind") == "dump":
        for way in ("bodies.dumps", "buildings.zones.Dump"):
            if isinstance(_at(w, way.split(".")[0], False), dict):
                _add(w, way, 1)
        if isinstance(_at(w, "disposal.dump_zones", False), list):
            w["disposal"]["dump_zones"].append({"id": 80001, "near_items": 0, "near_unmarked": 0, "near_dumped": 0})


def _tick(w) -> int:
    d = w.get("date") or {}
    return int(_num(d.get("year"))) * 336 * DAY + int(_num(d.get("tick")))


def _opened(w, a, r):
    RA._open(w, a, r)
    if isinstance(_at(w, "entrances", False), dict):
        w["entrances"]["armed"] = False


def _reserve(w, a, r):
    q = _at(w, "farms", False)
    if isinstance(q, dict):
        q["seed_bans"] = sorted((set(q["seed_bans"] if isinstance(q.get("seed_bans"), list) else []) | set(a.get("ban") or [])) - set(a.get("lift") or []))


def _unwanted(w, a, r):
    d = _at(w, "alerts", False)
    if isinstance(d, dict):
        d.update(total=0, by_type={})


def _scanned(w, a, r):
    for way in ("entrances", "siege", "killzones"):
        q = _at(w, way, False)
        if isinstance(q, dict):
            q["scanned"] = True
            if way == "entrances":
                q.update(scanned_tick=_tick(w), rescan=False)


def _squad_orders(w, a, r):
    RA._orders_of(w, a, r)
    if a.get("clear"):
        for i in [a.get("squad_id"), *(a.get("squad_ids") or [])]:
            for way in ("military.squads", "hunt.squads"):
                (_row(w, way, "id", i) or {}).update(sheltering=False, kill_ids=[])


def _traps(w, a, r):
    """The reply names the place at the entrance it was asked for (the planner books it by that)."""
    e = _row(w, "entrances.entrances", "id", a.get("entrance_id"))
    if e:
        r["at"] = {k: e.get(k) for k in "xyz"}
    _add(w, "buildings.other.Trap", int(a.get("count") or 1))


MORE = {"answer_petition": _petition, "hospital_cap": _hospital_cap, "orders_first": _first("orders"), "gear_flasks": _flasks,
        "farms_brew_kinds": _brew_kinds, "hall_work": _halls, "trade_terms": _terms, "add_haulers": _haulers, "relieve_haulers": _haulers,
        "seed_reserve": _reserve, "dismiss_alerts": _unwanted, "scan_entrances": _scanned,
        "near_gates": RA._set("near_gates.on", lambda a: bool(a.get("on"))), "wood_focus": _wood_alone, "open_gates": _opened, "mine_ore": _vein,
        "explore_dig": _vein, "tree_far": _tree_far, "place_surface": _site,
        "wood_crew": RA._set("wood.crew_want", lambda a: a.get("want")), "finish_landmark": RA._ended("done"),
        "name_squad": lambda w, a, r: RA._squad(w, a.get("squad_id")).update(name=a.get("name")),
        "hunt_recall": RA._orders_of, "squad_orders": _squad_orders, "place_traps": _traps}


DELAY.update(LS.DELAY)


def writers() -> dict:
    return {**RA.WRITERS, **MORE, **LS.WRITERS}


# ---- the fort between two looks -------------------------------------------------------------------------------------

class Fort:
    """The report as a world: `on()` moves it STEP days, `do()` carries out one accepted action."""

    def __init__(self, report: dict, calm: bool = False):
        self.w = {k: v for k, v in report.items() if not str(k).startswith("_") or k == "_errors"}
        self.day, self.calm, self.queue, self.changes = 0, calm, [], []
        self.fns, self.failed, self.built = writers(), Counter(), []
        self.adults0 = _num((_at(self.w, "dwarves") or {}).get("adults"))
        for o in _rows(self.w, "orders"):
            o["_till"] = 2 + (_num(o.get("id")) * 7) % 12
        for q in _rows(self.w, "projects.open"):
            q["_till"] = 12
        c = _at(self.w, "missions", False)
        if isinstance(c, dict) and isinstance(c.get("controllers"), list):       # (nobody would ever come home)
            c["controllers"] = [q for q in c["controllers"] if isinstance(q, dict) and q.get("away")]
        s = _at(self.w, "caverns.switches", False)
        if isinstance(s, dict):
            s.setdefault("apart", False)

    # -- an action
    def do(self, rule: str, a: dict, r: dict) -> None:
        fn = self.fns.get(str(a.get("type")))
        if fn:
            wait = DELAY.get(a["type"], 0)
            self.queue.append((self.day + wait, rule, fn, a, r))
            if not wait:
                self.land()

    def land(self) -> None:
        due = [q for q in self.queue if q[0] <= self.day]
        self.queue = [q for q in self.queue if q[0] > self.day]
        for _, rule, fn, a, r in due:
            before = {k: pickle.dumps(v, -1) for k, v in self.w.items()}
            men, dw = _num((_at(self.w, "military", False) or {}).get("soldiers")), _at(self.w, "dwarves")
            squads = _num(dw.get("in_squads"))
            try:
                fn(self.w, a, r)
            except Exception as e:  # noqa: BLE001
                self.failed[f"writer {a.get('type')}: {type(e).__name__}: {str(e)[:80]}"] += 1
            mil = _at(self.w, "military", False) or {}
            if isinstance(mil.get("soldiers_all"), int):                 # (the training squad's among them)
                mil["soldiers_all"] += _num(mil.get("soldiers")) - men
            if isinstance(dw.get("work_capable"), int):                  # (left as it was, each man sent home counted as off work,
                dw["work_capable"] = max(0, dw["work_capable"] - (_num(dw.get("in_squads")) - squads))     # and the army shrank to none)
            n = 0
            for k, v in self.w.items():
                old = before.get(k)
                if old is not None and pickle.dumps(v, -1) == old:
                    continue
                x, y = leaves(pickle.loads(old), k) if old is not None else {}, leaves(v, k)
                for way in x.keys() | y.keys():
                    if x.get(way) != y.get(way):
                        n += 1
                        self.changes.append((self.day, rule, a["type"], way, x.get(way), y.get(way)))
            r["_changed"] = n
        by = due[-1][1] if due else ""
        for o in _rows(self.w, "orders"):
            if "_till" not in o:
                o["_till"], o["_rule"] = self.day + 3 + min(12, int(_num(o.get("amount_total")) // 4)), by

    # -- time
    def on(self) -> None:
        from replay_states import later
        w = self.w
        self.day += STEP
        later(w, STEP)
        self.land()
        t = _num((w.get("date") or {}).get("tick")) // DAY
        people = _num(_at(w, "dwarves").get("total"))
        shut = w.get("civ_alert") is True
        self.eat(people)
        if not shut:
            self.make()
            self.dig()
        self.people(shut)
        self.season(int(t))
        if not self.calm:
            self.raids()

    def eat(self, n: float) -> None:
        w, k = self.w, STEP
        _add(w, "stocks.drink", -round(0.21 * n * k), 0)
        food = round(0.1 * n * k)
        for key in ("prepared_meals", "plants", "fish", "meat"):
            have = _num(_at(w, "stocks").get(key))
            take = min(food, have)
            _add(w, f"stocks.{key}", -take)
            food -= take
        for way, each in (("stocks.wood", 1.0), ("stocks.cloth", 0.3), ("stocks.thread", 0.2), ("supplies.fuel", 0.8), ("stocks.boulders", 0.5), ("stocks.ammo", 0.8)):
            if random.random() < each * k / math.ceil(each * k):
                _add(w, way, -math.ceil(each * k), 0)
        self.echo()

    def echo(self) -> None:
        """The same number in the other sections that say it."""
        w, s = self.w, _at(self.w, "stocks")
        drink, meals = _num(s.get("drink")), _num(s.get("prepared_meals"))
        for way, v in (("thirst.drink_total", drink), ("supplies.meal_servings", meals), ("provisions.meals.servings", meals),
                       ("supplies.wood_reach", _num(s.get("wood"))), ("supplies.brewable_plants", _num(s.get("plants")))):
            head, _, last = way.rpartition(".")
            d = _at(w, head, False)
            if isinstance(d, dict) and last in d:
                d[last] = v
        kinds = _at(w, "supplies.drink_by_kind", False)
        if isinstance(kinds, dict):
            nums = {k: v for k, v in kinds.items() if isinstance(v, int)}
            total = sum(nums.values())
            for k, v in nums.items():
                kinds[k] = round(v * drink / total) if total else 0

    def make(self) -> None:
        keep = []
        for o in self.w["orders"] if isinstance(self.w.get("orders"), list) else ():
            if not isinstance(o, dict) or o.get("_till", self.day + 4) > self.day + (3 if o.get("_fast") else 0):
                keep.append(o)
                continue
            recipe, n = str(o.get("recipe")), int(_num(o.get("amount_left")) or 1)
            for way in ("planned.list", "built_watch.list"):              # a piece that waited for it stands
                rows = _at(self.w, way, False)
                if isinstance(rows, list) and o.get("_rule") in ("planned_parts", "built_parts", "buildtime", "mechanisms", "furniture"):
                    del rows[:max(1, n)]
            if o.get("_rule") == "noble_value":
                for x in [x for q in _rows(self.w, "noble_demands.nobles") for x in q.get("rooms") or [] if isinstance(x, dict)]:
                    if _num(x.get("value")) < _num(x.get("need")):
                        x.update(value=_num(x.get("value")) + 60 * n, statues=_num(x.get("statues")) + n)
                        break
            if LS.arms(self.w, recipe, min(n, int(_num((_at(self.w, "stocks") or {}).get("metal_bars"))))):
                _add(self.w, "stocks.metal_bars", -n, 0)
                continue
            for part, gives, uses in MADE:
                if part in recipe:
                    for way, each in uses.items():
                        head, _, last = way.rpartition(".")
                        if each:
                            n = min(n, int(_num((_at(self.w, head) or {}).get(last)) // each))
                    for way, each in uses.items():
                        _add(self.w, way, -int(each * n), 0)
                    for way, each in gives.items():
                        _add(self.w, way, int(each * n))
                    break
        if isinstance(self.w.get("orders"), list):
            self.w["orders"] = keep

    def dig(self) -> None:
        w = self.w
        left = 9 * max(1, _num(_at(w, "labor").get("miners"))) * STEP
        for q in list(_rows(w, "projects.open")):
            d = q.get("dig")
            if q.get("phase") == "dig" and isinstance(d, dict):
                total = _num(d.get("total"))
                take = min(left, max(0, total - _num(d.get("dug"))))
                left -= take
                d["dug"] = _num(d.get("dug")) + take
                d.update(queued=max(0, total - d["dug"]), stuck=0, waiting=[])
                if d["dug"] >= total:
                    q.update(phase="furnish", furnish={"days": 0, "done": 0, "placed": 0, "sig": "", "waiting": {}}, _till=self.day + 12)
            elif q.get("phase") == "furnish":
                if self.day >= q.get("_till", 0):
                    w["projects"]["open"].remove(q)
                    RA._ended("done")(w, {"project_id": q.get("id")}, {})
                    self.stands(q)
                elif isinstance(q.get("furnish"), dict):
                    q["furnish"]["days"] = _num(q["furnish"].get("days")) + STEP
        lb, veins = _at(w, "labor"), []
        for n, what in lb.get("_vein", []):
            take = min(left, n)
            left -= take
            if n > take:
                veins.append([n - take, what])
            elif what:
                _add(w, what, 8)
        lb["_vein"] = veins
        lb["dig"] = sum(_num((q.get("dig") or {}).get("queued")) for q in _rows(w, "projects.open")) + sum(n for n, _ in veins)
        for way, n in (("smoothing.open", 10), ("carry.waiting", 5), ("smoothing.later", 0)):
            _add(w, way, -n * STEP, 0)

    def stands(self, q: dict) -> None:
        a = q.get("_asked") or {}
        for shop in a.get("shops") or []:
            RA._shop(self.w, {"kind": shop}, {})
        n = int(_num(a.get("rooms") or a.get("suites") or a.get("beds")))
        if n:
            _add(self.w, "buildings.other.Bed", n)
            for k in ("adults_roomless", "lack_room", "rough", "rough_housed", "children_roomless"):
                if isinstance((_at(self.w, "homes") or {}).get(k), int):
                    _add(self.w, f"homes.{k}", -n, 0)
        LS.level(self.w, str(q.get("kind")), a)
        self.built.append([self.day, str(q.get("kind")), a.get("shops") or [], q.get("_why")])

    def people(self, shut: bool) -> None:
        w, d = self.w, _at(self.w, "dwarves")
        more = {80: 7, 250: 9}.get(self.day % 336, 0)                     # migrants
        if more:
            for way in ("dwarves.total", "dwarves.adults", "dwarves.work_capable", "homes.adults", "homes.citizens", "homes.adults_roomless", "homes.rooms_wanted", "labor.adults", "military.draft_pool",
                        "needs.clothing.citizens", "citizens_taste.adults", "citizens_taste.citizens", "needs.social.citizens"):
                if isinstance((_at(w, way.rpartition(".")[0], False) or {}).get(way.rpartition(".")[2]), int):
                    _add(w, way, more)
            _at(w, "known.refused").pop("make_squad", None)            # (one among the newcomers can lead a squad)
        LS.dress(w)
        busy = self.day // 7 % 2 == 0
        workers = max(0, _num(d.get("adults")) - _num(d.get("in_squads")))
        idle = 0 if shut else int(workers * (0.03 if busy else 0.3))
        d.update(idle_adults=idle, idle_free=idle)
        q = _at(w, "needs.social", False)
        if isinstance(q, dict) and "idle" in q:
            q["idle"] = idle

    def season(self, t: int) -> None:
        w = self.w
        if t % 28 < STEP:                                              # a harvest
            _add(w, "stocks.plants", 6 * int(_num(_at(w, "farms").get("tiles")) or 60) // 4)
            for way, n in (("stocks.boulders", 10), ("stocks.rough_gems", 3), ("bodies.mark", 2), ("carry.waiting", 20)):
                _add(w, way, n)
            q = _at(w, "alerts", False)
            if isinstance(q, dict):
                q["total"] = _num(q.get("total")) + 5
        cold = t >= 252
        for way in ("thirst.frozen", "env_hazards.frost.frozen"):
            head, _, last = way.rpartition(".")
            x = _at(w, head, False)
            if isinstance(x, dict) and isinstance(x.get(last), bool):
                x[last] = cold
        tr = _at(w, "trade", False)
        if isinstance(tr, dict):
            here = 14 <= t % 84 < 28 and t < 252
            tr["caravans"] = [{"id": 900 + t // 84, "state": "AtDepot", "time_left": 1200 * (28 - t % 84), "civ": "The Boat of Plaiting"}] if here else []
        if any(self.day - STEP < p <= self.day for p in PETITIONS) and isinstance(_at(w, "petitions.pending", False), list):
            i = 90000 + self.day
            w["petitions"]["pending"].append({"applicant": {"entities": 1}, "days": 1, "id": i, "loc": "GUILDHALL", "tier": 1, "type": "Location",
                                              "profession": ("FARMER", "CRAFTSMAN")[self.day % 3 % 2]})
        for q in _rows(w, "missions.controllers"):                      # home after a month
            q.setdefault("_back", self.day + 28)
        c = _at(w, "missions", False)
        if isinstance(c, dict) and isinstance(c.get("controllers"), list):
            c["controllers"] = [q for q in c["controllers"] if not isinstance(q, dict) or q["_back"] > self.day]

    def raids(self) -> None:
        o = _at(self.w, "others_on_map", False)
        if not isinstance(o, dict):
            return
        rest = [q for q in o.get("threats") or [] if not (isinstance(q, dict) and 70000 <= _num(q.get("id")) < 71000)]
        for first, days, n in RAIDS:
            if first <= self.day < first + days:
                gone = max(0, self.day - first - 2) * n // days          # the squads and the traps do their work
                near = max(10, 100 - 30 * (self.day - first))
                rest += [{"id": 70000 + first + i, "name": "Goblin", "race": "GOBLIN", "invader": True, "hostile": True, "size": 6000, "layer": "upper_levels",
                          "can_reach_dwarves": True, "distance_to_nearest_dwarf": near, "depot_distance": near, "facts": 1, "facts_v": 2, "great_danger": False,
                          "flier": False, "strength": 1250, "wounds": 0, "pos": {"x": 80, "y": 170, "z": 169}} for i in range(gone, n)]
        o["threats"], o["threats_that_can_reach_dwarves"] = rest, sum(q.get("can_reach_dwarves") is True for q in rest)
        dead = {70000 + f + i for f, days, n in RAIDS for i in range(n) if self.day >= f + days}
        for q in _rows(self.w, "military.squads"):
            if set(q.get("kill_ids") or []) & dead:
                q.update(kill_ids=[], orders=0, ai_orders=0)

    def workers(self) -> int:
        """Of a hundred adults, how many are in no squad."""
        d = _at(self.w, "dwarves")
        return round(100 * (1 - _num(d.get("in_squads")) / max(1, _num(d.get("adults")))))

    def seen(self) -> dict:
        return strip(pickle.loads(pickle.dumps(self.w, -1)))


def strip(o):
    """The model's own marks (a leading _) are not in the report the planner gets."""
    if isinstance(o, dict):
        return {k: strip(v) for k, v in o.items() if not (isinstance(k, str) and k.startswith("_") and k != "_errors")}
    return [strip(x) for x in o] if isinstance(o, list) else o


def leaves(o, way: str = "") -> dict:
    """{path: value}; a row of a list goes by its id, so a list that grew is one new row."""
    out, todo = {}, [(way, o)]
    while todo:
        way, o = todo.pop()
        if isinstance(o, dict):
            todo += [(f"{way}.{k}", v) for k, v in o.items() if not str(k).startswith("_")]
        elif isinstance(o, list) and any(isinstance(x, dict) for x in o):
            todo += [(f"{way}[{x.get('id', i) if isinstance(x, dict) else i}]", x) for i, x in enumerate(o)]
        else:
            out[way] = json.dumps(o, sort_keys=True, default=str) if isinstance(o, list) else o
    return out


# ---- one play ---------------------------------------------------------------------------------------------------------

def play(tree: str, path: str, days: int, calm: bool, out: str) -> int:
    clock = [1_800_000_000.0]
    time.time = lambda: clock[0]
    time.monotonic = time.perf_counter = lambda: clock[0] - 1_799_000_000.0
    time.sleep = lambda s=0: None
    from replay_states import FAILED, act, read_state
    brain = str(Path(tree).resolve() / "brain")
    sys.path[:] = [brain] + [p for p in sys.path if p and Path(p).resolve() != HERE]
    import effect_ledger
    import planner
    import planner_upkeep as upkeep
    from digest import normalize
    from planner_attempts import attempt_text
    from planner_config import PLANNER_CONFIG
    from planner_core import Memory
    from planner_core_base import limit_exempt
    from planner_never import gate
    random.seed(0)
    answers = json.loads(gzip.decompress(RA.F110.joinpath("answers.json.gz").read_bytes()))
    f, m, ids = Fort(read_state(path), calm), Memory(), [90000]
    ate: Counter = Counter()                                      # (what took a slot, by type)
    real_take = upkeep.Slots.take

    def take(self, p, limit):
        was = self.ordinary
        got = real_take(self, p, limit)
        if self.ordinary > was and f.day >= WARM:
            ate[f"{act(p).get('type')} ({p.rule})"] += 1
        return got
    upkeep.Slots.take = take
    acts, crashes, slots, full_looks, looks, sets = {}, [], {}, 0, 0, []
    share, stores = [f.workers()], []
    half = False                                                  # the day's second cycle
    while f.day < days:
        s = f.seen()
        if half:
            s["date"]["tick"] += DAY // 2
        normalize(s)
        try:
            effect_ledger.cycle(s, "sim", PLANNER_CONFIG, m)
            notes = list(planner.note_cycle(s, m) or [])
            props, more = planner.plan(s, m)
            allowed, held = planner.select(props, s, m)
            allowed, _ = gate(allowed, s, m, [])
        except Exception as e:  # noqa: BLE001  (a crash is a result here)
            crashes.append([f.day, f"{type(e).__name__}: {str(e)[:200]}"])
            f.on()
            half = False
            clock[0] += STEP * RA.DAY_SECONDS
            continue
        crashes += [[f.day, x[:200]] for x in notes + more if isinstance(x, str) and FAILED.match(x) and "Error" in x]
        went = {str(p.rule) for p in allowed}
        why = {}
        for h in held:
            rule, _, words = str(h).partition(": ")
            why.setdefault(rule, words[:140])
        full = {r for r, x in why.items() if "action limit" in x}
        if f.day >= WARM:
            looks += 1
            full_looks += bool(full)
            for p in {str(p.rule): p for p in props}.values():
                q = slots.setdefault(str(p.rule), {"asked": 0, "went": 0, "full": 0, "run": 0, "worst": 0, "why": Counter(), "type": act(p).get("type")})
                q["asked"] += 1
                q["went"] += p.rule in went
                q["run"] = q["run"] + 1 if p.rule in full and p.rule not in went else 0
                q["full"] += p.rule in full
                q["worst"] = max(q["worst"], q["run"])
                if p.rule in why and p.rule not in went:
                    q["why"][why[p.rule]] += 1
        results = []
        for p in allowed:
            a = json.loads(json.dumps(act(p), default=str))
            r = RA.answer(a, "works", answers, ids)
            sets += [[f.day, str(p.rule), *x] for x in RA.setting(a, f.w)] if f.day >= WARM else []
            f.do(str(p.rule), a, r)
            e = _row(f.w, "entrances.entrances", "id", a.get("entrance_id")) if a.get("type") == "place_traps" else None
            if e and isinstance(m.atlas, dict):                      # (the bridge's own book of what it built)
                m.atlas.setdefault("registry", {})[f"traps:{e.get('x')},{e.get('y')},{e.get('z')}"] = {"n": a.get("count")}
            if a.get("type") == "start_project":
                q = _row(f.w, "projects.open", "id", r.get("project_id"))
                if q:
                    q["_asked"], q["_why"] = a, str(p.reason)[:160]
                    if isinstance(m.atlas, dict):
                        m.atlas.setdefault("registry", {})[f"level:{r.get('project_id')}"] = {"kind": a.get("kind"), "status": "built"}
            if f.day >= WARM:
                key = f"{p.rule}|{a.get('type')}|{attempt_text(a)[:200]}"
                q = acts.setdefault(key, {"days": [], "changed": 0, "modelled": a.get("type") in f.fns, "reason": str(p.reason)[:220], "free": bool(limit_exempt(p.rule))})
                q["days"].append(f.day)
                q["_r"] = q.get("_r", []) + [r]
            results.append((p, {k: v for k, v in r.items() if k != "_changed"}))
        try:
            planner.record(results, s, m)
            effect_ledger.note_actions(results, s, "sim", PLANNER_CONFIG)
        except Exception as e:  # noqa: BLE001
            crashes.append([f.day, f"record: {type(e).__name__}: {str(e)[:200]}"])
        clock[0] += STEP * RA.DAY_SECONDS / 2
        half = bool(full) and not half
        if half:
            continue
        clock[0] += STEP * RA.DAY_SECONDS / 2
        f.on()
        if f.day % 28 < STEP:                                      # [day, adults, soldiers, drink, meals]
            stores.append([f.day] + [int(_num((_at(f.w, a, False) or {}).get(b))) for a, b in (("dwarves", "adults"), ("dwarves", "in_squads"), ("stocks", "drink"), ("stocks", "prepared_meals"))])
    for q in acts.values():
        q["changed"] = sum(1 for r in q.pop("_r") if r.get("_changed"))
    Path(out).write_text(json.dumps({"acts": acts, "crashes": crashes + [[0, f"{k} x{n}"] for k, n in f.failed.items()], "slots": slots, "ate": ate, "looks": looks,
                                     "workers": share + [f.workers()],
                                     "full": full_looks, "sets": sets, "stores": stores, "built": f.built, "end": f.seen(), "changes": [c for c in f.changes if c[0] >= WARM], "days": days}, ensure_ascii=False), encoding="utf-8")
    return 0


# ---- the lists ----------------------------------------------------------------------------------------------------------

COUNTS = ("orders", "projects", "registry", "waterworks", "action_book")        # rows made and used up: no setting
STEPS = {("fortify_post", "fortify_post"), ("hall_work", "hall_work"), ("explore_dig", "explore_dig"), ("mine_ore", "explore_dig"),
         ("explore_dig", "mine_ore"), ("mine_ore", "mine_ore"), ("fell_near", "fell_near")}          # one work's steps, no quarrel


def undone(changes: list, sets: list, days: int) -> list[dict]:
    """[(rule > rule, what)] written back within BACK days, the most often first."""
    last: dict = {}
    got: dict = defaultdict(list)
    for day, rule, kind, way, old, new in changes:
        if way.split(".")[0].split("[")[0] in COUNTS:
            continue
        q = last.get(way)
        if q and 0 <= day - q[0] <= BACK:
            exact = new == q[3] and new != q[4]
            nums = all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in (old, new, q[3], q[4]))
            other = nums and (new - old) * (q[4] - q[3]) < 0 and min(abs(new - old), abs(q[4] - q[3])) > SMALL_SHARE * max(abs(old), 1)
            if (exact or other) and (q[2], kind) not in STEPS and not {q[1], rule} <= RA.ROTA:
                got[(q[1], q[2], rule, kind)].append((day, way, old, new, day - q[0]))
        last[way] = (day, rule, kind, old, new)
    out = []
    for (r1, k1, r2, k2), rows in got.items():
        when = sorted({d for d, *_ in rows})
        way = Counter(x[1] for x in rows).most_common(1)[0][0]
        one = next(x for x in rows if x[1] == way)
        out.append({"pair": f"{r1}/{k1} > {r2}/{k2}", "n": len(when), "what": way, "from": one[2], "to": one[3], "after": min(x[4] for x in rows), "days": when[:12]})
    seen = {(x["pair"].split(" > ")[0].split("/")[0], x["pair"].split(" > ")[1].split("/")[0]) for x in out}
    was: dict = {}
    more: dict = defaultdict(list)                              # what replay_answers.setting names, for types without a model
    for day, rule, thing, value in sets:
        q = was.get(thing)
        if q and str(value) != q[2] and 0 <= day - q[0] <= BACK and (q[1], rule) not in seen:
            more[(q[1], q[2], rule, str(value), thing)].append((day, day - q[0]))
        was[thing] = (day, rule, str(value))
    for (r1, v1, r2, v2, thing), rows in more.items():
        out.append({"pair": f"{r1} > {r2}", "n": len(rows), "what": thing, "from": v1, "to": v2, "after": min(x[1] for x in rows), "days": [x[0] for x in rows][:12]})
    return sorted(out, key=lambda x: (-x["n"], x["after"], x["pair"]))


def idle_asks(acts: dict) -> list[dict]:
    """Done over MANY times on one target, and most of them changed nothing (or nobody wrote down what it changes)."""
    out = []
    for key, q in acts.items():
        rule, kind, target = key.split("|", 2)
        n, dead = len(q["days"]), len(q["days"]) - q["changed"]
        if dead > MANY and kind != "work_order":
            out.append({"rule": rule, "type": kind, "target": target[:140], "n": n, "dead": dead, "modelled": q["modelled"], "reason": q["reason"], "days": q["days"][:8]})
    return sorted(out, key=lambda x: (not x["modelled"], -x["dead"], x["rule"]))


def orders(acts: dict, days: int) -> list[dict]:
    """The same thing ordered by one rule AGAIN times a year or more: does the order never mend what was short?"""
    by: dict = defaultdict(list)
    for key, q in acts.items():
        rule, kind, target = key.split("|", 2)
        if kind == "work_order":
            by[(rule, target.partition('"recipe":')[2].strip().partition('"')[2].partition('"')[0])].append(q)
    out = [{"rule": k[0], "type": k[1], "n": sum(len(q["days"]) for q in v), "reason": max(v, key=lambda q: q["days"][-1])["reason"],
            "modelled": any(part in k[1] for part, _, _ in MADE)} for k, v in by.items()]
    return sorted((x for x in out if x["n"] * 336 >= AGAIN * days), key=lambda x: (not x["modelled"], -x["n"]))


def turnless(slots: dict) -> list[dict]:
    """Asked on ten looks or more and never went; or waited over 14 looks on end for a slot."""
    out = []
    for rule, q in slots.items():
        if (q["asked"] >= 10 and not q["went"]) or q["worst"] > 14:
            why = max(q["why"].items(), key=lambda x: x[1])[0] if q["why"] else "?"
            out.append({"rule": rule, "type": q["type"], "asked": q["asked"], "went": q["went"], "worst": q["worst"], "why": why})
    return sorted(out, key=lambda x: (x["went"] > 0, -x["asked"], x["rule"]))


def lists(res: dict) -> dict:
    return {"undone": undone(res["changes"], res["sets"], res["days"]), "idle": idle_asks(res["acts"]), "orders": orders(res["acts"], res["days"]), "ate": res["ate"], "turnless": turnless(res["slots"]),
            "looks": res["looks"], "full": res["full"], "crashes": res["crashes"], "workers": res["workers"]}


def run(tree, states=None, days: int = 336, jobs: int = 2, calm: bool = False) -> dict:
    """{label: lists} of one tree, a process a fort."""
    todo = [(Path(p).name.split(".")[0], Path(p).resolve()) for p in (states or STATES)]
    env = {k: v for k, v in os.environ.items() if not k.startswith("DFAI_") and k not in ("APPDATA", "PYTHONPATH")}
    env.update(PYTHONHASHSEED="0", PYTHONUTF8="1", DFAI_STRATEGIST_SHADOW="0")
    got, going = {}, []
    with tempfile.TemporaryDirectory(prefix="dfai-loops-") as tmp:
        try:
            while todo or going:
                while todo and len(going) < max(1, jobs):
                    label, path = todo.pop(0)
                    work = Path(tmp) / label
                    work.mkdir()
                    log = open(work / "log.txt", "w+", encoding="utf-8", errors="replace")
                    going.append((label, work, log, subprocess.Popen(
                        [sys.executable, str(Path(__file__).resolve()), "--play", str(Path(tree).resolve()), str(path), str(days), "calm" if calm else "", str(work / "out.json")],
                        cwd=work, env={**env, "DFAI_LOG_DIR": str(work)}, stdout=log, stderr=subprocess.STDOUT)))
                label, work, log, proc = going.pop(0)
                code = proc.wait()
                log.seek(0)
                text = log.read()
                log.close()
                if code or not (work / "out.json").is_file():
                    raise RuntimeError(f"{label}: exit {code}\n{text[-2000:]}")
                got[label] = lists(json.loads((work / "out.json").read_text(encoding="utf-8")))
        finally:
            for *_, proc in going:
                proc.kill()
    return got


def journal(path) -> dict:
    """The same lists of a real game's journal: what was set to and fro, what was asked again and again."""
    sets, acts, first, day = [], defaultdict(list), None, 0
    why = {}
    for text in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            j = json.loads(text)
        except ValueError:
            continue
        a, d = j.get("action"), j.get("date")
        if j.get("kind") != "decision" or not isinstance(a, dict) or not isinstance(d, dict) or not isinstance(d.get("year"), int):
            continue
        day = d["year"] * 336 + int(_num(d.get("tick"))) // DAY
        first = day if first is None else first
        ok = isinstance(j.get("result"), dict) and j["result"].get("ok") is True
        if ok:
            sets += [[day - first, str(j.get("rule")), *x] for x in RA.setting(a, {})] + [[day - first, str(j.get("rule")), k, a.get(v)]
                     for t, k, v in (("kitchen_skill", "cooks' least skill", "min_level"), ("dig_crew", "dig crew", "size"), ("hall_crew", "hall crew", "want")) if a.get("type") == t]
        key = (str(j.get("rule")), str(a.get("type")), json.dumps({"recipe": a.get("recipe")} if a.get("type") == "work_order" else {k: v for k, v in a.items() if k != "type"}, sort_keys=True)[:140], ok)
        acts[key].append(day - first)
        why[key] = str(j.get("reason"))[:160]
    made = {"|".join(k[:3]): {"days": v, "reason": why[k]} for k, v in acts.items() if k[3]}
    idle = [{"rule": k[0], "type": k[1], "target": k[2], "n": len(v), "dead": len(v), "modelled": k[3], "reason": why[k], "days": v[:8]} for k, v in acts.items() if len(v) > MANY]
    return {"undone": undone([], sets, 0), "idle": sorted((x for x in idle if x["type"] != "work_order"), key=lambda x: -x["n"]),
            "orders": orders(made, max(1, day - (first or 0))), "ate": {}, "turnless": [], "looks": day - (first or 0), "full": 0, "crashes": []}


def show(got: dict, top: int = 25, real: bool = False) -> str:
    out, pairs, idle, made, less, ate = [], {}, {}, {}, {}, Counter()
    for label, x in got.items():
        out.append(f"{label}: " + (f"{x['looks']} days of a real journal" if real else f"{x['looks']} looks, {x['full']} with a step waiting for a slot; "
                                 f"in no squad: {x['workers'][0]}% of the adults, a year on {x['workers'][1]}%"))
        out += [f"  CRASH day {d}: {w}" for d, w in x["crashes"][:10]]
        ate.update(x["ate"])
        for key, rows, by in (("pair", x["undone"], pairs), ("rule", x["idle"], idle), ("rule", x["orders"], made), ("rule", x["turnless"], less)):
            for q in rows:
                k = (q[key], q.get("type"), q.get("what", "").split("[")[0] if key == "pair" else "")
                by.setdefault(k, []).append((label, q))

    def many(by):
        return sorted(by.values(), key=lambda v: (not v[0][1].get("modelled", True), -sum(q.get("n", q.get("asked", 0)) for _, q in v)))
    out += ["", f"## Rules that undo each other ({len(pairs)})"]
    for v in many(pairs)[:top]:
        q = max((q for _, q in v), key=lambda q: q["n"])
        out.append(f"{sum(x['n'] for _, x in v)}x in {len({s for s, _ in v})} fort(s): {q['pair']}: {q['what']} {str(q['from'])[:40]} -> {str(q['to'])[:40]}, soonest after {q['after']} d, days {q['days'][:6]}")
    out += ["", f"## Done over {MANY} times " + ("on one target (True: the game said ok)" if real else "and nothing changed") + f" ({len(idle)})"]
    for v in many(idle)[:2 * top]:
        q = max((q for _, q in v), key=lambda q: q["dead"])
        mark = f" {q['modelled']}" if real else "" if q["modelled"] else " [no model]"
        out.append(f"{q['dead']} of {q['n']}{mark} ({len({s for s, _ in v})} forts): {q['rule']}/{q['type']} {q['target'][:90]}: {q['reason'][:130]}")
    out += ["", f"## The same thing ordered over and over ({len(made)})"]
    for v in many(made)[:top]:
        q = max((q for _, q in v), key=lambda q: q["n"])
        out.append(f"{' '.join(str(x['n']) for _, x in v)}{'' if q['modelled'] else ' [no model]'}: {q['rule']}/{q['type']}: {q['reason'][:150]}")
    if not real:
        total = sum(ate.values()) or 1
        out += ["", f"## Slots eaten ({total})"] + [f"{n} ({100 * n // total}%) {k}" for k, n in ate.most_common(15)]
        out += ["", f"## Rules without a turn ({len(less)})"]
        for v in many(less)[:2 * top]:
            q = max((q for _, q in v), key=lambda q: q["asked"])
            out.append(f"{q['rule']}/{q['type']} ({len(v)} forts): asked {q['asked']}, went {q['went']}, longest wait {q['worst']} looks: {q['why']}")
    return "\n".join(out) + "\n"


def against(old: dict, new: dict) -> str:
    """The pairs and vain asks only the newer tree has."""
    out = ["# Only in the newer tree"]
    for label, x in new.items():
        o = old.get(label) or {"undone": [], "idle": [], "turnless": []}
        for name, key in (("undone", "pair"), ("idle", "rule"), ("turnless", "rule")):
            had = {q[key] for q in o[name]}
            out += [f"{label} {name}: {q[key]} {q.get('what') or q.get('type')} ({q.get('n', q.get('asked'))})" for q in x[name] if q[key] not in had and q.get("n", 9) >= 2]
    return "\n".join(out) + "\n"


def main(argv: list[str]) -> int:
    if argv[:1] == ["--play"]:
        return play(argv[1], argv[2], int(argv[3]), argv[4] == "calm", argv[5])
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--states", nargs="+")
    ap.add_argument("--tree", default=str(HERE.parent))
    ap.add_argument("--base")
    ap.add_argument("--days", type=int, default=336)
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--top", type=int, default=25)
    ap.add_argument("--calm", action="store_true", help="no goblins")
    ap.add_argument("--journal", nargs="+")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if a.journal:
        got = {f"{i}": journal(p) for i, p in enumerate(a.journal, 1)}
    else:
        try:
            got = run(a.tree, a.states, a.days, a.jobs, a.calm)
        except RuntimeError as e:
            print(f"THE PLAY DID NOT RUN: {e}")
            return 2
    print(show(got, a.top, bool(a.journal)))
    if a.base and not a.journal:
        print(against(run(a.base, a.states, a.days, a.jobs, a.calm), got))
    if a.json:
        Path(a.json).write_text(json.dumps(got, indent=1, ensure_ascii=False), encoding="utf-8")
    return 1 if any(x["crashes"] for x in got.values()) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
