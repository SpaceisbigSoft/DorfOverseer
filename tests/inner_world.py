"""(0.120, package 6) The drawn fort of tests/defence_world.py with a bridge inside it (lua/ai-inner-*): not a test file itself.

The real ai-gates walk, ai-defence-works todo and the four ai-inner modules. The fort: a room x 31-45, y 43-57 on z 100 with beds, food
and drink (the way in from the west and the stair at 40,50 open on it), and east of it a hall 3 wide, x 46-58, y 49-51, to a work
room x 59-65, y 45-55 with nothing in it. The usual bridge: x 48, y 50, its near side the room, its far side the work room.
"""
from __future__ import annotations

import json

from defence_world import ROOT, World, back

SITE = {"who": "test", "x": 48, "y": 50, "z": 100, "dx": 1, "dy": 0, "half": 1}
HOME, FAR = (44, 50, 100), (62, 50, 100)
GLUE = r"""
local W, src = ...
W.set(46, 58, 49, 51, 100, 'FLOOR')
W.set(59, 65, 45, 55, 100, 'FLOOR')
W.home = {beds = 9, food = 90, drink = 90}      -- what lies in the room; W.far: in the work room
W.far = {beds = 0, food = 0, drink = 0}
W.items, W.floors, W.breaches, W.kept, W.lines = 0, {}, {}, nil, {}
W.other_units = {}
W.U.dig_keep_off = function(name, tiles) W.kept = tiles end
W.U.units_active = function()
    local units = {}
    for _, u in ipairs(W.folk) do units[#units + 1] = u end
    for _, u in ipairs(W.other_units) do units[#units + 1] = u end
    return units
end
W.watched = 0
function W.inner()                              -- the modules loaded anew, as after a reload of the save
    for _, n in ipairs({'plan', 'game', 'bridge', 'watch'}) do W.load('ai-inner-' .. n, src[n]) end
    local GM = W.mods['ai-inner-game']
    local g = GM.GAME
    GM.dfhack.units.isDead = function(u) return u.dead == true end
    GM.dfhack.units.getPosition = function(u) return u.pos.x, u.pos.y, u.pos.z end
    g.halted = function() return W.halted == true end
    g.count = function(side)
        local o = {beds = 0, food = 0, drink = 0, folk = 0}
        for _, r in ipairs({{44, 45, W.home}, {60, 46, W.far}}) do
            if side.has(r[1], r[2], 100) then for k, v in pairs(r[3]) do o[k] = o[k] + v end end
        end
        for _, u in ipairs(W.folk) do if side.has(u.pos.x, u.pos.y, u.pos.z) then o.folk = o.folk + 1 end end
        return o
    end
    g.folk = function()
        local o = {}
        for _, u in ipairs(W.folk) do o[#o + 1] = {x = u.pos.x, y = u.pos.y, z = u.pos.z, stays = u.stays, thirst = u.thirst, hunger = u.hunger} end
        return o
    end
    g.floors = function() return W.floors end
    g.stairs = function() return {{x = 40, y = 50, z_top = 100, z_bottom = 90}} end
    g.items_on = function() return W.items end
    g.breaches = function() return W.breaches end
    g.lever_spot = function(w, sides, ok)
        for y = 44, 56 do
            local p = {x = 31, y = y, z = 100}
            if sides.home.has(31, y, 100) and ok(p) then return p end
        end
    end
    g.project_open = function() return W.project == true end
    g.hold = function(r)                        -- (the older fixture looks at a building's first tile alone)
        if W.hold then return true end
        for _, u in ipairs(W.folk) do
            local q, b = u.pos, r.b
            if q.z == b.z and q.x >= b.x and q.x <= b.x + b.w - 1 and q.y >= b.y and q.y <= b.y + b.h - 1 then return true end
        end
        return false
    end
    g.link = function(l, b) return W.WK.GAME.link(l, b) end
    g.mechanisms = function() return W.mech end
    g.say = function(t) table.insert(W.lines, t) end
    g.dangers = function()
        if W.unread then error('unread') end
        local o = {}
        for _, v in ipairs(W.dangers) do o[#o + 1] = {x = v.x, y = v.y, z = v.z, inside = v.x >= 31} end
        return o
    end
    W.IB, W.IW, W.IG, W.IP = W.mods['ai-inner-bridge'], W.mods['ai-inner-watch'], GM, W.mods['ai-inner-plan']
    W.changed()
end
W.inner()
"""
KEY = "ai-overseer/inner-bridges"


class Inner(World):
    """on: both switches on. The dwarves (6) stand in the room by the stair."""

    def __init__(self, on=True, folk=6):
        super().__init__(on=(), folk=0)
        src = {n: (ROOT / "lua" / f"ai-inner-{n}.lua").read_text(encoding="utf-8") for n in ("plan", "game", "bridge", "watch")}
        self.lua.eval("function(t, ...) return assert(load(t))(...) end")(GLUE, self.W, self.lua.table_from(src))
        for i in range(folk):
            self.W.dwarf(34 + i, 46, 100)
        self.W.scan()
        if on:
            self.do("set_switches", {"on": True, "raise": True})

    def lt(self, v):
        if isinstance(v, dict):
            return self.lua.table_from({k: self.lt(x) for k, x in v.items()})
        if isinstance(v, (list, tuple)):
            return self.lua.table_from([self.lt(x) for x in v])
        return v

    def do(self, name, *args):
        """A function of ai-inner-bridge; its answer as Python data."""
        r = self.W.IB[name](*[self.lt(a) for a in args])
        return back(r[0] if isinstance(r, tuple) else r)

    def ask(self, **more):
        r = self.do("ask", {**SITE, **more})
        assert r["ok"], r
        return r["id"]

    def record(self):
        return back(self.W.site[KEY])

    def row(self, id=1):
        rows = self.do("report")["bridges"]
        return next((r for r in (rows.values() if isinstance(rows, dict) else rows) if r["id"] == id), None)

    def reload(self):
        """The save written as JSON and read back, every module loaded anew, its watch begun."""
        self.do("unload")
        self.W.site[KEY] = self.lt(json.loads(json.dumps(self.record())))
        self.W.timers = self.lua.table_from([])
        self.W.inner()
        self.do("keep_ground")
        self.do("watch_ensure")

    def foe(self, *at):
        """One danger at (x, y, z), or none."""
        self.W.foe(*at)

    def up(self):
        """Is the bridge that stands raised?"""
        b = next((b for b in self.W.bld.values() if b.kind == "Bridge" and not b.gone), None)
        return None if b is None else bool(b.up)

    def ready(self, most=40, reload_each=False, **more):
        """Asked, built, linked and tested: its id."""
        i = self.ask(**more)
        for _ in range(most):
            if self.do("state", i) == "ready":
                return i
            self.do("step", i, {"gates": 0})
            if reload_each:
                self.reload()
            self.W.work()
            self.pass_(300)
            if reload_each:
                self.reload()
        raise AssertionError((self.do("report"), back(self.W.IW.LOOK_ERROR)))
