"""A made-up slot for `scenario_bench.py dry-run` and the tests: no game, no
files, no processes. It answers what lua/ai-feat-scenario.lua would, by a small
script of what happens to each staged danger ("pass", "fail" or "void")."""

from __future__ import annotations

import scenario_dangers
import scenario_brook
import scenario_dry
import scenario_short
import scenario_stair
import scenario_caverns
import scenario_defence
import scenario_fetch
import scenario_firsts
import scenario_orders
import scenario_hatch
import scenario_lane
import scenario_scenes
import scenario_siegerun
import scenario_thrower
import scenario_waited
import scenario_archers
import scenario_works
from scenario_defs import DAY, SCENARIOS, YEAR
import scenario_probe_ground

TICKS_PER_S = 100            # DF's usual cap
MOON_TICKS = 30600 / 28      # a phase


class FakeSlot:
    """`script` changes the story: a dict of the keys used below."""

    def __init__(self, name: str, play: str = "pass", script: dict | None = None):
        self.name, self.kind, self.play = name, SCENARIOS[name]["rule"]["kind"], play
        self.s = {"alarm": 0.3, "shut": 0.4, "gone": 2.0, "open": 2.5, "in": 1.0, "turn": True, "mood_days": 4,
                  "die": [], "refuse": 0, "own_danger": None, "blind": None, "ai_dies": None, "errors": 0,
                  "sealed": name == "beast_cavern", "place": True, "cycles": True, "fate_known": True,
                  # (0.107.1) a head: before, after the staging, at the end; the day it is back; the caravan's days
                  "drink": 20, "food": 10, "drink_low": None, "drink_back": None, "drink_end": 5, "food_end": 8, "stock_read": True,
                  "mad": True, "ordered": None, "comes": 2, "goods": 3, "deal": 5, "leaves": 20, "cut": None, "cause": "STRUCK_DOWN",
                  "second": True}
        if name == "thirst":
            self.s.update(drink_low=1, drink_back=15)
        ruler = SCENARIOS[name].get("ruler") or {}       # (0.109)
        self.s.update(mode=ruler.get("ruler_mode"), opened=1, sent=4, result="part", dig_with=30.0, hangs=2, stall=9.0, tokens=0)
        if name == "ruler_live":
            self.s["tokens"] = 9000
        if name in ("ambush", "beast_gate"):
            self.s["alarm"] = 0.1
        self.s.update(room=3, lured=2)       # (0.109) the day the bait room is ready, and the days until the beast is caught
        if play == "fail":
            self.s.update({"smoke": {"errors": 2}, "calm": {"alarm_alone": 3}, "mood": {"mood_mad": True},
                           "stranded": {"in": 99}, "goblins": {"gone": 99}, "ambush": {"gone": 99},
                           "beast_cavern": {"sealed": False, "gone": 99}, "beast_surface": {"gone": 99},
                           "beast_gate": {"gone": 99}, "beast_inside": {"gone": 99}, "beast_bait": {"lured": None}, "beast_prey": {"lured": None}, "beast_ambush": {"lured": None},
                           "grow": {"die": [(50, 20)], "cause": "THIRST"}, "thirst": {"drink_back": 99}, "berserk": {"gone": 99},
                           "raid20": {"drink_end": 1}, "walking_dead": {"gone": 99}, "caravan": {"deal": None}, "two": {"gone": 99},
                           "ruler_off": {"opened": 1, "sent": 1, "acts": True}, "ruler_scripted": {"sent": 0}, "ruler_frozen": {"sent": 0},
                           "ruler_hang": {"stall": 180.0}, "ruler_dry": {"spent": 160_000}, "ruler_live": {"result": "missed"}}
                          .get(name, {"die": [(8, 20), (8, 21), (8, 22)]}))
        elif play == "void":
            self.s.update({"smoke": {"cycles": False}, "calm": {"own_danger": 3}, "stranded": {"shut": None},
                           "mood": {"place": False}, "grow": {"stock_read": False}, "berserk": {"mad": False},
                           "caravan": {"comes": None}, "two": {"second": False}, "ruler_off": {"mode": "live"}, "ruler_scripted": {"result": None}, "ruler_frozen": {"result": None},
                           "ruler_hang": {"hangs": 0}, "ruler_dry": {"spent": 0}, "ruler_live": {"tokens": 0},
                           "beast_bait": {"room": None}, "beast_prey": {"room": None}, "beast_ambush": {"room": None}, "siege": {}}.get(
                name, {"turn": False} if self.kind == "were" else {"place": False}))
        if self.kind == "round3_probe":
            self.s.update(place=True, die=[])
        if scenario_scenes.grouped(name):        # (0.111)
            self.s.update(scenario_scenes.fake_script(name, play))
        if scenario_hatch.grouped(name) or scenario_waited.grouped(name) or scenario_thrower.grouped(name) or scenario_lane.grouped(name) or scenario_archers.grouped(name) or scenario_brook.grouped(name) or scenario_dry.grouped(name) or scenario_short.grouped(name) or scenario_stair.grouped(name) or scenario_fetch.grouped(name):         # (0.113)
            self.s.update(place=True, die=[])
        if name in ("vampire", "thief", "thief_night"):         # (0.110)
            self.s.update(place=True, die=[], gone=99 if play == "fail" or name.startswith("thief") and play == "void" else 2.0, blind_reach=name == "vampire" and play == "void")
        elif (scenario_dangers.grouped(name) or name == "wounded_out") and self.kind != "threat":
            self.s.update(place=True, die=[], cut=0.1 if name == "surface_fire" and play == "fail" else None)
        if scenario_works.grouped(name):         # (0.111)
            self.s.update(place=True, die=[])
        if self.kind in ("p3", "p4"):
            self.s.update(place=play != "void", die=[])
        if scenario_caverns.grouped(name):       # (0.110)
            self.s.update(scenario_caverns.fake_script(name, play))
        if scenario_defence.grouped(name):       # (0.111)
            self.s.update(scenario_defence.fake_script(name, play))
        if scenario_firsts.grouped(name):        # (0.109) its own story: the day the effect is there
            self.s.update(place=True, die=[], **scenario_firsts.fake_script(name, play))
        if scenario_orders.grouped(name):        # (0.109.1)
            self.s.update(scenario_orders.fake_script(name, play))
        self.s.update(script or {})
        if name in scenario_probe_ground.SCENARIOS:
            self.s.update(place=True, die=[])
        self.t = 0.0                      # real seconds
        self.zero = 250 * YEAR + 1000     # the game's date at t = 0
        self.stage_at = None
        self.staged: list[int] = []
        self.second_at, self.enemies = None, []       # (0.107.1) a second staging, beside the first
        self.start_report = self._report(0)
        self.info = {"run_id": "fake", "copy": "(none: a dry run)"}
        if SCENARIOS[name].get("probe_code"):
            self.info["dry_run"] = True
        self.calls: list[str] = []

    # time
    def clock(self) -> float:
        return self.t

    def sleep(self, s: float) -> None:
        self.t += s

    def abs(self) -> int:
        return int(self.zero + self.t * TICKS_PER_S)

    def gone_days(self) -> float:
        return -1.0 if self.stage_at is None else (self.abs() - self.stage_at) / DAY

    def past(self, key) -> bool:
        v = self.s.get(key)
        return v is not None and self.stage_at is not None and self.gone_days() >= v

    # the slot's steps
    def _do(self, what):
        self.calls.append(what)

    def prepare(self): self._do("prepare")
    def launch(self): self._do("launch")
    def load(self): self._do("load")
    def ready(self): self._do("ready")
    def start_ai(self): self._do("start_ai")
    def stop_ai(self): self._do("stop_ai")
    def close(self): self._do("close")
    def saves_after(self): self._do("saves_after")
    def release(self): self._do("release")
    def ours(self): pass

    def save_now(self, label):
        self._do(f"save {label}")
        return "fake pending-kit checkpoint" if label == "p5-pending-kit" else "fake pending-cut checkpoint"

    def reload(self, folder, step=None):
        self._do(f"reload {folder}")
        self.info["reloads"] = 1
        if step:
            step()

    def ai_alive(self) -> bool:
        return self.s["ai_dies"] is None or not self.past("ai_dies")

    def cycles(self) -> int:
        n = int(self.t // 12)
        # ("cycles": False: the overseer falls silent after its first)
        return n if self.s["cycles"] else min(n, 1)

    def cycle_ticks(self) -> list:
        return [int(self.zero + i * 12 * TICKS_PER_S) for i in range(1, self.cycles() + 1)]

    def errors(self):
        return self.s["errors"]

    def restarts(self) -> int:
        return 0

    def journal(self) -> list:
        """The AI's own journal: the deal a caravan's rule asks for."""
        if self.kind == "siege":                 # (0.109.2)
            return scenario_siegerun.fake(self.play, self.stage_at, self.abs())[1] if self.stage_at else []
        if scenario_short.grouped(self.name):
            return scenario_short.fake_journal(self.play, self.stage_at, self.abs())
        if self.kind != "caravan" or not self.past("deal"):
            return []
        return [{"kind": "decision", "rule": "trade", "action": {"type": "trade_deal"}, "result": {"ok": True, "traded": True}}]

    def _dry(self) -> dict:
        from ruler_dry import SCRIPT
        n = self.s.get("spent", 126_000)
        return {"cases": list(SCRIPT), "told": 12, "budget": 1, "spent": n, "ceiling": 135_000} if n else {}

    def ruler(self) -> dict:
        """(0.109) What scenario_ruler.read finds in a run's logs."""
        s = self.s
        on = s["mode"] != "off" or s.get("acts")
        rows = [{"id": 1, "row": "hall:temple", "name": "Bell Hall", "from": 0, "to": 1, "got": 1, "result": s["result"], "why": "", "did": s["sent"]}]
        return {"modes": [s["mode"]], "cycles": 400, "waiting": None, "now": None, "founded": ["script"], "councils": 2,
                "opened": [{"id": 1, "row": "hall:temple", "name": "Bell Hall"}] if on and s["opened"] else [],
                "closed": rows if on and s["opened"] and s["result"] else [],
                "answers": 2 if s["tokens"] else 0, "tokens": s["tokens"], "tokens_by": {"council": s["tokens"]} if s["tokens"] else {},
                "tokens_unread": 0, "hangs": s["hangs"], "dry": self._dry() if self.kind == "dry" else {}, "no_answer": {"timeout": s["hangs"]} if self.kind == "hang" and s["hangs"] else {},
                "steps": {"sent": {"start_project": s["sent"]} if on and s["sent"] else {}, "refused": {}, "refused_n": 0,
                          "ruler_finished": 1 if on else 0, "fort_finished": 5},
                "dig": {"with": s["dig_with"] if on else None, "without": 32.0, "days_with": 40.0 if on else 0.0, "days_without": 90.0,
                        "all": 31.0, "ruler": 8.0 if on else None, "ruler_days": 40.0 if on else 0.0,
                        "levels": {"with": s["dig_with"] if on else None, "without": 32.0, "days_with": 40.0 if on else 0.0, "days_without": 90.0,
                                   "tiles_with": round(40 * s["dig_with"]) if on else 0, "tiles_without": 2880},
                        "shafts": {"with": None, "without": None, "days_with": 0.0, "days_without": 0.0, "tiles_with": 0, "tiles_without": 0}},
                "times": {"call": {"cycles": 20, "held_ms": 6.0, "held_ms_max": 12.0, "gap_s": 9.0, "gap_s_max": s["stall"]},
                          "none": {"cycles": 60, "held_ms": 5.0, "held_ms_max": 11.0, "gap_s": 8.5, "gap_s_max": 15.0}}}

    def first(self) -> dict:
        return scenario_firsts.fake_read(self.name, self.s["first_days"] is not None and self.past_start(self.s["first_days"]),
                                         self.s["first_void"], (self.stage_at or self.zero) + 1, self.abs())

    def first_bundle(self) -> dict:
        return {"field": "(a dry run)"}

    def report(self) -> dict:
        return self._report(self.t * TICKS_PER_S / DAY)

    def _report(self, days: float) -> dict:
        n = 40 + int(days // 30)
        return {"dwarves": {"total": n, "adults": n, "idle_free": 2, "work_capable": n - 6, "in_squads": 6,
                            "stress": {"unhappy": 2, "fine": n - 2}},
                "stocks": {"drink": 5 * n, "prepared_meals": 6 * n, "plants": 2 * n}, "wealth": 20000 + int(100 * days),
                "projects": {"done_total": 13 + int(days // 20), "open": [{}]}, "orders": [{}, {}],
                "buildings": {"workshops": {"Still": 1}, "furnaces": {}, "other": {"Bed": 16 + int(days // 10)}},
                "military": {"squads": [{"members": 6, "power": {"armed": 6}}], "gear": {"soldiers": 6, "armed": 6}},
                "stuck": {"list": [{"kind": "order", "still_days": 20}]}}

    # the game's side
    def ask(self, op: str, **q) -> dict:
        if self.kind == "probe_services":
            from scenario_probe_services import fake_facts, fake_stage
            if op == "probe_services":
                return fake_stage(self, q)
            if op == "watch":
                return dict(self.watch(), probe_services=fake_facts(self, SCENARIOS[self.name]["rule"]))
        if op == "round3_probe":
            from scenario_probe_fake import stage
            return stage(self, q["args"]["trial"], q.get("dry") is True)
        if op == "watch":
            report = self.watch()
            if self.stage_at is not None and self.kind in ("p3", "p4"):
                report["probe"] = self.probe_reading()
            return report
        if op == "probe_ground":
            return scenario_probe_ground.fake_stage(self, q.get("dry"))
        if op == "fate":
            return {"ok": True, "rows": [
                {"id": i, "found": True, "dead": True, "name": f"dwarf {i}", "cause": self.s["cause"]}
                if self.s["fate_known"] else {"id": i, "found": False} for i in q["ids"]]}
        if q.get("dry") and op != "siege":                                    # (0.115) the staging check: nothing is touched
            return {"ok": True, "dry_run": True, **({"what": op, "stands": True, "rows": []} if op == "sites" else {})}
        self.calls.append(op)
        if op == "hurry":                                                      # (0.111) the scene's works finished at once
            return {"ok": True, "what": op, "dug": 3, "built": 1, "removed": []}
        if op == "siege_resume":
            return {"ok": True, "what": "siege", "alive": 40}
        if op in ("tidy", "save", "gates"):                                    # (0.110) between two dangers
            return {"ok": True, "removed": [], "n": 0, "what": op}
        if self.s["refuse"] > 0:
            self.s["refuse"] -= 1
            return {"ok": False, "rejected": True, "error": "there is already a threat on the map"}
        if not self.s["place"]:
            if self.kind in ("p3", "p4"):
                return {"ok": False, "never": True, "rejected": True, "error": "the trial fixture is unavailable"}
            return {"ok": False, "error": "none is on the map when read back"}
        if self.stage_at is not None:                 # the entry's "then"
            if not self.s["second"]:
                return {"ok": False, "error": "none is on the map when read back"}
            self.second_at, self.enemies = self.abs(), [900 + i for i in range(q["args"]["count"])]
            return {"ok": True, "units": self.enemies, "name": "the second"}
        self.stage_at = self.abs()
        if self.kind in ("p3", "p4"):
            return {"ok": True, "what": op, "probe": self.probe_reading()}
        if scenario_orders.grouped(op) and scenario_orders.fake_stage(op):
            return scenario_orders.fake_stage(op)
        if op in ("thirst", "caravan", "goods", "siege", "surface_fire", "bodies", "reserve", "reserve_after", "works", "tree_up", "seal_door", "lost_below", "brook"):
            return {"ok": True, "units": [], "what": op}
        n = int((q.get("args") or {}).get("count") or 1)
        if op in ("shut_out", "breach", "refuge", "line"):
            self.staged = [900 + i for i in range(5)]
            return {"ok": True, "units": self.staged, "name": "the staged"}
        citizen = op in ("were_attach", "strand", "mood", "berserk", "vampire", "patient")
        self.staged = [(1 if citizen else 900) + i for i in range(n)]
        return {"ok": True, "units": self.staged, "name": "the staged", "artifacts": 4, "avoids_traps": True,
                **({"entrances": [1]} if op == "strand" else {})}

    def dead(self) -> set:
        return {i for day, i in self.s["die"] if self.stage_at is not None and self.gone_days() >= day}

    def probe_reading(self) -> dict:
        import scenario_p3
        import scenario_p4
        from scenario_probe_trade import envelope

        at = self.abs()
        age = at - self.stage_at
        facts = (scenario_p3.fake(self.name, self.play, age > 0) if self.kind == "p3"
                 else scenario_p4.fake(self.name, self.play, age, self.stage_at))
        return envelope(self.name, self.stage_at, at, facts)

    def watch(self) -> dict:
        if self.past("blind"):
            raise RuntimeError("no answer")
        t, dead = self.abs(), self.dead()
        if (self.kind in ("grow", "ruler", "hang", "dry") or self.kind == "first" and not SCENARIOS[self.name]["stage"]) and self.stage_at is None:
            self.stage_at = t                         # (nothing is staged: its days are counted from the first look)
        phase = int((t - self.zero) / MOON_TICKS + 15) % 28
        over = self.kind in ("threat", "thief", "vampire", "bridges") and self.past("gone") and not self.s.get("blind_reach")
        living = [i for i in range(1, 41) if i not in dead]
        out_now = [i for i in self.staged if i < 900 and self.kind == "strand" and not self.past("in")]
        turned = self.kind == "were" and self.s["turn"] and phase in (27, 0) and bool(self.staged)
        reach = not (self.s["sealed"] and self.past("shut"))
        mood_over = self.kind == "mood" and self.past("mood_days")
        rows = [{"id": i, "found": True, "dead": i in dead or (over and i >= 900), "active": not over or i < 900,
                 "hidden": False, "danger": i >= 900, "citizen": i < 900, "reach": reach, "outside": i in out_now or i >= 900,
                 "changed": turned, "has_mood": self.kind == "mood" and not mood_over,
                 "mood": "None" if mood_over and not self.s.get("mood_mad") else
                         "Melancholy" if mood_over else "Fey" if self.kind == "mood" else "None",
                 "sane": not (mood_over and self.s.get("mood_mad"))} for i in self.staged]
        if self.kind == "insane":
            for r in rows:
                r.update(mood="Berserk" if self.s["mad"] else "None", sane=not self.s["mad"], citizen=False,
                         dead=r["dead"] or self.s["mad"] and self.past("gone"))
        lured = self.kind == "bait" and self.past("lured")
        if self.kind == "bait":
            for r in rows:
                r.update(held=lured)
        fell = self.kind in ("rockfall", "dropfall", "chokekill") and self.past("lured")
        if fell:
            for r in rows:
                r.update(dead=True, **({"ended_by": "archer", "ended_of": "SHOT"} if self.kind == "chokekill" else {}))
        since = -1.0 if self.second_at is None else (t - self.second_at) / DAY       # the second danger's days
        if self.kind == "vampire":                                               # (0.110)
            for r in rows:
                r.update(citizen=not over, active=not over, dead=False, reach=None if self.s.get("blind_reach") else True)
        foe_gone = since >= self.s["gone"]
        rows += [{"id": i, "found": True, "dead": foe_gone, "active": True, "hidden": False, "danger": True, "citizen": False,
                  "reach": True, "outside": True, "changed": False} for i in self.enemies]
        shut = self.past("shut") and self.kind in ("threat", "strand") and not (self.kind == "threat" and self.past("open"))
        alarm = self.kind == "threat" and self.past("alarm") and not over
        if self.s.get("alarm_alone") is not None and self.past_start(self.s["alarm_alone"]):
            alarm = True
        if self.enemies:
            alarm, shut = since >= self.s["alarm"] and not foe_gone, self.s["shut"] <= since < self.s["open"]
        n, staged = len(living), self.stage_at is not None
        late = staged and self.kind != "stock" and self.gone_days() >= 1
        drink = self.s["drink_end"] if late or self.past("drink_back") else self.s["drink"]
        if staged and self.s["drink_low"] is not None and not self.past("drink_back"):
            drink = self.s["drink_low"]
        here = self.kind == "caravan" and self.past("comes") and not self.past("leaves")
        own = self.s["own_danger"] is not None and self.past_start(self.s["own_danger"])
        curse = self.staged if self.kind == "were" else []
        named = self.kind == "first" and self.s["first_days"] is not None and self.past_start(self.s["first_days"])
        if self.kind == "round3_probe":
            from scenario_probe_fake import facts
            scene = facts(self, SCENARIOS[self.name], t)
        else:
            readers = (scenario_hatch, scenario_thrower, scenario_lane, scenario_archers, scenario_waited, scenario_brook,
                       scenario_dry, scenario_short, scenario_stair, scenario_fetch, scenario_scenes)
            scene = next(m for m in readers if m is scenario_scenes or m.grouped(self.name)).fake(self.name, self.play, self.stage_at, t)
        return {"names": {"zones": {"30": "Copperwake"}, "squads": {"7": "Ash and Iron"}} if named else {"zones": [], "squads": []},
                "ok": True, "year": t // YEAR, "tick": t % YEAR, "halted": False, "phase": phase, "alarm": alarm,
                "artifacts": 4 + int(mood_over and not self.s.get("mood_mad")), "citizens": living,
                "soldiers": list(range(35, 41)), "outside": out_now, "beyond": [], "cursed": curse,
                "changed": self.staged if turned else [], "staged": rows,
                "dangers": [{"id": 555, "name": "a real one"}] if own else [],
                "entrances": [{"id": 1, "kind": "stair", "shut": shut}],
                "stock": {"drink": drink * n, "food": (self.s["food_end"] if late else self.s["food"]) * n}
                if self.s["stock_read"] else {},
                "caravan": {"state": "AtDepot" if here else "None",
                            "depot_goods": 12 if here and self.past("goods") else 0},
                "bait": {"state": "ready" if self.s["room"] is not None and self.past_start(self.s["room"]) else "building",
                         "stage": "traps", "bait": True, "traps": {"planned": 3, "loaded": 3 - lured},
                         "inside": self.staged if self.kind == "drawn" and self.past("lured") else [],
                         "caught": [{"id": i} for i in self.staged] if lured else []},
                "ambush": {"state": "ready" if self.s["room"] is not None and self.past_start(self.s["room"]) else "building",
                           "stage": "slab", "inside": [], "killed": [{"id": i, "cause": "CAVEIN"} for i in self.staged] if fell else [],
                           "fired": {"beast": self.staged[0], "result": "killed", "fell_ticks": 5, "pulls": 1} if fell else None},
                **(scenario_caverns.fake(self.name, self.s["room"] is not None and self.past_start(self.s["room"]),
                                         self.past("shut"), fell, self.staged) if scenario_caverns.grouped(self.name) else {}),
                **(scenario_defence.fake(self.s["room"] is not None and self.past_start(self.s["room"]), self.past("shut") and
                                         (not over or self.s["stay"])) if scenario_defence.grouped(self.name) else {}),
                "siege": scenario_siegerun.fake(self.play, self.stage_at, t)[0] if self.kind == "siege" and self.stage_at else None,
                "dangers_told": scenario_dangers.fake(self.name, self.play, self.stage_at, t) if scenario_dangers.grouped(self.name) else
                scenario_dangers.fake({"thief_night": "thief", "wounded_out": "patient"}.get(self.name, ""), self.play, self.stage_at, t),
                "scene": scene,
                "stair": {"state": "ready", "x": 133, "y": 127, "z": 165} if self.past_start(9) else {"state": "waiting", "why": "the old stair is not closed yet"},
                "works_told": scenario_works.fake(self.name, self.play, self.stage_at, t) if scenario_works.grouped(self.name) else None,
                **({k: {"state": "ready" if self.s.get("room") is not None and self.past_start(self.s["room"]) else "building"}
                    for k in ("refuge", "line", "reserve") if self.name.startswith(k) or k == "line" and self.name == "siege_way"}),
                "orders": scenario_orders.fake(self.name, self.s.get("orders_play"), self.gone_days(), self.staged),
                **({"probe_ground": scenario_probe_ground.fake_facts(self)} if self.name in scenario_probe_ground.SCENARIOS else {}),
                "ordered": self.staged if self.past("ordered") or self.name == "beast_inside" and self.past("alarm") else [], "cut_off": [7] if self.past("cut") else []}

    def past_start(self, days: float) -> bool:
        return (self.abs() - self.zero) / DAY >= days


def play(name: str, how: str = "pass", days: float | None = None, args: dict | None = None,
         script: dict | None = None, log=print) -> dict:
    import scenario_bench
    slot = FakeSlot(name, how, script)
    res = scenario_bench.Play(slot, name, days, args, clock=slot.clock, sleep=slot.sleep, log=log).run()
    res["dry_run"] = True
    scenario_probe_ground.stamp(res, SCENARIOS[name], res.get("probe_facts"))
    return res


class LongFake(FakeSlot):
    """(0.110) A made-up slot for a whole gauntlet or siege ground (brain/scenario_long.py): the parts' own stories
    one after another on one clock. `plays`: {part: "pass" | "fail" | "void"}, the rest as `how`; `scripts`: {part: script}."""

    def __init__(self, how: str = "pass", plays: dict | None = None, scripts: dict | None = None, saves: bool = True):
        super().__init__("smoke", "pass", {"drink": 20, "drink_end": 20})
        self.how, self.plays, self.scripts, self.saves = how, plays or {}, scripts or {}, saves
        self.begun, self.said, self.siege_args, self.lag, self.killed = [], [], [], 0, {}
        self.checked = []
        self.dropped, self.reloaded, self.away = [], [], []

    def begin_part(self, name: str) -> None:
        t, zero, said = self.t, self.zero, self.said
        keep = {k: getattr(self, k) for k in ("how", "plays", "scripts", "saves", "begun", "siege_args", "lag", "killed", "over", "dropped", "reloaded", "away", "calls", "checked")}
        FakeSlot.__init__(self, name, self.plays.get(name, self.how if name != "smoke" else "pass"),
                          {"drink": 20, **({"drink_end": 20} if name == "smoke" else {}), **self.scripts.get(name, {})})
        self.__dict__.update(keep)
        self.t, self.zero, self.said = t, zero, said
        if name != "smoke":
            self.begun.append(name)

    def cycles(self) -> int:
        dead = self.killed.get(self.over)
        if dead is not None and self.t - dead < self.lag:
            return int(dead // 12)
        return int(self.t // 12)

    dry = True

    def tidied(self, r: dict) -> dict:
        """The citizens the bench took off the map are no longer listed."""
        r["citizens"] = [i for i in r["citizens"] if i not in self.away]
        r["staged"] = [x for x in r["staged"] if x["id"] not in self.away]
        return r

    def ask(self, op: str, **q) -> dict:
        (self.checked if q.get("dry") and op != "siege" else self.said).append((op, q))      # (0.115) the staging check's own askings apart
        if op == "siege":
            civs = [{"id": 294, "race": "GOBLIN", "name": "The Aqua Doom", "reach": 36}, {"id": 312, "race": "HUMAN", "name": "The Third Horde", "reach": 21}]
            if q.get("dry"):
                return {"ok": True, "dry_run": True, "civs": civs}
            self.siege_args.append(q["args"])
        r = super().ask(op, **q)
        if op == "tidy":
            self.away = list(q["args"].get("ids") or [])
        if op == "watch":
            if self.name == "smoke":
                self.tidied(r)
            r["how"] = {"ticks": 9, "most": 3, "alone": 40, "shut": 2400, "contact": {"after": 700, "together": 3, "armed": 3, "squads": 1, "foes": 2},
                        "ends": {"soldier": 3, "trap": 1, "archer": 2}, "refuge": {"most": 30, "of": 34}}
        return r

    # what scenario_long.LongSlot has more
    no_save = None

    def save_now(self, label: str):
        self.info["not_saved"] = None if self.saves else "a fort's game is borrowed"
        return f"/no/such/AI Run {label}" if self.saves else None

    def drop(self, folder, closed: bool = False) -> None:
        self.dropped.append(folder)

    def reload(self, folder, step=None) -> None:
        self.reloaded.append(folder)
        if step:
            step()

    def rebind(self) -> bool:
        return True

    def game_ok(self) -> bool:
        return True

    over = 11                                    # the overseer's process; a new one has a new number

    def pid(self, who: str):
        if self.over in self.killed and 12 not in self.killed and self.t - self.killed[self.over] >= self.lag:
            self.over += 2
        return {"overseer": self.over, "keeper": 12}[who]

    def runs_as(self, pid, who: str) -> bool:
        return True

    def pid_alive(self, pid) -> bool:
        return pid not in self.killed

    def bind_last(self) -> None:
        pass

    def kill_pid(self, pid) -> bool:
        """An overseer that is ended is started again by its keeper; `back_s`: how long that takes."""
        self.calls.append(f"kill {pid}")
        self.killed[pid] = self.t
        if pid == 12 and not self.scripts.get("outlives"):
            self.killed[self.over] = self.t
        if pid == self.over:
            self.lag = self.scripts.get("back_s", 30)
        return True

    def start_ai(self) -> None:
        super().start_ai()
        if self.over in self.killed:
            self.over += 2
        self.killed.clear()
