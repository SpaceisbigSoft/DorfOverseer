"""(0.119 night baitdrop) Why beast_bait and beast_drop were void on 28 Dec, twice each, and what lets them be judged.

  * the Cyclops caged on the bait room's own ground, no trap of it holding a full cage: the catch is the room's;
  * a gate that has waited for days to be opened, its bridge still up: `alone` takes it as shut, `strand` still does not;
  * the Drop's beast is set down in the line of the tunnel, nearer than 8 tiles if need be, and stands there till the Drop is armed.

What only a game can say: whether DF moves the full cage off its trap at once, and whether the beast then comes in.

    python tests/test_119_nbaitdrop_scenes.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402

import scenario_beast as SBE  # noqa: E402

need_lua()


def load(path):
    """Another test file's rig, its tests not run."""
    import harness
    g = {"__file__": str(ROOT / "tests" / path), "__name__": "rig"}
    real, harness.test = harness.test, lambda name, *_a, **_k: lambda fn: fn
    try:
        exec(compile((ROOT / "tests" / path).read_text(encoding="utf-8"), path, "exec"), g)
    finally:
        harness.test = real
    return g


AL = load("test_118d_bait_alone.py")
BA, PR = AL["BA"], AL["PR"]


def caged_room(at, cage=None):
    """The ready room and unit 7 in a cage: it stood on `at`, its cage lies on `cage` (else there)."""
    lua, W = BA["built"]()
    p = BA["back"](W.env.parts(W.store.site))
    here, there = at(p), (cage or at)(p)
    W.beast = lua.table_from(here)
    lua.execute("""local W, u, c = ...
        W.env.df = {global = {world = {units = {active = {{id = 7, pos = u, flags1 = {caged = true}}, {id = 8, pos = u, flags1 = {}}}}}}}
        W.env.dfhack = {units = {isDead = function() return false end, getPosition = function() return c.x, c.y, c.z end}}""",
                W, lua.table_from(here), lua.table_from(there))
    return lua, W


@test("bait: caged on a trap's tile with no full cage in any trap: caught in the room, once; its cage elsewhere since: still the bench's catch")
def _():
    ids = lambda s: [c["id"] for c in s["caught"] or []]    # noqa: E731
    trap, far = (lambda p: p["traps"][1]), (lambda p: {"x": 5, "y": 5, "z": 100})
    lua, W = caged_room(trap)
    for _ in range(2):
        b = BA["back"](W.env.bench(lua.table_from([7])))
        assert ids(b) == [7] and b["inside"] == [7] and b["caught"][0]["name"] == "Cyclops", b
    lua, W = caged_room(trap)
    assert ids(BA["sec"](W)) == [7], "the fort's own report"
    lua, W = caged_room(trap, far)
    assert not ids(BA["sec"](W)) and ids(BA["back"](W.env.bench(lua.table_from([7])))) == [7]
    for at in (far, lambda p: p["bait"]):                   # caged elsewhere, or where the room has no trap: not the room's
        lua, W = caged_room(at)
        assert not ids(BA["back"](W.env.bench(lua.table_from([7])))), at


def stuck_gate(lowering=False):
    """The night's gate: booked as being opened, its bridge up and still."""
    ask, w = AL["field"]()
    env = AL["with_prey"](ask, w)
    env["load"]("""local w, down = ...
        local f, old = w.bld.gate_flags, w.G.set_entrance
        f.raised, f.lowering = true, down
        w.G.GATES.opening = {[1] = true}
        w.asked = {}
        w.G.set_entrance = function(e, close, was)
            table.insert(w.asked, {id = e.id, close = close, was = was})
            w.G.GATES.opening[e.id] = nil
            return old(e, close, was)
        end""", "t", "t", env)(w, lowering)
    return ask, w


@test("alone: a gate that waits to be opened, its bridge up and still, is taken as shut: the beast is there at the first asking")
def _():
    ask, w = stuck_gate()
    r = ask(near="bait", alone=True)
    assert r["ok"] and len(r["units"]) == 1, r
    a = w.asked[1]
    assert (a.id, a.close, a.was) == (1, True, True) and w.bld.gate_flags.raised is True
    assert all(w.units[i].pos.x < 50 for i in range(1, 6))


@test("alone: a bridge on its way down is left to the fort: refused, nothing pulled, nobody moved")
def _():
    ask, w = stuck_gate(lowering=True)
    r = ask(near="bait", alone=True)
    assert r["rejected"] and "being opened by the fort" in r["error"], r
    assert len(w.asked) == 0 and w.units[5].pos.x == 88 and not any("spawn" in c for c in w.calls.values())


def cavern():
    """Stair at 50, tunnel 51..60 (door 60), a cavern whose ground is off the tunnel's line from x 66 on."""
    lua, W = PR["drawn"]()
    for x in range(40, 90):
        for y in range(70, 131):
            if x < 50 or x < 61 and y != 100 or x > 65 and abs(y - 100) < 6:
                W.t[f"{x},{y},100"] = "WALL"
    lua.execute(r"""local W, src = ...
        W.now, W.timers, W.site = 0, {}, {x = 50, y = 100, z = 100, dx = 1, dy = 0, length = 10}
        W.mods['ai-drop'] = {GAME = {load = function() return {site = W.site, armed = W.armed} end}, parts = function() return {bait = {x = 52, y = 100, z = 100}} end}
        W.mods['ai-util'].site_get = function() return {plan = {out = {x = 61, y = 100, z = 100}}} end
        W.env.dfhack.isMapLoaded = function() return true end
        W.env.dfhack.timeout = function(n, _, f) table.insert(W.timers, {at = W.now + n, f = f}) end
        W.env.dfhack.units.teleport = function(u, p) u.pos = {x = p.x, y = p.y, z = p.z} return true end
        W.env.dfhack.maps.getTileFlags = function() return {} end
        W.pass = function(n) for _ = 1, n do W.now = W.now + 1
            local l = W.timers; W.timers = {}
            for _, t in ipairs(l) do if t.at <= W.now then t.f() else table.insert(W.timers, t) end end end end
        local e = setmetatable({}, {__index = W.env})
        assert(load(src, 'ai-beast-invite', 't', e))()
        W.BI = e""", W, PR["src"]("ai-beast-invite"))
    return lua, W


@test("the Drop's beast: nothing 8-20 tiles off sees the animal: the farthest nearer tile that does; the answer tells whether it does")
def _():
    lua, W = cavern()
    stand = W.mods["ai-spawn"].standable
    plain = W.BI.spot(stand)
    p, _why, _out, sees = W.BI.spot(stand, None, None, "drop")
    see = W.mods["ai-scenario-prey"].in_sight("drop")
    assert see(p) is True and sees is True and (p.x, p.y) == (65, 100), (dict(p), sees)
    assert max(abs(plain[0].x - 61), abs(plain[0].y - 100)) == 8 and see(plain[0]) is False, dict(plain[0])
    W.t["55,100,100"] = "WALL"
    p, _why, _out, sees = W.BI.spot(stand, None, None, "drop")
    assert (p.x, p.y) == (plain[0].x, plain[0].y) and sees is False, (dict(p), dict(plain[0]), sees)


@test("the Drop's beast stands on its tile till the Drop is armed, then does as it likes; that it saw the animal then is kept")
def _():
    lua, W = cavern()
    P = W.mods["ai-scenario-prey"]
    home = PR["pos"](lua, 65, 100)
    lua.execute("local W = ...; W.units[7] = {pos = {x = 65, y = 100, z = 100}, flags1 = {}}", W)
    P.wait_armed(7, home)
    at = lambda: (W.units[7].pos.x, W.units[7].pos.y)       # noqa: E731
    for _ in range(20):
        W.units[7].pos.y = 103
        W["pass"](5)
        assert at() == (65, 100)
    assert P.saw(7) is None
    W.armed = lua.table()
    W["pass"](5)
    assert P.saw(7) is True and len(W.timers) == 0
    W.units[7].pos.y = 103
    W["pass"](50)
    assert at() == (65, 103)
    W.armed = None                                          # never armed: let go in the end
    P.wait_armed(7, home)
    W["pass"](P.WAIT_MAX + 50)
    assert len(W.timers) == 0 and P.saw(7) is None


@test("the judge: in sight as the Drop was armed and never come in: a fail, no void; never in sight at all: void as before")
def _():
    class T:
        staged, notes = [7], []

        def note(self, what, **kw):
            self.notes.append(what)
    for saw, out in ((True, "fail"), (None, "void")):
        got, tr = {}, T()
        for _ in range(3):
            SBE.note_near(got, tr, {"near": [{"id": 7, "d": 9, "p": 11, "way": True, "sees": False, "saw": saw}]})
        assert SBE.never_in(got, "never came in")[0] == out, (saw, got)
    assert T.notes.count("the beast had the prey in its sight as the trap was armed") == 1


if __name__ == "__main__":
    finish()
