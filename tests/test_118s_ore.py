"""(0.118s, 3.2) From ore to a dressed soldier, what two outside readers of the whole source found true.

1. A shirt or a hood counted as body armour or a helm: 44 of 403 season states of the games to 27 Dec read more in body
   armour than were given any, every young fort "3 of 3" with none; no mail was bought and none forged first in a danger.
2. A weapon in the soldier's own hands, or a crossbow in a bin, was never put on his place: no spare of it was counted.
3. The first quiver of the list was given, wherever it lay, beside one in reach.

    python tests/test_118s_ore.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402

harness.finish = lambda *a: None
import test_1072_army as TA  # noqa: E402
import test_military as TM  # noqa: E402
import test_r40_sections as TR  # noqa: E402
harness.finish = finish
from planner import Memory, TICKS_PER_DAY, abs_tick, note_cycle  # noqa: E402
from planner_trade_terms import lacks  # noqa: E402


def report(change=""):
    need_lua()
    lua, make = TR.fresh()
    base = make()
    G = TR.load_set(lua, base, TR.military_srcs("new"))("ai-military-gear")
    lua.execute("""local base, change = ...
        local u = base.df.historical_figure.find(1003)
        man = base.df.unit.find(u.unit_id)
        body = man.inventory[1].item
        load(change)()""", base, change)
    return G.gear_report()


@test("lua: a mail shirt is body armour, a shirt and a hood are none; a piece whose level can't be read counts as before")
def _():
    assert report().held.armored == 1
    assert report("body.subtype = {id = 'ITEM_ARMOR_SHIRT', n = 5, armorlevel = 0}").held.armored == 0
    assert report("body.subtype = {id = 'ITEM_ARMOR_X', n = 5}").held.armored == 1
    helm = "body._type = 3; body.subtype = {id = 'X', n = 5, armorlevel = %d}"
    assert report(helm % 1).held.helmed == 1 and report(helm % 0).held.helmed == 0


@test("so three soldiers in shirts want mail from a caravan")
def _():
    def mail(worn):
        s = TA.fort(sq=[TA.squad(3, 3)], armored=worn, spare={"weapons": 0, "body": 0, "helms": 0})
        return sum(w["count"] for w in lacks(s, TA.CFG, 11, {}, Memory()) if w["key"] == "ARMOR:METAL")
    assert mail(3) == 0 and mail(0) > 0


@test("the bridge's dry run says one place can be filled and no spare is counted: handed out; it fills none: not")
def _():
    def asked(**g):
        s, m = TA.fort(sq=[TA.squad(3, 2)], spare_weapons={}, spare_crossbows=0, weapon_gaps=1, **g), Memory()
        note_cycle(s, m, TA.CFG)
        if "weapon_gaps" not in m.gear_spare_since:
            return False
        m.gear_spare_since["weapon_gaps"] = abs_tick(s) - 2 * TICKS_PER_DAY
        return bool(TA.of(TA.run(s, m=m)[0], "assign_weapons"))
    assert asked(weapon_gaps_fillable=1)
    assert not asked(weapon_gaps_fillable=0) and not asked()
    assert not asked(weapon_gaps_fillable=1, on_duty=0)


@test("lua: the nearest quiver in reach is given; with none in reach the first of the list, as before")
def _():
    need_lua()

    def given(a, b):
        lua, n, env, eq, sq7, sq8 = TM.army()
        lua.execute("""local env, a, b = ...
            local at, old = {[81] = a, [82] = b}, env.dfhack.items.getPosition
            env.dfhack.items.getPosition = function(it) if at[it.id] then return at[it.id], 0, 0 end return old(it) end""",
                    env, a, b)
        r = env.assign_quivers(False, 1)
        assert r.ok and r.assigned == 1, dict(r)
        return sq8.positions[0].equipment.quiver
    assert given(5, 9) == 82, "81 lies behind a door"
    assert given(9, 2) == 82 and given(2, 9) == 81
    assert given(5, 5) == 81


if __name__ == "__main__":
    finish()
