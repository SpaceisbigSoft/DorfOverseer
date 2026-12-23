"""(0.106 upkeep) The action slots: "nothing changed" remembered, upkeep in its
own lane, waiting steps aged (brain/planner_upkeep.py, used by select()).

Evidence: six forts, 5 Dec: kitchen_cheap answered "banned 0" 1,193 times of
1,322, 71% of the cycles spent all 3 slots (fixtures/f106/upkeep_replies.json:
two hours' answers of one fort).

    python tests/test_106_upkeep.py
"""

from __future__ import annotations

import copy
import datetime
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import hold_classes  # noqa: E402
import planner_upkeep as U  # noqa: E402
from planner import PLANNER_CONFIG, Memory, record, select  # noqa: E402
from planner_core import EMERGENCY, Proposal, TICKS_PER_DAY, TICKS_PER_YEAR  # noqa: E402

BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
CFG = dict(PLANNER_CONFIG, **U.DEFAULTS, years_slots=False)      # (three slots: the size's own are test_1072_years')
OFF = dict(CFG, upkeep_on=False)
CHEAP = {"type": "kitchen_cheap", "ban": True, "min_value": 3, "keep": 31}


def fort(wall=1000.0, day=0, **extra):
    s = copy.deepcopy(BASE)
    t = 250 * TICKS_PER_YEAR + 200000 + int(day * TICKS_PER_DAY)
    s["date"] = dict(s["date"], year=t // TICKS_PER_YEAR, tick=t % TICKS_PER_YEAR, season="summer")
    s["wall_time"] = float(wall)
    s.update(extra)
    return s


def prop(rule, act, prio=5):
    return Proposal(rule, dict(act), "why", prio)


def answer(m, p, r, s):
    record([(p, dict({"ok": True}, **r))], s, m, CFG)


def sent(m, p, s, cfg=CFG):
    m.last_fired.clear()                 # the rule's own cooldown aside
    return bool(select([p], s, m, cfg)[0])


@test("nothing changed: the same request waits, whatever its amounts; doubled; then asked again")
def _():
    m, p = Memory(), prop("meal_cheap", CHEAP, 8)
    answer(m, p, {"banned": 0, "kinds": 22, "kept": 357}, fort(1000))
    again = prop("meal_cheap", dict(CHEAP, keep=35), 8)          # keep follows the citizens
    assert not sent(m, again, fort(1100, 8)), "sent again though nothing had changed"
    assert sent(m, again, fort(1121, 9))
    answer(m, again, {"banned": [], "kinds": 22, "kept": 357}, fort(1121, 9))   # an empty Lua table counts too
    assert not sent(m, again, fort(1340, 20)) and sent(m, again, fort(1362, 21))
    m.last_fired.clear()
    assert select([again], fort(1200, 10), m, OFF)[0], "switched off: as before"


@test("something changed, the ban lifted, an input changed or an older save: no hold")
def _():
    p = prop("meal_cheap", CHEAP, 8)
    m = Memory()
    answer(m, p, {"banned": 2}, fort(1000))
    assert sent(m, p, fort(1010, 1))
    m = Memory()
    answer(m, p, {"banned": 0}, fort(1000))
    assert sent(m, prop("meal_cheap", {"type": "kitchen_cheap", "ban": False}, 3), fort(1010, 1))
    assert sent(m, p, fort(1010, 1, bridge_version="9.9.9")) and sent(m, p, fort(1010, -5))
    answer(m, prop("meal_cheap", {"type": "kitchen_cheap", "ban": False}, 3), {"lifted": 4}, fort(1020, 1))
    assert sent(m, p, fort(1030, 2)), "the lift undid the ban: the ban may be asked again"


@test("an answer that lacks the field, a refusal or no answer is no proof of nothing changed")
def _():
    for t, a in [("kitchen_cheap", CHEAP), ("recreation", {"type": "recreation", "max": 8}),
                 ("prioritize_dig", {"type": "prioritize_dig", "project_id": 4})]:
        for r in ({}, {"ok": False, "error": "no"}, {"ok": None, "error": "no reply"}, {"added": []}):
            m = Memory()
            U.note_answer(m, prop("x", a), dict({"ok": True}, **r), 100, fort(), CFG)
            assert not U.book(m)["noop"], (t, r)


@test("recreation: dwarves inside are let out by the same call: held 5 game days at most")
def _():
    p = prop("recreation", {"type": "recreation", "max": 8, "days": 28, "friends": 4}, 4)
    m = Memory()
    answer(m, p, {"added": [], "released": {}, "members": 3}, fort(1000))
    assert not sent(m, p, fort(1020, 3)) and sent(m, p, fort(1040, 5))
    m = Memory()
    answer(m, p, {"added": [], "released": {}, "members": 0}, fort(1000))
    assert not sent(m, p, fort(1040, 5))


@test("danger's rules are never held, whatever they send or hear")
def _():
    rules = set(EMERGENCY) | set(hold_classes.RULE_SETS[hold_classes.DEFENCE]) | {"thirst", "shelter_supply", "moon_cell",
                                                                                  "insane", "rescue_labor", "alerts"}
    for r in rules:
        for a, ans in ((CHEAP, {"banned": 0}), ({"type": "assign_labor", "job": "x"}, {"assigned": []})):
            p, m = prop(r, a), Memory()
            U.note_answer(m, p, dict(ans, ok=True), 100, fort(), CFG)
            assert not U.book(m)["noop"] and not U.is_upkeep(p), r
    for t in ("civ_alert", "moon_cell", "refresh_shelter", "close_threatened_gates", "near_gates", "seal_cavern"):
        assert t not in U.NO_CHANGE and t not in U.UPKEEP_ACTIONS, t
    assert not set(U.UPKEEP_ACTIONS) & hold_classes.ACTION_SETS[hold_classes.DEFENCE]


@test("lanes: upkeep takes no slot from work or survival; work keeps its three; the rest is as before")
def _():
    ups = [prop("traffic_audit", {"type": "paint_traffic"}, 3), prop("recreation", {"type": "recreation", "max": 8}, 3),
           prop("needs_trinkets", {"type": "give_trinkets", "max": 9}, 3)]
    work = [prop(f"job{i}", {"type": "noop", "n": i}, 5) for i in range(5)]
    old = [p.rule for p in select(ups + work, fort(), Memory(), OFF)[0]]
    assert old == ["traffic_audit", "recreation", "needs_trinkets"], old       # the old fault
    new = [p.rule for p in select(ups + work, fort(), Memory(), CFG)[0]]
    assert new[:3] == ["job0", "job1", "job2"] and len(new) == 4 and new[3] in {p.rule for p in ups}, new
    assert len(select(ups, fort(), Memory(), CFG)[0]) == 3               # nobody else wants the slots
    assert not select(ups + work, fort(), Memory(), dict(CFG, max_actions_per_cycle=0))[0]


@test("ageing: an urgent step is never passed; no class passes another; the switch off sorts by priority")
def _():
    m, wall = Memory(), 5000
    waits = U.book(m)["wait"]
    old = prop("polish", {"type": "polish"}, 7)
    late = prop("dairy", {"type": "work_order", "recipe": "make_cheese"}, 6)
    waits["polish"] = waits["dairy"] = [wall - 1000, wall - 10]
    s = fort(wall)
    urgent, food = prop("food", {"type": "noop"}, 2), prop("drink", {"type": "noop"}, 5)
    pr = lambda p: p.priority  # noqa: E731
    got = [p.rule for p in U.Slots(m, s, dict(CFG, upkeep_first_on=False), lambda p: p.rule).order([old, late, food, urgent], pr)]
    assert got == ["food", "dairy", "drink", "polish"], got
    got = [p.rule for p in U.Slots(m, s, CFG, lambda p: p.rule).order([old, late, food, urgent], pr)]
    assert got == ["food", "drink", "dairy", "polish"], got          # (0.107.3) drink before what waited in the dairy
    got = [p.rule for p in U.Slots(m, s, OFF, lambda p: p.rule).order([old, late, food, urgent], pr)]
    assert got == ["food", "drink", "dairy", "polish"], got


def starve(seed, cfg, cycles=400, step=14):
    """Three steps of rank 3 are asked for anew every cycle; 12 others at random ranks and
    classes, 6 upkeep ones, each asked again 5 cycles after it went. The longest wait (s)."""
    rnd = random.Random(seed)
    names = rnd.sample(sorted(hold_classes.RULE_SETS["expansion"]), 6) + rnd.sample(
        ["crafts", "bins", "furniture", "cloth", "dairy", "slabs", "smelt", "comfort"], 6)
    jobs = [prop(n, {"type": "noop", "n": n}, rnd.randint(3, 8)) for n in names]
    jobs += [prop(f"tidy{i}", {"type": t}, 8) for i, t in enumerate(sorted(U.UPKEEP_ACTIONS)[:6])]
    m, since, free, worst = Memory(), {}, {}, 0
    for c in range(cycles):
        s = {"wall_time": float(c * step)}
        ask = [prop(f"always{i}", {"type": "noop"}, 3) for i in range(3)] + [p for p in jobs if free.get(p.rule, 0) <= c]
        for p in ask:
            since.setdefault(p.rule, c)
        slots, n = U.Slots(m, s, cfg, lambda p: p.rule), 0
        for p in slots.order(ask, lambda p: p.priority):
            if not slots.full(p, 3):
                slots.take(p, 3)
                n += 1
                worst = max(worst, (c - since.pop(p.rule)) * step)
                free[p.rule] = c + 5
        slots.close()
        assert n <= 5, n
        assert len(json.dumps(m.ext)) < 4000 if U.on(cfg) else True
    return max([worst] + [(cycles - c) * step for c in since.values()])


@test("no starvation: with every slot wanted each cycle by better ranks nothing waits an hour (it did)")
def _():
    for seed in range(20):
        assert starve(seed, OFF) >= 3600, "the old order starves"
        w = starve(seed, CFG)
        assert w < 3600, (seed, w)


@test("the state stays under 4 KB at its fullest, and is plain JSON")
def _():
    m = Memory()
    for i in range(60):
        p = prop("dig_first", {"type": "prioritize_dig", "project_id": 100000 + i, "priority": 2})
        s = fort(1.7e9 + i, projects={"open": [{"id": 100000 + i, "dig": {"dug": 1000}}]})
        U.note_answer(m, p, {"ok": True, "already": True, "tiles": 0, "renewed": 0}, 10 ** 8, s, CFG)
        sl = U.Slots(m, s, CFG, lambda p: p.rule)
        for k in range(i):
            sl.full(prop(f"a_rule_with_a_long_name_{k}", {"type": "noop"}), 0)
        sl.close()
    assert json.loads(json.dumps(m.ext)) == m.ext and len(json.dumps(m.ext)) < 4096, len(json.dumps(m.ext))


@test("real answers (5 Dec, one fort): most repeats that changed nothing are no longer sent")
def _():
    rows = json.loads((ROOT / "tests/fixtures/f106/upkeep_replies.json").read_text(encoding="utf-8"))
    m, sends, none_sent, none_all = Memory(), 0, 0, 0
    for time, tick, rule, act, r, none in rows:      # none: labelled from the raw counts
        s = fort(datetime.datetime.fromisoformat(time).timestamp())
        s["date"] = dict(s["date"], year=tick // TICKS_PER_YEAR, tick=tick % TICKS_PER_YEAR)
        p = prop(rule, act, 8)
        assert bool(U.NO_CHANGE[act["type"]](act, r)) == none, (act, r)
        none_all += none
        if U.noop_held(m, p, s, CFG):
            continue
        sends += 1
        none_sent += none
        U.note_answer(m, p, r, tick, s, CFG)
    assert none_all > 80 and none_sent < none_all / 3, (len(rows), sends, none_all, none_sent)


@test("review: a kitchen store near the line is looked at again soon; an ample one is not")
def _():
    p = prop("meal_cheap", CHEAP, 8)
    for kept, want in ((400, 240), (40, 120), (None, 120)):
        m = Memory()
        for i in range(2):
            answer(m, p, dict({"banned": 0}, **({} if kept is None else {"kept": kept})), fort(1000 + i, i))
        rec, = U.book(m)["noop"].values()
        assert rec["s"] == want, (kept, rec)


@test("review: an answer that leaves out half of what it did is no proof; an input newly known or gone ends the hold")
def _():
    for t, r in (("free_dig_jobs", {"freed": 0}), ("assign_labor", {"assigned": []})):
        assert not U.NO_CHANGE[t]({"type": t}, r)
    p, m = prop("recreation", {"type": "recreation", "max": 8}, 4), Memory()
    bare = fort(1000)
    bare["dwarves"] = {k: v for k, v in bare["dwarves"].items() if k != "adults"}
    known = fort(1010, 0, dwarves=dict(bare["dwarves"], adults=9))
    U.note_answer(m, p, {"ok": True, "added": [], "released": [], "members": 0}, U.abs_tick(bare), bare, CFG)
    assert U.noop_held(m, p, bare, CFG) and not U.noop_held(m, p, known, CFG)
    assert not U.noop_held(m, p, bare, CFG), "a hold that ended does not come back"


@test("review: no upkeep slot at all: an overdue upkeep step still gets the one extra slot")
def _():
    cfg, m = dict(CFG, upkeep_slots=0), Memory()
    work = [prop(f"job{i}", {"type": "noop", "n": i}, 3) for i in range(3)]
    ups = [prop("traffic_audit", {"type": "paint_traffic"}, 8), prop("recreation", {"type": "recreation", "max": 8}, 8)]
    went = []
    for c in range(100):
        s = fort(1000 + 14 * c)
        sl = U.Slots(m, s, cfg, lambda p: p.rule)
        got = []
        for p in sl.order(work + ups, lambda p: p.priority):
            if not sl.full(p, 3):
                sl.take(p, 3)
                got.append(p.rule)
        sl.close()
        assert len(got) <= 4, got
        went += got
    assert {"traffic_audit", "recreation"} <= set(went)


@test("review: an older save loaded: its waits are gone; a step the day's order limit holds does not wait")
def _():
    m = Memory()
    work = [prop(f"job{i}", {"type": "noop", "n": i}, 3) for i in range(3)]
    late = prop("polish", {"type": "noop"}, 7)
    select(work + [late], fort(1000, 5), m, CFG)
    assert "polish" in U.book(m)["wait"]
    U.Slots(m, fort(1010, 2), CFG, lambda p: p.rule)
    assert not U.book(m)["wait"]
    m, order = Memory(), Proposal("crafts", {"type": "work_order", "recipe": "odd_thing", "amount": 1}, "w", 7, True)
    held = select(work + [order], fort(), m, dict(CFG, max_orders_per_game_day=0))[1]
    assert any("action limit" in h for h in held) and "crafts" not in U.book(m)["wait"], held


@test("review: switched off, the attempt ledger keeps its old size and no answer is booked")
def _():
    import planner_attempts as A
    for cfg, most in ((OFF, 24), (CFG, 32)):
        m, s = Memory(), fort()
        select([], s, m, cfg)
        for i in range(40):
            A.record_attempt(m, prop(f"r{i}", {"type": "noop", "n": i}), {"ok": False, "error": "no"}, U.abs_tick(s), s)
        A.record_attempt(m, prop("meal_cheap", CHEAP), {"ok": True, "banned": 0}, U.abs_tick(s), s)
        assert len(A.ledger_book(m)) == most, len(A.ledger_book(m))
        assert bool(U.book(m)["noop"]) == U.on(cfg)


@test("the plug-in file: its keys all start with upkeep_, its journal line comes every half hour")
def _():
    from features.f_upkeep import FEATURE
    assert FEATURE["name"] == "upkeep" and all(k.startswith("upkeep_") for k in FEATURE["config"])
    m = Memory()
    assert FEATURE["journal"](fort(1000), m)[0]["kind"] == "upkeep"
    assert FEATURE["journal"](fort(2000), m) == [] and FEATURE["journal"](fort(2900), m)


if __name__ == "__main__":
    finish()
