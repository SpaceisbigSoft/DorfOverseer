from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

# Exercise the bridge's hall forms and widening on a made-up embark.
from functools import cache  # noqa: E402

import embark_world as EW  # noqa: E402
import habits  # noqa: E402

DIRS = ["west", "east", "north", "south"]
FLOORS_KEY = "ai-overseer/floors"


def first_answer(result):
    return result[0] if isinstance(result, tuple) else result


def fort():
    E = EW.Embark("flat")
    result = first_answer(E.act("found_fort"))
    assert result["ok"], result
    return E


def start(E, kind, **args):
    for _ in range(300):
        result = first_answer(E.act("start_project", kind=kind, **args))
        if not any(result.get(key) for key in ("searching", "looking", "again")):
            return result
        E.W.tick(30)
    raise AssertionError(result)


def finish_level(E):
    E.finish()
    E.work()
    E.inside(4)
    E.finish()


def homes_fort():
    E = fort()
    E.work()
    E.inside(4)
    result = start(E, "workshops", shops=["Masons"])
    assert result["ok"], result
    finish_level(E)
    return E, {"elevs": [result["elevation"] - 1], "tag": "homes", "zone": "any", "run_max": 30, "dirs": DIRS}


def habit_hint(base, who, *, forms):
    hint = dict(base, habit=habits.of(who, "fort", DIRS))
    hint.pop("run_max")
    if forms:
        hint["forms"] = True
    return hint


def start_bedrooms(E, hint):
    result = start(E, "bedrooms", rooms=12, room_size=3, floor=hint)
    assert result["ok"] and result.get("floor"), result
    floor = result["floor"]
    assert result["elevation"] == floor["elevation"] == hint["elevs"][0], result
    return floor


def complete_bedrooms(E, hint):
    floor = start_bedrooms(E, hint)
    finish_level(E)
    return floor


def saved_floor(E, floor):
    saved = EW.plain(E.mod("ai-util").site_get(FLOORS_KEY, E.lua.table_from({})))
    matches = [row for row in saved["floors"] if row["id"] == floor["id"]]
    assert len(matches) == 1, (floor, saved)
    record = matches[0]
    assert record["z"] + E.mod("ai-builder").OFFSET == floor["elevation"], (floor, record)
    return record


def projects(E):
    rows = EW.plain(E.mod("ai-builder").load_projects())["list"]
    return {row["id"]: row for row in rows}


def new_bedrooms_project(E, previous):
    added = [row for pid, row in projects(E).items() if pid not in previous and row["kind"] == "bedrooms"]
    assert len(added) == 1, added
    assert added[0]["phase"] == "dig", added[0]
    return added[0]["id"]


def end_project(E, action, project_id):
    result = first_answer(E.act(action, project_id=project_id))
    assert result["ok"], result


def run_by_id(record, run_id):
    return next(run for run in record["runs"] if run["id"] == run_id)


def position(record, run, u, v):
    stair = record["stair"]
    dx, dy = run["dx"], run["dy"]
    x = stair["x"] + run["ox"] + u * dx - v * dy
    y = stair["y"] + run["oy"] + u * dy + v * dx
    return x, y, record["z"]


def run_columns(run):
    first = 3 if run.get("node") == 5 else 2
    return range(first, first + run["len"])


def slot_columns(slot):
    return range(slot["u"], slot["u"] + slot["w"])


def gate_columns(slot):
    gate = slot["gate"]
    if isinstance(gate, list):
        a, b = gate[:2]
    else:
        a, b = gate.get("a", gate.get(1)), gate.get("b", gate.get(2))
    assert a <= b, slot
    return range(a, b + 1)


def check_shape(E, pos, expected):
    actual = E.W.peek(*pos).shape
    assert actual == expected, (pos, expected, actual)


def check_hall(E, record, run, openings):
    columns = run_columns(run)
    assert columns, run
    for u in columns:
        for v in range(-2, 3):
            expected = "FLOOR" if abs(v) <= 1 or (u, v) in openings else "WALL"
            check_shape(E, position(record, run, u, v), expected)


def check_plain_hall(E, floor):
    record = saved_floor(E, floor)
    assert "form" not in floor, floor
    assert record["runs"] and record["slots"], record
    assert all("half" not in run and "shoulder" not in run for run in record["runs"]), record["runs"]
    assert all("gate" not in slot for slot in record["slots"]), record["slots"]

    first = record["runs"][0]
    openings = set()
    for slot in record["slots"]:
        run = run_by_id(record, slot["run"])
        assert slot["side"] in (-1, 1), slot
        v = 2 * slot["side"]
        doors = [u for u in slot_columns(slot) if E.W.peek(*position(record, run, u, v)).shape == "FLOOR"]
        assert len(doors) == 1, (slot, doors)
        if run["id"] == first["id"]:
            openings.add((doors[0], v))
    check_hall(E, record, first, openings)


def marked_tiles(E, z=None):
    return {(t.x, t.y, t.z) for t in E.W.marked().values() if z is None or t.z == z}


def is_designated(E, pos):
    tile = E.W.peek(*pos)
    return bool(tile.designated or (tile.dig or 0))


def widen(E, floor, **args):
    return first_answer(E.act("widen_hall", floor=floor["id"], **args))


def hall_tiles(E, work):
    project = projects(E)[work["project_id"]]
    assert (project["stair_work"], project["kind"]) == ("hall", "way_in"), project
    tiles = {(tile["x"], tile["y"], tile["z"]) for tile in project["gallery"]}
    assert len(tiles) == work["tiles"] > 0, (work, project)
    for pos in tiles:
        check_shape(E, pos, "WALL")
        assert is_designated(E, pos), pos
    return tiles


def finish_hall(E, work, tiles):
    E.work()
    for pos in tiles:
        check_shape(E, pos, "FLOOR")
        assert not is_designated(E, pos), pos
    end_project(E, "finish_project", work["project_id"])


def merchant_homes(*, forms):
    E, base = homes_fort()
    return E, habit_hint(base, "trade", forms=forms)


@cache
def merchant_baseline(forms):
    E, hint = merchant_homes(forms=forms)
    return E, hint, complete_bedrooms(E, hint)


@test("a Merchant street starts with a three-wide core and gated shoulders")
def _():
    E, _, floor = merchant_baseline(True)
    assert floor["form"] == "street", floor
    record = saved_floor(E, floor)
    run = record["runs"][0]
    assert run["half"] == 2 and run["shoulder"] is True, run
    assert record["slots"] and all(slot.get("gate") for slot in record["slots"]), record["slots"]
    openings = {
        (u, 2 * slot["side"])
        for slot in record["slots"] if slot["run"] == run["id"]
        for u in gate_columns(slot)
    }
    assert openings, run
    check_hall(E, record, run, openings)


@test("the Merchant habit without forms digs a three-wide hall with doors")
def _():
    E, _, floor = merchant_baseline(False)
    check_plain_hall(E, floor)


@test("widen_hall previews without changes and advances after bridge completion")
def _():
    E, _, floor = merchant_baseline(True)
    record = saved_floor(E, floor)
    before_marks = marked_tiles(E)
    before_projects = projects(E)

    preview = widen(E, floor, dry_run=True)
    assert preview["ok"] and preview["dry_run"] is True and preview["tiles"] > 0, preview
    assert marked_tiles(E) == before_marks
    assert projects(E) == before_projects
    assert saved_floor(E, floor) == record

    work = widen(E, floor)
    assert work["ok"] and work["what"] == "shoulder" and work["tiles"] > 0, work
    for field in ("run", "what", "from", "to", "tiles"):
        assert work[field] == preview[field], (preview, work)
    tiles = hall_tiles(E, work)
    assert marked_tiles(E) - before_marks == tiles

    waiting = widen(E, floor)
    assert waiting["ok"] is False and waiting["waiting"] is True, waiting

    finish_hall(E, work, tiles)
    updated = saved_floor(E, floor)
    run = run_by_id(updated, work["run"])
    assert run["id"] == record["runs"][0]["id"], run
    assert run["wide_to"] == work["to"], (run, work)
    for v in (-2, 2):
        check_shape(E, position(updated, run, 2, v), "WALL")

    following = widen(E, floor)
    assert following["ok"] and following["run"] == run["id"], following
    assert following["from"] == run["wide_to"] + 1, (run, following)


@test("widening beside an open bedrooms project leaves the room walls intact")
def _():
    E, hint = merchant_homes(forms=True)
    first = complete_bedrooms(E, hint)
    previous = projects(E)
    second = start_bedrooms(E, hint)
    assert second["id"] == first["id"] and second["new_floor"] is False, second
    bedrooms_id = new_bedrooms_project(E, previous)
    record = saved_floor(E, second)
    assert marked_tiles(E, record["z"]), second

    work = widen(E, second)
    assert work["ok"], work
    finish_hall(E, work, hall_tiles(E, work))
    remaining = marked_tiles(E)
    assert not remaining, remaining
    finish_level(E)
    assert projects(E)[bedrooms_id]["phase"] == "done", bedrooms_id

    record = saved_floor(E, second)
    assert record["slots"], record
    for slot in record["slots"]:
        run = run_by_id(record, slot["run"])
        assert slot["side"] in (-1, 1), slot
        gates = gate_columns(slot)
        for u in slot_columns(slot):
            expected = "FLOOR" if u in gates else "WALL"
            check_shape(E, position(record, run, u, 3 * slot["side"]), expected)
    assert not E.errors, E.errors


@test("cancelling an undug street releases its run and allows a wide retry")
def _():
    E, hint = merchant_homes(forms=True)
    previous = projects(E)
    floor = start_bedrooms(E, hint)
    project_id = new_bedrooms_project(E, previous)
    record = saved_floor(E, floor)
    run = record["runs"][0]
    assert run["half"] == 2 and run["shoulder"] is True, run
    before = marked_tiles(E, record["z"])
    assert before, record

    end_project(E, "cancel_project", project_id)
    released = run_by_id(saved_floor(E, floor), run["id"])
    assert released["closed"] == "released" and released["half"] == 2, released
    assert not marked_tiles(E, record["z"])
    assert all(not is_designated(E, pos) for pos in before)

    retry = start_bedrooms(E, hint)
    assert retry["id"] == floor["id"] and retry["form"] == "street", retry
    runs = saved_floor(E, retry)["runs"]
    assert any(run.get("closed") != "released" and run.get("half") == 2 and run.get("shoulder") is True
               for run in runs), runs


@cache
def open_street_work():
    E, hint = merchant_homes(forms=True)
    floor = complete_bedrooms(E, hint)
    before_marks = marked_tiles(E)
    due = EW.plain(E.mod("ai-builder").halls_wide_row())
    work = widen(E, floor)
    assert work["ok"] and work["what"] == "shoulder", work
    return E, floor, before_marks, due, work


@test("the widening report shows due shoulders and flags open hall work")
def _():
    E, floor, _, due, work = open_street_work()
    assert due["due"] > 0 and due["what"] == "shoulder", due
    assert due["elevation"] == floor["elevation"] == work["elevation"], (due, floor, work)
    assert not due.get("under_way"), due
    row = EW.plain(E.mod("ai-builder").halls_wide_row())
    assert row["under_way"] is True, row


@test("cancelling undug shoulder work clears its marks and allows another try")
def _():
    E, floor, before_marks, _, work = open_street_work()
    tiles = hall_tiles(E, work)
    end_project(E, "cancel_project", work["project_id"])

    run = run_by_id(saved_floor(E, floor), work["run"])
    assert run["wide_tries"] == 1 and "wide_to" not in run, run
    assert marked_tiles(E) == before_marks
    for pos in tiles:
        check_shape(E, pos, "WALL")
        assert not is_designated(E, pos), pos

    retry = widen(E, floor)
    assert retry["ok"] and retry["tiles"] > 0, retry
    assert (retry["run"], retry["from"]) == (work["run"], work["from"]), (work, retry)


@test("later forms leave existing three-wide floors unchanged")
def _():
    E, hint, first = merchant_baseline(False)
    second = complete_bedrooms(E, dict(hint, forms=True))
    assert second["id"] == first["id"] and second["new_floor"] is False, second
    check_plain_hall(E, second)
    result = widen(E, second)
    assert result["ok"] is False and result["rejected"] is True, result
    assert result["error"] == "no hall is left to widen", result

    E, base = homes_fort()
    first = complete_bedrooms(E, base)
    assert "habit" not in saved_floor(E, first), first
    second = complete_bedrooms(E, habit_hint(base, "trade", forms=True))
    assert second["id"] == first["id"] and second["new_floor"] is False, second
    assert "habit" not in second and "habit" not in saved_floor(E, second), second
    check_plain_hall(E, second)
    result = widen(E, second)
    assert result["ok"] is False and result["rejected"] is True, result
    assert result["error"] == "no hall is left to widen", result


@test("a Garden court widens its ring and records bridge completion")
def _():
    E, base = homes_fort()
    hint = habit_hint(base, "life", forms=True)
    levels = [complete_bedrooms(E, hint) for _ in range(3)]
    floor = levels[0]
    assert all(level["id"] == floor["id"] for level in levels), levels
    record = saved_floor(E, floor)
    courts = {run["id"]: run for run in record["runs"] if run.get("court") == 7}
    assert courts, ("three Garden bedrooms levels produced no court 7", record["runs"])

    work = widen(E, floor)
    assert work["ok"] and work["what"] == "court" and work["run"] in courts, work
    run = courts[work["run"]]
    ring = {
        position(record, run, u, v)
        for u in range(-3, 4)
        for v in range(-3, 4)
        if (abs(u) == 3) != (abs(v) == 3)
    }
    tiles = hall_tiles(E, work)
    assert tiles <= ring, (tiles - ring, run)
    finish_hall(E, work, tiles)
    updated = run_by_id(saved_floor(E, floor), work["run"])
    assert updated["court_dug"] is True, updated


if __name__ == "__main__":
    sys.exit(finish())
