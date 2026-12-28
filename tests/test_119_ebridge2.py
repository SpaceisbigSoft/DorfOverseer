"""(0.119 evening bridge2) The armies game of 28 Dec, 17:42 to 17:45 (army 7), its wagon road's gate.

- a goblin in the roofed tunnel two tiles before the raised bridge was "a breach on day 6.75", and "1 enemies inside the fort"
  for which a squad left the gate's guard; the first inside came by the old stair on day 11.46;
- a dwarf died on the rising bridge and no line said where he had stood at the signal, how near the enemy was, nor how long
  the bridge had waited.

    python3 tests/test_119_ebridge2.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402

need_lua()


def rig(name, stop):
    ns = {"__file__": str(ROOT / "tests" / name), "__name__": "rig"}
    src = (ROOT / "tests" / name).read_text(encoding="utf-8")
    exec(compile(src[:src.index(stop)], name, "exec"), ns)
    return ns


N = rig("test_119_nbridge_gate.py", '\n@test("one of ours eight')
LUA, unit, world, go, walk_in, foe, play = (N[k] for k in ("LUA", "unit", "world", "go", "walk_in", "foe", "play"))


@test("the bench: a goblin before a gate held shut is no breach; past it he is one, and before an open gate as before")
def _():
    S = rig("test_1092_real_siege.py", '\n@test("Lua: hold=inside')
    lua, W, _stage, _kill, _held = S["hold_world"]()
    _stage()
    W.invade(True)
    a = W.unit(1, 2, 1)
    a.pos.x = 500                                 # (on the rig's map of the inside)
    shut = lua.eval("function(G) return function(v) G.before_shut = function(p) return v and p.x == 500 end end end")(W.G)
    shut(True)
    W.run(100)
    f = S["py"](W.env.facts())
    assert f["inside"] == 0 and not f.get("breach"), f
    shut(False)
    W.run(100)
    f = S["py"](W.env.facts())
    assert f["inside"] == 1 and f["breach"]["id"] == 1, f


@test("the hunt: one in the tunnel before a gate held shut stands outside, not 'inside the fort'")
def _():
    H = rig("test_hunt.py", "\n# --- 1. the pure parts")
    for held, want in ((False, "inside"), (True, "surface")):
        lua, env, w = H["world"]()
        H["fort"](lua, w)
        lua.execute("""local env, held = ...
          local old = env.reqscript
          env.reqscript = function(n)
              local m = old(n)
              if n == 'ai-gates' then m.before_shut = function(p) return held and p.x == 20 and p.y == 12 end end
              return m
          end""", env, held)
        by = {r["id"]: r for r in H["report"](lua, env, w)["targets"]}
        assert by[101]["region"] == want, (held, by[101]["region"])
        assert by[105]["region"] == "inside", "one beyond the gate is inside all the same"


@test("a bridge that rose with one of ours on it: where he was at the signal, and the enemy")
def _():
    met = 0
    for steps in range(6, 20):
        E, G, W = world()
        x, path = walk_in(steps)
        unit(G, x, 149, 171, path=path)
        for f in (96, 97, 95, 94):                # (a pack: no waiting, by design)
            foe(G, f)
        assert play(E, W, G) == 0
        go(W, 150)
        text = " | ".join(W.notes.values())
        assert "; at the signal 2 enemies within 12 tiles, the nearest 11 off" in text, text
        if " with " in text:
            met += 1
            assert f"(at the signal x{x} y149 z171)" in text, text
    assert met, "nobody met the bridge on its way up"


@test("a bridge that waited for one of ours says so, though nobody was on it as it rose")
def _():
    E, G, W = world()
    x, path = walk_in(8)
    unit(G, x, 149, 171, path=path)
    foe(G, 97)
    at = play(E, W, G)
    go(W, 150)
    text = " | ".join(W.notes.values())
    m = re.search(r"it had waited (\d+) ticks \((own ahead of the enemy|own on it)\)", text)
    assert at and m and abs(int(m.group(1)) - at) <= 20, (at, text)


finish()
