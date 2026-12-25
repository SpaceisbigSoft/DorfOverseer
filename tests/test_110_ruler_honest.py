"""0.110 2.8 and 4.7: the ruler's word held against the game, on the reports of the run of 24 Dec (fort A's save, 0.109.4).

    python tests/test_110_ruler_honest.py
"""

from __future__ import annotations

import copy
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402

import customs  # noqa: E402
import digest  # noqa: E402
import planner  # noqa: E402
import ruler_card as K  # noqa: E402
import ruler_catalog as C  # noqa: E402
import ruler_charter  # noqa: E402
import ruler_facts as F  # noqa: E402
import ruler_honest as H  # noqa: E402
import ruler_lease as lease  # noqa: E402
import ruler_place as place  # noqa: E402
import ruler_loop as L  # noqa: E402
import ruler_push as P  # noqa: E402
import test_109_ruler_place as TP  # noqa: E402
from planner_core import Memory, abs_tick  # noqa: E402
from ruler_fake import World, unlive  # noqa: E402

CFG = {**planner.PLANNER_CONFIG, **C.RULER_CONFIG, "ruler_mode": "scripted"}
OFF = dict(CFG, ruler_honest_on=False, ruler_names_on=False)
D = 1200


def report(name="258-summer"):
    s = json.loads(gzip.open(ROOT / "tests" / "fixtures" / "f110" / f"ruler-{name}.json.gz").read())
    return digest.normalize(s.get("state", s))


def library(cfg=CFG, **row):
    """The run's third lease on its own report; then the library's level closed as stalled, as at 22:05:33."""
    s, m = report(), Memory()
    b, now = lease.book(m.ext), abs_tick(s)
    b["leases"].append({"id": 3, "row": "hall:library", "kind": "library", "title": "A library hall", "name": "House of Ink",
                        "why": "x", "levers": ["place:ruler"], "measure": "libraries", "start": 1, "target": 2, "opened": now - 70 * D,
                        "deadline": now + 90 * D, "stop_if": list(C.STOPS) + ["site_lost"], "params": {}, "state": "open", "since": None,
                        "held_ticks": 0, "checks": [1, 2, None], "last": 1, "met_since": None, "blind_since": None, "repeat": True,
                        "by": "scripted", "did": 2})
    lease.book(m.ext)
    F.side(m)["starts"] = {"3": {"at": now - 70 * D, "project": 101, "seen": True}}
    p = next(p for p in s["projects"]["open"] if p["id"] == 101)
    s["projects"]["open"].remove(p)
    s["projects"]["decorating"] = [dict(p, phase="decorate", furnish=None)]
    s["projects"]["ruler_halls"] = [dict({"id": 101, "kind": "library", "phase": "decorate", "placed": 13, "done": 11, "waiting": {"Table": 1},
                                          "promised": p["furniture"], "zones": [1290], "x": 105, "y": 130, "z": 161}, **row)]
    return s, m, b, now, cfg


def days(case, n, step=2):
    """The lease through n days of the same report; how it ended, and after how many."""
    s, m, b, now, cfg = case
    for day in range(0, n + 1, step):
        for e in lease.step(b, F.values(s, b, m), F.flags(s, m, cfg, b, now + day * D), now + day * D, cfg):
            if e["event"] == "closed":
                return e["row"]["result"], e["row"]["why"], day
    return None


@test("the library closed as stalled with 11 of 13 pieces: 'met' within days before, now 'part', and told so")
def _():
    assert days(library(OFF), 60)[0] == "met"
    result, why, day = days(library(), 60)
    assert (result, why) == ("part", "unfinished: 11 of 13 pieces") and 28 <= day <= 30, (result, why, day)
    assert K.result_words({"result": "part", "why": why, "did": 2, "row": "hall:library"}) == "kept in part: 11 of 13 pieces stand"


@test("whole and used: met; whole and empty: part after a month; its pieces come late: met; an older bridge: as before")
def _():
    assert days(library(done=13, used=True), 60)[0] == "met"
    result, why, day = days(library(done=13, used=False), 60)
    assert result == "part" and "nobody" in why and day >= 28
    late = library()
    assert days(late, 20) is None
    late[0]["projects"]["ruler_halls"][0].update(done=13, used=True)
    got = days((*late[:3], late[3] + 20 * D, CFG), 20)
    assert got and got[0] == "met", got
    old = library()
    del old[0]["projects"]["ruler_halls"]
    assert days(old, 10)[0] == "met"
    jail = {"id": 9, "kind": "jail", "phase": "done", "placed": 8, "done": 8, "promised": {"Cage": 8}, "used": False}
    assert H.missing(jail) == (8, 8) and H.missing({"kind": "tavern", "placed": 42, "done": 42, "promised": {"Table": 40, "Box": 2, "Door": 1}}) == (42, 42)


@test("a report without the hall's row proves nothing: the 11 of 13 pieces seen before still hold, and end 'part'")
def _():
    case = library()
    assert days(case, 4) is None
    del case[0]["projects"]["ruler_halls"]
    result, why, day = days((*case[:3], case[3] + 6 * D, CFG), 60)
    assert (result, why) == ("part", "unfinished: 11 of 13 pieces") and 18 <= day <= 24, (result, why, day)
    case = library(phase="furnish")                       # given up while it was furnished: a month, not for ever
    assert days(case, 20) is None
    row = case[0]["projects"].pop("ruler_halls")
    result, why, day = days((*case[:3], case[3] + 22 * D, CFG), 60)
    assert result == "part" and 26 <= day <= 32, (result, why, day)
    case = library(phase="furnish")
    case[0]["projects"].pop("ruler_halls"), days(case, 2)
    case[0]["projects"]["ruler_halls"] = row
    assert days((*case[:3], case[3] + 40 * D, CFG), 20) is None


@test("too many dead come before a lack of food, and end a lease begun before that sign was known, without blame")
def _():
    for stops in (list(C.STOPS), ["danger_long", "food_low"]):
        s, m, b, now, cfg = library()
        b["leases"][0]["stop_if"], b["leases"][0]["last"] = stops, 1
        e, = [e for e in lease.step(b, {"libraries": 1}, {"food_low": True, "deaths": True}, now, cfg) if e["event"] == "closed"]
        assert (e["row"]["result"], e["row"]["why"]) == ("danger", "deaths") and not b["locked"], e


@test("the turn of the year hides no dead: three who died between its two reports stop the work; those counted before do not")
def _():
    s, m = report(), Memory()
    now = abs_tick(s)

    def day(n, dead, since, year=0):
        s["dead"]["deaths"] = {"since_year": since, "n": dead, "by_cause": {}}
        return H.note_deaths(s, m, CFG, now + n * D)
    s["dwarves"]["total"] = 60
    assert day(0, 0, 257) == "" and day(3, 3, 258) == "stop"
    m = Memory()                                          # 4 of the older year leave the count, 3 fresh ones hide behind them
    assert [day(0, 0, 256), day(10, 4, 256), day(60, 4, 257), day(100, 4, 257)] == ["", "stop", "", ""]
    assert day(150, 3, 258) == "stop"
    m = Memory()                                          # nothing known of the years before: the smaller count says nothing
    assert day(0, 9, 257) == "" and day(3, 6, 258) == "" and day(4, 6, 258) == ""


@test("while the fort mourns, the level he has begun rests too: no furnishing, no raising; ending it and what the fort needs go on")
def _():
    s, m = report(), Memory()
    p = next(p for p in s["projects"]["open"] if p.get("ruler") is True)
    from planner_core import Proposal

    def split(**hurry):
        rows = [Proposal("project", {"type": t, "project_id": p["id"], **({"priority": 4} if t == "prioritize_dig" else {})}, "x", 5)
                for t in ("furnish_project", "engrave_project", "prioritize_dig", "finish_project", "cancel_project")]
        F.side(m)["hurry"] = {"id": p["id"], "at": 6, "rest": 6, **hurry} if hurry else {}
        held = []
        _fort, steps = place.split(rows, s, m, CFG, held)
        return [x.action["type"] for x in steps], held
    assert len(split()[0]) == 5
    F.side(m)["deaths"] = {"word": "pause", "at": [], "dead": 2}
    got, held = split()
    assert got == ["finish_project", "cancel_project"] and "mourns" in held[0], (got, held)
    assert "prioritize_dig" in split(want=4)[0]
    assert len(place.split([Proposal("project", {"type": "furnish_project", "project_id": p["id"]}, "x", 5)], s, m, OFF, [])[1]) == 1


@test("no decree gives a dining room: in the run's own reports the bookkeeper was offered the fort's 13 x 10 hall")
def _():
    for name in ("257-winter", "258-summer"):
        s = report(name)
        was = [r for r in C.decrees(s, Memory(), OFF) if r["kind"] == "room"]
        assert was and "dining" in was[0]["params"], was
        assert not [r for r in C.decrees(s, Memory(), CFG) if "dining" in r["params"]]
    assert P.decree_step({"id": "room:16782", "param": "dining"}, s, CFG) is None
    assert P.decree_step({"id": "room:16782", "param": "bedroom"}, s, CFG).action["type"] == "give_room"


@test("a decree is carried out when a report shows it: the game's yes is not enough, a lost one is asked once more, then told")
def _():
    s, m = report(), Memory()
    now, b = abs_tick(s), lease.book(m.ext)
    b["decrees"] = [{"id": "name_hall:3", "kind": "name_hall", "what": "Old Lantern", "at": now, "seen": None, "did": now},
                    {"id": "name_squad:189", "kind": "name_squad", "what": "Ash and Iron", "at": now, "seen": None, "did": now},
                    {"id": "room:16784", "kind": "room", "what": "bedroom", "at": now, "seen": None, "did": now}]
    F.side(m)["given"] = {"hall:3": ["Old Lantern"], "16784": ["bedroom"], "9": ["tomb"]}
    b = lease.book(m.ext)
    assert H.look(s, m, b, CFG, now + D) == [] and all(d["seen"] is None for d in b["decrees"])
    hall = next(x for x in s["locations"]["list"] if x["id"] == 3)
    hall["name"] = "Old Lantern"
    next(q for q in s["military"]["squads"] if q["id"] == 189)["name"] = "Ash and Iron"
    s["projects"]["ruler_rooms"] = [{"unit_id": 16784, "kind": "bedroom", "zone": 5, "owner": -1}]
    got = {e["id"]: e["result"] for e in H.look(s, m, b, CFG, now + 2 * D)}
    assert got == {"name_hall:3": "seen", "name_squad:189": "seen"}, got
    assert H.look(s, m, b, CFG, now + 20 * D) == [] and b["decrees"][2]["did"] is None      # asked once more
    b["decrees"][2]["did"] = now + 21 * D
    b = lease.book(m.ext)
    e = H.look(s, m, b, CFG, now + 40 * D)
    assert F.side(m)["given"] == {"hall:3": ["Old Lantern"], "9": ["tomb"]}      # (what was never had may be offered again)
    assert [x["result"] for x in e] == ["lost"] and "undone" in K.said(e[0]) and lease.book(m.ext)["decrees"][2]["gone"]


@test("in the ruler's own loop: a yes, no proof, asked again, told; a plain no three times ends it; off: the yes is the proof")
def _():
    def took(cfg_more, reply, n=60):
        w = World().install()
        w.cfg.update(cfg_more)
        cat = sys.modules["ruler_catalog"]
        cat.decree_step, cat.push = P.decree_step, lambda s: []
        import features
        s, m = w.state(), w.memory
        b, sent = lease.book(m.ext), 0
        b["charter"], b["turns"] = {"stance": "craft"}, {"council": w.now}
        b["decrees"] = [{"id": "room:7", "kind": "room", "what": "bedroom", "at": w.now, "seen": None}]
        for _ in range(n):
            _notes, ps = [], []
            s = w.state()
            features.note_cycle(s, m, w.cfg, w.now)
            w.log += [(w.now, x) for x in features.journal(s, m, w.cfg)]
            from types import SimpleNamespace
            for _stage, fn in features.FEATURES["ruler"]["_run"]:
                fn(s, SimpleNamespace(memory=m, cfg=w.cfg, now=w.now), ps, _notes)
            for p in ps:
                if p.action["type"] == "give_room":
                    sent += 1
                    features.record(p.action, reply, m, w.now, w.cfg)
            w.now += D
        unlive()
        return sent, next(d for d in m.ext["ruler"]["decrees"] if d["id"] == "room:7"), [x for _, x in w.log if x.get("what") == "bedroom" or x.get("id") == "room:7"]
    sent, d, said = took({}, {"ok": True})
    assert sent == 1 and d["seen"] is None and d["gone"] and said[-1]["result"] == "unread", (sent, d, said)      # (no report tells of it)
    sent, d, said = took({}, {"ok": False, "rejected": True, "error": "already has one"})
    assert sent == 3 and said[-1]["result"] == "refused" and "already has one" in said[-1]["why"], (sent, d, said)
    sent, d, _said = took({"ruler_honest_on": False}, {"ok": True})
    assert sent == 1 and d["seen"] is not None


@test("the dead: two in a month rest his work, a twenty-fifth of the fort ends the undertaking without blame; calm only when "
      "a whole month is clear; old age and a new year's count are no deaths of today")
def _():
    s, m = report(), Memory()
    now, people = abs_tick(s), s["dwarves"]["total"]

    def day(n, dead, old=0, since=257):
        s["dead"]["deaths"] = {"since_year": since, "n": dead + old, "by_cause": {"BLEED": dead, "OLD_AGE": old}}
        return H.note_deaths(s, m, CFG, now + n * D)
    # B, year 255 of the night of 24 Dec: 7, 159, 162, 163, 174, 178, 190, 193, 219, 234, 291, 309
    assert people == 105 and [day(0, 5), day(7, 6), day(20, 6, old=3), day(60, 6)] == ["", "", "", ""]
    assert [day(159, 7), day(162, 8), day(163, 9), day(174, 10), day(178, 11)] == ["", "pause", "pause", "pause", "stop"]
    assert day(190, 12) == "stop" and day(217, 12) == "stop" and day(219, 12) == ""
    assert day(230, 9, since=258) == "" and day(231, 9, since=258) == ""
    case = library(done=11)
    F.side(case[1])["deaths"] = {"word": "stop"}
    assert days(case, 2)[:2] == ("danger", "deaths") and not case[2]["locked"]
    assert K.result_words({"result": "danger", "why": "deaths"}) == "called off: too many dwarves died"
    assert H.note_deaths(s, m, OFF, now) == ""


@test("in the loop deaths suspend the lease, nothing new is begun, and the work goes on a month later")
def _():
    state = World.state
    dead = {"n": 0}
    World.state = lambda self: {**state(self), "dead": {"deaths": {"since_year": 249, "n": dead["n"], "by_cause": {}}}}
    try:
        w = World().install()
        w.run(3)
        assert w.book["leases"][0]["state"] == "open"
        dead["n"] = 2
        w.run(5)
        assert w.book["leases"][0]["state"] == "suspended"
        w.run(30)
        assert w.what("resumed"), w.log[-4:]
    finally:
        World.state = state
        unlive()


@test("the taboo's exceptions are counted and said the first time: tables are free of it, a cabinet only without stone")
def _():
    s, m = report(), Memory()
    m.culture = {"charter": {"taboo": ruler_charter.NO_WOOD}}
    customs.set_taboo(ruler_charter.NO_WOOD)
    try:
        def go(recipe, n, ok=True):
            return ruler_charter.note_sent({"type": "work_order", "recipe": recipe, "amount": n}, {"ok": ok}, m)
        assert "gave way" in go("wooden_table", 4) and go("wooden_table", 2) == "" and go("wooden_chair", 3, ok=False) == ""
        assert "no stone" in go("wooden_cabinet", 1) and go("wooden_bed", 9) == "" and go("stone_table", 9) == ""
        assert ruler_charter.exceptions(m) == {"n": 7, "words": "6 wooden tables, 1 wooden cabinet"}
    finally:
        customs.set_taboo(None)


@test("a finished work has its name put on its hall, read back there, and its story kept with its place on the map")
def _():
    s, m, b, now, cfg = library(done=13, used=True)
    row = {"id": 3, "row": "hall:library", "name": "House of Ink", "result": "met", "did": 2}
    events = H.closed([{"event": "closed", "row": row}], s, m, cfg, now)
    assert [e["stage"] for e in events] == ["finished"] and events[0]["z"] == 161
    lib = max((x for x in s["locations"]["list"] if x["type"] == "LIBRARY"), key=lambda x: x["id"])
    s["projects"]["ruler_halls"][0]["zones"] = lib["zones"]
    m.ext["ruler_slot"]["names"][0]["zones"] = lib["zones"]
    p, = H.name_steps(s, m, cfg, now)
    assert p.action["type"] == "name_hall" and p.action["location_id"] == lib["id"] and p.action["name"] == "House of Ink"
    H.note_named(p.action, {"ok": True}, m, now)
    assert H.name_steps(s, m, cfg, now) == [] and H.named(s, m, cfg, now + D) == []
    s["projects"]["ruler_halls"][0]["name"] = "House of Ink"
    told = H.named(s, m, cfg, now + 2 * D)
    assert told[0]["stage"] == "named" and "House of Ink" in K.said(told[0]) and not m.ext["ruler_slot"]["names"]
    assert H.undertakings(m)[-1]["x"] == 105
    assert H.closed([{"event": "closed", "row": dict(row, id=4)}], s, m, cfg, now) == []          # nothing of his stands
    assert H.closed([{"event": "closed", "row": row}], s, m, OFF, now) == []


@test("lua: his halls are told whole or not, whoever closed the record, with their zones, name and use; a room given, by its owner")
def _():
    lua, B, W, go = TP.builder()
    r = go("{kind = 'library', bookcases = 6, ruler = true}")
    data = B.load_projects()
    p = data.list[1]
    p.phase = "done"
    B.save_projects(data)
    look = lua.eval("""function(B, id)
      local bt = {Table = 1, Civzone = 2, Stockpile = 3}
      df = {building_type = setmetatable({[1] = 'Table', [2] = 'Civzone', Table = 1, Civzone = 2, Stockpile = 3}, {__index = function() return nil end}),
            job_type = {[7] = 'StoreItemInStockpile', [8] = 'Eat'}, building = {find = function(i) return i == 5 and {assigned_unit_id = 44} or nil end}}
      local a = B.load_projects().list[1].area
      local function b(kind, there, name)
        return {id = kind * 10, x1 = a.x1, x2 = a.x1, y1 = a.y1, y2 = a.y1, z = a.z, name = name or '', flags = {exists = there},
                getType = function() return kind end, getSubtype = function() return -1 end}
      end
      B.is_planned = function() return true end
      local list = {b(1, true), b(1, false), b(2, true, 'House of Ink')}
      df.global = {world = {buildings = {all = list}, units = {active = {}}}}
      B.buildings_on = function() return list end
      dfhack.df2utf = function(s) return s end
      dfhack.units = dfhack.units or {}
      dfhack.units.isCitizen = function() return true end
      dfhack.units.getPosition = function() return a.x1, a.y1, a.z end
      local function now() return B.ruler_halls()[1] end
      local out = {short = now()}
      list[2].flags.exists = true
      -- (0.110) two tables of a library whose six shelves are still to come: who eats there is no use of it
      df.global.world.units.active = {{job = {current_job = {job_type = 8}}}}
      out.early = now()
      df.global.world.units.active = {}
      local d = B.load_projects()
      d.list[1].furniture = {Table = 2, Door = 1}
      B.save_projects(d)
      out.empty = now()
      df.global.world.units.active = {{job = {current_job = {job_type = 7}}}}
      out.carrier = now()
      df.global.world.units.active = {{job = {current_job = {job_type = 8}}}}
      out.used = now()
      df.global.world.units.active = {}
      out.after = now()
      B.note_ruler_room(44, 'bedroom', {ok = true, zone = 5})
      B.note_ruler_room(45, 'tomb', {ok = true, zone = 6})
      B.note_ruler_room(46, 'tomb', {ok = false, zone = 6})
      out.rooms = B.ruler_rooms(B.load_projects())
      return out
    end""")(B, r.project_id)
    assert (look.short.phase, look.short.done, look.short.placed, look.short.used, look.short.name) == ("done", 1, 2, None, "House of Ink")
    assert list(look.short.zones.values()) == [20] and look.short.promised.Bookcase == 6
    assert look.early.done == 2 and look.early.used is None
    assert (look.empty.used, look.carrier.used, look.used.used, look.after.used) == (False, False, True, True)
    assert [(x.unit_id, x.owner) for x in look.rooms.values()] == [(44, 44), (45, -1)]


if __name__ == "__main__":
    sys.exit(finish())
