"""A stand-in for brain/ruler_catalog.py and the model, for tests/test_109_ruler_*.py (no test itself).
The fort of this world builds: each step the ruler sends brings its row's number up by one."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
import features  # noqa: E402
import tokens  # noqa: E402
import ruler_ask  # noqa: E402
import ruler_loop as L  # noqa: E402
import ruler_turn  # noqa: E402
from planner_core import PLANNER_CONFIG, Memory, Proposal  # noqa: E402

DAY, YEAR = 1200, 403200
KINDS = ruler_turn.ROW_KINDS
LABOUR = {"temple": 3, "jail": 2, "library": 4, "bolts": 1, "tavern": 4}       # the others 5


class World:
    def __init__(self, broken=()):
        self.have = {k: 0 for k in KINDS}
        self.broken, self.calls, self.flags, self.blocked = set(broken), 0, {}, set()
        self.log, self.memory, self.now = [], Memory(), 250 * YEAR
        self.memory.fort_run = "202612230101-ab12"
        self.cfg = dict(PLANNER_CONFIG, ruler_mode="scripted")
        self.siege, self.shows, self.rooms = False, False, []       # shows: the report tells of the rooms he gave (0.110)
        self.slowest = 0.0

    def install(self):
        tokens.FORT_LABEL = "DF-AI-C"      # its seed holds the fort folder's name: not the checkout's, or each tree has another ruler
        m = ModuleType("ruler_catalog")
        m.ROW_KINDS = KINDS
        m.menu = self.menu
        m.decrees = lambda s, memory, cfg, now: [
            {"id": f"room:{now // YEAR}", "kind": "room", "title": "A room for Urist", "params": ["Urist", "Doren"]}]
        m.value = lambda measure, s, memory: self.have[measure.split(":")[1]]
        m.flags = lambda s, memory: self.flags
        m.slice_ = lambda s, memory, cfg: {"people": {"citizens": 60, "idle": 6}, "materials": {"wood": 90, "boulders": 300}, "news": ["The spinning lizard was seen"]}
        m.push = self.push
        sys.modules["ruler_catalog"] = m
        L.reset()
        return self

    def menu(self, s, memory, cfg, now):
        self.calls += 1
        return [{"id": f"hall:{k}", "kind": k, "title": f"A {k}", "measure": f"n:{k}", "now_value": self.have[k],
                 "cost": {"labour": LABOUR.get(k, 5), "stone": 50, "wood": 5, "days": 60}, "levers": [f"build:{k}"],
                 "blockers": ["no stone"] if k in self.blocked else [], "target": self.have[k] + 2, "deadline_days": 90,
                 "stop_if": ["food_low", "danger_long"], "repeat": True, "past": {}, "why_now": f"no {k} yet",
                 "params": {"size": ["small", "large"]}} for k in KINDS]

    def push(self, lease, s, ctx, proposals, notes):
        if lease and self.now // DAY % 20 == 0:
            proposals.append(Proposal("ruler", {"type": "start_project", "kind": lease["kind"], "ruler": True}, "its lease", 90))
        else:
            for d in ctx.memory.ext["ruler"]["decrees"]:
                if d["seen"] is None and d.get("did") is None and d.get("gone") is None:
                    proposals.append(Proposal("ruler", {"type": "give_room", "decree": d["id"]}, "a decree", 90))

    def state(self):
        y, t = divmod(self.now, YEAR)
        more = {"projects": {"ruler_rooms": list(self.rooms)}} if self.shows else {}
        return {**more, "date": {"year": y, "tick": t, "day": t // DAY % 28 + 1, "month": "Slate",
                         "season": ("spring", "summer", "autumn", "winter")[t // (84 * DAY)]},
                "fort": {"name": "Test", "world": "W", "fort_run": self.memory.fort_run}, "dwarves": {"total": 60},
                "others_on_map": {"threats": [], "threats_that_can_reach_dwarves": 3 if self.siege else 0},
                "military": {}, "civ_alert": False, "hazards": {}, "tantrums": {}, "gates": [], "world": {}, "threats": {"were": []}, "settings": {"mode": "autopilot"}, "_errors": {}}

    def day(self, days=1):
        """One cycle: note_cycle, journal, the plan's stage, the game's answers."""
        from ruler_clock import Held
        s, m = self.state(), self.memory
        held = Held().__enter__()
        notes = features.note_cycle(s, m, self.cfg, self.now)
        lines = features.journal(s, m, self.cfg)
        ps = []
        for _stage, fn in features.FEATURES["ruler"]["_run"]:        # (the other features' rules need a whole report)
            fn(s, SimpleNamespace(memory=m, cfg=self.cfg, now=self.now), ps, notes)
        held.__exit__()
        self.slowest = max(self.slowest, held.s)
        for p in ps:
            ok = p.action.get("kind") not in self.broken
            features.record(p.action, {"ok": ok}, m, self.now, self.cfg)
            if ok and p.action["type"] == "start_project":
                self.have[p.action["kind"]] += 1
            if ok and p.action["type"] == "give_room" and "decree" in p.action:
                d = next(d for d in self.book["decrees"] if d["id"] == p.action["decree"])
                who = d["id"].partition(":")[2]
                self.rooms.append({"unit_id": who, "kind": d["what"], "owner": who})
        self.log += [(self.now, x) for x in lines if x["kind"] == "ruler"]
        size = len(json.dumps(m.ext.get("ruler", {}), ensure_ascii=False, separators=(",", ":")).encode())
        assert size < 4000, size
        assert not [n for n in notes if "failed" in n], notes
        self.now += days * DAY
        return notes, ps

    def run(self, days):
        for _ in range(days):
            self.day()
        return self

    def what(self, *kinds):
        return [x for _, x in self.log if x["what"] in kinds]

    @property
    def book(self):
        return self.memory.ext["ruler"]


CHARTER = {"ambition": ["outlast the mountain"], "obsession": "bells", "taboo": "no wood furniture", "danger": "holds",
           "grammar": {"shape": "round", "stone": "dark", "motif": "star"}, "voice": "dry", "stance": "build",
           "plan": ["library", "jail", "temple"]}


class Model:
    """ruler_call's own three functions. `reply(kind, message)` gives the text, or None to hang."""

    def __init__(self, reply):
        self.reply, self.asked, self.models, self.killed, self.open = reply, [], [], [], {}

    def start(self, kind, front, message, model, cfg, command=None):
        self.asked.append((kind, message))
        self.models.append((kind, model))
        t = str(len(self.asked))
        self.open[t] = self.reply(kind, message)
        return t

    def poll(self, t):
        if t in self.killed:
            return {"text": "", "used": 0, "error": "killed", "limit": False}
        r = self.open[t]
        return r if r is None or isinstance(r, dict) else {"text": r, "used": 3500, "error": None, "limit": False}

    def kill(self, t):
        self.killed.append(t)

    def orphans(self, d):
        pass


def settle(seconds=10):
    """The threads beside the cycle have ended (the tests' forts live faster than any lock)."""
    import time
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        job = L.LIVE["job"]
        if (job is None or job.result is not None) and not (L.LIVE["lit"] is None and L.LIVE["spot_at"] is not None):
            return
        time.sleep(0.005)
    raise AssertionError("still at work")


def live(world, model, folder, **cfg):
    """The world with a model in it, on a purse of its own."""
    import tokens
    tokens.DAY_FILE = Path(folder) / "tokens-today.json"
    ruler_ask.CALL, ruler_ask.POLL_S, L.CALLS = model, 0.005, True
    world.cfg.update(ruler_mode="live", ruler_dir=str(folder), **cfg)
    return world


def unlive():
    import ruler_call
    import tokens
    tokens.DAY_FILE = None
    ruler_ask.CALL, ruler_ask.COMMAND, ruler_ask.POLL_S, L.CALLS = ruler_call, None, 0.25, None
    L.reset()
    sys.modules.pop("ruler_catalog", None)
