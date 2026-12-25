"""(0.111 reserve) The reserve that is walled up from the inside once it is full (lua/ai-lake-cistern-seal.lua), built stage
by stage on a real cavern piece; the rig is test_110_water_reserve's, with water that falls into a room a level lower.
    python tests/test_111_reserve_seal.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
import harness  # noqa: E402

_test, harness.test = harness.test, (lambda name: (lambda f: f))
import test_110_water_reserve as T  # noqa: E402
harness.test = _test
from harness import finish, test  # noqa: E402

LOW = r"""
local G, W, dfhack = ...
local function k(x, y, z) return x .. ',' .. y .. ',' .. z end
local work = G.work
function G.work()
  for key, b in pairs(G.blds) do
    if b.text == 'Cw' and not b.built then G.set(b.x, b.y, b.z, {shape = 'WALL', material = 'CONSTRUCTION', liquid = false, depth = 0}); G.blds[key] = nil end
  end
  local rest = {}
  for _, c in ipairs(G.removed) do
    if W.peek(c.x, c.y, c.z).shape == 'WALL' then G.set(c.x, c.y, c.z, {shape = 'FLOOR'}) else table.insert(rest, c) end
  end
  G.removed = rest
  return work()
end
-- water: through the open gate over the landing into the room (one seventh a call); the gate shut: what stands above runs down
local depth = {}
local function put(x, y, z, v) depth[k(x, y, z)] = v; G.set(x, y, z, {liquid = v > 0, depth = v}) end
function G.water(p)
  if W.peek(p.plug.x, p.plug.y, p.zr).shape == 'WALL' then return end
  for i = 2, #p.tunnel do put(p.tunnel[i].x, p.tunnel[i].y, p.zr, 7) end
  local g = G.blds[k(p.gate.x, p.gate.y, p.zr)]
  local inside = {p.seal}
  for _, c in ipairs(p.land) do table.insert(inside, c) end
  if g and g.closed then for _, c in ipairs(inside) do if W.peek(c.x, c.y, p.zr).shape ~= 'WALL' then put(c.x, c.y, p.zr, 0) end end return end
  if W.peek(p.seal.x, p.seal.y, p.zr).shape == 'WALL' then return end
  for _, c in ipairs(inside) do put(c.x, c.y, p.zr, 3) end
  for y = p.y - 2, p.y + 2 do for x = p.x - 2, p.x + 2 do put(x, y, p.zb, math.min(7, (depth[k(x, y, p.zb)] or 0) + 1)) end end
end
function G.room(p, v) for y = p.y - 2, p.y + 2 do for x = p.x - 2, p.x + 2 do put(x, y, p.zb, v) end end end
"""


def rig():
    R, G, bed, U, _ = T.rig(plan=False)
    bed.lua.execute(LOW, G, bed.W, R.dfhack)
    r = step(R, bed)
    assert r.ok and r.stage == "dig", dict(r)
    return R, G, bed, U, T.stat(R).plan


def step(R, bed, **o):
    return T.step(R, bed, **{"seal": True, **o})


def on(R, G, bed, until, **o):
    return T.on(R, G, bed, until, **{"seal": True, **o})


def fill(R, G, bed, p):
    for _ in range(20):
        G.water(p)
        G.beat()
        step(R, bed)
        if T.stat(R).stage != "filling":
            return
    raise AssertionError("never full")


def sealed():
    R, G, bed, U, p = rig()
    on(R, G, bed, "filling")
    fill(R, G, bed, p)
    G.water(p)
    on(R, G, bed, "done")
    return R, G, bed, U, p


def at(bed, c, z):
    return bed.W.peek(c.x, c.y, z)


@test("the room lies a level under the lake's top, its landing on the lake's level with rock all round; every stage in its order; full "
      "at 5/7 the gate shuts, the landing falls dry, the masons wall the way up, the stair goes and is floored over")
def _():
    R, G, bed, U, p = rig()
    assert p.zb == p.zr - 1 and p.zw >= p.zr + 3
    land = list(p.land.values())
    assert (land[0].x, land[0].y) == (p.stair.x, p.stair.y)
    chain = land + [p.seal, p.gate]
    assert all(abs(a.x - b.x) + abs(a.y - b.y) == 1 for a, b in zip(chain, chain[1:])), "side by side from the stair to the gate"
    seen = on(R, G, bed, "filling")
    assert seen == ["dig", "gate", "link", "try_open", "tunnel", "try_shut", "shaft", "top", "floor", "well", "plug", "filling"], seen
    assert at(bed, p.seal, p.zr).shape == "FLOOR" and R.leaky(p) is None
    fill(R, G, bed, p)
    s = T.stat(R)
    assert s.stage == "drain" and T.gate(G, p).closed and R.report().depth >= 5
    r = step(R, bed)
    assert r.waiting and r.wet == 3 and at(bed, p.stair, p.zw).shape == "FLOOR", "nobody goes down while it is wet"
    G.water(p)
    seen = on(R, G, bed, "done")
    assert seen == ["drain", "down", "wall", "floor", "done"], seen
    assert at(bed, p.seal, p.zr).shape == "WALL" and at(bed, p.stair, p.zw).shape == "FLOOR"
    G.beat()
    rep = R.report()
    assert rep.sealed is True and rep.well_built is True and not G.timer
    assert step(R, bed).sealed and step(R, bed).done


@test("sealed: a beast in the lake, the gate broken: nothing is done, the well stands and gives; the same without the wall: closed")
def _():
    R, G, bed, U, p = sealed()
    G.danger = "a swimming beast"
    key = f"{p.gate.x},{p.gate.y},{p.zr}"
    G.blds[key] = None
    for _i in range(4):
        assert step(R, bed).sealed
        G.work()
    assert T.stat(R).stage == "done" and R.report().well_built
    R, G, bed, U, p = rig()
    on(R, G, bed, "filling")
    fill(R, G, bed, p)
    G.water(p)
    on(R, G, bed, "wall")
    G.blds[f"{p.gate.x},{p.gate.y},{p.zr}"] = None
    step(R, bed)
    assert T.stat(R).stage == "floor" and T.stat(R).after == "capping"
    on(R, G, bed, "capped")
    assert at(bed, p.stair, p.zw).shape == "FLOOR" and bed.W.peek(p.x, p.y, p.zw).shape == "FLOOR"


@test("a danger near the lake while the way is being walled up: nobody new is sent, whoever is below comes up first, the stair is "
      "closed; gone: it goes on")
def _():
    R, G, bed, U, p = rig()
    on(R, G, bed, "filling")
    fill(R, G, bed, p)
    G.water(p)
    G.danger = "a beast"
    for _i in range(3):
        assert step(R, bed).danger and T.stat(R).stage == "drain"
    G.danger = None
    on(R, G, bed, "wall")
    step(R, bed)                                   # the wall is placed, a mason comes
    assert G.blds[f"{p.seal.x},{p.seal.y},{p.zr}"]
    G.units[1] = bed.lua.table_from({"x": p.stair.x, "y": p.stair.y, "z": p.zr})
    G.danger = "a beast"
    step(R, bed)
    assert not G.blds[f"{p.seal.x},{p.seal.y},{p.zr}"], "no mason is called to it any more"
    for _i in range(3):
        r = step(R, bed)
        G.work()
        assert "below" in r.error and at(bed, p.stair, p.zw).shape == "STAIR_DOWN"
    G.units[1] = None
    on(R, G, bed, "drain")
    assert at(bed, p.stair, p.zw).shape == "FLOOR"
    G.danger = None
    on(R, G, bed, "done")
    assert R.report().sealed


@test("low again years on: the wall down behind the shut gate, floored over, every check of an opening, filled and walled up anew; "
      "with a danger or without leave the wall stays, and it is not opened twice within weeks")
def _():
    R, G, bed, U, p = sealed()
    G.room(p, 3)
    assert step(R, bed, open_caverns=False).asks_cavern
    G.danger = "a beast"
    assert "wall stays" in step(R, bed).error and at(bed, p.seal, p.zr).shape == "WALL"
    G.danger = None
    seen = on(R, G, bed, "filling")
    assert seen == ["done", "down", "unwall", "floor", "filling"], seen
    assert T.gate(G, p).closed and at(bed, p.stair, p.zw).shape == "FLOOR"
    step(R, bed)
    assert not T.gate(G, p).closed
    fill(R, G, bed, p)
    G.water(p)
    on(R, G, bed, "done")
    assert R.report().sealed
    G.room(p, 3)
    assert "again in time" in step(R, bed).error
    G.now += 60 * 1200
    step(R, bed)
    assert T.stat(R).stage == "down"


@test("the shaft's last tile stays shut until the well has its parts: no open hole in the well room for want of a bucket")
def _():
    R, G, bed, U, p = rig()
    on(R, G, bed, "well")
    assert bed.W.peek(p.x, p.y, p.zw).shape == "FLOOR"
    bed.lua.execute("local B = ...; COUNT = B.count_items; B.count_items = function(n) if n == 'BUCKET' then return 0, 0 end return 1, 0 end", bed.B)
    r = step(R, bed)
    assert r.waiting and "bucket" in r.error and bed.W.peek(p.x, p.y, p.zw).shape == "FLOOR"
    bed.lua.execute("local B = ...; B.count_items = COUNT", bed.B)
    G.units[1] = bed.lua.table_from({"x": p.x, "y": p.y, "z": p.zw})
    assert "stands over" in step(R, bed).error
    G.units[1] = None
    assert step(R, bed).well and bed.W.peek(p.x, p.y, p.zw).shape == "EMPTY" and G.blds[f"{p.x},{p.y},{p.zw}"]


@test("a dwarf fallen into the full, sealed room: the floor taken up and a stair built for them, then closed again; the lake's fish "
      "are nobody: with one in the room it fills on")
def _():
    R, G, bed, U, p = rig()
    # the real question: the fort's own, or anybody
    bed.lua.execute("""local B, G = ...
      B.units_on_tiles = function(tiles, z, ours) local n = 0; for _, t in ipairs(tiles) do for _, u in ipairs(G.units) do
        if u.x == t.x and u.y == t.y and u.z == z and not (ours and u.fish) then n = n + 1 end end end return n end""", bed.B, G)
    on(R, G, bed, "filling")
    G.units[1] = bed.lua.table_from({"x": p.x, "y": p.y + 1, "z": p.zb, "fish": True})
    fill(R, G, bed, p)
    assert T.stat(R).stage == "drain" and T.stat(R).held is None
    G.water(p)
    on(R, G, bed, "done")
    G.units[1] = bed.lua.table_from({"x": p.stair.x, "y": p.stair.y, "z": p.zr})
    for _i in range(4):
        step(R, bed)
        G.work()
    assert at(bed, p.stair, p.zw).shape == "STAIR_DOWN" and at(bed, p.seal, p.zr).shape == "WALL"
    G.units[1] = None
    on(R, G, bed, "done")
    assert at(bed, p.stair, p.zw).shape == "FLOOR"


@test("a dry run touches nothing at the new stages; its rock on both levels is kept from other digs")
def _():
    R, G, bed, U, p = rig()
    keep = U.KEEP_OFF["lake_cistern"].tiles
    assert keep[f"{p.x},{p.y},{p.zb}"] and keep[f"{p.seal.x},{p.seal.y},{p.zr}"]

    def look():
        s = T.stat(R)
        return (len(G.pulls), G.next_id, len(list(G.orders.keys())), s.stage, s.after, s.work, s.sealed, len(list(G.blds.keys())),
                len(list(G.removed.values())), bed.W.peek(p.x, p.y, p.zw).shape)

    def dry():
        before = look()
        step(R, bed, dry_run=True)
        assert before == look(), (before, look())
    for until in ("well", "filling"):
        on(R, G, bed, until)
        dry()
    fill(R, G, bed, p)
    G.water(p)
    for until in ("drain", "down", "wall", "floor", "done"):
        on(R, G, bed, until)
        dry()
    G.room(p, 2)
    dry()
    for until in ("down", "unwall", "floor"):
        on(R, G, bed, until)
        dry()


@test("the lid over the water and the floor under it are kept from other digs too, on both shapes")
def _():
    for make in (rig, T.rig):
        R, G, bed, U, p = make()
        keep = U.KEEP_OFF["lake_cistern"].tiles
        low = p.zb or p.zr
        for x, y, z in ((p.x + 2, p.y + 2, low - 1), (p.x - 2, p.y - 2, low + 1), (p.plug.x, p.plug.y, p.zr + 1), (p.plug.x, p.plug.y, p.zr - 1)):
            assert keep[f"{x},{y},{z}"], (x, y, z)


@test("a lesser danger over the lake is judged by the lake's own cavern, though another cavern lies ten levels up")
def _():
    R, G, bed, U, p = rig()
    old = R.reqscript
    R.DANGER_FN = None
    bed.lua.execute("""local R, B, old, p = ...
      R.reqscript = function(n) if n == 'ai-shaft-reach' then return {verdict = function() return {read = true, clear = true} end} end return old(n) end
      R.dfhack.units = {getReadableName = function() return 'a bat' end}
      -- as the real one: a well's cavern read at its own opening unless told
      B.shaft_threats = function(ws) local o = {}
        for i, w in ipairs(ws) do
          if w.cave == nil then w.cave = w.hz > p.zr + 5 and 'upper' or 'lake' end
          if w.cave == 'lake' and p.zr + 4 < w.hz then o[i] = {u = {}, v = {}} end end return o end""", R, bed.B, old, p)
    assert "a bat" in R.danger_at(p, True)


def orders_back(R, G, bed):
    """The real call-back reads DF's map and jobs: here the rig's list."""
    bed.lua.execute("""local S, G = ...
      S.leave_up = function(x, y, z) for i = #G.removed, 1, -1 do local c = G.removed[i]
        if c.x == x and c.y == y and c.z == z then table.remove(G.removed, i) end end end""", R.SEALER, G)


@test("(review 1) about to take the wall down and the gate is broken or open: the wall stays up, the stair is closed")
def _():
    for how in ("gone", "open"):
        R, G, bed, U, p = sealed()
        orders_back(R, G, bed)
        G.room(p, 3)
        on(R, G, bed, "unwall")
        step(R, bed)                                    # the masons have their order
        if how == "gone":
            G.blds[f"{p.gate.x},{p.gate.y},{p.zr}"] = None
        else:
            T.gate(G, p).closed = False
        r = step(R, bed)
        assert T.stat(R).stage == "floor" and T.stat(R).after == "done", (how, dict(r))
        assert not list(G.removed.values()), "the order is called back"
        on(R, G, bed, "done")
        assert at(bed, p.seal, p.zr).shape == "WALL" and at(bed, p.stair, p.zw).shape == "FLOOR"


@test("(review 4) a danger while the floor over the stair is about to be taken up: the order is called back, it stays closed")
def _():
    R, G, bed, U, p = rig()
    orders_back(R, G, bed)
    on(R, G, bed, "filling")
    fill(R, G, bed, p)
    G.water(p)
    on(R, G, bed, "down")
    step(R, bed)
    assert len(list(G.removed.values())) == 1
    G.danger = "a beast"
    step(R, bed)
    assert not list(G.removed.values())
    step(R, bed)
    G.work()
    assert T.stat(R).stage == "drain" and at(bed, p.stair, p.zw).shape == "FLOOR"


@test("(review 5) full and the gate will not shut: mended and pulled, after three days the well is closed")
def _():
    R, G, bed, U, p = rig()
    on(R, G, bed, "filling")
    T.stat(R).stage = "drain"
    G.broken = True
    assert step(R, bed).waiting and T.stat(R).shut_since
    G.now += 4 * 1200
    step(R, bed)
    assert T.stat(R).stage == "capping"


@test("(review 6, 7) a danger that holds it half full for two weeks: walled up as it is; opened again later it fills, and is not "
      "walled up at once for the old danger's sake")
def _():
    R, G, bed, U, p = rig()
    on(R, G, bed, "filling")
    for _i in range(3):
        G.water(p)
    G.danger = "a beast"
    G.beat()
    G.water(p)
    step(R, bed)
    assert T.stat(R).held and T.stat(R).stage == "filling" and R.report().depth == 3
    G.now += 15 * 1200
    G.danger = None
    G.danger = "a beast"
    step(R, bed)
    assert T.stat(R).stage == "drain" and not T.stat(R).held
    G.danger = None
    on(R, G, bed, "done")
    G.now += 60 * 1200
    on(R, G, bed, "filling")
    step(R, bed)
    assert T.stat(R).stage == "filling" and not T.gate(G, p).closed
    fill(R, G, bed, p)
    assert R.report().depth >= 5


@test("(review 8) the seal's switch off before it was walled up: it goes on as the older shape, gate and all")
def _():
    R, G, bed, U, p = rig()
    on(R, G, bed, "filling")
    for _i in range(8):
        G.water(p)
        G.beat()
        step(R, bed, seal=False)
    assert T.stat(R).stage == "done" and T.gate(G, p).closed
    G.water(p)
    G.room(p, 2)
    assert step(R, bed, seal=False).opened and T.stat(R).stage == "filling"


# --- the brain ---
P, world, rule = T.P, T.world, T.rule
ROW = {"seal": True, "gate": "shut", "depth": 5, "well_built": True, "cavern": "Cavern1", "lake_z": 145}


@test("the brain: full with only a gate between: stepped on, at once; walled up: left alone, gate or none; low: stepped on; the "
      "seal's switch off: no word of it, and a full one is left alone as before")
def _():
    from planner import PLANNER_CONFIG
    row = lambda **k: world({**ROW, **k})  # noqa: E731
    for stage in ("drain", "down", "wall", "floor", "done"):
        got = rule(row(stage=stage, sealed=False))[0]
        assert got and got[0]["seal"] is True, stage
        assert P.reserve_holds(row(stage=stage, sealed=False)) and not P.reserve_coming(row(stage=stage)), stage
    assert not rule(row(stage="done", sealed=True))[0] and not rule(row(stage="done", sealed=True, gate="none"))[0]
    assert rule(row(stage="done", sealed=True, depth=3))[0] and rule(row(stage="done", sealed=True, well_built=False))[0]
    # (review 2, 9) somebody in the full room: stepped on at once; its gate gone at 3/7, or no leave: not asked for ever
    assert rule(row(stage="done", sealed=True, below=1))[0]
    assert not rule(row(stage="done", sealed=True, gate="none", depth=3))[0]
    assert not rule(world({**ROW, "stage": "done", "sealed": True, "depth": 3, "cavern": "Cavern2", "lake_z": 115}, rule="never", found=False))[0]
    PLANNER_CONFIG["water_reserve_seal_on"] = False
    try:
        assert rule(world({}))[0] == [{"type": "lake_cistern"}] and not rule(row(stage="done", sealed=False))[0]
    finally:
        PLANNER_CONFIG["water_reserve_seal_on"] = True


@test("the brain orders the parts of the reserve's well (nobody did), and none once it is placed and has them")
def _():
    from planner import PLANNER_CONFIG, Memory
    def recipes(row, **k):
        s = world(row, **k)
        s.update(orders=[], buildings={"workshops": {"Masons": 1, "Mechanics": 1, "Carpenters": 1, "Clothiers": 1}},
                 supplies={"buckets": 0, "ropes": 0})
        s["stocks"] = {"mechanisms": 5, "blocks": 0, "wood": 9, "cloth": 3}
        p = []
        P.reserve_rule(s, T.SimpleNamespace(cfg={**PLANNER_CONFIG, "water_reserve_on": True}, memory=Memory()), p, [])
        return {x.action["recipe"] for x in p if x.rule == "water_reserve_parts"}
    dig = {"stage": "floor", "cavern": "Cavern1", "gate": "shut", "seal": True}
    assert recipes(dig) == {"stone_blocks", "wooden_bucket", "cloth_rope"}
    assert not recipes({**ROW, "stage": "floor"}) and not recipes({**dig, "stage": "gate", "floodgates_free": 1})
    assert not recipes({**dig, "stage": "well", "well_placed": True}, planned={"n": 0, "list": []})


@test("the effect's check: a stage on after the filling is a step (`floor` comes twice); standing still is none")
def _():
    from effects import water_reserve as E
    look = E.EFFECTS[0]["check"]
    r = lambda **k: {"lake_cistern": {**ROW, **k}}  # noqa: E731
    assert look(r(stage="wall"), r(stage="floor"), {}, {}) is True and look(r(stage="drain"), r(stage="drain"), {}, {}) is False
    assert look(r(stage="done", sealed=False), r(stage="done", sealed=True), {}, {}) is True
    assert E.behind_a_gate(r(stage="done", sealed=False)) == 1 and E.behind_a_gate(r(stage="done", sealed=True)) == 0
    assert E.behind_a_gate({}) is None


if __name__ == "__main__":
    finish()
