"""(0.110, 2.6) tools/replay_answers.py: a small tree of its own that asks for ever is found out, one that rests is not;
what a writer puts into a report satisfies the effect ledger's own check.

    python tests/test_110_replay_answers.py
"""

from __future__ import annotations

import gzip
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tools"))
from harness import finish, test  # noqa: E402

import replay_answers as R  # noqa: E402

STATES = ROOT / "tests" / "fixtures" / "f110" / "states"


def report(name="a-y254-winter"):
    return json.loads(gzip.decompress((STATES / f"{name}.json.gz").read_bytes()))


PLANNER = '''
from types import SimpleNamespace as P
def note_cycle(s, m): return []
def slits(e): return (e.get("carve") or e.get("smooth") or e.get("dig")) and not e.get("fortifications")
def plan(s, m):
    out = [P(rule="fortify_post", reason="no slit", action={"type": "fortify_post", "entrance_id": e["id"]}) for e in s["siege"]["entrances"] if slits(e)][:1]
    old = s["military"]["barracks"][0]
    for q in old["squads"][:1]:
        out.append(P(rule="gear_barracks", reason="leaves", action={"type": "gear_barracks_move", "squad_id": q, "from": old["id"], "to": 1148}))
    m.day = getattr(m, "day", -1) + 1
    if getattr(m, "asks", 0) < 3:
        m.asks = getattr(m, "asks", 0) + 1
        out.append(P(rule="good", reason="asks three times", action={"type": "open_gates"}))
    if m.day == 20: raise KeyError("one bad day")
    return out, []
def select(props, s, m): return props, []
def record(res, s, m): m.got = res
'''


def tree(root: Path) -> Path:
    (root / "brain").mkdir()
    for name, text in {"planner": PLANNER, "planner_core": "class Memory: pass\n", "planner_never": "def gate(a, s, m, e): return a, []\n",
                       "planner_attempts": "import json\ndef attempt_text(a): return json.dumps(a, sort_keys=True)\n",
                       "hold_classes": "def step_class(p): return 'defence' if p.rule.startswith('gear') else 'expansion'\n"}.items():
        (root / "brain" / f"{name}.py").write_text(text, encoding="utf-8")
    return root


@test("the barracks and the wall tiles: found in each game that does not help, not in the one that does; a rule that rests is no loop; a crash is told")
def _():
    with tempfile.TemporaryDirectory() as d:
        got = R.replay(tree(Path(d)), [STATES / "a-y254-winter.json.gz"], weeks=26, jobs=2)
    by = {R.key_of(x): x for x in got["loops"]}
    assert set(by) == {"fortify_post/fortify_post", "gear_barracks/gear_barracks_move"}, by
    for x in by.values():
        assert set(x["modes"]) == {"idle", "undone", "refused"} and x["n"] >= 40, x
    assert got["loops"][0]["rule"] == "gear_barracks" and got["plays"] == 5                 # defence before the rest
    assert [(c["error"], c["n"]) for c in got["crashes"]] == [("KeyError: 'one bad day'", 5)], got["crashes"]
    text = R.markdown(got, known={"fortify_post/fortify_post": ""})
    assert "(known) fortify_post" in text and "CRASH cycle" in text


@test("each action type meets each game once in four plays; the reply is the game's own, with the action's numbers in it")
def _():
    for kind in R.WRITERS:
        assert {R.mode_of(kind, n) for n in range(4)} == set(R.MODES)
    ans = json.loads(gzip.decompress((R.F110 / "answers.json.gz").read_bytes()))
    ids = [10]
    r = R.answer({"type": "work_order", "recipe": "wooden_bin", "amount": 3}, "works", ans, ids)
    assert r["ok"] is True and r["order_id"] == 11 and r["recipe"] == "wooden_bin" and r["amount"] == 3, r
    r = R.answer({"type": "gear_barracks_move", "squad_id": 1}, "refused", ans, ids)
    assert r["ok"] is False and "would not leave its old barracks" in r["error"], r
    assert R.answer({"type": "never heard of"}, "idle", ans, ids) == {"action": "never heard of", "ok": True}


ACTIONS = {        # what a real fort's report (A, winter 254) can show, with an action that fits it
    "squad_barracks": {"squad_id": 207, "zone_id": 392}, "gear_barracks_move": {"squad_id": 189, "from": 234, "to": 1148},
    "squad_routine": {"squad_id": 189, "routine": "Ready"}, "squad_fill": {"squad_id": 218, "count": 2}, "squad_trim": {"count": 2},
    "squad_release": {"unit_id": 1}, "squad_station": {"squad_id": 189, "x": 1, "y": 2, "z": 3}, "squad_orders": {"squad_id": 189, "kill": [5]},
    "shelter_squads": {"squads": [189]}, "hunt_send": {"squad_ids": [189], "target_id": 7}, "make_squad": {}, "assign_kit": {}, "assign_weapons": {},
    "fix_gear_gaps": {}, "assign_bolts": {}, "assign_quivers": {}, "fortify_post": {"entrance_spot": "133,127,165"}, "place_traps": {"count": 7},
    "place_gate_lever": {}, "fortify_entrance": {"entrance_spot": "133,127,165"}, "build_gatehouse": {"entrance_spot": "133,127,165"},
    "place_siege_shop": {}, "arm_gates": {}, "open_gates": {}, "open_entrance": {"id": 1}, "civ_alert": {"on": True}, "fight_watch": {"on": True},
    "weather_burrow": {"on": True}, "thirst_patient": {"unit_id": 16783}, "insane_water": {"units": [16783]}, "well_shaft": {"close": True},
    "water_zone": {}, "entomb_dead": {}, "coffins_anywhere": {}, "were_vault": {"want": 1}, "release_prisoners": {}, "house_dwarves": {},
    "make_pasture": {}, "pasture": {}, "farm_plots": {"tiles": 9}, "place_mood_shop": {"kind": "Jewelers"}, "feeder_pile": {"building_id": 15},
    "assign_labor": {"job": "mining", "count": 2}, "prioritize_dig": {"project_id": 84}, "start_project": {"kind": "bedrooms"},
    "finish_project": {"project_id": 84}, "set_population_cap": {"cap": 90}, "work_order": {"recipe": "wooden_bin", "amount": 2},
    "call_migrants": {}, "place_well": {}, "cavern_way": {"step": "build"},
    "water_work": {"kind": "moat"}, "park_project": {"project_id": 84}, "fell_near": {}, "mood_fell": {}, "cancel_project": {"project_id": 84}}


@test("what a writer puts into the report satisfies the ledger's own check of that action")
def _():
    import effects.report_base as B
    import effects.report_second as C
    checks = {e["action"]: e["check"] for e in B.EFFECTS + C.EFFECTS}
    ans = json.loads(gzip.decompress((R.F110 / "answers.json.gz").read_bytes()))
    bad = []
    for kind, more in ACTIONS.items():
        a = {"type": kind, **more}
        before, now, r = report(), report(), R.answer(a, "works", ans, [500])
        for _ in range(3 if kind == "fortify_post" else 1):
            R.WRITERS[kind](now, a, r)
        if kind == "work_order":
            now["orders"] = [o for o in now["orders"] if o.get("id") != r["order_id"]]          # worked, a week later
        if checks[kind](before, now, a, r) is not True:
            bad.append((kind, checks[kind](before, now, a, r)))
    assert not bad, bad


@test("a writer never fails, whatever the report lacks or the action holds")
def _():
    for state in ({}, {"military": None, "siege": [], "orders": None, "homes": {"error": "x"}}, report("c-y251-winter")):
        for kind, fn in R.WRITERS.items():
            fn(json.loads(json.dumps(state)), {"type": kind}, {"ok": True})
            fn(json.loads(json.dumps(state)), {"type": kind, **ACTIONS.get(kind, {})}, {"ok": True})


if __name__ == "__main__":
    finish()
