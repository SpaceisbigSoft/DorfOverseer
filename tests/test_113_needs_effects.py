"""(0.113 needs, 3.9) Promises that could not be kept, or were kept and not seen: the ledgers of B y257 (0.111, 279 days alone;
effects.jsonl). Each case is one of its rows, with the answer the bridge gave.

    python tests/test_113_needs_effects.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
import effects  # noqa: E402

PACKS = effects.load()
BY = effects.by_action(PACKS)


def follow(action, answer, **kw):
    """The checks that follow this action, by file."""
    return {q["file"]: e for q, e, _ in effects.chosen(BY[action["type"]], action, answer, kw.get("rule"))}


@test("a level that goes on to its engraving is built (7 of 13 'never'); one still furnished is not")
def _():
    a, r = {"type": "finish_project", "project_id": 93}, {"ok": True, "phase": "decorate", "project_id": 93}
    chk = follow(a, r)["report_base.py"]["check"]
    now = lambda ph: {"registry": [{"id": 93, "phase": ph}]}  # noqa: E731
    assert chk({}, now("decorate"), a, r) and chk({}, now("done"), a, r) and chk({}, now("furnish"), a, r) is False
    assert chk({}, now("decorate"), a, {**r, "phase": "done"}) is False


@test("the seal promises walls only where one goes (6 of 6 'never'): B's three doors promise none, a lock alone does")
def _():
    a = {"type": "seal_keep", "on": True}
    doors = [{"door": 848, "state": "built"}, {"door": 1436, "state": "round"}, {"door": 1458, "state": "stairs"}]
    assert set(follow(a, {"doors": doors, "placed": 0})) == {"ledger_118.py"}      # (0.118: only that the keeping is on)
    r = {"doors": doors + [{"door": 7, "state": "lock"}], "placed": 0}
    chk = follow(a, r)["beasts_seal_proof.py"]["check"]
    now = lambda st: {"seal_walls": {"sealed": True, "rows": doors + [{"door": 7, "state": st}]}}  # noqa: E731
    assert chk({}, now("walled"), a, r) is True and chk({}, now("walling"), a, r) is False
    assert follow({"type": "seal_keep", "on": False}, {})


@test("potash that fed nothing, a muster of 16 seconds, a ban the bridge cut short: nothing promised")
def _():
    assert not follow({"type": "potash_done"}, {"fed": False}) and follow({"type": "potash_done"}, {"fed": True})
    st = {"type": "squad_station", "squad_id": 203, "x": 1, "y": 1, "z": 1}
    assert "report_base.py" not in follow({**st, "what": "the muster"}, {"ok": True}) and "report_base.py" in follow(st, {"ok": True})
    k = {"type": "kitchen_cheap", "ban": True}
    assert not follow(k, {"short": True, "lifted": 57, "kept": 11}) and follow(k, {"kept": 11})


@test("squads posted before the shelter are at their post by their order, not by hiding")
def _():
    a = {"type": "shelter_squads", "squads": [200, 214], "station": {"x": 1, "y": 2, "z": 3}}
    chk = follow(a, {"ok": True})["report_base.py"]["check"]
    now = lambda n: {"military": {"squads": [{"id": 200, "members": 5, "ai_orders": n, "stationed": n or None}, {"id": 214, "members": 0, "ai_orders": 0}]}}  # noqa: E731
    assert chk({}, now(1), a, {}) is True and chk({}, now(0), a, {}) is False and chk({}, {}, a, {}) is None


@test("gems set into crafts are read by the gems, never by the order the AI itself ends")
def _():
    a, r = {"type": "work_order", "recipe": "encrust_goods", "amount": 2}, {"ok": True, "order_id": 1769}
    got = follow(a, r)
    assert "report_base.py" not in got, got
    chk = got["orders_3_1.py"]["check"]
    assert chk({"order_life": {"gems_set": 5}}, {"order_life": {"gems_set": 7}}, a, r) is True
    assert chk({"order_life": {"gems_set": 5}}, {"order_life": {"gems_set": 5}}, a, r) is False
    assert "report_base.py" in follow({**a, "recipe": "stone_door"}, r)


@test("an order put first is kept as soon as somebody is at it (15 of 58 'late')")
def _():
    a, r = {"type": "orders_first", "orders": [1686]}, {"first": 1}
    chk = follow(a, r)["report_second.py"]["check"]
    o = {"id": 1686, "amount_left": 1, "jobs": {"n": 1, "working": 0}}
    assert chk({"orders": [o]}, {"orders": [o]}, a, r) is False
    assert chk({"orders": [o]}, {"orders": [{**o, "jobs": {"n": 1, "working": 1}}]}, a, r) is True
    assert chk({"orders": [o]}, {"orders": [], "_since": {"cancelled": {1686}}}, a, r) is False


@test("the gear put back is read by its own kinds: 20 shoes on no list hid the weapons; B's report")
def _():
    a, r = {"type": "free_stray_gear"}, {"freed": 4, "by_kind": {"WEAPON": 4}}
    chk = follow(a, r)["report_second.py"]["check"]
    gear = lambda w: {"military": {"gear": {"stray": {"n": 26 + w, "orphan": [], "unlisted": {"SHOES": 26, **({"WEAPON": w} if w else {})}}}}}  # noqa: E731
    assert chk(gear(4), gear(0), a, r) is True and chk(gear(4), gear(4), a, r) is False and chk({}, {}, a, r) is None


@test("bodies marked day by day are one promise: what was carried off counts against all that was marked")
def _():
    a, r = {"type": "mark_dump"}, {"marked": 20}
    e = follow(a, r)["report_base.py"]
    assert e["adds"] is True
    now = lambda n: {"disposal": {"marked_dump": n}, "_since": {"cancelled": set(), "reset": set(), "crumbled": 0}}  # noqa: E731
    assert e["check"](now(3), now(5), {**a, "count": 27}, r) is True and e["check"](now(3), now(30), {**a, "count": 27}, r) is False
    import effect_ledger as L
    assert L._count(a, r) == 20


@test("the ledger: what the brain itself puts into the report while planning is there at the next look (order_life was never measured)")
def _():
    import effect_ledger as L
    import test_110_report_ledger as R
    with R.ledger(R.GOOD) as (play, rows):
        def day(d, act=None, **own):
            s = R.report(d)
            L.cycle(s, play.key, {})
            s.update(own)                              # (the planning)
            L.note_actions([(NS(action={"type": act}, rule="r"), {"ok": True})] if act else [], s, play.key, {})
        day(1, x=1)
        day(2, "grow", x=2)
        assert [r["m"] for r in rows("day")][-1] == {"t0_x.py": {"x now": 1.0}}, rows("day")
        day(3, x=4)                                    # x of day 2 is from the very plan that asked: no witness
        assert not rows()
        for d in range(4, 9):
            day(d, x=4)
        assert R.verdicts(rows) == ["seen"], rows()


@test("the terms of the trade are told anew each day: the last word counts")
def _():
    import effect_ledger as L
    f = {"open": [{"action": "trade_terms", "target": "a", "a": {}, "took": None, "back": 0, "told": False, "no": None, "e": {"within_days": 1}}]}
    L._supersede(f, {"type": "trade_terms", "meals": 25}, "b")
    assert f["open"] == []


@test("one piece nobody comes for is put first three times, then left with its reason; the others go on without it")
def _():
    from test_110_dig_finished import ask, state
    from features import f_finished as F
    row = {"days": 20, "e": 42, "id": 1403, "kind": "Well", "reach": True, "x": 68, "y": 123, "z": 171}
    new = {**row, "id": 1420, "kind": "Statue", "days": 12}
    m, now, asked = None, 10 ** 8, []
    for i in range(5):
        s = state(built_watch={"n": 1, "list": [{**row, "days": 20 + 8 * i}] + ([dict(new)] if i >= 3 else []), "done": 1})
        acts, notes, m = ask(s, m, now)
        for a in acts:
            F.record(a, {"ok": True}, m, now)
            asked.append(a["ids"])
        now += 8 * 1200
    assert asked == [[1403]] * 3 + [[1420]] * 2, asked
    assert any("Well at x68 y123" in n and "not asked again" in n for n in notes), notes


if __name__ == "__main__":
    finish()
