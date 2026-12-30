"""(0.120) Workshop and storage placement on the made-up lands and the bridge's own Lua.

    python tests/test_120_work_join.py
"""
from __future__ import annotations

import sys
from functools import cache

from harness import finish, need_lua, test

need_lua()
import embark_world as EW  # noqa: E402


def fort(land="flat", **how):
    E = EW.Embark(land)
    r = E.act("found_fort", wide=True, **how)
    r = r[0] if isinstance(r, tuple) else r
    assert r["ok"], r
    return E, r


def start(E, kind, **a):
    for _ in range(300):
        r = E.act("start_project", kind=kind, **a)
        r = r[0] if isinstance(r, tuple) else r
        if not any(r.get(k) for k in ("searching", "looking", "again")):
            return r
        E.W.tick(30)
    return r


def plain(r):
    return EW.plain(r[0] if isinstance(r, tuple) else r)


def settle(E):
    E.finish()
    E.work()
    E.inside(4)
    E.finish()


def ready_fort():
    E, _ = fort()
    E.work()
    E.inside(4)
    return E


def work(E, *, loads=None, **options):
    settings = {"on": True, "level": 4, "limit": 60, "pull": 1, "serve": 200, **options}
    if loads is not None:
        settings["loads"] = E.lua.table_from(loads)
    return E.lua.table_from(settings)


def floor(E, *elevs):
    return E.lua.table_from({"elevs": E.lua.table_from(list(elevs))})


def place(E, kind, **a):
    r = plain(start(E, kind, **a))
    assert isinstance(r, dict) and r.get("ok"), r
    return r


def placement(r):
    f = r.get("floor") or {}
    assert isinstance(f, dict), r
    return r.get("z"), f.get("arm"), f.get("u")


def work_result(r):
    result = r.get("work")
    assert isinstance(result, dict) and result, r
    return result


def workshop_fort(*, score_first=False):
    E = ready_fort()
    options = {"work": work(E)} if score_first else {}
    r = place(E, "workshops", shops=["Masons", "Still", "Kitchen"], floor=floor(E, 59), **options)
    assert r.get("z") == 59, r
    settle(E)
    return E, r


def second_level(E, **options):
    return place(E, "storage", piles=["food", "stone", "wood"], room_size=7, floor=floor(E, 57, 59), **options)


@cache
def scored_storage():
    # Settled stockpiles can also serve the work_steps test.
    E, first = workshop_fort(score_first=True)
    storage = second_level(E, work=work(E, level=20))
    settle(E)
    return E, first, storage


def probe_orders(E, **options):
    orders = (
        ("workshops", {"shops": ["Masons", "Still", "Kitchen"]}),
        ("storage", {"piles": ["food", "stone", "wood"], "room_size": 7}),
        ("dining", {"tables": 10}),
        ("workshops", {"shops": ["Carpenters", "Craftsdwarfs", "Smelter"]}),
        ("storage", {"piles": ["bars_blocks", "finished_goods"], "room_size": 7}),
        ("workshops", {"shops": ["Kitchen"]}),
    )
    answers = []
    for kind, args in orders:
        answers.append(place(E, kind, **args, **options))
        settle(E)
    return answers


@test("switching work off preserves all six placements")
def _():
    before_fort = ready_fort()
    before = probe_orders(before_fort)
    off_fort = ready_fort()
    off = probe_orders(off_fort, work=off_fort.lua.table_from({"on": False}))

    for a, b in zip(before, off):
        assert "work" not in a and "work" not in b, (a, b)
        assert placement(a) == placement(b), (a, b)
    for E in (before_fort, off_fort):
        assert not E.errors, E.errors


@test("the first workshop has no trip and the next storage has steps within the limit")
def _():
    E, first, storage = scored_storage()
    assert "work" not in first, first
    result = work_result(storage)
    steps = result.get("steps")
    assert type(steps) in (int, float) and steps > 0 and not result.get("over"), storage
    assert not E.errors, E.errors


@test("a level cost of 20 moves storage to the standing shops' elevation")
def _():
    before_fort, _ = workshop_fort()
    before = second_level(before_fort)
    scored_fort, _, scored = scored_storage()

    assert before.get("z") == 57 and scored.get("z") == 59, (before, scored)
    work_result(scored)
    for E in (before_fort, scored_fort):
        assert not E.errors, E.errors


def storage_with_pull(pull):
    E, _ = workshop_fort()
    # Guess the load key from the shop name reported by work_steps.
    r = second_level(E, work=work(E, level=20, pull=pull, loads={"Masons": 2}))
    return E, r


@test("with a Masons load factor, higher pull gives at least as much weighed work")
def _():
    low_fort, low = storage_with_pull(0.5)
    high_fort, high = storage_with_pull(2)
    low_weighed = work_result(low).get("weighed")
    high_weighed = work_result(high).get("weighed")

    assert type(low_weighed) in (int, float) and type(high_weighed) in (int, float), (low, high)
    assert high_weighed >= low_weighed, (low, high)
    for E in (low_fort, high_fort):
        assert not E.errors, E.errors


@test("urgent storage ignores work and preserves its placement")
def _():
    before_fort, _ = workshop_fort()
    before = second_level(before_fort, urgent=True)
    scored_fort, _ = workshop_fort()
    urgent = second_level(scored_fort, urgent=True, work=work(scored_fort, level=20))

    assert "work" not in urgent, urgent
    assert placement(urgent) == placement(before), (before, urgent)
    for E in (before_fort, scored_fort):
        assert not E.errors, E.errors


@test("work_steps reports whole stone hauling steps and leaves looked alone on a dry run")
def _():
    E, _, _ = scored_storage()
    builder = E.mod("ai-builder")
    before = plain(builder.work_places_report()) or {}
    dry = plain(E.act("work_steps", level=4, limit=60, dry_run=True))
    after_dry = plain(builder.work_places_report()) or {}
    assert before.get("looked") == after_dry.get("looked"), (before, dry, after_dry)

    r = plain(E.act("work_steps", level=4, limit=60))
    assert isinstance(r, dict) and r.get("ok"), r
    rows = r.get("pairs") or []
    assert isinstance(rows, (list, dict)), r
    pairs = list(rows.values() if isinstance(rows, dict) else rows)
    assert all(isinstance(pair, dict) for pair in pairs), r
    masons = [pair for pair in pairs if pair.get("shop") == "Masons"]
    assert masons, r
    for pair in masons:
        steps = pair.get("steps")
        assert pair.get("flag") == "stone", r
        assert type(steps) in (int, float) and 1 <= steps <= 120 and steps == int(steps), r

    report = plain(builder.work_places_report())
    assert isinstance(report, dict) and report.get("n") == len(pairs), (r, report)
    assert not E.errors, E.errors


@test("a kitchen near a standing food store and dining hall has fewer than 60 work steps")
def _():
    E = ready_fort()
    place(E, "storage", piles=["food"], room_size=7)
    settle(E)
    place(E, "dining", tables=10)
    settle(E)
    kitchen = place(E, "workshops", shops=["Kitchen"], work=work(E))

    steps = work_result(kitchen).get("steps")
    assert type(steps) in (int, float) and steps < 60, kitchen
    assert not E.errors, E.errors


@test("forts of different types still place their shops and stores differently with the walks weighed")
def _():
    orders = (
        ("workshops", {"shops": ["Masons", "Still", "Kitchen"]}),
        ("storage", {"piles": ["food", "stone"], "room_size": 7}),
        ("workshops", {"shops": ["Carpenters", "Craftsdwarfs"]}),
        ("storage", {"piles": ["wood", "furniture"], "room_size": 7}),
    )
    placements = []
    for elevs, dirs, run_max, arms_max, pull in (
        ([58, 57, 59], ["north"], 20, 2, 1.4),
        ([59, 58, 57], ["east", "west"], 48, 4, 2),
    ):
        E = ready_fort()
        hint = E.lua.table_from({
            "elevs": E.lua.table_from(elevs),
            "dirs": E.lua.table_from(dirs),
            "run_max": run_max,
            "arms_max": arms_max,
        })
        settings = work(E, pull=pull)
        answers = []
        for kind, args in orders:
            r = place(E, kind, **args, floor=hint, work=settings)
            answers.append(placement(r))
            settle(E)
        assert not E.errors, E.errors
        placements.append(answers)

    war_hold, merchant_city = placements
    assert sum(a != b for a, b in zip(war_hold, merchant_city)) >= 2, (war_hold, merchant_city)


if __name__ == "__main__":
    sys.exit(finish())
