"""(0.110) 2.3: walls at the cavern seal's doors, what the seal holds, the lure and the hunt no longer waiting for each other.

    python tests/test_110_beasts_seal.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish, need_lua  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None

WORLD = r"""
local src = ...
local G = {t = 100000, tiles = {}, blds = {}, by = {}, cit = {}, units = {}, saved = {}, removed = {}, placed = 0, starts = 0}
local function k(x, y, z) return x .. ',' .. y .. ',' .. z end
G.k = k
local e = setmetatable({}, {__index = _G})
local td = {sealed = {}, cells = {}, openings = {}}
local mods = {
  ['ai-util'] = {abs_tick = function() return G.t end, name_of = function(u) return u.name end,
      site_get = function(key, d) return G.saved[key] or d end, site_put = function(key, v) G.saved[key] = v return true end},
  ['ai-threats'] = {STATE_KEY = 'th', load_state = function() return td end, seal_watch_start = function() G.starts = G.starts + 1 end}}
e.reqscript = function(n) return mods[n] or error('no ' .. n) end
local F = setmetatable({}, {__index = e})
assert(load(src, 'ai-feat-seal', 't', F))()
F.GAME.shape = function(x, y, z) return G.tiles[k(x, y, z)] or 'WALL' end
F.GAME.group = function(x, y, z)
  local function walk(a, b) local s = G.tiles[k(a, b, z)]; local bd = G.by[k(a, b, z)]
      return (s == 'FLOOR' or s == 'RAMP' or s == 'STAIR_UPDOWN') and not (bd and bd.door_flags and bd.door_flags.forbidden) end
  if not walk(x, y) then return nil end
  local seen, q, low = {[k(x, y, z)] = true}, {{x, y}}, nil
  while #q > 0 do local p = table.remove(q); local id = p[1] * 1000 + p[2]; if not low or id < low then low = id end
    for dx = -1, 1 do for dy = -1, 1 do local a, b = p[1] + dx, p[2] + dy
      if not seen[k(a, b, z)] and walk(a, b) then seen[k(a, b, z)] = true; table.insert(q, {a, b}) end end end end
  return low end
F.GAME.find = function(id) return G.blds[tonumber(id)] end
F.GAME.kind = function(b) return b.kind end
F.GAME.at = function(p) return G.by[k(p.x, p.y, p.z)] end
F.GAME.is_wall_plan = function(b) return b.kind == 'Construction' end
F.GAME.constructed = function(p) return G.rock ~= true end
F.GAME.place = function(p) if G.refuse then return false end; G.placed = G.placed + 1; G.by[k(p.x, p.y, p.z)] = {kind = 'Construction', p = p, id = 9000 + G.placed} return true end
F.GAME.unplace = function(b) G.by[k(b.p.x, b.p.y, b.p.z)] = nil return true end
F.GAME.remove = function(p) table.insert(G.removed, k(p.x, p.y, p.z)) return true end
F.GAME.citizens = function() return G.cit end
F.GAME.way = function() return G.way end
F.GAME.way_held = function() return G.way_ok ~= false, 'NOT HELD: no working drawbridge' end
F.GAME.removing = function(p) for _, key in ipairs(G.removed) do if key == k(p.x, p.y, p.z) then return true end end return false end
F.GAME.keep = function(p) for i = #G.removed, 1, -1 do if G.removed[i] == k(p.x, p.y, p.z) then table.remove(G.removed, i) end end end
F.GAME.unit = function(id) return G.units[id] end
F.GAME.dead = function(u) return u.dead end
function G.floor(x1, x2, y1, y2) for x = x1, x2 do for y = y1, y2 do G.tiles[k(x, y, 5)] = 'FLOOR' end end end
function G.door(id, x, y, kind) G.tiles[k(x, y, 5)] = G.tiles[k(x, y, 5)] or 'FLOOR'
  local b = {id = id, centerx = x, centery = y, z = 5, kind = kind or 'Door', door_flags = {forbidden = true}}
  G.blds[id], G.by[k(x, y, 5)] = b, b; return b end
function G.man(name, x, y) table.insert(G.cit, {name = name, pos = {x = x, y = y, z = 5}}) end
-- the masons' work
function G.build() for key, b in pairs(G.by) do if b.kind == 'Construction' then G.by[key] = nil; G.tiles[key] = 'WALL' end end end
function G.dig() for _, key in ipairs(G.removed) do G.tiles[key] = 'FLOOR' end; G.removed = {} end
G.td = td
return {G = G, F = F}
"""


class World:
    """A hall 10-20 by 20-24, a door in its south wall at 15,25, a gallery beyond (26-30), one door 1267 as A's."""

    def __init__(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.E = self.lua.execute(WORLD, (ROOT / "lua" / "ai-feat-seal.lua").read_text(encoding="utf-8"))
        self.G, self.F = self.E.G, self.E.F
        self.G.floor(10, 20, 20, 24)
        self.G.floor(14, 16, 26, 30)
        self.G.door(1267, 15, 25)
        self.G.man("Urist", 12, 21)
        self.G.man("Olin", 18, 22)
        self.seal([1267])

    def seal(self, ids, **kw):
        self.G.td.sealed["all caverns"] = self.lua.table_from(dict({"ids": self.lua.table_from(ids), "tick": self.G.t}, **kw))

    def look(self, dry=False):
        s = self.F.look(dry)
        return [dict(r) for r in s.rows.values()] if s.rows else None

    def walls(self):
        return sorted(self.F.load_state().walls.keys())


@test("lua: A's door 1267: a lock alone for a day, then a wall on each of the three hall tiles beside it, built from the hall; the hall stays joined")
def _():
    need_lua()
    w = World()
    assert w.look()[0]["state"] == "lock" and not w.walls()
    w.G.t += 1200
    assert w.look(True)[0]["state"] == "walling" and not w.walls() and w.G.placed == 0      # (a report does nothing)
    r = w.look()[0]
    assert r["state"] == "walling" and r["need"] == 3 and w.walls() == ["14,24,5", "15,24,5", "16,24,5"], r
    w.look()
    assert w.G.placed == 3                                       # not twice
    w.G.build()
    assert w.look()[0]["state"] == "walled"
    assert w.F.GAME.group(12, 21, 5) == w.F.GAME.group(18, 22, 5)
    # the lock open now, as ten times on 24 Dec: nothing comes through
    w.G.blds[1267].door_flags.forbidden = False
    assert w.F.GAME.group(15, 27, 5) != w.F.GAME.group(12, 21, 5)


@test("lua: found open once, or against a building destroyer: at once")
def _():
    need_lua()
    w = World()
    w.F.found_open(1267)
    assert w.look()[0]["state"] == "walling" and len(w.walls()) == 3
    w = World()
    w.seal([1267], destroyer="Paddlecrevice")
    assert w.look()[0]["state"] == "walling"
    w = World()
    w.F.found_open(1267)
    w.G.blds[1267].door_flags.forbidden = False
    assert w.look()[0]["state"] == "open" and not w.walls()      # (the lock first: its ground can't be told apart)


@test("lua: no wall with a dwarf beyond the door, over a building, on a stair, where it would cut the fort's ground, or at the cavern way")
def _():
    need_lua()

    def state(change):
        w = World()
        change(w.G, w)
        w.F.found_open(1267)
        r = w.look()[0]
        assert not w.walls(), r
        return r["state"]
    assert state(lambda G, w: G.man("Below", 15, 28)) == "beyond"
    assert state(lambda G, w: G.by.__setitem__("16,24,5", w.lua.table_from({"kind": "Trap"}))) == "built"
    assert state(lambda G, w: G.tiles.__setitem__("16,24,5", "RAMP")) == "stairs"
    assert state(lambda G, w: G.tiles.__setitem__("15,25,5", "STAIR_UPDOWN")) == "stairs"
    assert state(lambda G, w: setattr(G, "way", w.lua.eval("{door = {x = 15, y = 25, z = 5}, tunnel = {}}"))) == "way"

    def narrow(G, w):                                            # the hall one tile deep: the walls would halve it
        for x in range(10, 21):
            for y in range(20, 24):
                G.tiles[f"{x},{y},5"] = "WALL"
        for u, x in zip(G.cit.values(), (11, 12)):
            u.pos.x, u.pos.y = x, 24
    assert state(narrow) == "parts"
    # another way leads round the door: it parts nothing, and that is said
    assert state(lambda G, w: (G.floor(21, 22, 20, 30), G.floor(17, 21, 30, 30))) == "round"


@test("lua: the seal opened: planned walls cancelled, built ones marked for removal, dropped once gone; sealed again meanwhile: up again")
def _():
    need_lua()
    w = World()
    w.F.found_open(1267)
    w.look()
    w.G.by["14,24,5"] = None
    w.G.tiles["14,24,5"] = "WALL"
    w.G.td.sealed["all caverns"] = None
    assert w.F.opened() == 3
    assert list(w.G.removed.values()) == ["14,24,5"] and w.G.by["15,24,5"] is None
    assert w.F.opened() == 1 and len(list(w.G.removed.values())) == 1       # marked once a day
    w.G.t += 100
    w.seal([1267])
    w.F.found_open(1267)
    w.G.dig()
    w.G.t += 1300
    assert w.look()[0]["state"] == "walling" and len(w.walls()) == 3
    w.G.build()
    w.G.td.sealed["all caverns"] = None
    assert w.F.act_down(w.lua.table_from({})).left == 3
    w.G.dig()
    assert w.F.opened() == 0 and not w.walls()
    assert w.F.act_down(w.lua.table_from({})).nothing_to_do


@test("lua: seal_keep: the plan renewed, the watcher started, the truth in the answer; a beast with a way in is a leak; off: down")
def _():
    need_lua()
    w = World()
    w.G.units[7] = w.lua.eval("{name = 'Paddlecrevice', pos = {x = 15, y = 28, z = 5}}")
    ask = lambda **k: w.F.act_keep(w.lua.table_from(k))  # noqa: E731
    r = ask(on=True, z1=1, z2=9, beast_ids=w.lua.table_from([7]))
    assert r.ok and r.holds is True and w.G.starts == 1 and r.leak is None, dict(r)
    p = w.G.td.seal_plan
    assert p.layer == "all caverns" and p.tick == w.G.t and p.shut_out and list(p.beast_ids.values()) == [7]
    w.G.floor(17, 22, 30, 30)
    w.G.floor(22, 22, 20, 30)
    w.G.floor(20, 22, 20, 20)
    r = ask(on=True)
    assert r.holds is False and list(r.leak.values()) == ["Paddlecrevice"], dict(r)
    assert list(w.F.report().leak.values()) == ["Paddlecrevice"]
    r = ask(on=False)
    assert r.on is False and w.F.off() and w.F.beat() is None
    w.G.td.sealed["all caverns"] = None
    assert ask(on=True).nothing_to_do


@test("lua: two doors across a corridor two tiles wide: the first one's walls count for the second, and the fort is not cut in two")
def _():
    need_lua()
    w = World()
    for x in range(10, 21):
        for y in (20, 21, 22):
            w.G.tiles[f"{x},{y},5"] = "WALL"                    # the hall: rows 23 and 24 are left
    for u, x in zip(w.G.cit.values(), (11, 19)):
        u.pos.x, u.pos.y = x, 23
    w.G.floor(14, 16, 18, 21)
    w.G.door(1268, 15, 22)                                      # the second door, in the north wall, a gallery beyond it
    w.seal([1267, 1268], destroyer="Paddlecrevice")
    rows = {r["door"]: r for r in w.look()}
    assert rows[1267]["state"] == "walling" and rows[1268]["state"] == "parts", rows
    w.G.build()
    assert w.F.GAME.group(11, 23, 5) == w.F.GAME.group(19, 23, 5)
    assert {r["door"]: r for r in w.look()}[1268]["state"] == "parts"


@test("lua: a hatch is judged by the ground under it: a dwarf below, or a level that can't be read, and nothing is walled")
def _():
    need_lua()

    def hatch(below, man=None):
        w = World()
        w.G.door(77, 12, 24, "Hatch")
        w.G.tiles["12,24,5"] = "STAIR_DOWN"
        if below:
            w.G.tiles["12,24,4"] = "FLOOR"
        if man:
            w.lua.eval("function(G) table.insert(G.cit, {name = 'Below', pos = {x = 12, y = 24, z = 4}}) end")(w.G)
        for x in range(10, 21):                                 # (in a corner of the hall: its walls part nothing)
            w.G.tiles[f"{x},24,5"] = "WALL" if x != 12 else "STAIR_DOWN"
        w.seal([77], destroyer="x")
        return w.look()[0], w.walls()
    row, walls = hatch(True)
    assert row["state"] == "walling" and len(walls) == 3, (row, walls)
    row, walls = hatch(True, man=True)
    assert row["state"] == "beyond" and not walls, row
    row, walls = hatch(False)
    assert row["state"] == "unread" and not walls, row


@test("lua: the door broken: walled only when every wall it needed stands; a record is no wall")
def _():
    need_lua()
    w = World()
    w.F.found_open(1267)
    w.look()
    w.G.by["14,24,5"] = None
    w.G.tiles["14,24,5"] = "WALL"
    w.G.blds[1267] = None
    r = w.look()[0]
    assert r["state"] == "lost" and r["built"] == 1 and r["need"] == 3, r
    w.G.build()
    assert w.look()[0]["state"] == "walled"


@test("lua: a wall the game would not place leaves no claim: what others build on that tile later is not taken down, nor another's plan of a wall")
def _():
    need_lua()
    w = World()
    w.F.found_open(1267)
    w.G.refuse = True
    assert w.look()[0]["state"] == "walling" and not w.walls()
    w.G.by["15,24,5"] = w.lua.eval("{kind = 'Construction', id = 5, p = {x = 15, y = 24, z = 5}}")
    w.G.td.sealed["all caverns"] = None
    assert w.F.opened() == 0 and w.G.by["15,24,5"] is not None
    w = World()
    w.F.found_open(1267)
    w.look()
    w.G.by["15,24,5"] = w.lua.eval("{kind = 'Construction', id = 5, p = {x = 15, y = 24, z = 5}}")     # ours cancelled, another's there
    w.G.td.sealed["all caverns"] = None
    w.F.opened()
    assert w.G.by["15,24,5"] is not None and w.G.by["14,24,5"] is None


@test("lua: sealed again before the walls were down: the miners called back, and one still being taken down is no wall")
def _():
    need_lua()
    w = World()
    w.F.found_open(1267)
    w.look()
    w.G.build()
    w.G.td.sealed["all caverns"] = None
    assert w.F.opened() == 3 and len(list(w.G.removed.values())) == 3
    w.seal([1267])
    w.F.found_open(1267)
    r = w.look()[0]
    assert not list(w.G.removed.values()) and r["state"] == "walled", r
    w.F.GAME.keep = w.lua.eval("function() error('refused') end")
    w.G.removed[1] = "15,24,5"
    r = w.look()[0]
    assert r["state"] == "walling" and r["built"] == 2, r


@test("lua: a door of the cavern way holds only when the way's bridge is up, its plug built or its rock whole")
def _():
    need_lua()
    from effects import beasts_seal_proof as E
    w = World()
    w.G.way = w.lua.eval("{door = {x = 15, y = 25, z = 5}, tunnel = {}}")
    assert w.look()[0]["state"] == "way"
    w.G.way_ok = False
    r = w.look()[0]
    assert r["state"] == "way_open" and "NOT HELD" in r["why"] and r["state"] not in E.HELD, r
    assert w.F.act_keep(w.lua.table_from({"on": True})).holds is False


# ---- the planner -------------------------------------------------------------------------------

BEAST = {"id": 16704, "name": "Paddlecrevice", "kind": "forgotten beast", "layer": "Cavern1", "flier": True}


class Ctx:
    def __init__(self, memory=None, **cfg):
        self.cfg, self.memory = dict(PLANNER_CONFIG, **cfg), memory or Memory()


def fort(sec, sealed=True, tick=100000):
    from test_threats import fort as base
    s = base({"sealed": {"all caverns": {"doors": 1}} if sealed else {}})
    s["date"] = dict(s.get("date") or {}, tick=tick)
    s["deep"] = {"caverns": [{"name": "Cavern1", "z_top": 146, "z_bottom": 123}], "dangers": [], "unseen": [BEAST] if sealed else []}
    s["seal_walls"] = sec
    return s


def ask(rule, s, ctx=None, before=()):
    out, notes = list(before), []
    rule(s, ctx or Ctx(), out, notes)
    return [p.action for p in out[len(before):]], notes


@test("planner: the seal kept once a day with the seal call's own fields; not beside a seal call, nor with nothing below; walls left: down")
def _():
    import planner_seal_proof as S
    from planner_core import Proposal
    sec = {"on": True, "sealed": True, "walls": 0, "built": 0, "rows": [{"door": 1267, "state": "round", "why": "another way leads round it"}]}
    got, notes = ask(S.keep_rule, fort(sec))
    assert got == [{"type": "seal_keep", "on": True, "z1": 123, "z2": 146, "beast_zs": [[123, 146]], "beast_ids": [16704]}], got
    assert "door 1267 holds by its lock only" in notes[0]
    assert not ask(S.keep_rule, fort(sec), before=[Proposal("seal_cavern", {"type": "seal_cavern"}, "", 1)])[0]
    s = fort(sec)
    s["deep"]["unseen"] = []
    assert not ask(S.keep_rule, s)[0] and not ask(S.keep_rule, fort({}))[0]
    left = {"on": True, "walls": 3, "built": 3}
    assert ask(S.down_rule, fort(left, sealed=False))[0] == [{"type": "seal_walls_down"}] and not ask(S.down_rule, fort(left))[0]
    assert ask(S.off_rule, fort(sec))[0] == [{"type": "seal_keep", "on": False}] and not ask(S.off_rule, fort(dict(sec, on=False)))[0]
    # (r2) a wall whose removal failed: asked again though it reads off, and off with a wall left is no effect
    assert ask(S.off_rule, fort(dict(sec, on=False, walls=2)))[0] == [{"type": "seal_keep", "on": False}]
    from effects import beasts_seal_proof as E
    off = {"on": False}
    assert E.EFFECTS[0]["check"]({}, fort(dict(sec, on=False, walls=2)), off, {}) is False
    assert E.EFFECTS[0]["check"]({}, fort(dict(sec, on=False)), off, {}) is True


@test("planner: a leak a day long: the entrances mapped again, once a week; closed: forgotten")
def _():
    import planner_seal_proof as S
    ctx, sec = Ctx(), {"on": True, "sealed": True, "walls": 0, "rows": [], "leak": ["Paddlecrevice"]}
    assert not ask(S.leak_rule, fort(sec), ctx)[0]
    assert ask(S.leak_rule, fort(sec, tick=101300), ctx)[0] == [{"type": "scan_entrances"}]
    # (r2) proposed is not done: again half a day later; the week runs from the scan the game answered
    assert not ask(S.leak_rule, fort(sec, tick=101500), ctx)[0] and ask(S.leak_rule, fort(sec, tick=102000), ctx)[0]
    from planner_core import abs_tick
    S.record({"type": "scan_entrances"}, {"ok": False}, ctx.memory, abs_tick(fort(sec, tick=102000)))
    assert "asked" not in ctx.memory.ext["seal"]["leak"]
    S.record({"type": "scan_entrances"}, {"ok": True}, ctx.memory, abs_tick(fort(sec, tick=102000)))
    got, notes = ask(S.leak_rule, fort(sec, tick=103000), ctx)
    assert not got and "can still walk" in notes[0]
    assert ask(S.leak_rule, fort(sec, tick=102000 + 7 * 1200), ctx)[0]
    ask(S.leak_rule, fort(dict(sec, leak=None), tick=112000), ctx)
    assert "leak" not in ctx.memory.ext["seal"]


@test("the lure stands back only for a fight that can come: a beast never seen is the lure's, or held by the seal and said once")
def _():
    import planner_lure as L
    import planner_threats as T
    was = T.beast_tactic
    T.beast_tactic = lambda *a, **k: {"ready": True, "tactic": "melee", "why": "3 to 1"}
    try:
        def go(unseen, cand=False, **cfg):
            s = fort({})
            s["threats"]["sealed"]["all caverns"]["days"] = 30
            row = dict(BEAST, cavern=True)
            s["deep"] = dict(s["deep"], unseen=[BEAST] if unseen else [], dangers=[] if unseen else [BEAST])
            s["lures"] = {"lures": [], "beasts": [row], "mechanisms": 20,
                          "candidates": [{"key": "a", "fits": True, "x": 1, "y": 2, "length": 6}] if cand else []}
            out, notes = [], []
            L._lure_rule(s, dict(PLANNER_CONFIG, **cfg), out, notes, Memory())
            return [p.action["type"] for p in out], " ".join(notes)
        assert "the seal opens for the fight" in go(False)[1]
        acts, notes = go(True)
        assert not acts and "held below by the seal alone" in notes, notes
        assert go(True, cand=True)[0] == ["build_lure"] and not go(False, cand=True)[0]
        assert "the seal opens for the fight" in go(True, seal_on=False)[1]
    finally:
        T.beast_tactic = was


@test("the effects read these reports")
def _():
    from effects import beasts_seal_proof as E
    r = fort({"on": True, "sealed": True, "walls": 3, "found_open": 2, "rows": [{"state": "walled"}, {"state": "lock"}], "leak": ["x"]})
    assert E.lock_only(r) == 1 and E.found_open(r) == 2 and E.leaking(r) == 1
    assert E.EFFECTS[0]["check"]({}, r, {"on": True}, {}) is False and E.EFFECTS[1]["check"]({}, r, {}, {}) is False
    for m in E.MEASURES:
        assert m["read"]({}) is None
    for e in E.EFFECTS:
        assert e["check"]({}, {}, {}, {}) is None


if __name__ == "__main__":
    finish()
