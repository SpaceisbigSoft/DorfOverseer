"""A fort of seven played for two years without a game (0.113): what the planner asks, and in which order.

    python tools/first_years.py --state <first report .json[.gz]> [--tree <checkout>] [--base <older checkout>] [--days 670] [--bare] [--json out.json]

No fort has been founded since 23 December (every bench game plays an old one), so this is the only look at what
newer rules do to a handful of dwarves. The planner's own cycle (note_cycle, plan, select, never gate, record) runs
every second day on a rough model: the actions answer as in tools/replay_answers.py ("works"), and besides
  * a level is as large as the five forts' really were (`tiles`), dug one after another at what all three miners of a fort got
    done of its levels (DUG: 8.5 tiles a day in spring, 6 later) and furnished in the days it took them (FURNISH); a hall and the
    bedrooms count as zones from their last tile on, the beds come one by one
  * a dwarf drinks 0.07 (until 26 Dec 2026 0.21 stood here: the five drank 0.04 to 0.11) and eats 0.1 a day; brewing and cooking use up plants; fields bear every 28 days
  * migrants come as to the five forts (WAVES: the middle one's), later as to fort B; the first caravan in the first autumn
The pace is measured on the five first years played on 26 Dec 2026 (tools/type_played.py). Before, one level took a third of
their days, everybody had a bed on day 61 (played: 214 to 339) and the hall stood on day 85 (played: 134 to 253).
Printed: the day each step is first asked and first taken, the days with more steps than slots, what is asked while
the fort is SMALL (under 15). With --base the two trees side by side: what comes DELAYED days later, or never.
What it can't show: walking, refusals, danger, whether an "ok" was true.
"""
from __future__ import annotations

import argparse
import copy
import gzip
import json
import os
import random
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ANSWERS = HERE.parent / "tests" / "fixtures" / "f110" / "answers.json.gz"
STEP, DAY, YEAR = 2, 1200, 336
WAVES = ((15, 7), (110, 11), (195, 16), (590, 22), (640, 29))                 # (day, dwarves: the five of 26 Dec 2026; from 590 on fort B, 0.109.0)
DUG = ((85, 8.5), (99999, 6.0))                                               # (until that day: tiles of levels a day, the whole fort)
FURNISH = {"workshops": 5, "farms": 5, "storage": 2, "tombs": 10, "temple": 24, "dining": 28, "hospital": 19, "well": 14}      # days; others OTHER
OTHER, FIRST_BED, BED_DAYS, MINERS = 14, 14, 4, 3
ROOMS = 0.6                                                                   # (of the bedrooms asked for, those with a zone and a bed: 12 asked, 7 came)
PRAY = 100                                                                    # (day: six want to pray and have nowhere; the shrines were asked on day 44 to 107)
CRAFTS = ("crafts", "mugs", "cups", "_ring", "earring", "bracelet", "amulet")
OWN_WEAR, ORDER_WORTH = ("_ring", "earring", "bracelet", "amulet", "stone_crafts"), 68       # (the Merchant city, day 169: 34 orders of mugs, 2,311)
DELAYED, SMALL = 8, 15
SIZE = {"suites": 85, "temple": 113, "dining": 161, "well": 30, "tombs": 124, "hospital": 114, "tavern": 124, "barracks": 117, "library": 134}
FURNACES = ("Smelter", "WoodFurnace", "Kiln", "GlassFurnace")
sys.path.append(str(HERE))
import levels_stand as LS  # noqa: E402
GATE = {"id": 1, "kind": "surface", "x": 108, "y": 149, "z": 170, "elevation": 41, "width": 1, "closed": False, "closing": False, "sealed": True,
        "lid": True, "equipment": [{"id": 6, "kind": "hatch", "lever_away": False, "levers": []}], "gatehouse": "standing"}


def _n(v) -> int:
    return v if type(v) is int else 0


PER_ROOM = {2: 11, 3: 17, 4: 26}                                              # (rooms 2, 3 or 4 wide, their share of the hall with them)


def tiles(a: dict) -> int:
    """A level's tiles: the middle of the five forts' for its kind and its rooms (six piles or more: reckoned on, none was dug)."""
    kind = a.get("kind")
    if kind == "workshops":
        return 25 + 40 * max(1, len(a.get("shops") or []))
    if kind == "bedrooms":
        return PER_ROOM.get(_n(a.get("room_size")) or 3, 26) * (_n(a.get("rooms")) or 8)
    if kind == "storage":
        return 60 + 45 * max(1, len(a.get("piles") or []))
    return 336 if kind == "temple" and a.get("size") == "grand" else SIZE.get(kind, 120)


def _part(w: dict, *way) -> dict:
    """The dict at that way; an empty Lua table reads as a list."""
    for k in way:
        if not isinstance(w.get(k), dict):
            w[k] = {}
        w = w[k]
    return w


class Fort:
    def __init__(self, report: dict, bare: bool = False):
        self.bare = bare
        self.w = {k: v for k, v in copy.deepcopy(report).items() if not k.startswith("_") or k == "_errors"}
        d = self.w["date"]
        self.first = d["year"]
        self.day = d["tick"] // DAY + 1
        self.stairs, self.built, self.made, self.levels, self.sold = None, {}, [], [], []
        if bare:                                     # no tree, shrub or fruit, no grass, no water in reach
            for way in (("forestry", "surface"), ("forestry", "near")):
                _part(self.w, *way).update(trees=0, reachable=0, saplings=0)
            _part(self.w, "provisions", "fruit").update(trees=0)
            _part(self.w, "supplies").update(shrubs=0, wood_reach=0)
            _part(self.w, "wood").update(near_trees=0, near_all=0)

    def now(self) -> dict:
        s = json.loads(json.dumps(self.w))
        return s

    def on(self) -> None:
        """Two days later."""
        w = self.w
        self.day += STEP
        t = (self.day - 1) % YEAR
        w["date"].update(year=self.first + (self.day - 1) // YEAR, tick=t * DAY + 10, day=t % 28 + 1,
                         season=("spring", "summer", "autumn", "winter")[t // 84],
                         month=("Granite Slate Felsite Hematite Malachite Galena Limestone Sandstone Timber Moonstone Opal Obsidian").split()[t // 28])
        n = max(p for d, p in WAVES if d <= max(self.day, 15))
        dw = _part(w, "dwarves")
        out = _n(dw.get("in_squads"))
        dw.update(total=n, adults=n, idle_adults=1, idle_free=1)
        for k in ("labor", "homes"):
            _part(w, k)["adults"] = n
        _part(w, "homes").update(citizens=n, adults_roomless=max(0, n - _n(_part(w, "buildings", "other").get("Bed"))))
        _part(w, "military")["draft_pool"] = max(0, n - out - 1)
        if self.stairs is not None and self.day - self.stairs >= 4 and not _part(w, "founding").get("stairs"):
            w["founding"]["stairs"] = True
            _part(w, "entrances").update(entrances=[dict(GATE)], scanned=True)
        self._levels()
        self._stores(n)
        temple = _n(_part(w, "locations", "count").get("TEMPLE"))
        _part(w, "needs", "needs", "PrayOrMeditate").update(distracted=6 if self.day >= PRAY and not temple else 0, badly=0)

    def _levels(self) -> None:
        w = self.w
        pr, zones = _part(w, "projects"), _part(w, "buildings", "zones")
        _part(w, "labor")["miners"] = max(MINERS, _n(_part(w, "labor").get("miners")))
        left = round(next(n for until, n in DUG if self.day <= until) * STEP)
        for q in list(pr.get("open") or []):
            d = q.get("dig") or {}
            if q.get("phase") == "dig" and left > 0:
                take = min(left, d["total"] - d["dug"])
                left -= take
                d.update(dug=d["dug"] + take, queued=d["total"] - d["dug"] - take)
                if d["dug"] >= d["total"]:
                    beds = round(ROOMS * (_n((q.get("_asked") or {}).get("rooms")) or 8)) if q["kind"] == "bedrooms" else 0
                    days = FIRST_BED + BED_DAYS * (beds - 1) if beds else FURNISH.get(q["kind"], OTHER)
                    q.update(phase="furnish", _since=self.day, _till=self.day + days, furnish={"days": 0, "done": 0, "placed": 0, "sig": "", "waiting": {}})
                    q["_rooms"] = beds
                    if beds:
                        zones["Bedroom"] = _n(zones.get("Bedroom")) + beds
                    if q["kind"] == "dining":
                        zones["DiningHall"] = _n(zones.get("DiningHall")) + 1
            elif q.get("phase") == "furnish" and self.day >= q.get("_till", self.day):
                self._beds(q)
                pr["open"].remove(q)
                pr["done_total"] = _n(pr.get("done_total")) + 1
                self._stands(q)
            elif q.get("phase") == "furnish":
                q["furnish"]["days"] = self.day - q.get("_since", self.day)
                self._beds(q)
        _part(w, "labor")["dig"] = sum((q.get("dig") or {}).get("queued") or 0 for q in pr.get("open") or [])

    def _beds(self, q: dict) -> None:
        """The beds of a dug level so far: the first after FIRST_BED days, then one each BED_DAYS."""
        days = self.day - q.get("_since", self.day)
        if q["kind"] == "bedrooms" and days >= FIRST_BED:
            other, stand = _part(self.w, "buildings", "other"), min(q["_rooms"], 1 + (days - FIRST_BED) // BED_DAYS)
            other["Bed"] = _n(other.get("Bed")) + stand - _n(q.get("_beds"))
            q["_beds"] = stand

    def _stands(self, q: dict) -> None:
        b, a = _part(self.w, "buildings"), q.get("_asked") or {}
        self.built.setdefault(q["kind"], self.day)
        for shop in a.get("shops") or []:
            t = _part(b, "furnaces" if shop in FURNACES else "workshops")
            t[shop] = _n(t.get(shop)) + 1
        other = _part(b, "other")
        if q["kind"] == "suites":
            other["Bed"] = _n(other.get("Bed")) + (_n(a.get("suites")) or 4)
        if q["kind"] == "dining":
            other.update(Table=_n(other.get("Table")) + 4, Chair=_n(other.get("Chair")) + 4)
        halls = _n(_part(b, "zones").get("DiningHall"))
        LS.level(self.w, q["kind"], a)
        if q["kind"] == "dining":
            b["zones"]["DiningHall"] = halls                  # (counted since its last tile)
        self.levels.append([self.day, q["kind"], a.get("shops") or [], q.get("_why"), (a.get("style") or {}).get("hall") or "plain", len(a.get("piles") or [])])
        if q["kind"] == "well":
            other["Well"] = 1

    def _stores(self, n: int) -> None:
        w, st = self.w, _part(self.w, "stocks")
        shops = _part(w, "buildings", "workshops")
        for k, v in (("drink", 0.07), ("prepared_meals", 0.1)):
            use = round(n * v * STEP + 0.3)
            for name in (k, "plants", "fish", "meat") if k != "drink" else (k,):
                take = min(use, _n(st.get(name)))
                st[name] = _n(st.get(name)) - take
                use -= take
        for o in list(w.get("orders") or []):
            if self.day - o.get("_asked", self.day) < 6:
                continue
            r, k = str(o.get("recipe")), _n(o.get("amount_total"))
            if ("brew" in r and not shops.get("Still")) or ("meal" in r and not shops.get("Kitchen")):
                continue
            w["orders"].remove(o)
            if "brew" in r:
                k = min(k, _n(st.get("plants")))
                st["plants"], st["drink"] = st.get("plants", 0) - k, _n(st.get("drink")) + 5 * k
            elif "meal" in r:
                st["prepared_meals"] = _n(st.get("prepared_meals")) + 4 * k
            elif r == "wooden_bed":
                st["_beds"] = _n(st.get("_beds")) + k
            elif "barrel" in r or "large_pot" in r:
                st["barrels_free"] = _n(st.get("barrels_free")) + k
            elif r == "mechanisms":
                st["mechanisms"] = st["mechanisms_free"] = _n(st.get("mechanisms_free")) + k
                _part(w, "entrances")["free_mechanisms"] = st["mechanisms_free"]
            elif any(x in r for x in CRAFTS):
                self.made.append((self.day, r, k))
                _part(w, "trade")["goods"] = _n(_part(w, "trade").get("goods")) + k      # (in the caravan's days they are sold, below)
                if any(x in r for x in OWN_WEAR):
                    continue                                                             # (kept for the dwarves who want a trinket)
                w["trade"]["goods_value"] = _n(w["trade"].get("goods_value")) + ORDER_WORTH * k
        if self.day % 28 < STEP:
            st["plants"] = _n(st.get("plants")) + _n(_part(w, "farms").get("tiles"))
        st["wood"], st["boulders"] = max(_n(st.get("wood")), 0 if self.bare else 60), max(_n(st.get("boulders")), 40)
        _part(w, "stone_use").update(usable=st["boulders"])
        _part(w, "supplies").update(wood_reach=st["wood"], brewable_plants=st["plants"], empty_barrels=_n(st.get("barrels_free")),
                                    drink_by_kind={"PLANT:MUSHROOM_HELMET_PLUMP:DRINK": st["drink"]})
        t = (self.day - 1) % YEAR
        _part(w, "trade")["caravans"] = [{"id": 1, "state": "AtDepot", "time_left": 9000, "civ": "The Boat of Plaiting"}] if 180 <= t < 200 else []
        w["trade"].setdefault("terms", False)
        if 180 <= t < 200:                                         # (what is over the fort's own meals is for sale)
            _part(w, "supplies")["meal_servings"] = _n(st.get("prepared_meals"))
        if 198 <= t < 200:
            terms = w["trade"].get("terms")
            meals = min(_n(terms.get("meals")) if isinstance(terms, dict) else 0, _n(st.get("prepared_meals")))
            st["prepared_meals"] = _n(st.get("prepared_meals")) - meals
            self.sold.append((self.day, _n(w["trade"].get("goods_value")), meals))
            w["trade"].update(goods=0, goods_value=0)

    def did(self, a: dict, r: dict) -> None:
        kind = a.get("type")
        if kind == "found_fort":
            self.stairs = self.stairs or self.day
        elif kind == "start_project":
            q = self.w["projects"]["open"][-1]
            q["_asked"], q["dig"]["total"], q["dig"]["dug"] = a, tiles(a), 0
            q["dig"]["queued"], q["dig"]["digging"] = q["dig"]["total"], 2
            q["summary"] = {"workshops": a.get("shops") or [], "beds": a.get("rooms") or 0}
        elif kind == "work_order":
            self.w["orders"][-1]["_asked"] = self.day
        elif kind == "appoint":
            self.w.setdefault("nobles", []).append({"name": "somebody", "position": a.get("office"), "unit_id": 16783})
            o = _part(self.w, "offices", "offices").setdefault(str(a.get("office")), {})
            o.update(held=["somebody"], holders=1)
        elif kind == "place_surface" and a.get("kind") == "depot":
            _part(self.w, "buildings", "other")["TradeDepot"] = 1
            _part(self.w, "trade")["depot"] = True
        elif kind == "deep_depot":
            self.w["_deep"] = True
        elif kind == "trade_terms":
            _part(self.w, "trade")["terms"] = {k: v for k, v in a.items() if k != "type"}
        elif kind == "place_surface":
            self.w["buildings"]["refuse_piles"] = 1
        elif kind == "make_squad":                             # (its leader is a soldier too: left out, every guard came out one or two too large)
            for d, k in ((_part(self.w, "military"), "soldiers"), (_part(self.w, "dwarves"), "in_squads")):
                d[k] = max(_n(d.get(k)), sum(_n(q.get("members")) for q in _part(self.w, "military").get("squads") or [] if isinstance(q, dict)))
        elif kind == "name_squad":
            for q in _part(self.w, "military").get("squads") or []:
                if q.get("id") == a.get("squad_id"):
                    q["name"] = a.get("name")
        elif kind == "scan_entrances":
            _part(self.w, "entrances")["scanned_tick"] = self.w["date"]["year"] * YEAR * DAY + self.w["date"]["tick"]
        elif kind == "place_traps":
            for d, k in ((_part(self.w, "stocks"), "mechanisms_free"), (_part(self.w, "stocks"), "mechanisms"), (_part(self.w, "entrances"), "free_mechanisms")):
                d[k] = max(0, _n(d.get(k)) - (_n(a.get("count")) or 1))
        elif kind in ("train_war", "train_hunt"):
            an = _part(self.w, "society", "animals")
            n = min(_n(a.get("max")) or 1, _n(an.get("war_candidates")))
            an.update(war_candidates=_n(an.get("war_candidates")) - n, war_trained=_n(an.get("war_trained")) + n)
        elif kind == "send_mission":
            _part(self.w, "missions")["controllers"] = [{"away": 1, "goal": "DIPLOMACY", "id": 1, "site_id": a.get("site_id"), "squads": []}]


def look(f: Fort) -> dict:
    """(0.116) What a player would count that day, for tools/type_seasons.py."""
    w, b = f.w, _part(f.w, "buildings")
    m, an = _part(w, "military"), _part(w, "society", "animals")
    return {"day": f.day, "people": _n(_part(w, "dwarves").get("total")), "beds": _n(_part(b, "other").get("Bed")), "levels": len(f.levels),
            "soldiers": sum(_n(q.get("members")) for q in m.get("squads") or [] if isinstance(q, dict) and not q.get("training")),
            "shops": sum(map(_n, [*_part(b, "workshops").values(), *_part(b, "furnaces").values()])), "traps": _n(_part(b, "other").get("Trap")),
            "goods": sum(k for _d, _r, k in f.made), "fields": _n(_part(w, "farms").get("tiles")), "war animals": _n(an.get("war_trained")),
            "pastures": _n(_part(w, "society").get("ai_pastures")), "depot": 1 if _part(b, "other").get("TradeDepot") or w.get("_deep") else 0}


def play(tree: str, state: str, days: int, out: str, bare: bool = False, ground=None) -> int:
    """`ground` (tools/ground_years.py): makes the fort of the report, and answers what the land has a say in (None: as always)."""
    clock = [1_800_000_000.0]
    time.time = lambda: clock[0]
    time.monotonic = time.perf_counter = lambda: clock[0] - 1_799_000_000.0
    time.sleep = lambda s=0: None
    from replay_answers import WRITERS, answer
    from replay_states import read_state
    brain = str(Path(tree).resolve() / "brain")
    sys.path[:] = [brain] + [p for p in sys.path if p and Path(p).resolve() != HERE]
    import atlas
    import planner
    from planner_core import Memory
    from planner_never import gate
    try:
        from planner_quiet_beds import quiet_action
    except ImportError:                                                          # (an older tree played for comparison)
        def quiet_action(a, s, m): return a
    for k in filter(None, os.environ.get("DFAI_PLAY_OFF", "").split(",")):       # (0.119) switches out, to play a year as it was without them
        planner.PLANNER_CONFIG[k] = False
    random.seed(0)
    answers = json.loads(gzip.decompress(ANSWERS.read_bytes()))
    f, m, ids = ground(read_state(state)) if ground else Fort(read_state(state), bare), Memory(), [90000]
    rows, full, crashes, pops, notes, stores, days_ = {}, {}, [], {}, {}, [], []
    while f.day <= days:
        s = f.now()
        n = s["dwarves"]["total"]
        try:
            said = list(planner.note_cycle(s, m) or [])
            props, more = planner.plan(s, m)
            allowed, held = planner.select(props, s, m)
            allowed, _ = gate(allowed, s, m, [])
        except Exception as e:  # noqa: BLE001  (a crash is a result here)
            crashes.append([f.day, f"{type(e).__name__}: {str(e)[:200]}"])
            f.on()
            continue
        for x in said + more:
            if isinstance(x, str):
                notes.setdefault(x[:200], [f.day, 0])[1] += 1
                if " failed (" in x:
                    crashes.append([f.day, x[:200]])
        waiting = [str(h).partition(": ")[0] for h in held if "action limit" in str(h)]
        if waiting:
            full[f.day] = waiting
        went = {id(p) for p in allowed}
        done = []
        for p in props:
            a = p.action if isinstance(p.action, dict) else {}
            k = f"{p.rule}/{a.get('type')}" + (f"/{a.get('kind')}" if a.get("type") in ("start_project", "place_surface") else
                                                f"/{a.get('recipe')}" if a.get("type") == "work_order" else
                                                f"/{a.get('kind')}" if a.get("type") == "place_traps" else
                                                "/reserve" if a.get("reserve") else "")
            q = rows.setdefault(k, {"asked": f.day, "pop": n, "went": None, "n": 0, "why": str(p.reason)[:220]})
            if id(p) in went or any(x.rule == p.rule and x.action.get("type") == a.get("type") for x in allowed):
                q["n"] += 1
                if q["went"] is None:
                    q["went"], q["went_pop"] = f.day, n
        for p in allowed:
            a = p.action
            r = f.answer(quiet_action(a, s, m), p) if ground else None
            if r is not None and not r.get("ok"):
                done.append((p, r))                          # (the land's own no: nothing comes of it)
                continue
            r = {**answer(a, "works", answers, ids), **(r or {})}
            if a.get("type") in WRITERS:
                try:
                    WRITERS[a["type"]](f.w, a, r)
                except Exception as e:  # noqa: BLE001
                    crashes.append([f.day, f"writer {a.get('type')}: {type(e).__name__}"])
            f.did(a, r)
            if a.get("type") == "start_project":
                f.w["projects"]["open"][-1]["_why"] = str(p.reason)[:160]
            done.append((p, r))
        planner.record(done, s, m)
        if hasattr(atlas, "note_actions"):
            atlas.note_actions(done, s, m)                   # (as the overseer does after each cycle: which gate has its traps)
        stores.append([f.day, n, f.w["stocks"].get("drink"), sum(_n(f.w["stocks"].get(k)) for k in ("prepared_meals", "plants", "fish", "meat")),
                       len(f.w["projects"].get("open") or []), len(allowed), len(waiting)])
        days_.append(look(f))
        clock[0] += 28
        f.on()
    Path(out).write_text(json.dumps({"rows": rows, "full": full, "crashes": crashes, "built": f.built, "notes": notes, "stores": stores,
                                     "sold": f.made[:5], "made": f.made, "visits": f.sold, "levels": f.levels, "days": days_, "end": f.now(),
                                     **(f.told() if ground else {})}, ensure_ascii=False), encoding="utf-8")
    return 0


def run(tree, state, days: int = 670, bare: bool = False) -> dict:
    """The play of one tree, in a process of its own."""
    with tempfile.TemporaryDirectory(prefix="dfai-first-") as tmp:
        env = {k: v for k, v in os.environ.items() if not k.startswith("DFAI_") and k not in ("APPDATA", "PYTHONPATH")}
        env.update(PYTHONHASHSEED="0", PYTHONUTF8="1", DFAI_STRATEGIST_SHADOW="0", DFAI_LOG_DIR=tmp)
        out = Path(tmp) / "out.json"
        p = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--play", str(Path(tree).resolve()), str(Path(state).resolve()),
                            str(days), str(out), "bare" if bare else ""], cwd=tmp, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if p.returncode or not out.is_file():
            raise RuntimeError(f"{tree}: the play did not finish\n{(p.stdout + p.stderr)[-2000:]}")
        return json.loads(out.read_text(encoding="utf-8"))


def show(got: dict, old: dict | None = None) -> str:
    out = [f"built (day): {got['built']}"]
    out += [f"CRASH day {d}: {x}" for d, x in got["crashes"][:20]]
    if old:
        out.append(f"built by the older tree: {old['built']}")
        for k, q in sorted(got["rows"].items(), key=lambda x: x[1]["asked"]):
            o = old["rows"].get(k)
            if o is None:
                out.append(f"NEW     day {q['asked']} ({q['pop']} dwarves), taken day {q['went']}, {q['n']} times: {k}: {q['why'][:150]}")
            elif o["went"] is not None and (q["went"] is None or q["went"] - o["went"] >= DELAYED):
                out.append(f"DELAYED day {o['went']} -> {q['went']}: {k}: {q['why'][:120]}")
        out += [f"GONE    day {o['went']} ({o['pop']} dwarves): {k}: {o['why'][:120]}" for k, o in old["rows"].items()
                if k not in got["rows"] and o["went"] is not None]
        out.append(f"looks with steps left waiting for a slot: {len(old['full'])} -> {len(got['full'])}, "
                   f"steps: {sum(map(len, old['full'].values()))} -> {sum(map(len, got['full'].values()))}")
    else:
        out += [f"day {q['asked']:4} ({q['pop']:2}) taken {q['went']}, {q['n']} times: {k}: {q['why'][:130]}"
                for k, q in sorted(got["rows"].items(), key=lambda x: x[1]["asked"])]
    return "\n".join(out)


def main(argv: list[str]) -> int:
    if argv[:1] == ["--play"]:
        sys.path.insert(0, str(HERE))
        return play(argv[1], argv[2], int(argv[3]), argv[4], argv[5:] == ["bare"])
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--state", required=True)
    ap.add_argument("--tree", default=str(HERE.parent))
    ap.add_argument("--base")
    ap.add_argument("--days", type=int, default=670)
    ap.add_argument("--bare", action="store_true", help="ground without a tree, a shrub or a fruit (glacier, rock, dunes)")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    got = run(a.tree, a.state, a.days, a.bare)
    old = run(a.base, a.state, a.days, a.bare) if a.base else None
    print(show(got, old))
    if a.json:
        Path(a.json).write_text(json.dumps({"new": got, "old": old}, ensure_ascii=False), encoding="utf-8")
    return 1 if got["crashes"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
