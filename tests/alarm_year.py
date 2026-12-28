"""(0.109.1 alarm) A game year of a fort under a prowling, sitting or harmless enemy, played
through the real planner (note_cycle, plan, select, record), a cycle a game day of 12.5 s.

The world is small and has no chance in it. The enemies stand so many tiles from the gate
(`pos`), the workers go out to OUT tiles while no alarm holds them; the gate watcher, the
shelter, the squads' orders and what the bridge answers are played after lua/ai-gates-watch,
ai-feat-alarm and ai-military. A fight goes by planner_matchup's own odds: at 1.5x or better the
enemies die on the second day of the order for a few wounded, below 0.8x the squad loses a third.

What the numbers rest on (assumed, not measured): a dwarf eats 2 and drinks 5 a season; in peace
the farms and stills make 1.15 of that, a part of the food from outside; half of it in a shelter that
holds the kitchens (alarm_work_in), else none; a log a day a 10 dwarves with the woodcutters out; the
broker needs 5 days in a row with the depot open to him.

Not a test file; for the table (another tree's brain: --brain):
    python tests/alarm_year.py [--brain <tree>] [--forts 11,30,90] [--foes prowl,...] [--days 336]
"""

from __future__ import annotations

import argparse
import copy
import gzip
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if __name__ == "__main__" and "--brain" in sys.argv:
    BRAIN = Path(sys.argv[sys.argv.index("--brain") + 1]).resolve() / "brain"
else:
    BRAIN = HERE.parent / "brain"
sys.path.insert(0, str(HERE))
import harness  # noqa: E402,F401  (its own logs folder)
sys.path.insert(0, str(BRAIN))
import planner  # noqa: E402
from planner import Memory, PLANNER_CONFIG, plan, record  # noqa: E402
from planner_core import TICKS_PER_DAY  # noqa: E402

assert Path(planner.__file__).resolve().parent == BRAIN, planner.__file__

STATES = HERE / "fixtures" / "f106" / "states"
FORTS = {11: "c-y250-autumn", 30: "e-y252-summer", 90: "f-y254-autumn"}
OUT = 20                    # how far out the workers go
DAY_S = 12.5
YEAR = 336


# --- the enemies: pos(day) tiles from the gate, None: not on the map ----------------------

def prowl(d):
    """The gate's three goblins (replaygate): a month of coming and going, ten days away."""
    k = d % 40
    return None if not 3 <= k < 34 else 8 if k % 14 in (3, 4, 9) else 90


FOES = {
    "none": dict(n=0, pos=lambda d: None),
    "prowl": dict(n=3, pos=prowl),
    # the same, but nobody ever catches them: gone when a squad comes out
    "prowl_wary": dict(n=3, pos=prowl, wary=True),
    "sit": dict(n=5, pos=lambda d: 50 if d >= 3 else None),            # could walk in, never does
    "sit_cut_off": dict(n=5, pos=lambda d: 70 if d >= 3 else None, cut_off=True, near_days=(3, 4)),   # on ground of its own
    "far": dict(n=3, pos=lambda d: (65 + 10 * (d % 4)) if d >= 3 else None, wary=True),    # never within 30 of a dwarf
    "beaten": dict(n=2, pos=lambda d: 25 if d % 60 >= 3 else None),
    "siege": dict(n=20, pos=lambda d: 25 if 3 <= d < 60 else None, wary=True),
    # (0.109.1) agitated animals: `dist` tiles from the nearest dwarf, wherever he works; in the air four days of
    # five (no walk group), perched the fifth. B's cardinals: 200 days, 29-137 tiles off, over the dwarves now and then
    "birds": dict(n=6, pos=lambda d: 45 if 3 <= d < 203 else None, wild=True, flier=True, wary=True, size=20000,
                  dist=lambda d: (12, 45, 80, 110, 90, 70, 55, 28, 60, 100, 130, 120, 95, 85)[d % 14]),
    "birds_over": dict(n=6, pos=lambda d: 15 if 3 <= d < 203 else None, wild=True, flier=True, wary=True, size=20000,
                       dist=lambda d: 8 + d % 20),
    "birds_far": dict(n=6, pos=lambda d: 100 if 3 <= d < 203 else None, wild=True, flier=True, wary=True, size=20000,
                      dist=lambda d: 80 + d % 50),
    "bird_folk": dict(n=6, pos=lambda d: 45 if 3 <= d < 63 else None, wild=True, flier=True, wary=True, size=4000, folk=True,
                      dist=lambda d: (111, 80, 45, 12, 30, 70, 100)[d % 7]),
    "walkers": dict(n=4, pos=lambda d: 45 if 3 <= d < 63 else None, wild=True, wary=True, size=25000,
                    dist=lambda d: (138, 90, 45, 20, 10, 40, 80)[d % 7]),
    # F's: spotted, a day later hidden again, and alive on the map for good; twice a year
    "ambusher": dict(n=1, pos=lambda d: 60 if d % 168 in (10, 11) else None, wary=True, hides=True, dist=lambda d: 114),
}


def base(n: int) -> dict:
    p = next(STATES.glob(f"{FORTS[n]}*.json.gz"))
    s = json.loads(gzip.decompress(p.read_bytes()).decode("utf-8"))
    was = s["dwarves"]["total"]
    for k in ("total", "adults", "work_capable"):
        s["dwarves"][k] = max(1, round(s["dwarves"].get(k, was) * n / was))
    sq = s["military"].get("squads") or []
    if n == 30:
        s["military"]["squads"] = sq = sq[:1]
    for q in sq:
        q["power"].update(in_hand=min(q["members"], q["power"].get("armed") or 0))
        q.update(ai_orders=0, orders=0)
    s["military"]["soldiers"] = sum(q["members"] for q in sq)
    s["others_on_map"].update(threats=[], threats_that_can_reach_dwarves=0, merchants=0)
    s["hazards"].update(berserk=[], wet=[], burning=[])
    s.update(civ_alert=False, civ_alert_ready=True, alarm_foes={"n": 0, "watch": {}, "lurk": 0}, fights={},
             events_waiting=0)
    s["entrances"].update(intruders_inside=[], scanned=True, armed=False)
    s.setdefault("weather", {})
    return s


class World:
    def __init__(self, n: int, foe: str, days: int = YEAR, cfg=None, dead_on: int = 40, **over):
        self.n, self.f, self.days = n, dict(FOES[foe], **over), days
        self.cfg = cfg or dict(PLANNER_CONFIG)
        self.s0, self.m = base(n), Memory()
        self.up = self.armed = self.shut = False
        self.work_in = self.near_gates = self.kept = False      # (kept: in by the weather's burrow, no alarm)
        self.squads = {q["id"]: dict(q) for q in self.s0["military"].get("squads") or []}
        self.on = {}                    # squad -> days it has been out at them
        self.watch: list = []
        self.dead_foes: set = set()
        self.band, self.was_here = 0, False
        self.newcomers = 0              # migrants still on their way in
        st = self.s0["stocks"]
        self.drink, self.food = float(st["drink"]), float(st["prepared_meals"] + (st.get("plant_growths") or 0) * 0.3)
        self.wood = float(st.get("wood") or 0)
        self.unburied, self.buried_work, self.dead_on = 0, 0, dead_on
        self.trade_days = 0
        self.log: list = []             # (day, up)
        self.r = {"alarm": 0, "flips": 0, "raises": 0, "outside": 0, "dig": 0, "danger": 0.0, "wood_min": 1e9,
                  "drink_min": 1e9, "food_min": 1e9, "trades": 0, "caravans": 0, "migrants_met": 0, "unburied": 0,
                  "killed": 0, "lost": 0, "cut": 0, "dry": 0, "hungry": 0, "over": 0, "over_far": 0}
        self.whys: list = []
        self.notes: list = []

    # -- what stands where --

    def foes(self, d: int):
        pos = self.f["pos"](d)
        here = pos is not None
        if here and not self.was_here:
            self.band += 1              # another band (after one that was killed or left)
        self.was_here = here
        if not here:
            return [], None
        near = self.f.get("near_days")
        if near and near[0] <= d < near[1]:
            pos = 8
        ids = [900000 + 100 * self.band + i for i in range(self.f["n"])]
        return [i for i in ids if i not in self.dead_foes], pos

    def outside(self) -> int:
        """Civilians out of doors now."""
        work = 0 if self.up or self.shut or self.kept else max(2, round(0.15 * self.n))
        return work + self.newcomers

    def state(self, d: int) -> dict:
        s = copy.deepcopy(self.s0)
        tick = 100 * TICKS_PER_DAY + d * TICKS_PER_DAY
        y, t = divmod(tick, YEAR * TICKS_PER_DAY)
        day = t // TICKS_PER_DAY
        s["date"].update(year=260 + y, tick=t, day=day % 28 + 1, season=("spring", "summer", "autumn", "winter")[day // 84])
        s["wall_time"] = 1e6 + d * DAY_S
        s["perf"] = {"fps": 100}
        ids, pos = self.foes(d)
        out = self.outside()
        # the watcher (ai-gates-watch should_close, may_reopen): shut with one within 12 tiles, or within
        # 60 and nobody out; shut while an invader is in sight, and after a band of three till the AI opens
        if self.armed and ids and (pos <= 12 or pos <= 60 and out == 0):
            self.shut = True
        elif self.shut and not ids and self.f["n"] <= 2:
            self.shut = False
        reach = bool(ids) and not (self.shut and not self.newcomers)
        near = self.f.get("near_days")
        if self.f.get("cut_off") and not (near and near[0] <= d < near[1]):
            reach = False
        workers = out - self.newcomers
        dist = None
        if ids:
            dist = max(0, pos - OUT) if workers and pos > OUT else 2 if workers else pos + 4
            if self.newcomers:
                dist = min(dist, max(2, abs(pos - 50)))
        if ids and self.f.get("dist"):
            dist = self.f["dist"](d)
        air = bool(ids and self.f.get("flier")) and d % 5 != 4
        if ids and self.f.get("flier"):
            reach = not air
        self.ids, self.pos, self.dist, self.reach = ids, pos, dist, reach
        rows = [{"id": i, "name": "Goblin", "race": "GOBLIN", "invader": True, "can_reach_dwarves": reach,
                 "distance_to_nearest_dwarf": dist, "levels_from_nearest_dwarf": 0, "layer": "upper_levels",
                 "size": self.f.get("size", 6000), "pos": {"x": 100 - pos, "y": 149, "z": 170}, "hostile": True}
                for i in ids]
        if self.f.get("wild"):
            for r in rows:
                r.update(name="Agitated Giant Cardinal" if self.f.get("flier") else "Agitated Giant Marmot", agitated=True,
                         invader=False, can_reach_dwarves=None if air else reach)
                r.update({"flier": True} if self.f.get("flier") else {}, **({} if self.f.get("folk") else {"animal": True}))
        o = s["others_on_map"]
        o["threats"], o["threats_that_can_reach_dwarves"] = rows, len(rows) if reach else 0
        o["merchants"] = 3 if self.caravan(d) else 0
        s["trade"].update(caravans=[{"civ": "dwarves", "state": "at_depot"}] if self.caravan(d) else [])
        s["civ_alert"], s["civ_alert_shelter"] = self.up, "ai"
        e = s["entrances"]
        e.update(armed=self.armed, citizens_outside=out, scanned_tick=tick)
        for x in e["entrances"]:
            x["closed"] = self.shut
        s["field_watch"].update(citizens_outside=out, merchants=o["merchants"])
        s["muster"] = {"outside": ids, "squads": {str(k): {"n": q["members"], "near": q["members"]}
                                                 for k, q in self.squads.items() if q.get("stationed")}}
        s["military"]["squads"] = [copy.deepcopy(q) for q in self.squads.values()]
        s["military"]["soldiers"] = sum(q["members"] for q in self.squads.values())
        s["alarm_foes"] = {"n": len(self.watch), "lurk": 0, "watch": {
            str(i): "dead" if i in self.dead_foes else "here" if i in ids or self.f.get("hides") else "left" for i in self.watch}}
        if self.f.get("hides") and self.watch and not ids:
            s["alarm_foes"]["lurk"] = 1
        s["near_gates"] = {"on": self.near_gates, "members": 0, "radius": 25, "gates": 1, "far": [], "far_total": 0}
        s["stocks"].update(drink=int(max(0, self.drink)), prepared_meals=int(max(0, self.food)), wood=int(self.wood))
        s["dead"].update(unburied=self.unburied)
        s.setdefault("society", {})["weather_keep_in"] = {"members": 5 if self.kept else 0}
        return s

    @staticmethod
    def caravan(d: int) -> bool:
        return any(a <= (100 + d) % YEAR < a + 24 for a in (20, 104, 188))        # spring, summer, autumn

    # -- one day --

    def act(self, a: dict) -> dict:
        t = a.get("type")
        if t == "civ_alert":
            self.up = bool(a["on"])
            self.r["flips"] += 1
            self.r["raises"] += self.up
            self.log.append((self.day, self.up))
            self.work_in = self.work_in and self.up
            return {"ok": True, "on": self.up}
        if t == "arm_gates":
            self.armed = True
        elif t == "open_gates":
            self.armed = self.shut = False
        elif t == "weather_burrow":
            self.kept = bool(a["on"])
        elif t == "near_gates":
            self.near_gates = bool(a["on"])
        elif t == "alarm_watch":
            self.watch = list(a["ids"])
        elif t == "alarm_work_in":
            self.work_in = True
            return {"ok": True, "added": 200, "near_enemy": 0}
        elif t in ("refresh_shelter", "setup_shelter"):
            return {"ok": True, "tiles": 500, "drink": int(self.drink), "wells": 1, "food": int(self.food)}
        elif t == "squad_orders" and isinstance(a.get("kill"), list):
            q = self.squads.get(a["squad_id"])
            if q:
                q.update(ai_orders=1, orders=1, kill_ids=[i for i in a["kill"]])
                q.pop("stationed", None)
                q.pop("sheltering", None)
        elif t in ("squad_station", "shelter_squads", "cancel_squad_orders", "squad_home", "recall_squads", "squad_recall"):
            for i in ([a["squad_id"]] if "squad_id" in a else a.get("squads") or a.get("squad_ids") or []):
                q = self.squads.get(i)
                if q is None:
                    continue
                q.pop("kill_ids", None)
                self.on.pop(i, None)
                at = a.get("station") or ({k: a[k] for k in "xyz"} if all(k in a for k in "xyz") else None)
                q.update(ai_orders=1 if t in ("squad_station", "shelter_squads") else 0)
                q.pop("stationed", None)
                q.pop("sheltering", None)
                if at:
                    q["stationed"] = at
                elif t == "shelter_squads":
                    q["sheltering"] = True
        return {"ok": True}

    def fight(self) -> None:
        from planner_matchup import judge
        ids = set(self.ids)
        party = [q for q in self.squads.values() if q["members"] > 0 and ids & set(q.get("kill_ids") or [])]
        for k in list(self.on):
            if k not in {q["id"] for q in party}:
                self.on.pop(k)
        for q in self.squads.values():
            if q.get("kill_ids") and not set(q["kill_ids"]) & ids:        # the bridge drops an order on nobody
                q.pop("kill_ids")
                q.update(ai_orders=0, orders=0)
        if not party or self.shut or self.f.get("cut_off") or not self.ids:
            return
        for q in party:
            self.on[q["id"]] = self.on.get(q["id"], 0) + 1
        if self.f.get("wary") or min(self.on.values()) < (2 if self.pos <= 40 else 4):
            return
        rows = [{"id": i, "size": self.f.get("size", 6000), "invader": True} for i in self.ids]
        ratio = judge(rows, party)["ratio"]
        if ratio >= 0.8:
            self.dead_foes |= ids
            self.r["killed"] += len(ids)
            lost = 0 if ratio >= 1.5 else 1
        else:
            lost = max(1, sum(q["members"] for q in party) // 3)
        self.r["lost"] += lost
        for q in party:
            take = min(lost, q["members"])
            q["members"], lost = q["members"] - take, lost - take

    def live(self, d: int) -> None:
        """The day's work, food, danger."""
        r, n = self.r, self.n
        from planner_guards import outdoor_danger
        s = self.last
        calm = not self.up
        open_ = calm and not self.shut and not self.kept and not outdoor_danger(dict(s, civ_alert=self.up), self.m, s["settings"]["traits"], self.cfg)
        r["alarm"] += self.up
        r["outside"] += open_
        r["dig"] += calm
        r["cut"] += bool(self.shut and self.newcomers)
        out = self.outside()
        # in danger: an enemy within 12 tiles of those outside (a dwarf-day each)
        if self.ids and self.reach and out:
            if self.pos <= OUT + 12 and not self.up and not self.shut:
                r["danger"] += out - self.newcomers
            if self.newcomers and self.pos <= 62:
                r["migrants_met"] += self.newcomers
        # an agitated animal within 30 tiles with people out: those near the gates, those anywhere
        if self.f.get("wild") and self.ids and self.dist <= 30 and calm and open_:
            r["over" if self.near_gates else "over_far"] += 1
        share_out = 0.6 if n < 20 else 0.35 if n < 60 else 0.2       # of the food: gathered, fished, hunted
        made = (1.15 * ((1 - share_out) + share_out * open_)) if calm else 0.5 if self.work_in else 0.0
        self.food += n * 2 / 84 * (made - 1)
        self.drink += n * 5 / 84 * ((1.15 if calm else made) - 1)
        self.wood = max(0.0, self.wood + n / 10 * open_ - n / 18 * calm)
        for k, v in (("food", self.food), ("drink", self.drink), ("wood", self.wood)):
            r[k + "_min"] = min(r[k + "_min"], round(v))
        r["dry"] += self.drink <= 0
        r["hungry"] += self.food <= 0
        self.food, self.drink = max(0.0, self.food), max(0.0, self.drink)
        if d == self.dead_on:
            self.unburied = 2
        if self.unburied:
            r["unburied"] += 1
            self.buried_work = self.buried_work + 1 if calm else 0
            if self.buried_work >= 3:
                self.unburied = 0
        # the caravan: five days in a row with the depot open to the broker
        if self.caravan(d):
            if d == 0 or not self.caravan(d - 1):
                r["caravans"] += 1
                self.traded, self.trade_days = False, 0
            self.trade_days = self.trade_days + 1 if calm and not self.shut else 0
            if self.trade_days >= 5 and not getattr(self, "traded", False):
                self.traded = True
                r["trades"] += 1
        # migrants: four of them, two days' walk from the edge, or till the gate opens
        if (100 + d) % 84 == 30 and (100 + d) % YEAR < 252:
            self.newcomers, self.walk = 4, 0
        elif self.newcomers:
            self.walk += 1
            if self.walk >= 2 and not (self.shut and self.pos is not None and self.pos <= 25):      # (let in: ai-gate-call)
                self.newcomers = 0

    def run(self) -> dict:
        for d in range(self.days):
            self.day = d
            s = self.last = self.state(d)
            notes = list(planner.note_cycle(s, self.m, self.cfg) or [])
            props, more = plan(s, self.m, self.cfg)
            chosen = planner.select(props, s, self.m)[0]
            res = []
            for p in chosen:
                a = p.action if isinstance(p.action, dict) else {}
                res.append((p, self.act(a)))
                if a.get("type") in ("civ_alert", "arm_gates", "open_gates") or p.rule in ("squad_attack", "shelter_squads", "squad_recall"):
                    self.whys.append((d, a.get("type"), a.get("on"), str(p.reason)[:170]))
            record(res, s, self.m)
            self.notes.append([n for n in notes + more if "alarm" in str(n) or "no work outside" in str(n)])
            if getattr(self.m, "guard_fails", None):
                self.fails = dict(self.m.guard_fails)
            self.fight()
            self.live(d)
        return self.r


COLS = ("alarm", "raises", "outside", "dig", "danger", "killed", "lost", "trades", "food_min", "drink_min", "wood_min", "dry",
        "hungry", "migrants_met", "cut", "unburied", "over", "over_far")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--brain")
    ap.add_argument("--forts", default="11,30,90")
    ap.add_argument("--foes", default=",".join(FOES))
    ap.add_argument("--days", type=int, default=YEAR)
    ap.add_argument("--why", action="store_true")
    ap.add_argument("--off", default="", help="switches off: a_on,b_on")
    a = ap.parse_args()
    print(f"{'fort':>4} {'foe':12}" + "".join(f"{c[:9]:>10}" for c in COLS))
    cfg = dict(PLANNER_CONFIG, **{k: False for k in a.off.split(",") if k})
    for n in a.forts.split(","):
        for f in a.foes.split(","):
            w = World(int(n), f, a.days, cfg=cfg)
            r = w.run()
            print(f"{n:>4} {f:12}" + "".join(f"{r[c]:>10g}" for c in COLS), getattr(w, "fails", ""), flush=True)
            if a.why:
                for x in w.whys:
                    print("     ", *x)
    return 0


if __name__ == "__main__":
    sys.exit(main())
