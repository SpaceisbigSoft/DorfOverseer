"""(0.115, after the review) Nobody starves behind the killers' lock; a celled berserk no longer keeps the fort from reading calm;
a resting job takes no place of the guards' half; a noble's demand for a metal is never a stone order; a full room stays full.

    python tests/test_115_mend_rest.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402
import test_i114_killer_cell as K  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402

DAY = 1200


def prisoner():
    need_lua()
    lua, env, w = K.world()
    u, d = K.locked_in(lua, env, w)
    assert d.door_flags.forbidden is True
    return lua, env, u, d


@test("brain: a locked killer with no floor for a pile, or one not calm, is asked about by nobody: the game's side must feed him")
def _():
    no_pile = {"unit_id": 5, "locked": True, "pile": False, "pile_error": "no free floor", "drink": None}
    cells, _n = K.run(K.state([K.krow(5, "Dent", ago=5 * DAY)], cells=[no_pile]), Memory())
    assert not cells, cells
    cells, _n = K.run(K.state([K.krow(5, "Dent", ago=600)], cells=[K.empty_cell(5)]), Memory())
    assert not cells, cells


@test("lua: a calm one locked in and thirsty or hungry is let out with no brain asking; one who is neither stays")
def _():
    lua, env, u, d = prisoner()
    assert env.fed_held() == 0 and d.door_flags.forbidden is True
    u.counters2.thirst_timer = 21000
    assert env.fed_held() == 1 and d.door_flags.forbidden is False
    row = K.py(env.report())["cells"][0]
    assert row["out"] is True and row["let_outs"] == 1, row
    assert env.fed_held() == 0


@test("lua: a were in beast form or a berserk one is never let out for hunger: it is set back at the last, the doors shut")
def _():
    lua, env, u, d = prisoner()
    u.race, u.enemy.normal_race = 1301, 1
    u.counters2.thirst_timer, u.counters2.hunger_timer = 44000, 60000
    assert env.fed_held() == 0 and u.counters2.thirst_timer == 44000
    u.counters2.thirst_timer = 45100
    assert env.fed_held() == 1 and u.counters2.thirst_timer == 0 and u.counters2.hunger_timer == 60000
    u.counters2.hunger_timer = 70100
    assert env.fed_held() == 1 and u.counters2.hunger_timer == 0
    assert d.door_flags.forbidden is True and K.py(env.report())["cells"][0]["fed"] == 2


@test("lua: the moon cells' watch looks after the killers' too, halted or not; its own failing is said, the beat goes on")
def _():
    need_lua()
    import test_106_weres as W
    for halted in (False, True):
        g = W.World()
        g.x("E.fed_n = 0; F.GAME.fed_held = function() E.fed_n = E.fed_n + 1 end")
        g.G.halted = halted
        g.start(want=0, t=60000)
        g.run(61500)
        assert g.E.fed_n >= 2, (halted, g.E.fed_n)
    g.x("F.GAME.fed_held = function() error('no') end")
    g.run(63000)
    assert "no" in g.F.watch().fed_error and not g.F.watch().failing


@test("brain: one berserk shut in his cell is no danger, a second one not on that list is")
def _():
    import fresh_start as FS
    import thinking as T
    def s(n, held=("cell",)):
        return {"tantrums": {"berserk": n, "loose": 0}, "hazards": {"berserk": [{"id": 7}] if held else []},
                "insane_spared": {"mad": [{"id": 7, "held": h} for h in held]}}
    from planner_military_weres import berserk_unseen
    assert [berserk_unseen(s(1)), berserk_unseen(s(2)), berserk_unseen(s(1, ())), berserk_unseen({})] == [0, 1, 1, 0]
    assert berserk_unseen(dict(s(1), _errors={"insane_spared": "x"})) == 1
    for f, line in ((FS, "a berserk dwarf loose"), (T, "a dwarf has gone berserk")):
        src = Path(f.__file__).read_text(encoding="utf-8")
        assert re.search(r'berserk_unseen\(s\):\s+why\.append\(.*' + line, src), line


@test("lua: a trap's job still resting takes no place of the guards' half from the next one")
def _():
    need_lua()
    import test_109_donow as D
    f = D.Fort(workers=16)                            # four for the rest; two for the guards while food waits
    a, b, food, more = f.jobs(2), f.jobs(2), f.jobs(1), f.jobs(4)
    f.ask("guard", a)
    g = f.jobs(4)
    assert D.on(a) == 2
    f.ask("gates", g)                                 # all four places: the traps' jobs come off, and rest 600 ticks
    f.later(300)
    assert D.on(a) == 0, "taken off"
    f.finish(*g)
    f.ask("food", food)
    f.ask("guard", a + b)
    assert D.on(a) == 0 and D.on(b) == 2 and D.on(food) == 1, (D.on(a), D.on(b), D.on(food))


@test("planner: a rack of steel where no bar of it lies is no stone order: the game says what is a metal")
def _():
    from features import f_court as C
    s = {"orders": [], "stone_use": {"usable": 300}, "supplies": {"fuel": 20},
         "buildings": {"workshops": {"Masons": 1, "MetalsmithsForge": 1, "Carpenters": 1}, "furnaces": {}},
         "military": {"gear": {"all_bars": {"COPPER": 4}, "bar_values": {"COPPER": 2}}},
         "court": {"pieces": {"free": {}, "asks": [{"material_token": "INORGANIC:STEEL", "metal": True},
                                                   {"material_token": "INORGANIC:GRANITE", "metal": False}]}}}
    cfg = dict(PLANNER_CONFIG)
    assert C._order(s, cfg, "Weaponrack", token="INORGANIC:STEEL") is None
    assert C._order(s, cfg, "Weaponrack", token="INORGANIC:GRANITE")["recipe"] == "stone_weapon_rack"


@test("planner: a piece set in the dining room does not open the noble's full rooms again; one set anywhere does")
def _():
    from features import f_court as C
    m = Memory()
    m.ext["court"] = {"full": {"9": [2, 100]}}
    a = {"type": "court_furnish", "unit_id": 9, "what": "Weaponrack"}
    C.record(dict(a, room="dining"), {"ok": True}, m, 200)
    C.record(dict(a, room="dining", artifact=4), {"ok": True}, m, 200)
    assert m.ext["court"]["full"] == {"9": [2, 100]}, m.ext["court"]
    C.record(a, {"ok": True}, m, 200)
    assert m.ext["court"]["full"] == {}


@test("the children's labours are the game's own names (df.unit_labor, 53.17-r1)")
def _():
    import planner_children as P
    names = json.loads((ROOT / "tests" / "fixtures" / "df-names.json").read_text(encoding="utf-8"))
    known = names["types"]["unit_labor"]["v"]
    assert not [n for n in P.BODIES + P.OUTSIDE if n not in known]


if __name__ == "__main__":
    finish()
