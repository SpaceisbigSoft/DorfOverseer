"""(0.118 t-squads, 1.7) B's archers in the night of armies (run 231208, 258-259): 805 bolts in the fort, 161 on the squad's list, all of them
the fight's, 2 free; five seasons with nothing for the range (`range_dry_pct` 100) and nothing made: the other 640 were read as supply.

    python tests/test_118t_squads_bolts.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402

_test, harness.test = harness.test, (lambda name: (lambda f: f))
import test_114_bolts_supply as BS  # noqa: E402
harness.test = _test
from harness import finish, test  # noqa: E402

import planner  # noqa: E402,F401
import features  # noqa: E402

features.load()
import features.f_gear as FG  # noqa: E402
from planner import Memory, PLANNER_CONFIG as CFG  # noqa: E402


def fort(day, have, units, kept, free=0):
    s, g = BS.fort_b(units=units, kept=kept)
    s["date"] = dict(s["date"], year=258, tick=day * 1200)
    g.update(bolts=have, bolts_free=free)
    return s, g


def after(days, *a, **k):
    m = Memory()
    for d in range(0, days + 1, 2):
        FG.note(fort(d, *a, **k)[0], m, CFG)
    return BS.orders(*fort(days, *a, **k), m)


@test("a month on, the 640 nobody can be given are no supply: metal for the fight's gap; the fight full: bone for the range")
def _():
    assert after(30, 805, 161, 161, 2)[:1] == [("metal_bolts", 4, False)]
    assert after(30, 890, 250, 250)[:1] == [("bone_bolts", 20, True)]


@test("bolts just made, or on a hauler's back for a day, count as before: nothing is ordered twice")
def _():
    assert after(4, 805, 161, 161, 2) == []
    m = Memory()
    for d in range(0, 60, 2):                       # every tenth look some hundred are being carried
        FG.note(fort(d, 600, 250, 250, 350 if d % 20 else 0)[0], m, CFG)
    assert BS.orders(*fort(60, 600, 250, 250, 0), m) == []


@test("the squads nearly out though 805 are counted: that is told, and an older bridge or save changes nothing")
def _():
    from planner_bolts import bolts_low
    m = Memory()
    for d in range(0, 40, 2):
        FG.note(fort(d, 700, 60, 60)[0], m, CFG)
    cfg = dict(CFG, bolts_low_on=True)
    assert bolts_low(fort(40, 700, 60, 60)[0], m, cfg) is True
    assert bolts_low(fort(40, 700, 60, 60)[0], Memory(), cfg) is False
    s, g = fort(0, 700, 60, 60)
    g.pop("bolts_free")
    o = SimpleNamespace(ext={})
    FG.note_idle(s, o)
    assert o.ext == {}


@test("lua: the report says what holds the bolts neither listed nor free: a quiver nobody wears, a list of DF's")
def _():
    from harness import have_lua, skip
    if not have_lua():
        skip("no lupa")
    harness.test = lambda name: (lambda f: f)
    import test_r2_h4 as H
    harness.test = _test
    lua, _n, env, eq, _sq7, _sq8 = H.ammo_env()
    lua.execute("""local env, eq = ...
        local items = env.df.global.world.items.other.AMMO
        items[0].flags.dead_dwarf = true
        eq.items_assigned.AMMO:insert('#', 98)
        env.df.item_type[87] = 'QUIVER'
        env.dfhack.items.getContainer = function(it) return it.id == 91 and {getType = function() return 87 end} or nil end""", env, eq)
    assert dict(env.reqscript("ai-military-gear").bolts_idle_why()) == {"dead_dwarf, in a quiver": 25, "assigned, on no list": 20, "unmanifested": 25}, \
        dict(env.reqscript("ai-military-gear").bolts_idle_why())


if __name__ == "__main__":
    raise SystemExit(finish())
