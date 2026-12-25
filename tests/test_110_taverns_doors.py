"""(0.110) Who may come into the taverns: one owner of the doors, by the Rules line (brain/planner_taverns.py).

    python tests/test_110_taverns_doors.py

The reports are the night's own (tests/fixtures/f110/states: War-holds of 100 citizens with two or three taverns); a small
stand-in for the game takes the actions and gives the flags back, so what is asserted is what the next report says.
"""
from __future__ import annotations

import copy
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

import effects  # noqa: E402
import planner_taverns as T  # noqa: E402
from digest import normalize  # noqa: E402
from planner import Memory, PLANNER_CONFIG as CFG, TICKS_PER_DAY as DAY, TICKS_PER_YEAR, abs_tick, note_cycle, plan, record  # noqa: E402

STATES = ROOT / "tests" / "fixtures" / "f110" / "states"
RAW = {}
OPEN, RES = ["VISITORS_ALLOWED", "NON_CITIZENS_ALLOWED"], ["NON_CITIZENS_ALLOWED"]
DOORS = ("INN_TAVERN", "TEMPLE", "LIBRARY", "GUILDHALL")


def raw(name="a-y256-autumn"):
    if name not in RAW:
        RAW[name] = json.loads(gzip.open(STATES / f"{name}.json.gz").read())
    return copy.deepcopy(RAW[name])


class Fort:
    """A fort of the night whose doors answer: day by day, the rules' own proposals on them carried out."""

    def __init__(self, line="private", name="a-y256-autumn", outsiders=None, flags=(), public=(), calm=True):
        self.s, self.m, self.did = raw(name), Memory(), []
        self.s["settings"]["taverns"] = line
        if outsiders is not None:
            self.s["settings"]["traits"]["outsiders"] = outsiders
        for e in self.s["locations"]["list"]:
            if e["type"] in DOORS:
                e["flags"] = list(flags)
        for i in public:
            self.s["locations"]["list"].append(dict(next(e for e in self.s["locations"]["list"] if e["type"] == "INN_TAVERN"),
                                                    id=i, flags=list(OPEN), zones=[9000 + i]))
        self.s["taverns"] = {"how": line, "public": list(public), "levels": [
            {"project": 900 + i, "id": i, "phase": "done", "drink": "drink"} for i in public]}
        if calm:                                        # nobody about, no artifact asked for, no alarm
            self.s["civ_alert"] = False
            self.s["others_on_map"] = {"threats": [], "threats_that_can_reach_dwarves": 0}
            self.s["threats"]["were"] = {}
            self.s["artifacts"]["counts"]["at_risk"] = self.s["artifacts"]["counts"]["claimed"] = 0
            for r in self.s["artifacts"]["artifacts"]:
                r.pop("claimed_by", None)
                r.pop("sought", None)

    def now(self):
        return abs_tick(self.s)

    def pass_days(self, n):
        t = self.now() + int(n * DAY)
        self.s["date"].update(year=t // TICKS_PER_YEAR, tick=t % TICKS_PER_YEAR)
        self.s["locations"]["built"] = t

    def cycle(self, cfg=CFG, days=1.0, stale=False):
        built = self.s["locations"].get("built")
        self.pass_days(days)
        if stale:
            self.s["locations"]["built"] = built
        s = normalize(copy.deepcopy(self.s))
        note_cycle(s, self.m)
        out, notes = plan(s, self.m, cfg)[:2]
        done = []
        for p in out:
            a = p.action
            if a.get("type") != "location_access":
                continue
            changed = []
            for e in self.s["locations"]["list"]:
                if e["id"] in a["ids"]:
                    v = "VISITORS_ALLOWED" in e["flags"]
                    n = "NON_CITIZENS_ALLOWED" in e["flags"]
                    want = (a["visitors"], a.get("non_citizens", n))
                    if (v, n) != want:
                        changed.append((e["id"], [v, n]))
                        e["flags"] = [k for k, on in zip(OPEN, want) if on]
            r = {"ok": bool(changed), "changed": [c[0] for c in changed], "was": {str(c[0]): c[1] for c in changed}}
            done.append((p, r))
        record(done, s, self.m)
        self.did = [p.action for p, _r in done]
        return notes

    def run(self, n, cfg=CFG):
        for _i in range(n):
            self.cycle(cfg)
        return self

    def doors(self, kind=None):
        return {e["id"]: T.stand_of(e) for e in self.s["locations"]["list"] if e["type"] in ((kind,) if kind else DOORS)}

    def flags(self, i, f):
        next(e for e in self.s["locations"]["list"] if e["id"] == i)["flags"] = list(f)


@test("private (the default): every door of the fort for the citizens, as before; without the package the very same actions")
def _():
    for fl in (OPEN, RES, []):
        a, b = Fort(flags=fl).run(4), Fort(flags=fl).run(4, {**CFG, "taverns_on": False, "homes_open_fort_on": False})
        assert set(a.doors().values()) == {"citizens"} and a.doors() == b.doors()
        assert a.m.locations_closed == b.m.locations_closed, (a.m.locations_closed, b.m.locations_closed)
    x = Fort(flags=OPEN)
    x.s["settings"].pop("taverns")                      # an older bridge
    assert set(x.run(3).doors().values()) == {"citizens"}


@test("open: taverns, temples and the library let everybody in, a guildhall the residents, and it stays so day after day")
def _():
    f = Fort("open", outsiders=60, flags=[])            # every door shut by the old order: opened again
    f.s["locations"]["list"].append({"id": 70, "type": "GUILDHALL", "flags": [], "zones": [1], "have": {}, "want": {}, "jobs": {}})
    f.run(3)
    d = f.doors()
    assert d.pop(70) == "residents" and set(d.values()) == {"everybody"}, d
    for _i in range(20):
        f.cycle()
        assert f.did == [], f.did
    assert f.doors()[70] == "residents"
    # a fort that keeps to itself isn't opened by it, nor one with the switch off
    assert set(Fort("open", outsiders=-80, flags=OPEN).run(4).doors().values()) == {"citizens"}
    assert set(Fort("open", outsiders=60, flags=OPEN).run(4, {**CFG, "homes_open_fort_on": False}).doors().values()) == {"citizens"}


@test("open: claimed artifacts (four of fort A's) and a stranger's meeting shut nothing for good; private they are no question")
def _():
    f = Fort("open", outsiders=60, flags=OPEN)
    f.s["artifacts"] = raw()["artifacts"]
    f.s["meetings"]["requests_strangers"] = 2
    f.run(6)
    assert set(f.doors().values()) == {"everybody"}, f.doors()


@test("one public: the old taverns stay private though the fort keeps to itself (Outsiders -80), the new one is open; every "
      "older cause for shutting \"all locations\" passes it by")
def _():
    f = Fort("public", flags=[], public=(40,))
    f.run(3)
    old = {k: v for k, v in f.doors().items() if k != 40}
    assert f.doors()[40] == "everybody" and set(old.values()) == {"citizens"} and len(f.doors("INN_TAVERN")) == 4
    f.s["artifacts"] = raw()["artifacts"]               # claimed ones, a stranger, the mayor swamped
    f.s["meetings"].update(requests=6, requests_visitors=6, requests_strangers=1)
    f.s["needs"].setdefault("stress_causes", {})["causes"] = [{"thought": "UnableComplain", "citizens": 9}]
    for o in (-150, -80, 0, 100):
        f.s["settings"]["traits"]["outsiders"] = o
        f.run(3)
        assert f.doors()[40] == "everybody" and {v for k, v in f.doors().items() if k != 40} == {"citizens"}, (o, f.doors())
    # its place in memory: a cycle whose section failed doesn't shut it, nor one without the settings
    f.s["taverns"] = {"error": "x"}
    f.run(2)
    assert f.doors()[40] == "everybody"
    keep = f.s.pop("settings")
    f.run(2)
    assert f.doors()[40] == "everybody"
    f.s["settings"] = keep


@test("a danger, a known were, a thief, a killer: shut to visitors with residents still welcome, once, and open again after its days")
def _():
    f = Fort("public", flags=[], public=(40,)).run(2)
    foe = {"id": 5, "name": "a goblin", "can_reach_dwarves": True, "invader": True, "distance_to_nearest_dwarf": 9}
    f.s["others_on_map"] = {"threats": [foe], "threats_that_can_reach_dwarves": 1}
    notes = f.cycle()
    assert f.doors()[40] == "residents" and any("a danger is about" in n and "tavern" in n for n in notes), notes
    f.s["others_on_map"] = {"threats": [], "threats_that_can_reach_dwarves": 0}
    f.run(5)
    assert f.doors()[40] == "residents", "opened while the danger was a week old"
    f.run(3)
    assert f.doors()[40] == "everybody"
    f.s["threats"]["were"] = {"outsiders": [{"id": 9, "name": "Thob", "visitor": True}]}
    f.cycle()
    assert f.doors()[40] == "residents"
    f.s["threats"]["were"] = {"outsiders": [{"id": 9, "name": "Mosus", "trader": True}]}     # the caravan's own: no guest
    f.run(9)
    assert f.doors()[40] == "everybody"
    f.m.heists.append([f.now(), "Itvid"])
    f.cycle()
    assert f.doors()[40] == "residents"
    f.run(160)
    assert f.doors()[40] == "residents"
    f.run(10)
    assert f.doors()[40] == "everybody" and {v for k, v in f.doors().items() if k != 40} == {"citizens"}


@test("open fort: a thief shuts taverns and temples for four weeks, not the library; a killing shuts the library too; the mayor "
      "swamped shuts them eight weeks, then once more only for new complaints")
def _():
    f = Fort("open", outsiders=60, flags=OPEN).run(1)
    lib = next(iter(f.doors("LIBRARY")))
    f.m.heists.append([f.now(), "Itvid"])
    f.cycle()
    assert f.doors()[lib] == "everybody" and {v for k, v in f.doors().items() if k != lib} == {"residents"}
    f.run(29)
    assert set(f.doors().values()) == {"everybody"}
    f.m.visitor_kills.append([f.now(), "Len"])
    f.cycle()
    assert set(f.doors().values()) == {"residents"}
    f.run(30)
    assert set(f.doors().values()) == {"everybody"}
    f.s["meetings"].update(requests=6, requests_visitors=6, activities=[])
    f.s["needs"]["stress_causes"] = {"days": 28, "causes": [{"thought": "UnableComplain", "citizens": 9}]}
    f.cycle()
    assert f.doors()[lib] == "everybody" and "residents" in f.doors().values() and f.m.visitor_shut.get("until"), f.m.visitor_shut
    f.s["meetings"].update(requests=0, requests_visitors=0)
    f.run(58)
    assert set(f.doors().values()) == {"everybody"} and "until" not in f.m.visitor_shut, f.m.visitor_shut


@test("a door you changed is yours until the line is changed; an old report (the cached section) is no change of yours")
def _():
    f = Fort("public", flags=[], public=(40,)).run(3)
    f.flags(40, [])                                     # you shut it on its own screen
    notes = f.run(1).cycle()
    assert f.doors()[40] == "citizens" and f.did == [] and any("you changed who may enter the tavern" in n for n in notes), notes
    f.run(10)
    assert f.doors()[40] == "citizens"
    f.s["settings"]["taverns"] = "private"
    f.run(2)
    f.s["settings"]["taverns"] = "public"
    f.run(2)
    assert f.doors()[40] == "everybody"
    g = Fort("public", flags=[], public=(40,)).run(2)
    g.m.heists.append([g.now(), "Itvid"])
    g.cycle()
    assert g.doors()[40] == "residents"
    g.flags(40, OPEN)                                   # the report still shows it as it was before the shut
    g.cycle(days=0.2, stale=True)
    assert g.did == [] and "40" not in g.m.ext["taverns"]["yours"]


@test("the line turned back: private shuts the visitors' tavern as every other door; no location is left to nobody")
def _():
    for line in ("public", "open"):
        f = Fort(line, outsiders=60, flags=RES, public=(40,)).run(4)
        assert f.doors()[40] == "everybody"
        f.m.heists.append([f.now(), "Itvid"])           # turned back while it is shut for a while: not read as yours
        f.run(2)
        f.s["settings"]["taverns"] = "private"
        f.run(4)
        assert set(f.doors().values()) == {"citizens"}, (line, f.doors(), f.m.locations_yours)
        f.s["settings"]["taverns"] = line
        f.run(40)
        f.m.heists.clear()
        f.run(4)
        assert f.doors()[40] == "everybody", (line, f.doors())


@test("the ledger's checks: the doors read as set, the private ones open to visitors counted")
def _():
    p = next(x for x in effects.load() if "taverns_on" in x["switches"])
    assert not [k for k in effects.BROKEN if "taverns" in k], effects.BROKEN
    f = Fort("public", flags=[], public=(40,))
    a = {"type": "location_access", "ids": [40], "visitors": True, "non_citizens": True, "door": "everybody"}
    e = next(x for x in p["effects"] if x["action"] == "location_access")
    assert e["when"](a, {}) and not e["when"]({"type": "location_access"}, {})
    assert e["check"](f.s, f.s, a, {}) is True and e["check"](f.s, f.s, dict(a, door="residents"), {}) is False
    assert e["check"](f.s, {}, a, {}) is None
    m = {x["name"]: x["read"] for x in p["measures"]}
    assert m["private rooms standing open to visitors"](f.s) == 1, "(0.112) the hospital, as the game made it"
    next(e for e in f.s["locations"]["list"] if e["type"] == "HOSPITAL")["flags"] = list(RES)
    assert m["taverns open to visitors"](f.s) == 1 and m["private rooms standing open to visitors"](f.s) == 0
    f.flags(1, OPEN)
    assert m["private rooms standing open to visitors"](f.s) == 1 and m["taverns open to visitors"]({}) is None


if __name__ == "__main__":
    finish()
