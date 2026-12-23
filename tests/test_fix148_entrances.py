"""(0.105.148 B3, B6) An entrance keyed by its spot, and the siege workshop's
room search that finishes.

B3: the scan numbered the entrances (and chose their first tile, the spot)
in the order the walk from the citizens reached them, so a rescan with the
dwarves elsewhere gave one gate another id: its refusals, ledger rows and
outcomes were booked under ids 1/2/3. Now the openings are clustered in map
order (lua/ai-gates-scan.lua cluster), every action on an entrance carries
its spot (planner_core_outcomes.stamp_entrance_spots), the bridge runs it on
the entrance at that spot (ai-bridge.lua run_action, entrance_id_at), and the
refusal key, the ledger and the outcome books use the spot.

B6: lua/ai-siege.lua shop_spot_anywhere keeps its search across a new map of
the inside, by the entrance's spot; the brain asks again a day after a
`searching` answer, with no back-off (planner_core_refusals).

    python tests/test_fix148_entrances.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import test, finish, need_lua  # noqa: E402
from lua_modules_util import module_src  # noqa: E402

LUA_DIR = ROOT / "lua"
DAY = 1200


# --- B3: the scan ---------------------------------------------------------------------------

GATES_HARNESS = r"""
local src = ...
local env = setmetatable({}, {__index = _G})
assert(load(src, 'ai-gates', 't', env))()
local W = {}
function env.tile(x, y, z)
  local lvl = W.map[z]; if not lvl then return nil end
  local row = lvl[y]; if not row then return nil end
  local ch = row:sub(x + 1, x + 1)
  if ch == '' then return nil end
  if ch == '#' then return {walk = false, shape = 'WALL'} end
  return {walk = true, shape = 'FLOOR', outside = ch == 'o', feature = ch == 'c', depth = 0, material = 'STONE'}
end
function env.map_size() return 30, 19, 1 end
W.buildings = {}
function env.gate_buildings() return W.buildings end
W.at = {}
function env.building_at(x, y, z) return W.at[x .. ',' .. y .. ',' .. z] end
return env, W
"""

FORT = [
    "##############################",   # 0
    "##############################",   # 1
    "oooo..........................",   # 2  A
    "oooo#####.....................",   # 3
    "oooo#####.....................",   # 4
    "oooo..........................",   # 5  B
    "oooo..........................",   # 6  B
    "oooo#####.....................",   # 7
    "oooo#####.....................",   # 8
    "oooo..........................",   # 9  C
    "oooo..........................",   # 10
    "oooo..........................",   # 11
    "oooo..........................",   # 12
    "oooo..........................",   # 13
    "oooo..........................",   # 14
    "oooo#####.....................",   # 15
    "#############.################",   # 16
    "#############.........cccccccc",   # 17
    "##############################",   # 18
]


def gates():
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    M, W = lua.execute(GATES_HARNESS, module_src("ai-gates.lua"))
    level = lua.table()
    for y, r in enumerate(FORT):
        level[y] = r
    m = lua.table()
    m[0] = level
    W.map = m
    return lua, M, W


def scan_rows(lua, M, W, starts):
    st = lua.table_from({i + 1: lua.table_from({"x": x, "y": y, "z": 0}) for i, (x, y) in enumerate(starts)})
    es, _, _ = M.find_entrances(st, W.buildings)
    return [(es[i].id, es[i].kind, es[i].x, es[i].y, es[i].z) for i in range(1, len(es) + 1)]


@test("B3 two scans that reach the same entrances in another order (the dwarves elsewhere) give each the "
      "same id and the same spot")
def _():
    need_lua()
    lua, M, W = gates()
    a = scan_rows(lua, M, W, [(20, 8)])
    b = scan_rows(lua, M, W, [(5, 14)])           # beside C: the walk reaches C's openings first
    c = scan_rows(lua, M, W, [(13, 17), (9, 2)])  # by the cavern way and A
    assert len(a) == 4, a
    assert a == b == c, (a, b, c)
    # each spot is the entrance's first tile in map order (the lowest z, y, x of its inside tiles)
    spots = {(k, y) for _, k, x, y, _ in a}
    assert ("surface", 2) in spots and ("surface", 5) in spots and ("surface", 9) in spots, spots


@test("B3 entrance_id_at: the entrance at a spot now, nil for none or a bad spot")
def _():
    need_lua()
    lua, M, W = gates()
    st = lua.table_from({1: lua.table_from({"x": 20, "y": 8, "z": 0})})
    es, _, _ = M.find_entrances(st, W.buildings)
    M.GATES = lua.table_from({"scanned": True, "entrances": es})
    for i in range(1, len(es) + 1):
        e = es[i]
        assert M.entrance_id_at(f"{e.x},{e.y},{e.z}") == e.id
    assert M.entrance_id_at("1,1,1") is None
    assert M.entrance_id_at("nonsense") is None
    assert M.entrance_id_at(None) is None


@test("B3 the bridge runs an action that carries entrance_spot on the entrance at that spot")
def _():
    # (0.106) the bridge's own lines, run with the real gates module: refused when
    # no entrance is at the spot (it was run on whatever had the number)
    need_lua()
    src = (LUA_DIR / "ai-bridge.lua").read_text(encoding="utf-8")
    body = src[src.index("function run_action(action)"):]
    body = body[body.index("if type(action.entrance_spot) == 'string'"):body.index("local result = fn(action)")]
    lua, M, W = gates()
    scan = lambda: M.find_entrances(lua.table_from({1: lua.table_from({"x": 20, "y": 8, "z": 0})}), W.buildings)[0]  # noqa: E731
    M.GATES = lua.table_from({"scanned": True, "entrances": scan()})
    run = lua.execute("""local M, body, feat = ...
        local F = setmetatable({}, {__index = _G})
        F.reqscript = function(n) return n == 'ai-gates' and M or M.U end
        assert(load(feat, 'ai-feat-gates', 't', F))()
        M.reqscript = function(n) if n == 'ai-feat-gates' then return F end error(n) end
        local env = setmetatable({reqscript = function() return M end}, {__index = _G})
        return assert(load('return function(action) ' .. body .. ' return {ok = true, ran = action.entrance_id} end',
                           'run_action', 't', env))()""", M, body,
                      (LUA_DIR / "ai-feat-gates.lua").read_text(encoding="utf-8"))
    act = lambda ty, spot, **kw: lua.table_from(dict({"type": ty, "entrance_id": 1, "entrance_spot": spot}, **kw))  # noqa: E731
    es = M.GATES.entrances
    last = es[len(es)]
    spot = f"{last.x},{last.y},{last.z}"
    makers = ("build_gate_doors", "fortify_entrance", "build_gatehouse", "place_gate_lever", "place_traps",
              "cut_entrance", "build_killzone", "free_gate_jobs", "build_wings")
    assert len(es) > 1 and not len(last.equipment)                        # an open entrance: no gate there yet
    for ty in makers:
        r = run(act(ty, spot))
        assert r.ok and r.ran == last.id, (ty, dict(r))                   # by the spot, not the number it came with
        r = run(act(ty, "1,1,1"))
        assert r.ok is False and r.moved and r.waiting and r.action == ty and not r.ran, (ty, dict(r))
    # not for ever: the refusal asks for the report again, and the spot that names is accepted
    assert r.stale[1] == "entrances" and not M.GATES.rescan
    for _i in range(3):
        M.GATES.entrances = scan()
        for i in range(1, len(es) + 1):
            e = M.GATES.entrances[i]
            assert run(act("fortify_entrance", f"{e.x},{e.y},{e.z}")).ran == e.id
    # the check itself failing refuses too
    M.pin_entrance = lua.eval("function() error('x') end")
    r = run(act("build_gate_doors", spot))
    assert r.ok is False and r.waiting and not r.ran, dict(r)


# --- B3: the brain --------------------------------------------------------------------------

def state(ents, tick=10 * DAY):
    return {"date": {"year": 0, "tick": tick}, "entrances": {"scanned": True, "entrances": ents}}


A = {"id": 1, "kind": "surface", "x": 5, "y": 2, "z": 0, "sealed": True}
B = {"id": 2, "kind": "surface", "x": 5, "y": 9, "z": 0, "sealed": True}


@test("B3 actions on an entrance carry its spot; the refusal key and the ledger key are the spot's, the same "
      "under any id")
def _():
    from planner_core import Proposal, refusal_key, REFUSAL_KEYS
    from planner_entrance_spots import stamp_entrance_spots
    from planner_attempts import attempt_key
    assert "entrance_spot" in REFUSAL_KEYS
    p1 = Proposal("traps", {"type": "place_traps", "entrance_id": 1, "kind": "cage", "count": 4}, "", 5)
    stamp_entrance_spots(state([A, B]), [p1])
    assert p1.action["entrance_spot"] == "5,2,0", p1.action
    # the rescan numbered them anew: A is 2 now
    p2 = Proposal("traps", {"type": "place_traps", "entrance_id": 2, "kind": "cage", "count": 4}, "", 5)
    stamp_entrance_spots(state([dict(B, id=1), dict(A, id=2)]), [p2])
    assert p2.action["entrance_spot"] == "5,2,0", p2.action
    assert refusal_key(p1) == refusal_key(p2), (refusal_key(p1), refusal_key(p2))
    assert attempt_key(p1) == attempt_key(p2)
    # the other entrance's key differs
    p3 = Proposal("traps", {"type": "place_traps", "entrance_id": 1, "kind": "cage", "count": 4}, "", 5)
    stamp_entrance_spots(state([dict(B, id=1), dict(A, id=2)]), [p3])
    assert p3.action["entrance_spot"] == "5,9,0" and refusal_key(p3) != refusal_key(p1)
    # an action without an entrance, or one already stamped, is left alone
    p4 = Proposal("x", {"type": "work_order", "recipe": "mechanisms"}, "", 5)
    p5 = Proposal("x", {"type": "build_wings", "entrance_id": 1, "entrance_spot": "9,9,9"}, "", 5)
    stamp_entrance_spots(state([A]), [p4, p5])
    assert "entrance_spot" not in p4.action and p5.action["entrance_spot"] == "9,9,9"
    # unstamped (no entrances read): keyed by the id as before
    p6 = Proposal("traps", {"type": "place_traps", "entrance_id": 1}, "", 5)
    stamp_entrance_spots({"date": {"tick": 1}}, [p6])
    assert "entrance_spot" not in p6.action and '"entrance_id": 1' in refusal_key(p6)


@test("B3 a refusal booked before a rescan still holds after it (the gate under another id)")
def _():
    from planner_core import Proposal, Memory, note_refusal, _refused_wait
    from planner_entrance_spots import stamp_entrance_spots
    mem = Memory()
    now = 10 * DAY
    p = Proposal("traps", {"type": "place_traps", "entrance_id": 1, "kind": "cage", "count": 4}, "", 5)
    stamp_entrance_spots(state([A, B]), [p])
    note_refusal(mem, p, {"ok": False, "error": "no room for traps"}, now, "0.105.148")
    note_refusal(mem, p, {"ok": False, "error": "no room for traps"}, now, "0.105.148")
    # the rescan: A is 2, B is 1
    q = Proposal("traps", {"type": "place_traps", "entrance_id": 2, "kind": "cage", "count": 4}, "", 5)
    stamp_entrance_spots(state([dict(B, id=1), dict(A, id=2)]), [q])
    assert _refused_wait(mem, q, now + DAY // 2, "0.105.148") is not None
    # ...and not B, which took A's old id
    r = Proposal("traps", {"type": "place_traps", "entrance_id": 1, "kind": "cage", "count": 4}, "", 5)
    stamp_entrance_spots(state([dict(B, id=1), dict(A, id=2)]), [r])
    assert _refused_wait(mem, r, now + DAY // 2, "0.105.148") is None


@test("B3 the outcome is booked under the spot the action carried, not the entrance its id names after a rescan")
def _():
    from planner_core import Memory, _record_any_outcome
    mem = Memory()
    now = 10 * DAY
    a = {"type": "place_traps", "entrance_id": 1, "kind": "cage", "count": 4, "entrance_spot": "5,2,0"}
    after = state([dict(B, id=1), dict(A, id=2)])            # id 1 is B now
    _record_any_outcome(a, {"ok": False, "error": "no room"}, after, mem, now)
    assert "traps:5,2,0" in mem.gate_failures and "traps:5,9,0" not in mem.gate_failures, mem.gate_failures
    # without a spot carried (an older action): the id's entrance, as before
    _record_any_outcome({"type": "place_traps", "entrance_id": 2}, {"ok": False, "error": "x"}, after, mem, now)
    assert mem.gate_failure_ticks.get("traps:5,2,0") == now


@test("B3 gate_jobs' book is by the entrance's spot: a renumbered entrance counts on")
def _():
    from planner_core import Memory
    from planner_gate_jobs import gate_jobs_paced
    mem = Memory()
    e1 = dict(A, pending_ids=[11, 12])
    gate_jobs_paced(state([e1]), e1, mem)
    e2 = dict(A, id=3, pending_ids=[11, 12])
    gate_jobs_paced(state([e2], tick=20 * DAY), e2, mem)
    book = mem.repeat_book["gate_jobs"]
    assert list(book) == ["5,2,0"], book
    assert book["5,2,0"]["n"] == 2, book


def abs_now(st):
    from planner_core import abs_tick
    return abs_tick(st)


@test("B3 select() stamps the spot on the actions it takes up, and the refusal booked under it holds them")
def _():
    from planner_core import Proposal, Memory, note_refusal
    from planner_select import select
    mem = Memory()
    st = state([A, B])
    p = Proposal("traps", {"type": "place_traps", "entrance_id": 1, "kind": "cage", "count": 4}, "", 5)
    allowed, held = select([p], st, mem)
    assert p.action.get("entrance_spot") == "5,2,0", p.action
    note_refusal(mem, p, {"ok": False, "error": "no room for traps"}, abs_now(st), st.get("bridge_version"))
    # rescanned: A is entrance 2 now
    st2 = state([dict(B, id=1), dict(A, id=2)], tick=10 * DAY + 10)
    q = Proposal("traps", {"type": "place_traps", "entrance_id": 2, "kind": "cage", "count": 4}, "", 5)
    allowed, held = select([q], st2, mem)
    assert q not in allowed and any("refused" in h for h in held), (allowed, held)
    r = Proposal("traps", {"type": "place_traps", "entrance_id": 1, "kind": "cage", "count": 4}, "", 5)
    allowed, held = select([r], st2, mem)          # B, under A's old id: not held by A's refusal
    assert r in allowed and r.action["entrance_spot"] == "5,9,0", (allowed, held)


# --- B6: the siege workshop's search ---------------------------------------------------------

SIEGE_GAME = r"""
local src = ...
local e = setmetatable({}, {__index = _G})
e.reqscript = function() return {} end
e.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
e.df = {global = {world = {buildings = {all = {}, other = {WORKSHOP_ANY = {}}}}}}
e.dfhack = {}
assert(load(src, 'ai-siege', 't', e))()
return e
"""

BIG = r"""local S = ...
  local function gkey(x, y, z) return (z * 4096 + y) * 4096 + x end
  local N, z = 200, 150
  local function inside_map()
    local inside = {}
    for y = 1, N do for x = 1, N do inside[gkey(x, y, z)] = true end end
    return inside
  end
  local wall = {shape = 'WALL', walk = false}
  local busy = {shape = 'FLOOR', walk = true, occupied = true}
  local T = function(x, y, zz)
    if zz ~= z or x < 0 or y < 0 or x > N + 1 or y > N + 1 then return nil end
    if x == 0 or y == 0 or x == N + 1 or y == N + 1 then return wall end
    return busy
  end
  local function ent(id, x) return {x = x or 1, y = 1, z = z, id = id, inside_list = {}} end
  return inside_map, T, ent
"""


def siege():
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    S = lua.execute(SIEGE_GAME, (LUA_DIR / "ai-siege.lua").read_text(encoding="utf-8"))
    inside_map, T, ent = lua.execute(BIG, S)
    ctx = lua.table_from({"taken": lua.table_from([]), "rooms": lua.table_from([]), "starts": lua.table_from([])})
    return lua, S, inside_map, T, ent, ctx


@test("B6 the search goes on across a new inside map and a new id (the weekly rescan): it reaches its end")
def _():
    need_lua()
    lua, S, inside_map, T, ent, ctx = siege()
    S.SHOP_SLICE_TILES, S.SHOP_SLICE_MS, S.SHOP_SCAN_MAX = 2000, 10000, 9000
    answers, inside = [], None
    for i in range(5):
        # every call: a rescan (a new inside table) and the entrance under another id, the same spot
        inside = inside_map()
        assert S.shop_spot_anywhere(ent(i + 1), inside, T, ctx) is None
        answers.append(S.SHOP_LAST)
    assert S.shop_spot_anywhere(ent(9), inside, T, ctx) is None
    answers.append(S.SHOP_LAST)
    # 2000 a call: 9000 looked at by the 5th call, whatever the map and the id; the 'none' kept
    assert answers == ["searching"] * 4 + ["none", "none"], answers


@test("B6 a 'none' on an older map, or another spot (the entrance moved), begins a new search")
def _():
    need_lua()
    lua, S, inside_map, T, ent, ctx = siege()
    S.SHOP_SLICE_TILES, S.SHOP_SLICE_MS, S.SHOP_SCAN_MAX = 2000, 10000, 3000
    inside = inside_map()
    assert S.shop_spot_anywhere(ent(1), inside, T, ctx) is None and S.SHOP_LAST == "searching"
    assert S.shop_spot_anywhere(ent(1), inside, T, ctx) is None and S.SHOP_LAST == "none"
    assert S.shop_spot_anywhere(ent(2), inside, T, ctx) is None and S.SHOP_LAST == "none"   # kept, same map
    assert S.shop_spot_anywhere(ent(2), inside_map(), T, ctx) is None and S.SHOP_LAST == "searching"
    # the entrance moved: a new search at its new spot (the old one dropped)
    S.SHOP_SCAN_MAX = 100000
    assert S.shop_spot_anywhere(ent(2), inside, T, ctx) is None and S.SHOP_LAST == "searching"
    assert S.shop_spot_anywhere(ent(2, 40), inside, T, ctx) is None and S.SHOP_LAST == "searching"
    src = (LUA_DIR / "ai-siege.lua").read_text(encoding="utf-8")
    body = src[src.index("function shop_spot_anywhere"):src.index("local function place_one")]
    assert "tostring(e.id)" not in body and "if st and st.inside ~= inside then st = nil" not in body


@test("B6 the brain asks again a day after `searching`, with no back-off, no streak and no ledger refusal; "
      "SEARCHING_TRIES in a row count as a refusal")
def _():
    from planner_core import Proposal, Memory, note_refusal, _refused_wait, brief_timeout, refusal_key
    from planner_entrance_spots import SEARCHING_TRIES, SEARCHING_WAIT_DAYS
    from planner_core_outcomes import _record_any_outcome
    from planner_attempts import outcome_of
    mem = Memory()
    now = 100 * DAY
    p = Proposal("siege_shop", {"type": "place_siege_shop", "entrance_id": 1, "entrance_spot": "5,2,0"}, "", 6)
    r = {"ok": False, "rejected": True, "searching": True,
         "error": "still looking for a free 5x5 room for a siege workshop (the search goes on next time)"}
    assert outcome_of(r) is None
    for i in range(SEARCHING_TRIES - 1):
        t = now + i * 2 * DAY
        assert brief_timeout(mem, p, r) is True
        note_refusal(mem, p, r, t, "0.105.148")
        rec = mem.refusals[refusal_key(p)]
        assert rec["n"] == 0 and rec["until"] == t + SEARCHING_WAIT_DAYS * DAY, rec
        assert _refused_wait(mem, p, t + DAY + 1, "0.105.148") is None      # asked again after a day
    assert brief_timeout(mem, p, r) is False
    note_refusal(mem, p, r, now + 100 * DAY, "0.105.148")
    assert mem.refusals[refusal_key(p)]["n"] == 1                           # now a refusal
    # the rule's own cooldown: again in a day
    mem2 = Memory()
    _record_any_outcome(p.action, r, state([A]), mem2, now, brief=True)
    from planner_core import PLANNER_CONFIG
    cd = PLANNER_CONFIG.get("siege_shop_cooldown_ticks", PLANNER_CONFIG["rule_cooldown_ticks"])
    assert mem2.last_fired.get("siege_shop") == now - max(0, cd - DAY), mem2.last_fired


finish()
