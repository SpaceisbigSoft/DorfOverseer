"""(29 Nov, the forgotten-beast round: the stair group) The ways up from the caverns.

The forensics (Work\\fb-round\\forensics.md): in B, D and E (and A) the beasts
climbed the "main stair" x123-125 y152-154 from Cavern1 into the fort. That
column is the AI's own cavern way (lua/ai-cavern-way.lua): a stair from a
hatch at z166 down to a tunnel whose cavern end is a plain door. The fort's
levels were dug onto the column below its hatch (B: z147-155), so the hatch
guarded nothing; the only thing between the cavern and the fort was the
tunnel's door (B's door 609, x111 y154 z134), which every forgotten beast
breaks (building destroyer 2) and which B's seal found unlocked before every
seal (15:46, 19:06-19:16). Crawledace (21 dead, 15:47) and Shoreperplex
(19:17) came up that way; the seal said "every door and hatch on the way down
is locked already". Each fort's way (the last state.json, 29 Nov):

    A top x124 y152 z166, door x124 y168 z131 (tunnel 16)
    B top x123 y154 z166, door x111 y154 z134 (12)
    C top x113 y164 z166, door x113 y173 z125 (9)
    D top x125 y152 z166, door x125 y168 z131 (16)
    E top x123 y154 z167, door x111 y154 z134 (12)
    F top x107 y164 z166, door x115 y164 z136 (8)

Now:
1. the way's tunnel takes a DRAWBRIDGE (its first tile, by the column) on its
   own lever; shut = hatch shut and bridge raised; the seal raises it too,
   whatever the beast; the report says the guard ('bridge' / 'door only') and
   the fort levels joined to the column below its top;
2. a through stair's cavern side is walled, no new door a level (SIDE_DOOR);
3. the seal's reason names what it can't shut ("STILL OPEN: ...").

    python tests/test_fb_stair.py
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
import harness  # noqa: E402
from harness import test, finish, skip  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None

LUA_DIR = ROOT / "lua"


def lua_src(name: str) -> str:
    return __import__("lua_modules_util").hub_src(name)   # (0.112) a hub's parts with it


def _quiet(name):
    """Another test file's helpers, its tests not registered here."""
    spec = importlib.util.spec_from_file_location(name, ROOT / "tests" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    real = harness.test
    harness.test = lambda *_a, **_k: (lambda fn: fn)
    try:
        spec.loader.exec_module(mod)
    finally:
        harness.test = real
    return mod


# --- the cavern way: a fake world -------------------------------------------------------------

WORLD = r"""
local src, guard_src = ...
local W = {tiles = {}, bld = {}, byid = {}, links = {}, pulls = {}, placed = {}, hold = false, site = {}, next_id = 100}
local function k(x, y, z) return x .. ',' .. y .. ',' .. z end
W.k = k
local function mk(kind, x, y, z, extra)
    W.next_id = W.next_id + 1
    local b = {id = W.next_id, kind = kind, x = x, y = y, z = z, centerx = x, centery = y, x1 = x, x2 = x, y1 = y, y2 = y,
               built = true, jobs = {}, name = '', door_flags = {closed = false, forbidden = false},
               gate_flags = {raised = false, lowering = false, raising = false}}
    for kk, v in pairs(extra or {}) do b[kk] = v end
    function b:getType() return self.kind end
    function b:getBuildStage() return self.built and 1 or 0 end
    function b:getMaxBuildStage() return 1 end
    W.bld[k(x, y, z)], W.byid[b.id] = b, b
    local t = W.tiles[k(x, y, z)]
    if t then t.building = true end
    return b
end
W.mk = mk
function W.set(x, y, z, shape, extra)
    local t = {shape = shape, material = 'STONE'}
    for kk, v in pairs(extra or {}) do t[kk] = v end
    W.tiles[k(x, y, z)] = t
end
local function tinfo(x, y, z) return W.tiles[k(x, y, z)] or {shape = 'WALL', material = 'STONE'} end
local B = {tile_info = tinfo, elevation_offset = function() return 0 end,
           stat = function(st, key) return st[key] or 0 end,
           quickfort_apply = function(mode, cells, z, x, y)
               W.placed[#W.placed + 1] = {mode = mode, text = cells[1].text, x = x, y = y, z = z}
               return {[mode .. '_designated'] = 1}
           end}
local G = {lever_links = function() return W.links end,
           link_lever = function(l, t) W.links[t] = W.links[t] or {}; table.insert(W.links[t], l); return {ok = true} end,
           bridge_hold = function(b, close) if W.hold then return true, 'own on it' end return false end,
           free_mechanism_count = function() return 5 end,
           pull_instant = function(id)
               W.pulls[#W.pulls + 1] = id
               for target, levers in pairs(W.links) do
                   for _, l in ipairs(levers) do
                       if l == id then
                           local b = W.byid[target]
                           if b.kind == 'Hatch' then b.door_flags.closed = not b.door_flags.closed
                           elseif b.kind == 'Bridge' then b.gate_flags.raised = not b.gate_flags.raised end
                       end
                   end
               end
               return true
           end}
W.G = G
local U = {site_get = function(key, def) return W.site[key] or def end, site_put = function(key, v) W.site[key] = v end,
           abs_tick = function() return W.now or 1000 end, citizens = function() return {} end, dig_forbidden = function() return nil end}
local env = setmetatable({}, {__index = _G})
env.reqscript = function(n)
    if n == 'ai-util' then return U elseif n == 'ai-builder' then return B elseif n == 'ai-gates' then return G end
    if n == 'ai-cavern-open' then return {own = function(d, piece, p) W.owned = piece end} end      -- (0.110 5.8) whose piece it is
    if n == 'ai-way-guard' and guard_src then          -- (fix2way) the real guard; ai-lure from W.lure
        if not W.guard then
            local genv = setmetatable({reqscript = function(m) return m == 'ai-lure' and (W.lure or {}) or {} end},
                                      {__index = env})   -- (0.105.145) the fake game's df/dfhack too
            assert(load(guard_src, 'ai-way-guard', 't', genv))()
            W.guard = genv
        end
        return W.guard
    end
    return {}
end
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.df = {building_type = setmetatable({}, {__index = function(_, kk) return kk end}),
          trap_type = {Lever = 'Lever'}, job_type = {PullLever = 'PullLever', LinkBuildingToTrigger = 'Link'},
          building = {find = function(id) return W.byid[id] end},
          global = {world = {units = {active = {}}}}}
env.dfhack = {buildings = {findAtTile = function(p) return W.bld[k(p.x, p.y, p.z)] end},
              maps = {getWalkableGroup = function() return 1 end, getTileFlags = function() return {} end},
              timeout = function() return 1 end, timeout_active = function() return true end,
              gui = {showAnnouncement = function() end}, units = {}}
env.COLOR_YELLOW, env.COLOR_GREEN = 14, 10
assert(load(src, 'ai-cavern-way', 't', env))()
W.env = env
-- B's way, scaled: top x10 y10 z20, column to z5, tunnel west x9..x2, the door at x2 (cavern at x1)
function W.way(built_door)
    for z = 5, 20 do W.set(10, 10, z, z == 20 and 'STAIR_DOWN' or z == 5 and 'STAIR_UP' or 'STAIR_UPDOWN') end
    for x = 2, 9 do W.set(x, 10, 5, 'FLOOR') end
    W.set(1, 10, 5, 'FLOOR', {feature = true})
    W.set(12, 10, 20, 'FLOOR'); W.set(12, 12, 20, 'FLOOR')
    local tunnel = {}
    for x = 9, 2, -1 do tunnel[#tunnel + 1] = {x = x, y = 10, z = 5} end
    local plan = {top = {x = 10, y = 10, z = 20}, bottom_z = 5, tunnel = tunnel, door = tunnel[#tunnel],
                  out = {x = 1, y = 10, z = 5}, dir = {-1, 0}, depth = 15, length = #tunnel, layer = 'Cavern1'}
    local lever = mk('Trap', 12, 10, 20, {trap_type = 'Lever'})
    local hatch = mk('Hatch', 10, 10, 20)
    hatch.door_flags.closed = true
    W.links[hatch.id] = {lever.id}
    local door = built_door ~= false and mk('Door', 2, 10, 5) or nil
    W.site['ai-overseer/cavern-way'] = {plan = plan, layer = 'Cavern1', lever = {x = 12, y = 10, z = 20},
                                        lever_id = lever.id, hatch_id = hatch.id, door_id = door and door.id,
                                        built = 1}
    return plan, lever, hatch, door
end
return W
"""


def cw_world():
    if LuaRuntime is None:
        skip("needs the lupa package (pip install lupa)")
    lua = LuaRuntime(unpack_returned_tuples=True)
    return lua, lua.execute(WORLD, lua_src("ai-cavern-way.lua"), lua_src("ai-way-guard.lua"))


def py(v):
    if v is None or isinstance(v, (int, float, str, bool)):
        return v
    try:
        keys = list(v.keys())
    except AttributeError:
        return v
    if not keys:
        return []
    if all(isinstance(k, int) for k in keys) and sorted(keys) == list(range(1, len(keys) + 1)):
        return [py(v[k]) for k in sorted(keys)]
    return {k: py(v[k]) for k in keys}


def T(lua, d):
    if isinstance(d, dict):
        return lua.table_from({k: T(lua, v) for k, v in d.items()})
    if isinstance(d, list):
        return lua.table_from([T(lua, v) for v in d])
    return d


FORTS = {  # the last state.json of each fort, 29 Nov: top, door (bottom z = the door's z), tunnel length
    "A": ((124, 152, 166), (124, 168, 131), 16), "B": ((123, 154, 166), (111, 154, 134), 12),
    "C": ((113, 164, 166), (113, 173, 125), 9), "D": ((125, 152, 166), (125, 168, 131), 16),
    "E": ((123, 154, 167), (111, 154, 134), 12), "F": ((107, 164, 166), (115, 164, 136), 8)}


def fort_plan(top, door, n):
    dx = (door[0] > top[0]) - (door[0] < top[0])
    dy = (door[1] > top[1]) - (door[1] < top[1])
    tunnel = [{"x": top[0] + dx * i, "y": top[1] + dy * i, "z": door[2]} for i in range(1, n + 1)]
    return {"top": {"x": top[0], "y": top[1], "z": top[2]}, "bottom_z": door[2], "tunnel": tunnel,
            "door": tunnel[-1]}


@test("each fort's cavern way (A-F, 29 Nov): its tunnel ends on the door on record; the drawbridge goes on the "
      "tunnel's first tile by the column, raised toward the cavern")
def _():
    lua, w = cw_world()
    dirs = {(1, 0): "gd", (-1, 0): "ga", (0, 1): "gx", (0, -1): "gw"}
    for fort, (top, door, n) in FORTS.items():
        plan = fort_plan(top, door, n)
        assert (plan["door"]["x"], plan["door"]["y"]) == door[:2], (fort, plan["door"])
        bs = py(w.env.bridge_spot(T(lua, plan)))
        first = plan["tunnel"][0]
        step = (plan["tunnel"][1]["x"] - first["x"], plan["tunnel"][1]["y"] - first["y"])
        assert (bs["x"], bs["y"], bs["z"]) == (first["x"], first["y"], door[2]), (fort, bs)
        assert bs["dir"] == dirs[step], (fort, bs)
        # clear of a lure's pocket (at most 6 tiles behind the door)
        assert n - 1 >= 6 or fort == "F", fort
    assert py(w.env.bridge_spot(T(lua, fort_plan((10, 10, 20), (12, 10, 5), 2)))) is None   # too short


@test("B's column: the fort levels dug onto it below its hatch are found (z155, z147), the cavern beside it "
      "and rock are not")
def _():
    lua, w = cw_world()
    plan = fort_plan(*FORTS["B"])
    w.set(123, 155, 155, "FLOOR")               # the corridor x123 y154-169 z155 (the beast's road)
    w.set(124, 154, 147, "STAIR_UPDOWN")        # the tavern level
    w.set(122, 153, 140, "FLOOR", T(lua, {"feature": True}))   # a cavern tile beside the column: not a fort level
    w.set(124, 155, 150, "WALL", T(lua, {"material": "CONSTRUCTION"}))   # a built wall: closed
    j = py(w.env.column_joins(lambda x, y, z: w.tiles[w.k(x, y, z)], T(lua, plan)))
    assert [r["z"] for r in j] == [155, 147], j


@test("the cavern way: a way already 'ready' with only its door gets the drawbridge next (state bridge, the "
      "piece 'ga(1x1)' on the tunnel's first tile), then its own lever, its link, and is raised with the shut gate")
def _():
    lua, w = cw_world()
    plan, lever, hatch, door = w.way()
    w.set(11, 10, 15, "FLOOR")      # (fixway) B: a fort level on the column, its builders come down it
    st = py(w.env.status(w.site["ai-overseer/cavern-way"]))
    assert st["state"] == "bridge", st
    r = py(w.env.build_step(T(lua, {}), False))
    assert r["stage"] == "bridge_placed", r
    assert py(w.placed)[-1] == {"mode": "build", "text": "ga(1x1)", "x": 9, "y": 10, "z": 5}, py(w.placed)
    br = w.mk("Bridge", 9, 10, 5)
    assert py(w.env.status(w.site["ai-overseer/cavern-way"]))["state"] == "bridge_lever"
    r = py(w.env.build_step(T(lua, {}), False))
    assert r["stage"] == "bridge_lever_placed", r
    p = py(w.placed)[-1]
    assert p["text"] == "Tl" and (p["x"], p["y"], p["z"]) == (12, 12, 20), p   # not the hatch's lever tile
    lv2 = w.mk("Trap", 12, 12, 20, T(lua, {"trap_type": "Lever"}))
    assert py(w.env.status(w.site["ai-overseer/cavern-way"]))["state"] == "bridge_link"
    r = py(w.env.build_step(T(lua, {}), False))
    assert r["stage"] == "bridge_linking" and py(w.links[br.id]) == [lv2.id], (r, py(w.links))
    st = py(w.env.status(w.site["ai-overseer/cavern-way"]))
    # built lowered: the gate reads open (the hatch shut, the bridge down)
    assert st["state"] == "ready" and st["gate"] == "open" and st["closed"] is False, st
    r = py(w.env.build_step(T(lua, {}), False))
    assert r["stage"] == "finished" and py(w.pulls)[-1] == lv2.id and br.gate_flags.raised is True, (r, py(w.pulls))
    assert hatch.door_flags.closed is True                       # the hatch lever not touched
    st = py(w.env.status(w.site["ai-overseer/cavern-way"]))
    assert st["gate"] == "closed" and st["closed"] is True, st
    assert w.site["ai-overseer/cavern-way"].bridge_id == br.id


@test("(0.105.145) a cage trap of the traps rule on the bridge's tile (C, 29 Nov): taken down first, then the "
      "bridge; the traps rule's tiles leave the cavern way's own tiles alone")
def _():
    lua, w = cw_world()
    plan, lever, hatch, door = w.way()
    trap = w.mk("Trap", 9, 10, 5, T(lua, {"trap_type": "CageTrap"}))
    gone = lua.eval("function(W, id) W.gone = id; W.bld[((5 * 4096 + 10) * 4096) + 9] = nil; return true end")
    w.env.dfhack.buildings.deconstruct = lambda b: gone(w, b.id)
    w.env.dfhack.buildings.markedForRemoval = lambda b: False
    assert py(w.env.status(w.site["ai-overseer/cavern-way"]))["state"] == "bridge"
    d = py(w.env.build_step(T(lua, {}), True))
    assert d["stage"] == "bridge_clearing" and d["dry_run"] is True, d
    r = py(w.env.build_step(T(lua, {}), False))
    assert r["stage"] == "bridge_clearing" and r["trap_id"] == trap.id and w.gone == trap.id, r
    # (0.105.146) given up before (C: "its steps took over 15 days"): a trap there retries it now
    w.site["ai-overseer/cavern-way"].bridge_given_up = T(lua, {"tick": 1, "state": "bridge", "why": "x"})
    w.mk("Trap", 9, 10, 5, T(lua, {"trap_type": "CageTrap"}))
    assert w.env.bridge_progress(w.site["ai-overseer/cavern-way"], "bridge", 2000) == "retry"
    assert w.site["ai-overseer/cavern-way"].bridge_given_up is None
    src = lua_src("ai-gates-works.lua")
    assert "reserved = reqscript('ai-cavern-way').own_keys() or {}" in src and "not tt.occupied and not reserved[k]" in src


def ready_with_bridge(lua, w):
    plan, lever, hatch, door = w.way()
    br = w.mk("Bridge", 9, 10, 5)
    lv2 = w.mk("Trap", 12, 12, 20, T(lua, {"trap_type": "Lever"}))
    w.site["ai-overseer/cavern-way"].bridge_lever = T(lua, {"x": 12, "y": 12, "z": 20})
    w.links[br.id] = T(lua, [lv2.id])
    br.gate_flags.raised = True
    return lever, hatch, br, lv2


@test("set_gate: open lowers the bridge and opens the hatch; shut raises the bridge and shuts the hatch; one of "
      "ours on the bridge: the hatch shuts, the bridge waits (said), then rises; a half-open way is not 'open'")
def _():
    lua, w = cw_world()
    lever, hatch, br, lv2 = ready_with_bridge(lua, w)
    r = py(w.env.set_gate(True, "silk", False))
    assert r["ok"] is True and r["gate"] == "open", r
    assert hatch.door_flags.closed is False and br.gate_flags.raised is False, py(w.pulls)
    w.hold = True
    r = py(w.env.set_gate(False, "done", False))
    assert r.get("waiting") is True and "drawbridge waits" in r["error"], r
    assert hatch.door_flags.closed is True and br.gate_flags.raised is False
    w.hold = False
    r = py(w.env.set_gate(False, "done", False))
    assert r["ok"] is True and br.gate_flags.raised is True and hatch.door_flags.closed is True, r
    r = py(w.env.set_gate(False, "done", False))
    assert r.get("nothing_to_do") is True, r
    # the hatch open, the bridge raised: neither open nor shut, so "open" pulls (the bridge only)
    G = w.G
    G.pull_instant(lever.id)
    n = len(py(w.pulls))
    r = py(w.env.set_gate(True, "silk", False))
    assert r["ok"] is True and py(w.pulls)[n:] == [lv2.id] and br.gate_flags.raised is False, (r, py(w.pulls))


@test("shut_bridge (the seal's call): raises the way's bridge, said once raised already; another layer or no "
      "linked bridge: nothing; one of ours on it: it waits (failed, why)")
def _():
    lua, w = cw_world()
    lever, hatch, br, lv2 = ready_with_bridge(lua, w)
    br.gate_flags.raised = False
    r = py(w.env.shut_bridge(False, "all caverns"))
    assert r["raised"] == 1 and br.gate_flags.raised is True, r
    r = py(w.env.shut_bridge(False, "Cavern1"))
    assert r["raised"] == 0 and r.get("up") is True, r
    assert py(w.env.shut_bridge(False, "Cavern2"))["none"] == "another layer"
    br.gate_flags.raised = False
    w.hold = True
    r = py(w.env.shut_bridge(False, "all caverns"))
    assert r["failed"] == 1 and r["waits"] and br.gate_flags.raised is False, r
    w.hold = False
    r = py(w.env.shut_bridge(True, "all caverns"))
    assert r["raised"] == 1 and r.get("dry_run") is True and br.gate_flags.raised is False, r
    lua2, w2 = cw_world()
    w2.way()
    assert "no linked drawbridge" in py(w2.env.shut_bridge(False, "all caverns"))["none"]


@test("report: the guard ('door only' before the bridge, 'bridge' after), the bridge's tile, the fort levels "
      "joined to the column")
def _():
    lua, w = cw_world()
    w.way()
    w.set(11, 10, 15, "FLOOR")              # a fort level dug onto the column at z15
    r = py(w.env.report(T(lua, {"list": []})))
    assert r["guard"] == "door only" and r["state"] == "bridge" and r["bridge"]["x"] == 9, r
    assert [j["z"] for j in r["joined"]] == [15], r
    lua, w = cw_world()
    ready_with_bridge(lua, w)
    r = py(w.env.report(T(lua, {"list": []})))
    assert r["guard"] == "bridge" and r["bridge_up"] is True and r["state"] == "ready", r
    # own_keys: the hatch and the bridge's tile (the gates scan leaves both to this module)
    keys = set(py(w.env.own_keys()).keys()) if isinstance(py(w.env.own_keys()), dict) else set()
    assert keys == {(20 * 4096 + 10) * 4096 + 10, (5 * 4096 + 10) * 4096 + 9}, keys


@test("the seal raises the way's drawbridge whenever it seals (not only for a building destroyer), not on its "
      "record (the release must not lower it); a bridge that won't rise is said 'open or lost'")
def _():
    s = lua_src("ai-threats-seal.lua")
    i = s.index("reqscript('ai-cavern-way').shut_bridge(dry_run, layer)")
    assert i < s.index("local destroyer = opts.destroyer"), "before the destroyer-only bridges"
    block = s[s.index("local cw_bridge = nil"):s.index("local destroyer = opts.destroyer")]
    assert "rec.raised" not in block and "drawbridge would not raise" in block
    assert "n = n + (tonumber(cw_bridge.raised) or 0)" in block


# --- the brain ------------------------------------------------------------------------------

@test("the brain: the bridge's steps asked for (before the way's jobs), waits while one is under way, the "
      "mechanisms for its lever and link ordered")
def _():
    import planner_cavern_way as CW
    from planner import Memory, PLANNER_CONFIG
    import planner_mechanisms as PM
    base = {"date": {"year": 260, "tick": 50_000, "season": "spring"}, "dwarves": {"total": 40}, "settings": {},
            "buildings": {"workshops": {}}, "others_on_map": {}, "deep": {}, "threats": {},
            "lures": {"lures": [], "candidates": []}}
    for st in ("bridge", "bridge_lever", "bridge_link"):
        s = dict(base, cavern_way={"state": st, "gate": "closed", "mechanisms": 5, "door": {"x": 1, "y": 1, "z": 1}})
        props, notes = [], []
        CW._cavern_way_rule(s, dict(PLANNER_CONFIG), props, notes, Memory())
        assert len(props) == 1 and props[0].action == {"type": "cavern_way", "step": "build"}, (st, props)
        assert props[0].priority == 4 and ("drawbridge" in props[0].reason or "lever" in props[0].reason), props[0]
    for st in ("bridge_building", "bridge_lever_building", "bridge_linking"):
        # (fixway) a fort level on the column (B): its builders come down it, nothing to ask
        s = dict(base, cavern_way={"state": st, "gate": "closed", "joined": [{"x": 1, "y": 1, "z": 5}]})
        props = []
        CW._cavern_way_rule(s, dict(PLANNER_CONFIG), props, [], Memory())
        assert not props, (st, props)
    s = dict(base, cavern_way={"state": "bridge_link", "gate": "closed", "mechanisms": 1})
    props, notes = [], []
    CW._cavern_way_rule(s, dict(PLANNER_CONFIG), props, notes, Memory())
    assert not props and any("drawbridge waits" in n for n in notes), notes
    for st, want in (("bridge", 3), ("bridge_lever", 3), ("bridge_link", 2), ("ready", 0)):
        n, words = PM._cavern_way_need({"cavern_way": {"state": st, "mechanisms": 5}})
        assert n == want, (st, n, words)
        assert (not want) or "drawbridge" in words, words


@test("the seal's reason names what it can't shut: the cavern way with only its door, a through stair not walled "
      "off, a way down with nothing on it (B 15:47: 'locked already' while Crawledace came up the way)")
def _():
    from planner_threats import seal_open_words
    s = {"cavern_way": {"state": "ready", "guard": "door only", "door": {"x": 111, "y": 154, "elevation": 5}}}
    ops = [{"x": 111, "y": 154, "z": 134, "building": "Door", "kind": "cavern way door"},
           {"x": 118, "y": 126, "z": 136, "kind": "stair"}]
    caverns = [{"name": "Cavern1", "junctions": [{"x": 50, "y": 50, "z": 115, "through": True, "closed": False,
                                                  "gates": [{"build": "wall", "done": True},
                                                            {"build": "wall", "done": False}]}]}]
    w = seal_open_words(s, ops, caverns, 0)
    assert w.startswith("; STILL OPEN: "), w
    assert "x118 y126 elevation 136" in w and "x111 y154" in w and "only its door holds it" in w, w
    assert "x50 y50 (1 of 2 cavern-side walls)" in w, w
    s["cavern_way"]["guard"] = "bridge"
    assert seal_open_words(s, ops[:1], [], 0) == ""
    # wired into the seal's proposal
    src = (ROOT / "brain" / "planner_threats.py").read_text(encoding="utf-8")
    assert "still_open = seal_open_words(s, ops, caverns, off)" in src and "+ still_open" in src


# --- a through stair's cavern side: walls only --------------------------------------------------

@test("a through stair: its cavern side walled, no door a level (every forgotten beast breaks doors); a door "
      "already there kept (done); nothing on the stair; the brain asks the walls one a cycle")
def _():
    g5 = _quiet("test_r140_g5")
    lua, w = g5.world()
    assert w.env.SIDE_DOOR is False
    row = g5.through(w)
    js, _ = g5.find(lua, w, row, g5.CITS_T)
    j = [j for j in js if j["kind"] == "stair"][0]
    spots = {(g["x"], g["y"], g["z"]): g["build"] for g in j["gates"]}
    assert set(spots) == {(x, y, 115) for x in (49, 50, 51) for y in (49, 50, 51)} - {(50, 50, 115)}, spots
    assert set(spots.values()) == {"wall"}, spots
    assert py(w.env.openings()) == [], "walls need no locking: nothing for the seal"
    import planner_cavern_junctions as PCJ
    s = {"deep": {"caverns": [{"name": "Cavern2", "open": True, "junctions": js}]},
         "entrances": {"parts": {"doors": 2}}, "stocks": {"blocks": 30}, "orders": []}
    asked = []
    for i in range(10):
        props = []
        if not PCJ.junction_gates(s, props, []):
            break
        a = props[0].action
        asked.append(a["build"])
        w.set(a["x"], a["y"], a["z"], "WALL", True, 0)
        js, _ = g5.find(lua, w, row, g5.CITS_T, now=1001 + i)
        s["deep"]["caverns"][0]["junctions"] = js
    assert asked == ["wall"] * 8, asked
    assert [j for j in js if j["kind"] == "stair"][0]["closed"] is True
    # a door standing on one of those tiles is kept, and counts
    lua, w = g5.world()
    row = g5.through(w)
    w.builds[w.k(50, 49, 115)] = "Door"
    js, _ = g5.find(lua, w, row, g5.CITS_T)
    j = [j for j in js if j["kind"] == "stair"][0]
    d = [g for g in j["gates"] if (g["x"], g["y"]) == (50, 49)][0]
    assert d["build"] == "door" and d["done"] is True, d


@test("nobody stranded: no wall while citizens are in the caverns (the parts may still be ordered)")
def _():
    g5 = _quiet("test_r140_g5")
    lua, w = g5.world()
    row = g5.through(w)
    js, _ = g5.find(lua, w, row, g5.CITS_T)
    import planner_cavern_junctions as PCJ
    s = {"deep": {"caverns": [{"name": "Cavern2", "open": True, "junctions": js}]},
         "entrances": {"parts": {"doors": 2}}, "stocks": {"blocks": 30}, "orders": [],
         "threats": {"cavern_citizens": {"n": 2}}}
    props, notes = [], []
    assert PCJ.junction_gates(s, props, notes) is False and not props
    assert any("in the caverns" in n for n in notes), notes


@test("files compile under Lua 5.3, under 60 KB")
def _():
    if LuaRuntime is None:
        skip("needs the lupa package (pip install lupa)")
    rt = LuaRuntime(unpack_returned_tuples=True)
    chk = rt.eval("function(src, name) local f, e = load(src, name, 't', {}); return f ~= nil, e end")
    for name in ("ai-cavern-way.lua", "ai-threats-seal.lua", "ai-cavern-junctions.lua"):
        ok, err = chk(lua_src(name), name)
        assert ok, (name, err)
        assert len((LUA_DIR / name).read_bytes()) < 60_000, name


if __name__ == "__main__":
    finish()
