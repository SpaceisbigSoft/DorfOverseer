"""(0.109.4) Answers that said "ok" over something not done, from the journals of the night of
24 Dec 2026 (0.109.0, forts A, B, C and F): a shaft dug open into a beast's layer while three others
were held shut for it, a sealed door unlocked after a load, a recall that called nobody up, a soldier
sent home with nobody to take his place.

    python tests/test_1094_honest.py
"""

from __future__ import annotations

import copy
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish, skip  # noqa: E402

import planner_shaft_guard as SG  # noqa: E402
import planner_wells_water as WW  # noqa: E402
import test_1093_inbox2 as I2  # noqa: E402
import test_fb_workers as fw  # noqa: E402
import test_r138_g2 as g2  # noqa: E402
import test_r140_g7 as g7  # noqa: E402
from planner import Memory, record  # noqa: E402
from planner_core import Proposal  # noqa: E402

# A, 24 Dec 10:17:27, 28 Opal 256: {"type": "well_shaft", "close": false, "keep_shut": [32, 70, 74]} answered
# 32, 70, 74 "held_shut" and 89 "break_started"; Paddlecrevice alive in Cavern1 (z 123-146)
BEAST = {"id": 16704, "name": "Paddlecrevice the Hellish", "kinds": ["ForgottenBeast"], "great_danger": True,
         "flier": True, "destroyer": True, "layer": "Cavern1", "pos": {"x": 10, "y": 20, "z": 130}}


def wells(*finished, beast=True):
    s = {"date": {"year": 256, "tick": 333000, "season": "winter", "month": "Opal"}, "_errors": {},
         "settings": {"traits": {}, "rules": {}}, "dwarves": {"total": 80, "needs_medical_care": 0}, "society": {},
         "stocks": {"drink": 900, "mechanisms": 5}, "buildings": {"other": {}, "zones": {}},
         "projects": {"open": [], "max_open": 3}, "others_on_map": {"threats_that_can_reach_dwarves": 0},
         "env_hazards": {"frost": {}}, "deep": {"dangers": []}, "water": {}}
    s["map"] = {"layers": [{"name": "Cavern1", "z_bottom": 123, "z_top": 146}]}
    s["others_on_map"]["threats"] = [copy.deepcopy(BEAST)] if beast else []
    s["projects"]["well_lids"] = [
        {"project_id": i, "x": i, "y": 120, "elevation": 29, "gate": "closed", "watching": True, "watch_rule": 2,
         "shut_hold": 0, "layer_guard": True, "shaft_hatch": {"x": i, "y": 120, "z": 143}} for i in finished] + [
        {"project_id": 89, "x": 118, "y": 119, "elevation": 29, "gate": "no_hatch", "held": True, "digging": True,
         "gate_mechanisms": 4, "hatch_covers": 1, "shaft_hatch": {"x": 119, "y": 120, "z": 143}}]
    return s


def ask(s):
    p, n = [], []
    WW._well_lid_rule(s, p, n, Memory())
    return [x for x in p if x.action["type"] == "well_shaft"], n


@test("A 10:17:27: no shaft is dug open into the layer of the beast the others are held shut for; said why")
def _():
    acts, notes = ask(wells(32, 70, 74))
    assert all(p.action.get("hold_break") == [89] for p in acts), acts
    assert not any("last level into the cavern" in p.reason for p in acts), acts
    assert any("not opened into the cavern" in x and "Paddlecrevice" in x for x in notes), notes
    acts, notes = ask(wells(32, 70, 74, beast=False))
    assert any("last level into the cavern" in p.reason and not p.action.get("hold_break") for p in acts), acts


@test("the shaft goes on while a dwarf dies of thirst and no other shaft is finished; and with the switch off")
def _():
    s = wells()
    assert not any("last level" in p.reason for p in ask(s)[0])
    s["thirst"] = {"list": [{"id": 5, "name": "Kib", "reason": "injured", "level": "dehydrated", "timer": 57044}]}
    assert SG.shaft_thirst_lethal(s) and not SG.held_shaft_beast(s, s["projects"]["well_lids"])
    t = wells(32)
    t["thirst"] = s["thirst"]
    assert 89 in SG.held_shaft_beast(t, t["projects"]["well_lids"])         # a finished one can be opened instead
    SG.WELL_BREAK_BEAST_ON = False
    try:
        assert any("last level into the cavern" in p.reason for p in ask(wells(32, 70, 74))[0])
    finally:
        SG.WELL_BREAK_BEAST_ON = True


@test("F 11:01:06: the first unlock after a load asks the save what the seal holds: the well's step is refused")
def _():
    L, E = g7.lua_rig()
    g7.place(L, E, [g7.HOME, g7.BEAST])
    door = E.G.tiles["111,154,134"]
    assert g7.seal(L, E).locked == 1
    U = E.reqscript("ai-util")
    E.G.mods["ai-threats"] = E
    for _k, fn in E.dfhack.onStateChange.items():
        fn("unloaded")
    assert U.seal_door_guard().held == 0
    changed, ok = U.lock_door(door, False, "well")
    assert not changed and not ok and door.door_flags.forbidden and U.seal_door_guard().refused["well"] == 1
    # the seal gone from the save: unlocked as before
    for _k, fn in E.dfhack.onStateChange.items():
        fn("unloaded")
    E.G.saved = L.table_from({})
    assert U.lock_door(door, False, "well") == (True, True)


@test("source: a lid the seal holds is said as held, not as unlocked (F: \"unlocked_lid\": true)")
def _():
    src = (ROOT / "lua" / "ai-builder-wells-shaft.lua").read_text(encoding="utf-8")
    assert "lock_door(lid.b, false, 'well')) == false then r.lid_held = true else r.unlocked_lid = true end" in src


@test("B 06:34:14: \"1 citizen(s) are beyond the open cavern way\": the one in its dug tunnel is called up too, once")
def _():
    if g2.LuaRuntime is None:
        skip("lupa not installed")
    L, E, R = fw.rig()
    digger = dict(g2.HOME, id=77, name="Olin", x=40, y=40, z=15)           # no cavern tile
    fw.citizens(L, E, [g2.DWARF1, digger, g2.HOME])
    units = {E.G.units[i].id: E.G.units[i] for i in range(1, 4)}
    seen = []

    def beyond(d, shut):
        seen.append(shut)
        return L.table_from({"n": 2, "us": L.table_from([units[g2.DWARF1["id"]], units[77]])})
    E.G.mods["ai-cavern-way"] = L.table_from({"SITE_KEY": "x", "beyond": beyond})
    opts = g2.T(L, {"recall": True, "recall_only": True, "recall_ticks": 300})
    E.df["global"].cur_year_tick = 100
    r = E.seal_cavern("all caverns", g2.T(L, []), False, False, 1, 20, True, opts)
    assert r.ok and r.below == 2 and r.called_up == 2 and seen == [False], dict(r)
    assert E.G.recall.assigned[77] and not E.G.recall.assigned[g2.HOME["id"]]


@test("the cavern way's count hands over the citizens themselves")
def _():
    src = (ROOT / "lua" / "ai-cavern-way.lua").read_text(encoding="utf-8")
    assert "return {n = #us, first = first, us = us}" in src and len(src.encode()) < 60000


def swap_env(n):
    lua, env, added = I2.fill_env(n)
    act = re.search(r"function act_squad_swap\(a\).*?\nend\n", (ROOT / "lua" / "ai-bridge-actions-civic.lua")
                    .read_text(encoding="utf-8"), re.S).group()
    out: list = []

    def release(uid, dry, _txt):
        if not dry:
            out.append(uid)
        return lua.table_from({"ok": True, "name": "Domas"})
    env.release = release
    swap = lua.eval("""function(src, env, find)
        local e = setmetatable({whole_number = math.tointeger, txt = tostring,
            reject = function(m) return {ok = false, rejected = true, error = m} end,
            reqscript = function() return env end,
            df = {unit = {find = function() return {military = {squad_id = 202}} end}}}, {__index = _G})
        assert(load(src, 'swap', 't', e))()
        return e.act_squad_swap
    end""")(act, env, None)
    return lua, swap, out, added


@test("B 04:25:07: \"3 candidate(s), 0 tried\", all sent home lately: the soldier stays, refused with the reason")
def _():
    if g2.LuaRuntime is None:
        skip("lupa not installed")
    lua, swap, out, added = swap_env(3)
    r = swap(lua.table_from({"unit_id": 50, "avoid": lua.table_from([1, 2, 3])}))
    assert not r.ok and r.no_successor and "nobody to take the place" in r.error and "0 tried" in r.error, dict(r)
    assert out == [] and list(added.values()) == []
    r = swap(lua.table_from({"unit_id": 50, "avoid": lua.table_from([3]), "dry_run": True}))
    assert r.ok and out == [] and list(added.values()) == [], dict(r)
    r = swap(lua.table_from({"unit_id": 50, "avoid": lua.table_from([3])}))
    assert r.ok and r.filled.ok and out == [50] and list(added.values()) == [2], dict(r)      # 1 is the last farmer


@test("a swap refused for want of a successor is not booked as one (he could not be asked for again for a year)")
def _():
    s, p = copy.deepcopy(I2.BASE), Proposal("soldier_swap", {"type": "squad_swap", "unit_id": 50}, "x", 4)
    m = Memory()
    record([(p, {"ok": False, "rejected": True, "no_successor": True, "error": "nobody to take the place: x"})], s, m)
    assert "50" not in m.swapped
    record([(p, {"ok": False, "rejected": True, "error": "not in a squad"})], s, m)
    assert "50" in m.swapped


if __name__ == "__main__":
    finish()
