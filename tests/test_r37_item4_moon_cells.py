"""(R37 items 2 and 5) Moon cells are drawbridge cells, one cursed dwarf each.

A changed werebeast breaks any non-artifact door, a locked one too
(BUILDINGDESTROYER:2); a raised drawbridge holds like a wall. F, 5 Dec:
moon_cell took a jail each moon, said "locked" and "relock" nearly every cycle
(the beast had broken the door), and the beast killed 1-3 at each change. Now:
  - a ready drawbridge cell first, one cursed dwarf in each; a door room only
    when none is ready, its record marked a fallback, and the threats report
    says cell_kind ('were' / 'were_open' / 'door_fallback') and cell_pos;
  - a door room's dwarf moved to a drawbridge cell once one is ready;
  - "locked" only while a door really holds: a broken door is said plainly
    (door_broken), never a relock every cycle;
  - a drawbridge cell is never lowered on DF's full-moon date (moon_phase 27, 0);
  - DF's moon is ~30,600 ticks (25.5 days), not 28 days.

    python tests/test_r37_item4_moon_cells.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish, need_lua  # noqa: E402

import planner_threats as PT  # noqa: E402
from planner import PLANNER_CONFIG  # noqa: E402

TICKS_PER_DAY = 1200
CH = [{"phase": 27, "tick": 110290156}]


# ---- planner -------------------------------------------------------------------------------

@test("the moon is 25.85 days (31,015 ticks: 403,200 / 13) wherever its length is used (0.106: it was 25.5)")
def _():
    assert abs(PT.THREAT_CONFIG["moon_days"] * TICKS_PER_DAY - 403200 / 13) < 10
    cfg = dict(PLANNER_CONFIG, moon_before_days=3, moon_after_days=2)
    last = 1_000_000
    # one moon (31,015 ticks) after a change: due again; 28 days on (33,600) it would be past the window
    assert PT.moon_due([{"tick": last}], last + 31015, cfg) is True
    assert PT.moon_due([{"tick": last}], last + 31015 - 4 * TICKS_PER_DAY, cfg) is False
    assert PT.moon_due([{"tick": last}], last + 31015 - 2 * TICKS_PER_DAY, cfg) is True
    # the note: cursed a moon (25.85 days) and no cell that locks
    notes = []
    PT._were_cell_notes(PLANNER_CONFIG, [{"id": 1, "name": "Besmar", "days_cursed": 26}], notes)
    assert any("Besmar" in n and "no cell that locks" in n for n in notes), notes
    notes = []
    PT._were_cell_notes(PLANNER_CONFIG, [{"id": 1, "name": "Besmar", "days_cursed": 25}], notes)
    assert not any("no cell that locks" in n for n in notes), notes


def were(rows, free=0, phase=10):
    from test_threats import fort
    return fort({"were": {"list": rows, "changes": CH, "moon_phase": phase,
                          "cells": [{"unit_id": x["id"], "reserved": x.get("reserved")} for x in rows if x.get("cell")],
                          "were_cells": {"n": 2, "ready": free, "free": free}}})


def run(s):
    props, notes = [], []
    PT._were(s, PLANNER_CONFIG, s["threats"], {"moon_cells": True}, props, notes)
    return props, notes


@test("a dwarf in a door room (fallback) and a drawbridge cell free: moved to it before the moon; none free: noted")
def _():
    row = {"id": 4, "name": "Besmar", "cell": True, "cell_kind": "door_fallback", "reserved": True, "by_syndrome": True}
    props, notes = run(were([dict(row)], free=1))
    mc = [p for p in props if p.rule == "moon_cell"]
    assert len(mc) == 1 and mc[0].action.get("reserve") and mc[0].action["ids"] == [4], props
    assert "drawbridge" in mc[0].reason
    assert any("fallback" in n and "Besmar" in n for n in notes), notes
    props, notes = run(were([dict(row)], free=0))
    assert not [p for p in props if p.rule == "moon_cell"], props
    assert any("fallback" in n for n in notes), notes
    # in a drawbridge cell already: nothing
    props, notes = run(were([dict(row, cell_kind="were")], free=1))
    assert not [p for p in props if p.rule == "moon_cell"] and not any("fallback" in n for n in notes)


@test("the moon near: one locked in a door room with a drawbridge cell free is not done; a broken door is said")
def _():
    row = {"id": 4, "name": "Besmar", "cell": True, "locked": True, "cell_kind": "door_fallback", "by_syndrome": True}
    props, _ = run(were([dict(row)], free=1, phase=25))
    mc = [p for p in props if p.rule == "moon_cell"]
    assert mc and not mc[0].action.get("release") and mc[0].action.get("move_in"), props
    props, _ = run(were([dict(row)], free=0, phase=25))
    assert not [p for p in props if p.rule == "moon_cell"], props            # locked, nothing better
    props, notes = run(were([dict(row, locked=None, door_broken=True)], free=0, phase=25))
    assert any("door is broken" in n and "not locked" in n for n in notes), notes


# ---- Lua -----------------------------------------------------------------------------------

# the item18 test's game, copied (importing that file runs its tests)
ITEM18 = """local E = ...; local G = E.G
    E.df.tiletype = {attrs = setmetatable({}, {__index = function() return {shape = 'F'} end})}
    E.df.tiletype_shape = {F = 'FLOOR'}
    E.dfhack.maps.getTileType = function() return 1 end
    E.dfhack.maps.getWalkableGroup = function() return 1 end
    E.df.building_type.Civzone = 'Civzone'
    E.dfhack.job = {removeWorker = function(j) G.dropped = (G.dropped or 0) + 1 end}
    E.dfhack.units.teleport = function(u, p) u.pos = {x = p.x, y = p.y, z = p.z}; G.moved = (G.moved or 0) + 1 return true end
    local shelter = {id = 5, name = 'AI shelter', units = {}}
    G.shelter = shelter
    local list = setmetatable({shelter}, {__index = {insert = function(self, _, b) rawset(self, #self + 1, b) end}})
    E.df.global.plotinfo.burrows = {list = list, next_id = 6}
    E.df.burrow = {new = function() return {units = {}} end}
    E.dfhack.burrows.isAssignedUnit = function(b, u) return b.units[u.id] == true end
    E.dfhack.burrows.setAssignedUnit = function(b, u, on) b.units = b.units or {}; b.units[u.id] = on or nil end
    local z = {id = 77, x1 = 0, y1 = 0, x2 = 2, y2 = 2, z = 10}
    table.insert(G.buildings, z)
    table.insert(E.df.global.world.buildings.other.ZONE_DUNGEON, z)
    local door = {id = 31, door_flags = {forbidden = false}, getType = function() return 'Door' end}
    table.insert(G.buildings, door)
    G.tiles['3,1,10'] = door; G.door = door"""


def lua_env(cells=1):
    """The item18 game (a jail 77 with door 31) with ai-werecells' stand-in: `cells` ready drawbridge cells."""
    import test_threats as TT
    assert getattr(TT, "LUA", None) is not None, "test_threats' Lua did not load"
    game = TT.GAME.replace("assert(load(src, 'ai-threats'",
                           "e.reqscript = function(n) if n == 'ai-werecells' then return G.W end "
                           "error('reqscript ' .. tostring(n)) end\nassert(load(src, 'ai-threats'", 1)
    LUA = TT.LUA
    E = LUA.execute(game, TT.SRC)
    LUA.execute(ITEM18, E)
    LUA.execute("""local E, n = ...; local G = E.G
        local W = {st = {}, sets = {}, list = {}}
        for i = 1, n do
            local x = 20 + 10 * (i - 1)
            local c = {key = 'were:7:' .. i, x1 = x, y1 = 20, x2 = x + 1, y2 = 21, z = 10,
                       bridge = {x = x, y = 22, z = 10}, lever = {x = x, y = 23, z = 10}}
            table.insert(W.list, c)
            W.st[c.key] = {built = true, linked = true, raised = false, moving = false}
        end
        W.cells = function() return W.list end
        W.find = function(k) for _, c in ipairs(W.list) do if c.key == k then return c end end end
        W.zone_of = function(c) return {id = c.key, x1 = c.x1, y1 = c.y1, x2 = c.x2, y2 = c.y2, z = c.z, were = true} end
        W.lever_links = function() return {} end
        W.ready = function(c) local s = W.st[c.key]; return s.built and s.linked and not s.raised and not W.off end
        W.cell_state = function(c) return W.st[c.key] end
        W.set_raised = function(c, up, dry)
            if not dry then W.st[c.key].raised = up; table.insert(W.sets, up) end
            return true
        end
        W.piece_ids = function() return {} end
        G.W = W
        G.units[4] = {id = 4, name = 'Besmar', race = 1, enemy = {normal_race = -1}, pos = {x = 40, y = 40, z = 10},
                      opponent = {unit_id = -1}}
        G.units[5] = {id = 5, name = 'Tosid', race = 1, enemy = {normal_race = -1}, pos = {x = 41, y = 40, z = 10},
                      opponent = {unit_id = -1}}""", E, cells)
    return LUA, E


def cells(E):
    return E.G.saved["ai-overseer/threats"].cells


@test("lua: a ready drawbridge cell first; two cursed, one drawbridge cell: never both in it, the other a marked fallback")
def _():
    need_lua()
    LUA, E = lua_env(cells=1)
    r = E.moon_cell(LUA.table_from([4, 5]), False, False)
    c4, c5 = cells(E)["4"], cells(E)["5"]
    zones = sorted([str(c4.zone), str(c5.zone)])
    assert zones == ["77", "were:7:1"], (zones, dict(r))
    were_c, door_c = (c4, c5) if c4.zone == "were:7:1" else (c5, c4)
    assert were_c.kind == "were" and not were_c.fallback and not E.cell_fallback(were_c)
    assert door_c.kind == "jail" and door_c.fallback is True and E.cell_fallback(door_c)
    # two drawbridge cells: one each, no fallback
    LUA, E = lua_env(cells=2)
    E.moon_cell(LUA.table_from([4, 5]), False, False)
    c4, c5 = cells(E)["4"], cells(E)["5"]
    assert c4.kind == c5.kind == "were" and c4.zone != c5.zone, (c4.zone, c5.zone)
    # a reserve call marks the fallback too
    LUA, E = lua_env(cells=0)
    E.moon_cell(LUA.table_from([4]), False, False, None, LUA.table_from({"reserve": True}))
    c4 = cells(E)["4"]
    assert c4.reserved and c4.kind == "jail" and c4.fallback is True


@test("lua: the report row says cell_kind 'door_fallback' or 'were' and cell_pos {x, y, z}")
def _():
    need_lua()
    LUA, E = lua_env(cells=1)
    E.moon_cell(LUA.table_from([4, 5]), False, False)
    LUA.execute("""local E = ...; local G = E.G
        E.dfhack.units.isActive = function() return true end
        E.dfhack.units.isCitizen = function() return true end
        E.dfhack.units.isNightCreature = function() return true end
        E.dfhack.units.isBloodsucker = function() return false end
        E.df.global.world.units = {active = {G.units[4], G.units[5]}, all = {G.units[4], G.units[5]}}""", E)
    rep = E.PART_LOCALS.were_report(E.load_state(), 1000, None)
    rows = {r.id: r for r in rep.list.values()}
    assert len(rows) == 2, len(rows)
    kinds = sorted(str(r.cell_kind) for r in rows.values())
    assert kinds == ["door_fallback", "were"], kinds
    for r in rows.values():
        p = r.cell_pos
        assert p is not None and p.z == 10, dict(r)
        if r.cell_kind == "door_fallback":
            assert (p.x, p.y) == (1, 1) and r.cell_room == "jail"
        else:
            assert (p.x, p.y) == (20, 20)
    src = (ROOT / "lua" / "ai-threats.lua").read_text(encoding="utf-8")
    assert "if cell_fallback(c) then row.cell_kind, row.cell_room, row.guard_pos = 'door_fallback', c.kind, guard_pos(c) end" in src
    assert "row.cell_pos, row.door_broken = cell_pos(c), c.door_broken or nil" in src


@test("lua: locked only with a door that holds; a broken door: one relock, then door_broken, never a relock loop")
def _():
    need_lua()
    LUA, E = lua_env(cells=0)
    G = E.G
    LUA.execute("local E = ...; E.G.units[4].pos = {x = 1, y = 1, z = 10}", E)     # inside jail 77
    E.moon_cell(LUA.table_from([4]), False, False)                                # placed
    r = E.moon_cell(LUA.table_from([4]), False, False)                            # alone inside: locked
    c = cells(E)["4"]
    assert c.locked and G.door.door_flags.forbidden and len(r.locked) == 1 and not r.door_broken, dict(r)
    # the beast breaks the door: gone from the game
    LUA.execute("""local E = ...; local G = E.G
        for i, b in ipairs(G.buildings) do if b.id == 31 then table.remove(G.buildings, i) break end end
        G.tiles['3,1,10'] = nil""", E)
    assert not E.cell_doors_held(c)
    r = E.moon_cell(LUA.table_from([4]), False, False)
    c = cells(E)["4"]
    assert r.relock and r.door_broken and len(r.locked) == 0, dict(r)
    assert not c.locked and c.door_broken and len(list(c.doors.values())) == 0, dict(c)
    for _ in range(3):
        r = E.moon_cell(LUA.table_from([4]), False, False)
        c = cells(E)["4"]
        assert not r.relock and r.door_broken and len(r.locked) == 0 and not c.locked, dict(r)
        assert "no door left" in r.door_broken[1]
    # a dry run says the same, writes nothing
    r = E.moon_cell(LUA.table_from([4]), False, True)
    assert r.door_broken and len(r.locked) == 0


@test("lua: in a door room and a drawbridge cell turns ready: moved to it, the door unlocked, then raised and locked")
def _():
    need_lua()
    LUA, E = lua_env(cells=1)
    G = E.G
    LUA.execute("local E = ...; E.G.W.off = true; E.G.units[4].pos = {x = 1, y = 1, z = 10}", E)
    E.moon_cell(LUA.table_from([4]), False, False)
    E.moon_cell(LUA.table_from([4]), False, False)
    c = cells(E)["4"]
    assert c.zone == 77 and c.locked and c.fallback and G.door.door_flags.forbidden
    LUA.execute("local E = ...; E.G.W.off = false", E)                # the drawbridge cell is ready now
    r = E.moon_cell(LUA.table_from([4]), False, True)                 # a dry run: said, nothing moved
    assert r.to_bridge and cells(E)["4"].zone == 77
    r = E.moon_cell(LUA.table_from([4]), False, False)
    c = cells(E)["4"]
    assert r.to_bridge and c.zone == "were:7:1" and c.kind == "were" and not c.fallback, dict(r)
    assert not G.door.door_flags.forbidden and G.moved == 1, dict(r)          # unlocked, moved over
    assert c.locked and G.W.st["were:7:1"].raised, dict(r)                    # alone inside: raised, locked
    # in beast form: never moved
    LUA, E = lua_env(cells=1)
    LUA.execute("local E = ...; E.G.W.off = true; E.G.units[4].pos = {x = 1, y = 1, z = 10}", E)
    E.moon_cell(LUA.table_from([4]), False, False)
    E.moon_cell(LUA.table_from([4]), False, False)
    LUA.execute("local E = ...; E.G.W.off = false; E.G.units[4].enemy.normal_race = 9", E)
    r = E.moon_cell(LUA.table_from([4]), False, False)
    assert cells(E)["4"].zone == 77 and not r.to_bridge, dict(r)
    # a reserved door room: the record moved to the drawbridge cell, nobody moved
    LUA, E = lua_env(cells=1)
    LUA.execute("local E = ...; E.G.W.off = true", E)
    E.moon_cell(LUA.table_from([4]), False, False, None, LUA.table_from({"reserve": True}))
    assert cells(E)["4"].zone == 77 and cells(E)["4"].reserved
    LUA.execute("local E = ...; E.G.W.off = false", E)
    r = E.moon_cell(LUA.table_from([4]), False, False, None, LUA.table_from({"reserve": True}))
    c = cells(E)["4"]
    assert c.zone == "were:7:1" and c.kind == "were" and c.reserved and not c.fallback and r.to_bridge, dict(r)
    assert not E.G.moved


@test("lua: a drawbridge cell is never lowered on DF's full-moon date (phase 27, 0); after it, per the release")
def _():
    need_lua()
    LUA, E = lua_env(cells=1)
    G = E.G
    LUA.execute("local E = ...; E.G.units[4].pos = {x = 20, y = 20, z = 10}", E)
    E.moon_cell(LUA.table_from([4]), False, False)
    E.moon_cell(LUA.table_from([4]), False, False)
    c = cells(E)["4"]
    assert c.kind == "were" and c.locked and G.W.st["were:7:1"].raised
    for ph in (27, 0):
        LUA.execute("local E, p = ...; E.df.global.world.world_data = {moon_phase = p}", E, ph)
        r = E.moon_cell(LUA.table_from([]), True, False)
        assert cells(E)["4"] is not None and G.W.st["were:7:1"].raised, (ph, dict(r))
        assert not r.released or len(r.released) == 0, dict(r)
    LUA.execute("local E = ...; E.df.global.world.world_data = {moon_phase = 4}", E)
    r = E.moon_cell(LUA.table_from([]), True, False)
    assert cells(E)["4"] is None and not G.W.st["were:7:1"].raised and len(r.released) == 1, dict(r)


@test("lua source: the change lasts the full-moon date; file sizes")
def _():
    src = ((ROOT / "lua" / "ai-threats-actions.lua").read_text(encoding="utf-8") + "\n"
            + (ROOT / "lua" / "ai-threats-cells.lua").read_text(encoding="utf-8"))
    assert "(ph == 27 or ph == 0)" in src
    for f in ("ai-threats-actions.lua", "ai-threats.lua"):
        assert len((ROOT / "lua" / f).read_bytes().replace(b"\r", b"")) < 60_000, f


finish()
