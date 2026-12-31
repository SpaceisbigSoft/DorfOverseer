from __future__ import annotations
import json
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, have_lua, make_test, skip, test  # noqa: E402

# Exercise the Lua feature against a fake fort and the Python rules against reports.

from types import SimpleNamespace
from unittest.mock import patch

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    print("SKIPPED: needs lupa")
    sys.exit(0)

import planner_dormuse as planner

LUA = LuaRuntime(unpack_returned_tuples=True)
MAKE = LUA.eval("function(src, name, req) local e = setmetatable({reqscript = req}, {__index = _G}); assert(load(src, name, 't', e))(); return e end")
SOURCE = (ROOT / "lua" / "ai-feat-dormuse.lua").read_text(encoding="utf-8")
GAME_DAY = 1200
DAY = planner.TICKS_PER_DAY

FAKE = LUA.eval("""
function(e, count)
    local f = {
        tick = 0, record = {on = true}, active = true, beds = {}, boxes = {},
        standing = {}, sleeping = {}, removed = {}, lays = {}, saves = 0,
        dorm = {id = 7, x1 = 10, y1 = 20, x2 = 19, y2 = 24, z = 4},
    }
    for i = 1, count do
        f.beds[i] = {id = i, x = 10 + i, y = 22, z = 4, built = true, busy = false}
        f.standing[i] = true
    end
    local function present(list)
        local out = {}
        for _, p in ipairs(list) do
            if f.standing[p.id] then out[#out + 1] = p end
        end
        return out
    end
    f.add_box = function(id, x, y, full)
        f.boxes[#f.boxes + 1] = {id = id, x = x, y = y, full = full}
        f.standing[id] = true
    end
    e.GAME = {
        tick = function() return f.tick end,
        load = function() return f.record end,
        save = function(r) f.record = r; f.saves = f.saves + 1 end,
        waits = function()
            if f.waits_throw then error('bad danger report') end
            return f.waits
        end,
        dorms = function()
            local dorms = f.other_dorm and {f.other_dorm} or {}
            if f.active then dorms[#dorms + 1] = f.dorm end
            return dorms
        end,
        beds = function()
            local beds = present(f.beds)
            for _, b in ipairs(beds) do
                b.shared = b.other_dorm or (f.active and not b.owned and f.dorm.id or nil)
            end
            return beds
        end,
        sleepers = function(x1, y1, x2, y2, z)
            assert(x1 == x2 and y1 == y2 and z == f.dorm.z)
            return f.sleeping[x1] and 1 or 0
        end,
        boxes = function() return present(f.boxes) end,
        stands = function(id) return f.standing[id] ~= false end,
        take_down = function(id)
            assert(f.standing[id])
            f.standing[id] = false
            f.removed[#f.removed + 1] = id
        end,
        close = function(id) assert(id == f.dorm.id); f.active = false end,
        open = function(id) assert(id == f.dorm.id); f.active = true end,
        lay = function(mode, cells, z, x, y, dry)
            f.lays[#f.lays + 1] = {mode = mode, cells = cells, z = z, x = x, y = y, dry = dry}
            return f.refuse ~= mode
        end,
        free = function(x, y, z) return z == f.dorm.z and x ~= f.blocked_x end,
        off = function() return 2 end,
    }
    return f
end
""")


def fake(count=0):
    env = MAKE(SOURCE, "@ai-feat-dormuse.lua", LUA.eval("function() error('unexpected game access') end"))
    return env, FAKE(env, count)


def begin(env, use="store", **fields):
    return env.FEATURE.actions.dormuse_begin(LUA.table_from({"zone": 7, "use": use, **fields}))


def mode(env, on, **fields):
    return env.FEATURE.actions.dormuse_mode(LUA.table_from({"on": on, **fields}))


def advance(env, f, days=1):
    f.tick += days * GAME_DAY
    return env.FEATURE.sections.dorm_use()


def laid(f):
    return [(call.mode, call.dry) for call in f.lays.values()]


def report():
    return {
        "dwarves": {"total": 10},
        "dorm_use": {"mode": True, "beds": 18, "owned": 8, "shared": 6, "dorms": [{"id": 7, "beds": 6}]},
        "buildings": {"stockpiles": 0, "zones": {"MeetingHall": 1}},
        "locations": {"count": {"INN_TAVERN": 1}},
        "civ_alert": False,
    }


def context(**cfg):
    return SimpleNamespace(cfg=cfg, memory=SimpleNamespace(ext={}))


@test("a store waits for sleepers and busy beds and removes at most four pieces a day")
def _():
    env, f = fake(6)
    f.add_box(20, 11, 23, False)
    f.sleeping[11] = True
    f.beds[2].busy = True
    s = env.FEATURE.sections.dorm_use()
    assert (s.beds, s.owned, s.shared) == (6, 0, 6)
    assert (s.dorms[1].id, s.dorms[1].beds, s.dorms[1].busy, s.dorms[1].e) == (7, 6, 1, 6)
    assert begin(env).ok
    advance(env, f)
    assert list(f.removed.values()) == [3, 4, 5, 6]
    env.work()
    assert len(f.removed) == 4
    f.sleeping[11] = False
    f.beds[2].busy = False
    advance(env, f)
    assert list(f.removed.values()) == [3, 4, 5, 6, 1, 2, 20]
    assert f.record.now.step == "close"
    advance(env, f)
    assert not f.active and f.record.now.step == "lay"
    s = advance(env, f)
    assert s.now is None and s.past[1].done is True
    assert laid(f) == [("place", True), ("place", False)]
    assert f.lays[2].cells[1].text == "u(10x5)"


@test("a tavern pairs free former bed and chest tiles and furnishes only once across retries")
def _():
    env, f = fake(6)
    for i in range(1, 7):
        f.add_box(20 + i, 10 + i, 23, False)
    f.blocked_x = 16
    f.refuse = "zone"
    assert begin(env, "tavern").ok
    for _ in range(5):
        advance(env, f)
    assert f.record.now.step == "lay"
    assert laid(f) == [("build", True), ("build", False), ("zone", True)]
    movable = [(cell.x, cell.y, cell.text) for cell in f.lays[2].cells.values()]
    assert movable == [(x, y, text) for x in range(1, 5) for y, text in ((2, "t"), (3, "c"))]
    f.refuse = None
    advance(env, f)
    assert f.record.past[1].use == "tavern"
    assert laid(f)[-2:] == [("zone", True), ("zone", False)]
    assert f.lays[5].cells[1].text == "m{location=tavern}(10x5)"


@test("the kept strip retains furniture and leaves the original dormitory open")
def _():
    env, f = fake(6)
    f.add_box(20, 13, 23, False)
    f.add_box(21, 14, 23, False)
    assert begin(env, keep=2, piles="uf").ok
    n = f.record.now
    assert (n.kx1, n.ky1, n.kx2, n.ky2) == (10, 20, 13, 24)
    for _ in range(3):
        advance(env, f)
    assert f.active and f.record.now is None
    assert all(f.standing[i] for i in (1, 2, 3, 20))
    assert list(f.removed.values()) == [4, 5, 6, 21]
    assert (f.lays[2].x, f.lays[2].y, f.lays[2].cells[1].text) == (14, 20, "uf(6x5)")


@test("hospital overflow keeps every bed and chest")
def _():
    env, f = fake(2)
    f.beds[1].busy = True
    f.add_box(20, 11, 23, True)
    assert begin(env, "hospital").ok
    for _ in range(3):
        advance(env, f)
    assert f.standing[1] and f.standing[2] and f.standing[20]
    assert len(f.removed) == 0
    assert laid(f) == [("zone", True), ("zone", False)]
    assert f.lays[2].cells[1].text == "m{location=hospital}(10x5)"


@test("renewal waits pause work and an unreadable danger report blocks a start")
def _():
    env, f = fake(1)
    f.waits_throw = True
    result = begin(env)
    assert result.rejected and result.error == "the danger could not be read"
    f.waits_throw = False
    assert begin(env).ok
    f.waits = "the fort is in danger"
    assert advance(env, f, 3).waits == f.waits
    assert f.standing[1] and f.record.now.step == "empty"
    f.waits = None
    advance(env, f)
    assert not f.standing[1] and f.record.now.step == "close"


@test("beds still standing at day 84 leave the dormitory open and start the cooldown")
def _():
    env, f = fake(1)
    f.sleeping[11] = True
    assert begin(env).ok
    advance(env, f, 83)
    assert f.record.now.step == "empty"
    advance(env, f)
    assert f.active and f.record.now is None
    assert f.record.past[1].off == "the beds would not come free"
    assert begin(env).rejected
    advance(env, f, 336)
    assert begin(env).ok


@test("full chests are struck off after 28 days and left standing")
def _():
    env, f = fake()
    f.add_box(20, 12, 23, True)
    assert begin(env).ok
    advance(env, f, 27)
    assert f.record.now.step == "empty" and f.standing[20]
    advance(env, f)
    assert f.record.now.step == "close" and len(f.record.now.boxes) == 0
    assert f.standing[20]


@test("failed placement is tried daily and reopens the original zone after 14 days")
def _():
    env, f = fake()
    f.refuse = "zone"
    assert begin(env, "meeting").ok
    advance(env, f)
    advance(env, f)
    assert not f.active
    for _ in range(13):
        advance(env, f)
    assert len(f.lays) == 13 and f.record.now.step == "lay" and not f.active
    advance(env, f)
    assert len(f.lays) == 14 and all(call.dry for call in f.lays.values())
    assert f.active and f.record.now is None
    assert f.record.past[1].off == "the new use could not be laid"


@test("switching reuse off lets existing work finish through section")
def _():
    env, f = fake()
    assert begin(env).ok and mode(env, False).ok
    assert begin(env).rejected
    for _ in range(3):
        s = advance(env, f)
        assert s.mode is False
    assert f.record.now is None and f.record.past[1].done is True


@test("Lua dry runs and invalid inputs leave the record and game alone")
def _():
    env, f = fake(1)
    assert begin(env, dry_run=True).ok
    assert mode(env, False, dry_run=True).ok
    assert env.FEATURE.actions.dormuse_begin(3).rejected
    assert env.FEATURE.actions.dormuse_mode(LUA.table_from({"on": "off"})).rejected
    for fields in ({"keep": 9}, {"keep": 1.5}, {"piles": "u(2x2)"}, {"piles": "abcdefg"}, {"zone": 999}):
        assert begin(env, **fields).rejected
    f.dorm.x2 = 40
    assert begin(env).ok
    assert f.record.now is not None
    assert f.saves == 1 and len(f.removed) == 0 and len(f.lays) == 0

    env, f = fake(1)
    f.dorm.x2 = 41
    assert begin(env).rejected
    f.dorm.x2 = 12
    f.dorm.y2 = 22
    assert begin(env, keep=1).rejected
    assert f.saves == 0 and f.record.now is None


@test("the hold needs 28 days and a dip between thresholds preserves it")
def _():
    s = report()
    s["dorm_use"]["dorms"].insert(0, {"id": 12, "beds": 0})
    with patch.object(planner, "growth_target", return_value=10):
        n = planner.numbers(s, {})
    assert (n["first"]["id"], n["elsewhere"], n["low"], n["high"]) == (7, 12, 10, 12)
    book = {}
    assert not planner.hold(book, n, 0)
    assert not planner.hold(book, {**n, "elsewhere": 11}, 27 * DAY)
    assert not planner.hold(book, {**n, "elsewhere": 10}, 28 * DAY)      # (short of the upper threshold: not now)
    assert planner.hold(book, n, 28 * DAY)
    assert book["since"] == 0


@test("too few beds or too little use clears the hold")
def _():
    s = report()
    with patch.object(planner, "growth_target", return_value=10):
        n = planner.numbers(s, {})
        s["dorm_use"]["owned"] = 7
        unused = planner.numbers(s, {})
    book = {}
    assert not planner.hold(book, n, 0)
    assert not planner.hold(book, {**n, "elsewhere": 9}, 27 * DAY)
    assert "since" not in book
    assert not planner.hold(book, n, 28 * DAY)
    assert not unused["in_use"]
    assert not planner.hold(book, unused, 56 * DAY)
    assert not planner.hold(book, unused, 100 * DAY)
    assert "since" not in book


@test("setting the clock back starts a fresh hold")
def _():
    with patch.object(planner, "growth_target", return_value=10):
        n = planner.numbers(report(), {})
    book = {}
    assert not planner.hold(book, n, DAY)
    assert not planner.hold(book, n, 20 * DAY)
    assert not planner.hold(book, n, 10 * DAY)
    assert book["since"] == 10 * DAY
    assert not planner.hold(book, n, 37 * DAY)
    assert planner.hold(book, n, 38 * DAY)


@test("the planner can choose each use and breaks ties in the stated order")
def _():
    s = report()
    with patch.object(planner, "hospital_shortfall", return_value={}):
        assert planner.choose(s, {}, {})[0] == "hospital"
    with patch.object(planner, "hospital_shortfall", return_value=None):
        assert planner.choose(s, {}, {})[:2] == ("store", "u")
        s["buildings"]["stockpiles"] = 2
        s["locations"]["count"].clear()
        assert planner.choose(s, {}, {})[0] == "tavern"
        s["locations"]["count"]["INN_TAVERN"] = 2
        s["buildings"]["zones"].clear()
        assert planner.choose(s, {}, {})[0] == "meeting"
        assert planner.choose(s, {"craftsmanship": 100}, {})[0] == "store"
        s["locations"]["count"]["INN_TAVERN"] = 1
        assert planner.choose(s, {"outsiders": 75}, {})[0] == "tavern"


@test("a guests' tavern counts once and its switch alone counts for nothing")
def _():
    s = report()
    s["buildings"]["stockpiles"] = 2
    s["locations"]["count"].clear()
    s["receiving"] = {"on": {"guest": True}}
    with patch.object(planner, "hospital_shortfall", return_value=None):
        for guest in (None, {}, True, "planned"):
            s["receiving"]["guest"] = guest
            assert planner.choose(s, {}, {}) == ("tavern", "u", "the fort has no tavern")
        s["receiving"]["guest"] = {"planned": True}
        assert planner.choose(s, {}, {})[0] == "store"
        assert planner.choose(s, {"outsiders": 100}, {}) == ("tavern", "u", "the fort can use a tavern")
        s["locations"]["count"]["INN_TAVERN"] = 1
        assert planner.choose(s, {"outsiders": 100}, {})[0] == "store"
        s["receiving"]["guest"] = {"standing": True}
        assert planner.choose(s, {"outsiders": 100}, {})[0] == "store"
        del s["receiving"]["guest"]
        assert planner.choose(s, {"outsiders": 100}, {})[0] == "tavern"


@test("the last bridge keeps dormitory beds when fewer than half would have one inside")
def _():
    s = report()
    first = s["dorm_use"]["dorms"][0]
    first["e"] = -4
    core = {"inner": 1, "holds": 10, "elevs": [-5, -4]}
    ctx = context(dorm_reuse_hold_days=0)

    def uses(**changes):
        s["inner_core"] = {"look": {"core": {**core, **changes}}}
        proposals = []
        planner.rule(s, ctx, proposals, [])
        return [p.action["use"] for p in proposals if p.rule == "dormuse_begin"]

    with (
        patch.object(planner, "growth_target", return_value=10),
        patch.object(planner, "abs_tick", return_value=0),
        patch.object(planner, "_traits", return_value={}),
        patch.object(planner, "hospital_shortfall", return_value=None) as shortfall,
    ):
        assert uses() == []
        assert uses(holds=11) == ["store"]      # (five beds for ten citizens)
        assert uses(holds=16) == ["store"]
        assert uses(inner=0) == ["store"]
        assert uses(elevs=[-5]) == ["store"]
        for changes in ({"inner": True}, {"holds": None}, {"holds": False}, {"holds": 9.5}, {"elevs": "-4"}):
            assert uses(**changes) == ["store"]
        del first["e"]
        assert uses() == ["store"]
        first["e"] = -4
        shortfall.return_value = {"beds": 1}
        assert uses() == ["hospital"]


@test("fast growth keeps four beds for a store and none for hospital overflow")
def _():
    s = report()
    s["dorm_use"]["beds"] = 24
    ctx = context(dorm_reuse_hold_days=0)
    with (
        patch.object(planner, "growth_target", return_value=12),
        patch.object(planner, "abs_tick", return_value=0),
        patch.object(planner, "_traits", return_value={}),
        patch.object(planner, "hospital_shortfall", return_value=None) as shortfall,
    ):
        n = planner.numbers(s, {})
        assert n["high"] == 18
        assert planner.keep(s, {}, n) == 4
        assert planner.keep(s, {}, {**n, "target": 11}) == 0
        proposals = []
        planner.rule(s, ctx, proposals, [])
        assert len(proposals) == 1 and proposals[0].priority == 7
        assert proposals[0].action == {"type": "dormuse_begin", "zone": 7, "use": "store", "keep": 4, "piles": "u"}
        shortfall.return_value = {"beds": 1}
        proposals.clear()
        planner.rule(s, ctx, proposals, [])
        assert proposals[0].action == {"type": "dormuse_begin", "zone": 7, "use": "hospital", "keep": 0}
        for alert, crisis in ((True, None), (None, None), (False, {"kind": "siege"})):
            proposals.clear()
            s["civ_alert"], s["_crisis"] = alert, crisis
            planner.rule(s, ctx, proposals, [])
            assert not proposals


@test("the switch proposes only the needed mode change and an underway reuse gets a note")
def _():
    s = report()
    proposals, notes = [], []
    disabled = context(dorm_reuse_on=False)
    planner.rule(s, disabled, proposals, notes)
    assert not proposals
    planner.off(s, disabled, proposals, notes)
    assert [p.action for p in proposals] == [{"type": "dormuse_mode", "on": False}]
    proposals.clear()
    s["dorm_use"]["mode"] = False
    planner.off(s, disabled, proposals, notes)
    planner.rule(s, disabled, proposals, notes)
    assert not proposals
    planner.rule(s, context(), proposals, notes)
    assert [p.action for p in proposals] == [{"type": "dormuse_mode", "on": True}]
    proposals.clear()
    s["dorm_use"].update(mode=True, now={"zone": 7, "use": "store", "step": "empty", "days": 1})
    planner.rule(s, context(), proposals, notes)
    assert not proposals and len(notes) == 1


@test("missing or malformed reports produce no reuse proposal")
def _():
    ctx = context(dorm_reuse_hold_days=0)
    bad = (
        None,
        {"dorm_use": "bad", "dwarves": []},
        {**report(), "_errors": {"dwarves": "failed"}},
        {**report(), "_errors": ["dorm_use"]},
        {**report(), "dwarves": {"total": True}},
        {**report(), "dorm_use": {**report()["dorm_use"], "dorms": [None]}},
    )
    for s in bad:
        proposals = []
        assert planner.numbers(s, {}) is None
        planner.rule(s, ctx, proposals, [])
        assert not proposals
    with patch.object(planner, "growth_target", return_value=10):
        assert planner.numbers(report(), {"spare_beds_share": float("nan")}) is None
    with patch.object(planner, "hospital_shortfall", side_effect=KeyError("buildings")):
        assert planner.choose(None, [], None)[0] in planner.USES
    assert not planner.hold({}, {"elsewhere": "many"}, 0)


@test("the journal records each successful reuse once")
def _():
    s = report()
    s["dorm_use"]["past"] = [
        {"zone": 7, "use": "store", "tick": 1, "done": True},
        {"zone": 8, "use": "tavern", "tick": 2, "off": "the new use could not be laid"},
        {"zone": 9, "use": "hospital", "tick": 3, "done": True},
        None,
    ]
    memory = context().memory
    lines = planner.journal(s, memory)
    assert [line["state"] for line in lines] == ["reused", "reused"]
    assert all(line["kind"] == "level" for line in lines)
    assert "furniture stockpile" in lines[0]["text"] and "hospital overflow" in lines[1]["text"]
    assert planner.journal(s, memory) == []


@test("28 days of spare beds lead to one saved dormitory conversion and journal entry")
def _():
    from embark_world import plain

    env, fort = fake(6)
    for x in range(30, 42):
        bed_id = 100 + x
        fort.beds[len(fort.beds) + 1] = LUA.table(id=bed_id, x=x, y=22, z=4, owned=True, built=True)
        fort.standing[bed_id] = True
    fort.other_dorm = LUA.table(id=9, x1=45, y1=20, x2=49, y2=24, z=4)
    fort.beds[len(fort.beds) + 1] = LUA.table(id=201, x=46, y=22, z=4, other_dorm=9, built=True)
    fort.standing[201] = True
    ctx = context(growth_points={"low": 7, "average": 10, "high": 20}, min_spare_beds=3)
    state = report()
    state["settings"] = {"traits": {"growth": 0}}

    def read():
        state["date"] = {"year": 0, "tick": fort.tick}
        state["dorm_use"] = plain(env.FEATURE.sections.dorm_use())

    def offers():
        read()
        proposals = []
        planner.rule(state, ctx, proposals, [])
        return [proposal.action for proposal in proposals]

    assert not offers()
    assert (state["dorm_use"]["owned"], state["dorm_use"]["shared"]) == (12, 7)
    assert [dorm["id"] for dorm in state["dorm_use"]["dorms"]] == [7, 9]
    fort.tick = 27 * GAME_DAY
    assert not offers()
    assert fort.saves == 0 and fort.active
    fort.tick = 28 * GAME_DAY
    action, = offers()
    assert action == {"type": "dormuse_begin", "zone": 7, "use": "store", "keep": 0, "piles": "u"}
    assert env.FEATURE.actions[action["type"]](LUA.table_from(action)).ok
    for _ in range(2):
        fort.tick += GAME_DAY
        assert not offers() and not planner.journal(state, ctx.memory)
    assert fort.record.now.step == "close" and list(fort.removed.values()) == list(range(1, 7))

    saved = json.loads(json.dumps(plain(fort.record)))
    fort.record = LUA.table_from(saved, recursive=True)
    reopened = MAKE(SOURCE, "@ai-feat-dormuse.lua", env.reqscript)
    reopened.GAME = env.GAME
    env = reopened
    for _ in range(2):
        fort.tick += GAME_DAY
        assert not offers()
    assert not fort.active and fort.record.now is None
    assert (state["dorm_use"]["beds"], state["dorm_use"]["owned"]) == (13, 12)
    assert fort.standing[201] and [dorm["id"] for dorm in state["dorm_use"]["dorms"]] == [9]
    assert laid(fort) == [("place", True), ("place", False)]
    assert fort.lays[2].cells[1].text == "u(10x5)"
    assert planner.journal(state, ctx.memory) == [
        {"kind": "level", "state": "reused", "text": "dormitory 7 became a furniture stockpile"},
    ]
    ctx.memory.ext = json.loads(json.dumps(ctx.memory.ext))
    read()
    assert not planner.journal(state, ctx.memory)


if __name__ == "__main__":
    sys.exit(finish())
