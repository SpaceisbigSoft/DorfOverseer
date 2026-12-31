from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

from unittest.mock import patch  # noqa: E402

import features  # noqa: E402
import planner_inner_core as P  # noqa: E402
import planner_siege_lane as L  # noqa: E402
from planner_core import PLANNER_CONFIG, TICKS_PER_DAY, Memory, Proposal  # noqa: E402

ON = {"on": True, "alarm": True}
OFF = {"on": False, "alarm": False}
START = 1_000_000
LOOK = {"type": "inner_core", "op": "look"}


class Ctx:
    def __init__(self, memory=None, citizens=60, now=START, traits=None, **cfg):
        self.cfg = {**PLANNER_CONFIG, **P.CONFIG, **cfg}
        self.memory = Memory() if memory is None else memory
        self.traits = {} if traits is None else traits
        self.rules, self.citizens, self.now = {}, citizens, now


def reading(tick=START, alarm=None, **core):
    return {
        "tick": tick, "alarm": alarm,
        "core": {"inner": 1, "holds": 60, "days": 42, "missing": [], "unknown": [], "elevs": [100, 101], **core},
    }


def report(**kw):
    return {"switches": dict(ON), "looking": False, "look": reading(), "store": {}, **kw}


def fort(**kw):
    return {
        "date": {"year": 250, "tick": 1000}, "dwarves": {"total": 60, "in_squads": 10}, "civ_alert": False,
        "others_on_map": {"threats": [], "threats_that_can_reach_dwarves": 0}, "settings": {},
        "stocks": {"drink": 900, "prepared_meals": 900}, "inner_core": report(), **kw,
    }


def ask(rule, s, ctx=None):
    proposals, notes = [], []
    rule(s, Ctx() if ctx is None else ctx, proposals, notes)
    return proposals, notes


def actions(proposals):
    return [p.action for p in proposals]


def lane_quiet(value=True):
    return patch.object(L, "lane_quiet", return_value=value)


def gate(gate_id):
    return {"type": "inner_core", "op": "lever", "id": gate_id}


@test("the switch rule sets both switches and the off hook clears either live switch")
def _():
    s = fort()
    assert ask(P.switch_rule, s) == ([], [])
    for ctx, want in (
        (Ctx(alarm_test_on=False), {"on": True, "alarm": False}),
        (Ctx(inner_core_on=False), {"on": False, "alarm": True}),
        (Ctx(inner_core_on=False, alarm_test_on=False), OFF),
    ):
        assert ask(P.switch_rule, s, ctx) == ([
            Proposal("inner_core_switch", {"type": "inner_core_switch", "switches": want},
                     "the switches of the emergency core as the settings have them", 6),
        ], [])
    for switches in (ON, {"on": True}, {"alarm": True}):
        s["inner_core"]["switches"] = switches
        assert ask(P.off, s) == ([
            Proposal("inner_core_switch", {"type": "inner_core_switch", "switches": OFF},
                     "switch off the emergency core and its alarm", 1),
        ], [])
    for switches in (OFF, {"on": 1}, []):
        s["inner_core"]["switches"] = switches
        assert ask(P.off, s) == ([], [])


@test("live switches off stop work and a disabled core leaves placement alone")
def _():
    ctx = Ctx(inner_core_on=False, alarm_test_on=False)
    elevs = [101, 100]
    book = {"wish": {"kinds": ["bedrooms"], "elevs": [100], "weight": 1}}
    ctx.memory.ext["inner_core"] = book
    assert P.prefer(ctx.memory, "bedrooms", elevs, ctx.cfg) is elevs
    s = fort(inner_core=report(switches=OFF, looking=True))
    with lane_quiet() as quiet:
        for hook in (P.rule, P.switch_rule, P.off):
            assert ask(hook, s, ctx) == ([], [])
        quiet.assert_not_called()
    assert "wish" not in book
    assert P.prefer(ctx.memory, "bedrooms", elevs, Ctx().cfg) is elevs


@test("work starts at twenty dwarves")
def _():
    s = fort(inner_core=report(look=None))
    with lane_quiet() as quiet:
        assert ask(P.rule, s, Ctx(citizens=19)) == ([], [])
        quiet.assert_not_called()
        assert actions(ask(P.rule, s, Ctx(citizens=20))[0]) == [LOOK]


@test("the placement wish survives unrest and requires an inner bridge")
def _():
    ctx = Ctx(inner_core_levels_max=2)
    look = reading(
        holds=59, missing={10: "hospital", 2: "prayer", 1: "seats", 4: "drink", 5: "water"},
        elevs={10: 110, 2: 102, 1: 101},
    )
    s = fort(inner_core=report(looking=True, look=look))
    with lane_quiet(False):
        assert ask(P.rule, s, ctx) == ([], [])
        book = ctx.memory.ext["inner_core"]
        assert book["wish"] == {
            "kinds": ["bedrooms", "dining", "hospital", "storage", "suites", "temple", "well"],
            "elevs": [101, 102],
            "weight": 0.5,
        }
        look["core"].update(missing=[], holds=60)
        assert ask(P.rule, s, ctx) == ([], [])
        assert "wish" not in book
        look["core"]["holds"] = 59
        assert ask(P.rule, s, ctx) == ([], [])
        assert book["wish"]["kinds"] == ["bedrooms", "suites"]
        look["core"]["inner"] = 0
        assert ask(P.rule, s, ctx) == ([], [])
        assert "wish" not in book


@test("a missing, in-progress, old, or future look takes precedence over store and lever work")
def _():
    alarm = {"bad": [{"what": "gate", "id": 8}]}
    sec = report()
    s = fort(inner_core=sec)
    with lane_quiet(), patch.object(P, "young_fort", return_value=False) as young, patch.object(L, "_links_short") as links:
        for looking, look in (
            (False, None),
            (True, reading(days=9, alarm=alarm)),
            (False, reading(START - 28 * TICKS_PER_DAY, days=9, alarm=alarm)),
            (False, reading(START + 1, days=9, alarm=alarm)),
        ):
            sec.update(looking=looking, look=look)
            assert ask(P.rule, s) == ([Proposal("inner_core", LOOK, "look behind the last bridge", 5)], [])
        young.assert_not_called()
        links.assert_not_called()
        sec["look"] = reading(START - 28 * TICKS_PER_DAY + 1)
        assert ask(P.rule, s) == ([], [])


@test("twenty requests at one look tick lead to daily retries until a new tick")
def _():
    ctx = Ctx()
    sec = report(looking=True)
    s = fort(inner_core=sec)
    with lane_quiet():
        for _ in range(20):
            assert actions(ask(P.rule, s, ctx)[0]) == [LOOK]
        ctx.now += TICKS_PER_DAY - 1
        assert ask(P.rule, s, ctx) == ([], [])
        ctx.now += 1
        for _ in range(20):                                  # (a look takes several calls: the day's go is a whole one)
            assert actions(ask(P.rule, s, ctx)[0]) == [LOOK]
        assert ask(P.rule, s, ctx) == ([], [])
        sec["look"]["tick"] += 1
        assert actions(ask(P.rule, s, ctx)[0]) == [LOOK]
        assert actions(ask(P.rule, s, ctx)[0]) == [LOOK]


@test("a fort of seven waits and a fort of two hundred stores only what available supplies can support")
def _():
    look = reading(days=0)
    with lane_quiet(), patch.object(P, "young_fort", return_value=False):
        for citizens, expected in ((7, []), (200, [{"type": "inner_core", "op": "store", "drink": 400, "meals": 200}])):
            s = fort(dwarves={"total": citizens}, inner_core=report(look=look))
            assert actions(ask(P.rule, s, Ctx(citizens=citizens))[0]) == expected
        s["stocks"] = {"drink": 799, "prepared_meals": 399}
        ctx = Ctx(citizens=200)
        for _ in range(3):
            assert ask(P.rule, s, ctx) == ([], [])
            ctx.now += TICKS_PER_DAY


@test("the store uses separate on and off thresholds and holds each change for seven days")
def _():
    ctx = Ctx()
    look = reading(days=21)
    s = fort(inner_core=report(look=look))
    core = look["core"]
    with lane_quiet(), patch.object(P, "young_fort", return_value=False):
        assert ask(P.rule, s, ctx) == ([], [])
        core["days"] = 20
        assert actions(ask(P.rule, s, ctx)[0]) == [{"type": "inner_core", "op": "store", "drink": 120, "meals": 60}]
        book = ctx.memory.ext["inner_core"]
        assert book["store"] == {"on": True, "since": START}
        core["days"] = 42
        ctx.now = START + 7 * TICKS_PER_DAY - 1
        ask(P.rule, s, ctx)
        assert book["store"] == {"on": True, "since": START}
        core["days"] = 41
        ctx.now += 1
        ask(P.rule, s, ctx)
        assert book["store"] == {"on": True, "since": START}
        core["days"] = 42
        assert ask(P.rule, s, ctx) == ([], [])
        assert book["store"] == {"on": False, "since": ctx.now}
        core["days"] = 20
        ctx.now += 7 * TICKS_PER_DAY - 1
        assert ask(P.rule, s, ctx) == ([], [])
        ctx.now += 1
        assert actions(ask(P.rule, s, ctx)[0])[0]["op"] == "store"
        assert book["store"] == {"on": True, "since": ctx.now}


@test("a full store that is still linked is asked once a day with nothing wanted, so that its links end")
def _():
    ctx = Ctx()
    sec = report(look=reading(days=200))
    s = fort(inner_core=sec)
    end = {"type": "inner_core", "op": "store", "drink": 0, "meals": 0}
    with lane_quiet(), patch.object(P, "young_fort", return_value=False):
        assert ask(P.rule, s, ctx) == ([], [])
        sec["store"]["linked"] = True
        assert actions(ask(P.rule, s, ctx)[0]) == [end]
        assert ask(P.rule, s, ctx) == ([], [])


@test("with a pile still to come the next look is due after four days, not twenty-eight")
def _():
    ctx = Ctx()
    sec = report(look=reading(START - 4 * TICKS_PER_DAY, days=0), store={"drink": {"stands": True}, "meals": {"stands": False}})
    s = fort(inner_core=sec)
    ctx.memory.ext["inner_core"] = {"store": {"on": True, "since": START - 1}}
    with lane_quiet(), patch.object(P, "young_fort", return_value=False):
        assert actions(ask(P.rule, s, ctx)[0]) == [LOOK]
        sec["store"]["meals"]["stands"] = True
        assert LOOK not in actions(ask(P.rule, s, ctx)[0])


@test("low care wants no store and high care raises the target")
def _():
    low = {"caution": -100, "fortification": -20}
    high = {"caution": 150, "fortification": 50}
    s = fort(inner_core=report(look=reading(days=9)))
    assert P.care(low) == -0.6
    assert P.care(high) == 0.75
    assert P.care({"caution": False, "fortification": float("nan")}) == 0.0
    assert P.want_days(low, P.CONFIG) == 0
    assert P.want_days({}, P.CONFIG) == 42
    assert P.want_days(high, P.CONFIG) == 74
    with lane_quiet(), patch.object(P, "young_fort", return_value=False):
        assert ask(P.rule, s, Ctx(traits=low)) == ([], [])
        proposals, notes = ask(P.rule, s, Ctx(traits=high))
        assert notes == []
        assert proposals == [Proposal(
            "inner_core", {"type": "inner_core", "op": "store", "drink": 212, "meals": 106},
            "an emergency store behind the last bridge: food and drink there for 9 of 74 days", 5,
        )]


@test("the store spares scarce stock, waits for a mature fort, and asks once a day")
def _():
    ctx = Ctx()
    s = fort(inner_core=report(look=reading(days=9)), stocks={"drink": 239, "prepared_meals": 119})
    with lane_quiet(), patch.object(P, "young_fort", return_value=False) as young:
        assert ask(P.rule, s, ctx) == ([], [])
        s["stocks"]["prepared_meals"] = 120
        young.return_value = True
        assert ask(P.rule, s, ctx) == ([], [])
        young.return_value = False
        assert actions(ask(P.rule, s, ctx)[0]) == [{"type": "inner_core", "op": "store", "drink": 0, "meals": 60}]
        s["stocks"].update(drink=240, prepared_meals=119)
        ctx.now += TICKS_PER_DAY - 1
        assert ask(P.rule, s, ctx) == ([], [])
        ctx.now += 1
        assert actions(ask(P.rule, s, ctx)[0]) == [{"type": "inner_core", "op": "store", "drink": 120, "meals": 0}]


@test("a refused store is reported and waits twenty-eight days between requests")
def _():
    ctx = Ctx(inner_core_look_days=90)
    sec = report(look=reading(days=9))
    s = fort(inner_core=sec)
    with lane_quiet(), patch.object(P, "young_fort", return_value=False):
        assert actions(ask(P.rule, s, ctx)[0])[0]["op"] == "store"
        sec["store"]["no"] = "no room"
        ctx.now += TICKS_PER_DAY
        assert ask(P.rule, s, ctx) == ([], ["no place for the emergency store: no room"])
        ctx.now = START + 28 * TICKS_PER_DAY - 1
        assert ask(P.rule, s, ctx) == ([], [])
        ctx.now += 1
        assert actions(ask(P.rule, s, ctx)[0])[0]["op"] == "store"
        assert ask(P.rule, s, ctx) == ([], [])


@test("the store takes precedence and the alarm asks for the first gate only once a day")
def _():
    bad = {10: {"what": "gate", "id": 10}, 2: {"what": "gate", "id": 2}, 1: {"what": "inner", "id": 1}}
    sec = report(look=reading(days=9, alarm={"bad": bad}))
    s = fort(inner_core=sec)
    ctx = Ctx()
    with lane_quiet(), patch.object(P, "young_fort", return_value=False), patch.object(L, "_links_short") as short:
        assert actions(ask(P.rule, s, ctx)[0]) == [{"type": "inner_core", "op": "store", "drink": 120, "meals": 60}]
        short.assert_not_called()
        assert ask(P.rule, s, ctx) == ([], [])
        short.return_value = False
        proposals, notes = ask(P.rule, s, ctx)
        assert proposals == [Proposal("inner_core", gate(2), "give a gate on the alarm line a lever", 5)]
        assert notes == []
        del bad[2]
        assert ask(P.rule, s, ctx) == ([], [])
        sec["switches"] = {"on": False, "alarm": True}
        ctx.now += TICKS_PER_DAY
        assert ask(P.rule, s, Ctx(now=ctx.now, alarm_test_on=False)) == ([], [])
        short.return_value = True
        assert ask(P.rule, s, ctx) == ([], [])
        short.return_value = False
        assert actions(ask(P.rule, s, ctx)[0]) == [gate(10)]
        sec["switches"] = {"on": True, "alarm": False}
        assert ask(P.rule, s, Ctx(inner_core_on=False)) == ([], [])


@test("placement only promotes inside levels from the weighted prefix and keeps every level")
def _():
    ctx = Ctx()
    elevs = [101, 102, 103, 104, 105, 106, 104]
    wish = {"kinds": ["temple"], "elevs": [102, 104, 106], "weight": 0.5}
    ctx.memory.ext["inner_core"] = {"wish": wish}
    assert P.prefer(ctx.memory, "temple", elevs, ctx.cfg) == [102, 104, 101, 103, 105, 106, 104]
    assert elevs == [101, 102, 103, 104, 105, 106, 104]
    assert P.prefer(ctx.memory, "dining", elevs, ctx.cfg) is elevs
    for weight in (0, "half", float("inf")):
        wish["weight"] = weight
        assert P.prefer(ctx.memory, "temple", elevs, ctx.cfg) is elevs


@test("notes tell once a season or when a new alarm result turns bad")
def _():
    ctx = Ctx()
    alarm = {"ok": True, "line": "the alarm line is sound", "n_left": 0, "n_bad": 0}
    look = reading(alarm=alarm, holds=31, days=20, missing={2: "water", 1: "field"})
    s = fort(inner_core=report(look=look))
    summary = "behind the last bridge: beds for 31, food and drink for 20 days; missing: a field, safe water"
    assert P.note(s, ctx.memory, ctx.cfg) == ["the alarm line is sound", summary]
    assert P.note(s, ctx.memory, ctx.cfg) == []
    look["tick"] += 84 * TICKS_PER_DAY - 1
    assert P.note(s, ctx.memory, ctx.cfg) == []
    look["tick"] += 1
    assert P.note(s, ctx.memory, ctx.cfg) == ["the alarm line is sound", summary]
    look["tick"] += 1
    look["core"].update(missing=["field"], unknown=["water"], flood=True)
    alarm.update(ok=False, line="a gate failed the alarm test", n_left=2, n_bad=1)
    summary = (
        "behind the last bridge: beds for 31, food and drink for 20 days; missing: a field"
        "; water not judged; the well there could flood it"
    )
    assert P.note(s, ctx.memory, ctx.cfg) == ["a gate failed the alarm test", summary]
    assert P.note(s, ctx.memory, ctx.cfg) == []
    assert ctx.memory.ext["inner_core"]["told"] == look["tick"]
    assert P.journal(s, ctx.memory) == [
        {"kind": "defence", "text": summary},
        {"kind": "defence", "text": "alarm test: 2 left, 1 bad"},
    ]
    s["inner_core"]["look"] = None
    assert P.journal(s, ctx.memory) == []


@test("unread and malformed reports are safe")
def _():
    ctx = Ctx()
    cases = [fort(inner_core=value) for value in (None, [], 17, {"error": None, "switches": ON})]
    cases += [fort(_errors=errors) for errors in (["inner_core"], {"inner_core": "unread"})]
    s = fort()
    del s["inner_core"]
    cases.append(s)
    for s in cases:
        assert P.section(s) == {}
        for hook in (P.rule, P.switch_rule, P.off):
            assert ask(hook, s, ctx) == ([], [])
        assert P.note(s, ctx.memory, ctx.cfg) == []
        assert P.journal(s, ctx.memory) == []
    assert "inner_core" not in ctx.memory.ext

    ctx.memory.ext["inner_core"] = []
    alarm = {"ok": [], "line": {}, "bad": [False, {"what": [], "id": 8}, {"what": "gate", "id": []}]}
    look = reading(alarm=alarm, holds=[], days=float("inf"), missing=[[], {}], unknown={}, elevs={"junk": []})
    s = fort(inner_core=report(look=look, store={"no": []}))
    with lane_quiet():
        assert ask(P.rule, s, ctx) == ([], [])
    assert P.note(s, ctx.memory, ctx.cfg) == ["behind the last bridge: beds for ?, food and drink for ? days"]
    assert P.journal(s, ctx.memory)[-1] == {"kind": "defence", "text": "alarm test: ? left, ? bad"}


@test("the feature loader registers the core rules and hooks")
def _():
    loaded = features.load()
    if isinstance(loaded, dict):
        feature = loaded.get("inner_core")
    elif loaded is None:
        feature = getattr(getattr(features, "f_inner_core", None), "FEATURE", None)
    else:
        feature = next((entry for entry in loaded if entry["name"] == "inner_core"), None)
    assert feature is not None
    assert feature["name"] == "inner_core"
    assert feature["rules"] == [("works", P.switch_rule), ("works", P.rule)]
    assert feature["sections"] == {"inner_core": {}}
    assert feature["off"] is P.off and feature["note_cycle"] is P.note and feature["journal"] is P.journal


if __name__ == "__main__":
    sys.exit(finish())
