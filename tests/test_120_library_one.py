from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, have_lua, make_test, skip, test  # noqa: E402

# Exercise library proposals, furniture replies, and saved growth limits.
from types import SimpleNamespace
from unittest.mock import patch
import json

import planner_library_one as library_one
import planner_seats
from planner_core import Memory, Proposal
from planner_core_base import TICKS_PER_DAY
from planner_record import record


def library(zone=12, chairs=1, chests=1):
    return {
        "type": "LIBRARY",
        "id": zone,
        "zones": [zone],
        "chests": chests,
        "zone_chairs": {str(zone): chairs},
        "jobs": {"scholar": {"posts": 3, "filled": 1}, "Scribe": {"posts": 2, "filled": 1}},
    }


def report(*entries):
    return {"locations": {"list": list(entries)}}


def context(**cfg):
    return SimpleNamespace(cfg=cfg, memory=SimpleNamespace(ext={}))


def start(**request):
    return Proposal("build_library", {"type": "start_project", "kind": "library", **request}, "dig a library", 5)


def plan(s, ctx, proposals=None, *, now=0):
    if proposals is None:
        proposals = []
    notes = []
    with patch.object(library_one, "abs_tick", return_value=now):
        library_one.rule(s, ctx, proposals, notes)
    return proposals, notes


@test("a free seat in the library with the most chairs prevents a second library")
def _():
    first = library(12)
    roomier = library(13, chairs=3)
    s = report(first, roomier)
    proposals, notes = plan(s, context(), [start()])
    assert library_one.libraries(s) == [roomier, first]
    assert library_one.scholars(roomier) == 2
    assert library_one.seats(roomier) == 3
    assert proposals == []
    assert notes == ["one library for the fort's scholars: it has a seat free, no second is dug"]


@test("a full library grows a table, a chair, and a bookcase in order")
def _():
    s, ctx = report(library()), context()
    for index, piece in enumerate(("table", "chair", "bookcase")):
        pending = [] if index == 0 else [start()]
        proposals, _ = plan(s, ctx, pending, now=index)
        assert len(proposals) == 1
        proposal = proposals[0]
        assert proposal.rule == "library_grow"
        assert proposal.priority == 5
        assert proposal.action == {"type": "place_in_zone", "zone_id": 12, "what": piece}
        plan(s, ctx, pending, now=index)
        assert pending == [proposal]
        library_one.record(proposal.action, {"ok": True}, ctx.memory, index)

    data = library_one.state(ctx.memory)
    assert data["sets"] == {"12": 1}
    assert data["step"] == {"12": 0}
    assert data["last"] == 2


@test("alarms pause furniture and library growth and chair mending take turns in each zone")
def _():
    s = report(library())
    s["seats"] = {"mode": True, "halls": [{"id": 12, "kind": "library", "mend": 3}]}
    for alarm in ({"civ_alert": True}, {"_crisis": {"kind": "siege"}}):
        state = {**s, **alarm}
        proposals, _ = plan(state, context(), [start()])
        assert proposals == []
        planner_seats.rule(state, {}, proposals, [])
        assert proposals == []
        original = start()
        proposals, _ = plan(state, context(library_grow_max=0), [original])
        assert proposals == [original]

    proposals, _ = plan(s, context(), [start()])
    grow, = proposals
    assert grow.rule == "library_grow" and grow.action["zone_id"] == 12
    planner_seats.rule(s, {}, proposals, [])
    assert proposals == [grow]

    s["seats"]["halls"].append({"id": 13, "mend": 1})
    planner_seats.rule(s, {}, proposals, [])
    assert [p.rule for p in proposals] == ["library_grow", "seats_mend"]
    other = proposals[1]
    assert other.action["zone"] == 13
    proposals, _ = plan(s, context(), [other, start()])
    assert [p.rule for p in proposals] == ["seats_mend", "library_grow"]

    proposals = []
    planner_seats.rule(s, {}, proposals, [])
    mend, = proposals
    assert mend.rule == "seats_mend" and mend.action["zone"] == 12
    proposals, _ = plan(s, context(), [mend, start()])
    assert proposals == [mend]


@test("no free floor resets an unfinished set and lets a second library start")
def _():
    s, ctx = report(library()), context()
    proposals, _ = plan(s, ctx, now=10)
    library_one.record(proposals[0].action, {"ok": True}, ctx.memory, 10)
    proposals, _ = plan(s, ctx, now=11)
    library_one.record(proposals[0].action, {"ok": False, "error": "no free floor in zone 12"}, ctx.memory, 11)

    original = start()
    proposals, notes = plan(s, ctx, [original], now=12)
    assert proposals == [original]
    assert len(notes) == 1 and "no free floor" in notes[0]
    data = library_one.state(ctx.memory)
    assert data["shut"] == {"12": 11}
    assert data["step"] == {"12": 0}
    assert data["sets"] == {}


@test("ruler and petition library starts stay even when their request fields are empty")
def _():
    requested = [
        start(ruler=4), start(deity_hf=5), start(religion=6), start(profession="SCHOLAR"),
        start(royal=False), start(landmark=None),
    ]
    proposals, _ = plan(report(library(chairs=3)), context(), [start(), *requested])
    assert len(proposals) == len(requested)
    assert all(actual is expected for actual, expected in zip(proposals, requested))


@test("the switch off leaves the same proposal objects in the same order")
def _():
    ctx = context(library_one_on=False)
    original = [start(), start(ruler=4)]
    pending = original.copy()
    proposals, notes = plan(report(library()), ctx, pending)
    assert proposals is pending
    assert len(proposals) == len(original)
    assert all(actual is expected for actual, expected in zip(proposals, original))
    assert notes == []
    assert ctx.memory.ext == {}


@test("the first library start stays when no active library exists")
def _():
    original = start()
    inactive = dict(library(), inactive=True)
    proposals, notes = plan(report(inactive, dict(library(13), zones=[])), context(), [original])
    assert proposals == [original]
    assert notes == []


@test("unknown chairs keep a library from being judged full")
def _():
    entry = library()
    del entry["zone_chairs"]
    assert not library_one.full(entry, {})
    proposals, notes = plan(report(entry), context(), [start()])
    assert proposals == []
    assert len(notes) == 1 and "has a seat free" in notes[0]


@test("junk, failed reports, dry runs, and passing furniture errors are tolerated")
def _():
    original = start()
    for s in (None, report(None, "library", {"type": "LIBRARY", "zones": [{}]})):
        proposals, notes = plan(s, None, [original])
        assert proposals == [original]
        assert notes == []

    s = report(library())
    s["_errors"] = {"locations": "failed"}
    proposals, notes = plan(s, context(), [original])
    assert proposals == [original]
    assert notes == []

    ctx = context()
    ctx.memory.ext["library_one"] = {"sets": [], "step": {"12": {}}, "shut": "bad", "last": []}
    entry = dict(library(), jobs={"SCHOLAR": {"filled": []}, "SCRIBE": False}, zone_chairs={"12": "bad"})
    proposals, _ = plan(report(entry), ctx, [None, start()])
    assert proposals[0] is None
    action = proposals[1].action
    assert action["what"] == "table"
    library_one.record(None, None, None, None)
    library_one.record(action, {"ok": True, "dry_run": True}, ctx.memory, 0)
    library_one.record(action, {"ok": False, "error": "no furniture available"}, ctx.memory, 0)
    library_one.record(dict(action, zone_id=13), {"ok": True}, ctx.memory, 0)
    assert library_one.state(ctx.memory)["step"] == {"12": {}}
    assert library_one.state(ctx.memory)["shut"] == {}


@test("sets wait fourteen days between starts and stop at the configured limit")
def _():
    ctx = context(library_grow_max=2)
    data = library_one.state(ctx.memory)
    data["sets"]["12"] = 1
    data["last"] = 100
    s = report(library())
    ready = 100 + 14 * TICKS_PER_DAY

    proposals, _ = plan(s, ctx, [start()], now=ready - 1)
    assert proposals == []
    for piece in ("table", "chair", "bookcase"):
        proposals, _ = plan(s, ctx, now=ready)
        assert len(proposals) == 1 and proposals[0].action["what"] == piece
        library_one.record(proposals[0].action, {"ok": True}, ctx.memory, ready)

    original = start()
    proposals, notes = plan(s, ctx, [original], now=ready + 14 * TICKS_PER_DAY)
    assert proposals == [original]
    assert len(notes) == 1 and "furniture set limit" in notes[0]


@test("a library that needs its first chest waits for the other furniture rule")
def _():
    ctx = context()
    proposals, _ = plan(report(library(chests=0)), ctx, [start()])
    assert proposals == []
    assert "zone" not in library_one.state(ctx.memory)


@test("the shut mark expires after exactly one Dwarf Fortress year")
def _():
    s, ctx = report(library()), context()
    data = library_one.state(ctx.memory)
    shut_at = 1200
    data["shut"]["12"] = shut_at
    ready = shut_at + 336 * TICKS_PER_DAY
    original = start()

    proposals, _ = plan(s, ctx, [original], now=ready - 1)
    assert proposals == [original]
    assert data["shut"] == {"12": shut_at}

    proposals, _ = plan(s, ctx, [original], now=ready)
    assert data["shut"] == {}
    assert len(proposals) == 1 and proposals[0].action["what"] == "table"


@test("a real library report still finishes the furniture set when its new chair frees a seat")
def growing_library():
    from harness import need_lua
    need_lua()
    from embark_world import Embark

    game = Embark("flat")
    zone = game.lua.execute("""
        local W = ...
        local z = 58
        for x = 64, 71 do for y = 64, 70 do
            W.set(x, y, z, 'FLOOR', {hidden=false, outside=false, sub=true})
        end end
        for _, u in ipairs(W.units) do u.pos = xyz2pos(66, 66, z) end
        local zone = W.building('Civzone', 64, 64, 71, 70, z,
                                {type=df.civzone_type.MeetingHall, name='The Library'})
        zone.contained_buildings = {
            W.building('Chair', 66, 65, 66, 65, z),
            W.building('Chair', 67, 65, 67, 65, z),
            W.building('Box', 65, 68, 65, 68, z),
        }
        local b = {id=1, flags={}, occupations={
            {type=df.occupation_type.SCHOLAR, histfig_id=40, unit_id=-1},
            {type=df.occupation_type.SCRIBE, histfig_id=41, unit_id=-1},
        }}
        function b:getContents() return {building_ids={zone.id}} end
        function b:getType() return df.abstract_building_type.LIBRARY end
        dfhack.world.getCurrentSite = function() return {id=1, name={}, buildings={b}} end
        local quickfort = reqscript('quickfort')
        local apply = quickfort.apply_blueprint
        quickfort.apply_blueprint = function(p)
            local bookcase
            for _, level in pairs(p.data) do for _, row in pairs(level) do for x, text in pairs(row) do
                if text == '~c' then
                    -- Embark has no bookcase key. Use its chair footprint and set the reported furniture type.
                    bookcase, row[x] = {row, x}, 'c'
                end
            end end end
            local count = #W.buildings
            local result = apply(p)
            if bookcase then bookcase[1][bookcase[2]] = '~c' end
            for i = count + 1, #W.buildings do
                local piece = W.buildings[i]
                if bookcase then
                    piece.kind_, piece.text_ = 'Bookcase', '~c'
                    piece.getType = function() return df.building_type.Bookcase end
                end
                zone.contained_buildings[#zone.contained_buildings + 1] = piece
            end
            return result
        end
        return zone
    """, game.W)
    bridge = game.mod("ai-bridge")
    ctx = SimpleNamespace(cfg={"library_grow_max": 1}, memory=Memory())

    def read(day):
        return {"date": {"year": 250, "tick": day * TICKS_PER_DAY}, "locations": game.call(bridge.SECTIONS.locations)}

    for day, piece in enumerate(("table", "chair", "bookcase")):
        state = read(day)
        entry, = library_one.libraries(state)
        assert library_one.scholars(entry) == 2 and library_one.seats(entry) == (2 if day < 2 else 3), entry
        if piece == "bookcase":
            held = [start()]
            library_one.rule({**state, "civ_alert": True}, ctx, held, [])
            assert held == [] and library_one.state(ctx.memory)["step"][str(zone.id)] == 2
        proposals, notes = [start()], []
        library_one.rule(state, ctx, proposals, notes)
        assert [p.action.get("what") for p in proposals] == [piece], (proposals, notes)
        proposal, = proposals
        args = {k: v for k, v in proposal.action.items() if k != "type"}
        assert args["zone_id"] == zone.id
        preview = game.act("place_in_zone", **args, dry_run=True)
        assert preview["ok"] and preview["dry_run"] and len(zone.contained_buildings) == 3 + day, preview
        reply = game.act("place_in_zone", **args)
        assert reply["ok"] and (reply["x"], reply["y"]) == (preview["x"], preview["y"]), reply
        record([(proposal, reply)], state, ctx.memory, ctx.cfg)
        ctx.memory = Memory.from_dict(json.loads(json.dumps(ctx.memory.to_dict())))
        marked = zone.contained_buildings[4 + day]
        assert not marked.built_
        marked.built_ = True  # The fake builders finish this marked construction.

    state = read(3)
    assert library_one.seats(library_one.libraries(state)[0]) == 3
    assert [b.kind_ for b in zone.contained_buildings.values()][3:] == ["Table", "Chair", "Bookcase"]
    assert library_one.state(ctx.memory)["sets"] == {str(zone.id): 1}
    proposals = [start()]
    library_one.rule(state, ctx, proposals, [])
    assert proposals == []


if __name__ == "__main__":
    sys.exit(finish())
