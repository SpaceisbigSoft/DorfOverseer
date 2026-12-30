from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

import json  # noqa: E402

from habit_events import KEEP_DAYS, bend, clean, facts, lean, look, used  # noqa: E402


def _state(*, pop=100, followers=0, wounded=0, ore=100, exported=100, floor=None):
    return {
        "dwarves": {"total": pop, "needs_medical_care": wounded},
        "needs": {"worship": {"god": followers}},
        "industry": {"ores": {"iron": {"tiles": ore}}},
        "wealth": {"exported": exported},
        "floors": {"last": floor},
    }


@test("The first look records existing conditions without opening events")
def first_look():
    rec = {}
    state = _state(pop=500, followers=400, wounded=90, ore=12, exported=10000, floor={"ok": False, "why": "Aquifer"})
    assert look(rec, state, {"citizen_deaths": 30, "sieges": 9}, 17) == []
    assert rec["open"] == []
    assert rec["seen"]["sieges"] == 9
    assert rec["seen"]["wet"] == 1
    assert rec["seen"]["ore_top"] == 12
    assert rec["at"] == rec["year_at"] == 17


@test("Eight newcomers open a bedroom or dining event")
def migrants():
    rec = {}
    assert look(rec, _state(), {}, 0) == []
    assert look(rec, _state(pop=107), {}, 1) == []
    assert look(rec, _state(pop=108), {}, 2) == ["migrants"]
    assert rec["seen"]["pop"] == 108
    assert lean(rec, "dining")["hall"] == {"arms_more": 1}


@test("Followers must reach both limits and fall below half to rearm")
def followers():
    rec = {}
    look(rec, _state(followers=29), {}, 0)
    assert look(rec, _state(followers=29), {}, 1) == []
    assert look(rec, _state(followers=30), {}, 2) == ["followers"]
    assert used(rec, lean(rec, "library")["id"])
    assert look(rec, _state(followers=15), {}, 3) == []
    assert look(rec, _state(followers=30), {}, 4) == []
    assert look(rec, _state(followers=14), {}, 5) == []
    assert look(rec, _state(pop=20, followers=7), {}, 6) == []
    assert look(rec, _state(pop=20, followers=8), {}, 7) == ["followers"]


@test("Three deaths open a memorial or tombs event")
def fallen():
    rec = {}
    look(rec, {}, {"citizen_deaths": 10}, 0)
    assert look(rec, {}, {"citizen_deaths": 12}, 1) == []
    assert look(rec, {}, {"citizen_deaths": 13}, 2) == ["fallen"]
    assert rec["seen"]["dead"] == 13
    assert lean(rec, "tombs")["role"] == "guard"


@test("One additional siege opens a storage event with the total")
def siege():
    rec = {}
    look(rec, {}, {"sieges": 4}, 0)
    assert look(rec, {}, {"sieges": 4}, 1) == []
    assert look(rec, {}, {"sieges": 5}, 2) == ["siege"]
    assert rec["seen"]["sieges"] == 5
    assert lean(rec, "storage")["why"] == "after 5 sieges: rations by the inner stair"


@test("Wounded must reach both limits and recover to one or zero to rearm")
def wounded():
    rec = {}
    look(rec, _state(wounded=11), {}, 0)
    assert look(rec, _state(wounded=11), {}, 1) == []
    assert look(rec, _state(wounded=12), {}, 2) == ["wounded"]
    assert used(rec, lean(rec, "hospital")["id"])
    assert look(rec, _state(wounded=2), {}, 3) == []
    assert look(rec, _state(wounded=12), {}, 4) == []
    assert look(rec, _state(wounded=1), {}, 5) == []
    assert look(rec, _state(pop=20, wounded=3), {}, 6) == []
    assert look(rec, _state(pop=20, wounded=4), {}, 7) == ["wounded"]


@test("A vein runs out after reaching 120 tiles and falling to 40")
def vein_out():
    rec = {}
    look(rec, _state(ore=119), {}, 0)
    assert look(rec, _state(ore=40), {}, 1) == []
    assert rec["seen"]["ore_top"] == 119
    assert look(rec, _state(ore=120), {}, 2) == []
    assert look(rec, _state(ore=41), {}, 3) == []
    assert look(rec, _state(ore=40), {}, 4) == ["vein_out"]
    assert rec["seen"]["ore_top"] == 40
    assert lean(rec, "workshops")["zone"] == "far"
    assert used(rec, lean(rec, "storage")["id"])
    assert look(rec, _state(ore=39), {}, 5) == []


@test("A rich year requires a full year and at least one and a half times the previous growth")
def rich_year():
    rec = {}
    look(rec, _state(exported=100), {}, 0)
    assert look(rec, _state(exported=200), {}, 336) == []
    assert rec["seen"]["exported_grew"] == 100
    assert look(rec, _state(exported=349), {}, 672) == []
    assert rec["seen"]["exported_grew"] == 149
    assert look(rec, _state(exported=573), {}, 1007) == []
    assert rec["year_at"] == 672
    assert rec["seen"]["exported"] == 349
    assert look(rec, _state(exported=573), {}, 1008) == ["rich_year"]
    assert rec["year_at"] == 1008
    assert lean(rec, "tavern")["hall"] == {"node": 5}


@test("A failed floor report opens a wet rock event on the transition")
def wet_rock():
    rec = {}
    look(rec, _state(), {}, 0)
    assert look(rec, _state(floor={"ok": True, "why": "water"}), {}, 1) == []
    assert look(rec, _state(floor={"ok": False, "why": "blocked"}), {}, 2) == []
    wet = _state(floor={"ok": False, "why": "DaMp stone"})
    assert look(rec, wet, {}, 3) == ["wet_rock"]
    assert used(rec, lean(rec, "bedrooms")["id"])
    assert look(rec, wet, {}, 4) == []
    assert look(rec, _state(), {}, 5) == []
    assert look(rec, wet, {}, 6) == ["wet_rock"]


@test("A repeat raises the open event's number and keeps its ID and day")
def repeat_while_open():
    rec = {}
    look(rec, _state(), {}, 0)
    assert look(rec, _state(pop=108), {}, 1) == ["migrants"]
    event_id = lean(rec, "bedrooms")["id"]
    assert look(rec, _state(pop=118), {}, 2) == []
    assert look(rec, _state(pop=126), {}, 3) == []
    assert rec["open"] == [{"id": event_id, "event": "migrants", "n": 10, "day": 1}]
    assert rec["seen"]["pop"] == 126


@test("Missing and erroneous reports preserve marks, and invalid days leave the record alone")
def incomplete_reports():
    rec = {}
    look(rec, _state(ore=125), {"citizen_deaths": 9, "sieges": 3}, 10)
    before = clean(rec)
    assert look(rec, {}, None, 11) == []
    bad = _state(pop=130, followers=40, wounded=30, ore=1, exported=999, floor={"ok": False, "why": "water"})
    bad["_errors"] = dict.fromkeys(bad, "unavailable")
    assert look(rec, bad, None, 12) == []
    bad["_errors"] = ["dwarves", "needs", "industry", "wealth", "floors"]
    assert look(rec, bad, None, 13) == []
    junk = {
        "dwarves": {"total": True, "needs_medical_care": "40"},
        "needs": {"worship": [50], "deities": {"god": False}},
        "industry": {"ores": {"iron": {"tiles": True}}},
        "wealth": {"exported": 1.5},
        "floors": [],
        "_errors": 7,
    }
    assert look(rec, junk, {"citizen_deaths": True, "sieges": []}, 14) == []
    assert look(rec, _state(pop=150), {"sieges": 8}, True) == []
    assert look(rec, _state(pop=150), {"sieges": 8}, 15.0) == []
    assert rec == before

    report = facts({"needs": {"worship": None, "deities": {"a": 4, "b": 9, "c": True}}}, {})
    assert report["followers"] == 9
    assert report["dead"] == report["sieges"] == 0
    assert facts({"industry": {"ores": {}}}, None)["ore"] == 0
    assert facts({"floors": {"last": {"ok": 0, "why": "water"}}}, None)["wet"] == 0
    assert all(value is None for value in facts([], False).values())

    late = {}
    assert look(late, None, {"sieges": 2}, 0) == []
    assert look(late, _state(pop=200, ore=20), {"sieges": 2}, 1) == []
    assert look(late, _state(pop=208, ore=20), {"sieges": 2}, 2) == ["migrants"]


@test("Season marks advance after the boundary look and on a day rewind")
def season_marks():
    rec = {}
    look(rec, _state(), {}, 0)
    assert look(rec, _state(pop=107), {"citizen_deaths": 2}, 84) == []
    assert rec["at"] == 84
    assert look(rec, _state(pop=114), {"citizen_deaths": 4}, 168) == []
    assert rec["at"] == 168
    assert look(rec, _state(pop=115), {"citizen_deaths": 5}, 160) == []
    assert rec["at"] == 160
    assert look(rec, _state(pop=123), {"citizen_deaths": 8}, 161) == ["migrants", "fallen"]


@test("An event remains open for KEEP_DAYS and expires on the following day")
def expiration():
    rec = {}
    look(rec, _state(), {}, 0)
    look(rec, _state(pop=108), {}, 1)
    assert look(rec, None, None, 1 + KEEP_DAYS) == []
    assert lean(rec, "bedrooms") is not None
    assert look(rec, None, None, 2 + KEEP_DAYS) == []
    assert lean(rec, "bedrooms") is None


@test("Lean reads the oldest fitting event and using it consumes it for all kinds")
def lean_and_used():
    rec = {}
    look(rec, _state(), {"sieges": 0}, 0)
    look(rec, _state(), {"sieges": 1}, 1)
    look(rec, _state(floor={"ok": False, "why": "water"}), {"sieges": 1}, 2)
    before = clean(rec)
    assert lean(rec, "stairs") is None
    siege_event = lean(rec, "storage")
    assert siege_event == {
        "id": rec["open"][0]["id"],
        "event": "siege",
        "zone": "near",
        "role": "common",
        "hall": {},
        "why": "after 1 sieges: rations by the inner stair",
    }
    wet_event = lean(rec, "workshops")
    wet_event["hall"]["run_less"] = 0.2
    assert lean(rec, "workshops")["hall"] == {"run_less": 0.6}
    assert rec == before
    assert used(rec, siege_event["id"])
    assert lean(rec, "storage")["id"] == wet_event["id"]
    assert used(rec, wet_event["id"])
    assert not used(rec, wet_event["id"])
    assert lean(rec, "storage") is None
    assert lean(rec, "workshops") is None
    assert lean(rec, "bedrooms") is None


@test("Bend copies the hall, caps its arms and runs, and sets the node")
def bend_hall():
    hall = {"arms_max": 3, "node": 2, "run_max": 26, "run_min": 19, "extra": "keep"}
    assert bend(hall, {"arms_more": 3, "node": 5, "run_less": 0.6}) == {
        "arms_max": 4, "node": 5, "run_max": 16, "run_min": 16, "extra": "keep",
    }
    assert hall == {"arms_max": 3, "node": 2, "run_max": 26, "run_min": 19, "extra": "keep"}
    assert bend({"run_max": 18}, {"run_less": 0.6}) == {"run_max": 12}
    assert bend({"arms_max": 1}, {"arms_more": 1}) == {"arms_max": 2}
    assert bend({}, {"arms_more": 1, "run_less": 0.6, "node": 5}) == {"node": 5}
    for changes in (None, {}):
        copied = bend(hall, changes)
        assert copied == hall and copied is not hall


@test("Clean repairs junk and keeps the twelve newest valid entries")
def clean_record():
    empty = {"v": 1, "seen": {}, "at": None, "year_at": None, "open": [], "next": 1}
    assert clean(None) == clean("junk") == clean({"open": True, "seen": []}) == empty
    entries = [{"id": n, "event": "migrants", "n": 8, "day": n} for n in range(14, 0, -1)]
    entries += [
        {"id": 15, "event": "unknown", "n": 8, "day": 15},
        {"id": 16, "event": "migrants", "n": 8, "day": False},
        {"id": 17, "event": [], "n": 8, "day": 17},
        None,
    ]
    rec = clean({"v": 9, "seen": {"pop": 20, "dead": False, "ore": "10", "other": 1}, "open": entries, "next": 2})
    assert rec["v"] == 1
    assert rec["seen"] == {"pop": 20}
    assert [entry["id"] for entry in rec["open"]] == list(range(3, 15))
    assert rec["next"] == 15
    assert clean(rec) == rec


@test("A JSON round trip preserves marks, open events and the next ID")
def json_round_trip():
    rec = {}
    look(rec, _state(), {}, 8)
    look(rec, _state(pop=108), {"sieges": 1}, 9)
    restored = json.loads(json.dumps(rec))
    assert restored == clean(restored) == rec
    migrant = lean(restored, "dining")
    assert migrant == lean(rec, "dining")
    assert used(restored, migrant["id"])
    assert look(restored, _state(pop=115), {"sieges": 1}, 10) == []
    next_id = restored["next"]
    assert look(restored, _state(pop=116), {"sieges": 1}, 11) == ["migrants"]
    assert lean(restored, "dining")["id"] == next_id


if __name__ == "__main__":
    sys.exit(finish())
