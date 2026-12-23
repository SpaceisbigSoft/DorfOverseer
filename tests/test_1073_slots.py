"""(0.107.3) Survival and defence before the fort's other work, and settings that use no slot
(brain/planner_slot_order.py, planner_upkeep.Slots, select(), the overseer's one call).

Evidence: 154 saved forts of 5 and 23 Dec replayed 6 cycles each: a survival or defence step waited
in 638 of 924 cycles in which a chore had a slot (built_parts 496 waits, gear_tools 209,
soldier_swap 197, gear_barracks 117).

    python tests/test_1073_slots.py
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import planner_slot_order as SO  # noqa: E402
import planner_upkeep as U  # noqa: E402
from bridge import BridgeError  # noqa: E402
from dfhack import DFHackError  # noqa: E402
from planner import PLANNER_CONFIG, Memory, select  # noqa: E402
from planner_core import LIMIT_EXEMPT, Proposal, TICKS_PER_DAY, TICKS_PER_YEAR  # noqa: E402

BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
CFG = dict(PLANNER_CONFIG, **U.DEFAULTS, years_slots=False)
OFF = dict(CFG, upkeep_first_on=False)
NOOP = {"type": "noop"}


def fort(wall=1000.0, day=0):
    s = copy.deepcopy(BASE)
    t = 250 * TICKS_PER_YEAR + 200000 + int(day * TICKS_PER_DAY)
    s["date"] = dict(s["date"], year=t // TICKS_PER_YEAR, tick=t % TICKS_PER_YEAR, season="summer")
    s["wall_time"] = float(wall)
    return s


def prop(rule, prio, act=None):
    return Proposal(rule, dict(act or dict(NOOP, n=rule)), "why", prio)


def went(ps, cfg=CFG, m=None, s=None):
    return [p.rule for p in select(ps, s or fort(), m or Memory(), cfg)[0]]


CHORES = [("stuck_sweep", 3), ("furniture", 3), ("dig_first", 3), ("grove", 4)]
GEAR = [("arms_kit", 4), ("gear_barracks", 5), ("gate_lever", 4), ("built_parts", 5), ("well_parts", 5)]


@test("a survival or defence step gets the slot, not the chore of a better number; switched off: as before")
def _():
    for rule, prio in GEAR:
        ps = [prop(*c) for c in CHORES] + [prop(rule, prio)]
        assert went(ps, OFF) == ["stuck_sweep", "furniture", "dig_first"]     # the old fault
        assert went(ps) == [rule, "stuck_sweep", "furniture"], rule
    got = went([prop(*c) for c in CHORES] + [prop(*g) for g in GEAR])
    assert got == ["arms_kit", "gate_lever", "gear_barracks"], got
    assert went([prop(*c) for c in CHORES] + [prop(*g) for g in GEAR], dict(CFG, max_actions_per_cycle=0)) == []


@test("classes: what its rule calls urgent leads; a bedroom level doesn't; a safe-making step does; danger's rules keep their lead")
def _():
    def c(rule, prio=5, **a):
        return SO.slot_class(prop(rule, prio, dict(NOOP, **a)))
    assert c("bottleneck", 2, type="start_project", kind="workshops") == "survival"
    assert c("build", type="start_project", kind="bedrooms") == "other" and c("dump") == c("trade") == "other"
    assert c("hospital", type="start_project", kind="hospital") == "survival"
    assert c("arms_forge", type="start_project", kind="workshops") == "defence"
    assert c("waterworks_moat") == "other" and c("waterworks_moat", shut=True) == "survival"
    assert c("squad_fill") == c("stray_gear") == "defence" and c("some_new_rule") == "other"
    assert c("strategist", type="make_squad") == "defence"
    assert SO.vital(prop(sorted(LIMIT_EXEMPT)[0], 9))


def run(ask, cycles, cfg=CFG, wall=14):
    """[(rules that went)] a cycle, the same steps asked for each time."""
    m, out = Memory(), []
    for i in range(cycles):
        sl, got = U.Slots(m, fort(1000 + wall * i, i), cfg, lambda p: p.rule), []
        for p in sl.order(ask, lambda p: p.priority):
            if not sl.full(p, 3):
                sl.take(p, 3)
                got.append(p.rule)
        sl.close()
        out.append(got)
    return out


@test("a noisy defence starves neither food nor the fort's work: a step that waited goes before it; work has the extra slot")
def _():
    noisy = [prop(r, 3) for r in ("arms", "assign_kit", "squad_fill", "gear_fix")]
    food = [prop("farms", 5), prop("food_store", 6)]
    work = [prop("furniture", 3), prop("dig_first", 4), prop("crafts", 6), prop("grove", 7)]
    out = run(noisy + food + work, 60)
    for r in [p.rule for p in food + work]:
        at = [i for i, g in enumerate(out) if r in g]
        gaps = [b - a for a, b in zip([0] + at, at + [60])]
        assert at and max(gaps) <= 16, (r, at)
    vital = {p.rule for p in noisy + food}
    for g in out:
        low = [r for r in g if r not in vital]
        assert len(g) <= 4 and len(low) <= 1 and len(g) - len(low) == 3, g       # never in place of one of the three


@test("the work's extra slot is only for when survival or defence holds the others")
def _():
    out = run([prop(f"job{i}", 3) for i in range(9)], 40)
    assert all(len(g) == 3 for g in out), out


@test("settings that cost the game nothing use no slot, eight a cycle; the rest of them queue")
def _():
    sets = [prop("location_access", 6, {"type": "location_access", "ids": [1], "visitors": False}),
            prop("meal_drink", 8, {"type": "kitchen_drinks", "ban": True}),
            prop("gear_tools", 4, {"type": "gear_tools", "jobs": []}),
            prop("uniform", 5, {"type": "set_uniform", "squad_id": 1, "kind": "metal"}),
            prop("pop_cap", 4, {"type": "set_population_cap", "cap": 100})]
    full = [prop(r, 2) for r in ("job1", "job2", "job3")]
    assert set(went(full + sets)) == {p.rule for p in full + sets}
    assert {p.rule for p in sets} & set(went(full + sets, OFF)) <= {"meal_drink"}       # (the upkeep lane's one)
    m, many = Memory(), [prop(f"t{i}", 5, {"type": "tool", "name": f"x{i}", "enabled": True}) for i in range(14)]
    assert len(went(full + many, m=m)) == 3 + 8
    assert not went(sets, dict(CFG, max_actions_per_cycle=0)), "no steps at all asked for: none"
    # nothing that drops, digs, places or searches
    assert not SO.FREE_ACTIONS & {"unstick_uniforms", "assign_kit", "work_order", "prioritize_dig", "squad_fill",
                                  "free_stray_gear", "narrow_detail", "restrict_water"}


class Bridge:
    def __init__(self, fail=None, batch=True):
        self.fail, self.batch, self.held, self.calls = fail, batch, [], []

    def can_batch(self):
        return self.batch

    def defer(self, a, cb):
        self.held.append((a, cb))

    def act(self, a):
        held, self.held = self.held, []
        self.calls.append([x["n"] for x, _ in held] + [a["n"]])
        if self.fail:
            for _, cb in held:
                cb(None, self.fail)
            raise self.fail
        for x, cb in held:
            cb(None, BridgeError("no")) if x["n"] == 1 else cb({"ok": True, "n": x["n"]}, None)
        return {"ok": True, "n": a["n"]}


@test("the settings go in one call: each its own answer or error; no answer: none sent again; an older bridge: one by one")
def _():
    ps = [prop(f"t{i}", 5, {"type": "tool", "n": i}) for i in range(3)] + [prop("furniture", 3)]
    b = Bridge()
    got = SO.send_together(b, ps)
    assert b.calls == [[0, 1, 2]] and id(ps[3]) not in got
    assert got[id(ps[0])] == {"ok": True, "n": 0} and isinstance(got[id(ps[1])], BridgeError) and got[id(ps[2])]["n"] == 2
    b = Bridge(fail=DFHackError("timeout"))
    got = SO.send_together(b, ps)
    assert len(b.calls) == 1 and len(got) == 3 and all(isinstance(r, DFHackError) for r in got.values())
    assert SO.send_together(Bridge(batch=False), ps) == {} == SO.send_together(object(), ps) == SO.send_together(Bridge(), ps[:1])


@test("saved forts (5 Dec): no chore has one of the ordinary slots while a survival or defence step waits (it did)")
def _():
    import gzip
    import planner
    bad = {True: 0, False: 0}
    files = sorted((ROOT / "tests/fixtures/f106/states").rglob("*.json*"))[::4]
    assert files
    for f in files:
        raw = gzip.decompress(f.read_bytes()) if f.suffix == ".gz" else f.read_bytes()
        for first in bad:
            s, m = json.loads(raw), Memory()
            planner.note_cycle(s, m)
            ps, _ = planner.plan(s, m)
            allowed, held = select(ps, s, m, dict(PLANNER_CONFIG, upkeep_first_on=first))
            ids = {id(p) for p in allowed}
            stuck = {h.split(":")[0] for h in held if "action limit" in h}
            wait = [p for p in ps if id(p) not in ids and p.rule in stuck and SO.vital(p) and not U.is_upkeep(p)
                    and p.rule != "soldier_swap"]       # (never given a big fort's added slots)
            low = [p for p in allowed if not SO.vital(p) and not U.is_upkeep(p) and not SO.free(p)]
            if not (m.crisis or {}).get("why"):            # (a crisis' recovery steps have slots of their own on top)
                bad[first] += bool(wait and low)
    assert bad[True] == 0 < bad[False], bad


if __name__ == "__main__":
    finish()
