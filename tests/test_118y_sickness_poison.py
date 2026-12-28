"""(0.118y sickness) What a fort knows of poison: another world's numbers forgotten on the unload, the fort's animals
cleaned as its dwarves are, spilt beer no poison (lua/ai-syndromes.lua). The fake fort is tests/test_syndromes.py's.

    python tests/test_118y_sickness_poison.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish, need_lua  # noqa: E402
from lua_modules_util import module_src  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None

# the fake fort and its helpers, from test_syndromes.py (its text up to the first test: importing it would run it all)
_text = (ROOT / "tests" / "test_syndromes.py").read_text(encoding="utf-8")
exec(_text[_text.index('FAKE = '):_text.index('# --- 1. syndromes')])


def hooked():
    """A fort whose DFHack has state changes and the list of all units."""
    lua = LuaRuntime(unpack_returned_tuples=True)
    fake = FAKE.replace("assert(load(src, 'ai-syndromes'", """env.SC_MAP_UNLOADED, env.SC_MAP_LOADED = 'unloaded', 'loaded'
env.dfhack.onStateChange = {}
W.active = {}
env.df.global.world.units = {active = W.active}
env.dfhack.units.isFortControlled = function(u) return u.ours == true end
env.dfhack.units.isDead = function(u) return u.dead == true end
assert(load(src, 'ai-syndromes'""")
    assert fake != FAKE
    env, w = lua.execute(fake, module_src("ai-syndromes.lua"))
    return lua, env, w


@test("another world loaded: the same number is a beast's dust there, and what was poison here is blood")
def _():
    need_lua()
    lua, env, w = hooked()
    fb_fort(lua, w)
    w.unit(T(lua, {"id": 1, "body": {"spatters": [spat(lua, 3, 0)]}}))
    assert py(env.report())["carriers"] == 0
    w.mat(3, 0, T(lua, {"syn": [5], "mode": "creature", "id": "FORGOTTEN_BEAST_9", "name": "beast dust"}))
    for f in list(env.dfhack.onStateChange.values()):
        f("loaded")
    assert py(env.report())["carriers"] == 0                       # (only an unload forgets)
    for f in list(env.dfhack.onStateChange.values()):
        f("unloaded")
    assert py(env.report())["carriers"] == 1


@test("clean: the fort's animals too; a stranger's and a dead one left; each once")
def _():
    need_lua()
    lua, env, w = hooked()
    fb_fort(lua, w)
    u = w.unit(T(lua, {"id": 1, "ours": True, "body": {"spatters": [spat(lua, 200, 1)]}}))
    rows = [T(lua, dict(d, inventory=[], body={"spatters": [spat(lua, 200, 1)]}))
            for d in ({"id": 2, "ours": True}, {"id": 3}, {"id": 4, "ours": True, "dead": True})]
    for i, x in enumerate([u] + rows):
        w.active[i + 1] = x
    assert py(env.clean(T(lua, {"tiles": False}), True))["units"] == 2
    r = py(env.clean(T(lua, {"tiles": False}), False))
    assert r["units"] == 2 and r["unit_spatter"] == 2, r
    assert [len(x.body.spatters) for x in rows] == [0, 1, 1]


@test("spilt beer is no poison: not counted on the floor, not cleaned; a beer with a true illness too is")
def _():
    need_lua()
    lua, env, w = hooked()
    fb_fort(lua, w)
    w.syn(8, T(lua, {"syn_name": "inebriation", "flags": {"SYN_INGESTED": True}, "effects": ["UNCONSCIOUSNESS"]}))
    w.mat(300, 1, T(lua, {"syn": [8], "mode": "plant", "id": "MUSHROOM", "name": "dwarven wine"}))
    w.mat(300, 2, T(lua, {"syn": [8, 5], "mode": "plant", "id": "BAD", "name": "bad wine"}))
    b = w.block(0, 0, 100)
    w.spatter(b, 300, 1, 5)
    assert py(env.report())["floors"]["tiles"] == 0
    assert py(env.clean(None, False)).get("rejected") is True
    w.spatter(b, 300, 2, 3)
    assert py(env.clean(None, False))["tiles"] == 3 and len(b.block_events) == 1


finish()
