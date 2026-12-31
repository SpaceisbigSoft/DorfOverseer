"""(0.110 5.8) The cavern way opened for good, played out day by day.

A small fort over a cavern, its tiles, buildings and DF's job list held here, the real
Lua files (way, open, site, dig, ways, plug, way-guard) and the real brain rule on top:
  * DF's rule (seen in fort A's report, "Dig, no worker (dessource)", 0 marked): a dig mark is turned into a job on the list and leaves the tile; the job
    waits some days for a miner, who digs it only if he can walk beside it;
  * a building is built, a lever linked, only if its site can be walked to.
With the switch off the night of 24 Dec comes back (B: the last tile never dug; A: the
drawbridge never built behind its own shut hatch). With it on the way stands open.

    python tests/test_110_caverns_open.py
"""

from __future__ import annotations

import sys
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish, need_lua  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
import planner_cavern_way as CW  # noqa: E402

DAY = 1200
SITE = "ai-overseer/cavern-way"
MODS = ("way", "open", "site", "dig", "ways", "plug")

WORLD = r"""
local srcs, W = ...
local function k(x, y, z) return x .. ',' .. y .. ',' .. z end
W.site, W.links, W.bld, W.jobs, W.next = {}, {}, {}, {}, 100
W.k = k
local U = {site_get = function(key, def) return W.site[key] or def end, site_put = function(key, v) W.site[key] = v end,
           abs_tick = function() return W.now end, citizens = function() return W.cits end, dig_forbidden = function() end,
           item_free = function() return true end}
local function info(x, y, z)
    local t = W.tile(x, y, z)
    if not t then return nil end
    return {shape = t.shape, material = t.material, feature = t.feature, liquid = t.liquid, designated = t.mark ~= nil,
            building = W.bld[k(x, y, z)] ~= nil}
end
local function place(mode, cells, z, x, y, _, dry)
    local n = 0
    for _, c in ipairs(cells) do
        local cx, cy = x + c.x, y + c.y
        local t = W.tile(cx, cy, z)
        if mode == 'dig' then
            local rock = t and t.shape == 'WALL'
            if rock or (t and c.text:sub(1, 1) == 'j' and t.shape == 'FLOOR') then
                n = n + 1
                if not dry then W.setmark(cx, cy, z, c.text:sub(1, 1)); W.marks = (W.marks or 0) + 1 end
            end
        else
            n = n + 1
            if not dry then
                W.next = W.next + 1
                local kind = ({T = 'Trap', H = 'Hatch', d = 'Door', g = 'Bridge'})[c.text:sub(1, 1)]
                local b = {id = W.next, kind = kind, x = cx, y = cy, z = z, centerx = cx, centery = cy, x1 = cx, x2 = cx,
                           y1 = cy, y2 = cy, built = false, since = W.now, jobs = {}, name = '', trap_type = 'Lever',
                           door_flags = {closed = kind == 'Hatch' or kind == 'Door', forbidden = false},
                           gate_flags = {raised = false}}
                function b:getType() return self.kind end
                function b:getBuildStage() return self.built and 1 or 0 end
                function b:getMaxBuildStage() return 1 end
                W.bld[k(cx, cy, z)] = b
            end
        end
    end
    return {[mode .. '_designated'] = n}
end
local B = {tile_info = info, elevation_offset = function() return 0 end, stat = function(st, key) return st[key] or 0 end,
           quickfort_apply = function(mode, cells, z, x, y, a, dry) return place(mode, cells, z, x, y, a, dry) end,
           qf_try = function(mode, cells, z, x, y, dry, need)
               if place(mode, cells, z, x, y, nil, true).dig_designated < need then return false end
               if not dry then place(mode, cells, z, x, y) end
               return true
           end,
           registry_report = function() return W.registry end, job_tiles = function() return {} end}
local function byid(id) for _, b in pairs(W.bld) do if b.id == id then return b end end end
local G = {lever_links = function() return W.links end, free_mechanism_count = function() return 9 end,
           link_lever = function(l, t) byid(l).jobs[1] = {job_type = 'Link', target = t, since = W.now}; return {ok = true} end,
           bridge_hold = function() return false end,
           pull_instant = function(id)
               W.pulls = (W.pulls or 0) + 1
               for target, ls in pairs(W.links) do for _, l in ipairs(ls) do if l == id then
                   local b = byid(target)
                   if b.kind == 'Hatch' then b.door_flags.closed = not b.door_flags.closed
                   else b.gate_flags.raised = not b.gate_flags.raised end
               end end end
               return true
           end}
local mods = {['ai-util'] = U, ['ai-builder'] = B, ['ai-gates'] = G,
              ['ai-lure'] = {great_beasts = function() return W.beasts end, held_open = function() return {} end},
              ['ai-threats'] = {load_state = function() return {sealed = W.sealed} end},
              ['ai-status'] = {is_halted = function() return false end}, ['ai-well-safety'] = {}}
local env = setmetatable({}, {__index = _G})
env.reqscript = function(n) return mods[n] or error('no module ' .. n) end
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.require = function() return {listpairs = function(l) return ipairs(W.joblist()) end} end
env.df = {building_type = setmetatable({}, {__index = function(_, kk) return kk end}), trap_type = {Lever = 'Lever'},
          tile_dig_designation = {No = 0},
          job_type = {PullLever = 'PullLever', LinkBuildingToTrigger = 'Link', Dig = 'Dig',
                      CarveUpDownStaircase = 'i', CarveDownwardStaircase = 'j', CarveUpwardStaircase = 'u'},
          building = {find = byid},
          global = {world = {units = {active = {}}, jobs = {list = {}},
                             items = {other = {DOOR = {{}}, ANY_WEBS = {}}}}}}
setmetatable(env.df.global.world.jobs.list, {__index = function(_, kk)
    if kk ~= 'next' then return nil end
    local head
    for _, j in ipairs(W.joblist()) do head = {item = j, next = head} end
    return head
end})
env.dfhack = {buildings = {findAtTile = function(p) return W.bld[k(p.x, p.y, p.z)] end},
              maps = {getWalkableGroup = function(p) return W.group(p.x, p.y, p.z) end,
                      getTileFlags = function(x, y, z) return setmetatable({}, {__newindex = function(_, kk, v)
                          if kk == 'dig' then W.setmark(x, y, z, nil) end end}) end,
                      getTileBlock = function() return {flags = {}} end},
              job = {getWorker = function(j) return j.worker end, removeJob = function(j) W.jobs[j.key] = nil; return true end},
              timeout = function() return 1 end, timeout_active = function() return true end,
              gui = {showAnnouncement = function() end}, units = {}}
env.COLOR_YELLOW, env.COLOR_GREEN, env.COLOR_LIGHTRED = 14, 10, 12
for name, src in pairs(srcs) do
    local e = setmetatable({}, {__index = env})
    mods[name] = e
end
for name, src in pairs(srcs) do assert(load(src, name, 't', mods[name]))() end
-- the survey of the other ways into the cavern has its own tests (test_106_caverns): shut here
local ways = mods['ai-cavern-ways']
ways.advance = function() ways.SURVEY = {done = {at = W.now}} return true end
ways.verdict = function() return {complete = true, closed = true, open = {}, n_open = 0} end
W.env, W.mods = mods['ai-cavern-way'], mods
return W
"""

NEAR = [(dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy]
UP, DOWN = ("STAIR_UP", "STAIR_UPDOWN"), ("STAIR_DOWN", "STAIR_UPDOWN")


class Fort:
    """The game: tiles, buildings, jobs. A miner takes a waiting job `lag` days after it was made."""

    def __init__(self, open_on=True, lag=3, cave_x=30, cavity=False):
        need_lua()
        from lupa.lua53 import LuaRuntime
        self.lua = L = LuaRuntime(unpack_returned_tuples=True)
        self.tiles, self.groups, self.lag = {}, None, lag
        for x in range(10, 16):
            for y in range(10, 16):
                self.tiles[x, y, 20] = L.table_from({"shape": "FLOOR", "material": "STONE"})
                if cavity:           # another room right under this one: no stair can go down
                    self.tiles[x, y, 19] = L.table_from({"shape": "FLOOR", "material": "STONE"})
        for x in range(cave_x, 61):
            for y in range(0, 31):
                self.tiles[x, y, 5] = L.table_from({"shape": "FLOOR", "material": "STONE", "feature": True})
                for z in (6, 7, 8):
                    self.tiles[x, y, z] = L.table_from({"shape": "EMPTY", "material": "AIR", "feature": True})
        W = L.table_from({"now": 1000})
        self.solid = L.table_from({"shape": "WALL", "material": "STONE"})
        W.tile = self.tile
        W.setmark = self.setmark
        W.joblist = lambda: L.table_from([j for j in W.jobs.values()])
        W.group = self.group
        W.beasts, W.sealed = L.table_from([]), L.table_from({})
        W.cits = L.table_from([L.table_from({"id": 1, "pos": L.table_from({"x": 15, "y": 15, "z": 20})})])
        W.registry = L.table_from([L.table_from({"kind": "storage", "phase": "done", "z": 20, "bounds": L.table_from(
            {"x1": 10, "y1": 10, "x2": 15, "y2": 15})})])
        srcs = L.table_from({f"ai-cavern-{m}": __import__("lua_modules_util").hub_src(f"ai-cavern-{m}.lua")
                             for m in MODS} | {"ai-way-guard": (ROOT / "lua" / "ai-way-guard.lua").read_text(encoding="utf-8")})
        self.W = L.execute(WORLD, srcs, W)
        self.cfg = dict(PLANNER_CONFIG, caverns_open_on=open_on)
        if not open_on:
            self.W.mods["ai-cavern-ways"].set_switches(L.table_from({"open": False}), False)
        self.memory, self.log, self.dug = Memory(), [], 0

    def tile(self, x, y, z):
        if not (0 <= x < 80 and 0 <= y < 60 and 0 <= z < 30):
            return None
        return self.tiles.get((int(x), int(y), int(z)), self.solid)

    def setmark(self, x, y, z, text):
        k = (int(x), int(y), int(z))
        if text is None and k not in self.tiles:
            return
        if k not in self.tiles:
            self.tiles[k] = self.lua.table_from({"shape": "WALL", "material": "STONE"})
        self.tiles[k].mark = text

    def bld(self, k):
        return self.W.bld[f"{k[0]},{k[1]},{k[2]}"]

    def passable(self, k):
        t = self.tiles.get(k)
        if t is None or t.shape in ("WALL", "EMPTY"):
            return False
        b = self.bld(k)
        return not (b is not None and b.built and b.kind == "Bridge" and b.gate_flags.raised)

    def flood(self, start):
        seen, q = {start}, deque([start])
        while q:
            x, y, z = q.popleft()
            nxt = [(x + dx, y + dy, z) for dx, dy in NEAR]
            here = self.tiles[x, y, z].shape
            if here in DOWN and self.tiles.get((x, y, z - 1)) is not None and self.tiles[x, y, z - 1].shape in UP \
                    and not self.hatched((x, y, z)):
                nxt.append((x, y, z - 1))
            up = self.tiles.get((x, y, z + 1))
            if here in UP and up is not None and up.shape in DOWN and not self.hatched((x, y, z + 1)):
                nxt.append((x, y, z + 1))
            for n in nxt:
                if n not in seen and self.passable(n):
                    seen.add(n)
                    q.append(n)
        return seen

    def hatched(self, k):
        """a hatch on a lever, shut: nobody opens it"""
        b = self.bld(k)
        return b is not None and b.kind == "Hatch" and b.built and b.door_flags.closed and self.W.links[b.id] is not None

    def fort(self):
        if self.groups is None:
            self.groups = self.flood((15, 15, 20))
        return self.groups

    def group(self, x, y, z):
        k = (int(x), int(y), int(z))
        return 1 if k in self.fort() else (2 if self.passable(k) else 0)

    def beside(self, k):
        x, y, z = k
        if any((x + dx, y + dy, z) in self.fort() for dx, dy in NEAR) or k in self.fort():
            return True
        a = (x, y, z + 1)                   # from the stair above
        return a in self.fort() and self.tiles[a].shape in DOWN and not self.hatched(a)

    def day(self):
        """A day of the game: marks into jobs, jobs done, buildings and links done."""
        W, L = self.W, self.lua
        now = W.now
        self.groups = None
        for k, t in list(self.tiles.items()):
            if t.mark:
                key = f"{k[0]},{k[1]},{k[2]}"
                if self.beside(k):           # DF makes a job of a mark a miner could stand at, and clears the mark
                    if W.jobs[key] is not None:
                        t.mark = None
                        continue
                    W.next += 1
                    W.jobs[key] = L.table_from({"id": W.next, "key": key, "text": t.mark, "since": now, "job_type":
                                                "Dig" if t.mark == "d" else t.mark,
                                                "pos": L.table_from(dict(zip("xyz", k)))})
                    t.mark = None
        for key, j in list(W.jobs.items()):
            k = (j.pos.x, j.pos.y, j.pos.z)
            # called, and then two looks in a row with the way down open (the walk takes about a day)
            j.walk = (j.walk or 0) + 1 if now - j.since >= self.lag * DAY and self.beside(k) else 0
            if j.walk >= 2:
                self.tiles[k] = L.table_from({"material": "STONE", "shape": {"d": "FLOOR", "j": "STAIR_DOWN", "i":
                                              "STAIR_UPDOWN", "u": "STAIR_UP"}[j.text]})
                W.jobs[key] = None
                self.dug += 1
                self.groups = None
        for key, b in list(W.bld.items()):
            k = (b.x, b.y, b.z)
            if not b.built and now - b.since >= 2 * DAY and self.beside(k):
                b.built, self.groups = True, None
            j = b.jobs[1]
            if j is not None and now - j.since >= DAY:
                t = next(x for x in W.bld.values() if x.id == j.target)
                if self.beside((t.x, t.y, t.z)):
                    W.links[t.id] = L.table_from([b.id])
                    b.jobs[1] = None
        W.now = now + DAY
        self.groups = None

    def report(self):
        layers = self.lua.table_from({"list": self.lua.table_from([self.lua.table_from(
            {"name": "Cavern1", "z_top": 8, "z_bottom": 2, "discovered": True})])})
        self.layers = layers
        return py(self.W.env.report(layers))

    def cycle(self, **state):
        """One look of the brain and what it asked for, done."""
        w = self.report()
        s = {"date": {"year": 1 + self.W.now // (336 * DAY), "tick": self.W.now % (336 * DAY)}, "dwarves": {"total": 60},
             "settings": {}, "buildings": {"workshops": {}}, "others_on_map": {}, "deep": {}, "threats": {},
             "lures": {}, "cavern_way": w, **state}
        props, notes = [], []
        CW._cavern_way_rule(s, self.cfg, props, notes, self.memory)
        for p in props:
            a = p.action
            if a.get("type") != "cavern_way":
                continue
            if a["step"] == "build":
                r = py(self.W.env.build_step(self.lua.table_from({"caution": 0, "unfound_ok": True}), False, self.layers))
            else:
                r = py(self.W.env.set_gate(a["step"] == "open", a.get("why"), False, False))
            self.log.append((self.W.now // DAY, a["step"], r.get("stage") or r.get("gate") or r.get("error")))
        self.groups = None
        return w, notes

    def play(self, days, until=None, **state):
        for n in range(days):
            w, _notes = self.cycle(**state)
            if until and until(w):
                return n
            self.day()
        return None

    def count(self, stage):
        return sum(1 for r in self.log if r[2] == stage)


def py(v):
    if v is None or isinstance(v, (int, float, str, bool)):
        return v
    try:
        ks = list(v.keys())
    except AttributeError:
        return v
    if ks and all(isinstance(k, int) for k in ks):
        return [py(v[k]) for k in sorted(ks)]
    return {k: py(v[k]) for k in ks}


READY = lambda w: w["state"] == "ready" and w["gate"] == "closed"      # noqa: E731


@test("a saved mining recall holds both cavern-way dig stages for that exact plan")
def _():
    f = Fort()
    f.report()
    args = f.lua.table_from({"unfound_ok": True})
    for _attempt in range(20):
        result = py(f.W.env.build_step(args, False, f.layers))
        if f.W.site[SITE] and f.W.site[SITE].plan:
            break
    else:
        assert False, result
    f.lua.execute("""
        local w, pure, game = ...
        for i, src in ipairs({pure, game}) do
            local name = i == 1 and 'ai-mine-recall' or 'ai-mine-recall-game'
            local env = setmetatable({}, getmetatable(w.env))
            w.mods[name] = env
            assert(load(src, name, 't', env))()
        end
    """, f.W, *( (ROOT / "lua" / f"ai-mine-{name}.lua").read_text(encoding="utf-8")
                 for name in ("recall", "recall-game")))
    mine = f.W.mods["ai-mine-recall-game"]
    ground = mine.grounds()[1]
    saved = mine.load()
    saved.incidents = f.lua.table_from({ground.id: f.lua.table_from({"active": True})})
    f.W.site["ai-overseer/mine-ground"] = saved
    # Try the stalled retry first, then remove a mark to trigger initial dig again.
    marked = [(k, t.mark) for k, t in f.tiles.items() if t.mark]
    assert marked
    f.W.site[SITE].dig_stalled = True
    original_marks = f.W.marks
    for stage in ("digging", "dig"):
        assert f.W.env.status(f.W.site[SITE]).state == stage
        for dry in (True, False):
            result = py(f.W.env.build_step(args, dry, f.layers))
            assert "recalled" in str(result.get("why") or result.get("error")), result
            assert f.W.marks == original_marks
        f.setmark(*marked[0][0], None)
    # An older recall at identical coordinates must never hold a newly booked plan.
    f.W.site[SITE].started += 1
    assert py(f.W.env.build_step(args, False, f.layers)).get("stage") == "dig"
    assert f.W.marks > original_marks


@test("B: a miner takes a job days after DF made it. Off: the last tile is marked, 'lost' and marked again for a year, "
      "never dug; on: the way stands, shut, within a year, its last tile marked once")
def _():
    old = Fort(open_on=False)
    old.play(500)
    assert not old.report().get("breached"), old.report()
    assert old.count("breach") >= 3 and old.count("raise_for_breach") >= 3 and old.count("dig") > 30, old.log[-20:]
    new = Fort()
    n = new.play(336, READY)
    assert n is not None, (new.report(), new.log[-20:])
    assert new.count("breach") == 1 and new.count("raise_for_breach") == 1 and new.count("dig") == 1, new.log
    w = new.report()
    assert w["guard"] == "bridge" and w["bridge_up"] and w["hatch_closed"] and w["door_id"], w


@test("A: a dead end of the fort touches the column and the hatch is linked and shut before the drawbridge is built. "
      "Off: the bridge is never built; on: the gate is opened for its builders and the way stands")
def _():
    for on in (False, True):
        f = Fort(open_on=on, lag=0)
        f.play(200, lambda w: w["state"] == "hatch")
        p = f.W.site[SITE].plan
        f.tiles[p.top.x + 1, p.top.y, 12] = f.lua.table_from({"shape": "FLOOR", "material": "STONE"})
        # the hatch placed, built and linked by itself; the drawbridge placed after it (A: 6 days later)
        f.W.env.build_step(f.lua.table_from({}), False, f.layers)
        br = f.bld((p.tunnel[1].x, p.tunnel[1].y, p.tunnel[1].z))
        if br is not None:
            br.since = f.W.now + 40 * DAY
        n = f.play(250, READY)
        w = f.report()
        if on:
            assert n is not None and w["breached"], (w, f.log[-12:])
            assert f.count("open_for_bridge") >= 1, f.log
        else:
            assert n is None and not w["breached"] and "bridge" in w["state"], (w, f.log[-12:])


@test("C, F: another room lies right under every free floor. Off: no way found; on: a passage through rock to a stair of "
      "its own, both levers in it, and the way stands")
def _():
    old = Fort(open_on=False, cavity=True)
    old.play(40)
    w = old.report()
    assert w["state"] == "refused" and "not solid rock under the stair" in w["why"], w
    new = Fort(cavity=True)
    n = new.play(336, READY)
    assert n is not None, (new.report(), new.log[-12:])
    plan = py(new.W.site[SITE].plan)
    assert len(plan["spur"]) >= 4 and plan["top"]["z"] == 20, plan
    # DF's dig rules, tile by tile: every tile of the way was rock, and rock is left round all of it
    cells = {(c["x"], c["y"], c["z"]) for c in py(new.W.env.plan_cells(new.W.site[SITE].plan))}
    door = plan["door"]
    for x, y, z in cells - {(door["x"], door["y"], door["z"])}:
        for dx, dy in NEAR:
            k = (x + dx, y + dy, z)
            if k not in cells and new.tile(*k).shape != "WALL":
                assert z == 20 and 9 <= k[0] <= 16 and 9 <= k[1] <= 16, ("open beside the way", (x, y, z), k)


@test("the seal or a great beast while the last tile's job waits: the mark and its job are taken back and the gate shut; "
      "gone again: marked anew and dug")
def _():
    f = Fort(lag=6)
    assert f.play(400, lambda w: w["state"] == "breaching") is not None, f.log[-9:]
    f.day()
    f.W.beasts = f.lua.table_from([f.lua.table_from({"cavern": True, "name": "Fire Eye"})])
    deep = {"dangers": [{"name": "Fire Eye", "layer": "Cavern1"}]}
    f.play(30, deep=deep)
    w = f.report()
    assert w["breached"] is False and w["gate"] == "closed" and len(list(f.W.jobs.values())) == 0, (w, f.log[-6:])
    f.W.beasts = f.lua.table_from([])
    assert f.play(60, READY) is not None, (f.report(), f.log[-8:])


@test("the watcher shut the gate on the last tile's digger: opened again once it is safe (it stood still before)")
def _():
    f = Fort(lag=6)
    f.play(400, lambda w: w["state"] == "breaching")
    f.W.env.set_gate(False, "danger", False)
    w = f.report()
    assert w["state"] == "breaching" and w["gate"] == "closed", w
    assert f.play(60, READY) is not None, (f.report(), f.log[-8:])


@test("a year without a miner: the waiting jobs are marked anew each month, not each day")
def _():
    f = Fort(lag=9999)
    f.play(336)
    assert 1 <= f.count("dig") + f.count("dig_again") <= 20, f.log


@test("effects: a step seen by the later report, the last tile, the gate, the silk; missing fields say nothing")
def _():
    import effects.caverns_open as E
    act = {"type": "cavern_way", "step": "build"}
    b, n = {"cavern_way": {"state": "breach"}}, {"cavern_way": {"state": "door", "breached": True}}
    assert E.step_done(b, n, act, {}) is True and E.step_done(b, b, act, {}) is False and E.step_done({}, n, act, {}) is None
    assert E.last_tile_dug(b, n, act, {"stage": "breach"}) is True and E.last_tile_dug(b, b, act, {"stage": "breach"}) is False
    s = lambda k: {"supplies": {"cloth_kinds": {"silk": k}}}      # noqa: E731
    op = {"type": "cavern_way", "step": "open", "why": "silk"}
    assert E.silk_come(s(0), s(3), op, {}) is True and E.silk_come({}, s(3), op, {}) is None
    assert all(m["read"]({}) is None for m in E.MEASURES)


if __name__ == "__main__":
    finish()
