"""(0.118d bait) The game of 27 Dec: living prey drew the titan, but both Cyclopes were dead in 150 ticks, by axe lords off duty.

They were set down 14 tiles from the animal and 4 and 1 tiles from a dwarf, beside a gate that stood open.
  * the bench: everybody of ours in and every gate shut before the beast is there; the place where the animal is the nearest to it;
    a beast killed all the same: by whom, and how near it had come;
  * the fort: no squad at a beast on its way to a ready trap, unless it threatens people; for three days at most; the armed Drop too.

What only a game can say: whether the traps then hold a Cyclops.

    python tests/test_118d_bait_alone.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

import planner_bait_leave as BL  # noqa: E402
import scenario_defs as SD  # noqa: E402
from planner_core import Memory, Proposal  # noqa: E402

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


BA, PR = load("test_109_beast_bait.py"), load("test_118i_prey_room.py")
DAY = 1200


def field(slow=False):
    ask, w = BA["bench_world"]("ready")
    w.slow = slow
    w.units[3].pos.x, w.units[5].pos.x = 60, 88             # a civilian and a soldier out there
    w.prey_src = PR["src"]("ai-scenario-prey")
    return ask, w


def with_prey(ask, w):
    """The bench's own ai-scenario-prey in this fake game."""
    env = ask.__closure__[[c for c in ask.__code__.co_freevars].index("env")].cell_contents
    lua = ask.__closure__[[c for c in ask.__code__.co_freevars].index("lua")].cell_contents
    lua.execute("""local env, src = ...
        local e = setmetatable({}, {__index = env})
        assert(load(src, 'ai-scenario-prey', 't', e))()
        local old = env.reqscript
        env.reqscript = function(n) if n == 'ai-scenario-prey' then return e end return old(n) end""", env, w.prey_src)
    return env


def ticks(w, n):
    for _ in range(n):
        w.now += 1
        due = [t for t in w.timers.values() if t.at <= w.now]
        rest = [t for t in w.timers.values() if t.at > w.now]
        for k in list(w.timers.keys()):
            w.timers[k] = None
        for i, t in enumerate(rest, 1):
            w.timers[i] = t
        for t in due:
            t.f()


@test("alone: everybody of ours is fetched in, the gates shut, and only then is the beast there")
def _():
    ask, w = field()
    with_prey(ask, w)
    r = ask(near="bait", alone=True)
    assert r["ok"] and len(r["units"]) == 1 and r["fetched_in"] == 2, r
    assert all(w.units[i].pos.x < 50 for i in range(1, 6)) and w.bld.gate_flags.raised is True
    calls = list(w.calls.values())
    assert calls.index("shut 1") < calls.index("spawn CYCLOPS"), calls
    ask, w = field()                                        # (as before without it: beast_gate wants the gate open)
    with_prey(ask, w)
    assert ask(near="bait")["ok"] and w.units[5].pos.x == 88 and "shut 1" not in list(w.calls.values())


@test("alone: a bridge still rising: refused for now, nobody moved, no beast; set down the tick it is up, told at the next asking, once")
def _():
    ask, w = field(slow=True)
    with_prey(ask, w)
    r = ask(near="bait", alone=True)
    assert r["rejected"] and "did not shut yet" in r["error"] and w.units[5].pos.x == 88, r
    assert not any("spawn" in c for c in w.calls.values())
    ticks(w, 40)
    assert not any("spawn" in c for c in w.calls.values())
    w.bld.gate_flags.raised = True
    ticks(w, 20)
    assert w.units[5].pos.x < 50 and sum("spawn" in c for c in w.calls.values()) == 1
    r = ask(near="bait", alone=True)
    assert r["ok"] and r["fetched_in"] == 2 and sum("spawn" in c for c in w.calls.values()) == 1, r


@test("alone: a gate that shuts nothing off, or one who can't be fetched in: no beast")
def _():
    ask, w = field()
    with_prey(ask, w)
    w.G.GATES.entrances[1].sealed = False
    r = ask(near="bait", alone=True)
    assert r["rejected"] and "can't be shut" in r["error"] and len(w.calls) == 0, r
    ask, w = field()
    with_prey(ask, w)
    w.no_teleport = True
    r = ask(near="bait", alone=True)
    assert r["ok"] is False and "fetched in" in r["error"] and not any("spawn" in c for c in w.calls.values()), r


@test("the place: not one with a dwarf or a tame animal nearer than the prey, if there is another; the farthest from the gates")
def _():
    lua, W = PR["drawn"]()
    pos = PR["pos"]
    lua.execute("""local W, own = ...
        W.mods['ai-bait'] = {GAME = {anchors = function() return {{x = 102, y = 84, z = 100}} end}}
        local env = W.env
        env.df.global = {world = {units = {active = own}}}
        env.dfhack.units.isAlive = function() return true end
        env.dfhack.units.isCitizen = function(u) return u.dwarf end
        env.dfhack.units.isTame = function(u) return not u.dwarf end
        env.dfhack.maps.getTileFlags = function() return {outside = true} end""", W,
                lua.table_from([lua.table_from({"dwarf": d, "flags1": lua.table(), "pos": pos(lua, x, y)})
                                for d, x, y in ((True, 98, 84), (False, 88, 100), (False, 100, 100))]))
    p = W.mods["ai-scenario-prey"].spot(lua.table_from({"prey_at": pos(lua, 100, 100)}), 1)
    at = lambda x, y: max(abs(p.x - x), abs(p.y - y))       # noqa: E731
    mine = at(100, 100)
    assert 9 <= mine <= 14 and at(98, 84) > mine and at(88, 100) > mine and at(102, 84) >= 15, dict(p)


@test("the scenes: alone, with the squads in, the Drop's squads too; one killed all the same: by whom and how near the animal it was")
def _():
    for n in ("beast_bait", "beast_prey"):
        assert SD.SCENARIOS[n]["stage"][1]["alone"] is True and SD.SCENARIOS[n]["tries_days"] >= 5
    assert "alone" not in SD.SCENARIOS["beast_gate"]["stage"][1]
    for n in ("beast_bait", "beast_prey", "beast_drop"):
        assert SD.SCENARIOS[n]["config"]["rules.attack_policy"] == "never", n
    got = PR["judged"]("beast_bait", lambda d: ({}, {"d": 10, "p": 14, "sees": True}, {"dead": d > 1, "ended_by": "soldier"} if d > 1 else {}))
    assert got[0] == "void" and "by soldier, 14 tiles from the animal" in got[1][0], got


# --- the fort's own rule -------------------------------------------------------------------------

def state(rows=(), squads=(), **more):
    return {"bait": {"state": "ready", "coming": [dict(r) for r in rows]},
            "military": {"squads": [dict(q) for q in squads]}, "others_on_map": {"threats": []}, **more}


def run(s, m, now=100 * DAY, kill=((1, [900]),), fn=BL.keep_off):
    ps = [Proposal("squad_attack", {"type": "squad_orders", "squad_id": i, "kill": list(k)}, "at it", 1) for i, k in kill]
    notes = []
    fn(s, SimpleNamespace(memory=m, cfg=dict(BL.CONFIG), now=now), ps, notes)
    return [p.action for p in ps], notes


def memory():
    m = Memory()
    m.ext = {}
    return m


ROW = {"id": 900, "name": "Cyclops", "d": 20, "p": 24, "dz": 0, "way": True, "sees": True, "folk": False}


@test("a beast on its way to the ready trap: no kill order on it, a squad of the AI's comes back; others are fought; not the player's squad")
def _():
    s = state([ROW], [{"id": 5, "ai_orders": 1, "orders": 1, "kill_ids": [900]}, {"id": 6, "ai_orders": 1, "orders": 1, "kill_ids": [900, 7]},
                      {"id": 8, "ai_orders": 0, "orders": 1, "kill_ids": [900]}])
    acts, notes = run(s, memory(), kill=((1, [900]), (2, [900, 7])))
    assert acts == [{"type": "squad_orders", "squad_id": 2, "kill": [7]}, {"type": "squad_orders", "squad_id": 5, "clear": True},
                    {"type": "squad_orders", "squad_id": 6, "kill": [7]}], acts
    assert "left to the bait room" in notes[0]


@test("it threatens people, can't walk in, is far off, or was not read: the soldiers go; 20 tiles to begin, 14 to end it, and a pause between")
def _():
    for bad in ({"folk": 10}, {"folk": 18}, {"folk": None}, {"way": False}, {"way": None}, {"d": 38, "sees": False}):
        assert len(run(state([{**ROW, **bad}]), memory())[0]) == 1, bad
    m, t = memory(), 100 * DAY
    left = lambda folk, at: not run(state([{**ROW, "folk": folk}]), m, now=at)[0]        # noqa: E731
    assert left(25, t) and left(16, t + 100) and not left(12, t + 200)
    assert not left(30, t + 300) and left(30, t + 200 + DAY // 4)
    s = state([ROW], others_on_map={"threats": [{"id": 900}]})
    m = memory()
    m.citizen_killers = {"900": {"tick": 0}}
    s["date"] = {"year": 0, "tick": 100}
    assert len(run(s, m, now=100)[0]) == 1, "it has killed one of ours"


@test("three days and it has not gone in: it is fought, and not left alone anew; the beast gone: the book is empty")
def _():
    m, t = memory(), 100 * DAY
    assert run(state([ROW]), m, now=t)[0] == [] and run(state([ROW]), m, now=t + 3 * DAY - 1)[0] == []
    for at in (3, 4, 5):
        assert len(run(state([ROW]), m, now=t + at * DAY)[0]) == 1, at
    run(state([]), m, now=t + 6 * DAY)
    assert "leave" not in m.ext["bait"]
    assert len(run(state([ROW], _errors={"bait": "x"}), memory())[0]) == 1


@test("the armed Drop's beast: no squad at it; not armed, it is fought")
def _():
    s = {"drop": {"state": "armed", "beast": {"id": 900, "name": "Alu"}}, "military": {"squads": []}}
    acts, notes = run(s, memory(), fn=BL.keep_off_drop)
    assert acts == [] and "the armed Drop" in notes[0]
    s["drop"]["state"] = "ready"
    assert len(run(s, memory(), fn=BL.keep_off_drop)[0]) == 1


@test("wired: with its switch on each is run before the muster gathers a squad and again last; switched off, neither is")
def _():
    import features
    import planner  # noqa: F401
    from planner_core import PLANNER_CONFIG
    features.load()
    assert not features.ERRORS, features.ERRORS
    for key, s in (("bait_on", state([ROW], [])), ("drop_on", {"drop": {"state": "armed", "beast": {"id": 900}}, "military": {"squads": []}})):
        s["date"] = {"year": 100, "tick": 5}
        for stage in ("late", "filter"):
            for on in (True, False):
                m = memory()
                cfg = {**PLANNER_CONFIG, "bait_on": False, "drop_on": False, key: on}
                ctx = features.context(s, m, cfg, {}, 50, {})
                ps, notes = [Proposal("squad_attack", {"type": "squad_orders", "squad_id": 1, "kill": [900]}, "at it", 1)], []
                fails = []

                def guard(fn, *a, fails=fails):
                    if "keep_off" in fn.__name__:
                        fails.append(fn.__name__)
                        fn(*a)
                features.run(stage, s, ctx, ps, notes, guard)
                assert (not ps) is on and bool(fails) is on, (key, stage, on, ps)


@test("lua: the report tells of the beasts near only while a trap is loaded and the animal lives; nobody it can walk to: false, not read: no field")
def _():
    lua, W = BA["built"]()
    lua.execute("""local W = ...
        W.env.reqscript = function(n)
            assert(n == 'ai-beast-stay', n)
            return {approach = function(ids, at, prey) return {{id = ids[1], d = 11, way = true, p = 14, sees = true}} end}
        end
        W.env.GAME.beasts = function() return {{id = 7, name = 'Cyclops', pos = {x = 1, y = 1, z = 1}}} end
        W.env.GAME.folk = function() if W.dark then error('x') end return W.folk end""", W)
    row = lambda: BA["sec"](W).get("coming")                # noqa: E731
    assert row() == [{"id": 7, "name": "Cyclops", "d": 11, "way": True, "p": 14, "sees": True, "folk": False}], row()
    W.folk = 9
    assert row()[0]["folk"] == 9
    W.dark = True
    assert "folk" not in row()[0]
    p = BA["back"](W.env.parts(W.store.site))["bait"]
    W.bld[f"{p['x']},{p['y']},{p['z']}"]["chain"] = lua.table_from({"built": True})
    assert row() is None


if __name__ == "__main__":
    finish()
