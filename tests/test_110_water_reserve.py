"""(0.110 2.1) The reserve, a sealed cistern beside the cavern lake (lua/ai-lake-cistern.lua, planner_lake_cistern.py):
built stage by stage on a real cavern piece (tests/fixtures/f109/cavern-edge.json.gz) with miners, masons and water.
    python tests/test_110_water_reserve.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, need_lua, test  # noqa: E402

try:
    import lupa.lua53  # noqa: F401
    LUA = True
except ImportError:
    LUA = False

# the game round the reserve: orders are done by `work()`, buildings by coordinates, water spreads by `water()`
RIG = r"""
local R, W, B, U = ...
local G = {now = 1000, units = {}, blds = {}, next_id = 100, links = {}, pulls = {}, held = false, broken = false, danger = nil,
           orders = {}, saved = {}, removed = {}, gone = false}
local function k(x, y, z) return x .. ',' .. y .. ',' .. z end
local function set(x, y, z, t) local c = {}; for a, b in pairs(W.peek(x, y, z)) do c[a] = b end; for a, b in pairs(t) do c[a] = b end
  W.idx[(z * W.size[2] + y) * W.size[1] + x] = c end
G.set = set
B.now_tick = function() return G.now end
B.elevation_offset = function() return 0 end
B.site_get = function(key) return G.saved[key] or {} end
B.site_put = function(key, d) G.saved[key] = d end
B.job_tiles = function() return {} end
B.cancel_lever_pulls = function() end
B.forbid_items_on = function() end
B.count_items = function() return 1, 0 end
B.units_on_tiles = function(tiles, z) local n = 0; for _, t in ipairs(tiles) do for _, u in ipairs(G.units) do
  if u.x == t.x and u.y == t.y and u.z == z then n = n + 1 end end end return n end
B.shaft_threats = function() return {} end
-- the real guard's one question: rock kept off is not dug
B.dig_check_tiles = function(tiles, z) for _, t in ipairs(tiles) do for _, q in pairs(U.KEEP_OFF) do
  if q.tiles[k(t.x, t.y, z)] then return q.why end end end end
B.designate = function(cells, z, mode)
  for _, c in ipairs(cells) do
    if mode == 'dig' then
      if B.dig_check_tiles({c}, z) then G.refused = (G.refused or 0) + 1 return false end
      set(c.x, c.y, z, {designated = true})
      G.orders[k(c.x, c.y, z)] = {x = c.x, y = c.y, z = z, dig = c.text:sub(1, 1)}
    else
      local id = G.next_id; G.next_id = id + 1
      G.blds[k(c.x, c.y, z)] = {id = id, text = c.text, x = c.x, y = c.y, z = z, built = false, closed = false, state = 0}
    end
  end
  return true
end
function G.dig(o)
  local t = {d = {shape = 'FLOOR'}, h = {shape = 'EMPTY', material = 'AIR'}, j = {shape = 'STAIR_DOWN'}, i = {shape = 'STAIR_UPDOWN'}, u = {shape = 'STAIR_UP'}}
  t = t[o.dig]; t.designated, t.hidden = false, false
  set(o.x, o.y, o.z, t)
  G.orders[k(o.x, o.y, o.z)] = nil
end
-- everything ordered is dug and built
function G.work()
  local list = {}
  for _, o in pairs(G.orders) do table.insert(list, o) end
  for _, o in ipairs(list) do G.dig(o) end
  for key, b in pairs(G.blds) do
    if not b.built then
      if b.text == 'Cf' then set(b.x, b.y, b.z, {shape = 'FLOOR', material = 'CONSTRUCTION'}); G.blds[key] = nil
      elseif b.text == 'Cd' then set(b.x, b.y, b.z, {shape = 'STAIR_DOWN', material = 'CONSTRUCTION'}); G.blds[key] = nil
      else b.built = true; if b.text == 'x' then b.closed = true end end
    end
  end
  for _, c in ipairs(G.removed) do set(c.x, c.y, c.z, {shape = 'EMPTY', material = 'AIR'}) end
  G.removed = {}
  return #list
end
local KIND = {x = 'Floodgate', Tl = 'Trap', l = 'Well'}
R.bld = function(x, y, z) local b = G.blds[k(x, y, z)]; if not b then return nil end
  return {id = b.id, type = KIND[b.text], built = b.built, closed = b.closed, opening = b.opening, closing = b.closing, b = {jobs = b.jobs or {}, key = k(x, y, z)}} end
local function by_id(id) for _, b in pairs(G.blds) do if b.id == id then return b end end end
B.pull = function(lever)
  table.insert(G.pulls, {lever = lever, at = G.now})
  if G.broken then return false, 'no' end
  local gate = by_id(G.links[lever])
  if not (by_id(lever) and gate) then return false, 'no link' end
  if not G.held then gate.closed = not gate.closed end
  return true
end
R.reqscript = function(n)
  if n == 'ai-util' then return U end
  if n == 'ai-gates' then return {
    lever_links = function() local o = {}; for l, g in pairs(G.links) do if by_id(l) and by_id(g) then o[g] = {l} end end return o end,
    link_lever = function(l, g) G.links[l] = g; return {ok = true} end, free_mechanisms = function() return {1, 2, 3} end} end
  error('no ' .. n)
end
R.DANGER_FN = function() return G.danger end
R.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
local depth = {}
R.dfhack = {onStateChange = {}, timeout = function(n, u, f) G.timer = f; return 1 end, timeout_active = function() return G.timer ~= nil end,
  buildings = {deconstruct = function(b) G.blds[b.key] = nil end},
  constructions = {designateRemove = function(p) table.insert(G.removed, p) end},
  run_command_silent = function(cmd, pos) if cmd == 'dig-now' and not G.nodignow then local o = G.orders[(pos:gsub('%s', ''))]; if o then G.dig(o) end end return '', 0 end}
R.print = function(s) G.said = (G.said or '') .. s .. '\n' end
-- a watcher's beat
function G.beat() local f = G.timer; G.timer = nil; G.now = G.now + 100; if f then f() end end
-- the lake through an open gate: every own tile a sevenths deeper a call
function G.water(p, n)
  local g = G.blds[k(p.gate.x, p.gate.y, p.zr)]
  if W.peek(p.plug.x, p.plug.y, p.zr).shape == 'WALL' then return end
  local function pour(t) local v = math.min(7, (depth[k(t.x, t.y, p.zr)] or 0) + n); depth[k(t.x, t.y, p.zr)] = v
    if v > 0 then set(t.x, t.y, p.zr, {liquid = true, depth = v}) end end
  for i = 2, #p.tunnel do pour(p.tunnel[i]) end
  if g and g.closed then return end
  pour(p.gate)
  for y = p.y - 2, p.y + 2 do for x = p.x - 2, p.x + 2 do pour({x = x, y = y}) end end
end
function G.drain(p, v) for y = p.y - 2, p.y + 2 do for x = p.x - 2, p.x + 2 do depth[k(x, y, p.zr)] = v; set(x, y, p.zr, {liquid = v > 0, depth = v}) end end end
return G
"""

BASE = None


def rig(plan=True):
    """(R the module, G the game, W the map, p the plan) on a fresh piece of the cavern."""
    need_lua()
    global BASE
    from works_dry import Bed
    bed = Bed("cavern")
    R = bed.reserve()
    U = bed.lua.eval("{KEEP_OFF = {}}")
    bed.lua.execute("local U = ...; U.dig_keep_off = function(n, t, w) U.KEEP_OFF[n] = t and {tiles = t, why = w} or nil end", U)
    G = bed.lua.execute(RIG, R, bed.W, bed.B, U)
    G.bed, R.SLICE = None, 60
    t = bed.lua.table_from
    if not plan:
        return R, G, bed, U, None
    r = R.step(t({}))
    assert r.ok and r.stage == "dig", dict(r)
    return R, G, bed, U, stat(R).plan


def stat(R):
    return R.load_state()


def step(R, bed, **o):
    return R.step(bed.lua.table_from({"open_caverns": True, **o}))


def on(R, G, bed, until, n=80, **o):
    """Steps and work until the stage; the stages passed."""
    seen = []
    for _ in range(n):
        s = stat(R).stage
        if not seen or seen[-1] != s:
            seen.append(s)
        if s == until:
            return seen
        r = step(R, bed, **o)
        assert not (r.error and "refused" in str(r.error)), dict(r)
        G.work()
        G.now += 700
    raise AssertionError((until, seen, dict(r)))


def gate(G, p):
    return G.blds[f"{p.gate.x},{p.gate.y},{p.zr}"]


def shape(bed, c, z):
    return bed.W.peek(c.x, c.y, z).shape


def fill(R, G, bed, p, tries=20):
    for _ in range(tries):
        G.water(p, 1)
        G.beat()
        step(R, bed)
        if stat(R).stage == "done":
            return
    raise AssertionError("never full")


@test("every stage in its order: the gate stands and works before anybody digs towards the water, the plug is the last tile, "
      "dug once all is shut dry; then it fills to 6/7, shuts, and is refilled under 4/7 only")
def _():
    R, G, bed, U, p = rig()
    plug, far = p.plug, list(p.tunnel.values())[1:-1]
    step(R, bed)
    G.work()
    assert all(shape(bed, c, p.zr) == "WALL" for c in far), "no tile beyond the gate before it works"
    seen = on(R, G, bed, "tunnel")
    assert seen == ["dig", "gate", "link", "try_open", "tunnel"], seen
    assert not gate(G, p).closed
    seen = on(R, G, bed, "plug")
    assert seen == ["tunnel", "try_shut", "shaft", "top", "floor", "well", "plug"], seen
    assert shape(bed, plug, p.zr) == "WALL" and gate(G, p).closed and stat(R).proven
    assert shape(bed, p.stair, p.zw) == "FLOOR" and R.leaky(p) is None
    step(R, bed)
    assert stat(R).stage == "filling" and shape(bed, plug, p.zr) == "FLOOR" and not gate(G, p).closed and G.timer
    fill(R, G, bed, p)
    assert gate(G, p).closed and R.report().depth >= 6 and R.report().well_built is True
    n = len(G.pulls)
    G.now += 5000
    assert step(R, bed).done and len(G.pulls) == n, "a full one is left alone"
    G.drain(p, 4)
    assert step(R, bed).done
    G.drain(p, 3)
    r = step(R, bed)
    assert r.opened and stat(R).stage == "filling" and not gate(G, p).closed
    fill(R, G, bed, p)
    assert gate(G, p).closed


@test("nobody is sealed below: somebody down the stair keeps it; one who turns up below after it is gone gets a stair back "
      "before any floor, and the floor only once they are up (reviews 1, 2)")
def _():
    R, G, bed, U, p = rig()
    on(R, G, bed, "top")
    who = bed.lua.table_from({"x": p.x, "y": p.y + 1, "z": p.zr})
    G.units[1] = who
    r = step(R, bed)
    assert r.waiting and "below" in r.error and shape(bed, p.stair, p.zw).startswith("STAIR")
    G.units[1] = None
    # no miner's order that a hauler could overtake: gone in the same step nobody was below
    step(R, bed)
    assert stat(R).stage == "floor" and shape(bed, p.stair, p.zw) == "EMPTY" and not list(G.orders.keys())
    G.units[1] = who
    for _i in range(3):
        step(R, bed)
        G.work()
    assert shape(bed, p.stair, p.zw) == "STAIR_DOWN" and stat(R).stage == "floor"
    G.units[1] = None
    on(R, G, bed, "plug")
    assert shape(bed, p.stair, p.zw) == "FLOOR"


@test("somebody standing on the stair itself: it is not dug from under them; one who falls down the shaft before the well "
      "stands gets the stair back, then floor and well again (Gemini 3, 4)")
def _():
    R, G, bed, U, p = rig()
    on(R, G, bed, "top")
    G.units[1] = bed.lua.table_from({"x": p.stair.x, "y": p.stair.y, "z": p.zw})
    assert "stands on its stair" in step(R, bed).error and shape(bed, p.stair, p.zw).startswith("STAIR")
    G.units[1] = None
    for stage in ("well", "plug"):
        on(R, G, bed, stage)
        G.units[1] = bed.lua.table_from({"x": p.x, "y": p.y, "z": p.zr})
        for _i in range(5):
            step(R, bed)
            G.work()
        assert shape(bed, p.stair, p.zw) == "STAIR_DOWN" and stat(R).stage == "floor", stage
        G.units[1] = None
    on(R, G, bed, "filling")
    assert shape(bed, p.stair, p.zw) == "FLOOR"


@test("a gate still opening is not taken for shut: no pull is wasted on it, and it is shut at the first beat it stands open; a "
      "lesser danger over the lake or on a ledge counts as one in it (Gemini 1, 2)")
def _():
    R, G, bed, U, p = rig()
    on(R, G, bed, "filling")
    g = gate(G, p)
    g.closed, g.opening = True, True
    G.danger = "a beast"
    n = len(G.pulls)
    G.beat()
    assert len(G.pulls) == n and G.timer and not R.report().pull_failed
    g.closed, g.opening = False, False
    G.beat()
    assert g.closed
    R.DANGER_FN = None
    old = R.reqscript
    bed.lua.execute("""local R, B, old = ...
        R.reqscript = function(n) if n == 'ai-shaft-reach' then return {verdict = function() return {read = true, clear = true} end} end return old(n) end
        -- the real test's rule in one line: only what is below hz, within 25
        BAT = nil
        B.shaft_threats = function(ws) local o = {}
          for i, w in ipairs(ws) do if BAT and BAT.z < w.hz and math.max(math.abs(BAT.x - w.x), w.hz - BAT.z) <= 25 then o[i] = {u = BAT, v = {}} end end return o end
        R.dfhack.units = {getReadableName = function() return 'a bat' end}""", R, bed.B, old)
    assert R.danger_at(p, True) is None
    bed.lua.globals().BAT = bed.lua.table_from({"x": p.water.x + 5, "y": p.water.y, "z": p.zr + 4})
    assert "a bat" in R.danger_at(p, True)


@test("dig-now does nothing: the stair stands, no floor goes over it")
def _():
    R, G, bed, U, p = rig()
    on(R, G, bed, "top")
    G.nodignow = True
    r = step(R, bed)
    assert not r.ok and stat(R).stage == "top"


@test("a danger while it fills: shut within a beat, held, opened again when it is gone; a pull that fails is no shut gate: "
      "pulled again every beat till the gate itself reads shut (reviews 4, 5)")
def _():
    R, G, bed, U, p = rig()
    on(R, G, bed, "filling")
    assert not gate(G, p).closed
    G.danger, G.broken = "Paddlecrevice, 30 tiles off", True
    for i in range(3):
        G.beat()
        assert not gate(G, p).closed and G.timer, "it goes on watching"
        assert R.report().pull_failed == i + 1
    G.broken = False
    G.beat()
    assert gate(G, p).closed and stat(R).held == G.danger
    G.beat()
    assert not G.timer and not R.WATCH.on, "shut: the watch ends"
    r = step(R, bed)
    assert r.waiting and r.danger and gate(G, p).closed
    G.danger = None
    assert step(R, bed).opened and not gate(G, p).closed and stat(R).held is None


@test("an error in the watcher does not end the watch; after a load `ensure` begins it again and keeps the rock off")
def _():
    R, G, bed, U, p = rig()
    on(R, G, bed, "filling")
    bed.lua.execute("local R = ...; R.OLD = R.DANGER_FN; R.DANGER_FN = function() error('boom') end", R)
    G.beat()
    assert G.timer and "boom" in R.WATCH.error
    bed.lua.execute("local R = ...; R.DANGER_FN = R.OLD; R.WATCH = {on = false}; R.KEPT = nil", R)
    G.timer = None
    U.KEEP_OFF["lake_cistern"] = None
    R.ensure()
    assert G.timer and U.KEEP_OFF["lake_cistern"]


@test("a gate that will not shut against a danger: after a day the well is taken down and its shaft floored over")
def _():
    R, G, bed, U, p = rig()
    on(R, G, bed, "filling")
    G.danger, G.broken = "a beast", True
    step(R, bed)
    G.now += 1300
    step(R, bed)
    assert stat(R).stage == "capping"
    on(R, G, bed, "capped")
    assert G.blds[f"{p.x},{p.y},{p.zw}"] is None and bed.W.peek(p.x, p.y, p.zw).shape == "FLOOR"
    assert U.KEEP_OFF["lake_cistern"], "(0.117) its room and tunnel stay full and open to the lake: nobody digs into them"


@test("switched off while it fills: the gate is shut and stays shut, danger or none; on again it goes on (reviews 5, 4)")
def _():
    R, G, bed, U, p = rig()
    on(R, G, bed, "filling")
    r = R.step(bed.lua.table_from({"close": True, "dry_run": True}))
    assert r.shutting and not gate(G, p).closed
    G.broken = True
    R.step(bed.lua.table_from({"close": True}))
    G.broken = False
    G.beat()
    assert gate(G, p).closed and R.report().off is True
    G.beat()
    assert not G.timer
    assert R.step(bed.lua.table_from({"close": True})).closed and gate(G, p).closed
    assert step(R, bed).opened and not R.report().off


@test("a refill goes through every check of the first (review 8): the rock broken open, somebody below, a danger, a lake "
      "that rose: the gate stays shut; its well gone: built again first (review 8 of the merge)")
def _():
    R, G, bed, U, p = rig()
    on(R, G, bed, "filling")
    fill(R, G, bed, p)
    G.drain(p, 2)
    side = (p.x - 3, p.y - 2)
    if (p.gate.x, p.gate.y) == side:
        side = (p.x + 3, p.y - 2)
    G.set(*side, p.zr, bed.lua.table_from({"shape": "FLOOR"}))
    r = step(R, bed)
    assert r.waiting and "open at" in r.error and gate(G, p).closed, dict(r)
    G.set(*side, p.zr, bed.lua.table_from({"shape": "WALL"}))
    G.units[1] = bed.lua.table_from({"x": p.stair.x, "y": p.stair.y, "z": p.zr + 3})
    assert "below" in step(R, bed).error and gate(G, p).closed
    G.units[1] = None
    G.danger = "a beast"
    assert step(R, bed).danger and gate(G, p).closed
    G.danger = None
    G.set(p.water.x, p.water.y, p.zr + 1, bed.lua.table_from({"liquid": True, "depth": 7}))
    assert "a level higher" in step(R, bed).error and gate(G, p).closed
    G.set(p.water.x, p.water.y, p.zr + 1, bed.lua.table_from({"liquid": False, "depth": 0}))
    key = f"{p.x},{p.y},{p.zw}"
    G.blds[key] = None
    assert R.report().well_built is False
    step(R, bed)
    assert G.blds[key] and gate(G, p).closed
    G.work()
    assert step(R, bed).opened


@test("the lever gone after the fill: placed, linked anew, and it works again (review 11)")
def _():
    R, G, bed, U, p = rig()
    on(R, G, bed, "filling")
    fill(R, G, bed, p)
    G.blds[f"{p.lever.x},{p.lever.y},{p.zw}"] = None
    for _i in range(4):
        step(R, bed)
        G.work()
    G.drain(p, 2)
    assert step(R, bed).opened and not gate(G, p).closed


@test("a gate that never answers while all is dry: three pulls, then given up for its season, its rock let go (review 11)")
def _():
    R, G, bed, U, p = rig()
    on(R, G, bed, "try_open")
    G.held = True
    for _i in range(12):
        step(R, bed)
        G.now += 700
        if not stat(R).plan:
            break
    assert stat(R).none and "3 pulls" in stat(R).none and len(G.pulls) == 3 and not U.KEEP_OFF["lake_cistern"]


@test("a dry run touches nothing, at any stage: no lever, no mark, no building, no save (review 10, 11 of the merge)")
def _():
    R, G, bed, U, p = rig()
    for until in ("gate", "link", "try_open", "tunnel", "try_shut", "shaft", "top", "floor", "well", "plug", "filling", "done", None):
        before = (len(G.pulls), G.next_id, len(list(G.orders.keys())), stat(R).stage, len(list(G.blds.keys())), len(list(G.removed.values())))
        if stat(R).stage == "plug":
            gate(G, p).closed = False
        for o in ({}, {"close": True}):
            step(R, bed, dry_run=True, **o)
        if stat(R).stage == "plug":
            gate(G, p).closed = True
        after = (len(G.pulls), G.next_id, len(list(G.orders.keys())), stat(R).stage, len(list(G.blds.keys())), len(list(G.removed.values())))
        assert before == after, (until, before, after)
        if until == "done":
            fill(R, G, bed, p)
        elif until:
            on(R, G, bed, until)


@test("without leave the plug stays: dug, dry, waiting")
def _():
    R, G, bed, U, p = rig()
    on(R, G, bed, "plug")
    r = step(R, bed, open_caverns=False)
    assert r.asks_cavern and shape(bed, p.plug, p.zr) == "WALL"


@test("its rock is kept from every other dig of the AI, all of it, and its own digging goes through")
def _():
    R, G, bed, U, p = rig()
    keep = U.KEEP_OFF["lake_cistern"].tiles
    for x, y, z in ((p.plug.x, p.plug.y, p.zr), (p.x + 3, p.y, p.zr), (p.stair.x, p.stair.y, p.zr + 5), (p.x, p.y, p.zw)):
        assert keep[f"{x},{y},{z}"], (x, y, z)
    c = bed.lua.table_from([bed.lua.table_from({"x": p.plug.x, "y": p.plug.y, "text": "d"})])
    assert not bed.B.designate(c, p.zr, "dig"), "a vein's miner"
    G.refused = 0
    on(R, G, bed, "filling")
    assert not G.refused


@test("a gallery never runs beside a dry cavern floor or a hollow nobody has seen (review 2); a lake not walked whole, a level "
      "higher or fed by a river is refused (review 7)")
def _():
    R, G, bed, U, p = rig(plan=False)
    def look():
        got = R.find_place()
        return got if isinstance(got, tuple) else (got, None)
    plan = look()[0]
    g = list(plan.gallery.values())
    assert len(g) >= 2
    c = g[len(g) // 2]
    fort = lambda x, y: bed.W.peek(x, y, plan.zw).shape != "WALL"  # noqa: E731
    side = next((c.x + dx, c.y + dy) for dx, dy in ((0, 1), (1, 0), (0, -1), (-1, 0))
                if not fort(c.x + dx, c.y + dy) and not any(q.x == c.x + dx and q.y == c.y + dy for q in g))
    G.set(*side, plan.zw, bed.lua.table_from({"shape": "FLOOR", "feature": True, "hidden": True}))
    other = look()[0]
    assert other is None or other.zw != plan.zw or not any(
        abs(q.x - side[0]) <= 1 and abs(q.y - side[1]) <= 1 for q in other.gallery.values())
    was = R.LAKE_LOOK
    R.LAKE_LOOK = 300
    got = look()
    assert got[0] is None and "too big to walk whole" in got[1], got[1]
    R.LAKE_LOOK = was


@test("(r3) tanks given up and their zones gone since: asked once to be filled again, not for ever")
def _():
    R, G, bed, U, p = rig()
    on(R, G, bed, "gate")
    bed.lua.execute("local B = ...; B.filled_wells_keep = function() return 0 end", bed.B)
    stat(R).tanks_off = True
    assert step(R, bed, tanks="on", dry_run=True).ok and stat(R).tanks_off
    assert step(R, bed, tanks="on").ok and not stat(R).tanks_off
    assert not step(R, bed, tanks="on").ok


@test("(r3) told which caverns are known, the search looks at no other's lake")
def _():
    R, G, bed, U, p = rig(plan=False)
    names = [b.cavern for b in R.sources().values()]
    assert names
    R.ONLY = bed.lua.table_from({"Cavern9": True})
    assert not list(R.sources().values())
    R.ONLY = bed.lua.table_from({str(names[0]): True})
    assert list(R.sources().values())


@test("(r3) the levels of its shaft still to be dug are in the report")
def _():
    R, G, bed, U, p = rig()
    on(R, G, bed, "shaft")
    n = R.report().left
    assert n == p.zw - p.zr
    step(R, bed)
    G.work()
    assert R.report().left == n - 1


# --- the brain --------------------------------------------------------------------------------------------
import planner_lake_cistern as P  # noqa: E402
from planner import PLANNER_CONFIG, Memory  # noqa: E402
from types import SimpleNamespace  # noqa: E402


def world(row, rule="ai", found=True, **k):
    s = {"date": {"year": 251, "tick": 90000}, "dwarves": {"total": 20}, "stocks": {"mechanisms": 5}, "lake_cistern": row,
         "settings": {"open_caverns": rule}, "others_on_map": {},
         "map": {"layers": [{"name": "Cavern1", "z_top": 150, "z_bottom": 140, "discovered": True},
                            {"name": "Cavern2", "z_top": 120, "z_bottom": 110, "discovered": found}]},
         "water": {"waters": [{"kind": "cavern", "cavern": "Cavern1", "tiles": 900, "nearest": {"x": 1, "y": 1, "z": 145}},
                              {"kind": "cavern", "cavern": "Cavern2", "tiles": 900, "nearest": {"x": 1, "y": 1, "z": 115}}],
                   "bodies": [{"kind": "cavern", "nearest": {"z": 145}}]}}
    s.update(k)
    return s


def rule(s, on=True, memory=None):
    p, n = [], []
    ctx = SimpleNamespace(cfg={**PLANNER_CONFIG, "water_reserve_on": on}, memory=memory or Memory())
    P.reserve_rule(s, ctx, p, n)
    return [x.action for x in p if x.rule == P.RULE], n


@test("the brain: begun at 12 dwarves with a lake; leave is asked for the very lake it was planned at (review 6)")
def _():
    assert rule(world({}))[0] == [{"type": "lake_cistern", "seal": True}]
    assert not rule(world({}, dwarves={"total": 7}))[0]
    row = {"stage": "plug", "cavern": "Cavern2", "lake_z": 115, "gate": "shut"}
    assert not rule(world(row, rule="never", found=False))[0]
    assert rule(world(dict(row, cavern="Cavern1", lake_z=145), rule="never", found=False))[0][0]["open_caverns"] is True
    assert not rule(world(dict(row, cavern="Cavern9", lake_z=5), rule="never"))[0], "a layer nobody can name"
    assert rule(world(row, rule="ai", found=False))[0][0]["open_caverns"] is True


@test("the brain: switched off with the gate open or able to open: shut; shut already: nothing; the feature's off hook the same")
def _():
    from features.f_water import FEATURE
    for off in (lambda s: rule(s, on=False)[0],
                lambda s: (lambda p: (FEATURE["off"](s, None, p, []), [x.action for x in p])[1])([])):
        assert off(world({"stage": "filling", "gate": "open"})) == [{"type": "lake_cistern", "close": True}]
        assert off(world({"stage": "filling", "gate": "shut"})) and not off(world({"stage": "filling", "gate": "shut", "off": True}))
        assert not off(world({"stage": "dig", "gate": "none"})) and not off(world({"stage": "done", "gate": "shut"})) and not off(world({}))


    off = world({"stage": "done", "gate": "shut", "depth": 6, "tanks_off": True})
    p = []
    FEATURE["off"](off, None, p, [])
    assert [x.action for x in p] == [{"type": "lake_cistern", "tanks": "on"}]


@test("the effects' checks: a step further, a close, the tanks; a report without the section tells nothing")
def _():
    from effects import water_reserve as E, water_shaft_reach as H
    look = E.EFFECTS[0]["check"]
    r = lambda **k: {"lake_cistern": k}  # noqa: E731
    assert look(r(stage="dig", left=90), r(stage="dig", left=40), {}, {}) and look(r(stage="dig", left=1), r(stage="gate"), {}, {})
    assert not look(r(stage="dig", left=90), r(stage="dig", left=90), {}, {}) and look({}, {}, {}, {}) is None
    assert look(r(stage="filling", gate="open"), r(stage="filling", gate="shut"), {"close": True}, {})
    assert not look(r(stage="filling", gate="open"), r(stage="filling", gate="open"), {"close": True}, {})
    assert E.open_unwatched(r(stage="filling", gate="open", unwatched=True)) == 1 and E.open_unwatched({}) is None
    lids = lambda *g: {"projects": {"well_lids": list(g)}}  # noqa: E731
    row = {"gate": "open", "project_id": 1, "reach": {"read": True, "clear": False}}
    assert H.open_in_reach(lids(row)) == 1 and H.open_in_reach({}) is None
    assert H.opened({}, lids(row), {"close": False}, {}) is True and H.opened({}, lids(row), {"keep_shut": [1]}, {}) is None


@test("the brain: a full reserve holds water only while its well stands, and one that lost it is stepped on")
def _():
    row = {"stage": "done", "depth": 6, "gate": "shut", "well_built": True, "cavern": "Cavern1"}
    assert P.reserve_holds(world(row)) and not rule(world(row))[0]
    row["well_built"] = False
    assert not P.reserve_holds(world(row)) and rule(world(row))[0]


@test("the brain: the bucket tanks are given up once the reserve is full, not before; filled again after a dry week, or when "
      "the reserve is closed for good")
def _():
    m = Memory()

    def tanks(row, tick=90000, on=True):
        s, p = world(row), []
        s["date"]["tick"] = tick
        P.tank_rule(s, SimpleNamespace(cfg={**PLANNER_CONFIG, "water_reserve_on": on}, memory=m), p, [])
        return [x.action.get("tanks") for x in p]
    full = {"stage": "done", "depth": 6, "gate": "shut", "well_built": True, "tanks": 2}
    assert tanks({"stage": "filling", "depth": 5, "gate": "open", "tanks": 2}) == []
    assert tanks(full) == ["off"] and tanks(dict(full, tanks=0)) == [] and tanks(dict(full, well_built=False)) == []
    m = Memory()
    off = dict(full, tanks=0, tanks_off=True)
    assert tanks(off) == [] and tanks(dict(off, depth=1)) == [] and tanks(dict(off, depth=1), 90000 + 6 * 1200) == []
    assert tanks(dict(off, depth=1), 90000 + 7 * 1200) == ["on"]
    assert tanks(off, 90000 + 8 * 1200) == [] and tanks(dict(off, depth=1), 90000 + 9 * 1200) == [], "the week begins anew"
    m = Memory()
    gone = {"stage": "capped", "tanks": 0, "tanks_off": True}
    assert tanks(gone) == [] and tanks(gone, 90000 + 7 * 1200) == ["on"]


@test("the bridge's side of it: the AI's own pond zones alone, and a dry run counts only")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime()
    src = (ROOT / "lua" / "ai-builder-wells-place.lua").read_text(encoding="utf-8")
    src = src[src.index("function filled_wells_keep("):src.index("-- A cistern that never filled")]
    lua.execute("""
        local function z(name, t, keep) return {name = name, type = t, zone_settings = {pond = {flag = {keep_filled = keep}}}} end
        ZONES = {z('AI winter cistern', 5, true), z('mine', 5, true), z('AI winter cistern', 6, true)}
        df = {civzone_type = {Pond = 5}, global = {world = {buildings = {other = {ANY_ZONE = ZONES}}}}}
        FILLED_WELL_ZONE = 'AI winter cistern'""" + "\n" + src)
    g = lua.globals()
    keep = lambda i: g.ZONES[i].zone_settings.pond.flag.keep_filled  # noqa: E731
    assert g.filled_wells_keep(False, True) == 1 and keep(1)
    assert g.filled_wells_keep(False) == 1 and not keep(1) and keep(2) and keep(3)
    assert g.filled_wells_keep(False) == 0 and g.filled_wells_keep(True) == 1 and keep(1)


@test("a well over 2/7 of water gives none, whatever it stands over; one with no reading is taken at its word")
def _():
    from planner_wells_caverns import usable_wells
    s = {"buildings": {"other": {"Well": 1}}, "env_hazards": {"frost": {"wells": [{"id": 1, "x": 1, "y": 1, "z": 9, "water": "water", "depth": 2}]}}}
    assert usable_wells(s) == 0
    s["env_hazards"]["frost"]["wells"][0]["depth"] = 3
    assert usable_wells(s) == 1 and usable_wells({"buildings": {"other": {"Well": 1}}}) == 1


@test("(r3) the tunnel is asked for as soon as its gate stands open, then once a week")
def _():
    m = Memory()
    row = lambda stage, left: {"stage": stage, "left": left, "gate": "open", "cavern": "Cavern1"}  # noqa: E731
    assert not rule(world(row("dig", 9)), memory=m)[0]
    assert rule(world(row("tunnel", 12)), memory=m)[0] and not rule(world(row("tunnel", 12)), memory=m)[0]
    assert rule(world(row("tunnel", 12), date={"year": 251, "tick": 90000 + 7 * 1200}), memory=m)[0]


@test("(r3) never open a cavern: the search is told the known ones; closing a way up is no step a hold may rest")
def _():
    assert rule(world({}, rule="never", found=False))[0] == [{"type": "lake_cistern", "seal": True, "caverns": ["Cavern1"]}]
    assert rule(world({"stage": "capping", "gate": "none"}))[0][0].get("shut") is True


@test("(r3) its answers to wait book no wait of 2 to 7 days, but where it waits for the cavern; its steps are no loop")
def _():
    from planner_core import LOOP_EXEMPT, Proposal, note_refusal
    import planner_refusal_streak as RS
    a = Proposal(P.RULE, {"type": "lake_cistern"}, "x", 4)
    for more, waits in (({"searching": True}, False), ({"stage": "shaft"}, False), ({"stage": "capping"}, False),
                        ({"danger": "a beast", "shutting": True}, False), ({"danger": "a beast"}, True), ({"asks_cavern": True}, True)):
        m, s = Memory(), world({})
        for i in range(4):
            r = {"ok": False, "rejected": True, "waiting": True, "error": "so it is", **more}
            note_refusal(m, a, r, 1000 + i, state=s)
            RS.note(m, a, r, s, 1000 + i, PLANNER_CONFIG)
        assert bool(m.refusals) is waits and bool(m.refusal_streaks) is waits, more
    assert P.RULE in LOOP_EXEMPT


@test("(r3) a step that changes nothing is told as such; never one while its gate is open, it is held for a danger, or it closes")
def _():
    from effect_ledger import HOLD
    from effects import water_reserve as E
    r = lambda **k: {"lake_cistern": k}  # noqa: E731
    look, a = E.EFFECTS[0]["check"], {"type": "lake_cistern"}
    assert "lake_cistern" in HOLD and look(r(), r(), a, {}) is False
    assert look(r(stage="shaft", left=9), r(stage="shaft", left=8), a, {}) is True
    for now in ({"stage": "filling", "gate": "open"}, {"stage": "filling", "gate": "shut", "held": "a beast"}, {"stage": "capping"}):
        assert look(r(**now), r(**now), a, {}) is None, now


if __name__ == "__main__":
    finish()
