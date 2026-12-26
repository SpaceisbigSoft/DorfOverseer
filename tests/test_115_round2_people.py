"""(0.115, second review) The fort's digger leads no squad; work goes to a fresh hand first even where nobody does it; the court's
orders answer the demand they were made for, new rooms are furnished at once. (The child unhappy since: tests/test_115_children_chores.py.)

    python tests/test_115_round2_people.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from features import f_court as C  # noqa: E402

DAY = 1200
CFG = dict(PLANNER_CONFIG)


@test("lua: the only one left for a commander is the fort's digger: the post waits; a bookkeeper he may still be")
def _():
    need_lua()
    import test_nobles as N
    env, _e, _f = N.game(N.FOLK)
    pick = lambda rows, war: env.pick_holder(env.load("return {" + rows + "}")(), war)  # noqa: E731
    him = "{id = 1, skills = {9}, digs = true}"
    assert pick(him, True) is None and pick(him + ", {id = 2, child = true}", True) is None
    assert pick(him, False).id == 1 and pick(him + ", {id = 2, offices = 3}", True).id == 2


@test("lua: nobody does the work any more: one who has not had it goes before him who did not keep it; he again only when there is no other")
def _():
    need_lua()
    import test_115_sixrest_repeats as R
    g = R.labour()
    assert R.fish(g) == ["dwarf 2"]
    R.off(g, 1)
    got = []
    for i in (2, 4, 3, 1):
        R.off(g, i)
        got += R.fish(g)
        for k in (1, 2, 3, 4):
            R.off(g, k)
    assert sorted(got[:3]) == ["dwarf 1", "dwarf 3", "dwarf 4"] and got[3] == "dwarf 2", got


def state(day=0, orders=(), zones=(10,), asks=()):
    return {"date": {"year": 256, "tick": day * DAY}, "orders": list(orders), "stone_use": {"usable": 300}, "supplies": {"fuel": 20}, "_errors": {},
            "settings": {"traits": {"deference": 100}}, "dwarves": {"total": 90},
            "buildings": {"workshops": {"Masons": 1, "MetalsmithsForge": 1, "Carpenters": 1}, "furnaces": {}},
            "military": {"gear": {"all_bars": {"BRASS": 9}, "bar_values": {"BRASS": 7}}},
            "noble_demands": {"nobles": [{"unit_id": 7, "name": "Urist", "rooms": [{"kind": "office", "need": 100, "zone_id": z} for z in zones]}]},
            "court": {"pieces": {"free": {}, "asks": list(asks)}}}


@test("a rack of brass is ordered though a stone one, or one of iron, is on the list; not twice, nor beside one whose metal is not told")
def _():
    def ask(token="INORGANIC:BRASS", **o):
        orders = [dict({"recipe": "metal_weapon_rack", "amount_left": 1}, **o)] if o else []
        return C._order(state(orders=orders), CFG, "Weaponrack", token=token)
    assert ask()["material"] == "INORGANIC:BRASS"
    assert ask(recipe="stone_weapon_rack") and ask(material="INORGANIC:IRON")
    assert ask(material="INORGANIC:BRASS") is None and ask(material=None) is None
    assert ask(token=None, recipe="wooden_weapon_rack") is None                # (any will do: one is being made)


@test("an order counts as the noble's piece only in the material he asked for, and only in the cycle it was asked in")
def _():
    from types import SimpleNamespace as NS
    m, sent = Memory(), {"type": "work_order", "recipe": "metal_weapon_rack", "amount": 1, "material": "INORGANIC:BRASS"}
    m.ext["court"] = {"ask": ["metal_weapon_rack", "7|Weaponrack", "INORGANIC:BRASS"]}
    C.record(dict(sent, material="INORGANIC:IRON"), {"ok": True}, m, 1000)
    assert not m.ext["court"].get("made")
    C.record(sent, {"ok": True}, m, 1000)
    assert m.ext["court"]["made"] == {"7|Weaponrack": [1, 1000]} and m.ext["court"]["ask"] is None
    m.ext["court"] = {"ask": ["stone_weapon_rack", "7|Weaponrack", None]}      # asked for, held back; nothing asked now
    C.court_rule(state(), NS(cfg=CFG, memory=m, traits={"deference": 100}, citizens=90, rules={}, now=0), [], [])
    C.record({"type": "work_order", "recipe": "stone_weapon_rack", "amount": 5}, {"ok": True}, m, 1000)
    assert not m.ext["court"].get("made"), m.ext["court"]


@test("a noble given another room: what his old ones had no floor for is asked for again; the same rooms seen in turn change nothing")
def _():
    m = Memory()
    m.ext["court"] = {"full": {"7": [3, 0], "8": [1, 0]}, "shut": {"7|Weaponrack|": 0, "77|Box|": 0}}
    for day, zones in ((1, (10, 11)), (2, (10,)), (3, ()), (4, (11,))):
        C.note(state(day, zones=zones), m, CFG)
        assert m.ext["court"]["full"] == {"7": [3, 0], "8": [1, 0]}, day
    C.note(state(5, zones=(10, 30)), m, CFG)
    assert m.ext["court"]["full"] == {"8": [1, 0]} and m.ext["court"]["shut"] == {"77|Box|": 0}, m.ext["court"]


@test("a refusal for want of floor two years after the last begins at 28 days again")
def _():
    m, act = Memory(), {"type": "court_furnish", "unit_id": 7, "what": "Weaponrack"}
    m.ext["court"] = {"full": {"7": [3, 1000]}}
    no = {"ok": False, "error": "no free floor in the noble's rooms"}
    C.record(act, no, m, 1000 + 100 * DAY)
    assert m.ext["court"]["full"]["7"][0] == 4
    C.record(act, no, m, 1000 + 800 * DAY)
    assert m.ext["court"]["full"]["7"][0] == 1


if __name__ == "__main__":
    raise SystemExit(finish())
