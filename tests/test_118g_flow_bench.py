"""(0.118g flow) The works bench on a fort that has water of its own, and its magma pool in the hazards' eyes. The ninth game:
both farm rooms were planned on fort B's own pond of eleven tiles at 2/7 (z 167), the bench's pools (z 170, z 166) stood full
beside; and the forge hall's gate was shut for "spilt magma near it", the bench's own 22 tiles, as its proof opened it.

    python tests/test_118g_flow_bench.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, make_test, need_lua  # noqa: E402
import test_111_brook_bench as BB  # noqa: E402

test = make_test(before=need_lua)
HZ = SimpleNamespace(__file__=__file__)
exec((ROOT / "tests/test_hazards.py").read_text(encoding="utf-8").split("# --- 1.")[0], HZ.__dict__)
POND = [(x, y) for x in range(52, 55) for y in range(48, 52)]


def in_pool(b, src, x, y, z):
    return x <= src.x < x + 5 and y <= src.y < y + 5 and src.z == z


@test("a fort with a pond of its own beside: the farm room is planned on the bench's pool and passes; the fort's pond keeps its water")
def _():
    b = BB.Bench()
    for x, y in POND:
        b.g.set(x, y, 89, shape="FLOOR", material="STONE", depth=2)
    b.W.begin(60)
    start = b.W.tick
    r = b.stage(kind="irrigation")
    assert r.ok, dict(r)
    p = b.g.wk("irrigation").plan
    assert in_pool(b, p.src, r.spot.x, r.spot.y, r.spot.z), (dict(p.src), dict(r.spot))
    assert not b.g.env.T(*POND[0], 89).salt, "the map reads as it is once the scene stands"
    f = b.play("irrigation", 60, lambda f: f.stage == "done" and f.gate == "closed")
    out, why = BB.verdict("works_irrigation", b, start)
    assert out == "pass", (why, BB.plain(f))
    assert sum(b.W.depth(x, y, 89) for x, y in POND) == 2 * len(POND)


@test("the bench's magma pool is told to the hazards as it is laid down: no spill, so nothing shuts the hall's gate for it")
def _():
    b = BB.Bench()
    b.W.magma_world()
    told = []
    old = b.b.reqscript
    b.b.reqscript = lambda n: b.g.t(known_magma=lambda tiles: told.append(len(list(tiles.values())))) if n == "ai-hazards" else old(n)
    r = b.stage(kind="magma", forge=b.g.t(shops=b.g.lua.table_from(["MagmaForge"]), place="source"))
    assert r.ok and told == [75], (dict(r), told)


@test("hazards: magma known to belong where it is counts as spilt neither before nor after it was seen; any beside it does")
def _():
    lua, env, w = HZ.world()
    HZ.cit(lua, w, 1, 50, 50, 100)
    HZ.first_look(env)
    HZ.spill(lua, w, [(53, 50)])
    assert HZ.report(env)["magma"]["loose"] == 1
    env.known_magma(HZ.T(lua, [{"x": x, "y": 50, "z": 100} for x in (53, 54)]))
    HZ.spill(lua, w, [(54, 50)])
    assert HZ.report(env)["magma"]["loose"] == 0
    HZ.spill(lua, w, [(52, 50)])
    assert HZ.report(env)["magma"]["loose"] == 1


@test("the leak in the forge hall has the days of the forge hall itself: 40 were over before its gate was proven")
def _():
    sc = BB.SD.SCENARIOS
    assert sc["works_forge_leak"]["days"] == sc["works_forge"]["days"] == 60


if __name__ == "__main__":
    finish()
