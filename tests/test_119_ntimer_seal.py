"""(0.119 night timer) The report's look at the seal's doors asks the game each thing once: 115-158 ms a game day under a standing seal in the
armies' fort (28 Dec). Its rows, leaks and counts are those of a look that asks every time anew, on drawn maps.

    python tests/test_119_ntimer_seal.py
"""

from __future__ import annotations

import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tests")]
from harness import RESULTS, finish, need_lua, test  # noqa: E402

try:
    import test_110_beasts_seal as T  # noqa: E402
except SystemExit:
    print("SKIPPED: these tests need the lupa package (pip install lupa)")
    sys.exit(0)
RESULTS.clear()                 # (theirs are run by their own file)

FORTS = 30
COUNT = """local F, G = ...
G.asked = {}
for _, n in ipairs({'group', 'shape', 'wells', 'lever', 'at', 'removing', 'citizens', 'way', 'way_held'}) do
  local f = F.GAME[n]
  G.asked[n] = 0
  F.GAME[n] = function(...) G.asked[n] = G.asked[n] + 1; return f(...) end
end"""


def plain(v):
    if type(v).__name__ != "_LuaTable":
        return v
    return {k: plain(x) for k, x in v.items()}


def fort(rnd):
    """Halls and galleries with doors and hatches between them, wells, levers, walls half built, doors gone, a beast that walks in."""
    w = T.World()
    G, F, lua = w.G, w.F, w.lua
    F.GAME.wells = lua.eval("function() return WELLS or {} end")
    F.GAME.lever = lua.eval("function(p) return LEVERS and LEVERS[p.x .. ',' .. p.y] or nil end")
    G.floor(10, 40, 20, 24)
    ids = [1267]
    for i in range(rnd.randint(2, 7)):
        x, d = 13 + 4 * i, 2000 + i
        kind = rnd.choice(["Door", "Door", "Hatch"])
        if kind == "Hatch":
            G.door(d, x, 21, "Hatch")
            G.tiles[f"{x},21,4"] = rnd.choice(["FLOOR", "STAIR_UPDOWN"])
        else:
            G.floor(x - 1, x + 1, 26, 26 + rnd.randint(0, 3))
            G.door(d, x, 25)
        ids.append(d)
    for _ in range(rnd.randint(0, 12)):
        x, y = rnd.randint(10, 40), rnd.randint(20, 24)
        if not G.by[f"{x},{y},5"]:
            G.tiles[f"{x},{y},5"] = rnd.choice(["WALL", "RAMP", "STAIR_UPDOWN"])
    lua.globals().WELLS = lua.table_from([lua.table_from({"x": rnd.randint(10, 40), "y": rnd.randint(20, 24), "z": 5, "wet": rnd.random() < 0.7})
                                          for _ in range(rnd.randint(0, 3))])
    lua.globals().LEVERS = lua.table_from({f"{rnd.randint(10, 40)},{y}": rnd.choice(["set", "busy"]) for y in (20, 21, 22)})
    for key in list(lua.globals().LEVERS.keys()):
        if not G.by[key + ",5"]:
            G.by[key + ",5"] = lua.table_from({"kind": "Trap", "id": 7})
    if rnd.random() < 0.3:
        G.man("Beyond", 13, 27)
    G.units[5] = lua.table_from({"name": "Kol", "pos": lua.table_from({"x": rnd.randint(10, 40), "y": rnd.choice([22, 27]), "z": 5})})
    G.td.seal_plan = lua.table_from({"beast_ids": lua.table_from([5])})
    if rnd.random() < 0.3:
        G.way = lua.table_from({"door": lua.table_from({"x": 13, "y": 25, "z": 5})})
        G.way_ok = rnd.random() < 0.5
    w.seal(ids)
    return w, ids


def live(w, ids, rnd):
    """Some days of it: the watcher's looks, masons at work, a door opened, one broken."""
    for _ in range(rnd.randint(0, 5)):
        w.G.t += rnd.choice([300, 1300])
        w.look()
        a = rnd.random()
        if a < 0.4:
            w.G.build()
        elif a < 0.55:
            w.G.dig()
        d = w.G.blds[rnd.choice(ids)]
        if d and rnd.random() < 0.3:
            d.door_flags.forbidden = not d.door_flags.forbidden
        elif d and rnd.random() < 0.15:
            w.G.blds[d.id], w.G.by[f"{d.centerx},{d.centery},5"] = None, None


@test("lua: the report's rows, leaks and counts are the same as when each thing is asked anew: 30 drawn forts under a seal")
def _():
    need_lua()
    states, asked = set(), [{}, {}]
    for seed in range(FORTS):
        rnd = random.Random(seed)
        w, ids = fort(rnd)
        live(w, ids, rnd)
        w.G.t += rnd.choice([0, 1300])                          # (some forts: nobody looked for a day)
        w.lua.execute(COUNT, w.F, w.G)
        got = []
        for i, on in enumerate((False, True)):
            w.F.KEEP_ON = on
            before = dict(w.G.asked)
            got.append(plain(w.F.report()))
            for k, n in dict(w.G.asked).items():
                asked[i][k] = asked[i].get(k, 0) + n - before[k]
        assert got[0] == got[1], (seed, got)
        assert w.F.KEPT is None
        states |= {r["state"] for r in (got[1].get("rows") or {}).values()}
    assert len(states) >= 9, states
    print("  asked of the game, anew and once:", *asked)
    assert asked[1]["group"] * 3 < asked[0]["group"] and 0 < asked[1]["wells"] <= FORTS and asked[1]["shape"] < asked[0]["shape"], asked


@test("lua: what is kept is gone with the report: the next one and the watcher see the ground as it is; an error leaves nothing kept")
def _():
    need_lua()
    w = T.World()
    w.G.t += 1300
    w.look()
    assert plain(w.F.report())["rows"][1]["state"] == "walling"
    w.G.build()
    assert plain(w.F.report())["rows"][1]["state"] == "walled" and w.look()[0]["state"] == "walled"
    w.lua.execute("local F = ...; OLD = F.GAME.shape; F.GAME.shape = function() error('broke', 0) end", w.F)
    try:
        w.F.report()
        raise AssertionError("an error is told, as before")
    except Exception as e:  # noqa: BLE001
        assert "broke" in str(e), e
    assert w.F.KEPT is None
    w.lua.execute("local F = ...; F.GAME.shape = OLD", w.F)
    assert plain(w.F.report())["rows"][1]["state"] == "walled"


if __name__ == "__main__":
    sys.exit(finish())
