"""(0.109) A calm fort's slots for the steps that waited longest (brain/planner_calm_slots.py), and
waits that count in a slow game (planner_upkeep._note_gap).

Evidence: the 124 season reports of 5 Dec replayed 60 game days each; 11,019 game days of perf.jsonl.

    python tests/test_109_calmslots.py
"""

from __future__ import annotations

import copy
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import planner  # noqa: E402
import planner_calm_slots as CS  # noqa: E402
import planner_slot_order as SO  # noqa: E402
import planner_upkeep as U  # noqa: E402
from planner import PLANNER_CONFIG, Memory, select  # noqa: E402
from planner_core import LIMIT_EXEMPT, Proposal, TICKS_PER_DAY, TICKS_PER_YEAR  # noqa: E402

BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
CFG = dict(PLANNER_CONFIG, **U.DEFAULTS, years_slots=False)
OFF = dict(CFG, upkeep_calm_on=False)
STATES = ROOT / "tests" / "fixtures" / "f106" / "states"


def fort(i=0, wall=13, days=1, **over):
    """The test fort with nothing dangerous near, on day i*days of a summer."""
    s = copy.deepcopy(BASE)
    t = 250 * TICKS_PER_YEAR + 100000 + int(i * days * TICKS_PER_DAY)
    s["date"] = dict(s["date"], year=t // TICKS_PER_YEAR, tick=t % TICKS_PER_YEAR, season="summer")
    s["wall_time"] = 1000.0 + wall * i
    s["civ_alert"] = False
    s["others_on_map"] = dict(s["others_on_map"], threats=[], threats_that_can_reach_dwarves=0)
    s["jobs"] = {"total": 40, "suspended": 0, "by_type": {}}
    s.update(over)
    return s


def prop(rule, prio, act=None):
    return Proposal(rule, dict(act or {"type": "work_order", "n": rule}), "why", prio)


def run(ask, cycles, cfg=CFG, limit=3, each=None, m=None, **kw):
    """The rules that went, a cycle: the same steps asked for each time."""
    m, out = m or Memory(), []
    for i in range(cycles):
        s = each(i) if each else fort(i, **kw)
        sl, got = U.Slots(m, s, cfg, lambda p: p.rule), []
        for p in sl.order(ask, lambda p: p.priority):
            if not sl.full(p, limit):
                sl.take(p, limit)
                got.append(p.rule)
        sl.close()
        out.append(got)
    return out


def longest(out, rule):
    at = [-1] + [i for i, g in enumerate(out) if rule in g] + [len(out)]
    return max(b - a for a, b in zip(at, at[1:]))


NOISE = [prop(f"job{i}", 3) for i in range(8)]
LOW = [prop("artifact_show", 6, {"type": "display_artifact"}), prop("engraving", 7, {"type": "engrave_project"}),
       prop("noble_rooms", 7, {"type": "give_room"}), prop("trade", 8, {"type": "bring_goods"})]


@test("a calm fort: a step the limit held goes within days, not three weeks; the first cycles and the ordinary slots as before")
def _():
    old, new = run(NOISE + LOW, 80, OFF), run(NOISE + LOW, 80)
    assert old[0] == new[0] and run(NOISE + LOW, 3, dict(CFG, upkeep_calm_wait=3)) == old[:3], "only what the limit held"
    for p in LOW:
        assert longest(old, p.rule) > 12, (p.rule, longest(old, p.rule))      # the old wait
        assert longest(new, p.rule) <= 7, (p.rule, longest(new, p.rule))
    assert max(map(len, new)) <= 3 + 1 + CS.DEFAULTS["upkeep_calm_slots"]
    assert all(len(g) >= 3 for g in new)


@test("never beside a danger, a siege, the alarm, a crisis, a slow game, an urgent cycle, or what was not read")
def _():
    o = fort()["others_on_map"]
    m = Memory()
    assert CS.why_not(fort(), m, CFG) is None
    beast = {"id": 1, "name": "beast", "great_danger": True}
    for over in ({"civ_alert": True}, {"civ_alert": None}, {"fps_low": True}, {"urgent_pace": ["x"]},
                 {"others_on_map": dict(o, threats_that_can_reach_dwarves=1)}, {"others_on_map": None},
                 {"others_on_map": {"threats": []}}, {"others_on_map": dict(o, threats=[beast])},
                 {"others_on_map": dict(o, threats=[{"id": 2, "invader": True, "can_reach_dwarves": False}])},
                 {"_errors": {"others_on_map": "x"}}, {"tantrums": {"loose": 1}}):
        assert CS.why_not(fort(**over), m, CFG), over
        got = run(NOISE + LOW, 25, each=lambda i, over=over: fort(i, **over))
        assert max(map(len, got)) <= 4, over
        assert got == run(NOISE + LOW, 25, OFF, each=lambda i, over=over: fort(i, **over)), over
    m.crisis = {"why": "tantrums"}
    assert CS.why_not(fort(), m, CFG) == "a crisis"
    assert run(NOISE + LOW, 25, limit=0) == [[]] * 25, "no steps at all asked for: none"


@test("the job-flood brake: many jobs a dwarf (or none read): only steps that make no job; one new level a cycle")
def _():
    n = BASE["dwarves"]["total"]
    light = [prop("social", 8, {"type": "assign_labor"}), prop("walks", 8, {"type": "scan_entrances"})]
    for jobs in ({"total": 25 * n}, {}):
        got = run(NOISE + LOW + light, 40, each=lambda i, jobs=jobs: fort(i, jobs=jobs))
        assert max(sum(not CS.light(p) for p in NOISE + LOW + light if p.rule in g) for g in got) <= 4, jobs
        assert max(map(len, got)) > 4, jobs
    levels = [prop(f"lv{i}", 6, {"type": "start_project", "kind": k}) for i, k in enumerate(("tavern", "library", "hall"))]
    got = run(NOISE + levels, 40)
    assert max(sum(r.startswith("lv") for r in g) for g in got) == 1 and all(longest(got, p.rule) <= 14 for p in levels)


@test("soldiers, gates, hunts, seals and the butcher are not sped up; survival that waits goes first, one slot stays the others'")
def _():
    risky = [prop("cavern_way_open", 6, {"type": "cavern_way"}), prop("some_rule", 6, {"type": "squad_orders"}),
             prop("gates_x", 6, {"type": "open_gates"}), prop("hunt", 6, {"type": "work_order"})]
    c = CS.Calm(fort(), Memory(), CFG)
    assert c.room == 3 and not any(c.may(p) for p in risky) and all(c.may(p) for p in LOW)
    food = [prop(r, 6) for r in ("farms", "food_store", "soap", "coffins")]
    assert all(SO.vital(p) for p in food)
    c.choose([(p.rule, 9 - i, 90, p) for i, p in enumerate(LOW)] + [(p.rule, 1 + i, 30, p) for i, p in enumerate(food)])
    assert c.turn == {"coffins", "soap", "artifact_show"}, c.turn


@test("a slow game (cycles over five minutes apart): a wait still counts, so nothing waits for ever; a night's stop ends it")
def _():
    for wall, days in ((310, 2), (400, 1), (900, 2)):
        kw = dict(wall=wall, days=days, each=None)
        for low in ("job7", "artifact_show", "trade"):
            assert longest(run(NOISE + LOW, 60, OFF, **kw), low) == 61              # the old fault: never
        slow = run(NOISE + LOW, 60, each=lambda i, w=wall, d=days: fort(i, w, d, fps_low=True))
        assert all(longest(slow, p.rule) <= 25 for p in NOISE + LOW), (wall, days)
    m = Memory()
    run(NOISE + LOW, 5, m=m)
    s = fort(5)
    s["wall_time"] += 8 * 3600
    U.Slots(m, s, CFG, lambda p: p.rule)
    assert U.waited_cycles(m, "trade", s["wall_time"]) == 0, "the game stood still that long"


@test("saved forts (5 Dec), 24 days each: shorter waits, no survival or defence step sent later, never over the bound")
def _():
    import planner_never
    held, sent, late = {True: 0, False: 0}, {}, []
    files = ["a-y254-summer", "b-y252-summer", "c-y253-autumn", "f-y254-summer"]
    for name in files:
        raw = gzip.decompress((STATES / f"{name}.json.gz").read_bytes())
        seen = {}
        for on in held:
            m, cfg, first = Memory(), dict(PLANNER_CONFIG, upkeep_calm_on=on), {}
            for i in range(24):
                s = json.loads(raw)
                t = s["date"]["year"] * TICKS_PER_YEAR + s["date"]["tick"] + i * TICKS_PER_DAY
                s["date"].update(year=t // TICKS_PER_YEAR, tick=t % TICKS_PER_YEAR)
                s["wall_time"] = 1000.0 + 13 * i
                planner.note_cycle(s, m)
                ps, _ = planner.plan(s, m)
                go, back = select(ps, s, m, cfg)
                go, _ = planner_never.gate(go, s, m, [])
                planner.record([(p, {"ok": True}) for p in go], s, m)
                held[on] += sum("action limit" in h for h in back)
                for p in go:
                    if SO.vital(p):
                        first.setdefault((p.rule, p.action.get("type")), i)
                n = sum(not U.no_slot(p) and not SO.free(p) for p in go)
                assert n <= 5 + 1 + 1 + 3, (name, i, n)                     # (80 dwarves: 5; the upkeep's; the extra; the calm)
            seen[on] = first
        late += [(name, k, a, seen[True].get(k)) for k, a in seen[False].items() if seen[True].get(k, 99) > a + 1]
    assert not late, late
    assert held[True] < 0.75 * held[False], held
    assert not {r for r in LIMIT_EXEMPT if r in CS.NOT_SPED_RULES} & {"threat_alert", "gates"}


@test("(review) a level in a calm slot leaves the overdue step its extra slot; places not needed go to the next; one of three levels")
def _():
    def cycle(held, ask, cfg=CFG):
        """What goes, after the limit held `held` [(step, cycles)]; three fresh urgent steps have the slots."""
        m = Memory()
        s = fort(2)
        U.book(m)["wait"].update({p.rule: [int(s["wall_time"]) - 13 * n - x, int(s["wall_time"]) - 13, n] for p, n, x in held})
        sl, got = U.Slots(m, s, cfg, lambda p: p.rule), []
        for p in sl.order(ask, lambda p: p.priority):
            if not sl.full(p, 3):
                sl.take(p, 3)
                got.append(p.rule)
        return got, sl
    level = [prop(f"lv{i}", 5, {"type": "start_project", "kind": "tavern"}) for i in range(3)]
    full = [prop(f"job{i}", 3) for i in range(3)]
    overdue = prop("hunt", 8)                              # never a calm slot: it has the old extra one
    got, sl = cycle([(level[0], 2, 0), (overdue, 90, 9000)], full + [level[0], overdue])
    assert {"lv0", "hunt"} <= set(got) and sl.calm.given == 1, (got, sl.calm.given)
    # those whose turn it was got ordinary slots: the next in line have the calm ones
    four = [prop(f"w{i}", 4) for i in range(5)]
    got, sl = cycle([(p, 9 - i, 0) for i, p in enumerate(four)], four)
    assert sorted(got) == [p.rule for p in four] and sl.calm.given == 2, got
    # three levels waited longest: one goes, the two other places are not theirs to waste
    got, sl = cycle([(p, 9, 0) for p in level] + [(p, 2, 0) for p in LOW], full + level + LOW)
    assert sum(r.startswith("lv") for r in got) == 1 and sl.calm.given == 3, got
    # one calm slot only: survival's
    food = prop("farms", 6)
    c = CS.Calm(fort(), Memory(), dict(CFG, upkeep_calm_slots=1))
    c.choose([(LOW[0].rule, 9, 90, LOW[0]), ("farms", 1, 13, food)])
    assert c.turn == {"farms"}, c.turn


@test("the journal's half-hourly line says how many went in the calm slots, and why there are none")
def _():
    from features import f_upkeep
    m = Memory()
    run(NOISE + LOW, 12, m=m)
    row = f_upkeep.journal(fort(12), m)[0]
    assert row["calm_slots"] > 0 and row["calm"] == "" and row["longest_wait_cycles"] <= 7, row
    run(NOISE + LOW, 1, m=m, each=lambda i: fort(200, civ_alert=True))
    row = f_upkeep.journal(fort(400), m)[0]
    assert row["calm_slots"] == 0 and row["calm"] == "the alarm is up", row


if __name__ == "__main__":
    finish()
