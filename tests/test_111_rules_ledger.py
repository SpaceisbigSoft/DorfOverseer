"""(0.111 rules) The effect ledger's word on the first game of 0.110 (25 Dec, fort B, 32 days): what was wrongly "seen" or "undone".

    python tests/test_111_rules_ledger.py
"""

from __future__ import annotations

import contextlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace as N

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

import effect_ledger as L  # noqa: E402
import memstore  # noqa: E402

OK = {"ok": True}
N_FORT: list = []


@contextlib.contextmanager
def fort():
    """play(day, sections, *(action, answer)): one game day of the repo's own effect files; rows(): what was written."""
    N_FORT.append(1)
    key = f"R111#{len(N_FORT)}"
    path = memstore.fort_dir(key) / L.FILE
    for old in (path, path.with_name(L.OPEN_FILE)):
        old.unlink(missing_ok=True)

    def play(day, sections, *done):
        s = {"date": {"year": 257, "tick": day * 1200}, "tier": "daily", **sections}
        L.cycle(s, key, {})
        L.note_actions([(N(action=a, rule="r"), {**OK, **r}) for a, r in done], s, key, {})

    def rows():
        return [(r["action"], r["what"], r["verdict"]) for r in map(json.loads, path.read_text(encoding="utf-8").splitlines())
                if r["kind"] == "effect"] if path.exists() else []
    play.key = key
    try:
        yield play, rows
    finally:
        L._FORTS.pop(key, None)


def orders(*rows):
    return {"orders": [{"id": i, "amount_left": n, "amount_total": 2, "jobs": {}} for i, n in rows]}


WEAVE = ({"type": "work_order", "recipe": "weave_plant_cloth"}, {"order_id": 1616})


@test("an order the AI itself took off the list came to nothing (order 1616: \"seen\" three days after stock_word cancelled it)")
def _():
    with fort() as (play, rows):
        play(1, orders(), WEAVE)
        play(2, orders((1616, 2)), ({"type": "orders_first", "orders": [1616]}, {"first": 1}))
        play(3, orders((1616, 2)), ({"type": "cancel_work_order", "order_id": 1616}, {"cancelled": True}))
        for d in range(4, 32):
            play(d, orders())
        got = {a: v for a, _, v in rows()}
        assert got["work_order"] == "never" and got["orders_first"] == "never" and got["cancel_work_order"] == "seen", rows()
    with fort() as (play, rows):
        play(1, orders(), WEAVE)
        play(2, orders((1616, 2)))
        play(3, orders())                                   # gone by itself: made
        assert rows() == [("work_order", "the order is being worked", "seen")], rows()


@test("a patient whose thirst DFHack set back was brought no water; one who drank was")
def _():
    def thirst(n):
        return {"thirst": {"list": [{"id": 7, "timer": n}], "new_deaths": 0}, "patient_water": {"list": []}, "dead": {"deaths": {"n": 0, "since_year": 257}}}
    ask = ({"type": "thirst_patient", "unit_id": 7}, {})
    with fort() as (play, rows):
        play(1, thirst(50315), ask)
        play(2, thirst(51540), ({"type": "patient_water", "units": [7]}, {"units": [{"id": 7, "watered": True, "thirst_before": 51555}]}))
        for d in range(3, 20):
            play(d, thirst(900))
        assert ("thirst_patient", "the patient's thirst fell", "never") in rows(), rows()
        assert ("patient_water", "the patient's thirst fell", "seen") in rows(), rows()
    with fort() as (play, rows):
        play(1, thirst(50315), ask)
        for d in range(2, 12):
            play(d, thirst(900))
        assert [v for _, _, v in rows()] == ["seen"], rows()


@test("a labour given and gone again is undone; that somebody did it before is no effect (fishing, five times in nine days)")
def _():
    def fish(n):
        return {"labor": {"jobs": {"fishing": {"doing": n}}}}
    ask = ({"type": "assign_labor", "job": "fishing", "count": 1}, {"assigned": ["Kadol"]})
    with fort() as (play, rows):
        play(1, fish(1), ask)
        play(2, fish(2))
        play(3, fish(1))
        play(4, fish(1))
        assert [v for _, _, v in rows()] == ["undone"], rows()
    with fort() as (play, rows):
        play(1, fish(1), ask)
        for d in range(2, 9):
            play(d, fish(1))
        assert [v for _, _, v in rows()] == ["never"], rows()
    with fort() as (play, rows):
        play(1, fish(1), ask)
        for d in range(2, 11):
            play(d, fish(2))
        assert [v for _, _, v in rows()] == ["seen"], rows()


@test("one setting, one last word: a crew sent home and taken on again four days later is not undone; another squad's routine is")
def _():
    def hall(*jobs):
        return {"show_halls": {"halls": [], "crew": [{"id": i, "job": j} for i, j in enumerate(jobs)]}}
    with fort() as (play, rows):
        play(1, hall("SmoothFloor"), ({"type": "hall_crew", "want": 0, "done": False}, {"crew": 0}))
        play(2, hall())
        play(3, hall())
        play(4, hall(), ({"type": "hall_crew", "want": 2, "days": 7}, {"crew": 2}))
        for d in range(5, 14):
            play(d, hall("SmoothFloor", "Eat"))
        assert [v for _, _, v in rows()] == ["seen", "seen"], rows()
    with fort() as (play, rows):
        def squads(a, b):
            return {"military": {"squads": [{"id": 1, "routine": a, "members": 9}, {"id": 2, "routine": b, "members": 9}]}}
        play(1, squads("Constant training", "Ready"), ({"type": "squad_routine", "squad_id": 1, "routine": "Ready"}, {}))
        play(2, squads("Ready", "Ready"), ({"type": "squad_routine", "squad_id": 2, "routine": "Off duty"}, {}))
        assert len([x for x in L._FORTS[play.key]["open"] if x["action"] == "squad_routine"]) >= 2


@test("bodies that crumbled or were let off the list were not carried off")
def _():
    def heap(n):
        return {"disposal": {"marked_dump": n}}
    ask = ({"type": "mark_dump", "bodies": True}, {"marked": 36})
    with fort() as (play, rows):
        play(1, heap(4), ask)
        play(2, heap(40), ({"type": "bodies_clear"}, {"rotted": 36, "unmarked": 0}))
        for d in range(3, 31):
            play(d, heap(4))
        assert ("mark_dump", "what was marked is carried off", "never") in rows(), rows()


@test("the first game's unjudged: goods carried, another drink, stone for the masons, an animal butchered")
def _():
    import effects
    by = effects.by_action(effects.load())

    def word(act, reply, before, now):
        (_, e, _), = effects.chosen(by[act], {"type": act}, {**OK, **reply}, "r")
        return e["check"](before, now, {"type": act}, {**OK, **reply})
    kinds = lambda a, b: {"supplies": {"drink_by_kind": {"PLUMP": a, "TAIL": b}}}  # noqa: E731
    assert word("farms_brew_kinds", {"named": 1}, kinds(977, 4), kinds(990, 4)) is False
    assert word("farms_brew_kinds", {"named": 1}, kinds(977, 4), kinds(960, 29)) is True and word("farms_brew_kinds", {"named": 1}, {}, {}) is None
    carry = lambda n, c: {"carry": {"waiting": n, "came": c}}  # noqa: E731
    assert word("carry_first", {"first": 3}, carry(42, 0), carry(44, 3)) and word("carry_first", {"first": 3}, carry(42, 0), carry(42, 0)) is False
    assert word("quarry", {"tiles": 1, "stone": "CARNELIAN"}, {"stone_use": {"usable": 0}}, {"stone_use": {"usable": 0}}) is False
    assert word("slaughter_one", {}, {"herd": {"tame": 24}}, {"herd": {"tame": 23}}) is True


@test("the works' mode with no work named has no work to show: only (0.118) that the bridge's switch stands")
def _():
    with fort() as (play, rows):
        play(1, {}, ({"type": "works_mode", "on": True, "first": []}, {}))
        assert [x["file"] for x in L._FORTS[play.key]["open"]] == ["ledger_118.py"]


@test("what the AI did itself outlives a restart, and a run ended after ten minutes loses at most two of them")
def _():
    with fort() as (play, rows):
        play(1, orders(), WEAVE)
        play(3, orders((1616, 2)), ({"type": "cancel_work_order", "order_id": 1616}, {"cancelled": True}))
        L.save(play.key)
        L._FORTS.pop(play.key)
        for d in range(4, 32):
            play(d, orders())
        assert ("work_order", "the order is being worked", "never") in rows(), rows()
    assert L.SAVE_S <= 120


@test("review: what a later day of an older save did is no witness; a superseded \"never\" stands on a partial report; a settled one takes no new ask")
def _():
    with fort() as (play, rows):
        play(50, orders((1616, 2)))
        play(100, orders((1616, 2)), ({"type": "cancel_work_order", "order_id": 1616}, {"cancelled": True}))
        play(50, orders(), WEAVE)                           # the older save
        play(51, orders((1616, 2)))
        play(52, orders())
        assert [r for r in rows() if r[0] == "work_order"] == [("work_order", "the order is being worked", "seen")], rows()

    def squad(r):
        return {"military": {"squads": [{"id": 1, "routine": r, "members": 9}]}}

    def ask(r):
        return {"type": "squad_routine", "squad_id": 1, "routine": r}, {}
    with fort() as (play, rows):
        play(1, squad("Constant training"), ask("Ready"))
        for d in (2, 3, 4):
            play(d, squad("Constant training"))
        s = {"date": {"year": 257, "tick": 5 * 1200}, "tier": "day", **squad("Constant training")}
        L.note_actions([(N(action=ask("Off duty")[0], rule="r"), dict(OK))], s, play.key, {})
        L.cycle(s, play.key, {})
        assert ("squad_routine", "never") in [(a, v) for a, _, v in rows()], rows()
    with fort() as (play, rows):
        play(1, squad("Constant training"), ask("Ready"))
        play(2, squad("Ready"), ask("Off duty"), ask("Ready"))
        live = [x for x in L._FORTS[play.key]["open"] if not x.get("past")]
        assert {x["at"] - L._FORTS[play.key]["day"] for x in live} == {0} and all(x["asked"] == 1 for x in live), live


if __name__ == "__main__":
    finish()
