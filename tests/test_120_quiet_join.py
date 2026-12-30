"""(0.120, package 2b) Quiet placement and mining on the made-up lands and the bridge's own Lua.

    python tests/test_120_quiet_join.py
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


def q(E, *, plan=(), **a):
    return E.lua.table_from({
        "on": True, "need": False, "mining": 0, "piece": 10,
        "plan": E.lua.table_from(list(plan)), **a,
    })


def read_beds(E, beds):
    rows = E.lua.table_from([E.lua.table_from(dict(x=x, y=y, z=z, w=1)) for x, y, z in beds])
    E.mod("ai-quiet").read_beds = E.lua.eval("function(t) return function() return t end end")(rows)
    return rows


def everywhere():
    return [(x, y, z) for z in (59, 57, 55) for x in range(30, 111, 4) for y in range(30, 111, 4)]


def section(E):
    return plain(E.mod("ai-quiet").section())


def settle(E):
    E.finish()
    E.work()
    E.inside(4)
    E.finish()


def world(z=59, *, check_still=False):
    E, _ = fort("flat")
    E.work()
    E.inside(4)
    a = {"shops": ["Masons", "Still", "Kitchen"]}
    if check_still:
        read_beds(E, everywhere())
        a["quiet"] = q(E)
    r = start(E, "workshops", **a)
    assert r["ok"], r
    if check_still:
        assert r.get("quiet") is None, r
    settle(E)
    floor = E.lua.table_from({"elevs": E.lua.table_from([z])})
    r = start(E, "bedrooms", rooms=12, room_size=3, floor=floor)
    assert r["ok"] and r["z"] == z, (z, r)
    settle(E)
    return E


def last_area(E):
    projects = plain(E.mod("ai-builder").load_projects())["list"]
    assert projects and projects[-1].get("area"), projects
    return projects[-1]["area"]


def bed_count(E, beds, area):
    return E.mod("ai-quiet").bed_count(beds, E.lua.table_from([E.lua.table_from(area)]))


def dining_storage(E, dining_args=None, storage_args=None):
    dining = plain(start(E, "dining", tables=10, **(dining_args or {})))
    assert dining["ok"], dining
    settle(E)
    storage = plain(start(E, "storage", piles=["food", "stone"], room_size=5, **(storage_args or {})))
    assert storage["ok"], storage
    return (dining, storage)


@cache
def baseline():
    # Both storage comparisons use the same placement.
    E = world()
    answers = dining_storage(E)
    area = last_area(E)
    record = section(E)
    assert all(r.get("quiet") is None for r in answers), answers
    assert record["n"] == 0, record
    assert not E.errors, E.errors
    return answers, area


@test("omitting quiet and switching it off give the same dining and storage placements")
def _():
    before, _ = baseline()
    E = world()
    off = {"quiet": E.lua.table_from({"on": False})}
    after = dining_storage(E, dining_args=off, storage_args=off)
    for old, new in zip(before, after):
        old_site = (old["z"], old["floor"]["arm"], old["floor"]["u"])
        new_site = (new["z"], new["floor"]["arm"], new["floor"]["u"])
        assert new_site == old_site and new.get("quiet") is None, (old, new)
    record = section(E)
    assert record["n"] == 0, record
    assert not E.errors, E.errors


@test("quiet storage moves to an area that costs fewer beds")
def _():
    _, old_area = baseline()
    E = world()
    # beds on the very ground it took in the fort without beds
    beds = read_beds(E, [(x, y, 59) for x in range(old_area["x1"], old_area["x2"] + 1, 3) for y in range(old_area["y1"], old_area["y2"] + 1, 3)])
    (_, r) = dining_storage(E, storage_args={"quiet": q(E)})
    new_area = last_area(E)
    before = bed_count(E, beds, old_area)
    after = bed_count(E, beds, new_area)
    assert after < before, (after, before, new_area, old_area, r)
    assert not E.errors, E.errors


@test("storage is placed and recorded even above the quiet tolerance")
def _():
    E = world()
    read_beds(E, everywhere())
    r = plain(start(E, "storage", piles=["food", "stone"], room_size=5, quiet=q(E)))
    assert r["ok"] and r.get("quiet") and r["quiet"]["points"] > 2, r
    record = section(E)
    assert record["n"] == 1 and record["last"][0]["kind"] == "storage", record
    assert not E.errors, E.errors


@test("workshops with a Still and urgent storage bypass quiet weighing")
def _():
    E = world(check_still=True)
    r = plain(start(E, "storage", piles=["food", "stone"], room_size=5, urgent=True, quiet=q(E)))
    assert r["ok"] and r.get("quiet") is None, r
    assert not E.errors, E.errors


@test("bedless bedrooms bypass quiet weighing and ordinary bedrooms get weighed or cost zero")
def _():
    E = world()
    beds = read_beds(E, everywhere())
    r = plain(start(E, "bedrooms", rooms=12, room_size=3, quiet=q(E, bedless=True)))
    assert r["ok"] and r.get("quiet") is None, r
    settle(E)
    r = plain(start(E, "bedrooms", rooms=12, room_size=3, quiet=q(E, bedless=False)))
    assert r["ok"], r
    report = r.get("quiet")
    if report is None:
        area = last_area(E)
        points = bed_count(E, beds, area)
        assert points == 0, (points, area, r)
    else:
        assert report["looked"] >= 1, r
    assert not E.errors, E.errors


def ore(E, x1, y1, x2, y2, z=56):
    flags = dict(mat="MINERAL", ore=True, hidden=True, sub=True, outside=False, light=False)
    for x in range(x1, x2 + 1):
        for y in range(y1, y2 + 1):
            E.W.set(x, y, z, "WALL", E.lua.table_from(flags))


def lay(E, beds):
    flags = dict(hidden=False, mat="STONE", sub=True, outside=False, light=False)
    for x in range(52, 70):
        E.W.set(x, 70, 56, "FLOOR", E.lua.table_from(flags))
    ore(E, 40, 58, 56, 82)
    # Restore the drift where the vein crosses it.
    for x in range(52, 57):
        E.W.set(x, 70, 56, "FLOOR", E.lua.table_from(dict(flags, ore=False)))
    E.work()
    read_beds(E, beds)


def mine(orders, beds=(), quiet=None):
    E = world(56)
    lay(E, beds)
    a = {"metal": "IRON", "count": 40}
    if quiet is not None:
        a["quiet"] = q(E, **quiet)
    tiles = []
    for _ in range(orders):
        r = plain(E.act("mine_ore", **a))
        tiles.append(r.get("tiles") or r.get("error"))
        E.work(3)
    opened = sum(E.W.peek(x, y, 56).shape == "FLOOR" for x in range(38, 60) for y in range(55, 86))
    return tiles, opened, section(E), E.errors


@test("beds beside the vein shorten a mining order and leave fewer open tiles")
def _():
    beds = [(50 + i, 66, 58) for i in range(8)]
    before, before_open, _, before_errors = mine(10, beds=beds)
    after, after_open, record, after_errors = mine(10, beds=beds, quiet={})
    # Four orders is a guess for the end of the drift from the probe.
    assert any(isinstance(n, int) and 0 < n <= 10 for n in after[4:]), (before, after)
    assert after_open < before_open, (after_open, before_open, after, before)
    assert record["n"] > 0, record
    assert not before_errors and not after_errors, (before_errors, after_errors)


@test("a planned level limits mining unless the ore is needed")
def _():
    planned, planned_open, _, planned_errors = mine(12, quiet={"plan": [56]})
    needed, needed_open, _, needed_errors = mine(12, quiet={"plan": [56], "need": True})
    assert planned_open < needed_open, (planned_open, needed_open, planned, needed)
    assert not planned_errors and not needed_errors, (planned_errors, needed_errors)


if __name__ == "__main__":
    sys.exit(finish())
