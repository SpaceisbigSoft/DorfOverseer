"""(0.118 mend 2, core) What the outside readers found true in the mended 0.118: one test for each finding mended.

    python3 tests/test_118n_core_readers.py
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
import harness  # noqa: E402

_KEEP = harness.test, harness.make_test, harness.finish
harness.test, harness.make_test, harness.finish = (lambda name: (lambda f: f)), (lambda **k: (lambda name: (lambda f: f))), (lambda *a, **k: None)
import test_118c_long_run as LR  # noqa: E402
import test_118c_plan_state as PS  # noqa: E402
import test_110_dig_finished as DF  # noqa: E402
import test_118o_thrower_chain as TC  # noqa: E402
import test_r100_fresh_start as FS  # noqa: E402
import test_r1_g2 as G  # noqa: E402
import test_x1_thirst_way as X  # noqa: E402
harness.test, harness.make_test, harness.finish = _KEEP
from harness import finish, need_lua, test  # noqa: E402
import long_run  # noqa: E402


@test("thrower: on DFHack's own answer (three numbers, no table) the chain is read, not an error")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    at = lua.execute("""local src = ...
        local env = setmetatable({dfhack = {items = {getPosition = function(it) if it.x then return it.x, it.y, it.z end return nil end}}}, {__index = _G})
        assert(load(src, 'thrower', 't', env))() return env.GAME.at""", (ROOT / "lua/ai-thrower.lua").read_text(encoding="utf-8"))
    p = at(lua.table(x=4, y=5, z=6))
    assert (p.x, p.y, p.z) == (4, 5, 6) and at(lua.table()) is None


@test("keeper: its fresh start failed and another folder's keeper has the game by now: this one ends, the game is left alone")
def _():
    rv = FS.RV(world_since=time.time() - 2 * FS.H)
    FS._due_keeper(rv)
    K, procs, asked = FS.keeper, [], []
    real = long_run.game_lock

    def lock(log, *a, **k):
        asked.append(1)
        return (True, None) if len(asked) == 1 else (False, None)
    long_run.game_lock = lock
    K.FRESH_HOOKS.update(wait_saved=lambda asked: "region1", close=lambda r, log: True, respawn=lambda argv: FS.Child(2))
    try:
        code = K.main(["--revive"], popen=lambda *a, **k: procs.append(FS.Proc(code=0 if procs else None)) or procs[-1],
                      sleep=lambda s: None, max_runs=2)
    finally:
        long_run.game_lock = real
        FS.revive.Reviver = FS.REAL_REVIVER
        K.FRESH_HOOKS.update(wait_saved=None, close=None, respawn=None)
    assert len(asked) == 2 and code == 1 and len(procs) == 1, (asked, code, len(procs))


@test("game lock: whose it is can't be written: the lock is held all the same")
def _():
    LR.reset()
    real, LR.fs.label = LR.fs.label, lambda: 1 / 0
    try:
        may, lock = long_run.game_lock(LR.SAID.append, tries=1)
    finally:
        LR.fs.label = real
    assert may and lock is not None
    lock.close()


@test("still: the save it asked for is seen under way, or the overseer is silent meanwhile: closed ten minutes after, not an hour later")
def _():
    LR.reset()
    g = LR.Game()
    g.go(62)
    assert g.rv.calls and not g.rv.closed
    g.go(3, saving=True)
    for _i in range(8):                        # (the save holds the game's answers up)
        g.t += 60
        g.still.look()
    g.go(13)
    assert len(g.rv.closed) == 1 and len(g.rv.calls) == 1, (g.rv.closed, g.rv.calls)
    for st, moves in (({"halted": True}, False), ({}, True)):
        LR.reset()
        g = LR.Game()
        g.go(62)
        g.go(1, moves=moves, **st)
        g.go(30)
        assert not g.rv.closed, st


@test("still: the last word before the close is minutes old: the game may have gone on, it waits for a new one")
def _():
    LR.reset()
    g = LR.Game()
    g.go(68)
    for _i in range(4):
        g.t += 60
        g.still.look()
    assert not g.rv.closed
    g.go(1, moves=True)
    assert not g.rv.closed


@test("thirst: the dwarf's side open to the outside, the drink's to a cavern: no way joins the two; both to the outside: as before")
def _():
    lua, env, w = X.map_fort(X.BYPASS)
    env.WAY_EXPOSURE = lambda seed, *a: "the outside at x1 y1 z9 past the gates" if seed.x < 6 else "a cavern at x9 y9 z1 past the gates"
    r = X.py(env.open_way(1, False))
    assert r.get("rejected") and "cavern" in r["error"] and not list(w.dug.values()), r
    env.WAY_EXPOSURE = lambda seed, *a: "the flood check failed: x"
    assert X.py(env.open_way(1, False)).get("rejected"), "nothing is known of either end"
    env.WAY_EXPOSURE = lambda seed, *a: f"the outside at x{seed.x} y1 z9 past the gates"
    assert X.py(env.open_way(1, False))["ok"]


@test("thirst: a danger near the way spends no try: asked again when it is gone, however long it stayed; the player hears of the dehydrated")
def _():
    m, near = G.Memory(), {"thirst_way": {"ok": False, "rejected": True, "error": "a danger is near x3 y3 z100"}}
    G.cycle(G.state([G.row(1, "no_path")]), m, {"join_levels": {"ok": True, "dead_ends": 0}})
    for i in range(6):
        p, _n = G.cycle(G.state([G.row(1, "no_path")], tick=1900 + 700 * i), m, near)
        assert [x.action["type"] for x in p] == ["thirst_way"], i
    p, n = G.cycle(G.state([G.row(1, "no_path", timer=60000)], tick=1900 + 700 * 6), m, near)
    assert [x.action["type"] for x in p] == ["thirst_way"] and any(x.startswith("[you] ") and "danger" in x for x in n), n


@test("pieces: a seal's door that waits for a place has its turn before a wanted bed")
def _():
    rows = [{"days": 30, "e": 32, "id": i, "kind": k, "reach": True, "x": 9, "y": i, "z": 161} for i, k in ((1, "Bed"), (2, "Door"))]
    s = DF.state(homes={"rooms_wanted": 3}, seal_walls={"rows": [{"door": 2, "unbuilt": True}]})
    s["built_watch"]["list"] = rows
    s["finished"]["pieces"] = {"1": {"level": 5, "kind": "bedrooms"}}
    now, m = 10 ** 8, DF.Memory()
    m.ext["finished"] = {"no_place": {"1": now, "2": now}, "first_at": now, "turned": {"2": 5}}
    got, _n, _m = DF.ask(s, m, now=now, finished_guard_first_on=False)
    turns = [a["ids"] for a in got if a.get("turn")]
    assert turns == [[2]], got


@test("the working state: a fort that was not read is named and nothing holds; 71 hours 58 minutes are not 72")
def _():
    import working_state as S
    good = PS.fort("A", drink=[[50, 9, 9]], meals=[[60, 9, 9]], sad=[[4, 300, 84]])
    rows = {r["area"]: r for r in S.state([good, PS.fort("B", drink=[[50, 9, 9]])], {k: {"dug": 0, "dug_days": 0, "met": 0, "hours": 1.0} for k in "AB"})}
    assert rows["Mood"]["state"] == rows["Food and drink"]["state"] == S.LITTLE and "not read in B" in rows["Mood"]["now"], rows["Mood"]
    LR.reset()
    t0 = datetime(2026, 12, 26)
    with open(LR.LOGS / "journal.jsonl", "w", encoding="utf-8") as f:
        for i in range(0, 72 * 60 - 1, 2):
            f.write(json.dumps({"time": (t0 + timedelta(minutes=i)).isoformat(sep=" "), "kind": "x"}) + "\n")
    more = {"A": S.journal({"folder": str(LR.LOGS)})}
    assert 71.9 < more["A"]["hours"] < 72, more
    got = S.running([good], more)
    assert got[0] == S.LITTLE and "71.9" in got[1], got


@test("the working state: a fort founded in these logs is judged by its water after its first two years")
def _():
    import working_state as S
    f = lambda y, *d: PS.fort(years=y, rules=["found_fort"], wells=[list(x) for x in d])  # noqa: E731
    assert PS.state([f(5.0, (0, 500, 0), (1, 1200, 84))])["Water"] == S.HOLDS
    assert PS.state([f(5.0, (1, 700, 0), (0, 900, 84))])["Water"] == S.MISSED
    assert PS.state([f(1.5, (0, 500, 84))])["Water"] == S.ELSEWHERE


if __name__ == "__main__":
    finish()
