from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

from lupa.lua53 import LuaRuntime  # noqa: E402


SOURCE = (ROOT / "lua" / "ai-stages-book.lua").read_text(encoding="utf-8")
SEASON = 100800


def fresh():
    lua = LuaRuntime(unpack_returned_tuples=True)
    book, site = lua.execute(
        """
        local src, name = ...
        local site = {tick = 0, puts = 0}
        local util = {}

        function util.site_get(key, default)
            assert(key == 'ai-overseer/works-book')
            if site.fail_get then error('get failed') end
            if site.record == nil then return default end
            return site.record
        end

        function util.site_put(key, value)
            assert(key == 'ai-overseer/works-book')
            if site.fail_put then error('put failed') end
            if site.reject_put then return false end
            site.record = value
            site.puts = site.puts + 1
            return true
        end

        function util.abs_tick()
            if site.fail_clock then error('clock failed') end
            return site.tick
        end

        local env = setmetatable({
            reqscript = function(script)
                assert(script == 'ai-util')
                if site.fail_require then error('require failed') end
                return util
            end,
        }, {__index = _G})
        assert(load(src, name, 't', env))()
        return env, site
        """,
        SOURCE,
        "@lua/ai-stages-book.lua",
    )
    return lua, book, site


@test("clean repairs junk and keeps valid rows in array order")
def _():
    lua, book, _ = fresh()
    assert book.VERSION_MARK == "0.110.0"
    blank = book.clean("bad")
    assert blank.v == 1 and len(blank.works) == 0 and len(blank.seasons) == 0
    raw = lua.eval(
        """{
            v = '1',
            works = {[1] = false, [3] = {t = 8, k = 'hall', n = {}, s = 'bad', y = '3'},
                     [6] = {t = -1, k = 'pit'}, [8] = {t = 2, k = 'room', s = 'dug'}},
            seasons = {{s = 2, placed = -2, by = {water = 4, air = '3'}},
                       {s = 1}, {s = 0}, {s = 'bad'}},
            open = {hall = {air = 2, water = -1}, room = false},
        }"""
    )
    rec = book.clean(raw)
    assert len(rec.works) == 2 and rec.works[1].t == 8 and rec.works[2].t == 2
    assert rec.works[1].s == "ordered" and rec.works[2].s == "dug"
    assert rec.works[1].n is None and rec.works[1].y is None
    assert len(rec.seasons) == 2 and rec.seasons[1].s == 1
    assert rec.seasons[2].placed == 0 and dict(rec.seasons[2].by) == {"water": 4}
    assert dict(rec.open.hall) == {"air": 2} and rec.open.room is None
    rec.open.hall.air = 9
    assert raw.open.hall.air == 2


@test("load and save normalize records and handle utility failures")
def _():
    lua, book, site = fresh()
    assert book.load().v == 1 and site.puts == 0
    assert book.save(lua.table(v=0, works="bad")) is True
    assert site.record.v == 1 and len(site.record.works) == 0
    site.fail_get = True
    assert book.load().v == 1
    assert book.save(None) is False
    site.fail_get = False
    site.fail_put = True
    assert book.save(None) is False
    site.fail_put = False
    site.reject_put = True
    assert book.save(None) is False
    site.reject_put = False
    site.fail_clock = True
    assert book.refused("hall", "AIR") is False
    site.fail_require = True
    assert book.load().v == 1 and site.puts == 1


@test("code_of uses exact shortcuts and ordered plain phrases")
def _():
    _, book, _ = fresh()
    cases = {
        "SUPPORT": "support", "WAY": "way", "WATER": "water", "AIR": "air",
        "magma and AQUIFER": "aquifer", "magma": "magma", "warm and damp": "magma",
        "damp cavern": "water", "water": "water", "cavern": "cavern",
        "open to the sky": "sky", "corner": "corner", "kept": "kept",
        "map edge": "edge", "off the map": "edge", "overlaps": "taken",
        "already dug": "dug", "not solid rock": "dug", "already designated": "marked",
        "soil": "soil", "dry run disagreed": "game", "the game": "game",
        "too big": "size", "out of reach": "reach", "open.to.the.sky": "other",
        "NEEDS SUPPORT": "other", "air": "other", "": "other",
    }
    for text, code in cases.items():
        assert book.code_of(text) == code, text
    assert book.code_of(None) == book.code_of(12) == "other"


@test("refused counts by reason and kind and leaves placed at zero")
def _():
    _, book, site = fresh()
    site.tick = SEASON + 20
    assert book.refused("hall", "damp", 4) is True
    assert book.refused("hall", "water") is True
    assert book.refused("room", "AIR", 2) is True
    assert book.refused("", "AIR") is False
    assert book.refused("room", "AIR", -1) is False
    rec = book.load()
    entry = rec.seasons[1]
    assert entry.s == 1 and entry.placed == 0 and site.puts == 3
    assert dict(entry.by) == {"water": 5, "air": 2}
    assert dict(entry.kinds) == {"hall": 5, "room": 2}
    assert dict(rec.open.hall) == {"water": 5} and dict(rec.open.room) == {"air": 2}


@test("note moves only its kind's alternatives and bounds its text")
def _():
    lua, book, site = fresh()
    site.tick = 20
    book.refused("hall", "SUPPORT", 2)
    book.refused("room", "cavern")
    row = book.note(lua.table(
        kind="hall", need="é" * 141, ground="g" * 61, replaces="r" * 81,
        id="hall-1", x=0, y=12, z=-2, tick=SEASON + 3,
    ))
    assert row.t == SEASON + 3 and row.k == "hall" and row.s == "ordered"
    assert (row.n, row.g, row.r) == ("é" * 140, "g" * 60, "r" * 80)
    assert (row.id, row.x, row.y, row.z) == ("hall-1", 0, 12, -2)
    assert dict(row.a) == {"support": 2}
    assert book.load().open.hall is None and book.load().open.room.cavern == 1
    entry = book.season_now(book.load(), row.t)
    assert entry.s == 1 and entry.placed == 1
    site.tick = row.t + 1
    assert book.note(lua.table(kind="hall")).a is None
    room = book.note(lua.table(kind="room", state="given up"))
    assert room.t == site.tick and room.s == "given up" and room.a.cavern == 1
    assert book.load().open.room is None and book.note(None) is False


@test("note keeps the newest sixty works in insertion order")
def _():
    lua, book, _ = fresh()
    for tick in range(1, 66):
        assert book.note(lua.table(kind="hall", tick=tick)).t == tick
    rec = book.load()
    assert len(rec.works) == 60
    assert rec.works[1].t == 6 and rec.works[60].t == 65
    assert rec.seasons[1].placed == 65


@test("set_state changes every matching row and skips redundant saves")
def _():
    lua, book, site = fresh()
    book.note(lua.table(kind="hall", id=7))
    book.note(lua.table(kind="room", id=7, state="dug"))
    book.note(lua.table(kind="pit", id="7"))
    assert book.set_state(7, "dug") == 1 and site.puts == 4
    assert book.set_state(7, "done") == 2 and site.puts == 5
    assert book.set_state(7, "done") == 0
    assert book.set_state(7, "missing") == 0
    assert book.set_state(None, "done") == 0 and site.puts == 5
    works = book.load().works
    assert [works[i].s for i in (1, 2, 3)] == ["done", "done", "ordered"]


@test("states batches updates and a failed save leaves stored rows alone")
def _():
    lua, book, site = fresh()
    for project in ("hall", "room", "pit"):
        book.note(lua.table(kind=project, id=project))
    updates = lua.table(hall="dug", room="given up", pit="invalid", missing="done")
    site.fail_put = True
    assert book.states(updates) is False
    assert site.record.works[1].s == "ordered" and site.puts == 3
    site.fail_put = False
    assert book.states(updates) == 2 and site.puts == 4
    works = book.load().works
    assert [works[i].s for i in (1, 2, 3)] == ["dug", "given up", "ordered"]
    assert book.states(updates) == book.states(False) == 0 and site.puts == 4


@test("season_now reads the requested season or returns an empty entry")
def _():
    _, book, site = fresh()
    site.tick = SEASON - 1
    book.refused("hall", "AIR", 2)
    rec = book.load()
    assert book.season_now(rec).s == 0
    assert book.season_now(rec, SEASON - 1).kinds.hall == 2
    entry = book.season_now(rec, SEASON)
    assert entry.s == 1 and entry.placed == 0
    assert dict(entry.by) == dict(entry.kinds) == {}
    assert book.season_now(False, 2 * SEASON).s == 2
    assert site.puts == 1


@test("season writes roll forward and a rewind drops future entries")
def _():
    _, book, site = fresh()
    for s in range(3):
        site.tick = s * SEASON
        assert book.refused("hall", "AIR", s + 1) is True
    saved = book.load().seasons
    assert len(saved) == 2 and [saved[i].s for i in (1, 2)] == [1, 2]
    site.tick = SEASON
    assert book.refused("room", "damp") is True
    saved = book.load().seasons
    assert len(saved) == 1 and saved[1].s == 1
    assert dict(saved[1].by) == {"air": 2, "water": 1}
    site.tick = 0
    assert book.save(book.load()) is True
    assert len(book.load().seasons) == 0
    site.tick = 4 * SEASON
    assert book.refused("hall", "AIR") is True
    site.tick = 7 * SEASON
    assert book.refused("hall", "AIR") is True
    saved = book.load().seasons
    assert len(saved) == 1 and saved[1].s == 7


@test("worst requires six refusals of one reason and strictly over half")
def _():
    lua, book, _ = fresh()
    book.refused("hall", "water", 5)
    assert book.worst(book.load(), 0) is None
    book.refused("hall", "water")
    book.refused("hall", "AIR", 4)
    book.note(lua.table(kind="room"))
    result = book.worst(book.load(), 0)
    assert (result.reason, result.n, result.of, result.season) == ("water", 6, 11, 0)
    assert result.share == 6 / 11
    book.note(lua.table(kind="room"))
    assert book.worst(book.load(), 0) is None
    book.note(lua.table(kind="room"))
    assert book.worst(book.load(), 0) is None


@test("worst falls back one season only when current refusals are below six")
def _():
    _, book, site = fresh()
    book.refused("hall", "water", 7)
    site.tick = SEASON
    book.refused("hall", "warm", 3)
    result = book.worst(book.load())
    assert (result.reason, result.season, result.share) == ("water", 0, 1)
    assert book.worst(book.load(), 2 * SEASON) is None
    book.refused("hall", "soil", 3)
    assert book.worst(book.load()) is None
    book.refused("hall", "soil", 3)
    book.refused("hall", "warm", 3)
    assert book.worst(book.load()) is None


@test("report returns named newest-first rows and the season summary")
def _():
    lua, book, site = fresh()
    for tick in range(8):
        book.note(lua.table(kind="room", tick=tick))
    site.tick = SEASON
    book.refused("hall", "AIR", 6)
    book.note(lua.table(
        kind="hall", need="beds", ground="rock", replaces="old hall",
        state="dug", id=3, x=4, y=5, z=6,
    ))
    result = book.report()
    assert result.count == len(result.works) == 8
    assert result.works[2].tick == 7 and result.works[8].tick == 1
    row = result.works[1]
    assert set(row.keys()) == {"tick", "kind", "need", "ground", "refused", "replaces", "state", "id", "x", "y", "z"}
    assert (row.tick, row.kind, row.need, row.ground, row.replaces) == (SEASON, "hall", "beds", "rock", "old hall")
    assert (row.state, row.id, row.x, row.y, row.z) == ("dug", 3, 4, 5, 6)
    assert dict(row.refused) == {"air": 6}
    assert result.season.placed == 1 and result.season.refused == 6
    assert dict(result.season.by) == {"air": 6} and result.worst.share == 6 / 7
    assert book.report(2).count == 2 and book.report(0).count == 0


@test("newer records are returned intact and every writer leaves them alone")
def _():
    lua, book, site = fresh()
    rec = lua.table(v=2, works="future format")
    site.record = rec
    same = lua.eval("rawequal")
    for value, tag in (book.clean(rec), book.load()):
        assert same(value, rec) and tag == "newer"
    assert dict(book.report()) == {"newer": True}
    assert book.save(rec) is False and book.save(None) is False
    assert book.refused("hall", "AIR") is False
    assert book.note(lua.table(kind="hall")) is False
    assert book.set_state(1, "done") is False
    assert book.states(lua.table()) is False
    assert same(site.record, rec) and site.puts == 0


if __name__ == "__main__":
    sys.exit(finish())
