"""(item7 c) `_military_rules` no longer held whole for one failed section
(brain/read_guard.py RULE_READS): a guarded function that makes several
rules' steps holds only the steps of the rules whose own sections failed (its
map: rule -> sections, "__base__" for every rule); a rule the map doesn't
name is held for any failed section the function read (the safety default);
defence steps are never held (unchanged).

Evidence: the 27 Nov foundation round's builders: `_military_rules` reads
some 21 sections; one failed (hunt, tantrums, killers ...) held its bowyer's
workshop and forge projects (expansion steps) whatever they read.

    python tests/test_item7_military_hold.py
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
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_core import Proposal, _traits  # noqa: E402
from digest import normalize  # noqa: E402
import read_guard as RG  # noqa: E402
import planner_military  # noqa: E402

CFG = dict(PLANNER_CONFIG)
ENXAH = json.loads((ROOT / "tests" / "fixtures" / "real" / "enxah-0.104.52-y73-winter.json").read_text(encoding="utf-8"))
SHOP = {"type": "start_project", "kind": "workshops", "shops": ["Bowyers"], "crossbows": True}


def hold_one(rule, read, errors, fn="_military_rules", action=None):
    s = {"_errors": {k: "boom" for k in errors}}
    p = Proposal(rule, dict(action or SHOP), "x", 3)
    props, notes = [p], []
    RG.hold(s, set(read), props, set(), CFG, fn, notes, set())
    return bool(props), notes


def run_military(state):
    """_military_rules under plan()'s guard: (proposals, notes)."""
    s = normalize(copy.deepcopy(state))
    m, props, notes = Memory(), [], []
    RG.call(planner_military._military_rules, (s, m, CFG, _traits(s), max(1, s["dwarves"].get("total", 0)),
                                               props, notes), {"gate_rules": False}, s, props, notes, CFG, set())
    return props, notes


def failed(state, sec):
    st = copy.deepcopy(state)
    st[sec] = {"error": "boom (test)"}
    return st


@test("the map: a rule's own sections plus the base ones; None for a rule or a function it doesn't name")
def _():
    own = RG.rule_sections("_military_rules", "crossbow_shop")
    assert "buildings" in own and "military" in own and "hunt" not in own
    assert RG.rule_sections("_military_rules", "squad_attack") is None
    assert RG.rule_sections("_military_rules", "__base__") is None
    assert RG.rule_sections("_project_rules", "build") is None


@test("hold: a mapped rule's step goes when another rule's section failed, is held for its own or a base one")
def _():
    read = {"military", "others_on_map", "hunt", "tantrums", "buildings", "projects"}
    kept, notes = hold_one("crossbow_shop", read, ["hunt"])
    assert kept and not notes, notes
    kept, notes = hold_one("crossbow_shop", read, ["buildings"])
    assert not kept and notes == ["held: crossbow_shop read failed section buildings"], notes
    kept, _n = hold_one("crossbow_shop", read | {"settings"}, ["settings"])
    assert not kept, "a base section holds every rule"


@test("the safety default: a rule the map doesn't name is held for any failed section read; outside a mapped "
      "function nothing changes")
def _():
    read = {"military", "hunt"}
    kept, notes = hold_one("some_new_rule", read, ["hunt"])
    assert not kept and "some_new_rule read failed section hunt" in notes[0]
    kept, _n = hold_one("crossbow_shop", read, ["hunt"], fn="_other_rules")
    assert not kept, "only RULE_READS's functions use the map"
    kept, _n = hold_one("crossbow_shop", {"buildings"}, ["hunt"])
    assert kept, "a failed section the function never read holds nothing"


@test("defence steps still go whatever failed (never held, as before)")
def _():
    kept, _n = hold_one("squad_attack", {"military", "hunt"}, ["hunt", "military"],
                        action={"type": "squad_orders", "squad_id": 1, "kill": [5]})
    assert kept


@test("enxah: the bowyer's workshop asked though hunt, tantrums, killers, threats or society failed; held when "
      "projects or buildings did")
def _():
    base, _n = run_military(ENXAH)
    want = [p.action for p in base if p.rule == "crossbow_shop"]
    assert want, [p.rule for p in base]
    for sec in ("hunt", "tantrums", "killers", "threats", "society", "needs"):
        props, notes = run_military(failed(ENXAH, sec))
        got = [p.action for p in props if p.rule == "crossbow_shop"]
        assert got == want, (sec, [p.rule for p in props], notes[-3:])
    for sec in ("projects", "buildings"):
        props, notes = run_military(failed(ENXAH, sec))
        assert not [p for p in props if p.rule == "crossbow_shop"], sec
        assert any(n == f"held: crossbow_shop read failed section {sec}" for n in notes), notes
    # the defence steps (training, the trim) go either way
    rules = sorted(p.rule for p in base if p.rule != "crossbow_shop")
    props, _n = run_military(failed(ENXAH, "projects"))
    assert sorted(p.rule for p in props) == rules


@test("the map misses nothing the fixture shows: every other section _military_rules reads, emptied as a failed "
      "one is, leaves the bowyer's step as it was")
def _():
    import planner_military as PM
    s = normalize(copy.deepcopy(ENXAH))
    view = RG.TrackedState(s)
    PM._military_rules(view, Memory(), CFG, _traits(s), max(1, s["dwarves"].get("total", 0)), [], [],
                       gate_rules=False)
    own = set(RG.rule_sections("_military_rules", "crossbow_shop"))
    others = sorted(k for k in view.read if isinstance(k, str) and not k.startswith("_") and k not in own)
    assert len(others) >= 8, others
    base = [p.action for p in run_military(ENXAH)[0] if p.rule == "crossbow_shop"]
    for sec in others:
        st = copy.deepcopy(ENXAH)
        st[sec] = {"error": "boom (test)"}
        cfg = dict(CFG, read_guard=False)        # the rule's own answer on the emptied section, nothing held
        s2 = normalize(st)
        props = []
        PM._military_rules(s2, Memory(), cfg, _traits(s2), max(1, s2["dwarves"].get("total", 0)), props, [],
                           gate_rules=False)
        assert [p.action for p in props if p.rule == "crossbow_shop"] == base, sec


finish()
