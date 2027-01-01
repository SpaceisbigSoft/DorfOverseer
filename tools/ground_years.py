"""(0.118, 4.9) The first year of a fort on ground nobody has played: the planner of brain/ and the bridge's own Lua together.

    python tools/ground_years.py glacier [volcano ...] [--days 340] [--json out.json] [--full]

tools/first_years.py plays a fort of seven with a bridge that says yes to everything. Here what the LAND has a say in (the
stairs, fields, wells, the quarry, pastures, water and magma works, the way to a cavern: LAND) is answered by the real
bridge on the made-up embarks of tests/embark_world.py, and the report's sections that tell of the land (SECTIONS) are the
bridge's own reading of that map. What a fort lives on is counted by the ground too:
  * drink from stills only out of plants, plants only from fields that were really laid; food; both bought from the autumn caravan
    in the order and up to the count the planner asks, as far as its goods pay
  * wood: 3 logs of the wagon, then trees; without trees none. A bed, barrel, bin or bucket takes a log each
  * stone: none until a quarry or a level in rock is dug
Printed: what was asked of the land and what it said (first day, how often), the days without drink and food, and what stood
at the end. What it can't show: walking, weather, enemies, hunting, how deep a cavern shaft gets, prices.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FIRST = ROOT / "tests/fixtures/f106/states/e-y250-spring.json.gz"
for _p in (ROOT / "tests", ROOT / "tools"):
    if str(_p) not in sys.path:
        sys.path.append(str(_p))
import first_years as FY  # noqa: E402

LAND = ("found_fort", "start_project", "farm_plots", "cavern_farm", "place_well", "well_shaft", "survey_water", "make_pasture", "gather_plants",
        "quarry", "sand_zone", "clay_zone", "water_work", "cavern_way", "lake_cistern", "place_surface", "explore_dig", "mine_ore", "fell_near",
        "fruit_zone", "dig_stairwell", "build_gatehouse", "build_wings", "scan_entrances", "water_zone", "deep_depot", "build_killzone", "place_hall",
        "stair_sides", "second_stair", "widen_hall", "hall_link", "inner_bridge", "inner_bridge_switch",
        "inner_core", "inner_core_switch", "inner_depot", "wagon_way", "receiving", "receiving_switch", "work_steps",
        "seats_mode", "seats_mend", "water_safe_mode", "place_slabs", "entomb_dead", "fire_deck", "walled_yards", "flush_roof", "apron_canopy", "dry_front",
        "bees_place", "bees_tend", "blueprint_sites", "build_blueprint", "landmark_step", "stages_mode", "hall_work", "hall_crew",
        "preserve_ore_monument", "ore_monument_mode")
PART_MARKS = ("receiving", "wagons_way", "inner_core", "seats", "work_places", "water_safe",
              "cells", "wards", "shrines", "cottage_court", "sheltered_hives", "memorial_rows", "fire_deck", "walled_yards", "flush_roof", "landmarks",
              "show_halls", "ore_monument", "dry_front")
SECTIONS = ("water", "forestry", "founding", "deep", "waterworks", "map", "stairs", "halls_forms", "links", "siege_aftermath", "apron_canopy", "counter_kit",
            "inner_bridges", "inner_depot", "stages", *PART_MARKS)
WOODEN = ("bed", "barrel", "bin", "bucket", "wooden", "wood_", "training", "crutch", "splint", "charcoal")
ROCKY = ("stone", "rock", "mechanisms", "block", "_mugs", "slab", "large_pot")
LIVE = ("prepared_meals", "plants", "fish", "meat")
MEAT, MEAT_SMALL = 15, 5                                      # (one grazer's, about)
MEAL_PRICE, DRINK_PRICE = 4, 3                 # (worth of one, a caravan's asking price: rough)
WELL_TAKES = {"cavern": 45, "shore": 20, "inside": 20}       # (days from the order to its first bucket, about)
FIELD_TAKES = 35
THIRST_DAYS, HUNGER_DAYS = 41, 62              # (days with none at all: the bridge's own "dehydrated", 50,000 ticks, and "starving", 75,000)
SEED = 1
_n = FY._n


class Fort(FY.Fort):
    def __init__(self, report: dict, name: str):
        import embark_world as EW
        super().__init__(report, False)
        self.name, self.E = name, EW.Embark(name)
        self.trees = _n(self.E.W.trees)
        self.asked, self.dry_days, self.hungry_days, self.runs, self.bought, self.wells, self.fields = {}, 0, 0, [0, 0, 0, 0], [], [], []
        self.rock, self.plots, self.well_day = False, 0, None
        self.part_marks = {name: {"reads": 0, "reports": 0} for name in PART_MARKS}
        self.unsupported_sections, self.unsupported_actions = set(), set()
        w = self.w
        for way in (("forestry", "surface"), ("forestry", "near")):
            FY._part(w, *way).update(trees=self.trees, reachable=self.trees, saplings=0)
        if not self.trees:
            FY._part(w, "provisions", "fruit").update(trees=0)
        self.green = name not in ("glacier", "rock", "dunes")
        FY._part(w, "supplies").update(shrubs=60 if self.green else 0, wood_reach=3)
        if not self.green:
            FY._part(w, "labor").update(shrubs=0)
        w["stocks"]["wood"] = max(3, _n(w["stocks"].get("wood")))
        stock = w["stocks"]
        self.E.W.add_mechanisms(_n(stock.get("mechanisms_free", stock.get("mechanisms"))))
        self._mechanism_stock()
        self.sections()

    def _mechanism_stock(self) -> int:
        """Keep the modeled report in step with the parts the bridge can use."""
        counts = self.E.mod("ai-gates").mechanism_counts()
        stock = self.w["stocks"]
        stock["mechanisms"] = counts.usable + counts.reserved
        stock["mechanisms_free"] = FY._part(self.w, "entrances")["free_mechanisms"] = counts.usable
        return counts.usable

    def sections(self, names=SECTIONS) -> None:
        """The land's own sections, as the bridge reads them off this map."""
        S = self.E.mod("ai-bridge").SECTIONS
        for k in names:
            read = S[k]
            if read is None:
                self.unsupported_sections.add(k)
                continue
            try:
                got = self.E.call(read, {"tier": "daily"}, seconds=60)
            except Exception as e:  # noqa: BLE001
                self.asked.setdefault(f"section {k}", [self.day, 0, str(e)[:160]])[1] += 1
                continue
            got = got[0] if isinstance(got, tuple) else got
            marker = self.part_marks.get(k)
            if marker is not None:
                marker["reads"] += 1
                if isinstance(got, dict) and not got.get("error"):
                    marker["reports"] += 1
                    marker["last"] = got
            if got is None and marker is not None:
                continue  # receiving has no court before the depot stands
            if not isinstance(got, dict) or got.get("error"):
                self.asked.setdefault(f"section {k}", [self.day, 0, str(got)[:160]])[1] += 1
            elif k == "founding":
                self.w[k] = {**self.w.get(k, {}), **{x: v for x, v in got.items() if x != "stairs"}}
            else:
                self.w[k] = got

    def answer(self, a: dict, p) -> dict | None:
        """The bridge's own answer to what the land has a say in; None: not the land's."""
        kind = a.get("type")
        if kind not in LAND or self.green and kind in ("gather_plants", "fruit_zone"):    # (the made-up maps have trees, no shrubs)
            return None
        if self.E.mod("ai-bridge").ACTIONS[kind] is None:
            self.unsupported_actions.add(kind)
            return None
        if kind == "hall_crew":
            self.E.W.prepare_hall_crew()
        args = {k: v for k, v in a.items() if k != "type"}
        if isinstance(args.get("site"), dict):
            args["site"] = {**args["site"], "seed": SEED}    # (the same place each time)
        for _ in range(6000):                                 # (a search over the frames, HUNT_MOST_S at the most)
            try:
                r = self.E.act(kind, **args)
            except Exception as e:  # noqa: BLE001
                r = {"ok": False, "error": f"LUA: {str(e)[:200]}"}
            r = r[0] if isinstance(r, tuple) else r
            if not isinstance(r, dict) or not (any(r.get(k) for k in ("searching", "looking", "scanning", "planning", "again"))):
                break
            self.E.W.tick(30)
        r = r if isinstance(r, dict) else {"ok": False, "error": str(r)[:200]}
        step = r.get("step")
        passage = None
        if kind == "inner_depot" and r.get("ok") and step in ("passage", "open") and not (a.get("dry_run") or r.get("dry_run")):
            depot = self.E.mod("ai-builder").deep_depot_data()
            passage = depot.passage if depot else None
        if kind == "hall_crew":
            if r.get("ok"):
                r["_embark_hall_crew"] = True
        elif passage is None:
            self.E.work()
        else:
            self.E.work(passage=passage, open_passage=step == "open")
        self._mechanism_stock()
        bad = self.E.danger()
        what = kind + "".join(f" {a[k]}" for k in ("kind", "cavern", "outside", "shop") if a.get(k))
        said = "yes" if r.get("ok") else str(r.get("error") or r.get("stage") or r)[:600]
        if bad:
            said += f"  DANGER {bad[:3]}"
        q = self.asked.setdefault(f"{what}: {re.sub(r'[0-9]+', 'N', said)[:120]}", [self.day, 0, said, self.day])
        q[1], q[3] = q[1] + 1, self.day
        if r.get("ok"):
            if kind in ("quarry", "mine_ore") or r.get("rock") or kind == "start_project" and self.E.W.peek(1, 1, 1) and self._in_rock(r):
                self.rock = True
            if kind == "farm_plots":
                self.plots += _n(r.get("tiles"))
                level = r.get("level") if isinstance(r.get("level"), dict) else {}
                if level.get("ok"):                          # (a level dug for it: its fields come when it is dug)
                    self.fields.append((self.day + FIELD_TAKES, _n((level.get("summary") or {}).get("farm_tiles")) or _n(a.get("tiles"))))
                    a["tiles"] = self.fields[-1][1]          # (0.120, wave 3: the report shows the field dug, not the one asked for)
            if kind in ("widen_hall", "second_stair", "stair_sides") and r.get("project_id"):      # (dug above: the bridge's own end writes it into the hall's record)
                self.E.act("finish_project", project_id=r["project_id"])
            if kind in ("found_fort", "start_project"):
                self.E.inside(4)
            if kind in ("found_fort", "start_project", "place_well", "hall_link"):
                self._finish()                               # (its own clock: how long a level takes is first_years' to say)
        return r

    def _finish(self) -> None:
        B = self.E.mod("ai-builder")
        d = B.load_projects()
        for q in d.list.values():
            q.phase = "done"
        B.save_projects(d)

    def did(self, a: dict, r: dict) -> None:
        super().did(a, r)
        if r.pop("_embark_hall_crew", False):
            # Replace the replay writer's crew with the report from the same Lua state as hall_work.
            self.sections(("show_halls",))
        if a.get("type") == "place_traps":
            # Trap placement still uses the report-only bench's stock debit.
            self.E.W.spend_mechanisms(_n(a.get("count")) or 1)
            self._mechanism_stock()
        if a.get("type") == "slaughter_one" and a.get("starving"):
            so, st, om = FY._part(self.w, "society"), self.w["stocks"], FY._part(self.w, "others_on_map")
            so["grazers_unpastured"] = max(0, _n(so.get("grazers_unpastured")) - (0 if a.get("any") else 1))
            om["tame_animals"] = max(0, _n(om.get("tame_animals")) - 1)
            st["meat"] = _n(st.get("meat")) + (MEAT_SMALL if a.get("any") else MEAT)
            q = self.asked.setdefault("a grazer to the butcher" if not a.get("any") else "another animal to the butcher", [self.day, 0, "", self.day])
            q[1], q[3] = q[1] + 1, self.day
        if a.get("type") != "place_well":
            return
        for way in (("buildings", "other"), ("thirst",)):    # (it stands when it is dug, not when it is asked)
            d = FY._part(self.w, *way)
            for k in ("Well", "wells"):
                if k in d:
                    d[k] = max(0, _n(d[k]) - 1)
        what = "filled" if a.get("filled") else "cavern" if a.get("cavern") else "shore" if r.get("shore") else "inside"
        i = 1 + max([_n(q.get("id")) for q in self.w["projects"].get("open") or []] + [900])
        q = {"id": i, "kind": "well", "phase": "dig", "summary": {what: True}, "dig": {"total": 40, "dug": 1, "queued": 39, "digging": 1}, "_well": what, "_from": self.day}
        if what == "filled":
            q["filling"] = {"depth": 0, "days": 0}
        FY._part(self.w, "projects").setdefault("open", [])
        self.w["projects"]["open"] = [*self.w["projects"]["open"], q]

    def _levels(self) -> None:
        pr = self.w["projects"]
        mine = [q for q in pr.get("open") or [] if q.get("_well")]             # (a shaft has its own pace: WELL_TAKES)
        pr["open"] = [q for q in pr.get("open") or [] if not q.get("_well")]
        super()._levels()
        pr["open"] += mine

    def _wells(self) -> None:
        water = [b for b in FY._part(self.w, "water").get("bodies") or [] if isinstance(b, dict)]
        open_water = any(b.get("kind") not in ("cavern", "ice", "sea", "aquifer", "magma") and (b.get("salt_share") or 0) < 50 for b in water)
        for q in [q for q in self.w["projects"].get("open") or [] if q.get("_well")]:
            age = self.day - q["_from"]
            q["dig"].update(dug=min(39, 1 + age), queued=max(1, 39 - age))
            if q["_well"] == "filled":
                q["filling"].update(days=age, depth=min(6, age // 8) if open_water else 0)
                if q["filling"]["depth"] < 6:
                    if age >= 60:
                        self.asked.setdefault("winter cistern: never filled", [q["_from"], 0, "its chamber is dug and no water is there to fill it", self.day])[1] += 1
                    continue
            elif age < WELL_TAKES[q["_well"]]:
                continue
            self.w["projects"]["open"].remove(q)
            FY._part(self.w, "buildings", "other")["Well"] = _n(FY._part(self.w, "buildings", "other").get("Well")) + 1
            frost = FY._part(self.w, "env_hazards", "frost")
            frost["wells"] = [*(frost.get("wells") or []), {"id": 5000 + q["id"], "x": 1, "y": 1, "z": 1, "outside": q["_well"] == "shore", "water": "water",
                                                            **({"pond": True, "depth": 6} if q["_well"] == "filled" else {})}]
            self.wells.append([self.day, q["_well"]])
            self.well_day = self.well_day or self.day

    def _in_rock(self, r: dict) -> bool:
        z = r.get("z")
        a = r.get("anchor") or {}
        t = self.E.W.peek(_n(a.get("x")) + 3, _n(a.get("y")), z) if type(z) is int else None
        return bool(t) and t.mat == "STONE"

    def on(self) -> None:
        self.sections()
        self.E.W.tick(2 * FY.DAY)
        if self.name == "evil":                              # (two days in eight a cloud drifts over the land)
            self.w["weather"] = {"evil_cloud": 40, "syndrome": True, "effects": ["a sickness"], "near_fort": True, "region": {"clouds": 1, "rains": 0, "edge_near": 150}} \
                if self.day % 8 < 2 else {"evil_cloud": 0, "near_fort": False, "region": {"clouds": 0, "rains": 0, "edge_near": 150}}
        self.plots += sum(n for d, n in self.fields if d <= self.day)
        self.fields = [x for x in self.fields if x[0] > self.day]
        super().on()
        self._wells()

    def _stores(self, n: int) -> None:
        w, st = self.w, self.w["stocks"]
        wood, rock = _n(st.get("wood")), _n(st.get("boulders"))
        if self.trees and self.day % 6 < FY.STEP:
            wood += 6                                        # (what a woodcutter of a fort of seven brings in, about)
        held, w["orders"] = list(w.get("orders") or []), []
        for o in held:                                       # an order whose makings aren't there stays
            r, k = str(o.get("recipe")), _n(o.get("amount_total"))
            if self.day - o.get("_asked", self.day) < 6:
                w["orders"].append(o)
            elif "brew" in r and _n(st.get("drink")) >= 25 * n:
                pass                                         # (every barrel is full: the order ends without a drop)
            elif any(x in r for x in WOODEN):
                if wood >= k:
                    wood -= k
                    w["orders"].append(o)
                else:
                    o["_none"] = "wood"
            elif any(x in r for x in ROCKY):
                if self.rock:
                    w["orders"].append(o)
                else:
                    o["_none"] = "stone"
            else:
                w["orders"].append(o)
        stuck = [o for o in held if o.get("_none")]
        for o in stuck:
            self.asked.setdefault(f"order {o.get('recipe')}: no {o['_none']}", [self.day, 0, "", self.day])[1] += 1
        meals = [o for o in w["orders"] if "meal" in str(o.get("recipe")) and self.day - o.get("_asked", self.day) >= 6]
        w["orders"] = [o for o in w["orders"] if not any(o is x for x in meals)]
        if FY._part(w, "buildings", "workshops").get("Kitchen"):
            for o in meals:                                  # a meal is what goes into it, no more (first_years makes four of nothing)
                need = 4 * _n(o.get("amount_total"))
                for name in ("meat", "fish", "plants"):
                    k = min(need, max(0, _n(st.get(name)) - (20 if name == "plants" else 0)))
                    st[name], need = _n(st.get(name)) - k, need - k
                    st["prepared_meals"] = _n(st.get("prepared_meals")) + k
        else:
            stuck += meals
        tiles = _n(FY._part(w, "farms").get("tiles"))
        FY._part(w, "farms")["tiles"] = self.plots
        free = self._mechanism_stock()
        super()._stores(n)
        made = st["mechanisms_free"] - free
        if made > 0:
            self.E.W.add_mechanisms(made)
            self._mechanism_stock()
        w["orders"] += [{k: v for k, v in o.items() if k != "_none"} for o in stuck]
        FY._part(w, "farms")["tiles"] = max(tiles if self.plots else 0, self.plots)
        st["wood"], st["boulders"] = wood, max(rock, 40) if self.rock else 0
        FY._part(w, "stone_use").update(usable=st["boulders"])
        FY._part(w, "supplies").update(wood_reach=wood)
        t = (self.day - 1) % FY.YEAR
        if t in (196, 197):
            self._deal(n)
        dry, hungry = not _n(st.get("drink")), not sum(_n(st.get(k)) for k in LIVE)
        well = self.well_day is not None
        r = self.runs
        r[0] = r[0] + FY.STEP if dry and not well else 0
        r[1] = max(r[1], r[0])
        r[2] = r[2] + FY.STEP if hungry else 0
        r[3] = max(r[3], r[2])
        self.dry_days += FY.STEP if dry else 0
        self.hungry_days += FY.STEP if hungry else 0

    def _deal(self, n: int) -> None:
        """The dwarves' caravan of autumn: food and drink up to what the planner's own list asks, as far as the goods pay."""
        import planner_trade_terms as T
        from planner_config import PLANNER_CONFIG
        w, st = self.w, self.w["stocks"]
        purse = _n(FY._part(w, "trade").get("goods_value"))
        if self.memory is None or not FY._part(w, "buildings", "other").get("TradeDepot"):
            self.bought.append((self.day, "no depot", purse))
            return
        self.bought.append((self.day, "purse", purse))
        for q in T.lacks(json.loads(json.dumps(w)), dict(PLANNER_CONFIG), n, {}, self.memory):
            price = {"FOOD": MEAL_PRICE, "DRINK": DRINK_PRICE, "WOOD": 6, "SEEDS": 2}.get(q["key"], 10)
            k = min(q["count"], purse // price)
            if k > 0:
                purse -= k * price
                self.bought.append((self.day, q["key"], k, q["count"]))
                key = {"FOOD": "meat", "DRINK": "drink", "WOOD": "wood", "CLOTH": "cloth"}.get(q["key"])
                if key:
                    st[key] = _n(st.get(key)) + k

    memory = None

    def told(self) -> dict:
        st = self.w["stocks"]
        dies = []
        if self.runs[1] >= THIRST_DAYS:
            dies.append(f"thirst ({self.runs[1]} days in a row without a drink or a well)")
        if self.runs[3] >= HUNGER_DAYS:
            dies.append(f"hunger ({self.runs[3]} days in a row without food)")
        return {"ground": self.name, "land": self.asked, "lua": self.E.errors, "dies": dies, "bought": self.bought, "dry": self.dry_days, "hungry": self.hungry_days,
                "part_marks": self.part_marks, "unsupported_sections": sorted(self.unsupported_sections),
                "unsupported_actions": sorted(self.unsupported_actions),
                "well": self.wells, "plots": self.plots, "rock": self.rock, "waits_for": [[o.get("recipe"), o.get("amount_total")] for o in self.w.get("orders") or []],
                "stock": {k: _n(st.get(k)) for k in ("drink", *LIVE, "wood", "boulders")}}


def run(name: str, days: int = 340) -> dict:
    """The play of one ground, in a process of its own."""
    with tempfile.TemporaryDirectory(prefix="dfai-ground-") as tmp:
        env = {k: v for k, v in os.environ.items() if not k.startswith("DFAI_") and k not in ("APPDATA", "PYTHONPATH")}
        env.update(PYTHONHASHSEED="0", PYTHONUTF8="1", DFAI_STRATEGIST_SHADOW="0", DFAI_LOG_DIR=tmp)
        out = Path(tmp) / "out.json"
        p = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--play", name, str(days), str(out)], cwd=tmp, env=env,
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if p.returncode or not out.is_file():
            raise RuntimeError(f"{name}: the play did not finish\n{(p.stdout + p.stderr)[-3000:]}")
        return json.loads(out.read_text(encoding="utf-8"))


def show(got: dict, full: bool = False) -> str:
    out = [f"== {got['ground']}: " + ("; ".join(f"DIES OF {x}" for x in got["dies"]) or "lives"),
           f"   stands (day): {got['built']}; well {got['well']}, field tiles {got['plots']}, rock {got['rock']}, at the end {got['stock']}",
           f"   days without drink {got['dry']}, without food {got['hungry']}; bought {got['bought']}; orders waiting {got['waits_for'][:12]}"]
    out += [f"   CRASH day {d}: {x}" for d, x in got["crashes"][:10]] + [f"   LUA {k} x{v}" for k, v in got["lua"].items()]
    for k, q in sorted(got["land"].items(), key=lambda x: x[1][0]):
        if full or not k.endswith(": yes"):
            out.append(f"   day {q[0]:3}{'-' + str(q[3]) if len(q) > 3 and q[3] != q[0] else ''} x{q[1]}: {k.partition(':')[0]}: {q[2]}")
    if full:
        out += [f"   NOTE day {d} x{n}: {k}" for k, (d, n) in sorted(got["notes"].items(), key=lambda x: x[1][0])]
    return "\n".join(out)


def _play(name: str, days: int, out: str) -> int:
    def make(report):
        f = Fort(report, name)
        make.fort = f
        return f
    import planner_core
    real = planner_core.Memory.__init__

    def init(self, *a, **k):                                 # (the deal asks the planner's own list, which reads its memory)
        real(self, *a, **k)
        if getattr(make, "fort", None) and make.fort.memory is None:
            make.fort.memory = self
    planner_core.Memory.__init__ = init
    return FY.play(str(ROOT), str(FIRST), days, out, False, make)


def main(argv: list[str]) -> int:
    if argv[:1] == ["--play"]:
        sys.path.insert(0, str(ROOT / "brain"))
        return _play(argv[1], int(argv[2]), argv[3])
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("ground", nargs="+")
    ap.add_argument("--days", type=int, default=340)
    ap.add_argument("--json")
    ap.add_argument("--full", action="store_true")
    a = ap.parse_args(argv)
    got = {g: run(g, a.days) for g in a.ground}
    for g in got.values():
        print(show(g, a.full))
    if a.json:
        Path(a.json).write_text(json.dumps(got, ensure_ascii=False), encoding="utf-8")
    return 1 if any(g["crashes"] or g["dies"] for g in got.values()) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
