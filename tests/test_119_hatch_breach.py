"""(0.119) The owner, 28 Dec 19:33: a LOCKED hatch on a cavern well's shaft counts as shut for the cavern way's last tile.
No rule ever locked one, so the breach asks for it (lua/ai-breach-lids.lua, brain/planner_breach_lids.py).

    python tests/test_119_hatch_breach.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402

import planner_cavern_ways as W  # noqa: E402
import planner_wells  # noqa: E402
import test_106_caverns as C6  # noqa: E402
import test_110_water_reach as WR  # noqa: E402
import test_i16_shaft_memory as SM  # noqa: E402
from planner import Memory  # noqa: E402

T, ll, DAY = C6.T, C6.ll, 1200
SRC = lambda n: (ROOT / "lua" / f"{n}.lua").read_text(encoding="utf-8")  # noqa: E731

# the wells' real hatches: a lever that moves them, a lock, somebody below
HATCHES = r"""
local W, srcs, with = ...
W.hatch, W.pulls, W.locks, W.stuck = {}, 0, 0, false
W.B.shaft_gate_state = function(p)
    local h = W.hatch[p.id]
    if not h then return {state = 'no_hatch'} end
    if not h.built then return {state = 'building', hatch = h} end
    return {state = h.state or (h.closed and 'closed' or 'open'), hatch = h, lever = {id = p.id}}
end
W.B.pull = function(id) if W.dead then return false end local h = W.hatch[id]; if not W.stuck then h.closed = not h.closed end W.pulls = W.pulls + 1 return true end
W.B.cancel_lever_pulls = function(id) W.hatch[id].state = nil return 1 end
W.stub['ai-util'].lock_door = function(b, on, why) if W.refuse then return false, false end b.forbidden = on; W.locks = W.locks + 1 return true, true end
W.WS.BUILDER = W.B
W.B.shaft_watch_start = function() W.watches = (W.watches or 0) + 1 end
W.B.save_projects = function() W.saves = (W.saves or 0) + 1 end
W.way = {state = 'breach'}
W.stub['ai-cavern-way'].CAVERN_WAY_LOCALS = {sealed = function() if W.seal == 'unread' then error('x') end return W.seal == true end,
    load = function() return W.d or {} end, open_on = function() return W.open_on ~= false end, set_pieces = 1,
    O = function() return {breaching = function(d) if W.C.other_way(d, false) then W.called = (W.called or 0) + 1 if not W.miner then W.way.state = 'breach' end end end} end}
W.stub['ai-cavern-way'].status = function() return W.way end
W.stub['ai-cavern-plug'] = {unmark = function() W.unmarked = (W.unmarked or 0) + 1 if not W.miner then W.way.state = 'breach' end end}
W.new = function(id, closed, locked)
    local h = {built = true, closed = closed, forbidden = locked}
    h.b = h
    W.hatch[id] = h
    return h
end
"""


def world(wells=(26,), closed=False, locked=False, lids=True):
    """E's fort, its well 26 with no rescue stair; more wells beside it, all into the way's cavern."""
    need_lua()
    L, w = C6.e_world()
    srcs = L.eval("function(C) return getmetatable(C).__index.reqscript end")(w.C)
    L.globals().REAL = {n: SRC(n) for n in ("ai-breach-lids", "ai-way-guard")}
    L.execute("""local req, stub = ...
        for _, n in ipairs({'ai-way-guard', 'ai-breach-lids'}) do
            local e = setmetatable({}, {__index = getmetatable(stub.C).__index})
            local ok, s = pcall(function() return REAL[n] end)
            stub.stub[n] = e
            if s then assert(load(s, n, 't', e))() end
        end""", srcs, w)
    L.execute(HATCHES, w)
    p = w.list[1]
    p.rescue, p.shaft_gate = None, T(L, {})
    for z in range(137, 143):
        w.tiles[w.k(134, 131, z)] = None
        w.groups[w.k(134, 131, z)] = None
    rows = [p]
    for n, pid in enumerate(wells[1:]):
        x = 60 + 20 * n
        for z in range(137, 167):
            w.set(x, 60, z, "EMPTY", z < 143)
        rows.append(T(L, {"id": pid, "kind": "well", "phase": "done", "z": 166, "anchor": {"x": x, "y": 60}, "open_shaft": True,
                          "shaft": list(range(165, 142, -1)), "shaft_stairs": [{"x": x - 1, "y": 60, "z": 166}], "shaft_gate": {}}))
    w.list = L.table_from(rows)
    for pid in wells:
        w.new(pid, closed, locked)
    w.C.set_switches(T(L, {"lids": lids}), False)
    w.d = C6.way_rec(L, w)
    w.st = T(L, {"state": "breach", "breached": False, "bridge": {"built": True, "id": 30}, "bridge_linked": True, "bridge_up": True})
    if closed and locked:
        w.site["ai-overseer/breach-lids"] = T(L, {"wells": {str(i): 2 for i in wells}, "since": w.now})
    return L, w


def ask(L, w, lock=None, dry=False):
    if lock is True:
        lock = [26, 40]
    L.execute("function SP(st, close) st.bridge_up = close; return {ok = true} end")
    return w.C.breach_gate(w.d, w.st, L.globals().SP, dry, T(L, lock) if lock else None)


def report(L, w):
    out = T(L, {})
    BL(w).beat(False)                      # (the wells' watch, every 100 ticks)
    w.C.report(out, w.d, w.st)
    return out.ways


BL = lambda w: w.stub["ai-breach-lids"]  # noqa: E731
BEAST = {"name": "Shoreperplex", "cavern": True}


@test("a hatch built, shut and LOCKED: the last tile may be dug; shut by its lever alone, or open under its watcher: it waits as before")
def _():
    L, w = world(closed=True, locked=True)
    assert ask(L, w) is None and w.C.verdict(w.d).locked == 1 and w.C.other_way(w.d, False) is None
    for closed, locked in ((True, False), (False, False), (False, True)):
        L, w = world(closed=closed, locked=locked)
        r = ask(L, w)
        assert r.ok is False and "a shaft at x135" in r.error and w.pulls == 0 and w.locks == 0, (closed, locked, dict(r))


@test("never with a great beast known below, or the beasts unread; nor a hatch missing, being built, or on no lever")
def _():
    L, w = world(closed=True, locked=True)
    w.beasts = T(L, [BEAST])
    assert ask(L, w).ok is False and w.C.other_way(w.d, False) is not None
    w.beasts = T(L, [dict(BEAST, caged=True)])
    assert ask(L, w) is None
    w.stub["ai-lure"].great_beasts = None
    assert ask(L, w).ok is False
    for change in ("W.hatch[26] = nil", "W.hatch[26].built = false", "W.hatch[26].state = 'unlinked'", "W.hatch[26].state = 'pulling'",
                   "W.B.shaft_gate_state = function() error('unread') end"):
        L, w = world(closed=True, locked=True)
        L.execute("local W = ... " + change, w)
        r = ask(L, w, True)
        assert r.ok is False and w.pulls == 0 and w.locks == 0, (change, dict(r))


@test("two wells on one cavern: both or neither; one into another cavern is not touched")
def _():
    L, w = world((26, 40), closed=True, locked=True)
    assert ask(L, w) is None and w.C.verdict(w.d).locked == 2
    w.hatch[40].forbidden = False
    assert "a shaft at x60" in ask(L, w).error
    L, w = world((26, 40))
    w.stub["ai-well-safety"] = L.eval("function(W) return setmetatable({gate_block = function(pid) if W.under == pid then return 'Urist' end end}, {__index = W.WS}) end")(w)
    w.under = 40
    r = ask(L, w, True)
    assert "Urist" in r.error and r.waiting and w.pulls == 0, "none before all can be"
    w.under = None
    assert ask(L, w, True, True).dry_run is True and w.pulls == 0
    r = ask(L, w, True)
    assert r.ok and r.stage == "lock_hatches" and ll(r.wells) == [26, 40] and w.pulls == 2, dict(r)
    BL(w).beat(False)
    assert w.hatch[26].forbidden and w.hatch[40].forbidden and ask(L, w) is None
    L, w = world((26, 40))
    w.list[2].z = 100
    w.list[2].shaft = T(L, list(range(99, 77, -1)))                     # well 40 comes out at z78, under the way's cavern
    assert ll(ask(L, w, True).wells) == [26] and w.hatch[40].closed is False


@test("the breach asks for the lock and holds it: shut, locked, the tile dug, let go once the drawbridge is up, opened by nobody else meanwhile")
def _():
    L, w = world()
    v = report(L, w) if ask(L, w) else None
    assert v.closed is False and v.lock.can is True and ll(v.lock.ids) == [26], dict(v)
    assert ask(L, w).ok is False and w.pulls == 0                       # (the brain has not said that the fort can spare it)
    assert ask(L, w, True).stage == "lock_hatches"
    h = w.hatch[26]
    assert h.closed and BL(w).holds(26) and not BL(w).holds(27)
    v = report(L, w)
    assert h.forbidden is True and v.closed is True and v.locked == 1 and v.lock is None, dict(v)
    for state in ("breach", "breaching"):
        w.st.state = state
        for _i in range(5):
            w.now += DAY
            assert report(L, w).closed is True, "no coming and going"
    assert w.pulls == 1 and w.locks == 1
    w.st.state, w.st.breached, w.st.bridge_up = "door_building", True, False
    report(L, w)
    assert h.forbidden is True                                          # its door is being hung: still held
    w.st.bridge_up, w.st.bridge_risen = True, False
    report(L, w)
    assert h.forbidden is True                                          # on its way up yet
    w.st.bridge_risen = True
    report(L, w)
    assert h.forbidden is False and not BL(w).holds(26) and h.closed is True    # (the wells' watch opens it: below)


@test("the hold ends after its days and when the way is given up; then it rests a season's third before another")
def _():
    def held():
        L, w = world()
        ask(L, w, True)
        report(L, w)
        assert w.hatch[26].forbidden is True
        return L, w
    L, w = held()
    w.now += 14 * DAY - 1
    BL(w).beat(True)
    assert w.hatch[26].forbidden is True
    w.now += 1
    BL(w).beat(True)                                                     # (halted too)
    assert w.hatch[26].forbidden is False and w.C.other_way(w.d, False) is not None
    v = report(L, w)
    assert v.lock.can is False and "again in 28 day(s)" in v.words, v.words
    assert ask(L, w, True).ok is False and w.pulls == 1
    w.now += 28 * DAY
    ask(L, w)
    assert report(L, w).lock.can is True
    L, w = held()
    w.st.state = "dig"
    report(L, w)
    assert w.hatch[26].forbidden is False


@test("undone by somebody: set again, some times, then let go for good; an unlock refused is tried until it is done; halted: nothing shut or locked")
def _():
    L, w = world()
    ask(L, w, True)
    BL(w).beat(True)
    assert w.locks == 0
    for _i in range(12):
        BL(w).beat(False)
        w.hatch[26].forbidden = False
    assert w.locks <= 7 and w.saves and not BL(w).holds(26) and "something else" in report(L, w).words
    L, w = world()
    ask(L, w, True)
    BL(w).beat(False)
    w.refuse = True
    assert BL(w).let_go("x") and w.hatch[26].forbidden is True and BL(w).holds(26) is True
    w.refuse = False
    BL(w).beat(True)
    assert w.hatch[26].forbidden is False and BL(w).holds(26) is False
    L, w = world(closed=True)
    w.hatch[26].state = "pulling"                                        # a dwarf goes to open it while it is held
    w.site["ai-overseer/breach-lids"] = T(L, {"wells": {"26": 0}, "since": w.now})
    BL(w).beat(False)
    assert w.hatch[26].forbidden is True and w.hatch[26].state is None and w.pulls == 0


@test("a great beast or a seal opens no held hatch: it stays shut and locked; the hold's days over meanwhile, it is left shut for the brain's rule")
def _():
    for how in ("beast", "seal", "unread"):
        L, w = world()
        ask(L, w, True)
        report(L, w)
        h, sg = w.hatch[26], w.list[1].shaft_gate
        w.beasts = T(L, [BEAST] if how == "beast" else [])
        w.seal = {"beast": False, "seal": True, "unread": "unread"}[how]
        for _i in range(5):
            w.now += DAY
            assert report(L, w).closed is False, "and the last tile is not dug"
            assert h.forbidden is True and h.closed is True and BL(w).holds(26) and sg.brain_shut is None, how
        w.now += 14 * DAY
        BL(w).beat(False)
        assert h.forbidden is False and h.closed is True and sg.brain_shut is True and sg.auto_shut is None, how
    L, w = world()
    w.beasts = T(L, [BEAST])
    r = ask(L, w, True)
    assert r.ways.lock.can is False and w.pulls == 0
    L, w = world()
    ask(L, w, True)
    BL(w).let_go("done")
    assert w.list[1].shaft_gate.brain_shut is None


@test("a miner at the last tile is called off before the locks come off; one who digs on keeps them, but for thirst")
def _():
    for open_on in (True, False):
        L, w = world()
        ask(L, w, True)
        report(L, w)
        w.way.state, w.open_on = "breaching", open_on
        w.miner = True
        w.now += 14 * DAY
        BL(w).beat(False)
        assert w.hatch[26].forbidden is True and w.unmarked == 1 and (w.called == 1) is open_on
        assert BL(w).holds(26) and w.C.other_way(w.d, False) is not None
        w.miner = None
        BL(w).beat(False)
        assert w.hatch[26].forbidden is False and w.way.state == "breach" and not BL(w).holds(26)
    L, w = world()
    ask(L, w, True)
    report(L, w)
    w.way.state, w.miner = "breaching", True
    BL(w).let_go("a")
    assert w.hatch[26].forbidden is True
    BL(w).let_go("short of water", True)
    assert w.hatch[26].forbidden is False


@test("a hatch locked by somebody else is taken into the hold first, and keeps its lock after; only wells the brain named are locked")
def _():
    L, w = world(closed=True, locked=True)
    w.site["ai-overseer/breach-lids"] = None
    assert ask(L, w).ok is False                                  # (nobody keeps it shut: the wells' watch would open it)
    assert ask(L, w, True).ok and ask(L, w) is None and w.locks == 0 and w.pulls == 0
    BL(w).let_go("done")
    assert w.hatch[26].forbidden is True and not BL(w).holds(26)
    L, w = world((26, 40))
    r = ask(L, w, [26])
    assert r.ok is False and "well 40" in r.error and w.pulls == 0


@test("switched off: nothing is locked or offered, and a hold under way is let go; the key is on, declared and sent")
def _():
    from features.f_caverns import FEATURE
    assert FEATURE["config"]["caverns_breach_lids_on"] is True and W.LUA_SWITCHES["breachlids"] == "caverns_breach_lids_on"
    assert "'breachlids'" in SRC("ai-feat-caverns")
    L, w = world()
    ask(L, w, True)
    report(L, w)
    w.C.set_switches(T(L, {"breachlids": False}), False)
    v = report(L, w)
    assert w.hatch[26].forbidden is False and v.closed is False and v.lock is None
    assert ask(L, w, True).ok is False and w.pulls == 1


@test("a lever that does not answer is not somebody undoing it: said so, after a day of tries; a slow one uses none up")
def _():
    L, w = world()
    w.dead = True
    ask(L, w, True)
    for _i in range(8):
        BL(w).beat(False)
    assert BL(w).holds(26) and w.pulls == 0
    w.dead = None
    BL(w).beat(False)
    BL(w).beat(False)
    assert w.hatch[26].forbidden is True and report(L, w).closed is True
    L, w = world()
    w.dead = True
    ask(L, w, True)
    for _i in range(12):
        BL(w).beat(False)
    assert not BL(w).holds(26) and "does not work" in report(L, w).words


@test("the bridge's word: an ordinary shortage waits for the miner to be off, a dying dwarf does not")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    L = LuaRuntime(unpack_returned_tuples=True)
    src = SRC("ai-bridge-actions")
    a = src.index("function act_well_shaft(a)")
    e = L.execute("local src = ... local e = setmetatable({GOT = {}}, {__index = _G}) e.reqscript = function(n) "
                  "return {let_go = function(w, now) e.GOT[#e.GOT + 1] = now end, well_shaft_step = function() return {ok = true} end} end "
                  "assert(load(src, 'a', 't', e))() return e", src[a:src.index("\nend\n", a) + 5])
    for v, dry in ((True, False), ("now", False), ("now", True), (None, False)):
        e.act_well_shaft(L.table_from({"let_go": v, "dry_run": dry}))
    assert ll(e.GOT) == [False, True]


@test("a danger seen under a held hatch keeps it shut its while after: the shut has its time")
def _():
    L, w = world()
    ask(L, w, True)
    assert w.list[1].shaft_gate.shut_at == w.now and w.watches == 1


@test("no well is locked while anything else is open: a stair, a survey not whole")
def _():
    L, w = world()
    w.set(10, 180, 130, "STAIR_UP")
    w.groups["10,180,130"] = 9
    w.set(11, 180, 130, "FLOOR", True)
    r = ask(L, w, True)
    assert r.ok is False and r.ways.lock is None and w.pulls == 0, dict(r)


@test("everything but the breach reads the hatch as before: the one answer on lids, a rescue stair's locked hatch; caverns_lids_on off: as before")
def _():
    need_lua()
    L, w = world(closed=True, locked=True)
    at = T(L, {"x": 135, "y": 131, "z": 143})
    lids = L.eval("function(C) return getmetatable(C).__index.reqscript('ai-cavern-lids') end")(w.C)
    assert lids.careful() is True and lids.holds(at, w.B.tile_info, True) is False
    L, w = C6.e_world()
    w.env_t = T(L, {"material": "CONSTRUCTION"})
    w.C.set_switches(T(L, {"lids": True}), False)
    C6.wall_all(w)
    row = ll(w.F.report())[0]
    assert row.closed is False and w.F.capped(134, 131, 140) is False and w.bld["134,131,143"].locked is True
    for closed in (True, False):
        L, w = world(closed=closed, lids=False)
        assert ask(L, w) is None and w.C.verdict(w.d).shafts == 1
    for f in (ROOT / "lua").glob("*.lua"):
        if "ai-breach-lids" in f.read_text(encoding="utf-8"):
            assert f.name in ("ai-breach-lids.lua", "ai-bridge.lua", "ai-bridge-actions.lua", "ai-cavern-ways.lua", "ai-builder-wells-shaft.lua",
                              "ai-builder-wells-watch.lua", "ai-feat-caverns.lua"), f.name


@test("the wells' watch: a held hatch is not opened, and is locked by its beat; let go, it is opened at the next one")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    L = LuaRuntime(unpack_returned_tuples=True)
    src = WR.GAME.replace("error('no ' .. n)", "if n == 'ai-breach-lids' then return env.BL end error('no ' .. n)")
    e = L.execute(src, SRC("ai-builder-wells-watch"), SRC("ai-shaft-reach"))
    e.BL = L.execute("""local src, env = ... local m = setmetatable({}, {__index = env}) assert(load(src, 'bl', 't', m))()
        local bk = {}
        m.GAME.now = function() return env.NOW end
        m.GAME.book = function() return bk end
        m.GAME.save = function(d) bk = d end
        m.GAME.gate = function() local h = env.HATCH h.b = h return {state = h.closed and 'closed' or 'open', hatch = h, lever = {id = 9}} end
        m.GAME.pull = env.pull
        m.GAME.lock = function(b, on) b.forbidden = on end
        m.GAME.below = function() end
        m.GAME.on = function() return true end
        m.GAME.beast = function() return env.BEAST end
        m.GAME.watch = function() end
        m.GAME.call_off_dig = function() return true end
        m.GAME.mark = function(ids, fn) fn(env.DATA.list[1].shaft_gate, {}) end
        return m""", SRC("ai-breach-lids"), e)
    e.shaft_watch_start()
    assert e.BL.begin(T(L, [3]), False).ok and e.HATCH.closed is True
    for _i in range(30):
        e.NOW += 100
        e.CB()
        assert e.HATCH.closed is True and e.HATCH.forbidden is True and e.PULLS == 1, _i
    e.BL.let_go("done")
    assert e.HATCH.forbidden is False
    for _i in range(3):
        e.NOW += 100
        e.CB()
    assert e.HATCH.closed is False and e.PULLS == 2
    e.BL.begin(T(L, [3]), False)
    for _i in range(20):
        e.NOW += 100
        e.CB()
    e.put(e.unit(120, 100, 39, 400, True, False, True))         # a danger comes under the held hatch and goes again
    e.CB()
    e.put(None)
    e.BL.let_go("done")
    for n in range(1, 8):
        e.NOW += 100
        e.CB()
        assert e.HATCH.closed is (n < 6), n                     # (half a day clear, as after any danger)
    e.BL.begin(T(L, [3]), False)
    e.NOW += 100
    e.CB()
    e.BEAST = "Shoreperplex"                                    # far off, or unseen: no danger by the watch's own ranges
    e.BL.let_go("its days are over")
    for _i in range(40):
        e.NOW += 100
        e.CB()
        assert e.HATCH.closed is True and e.PULLS == 5, "opened into a cavern with a great beast"


STEP = r"""
local src = ...
local e = setmetatable({}, {__index = _G})
e.HELD, e.PULLS, e.H = true, 0, {id = 7, built = true, closed = true, forbidden = true}
e.WELLS_PART_LOCALS, e.PART_VERSIONS = {}, {}
e.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
e.df = {building_type = {Hatch = 1}, job_type = {}, global = {cur_year = 1, cur_year_tick = 1}}
e.dfhack = {buildings = {findAtTile = function() return {id = 7, getType = function() return 1 end, door_flags = e.H,
    getBuildStage = function() return 1 end, getMaxBuildStage = function() return 1 end} end}}
e.reqscript = function(n) if n == 'ai-breach-lids' then return {holds = function() return e.HELD end} end error(n) end
e.anchor_of = function() return {x = 1, y = 1} end
e.load_projects = function() return {list = {{id = 3, kind = 'well', phase = 'done', z = 9, shaft = {5}, shaft_stairs = {{x = 2, y = 1, z = 9}},
    shaft_gate = {lever = {x = 3, y = 3, z = 9}, lever_id = 9, hatch_id = 7}}}} end
e.save_projects = function() end
assert(load(src, 'step', 't', e))()
e.shaft_threats = function() return {} end
e.shaft_hold = function() return 0 end
e.shaft_watch_start = function() return false end
e.well_safety_call = function() return nil end
e.pull = function() e.H.closed = not e.H.closed; e.PULLS = e.PULLS + 1 return true end
e.shaft_gate_state = function() return {state = e.H.closed and 'closed' or 'open', hatch = e.H, lever = {id = 9}} end
return e
"""


@test("the brain's well_shaft step opens no held hatch, and opens it once it is let go")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    e = LuaRuntime(unpack_returned_tuples=True).execute(STEP, SRC("ai-builder-wells-shaft"))
    r = e.well_shaft_step(False, False)
    assert r.ok is False and "last tile" in r.error and e.PULLS == 0, dict(r)
    e.HELD = False
    assert e.well_shaft_step(False, False).ok is True and e.PULLS == 1 and e.H.closed is False


# --- the brain ----------------------------------------------------------------------------------------------

def ways(**k):
    return dict({"complete": True, "closed": False, "n_open": 1, "words": "1 way(s) ... a shaft at x135",
                 "lock": {"can": True, "ids": [63]}}, **k)


def wet(*xs, **k):
    return {"frost": {"wells": [dict({"id": x, "x": x, "y": 100, "z": 156, "water": "water", "depth": 7}, **k) for x in xs]}}


def fort(w=None, gates=(SM.gate(63, 100, gate="open"),), wells=1, **k):
    s = C6.G1.state(dict(C6.BREACH, ways=w or ways(), doors_free=2))
    s.update({x: y for x, y in SM.state(*gates, wells=wells).items() if x in ("projects", "society", "stocks", "map")})
    s["buildings"] = dict(s.get("buildings") or {}, other={"Well": wells}, zones={})
    s["dwarves"] = dict(s.get("dwarves") or {}, total=40, needs_medical_care=0)
    for a, b in k.items():
        s[a] = dict(s.get(a) or {}, **b)
    return s


def asked(s):
    p, n = C6.run(s)
    return [x.action for x in p if x.action.get("step") == "build"], n


@test("the brain asks for the lock with drink enough and nobody hurt, or with other water; not else, and says why")
def _():
    a, _n = asked(fort())
    assert len(a) == 1 and a[0]["lock_wells"] == [63] and a[0]["next"] == "lock_wells 30", a
    for s in (fort(dwarves={"needs_medical_care": 2}), fort(stocks={"drink": 100}), fort(stocks={"drink": None}), fort(society={"parched": 1})):
        a, n = asked(s)
        assert not a and any("not locked for it now" in x for x in n), n
    hurt = {"dwarves": {"needs_medical_care": 2}, "stocks": {"drink": 0}}
    assert asked(fort(wells=2, env_hazards=wet(100, 300), **hurt))[0], "an ordinary well gives water"
    for read in ({}, wet(100), wet(300, water="ice"), wet(300, depth=2)):
        assert not asked(fort(wells=2, env_hazards=read, **hurt))[0], "no water read under another well"
    both = (SM.gate(63, 100, gate="open"), SM.gate(70, 200, z=110, gate="open"))
    assert asked(fort(gates=both, wells=2, env_hazards=wet(100, 200), dwarves={"needs_medical_care": 2}))[0], "a well into the other cavern too"
    assert not asked(fort(gates=both, wells=2, dwarves={"needs_medical_care": 2}))[0]
    lost = (SM.gate(63, 100, gate="open"), SM.gate(70, 200, z=110, gate="open", shaft_hatch=None))
    assert not asked(fort(gates=lost, wells=2, env_hazards=wet(100, 200), dwarves={"needs_medical_care": 2}))[0], "its place not known"
    dying = {"list": [{"id": 5, "name": "Urist", "timer": 61000, "level": "dehydrated", "reason": "injured"}]}
    assert not asked(fort(wells=2, thirst=dying))[0]


@test("no door in store: the report itself says so, and the brain has one made before it asks for any well to be locked")
def _():
    s = fort(cavern_way={"doors_free": 0}, buildings={"workshops": {"Masons": 1}})
    p, _n = C6.run(s)
    assert not any(x.action.get("lock_wells") for x in p), [x.action for x in p]
    assert [x.action["recipe"] for x in p if x.action["type"] == "work_order"] == ["stone_door"], [x.action for x in p]
    assert asked(fort(cavern_way={"doors_free": 1}))[0][0]["lock_wells"] == [63]


@test("the brain with the switch off, or with the check of the other ways off: no well is asked for")
def _():
    off = dict(C6.CFG, caverns_breach_lids_on=False)
    assert not [x for x in C6.run(fort(), off)[0] if x.action.get("step") == "build"]
    props = C6.run(fort(), dict(C6.CFG, caverns_breach_check=False))[0]
    assert not any(x.action.get("lock_wells") for x in props)


@test("no lock offered: as before; every way shut: the plain step; a survey only old goes on to the bridge's own")
def _():
    for lock in (None, {"can": False, "why": "it was locked"}, {}):
        assert not asked(fort(ways(lock=lock)))[0], lock
    a, _n = asked(fort(dict(C6.SHUT, locked=1)))
    assert len(a) == 1 and "lock_wells" not in a[0], a
    assert asked(fort(ways(complete=False, stale=True)))[0][0]["lock_wells"] == [63]
    assert W.breach_waits({}, C6.OFF, {}) == ""


def lid_rule(s):
    p, n = [], []
    planner_wells._well_lid_rule(s, p, n)
    return [x.action for x in p if x.rule == "well_shaft"]


@test("the shaft rule leaves a held hatch alone, and lets it go the moment the fort is short of water or somebody is dying of thirst")
def _():
    held = SM.gate(63, 100, breach_lock=True)
    assert lid_rule(fort(gates=(SM.gate(63, 100),))) == [{"type": "well_shaft", "close": False}]
    assert lid_rule(fort(gates=(held,))) == []
    go = [{"type": "well_shaft", "close": False, "let_go": True}]
    assert lid_rule(fort(gates=(held,), dwarves={"needs_medical_care": 1})) == go
    assert lid_rule(fort(gates=(held,), stocks={"drink": 20})) == go
    assert lid_rule(fort(gates=(held,), wells=2, dwarves={"needs_medical_care": 1})) == []
    both = dict(gates=(held, SM.gate(70, 200, z=110, gate="open")), wells=2, dwarves={"needs_medical_care": 1})
    assert lid_rule(fort(env_hazards=wet(100, 200), **both)) == [] and lid_rule(fort(**both)) == go
    dying = {"list": [{"id": 5, "name": "Urist", "timer": 61000, "level": "dehydrated", "reason": "injured"}]}
    assert lid_rule(fort(gates=(held,), dwarves={"needs_medical_care": 1}, thirst=dying))[0]["let_go"] == "now"
    # another well shut for a great beast in its own layer stays shut when the held one is let go
    beast = SM.urnut(x=400, layer="Cavern2")
    s = fort(gates=(held, SM.gate(70, 200, z=110)), wells=2, dwarves={"needs_medical_care": 1})
    s["others_on_map"] = {"threats": [beast], "hidden_great": []}
    assert lid_rule(s) == [{"type": "well_shaft", "close": False, "keep_shut": [70], "let_go": True}], lid_rule(s)
    s["others_on_map"] = {"threats": [dict(beast, layer="Cavern1")], "hidden_great": []}
    s["projects"]["well_lids"] = [held]
    assert not any(a.get("let_go") for a in lid_rule(s)), "nor is the held one opened to a beast in its own"
    # a well not furnished yet, or over too little water, is no other water
    s = fort(gates=(held, SM.gate(70, 200, z=110, gate="open")), wells=1, dwarves={"needs_medical_care": 1})
    s["projects"]["open"] = [{"id": 70, "kind": "well", "phase": "furnish"}]
    assert lid_rule(s) == go
    s["projects"]["open"] = []
    s["env_hazards"] = {"frost": {"wells": [{"id": 1, "x": 200, "y": 100, "z": 156, "water": "water", "depth": 2}]}}
    from planner_breach_lids import _other_well
    assert _other_well(s, {63}) is False
    m = Memory()
    p, _n = SM.cycle(SM.state(held, threats=[SM.urnut()]), m)
    assert not any(x.action.get("let_go") for x in p)


@test("wired: the bridge knows the module, the action's word reaches the step, the files keep under the limit")
def _():
    assert "'ai-breach-lids'" in SRC("ai-bridge") and "lock_wells = type(a.lock_wells)" in SRC("ai-bridge-catalog")
    assert "let_go('the fort is short of water', a.let_go == 'now')" in SRC("ai-bridge-actions")
    assert "free_doors() >= 1 and a.lock_wells or nil" in SRC("ai-cavern-way-build")
    for n in ("ai-breach-lids", "ai-cavern-ways", "ai-cavern-way", "ai-builder-wells-watch", "ai-builder-wells-shaft", "ai-bridge-actions", "ai-bridge-catalog"):
        assert (ROOT / f"lua/{n}.lua").stat().st_size < 60_000, n


if __name__ == "__main__":
    finish()
