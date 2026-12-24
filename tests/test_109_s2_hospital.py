"""0.109 s2: a hospital gets whole. Six forts of 5 Dec 2026 (62 reports with a hospital, trimmed in
fixtures/f109/hospital_dec5.json): each made one bag of plaster of the five wanted and never another.

    python tests/test_109_s2_hospital.py
"""

from __future__ import annotations

import copy
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import finish, need_lua, test  # noqa: E402
sys.path.insert(0, str(ROOT / "brain"))
import hospital_lacks  # noqa: E402
from planner import PLANNER_CONFIG, Memory  # noqa: E402
from planner_industry import _kiln_rules, _soap_rule, _supply_rules  # noqa: E402

ROWS = json.loads((ROOT / "tests/fixtures/f109/hospital_dec5.json").read_text(encoding="utf-8"))
OFF = dict(PLANNER_CONFIG, hospital_whole_on=False)
UNIT = {"powder": 150, "soap": 150}


def state(row: dict) -> dict:
    s = json.loads((ROOT / "tests/fixtures/test_fort.json").read_text(encoding="utf-8"))
    s["orders"] = []
    s["projects"] = {"open": []}
    s["supplies"].update(copy.deepcopy(row["supplies"]))
    s["buildings"].setdefault("furnaces", {}).update(Kiln=row["kiln"], WoodFurnace=1)
    s["buildings"].setdefault("workshops", {}).update(Ashery=1, SoapMaker=1, Kitchen=1)
    s["stocks"]["wood"] = 500
    s["health"] = {"infected": 0, "patients": []}
    s["locations"] = {"count": {"HOSPITAL": 1}, "total": 1, "list": [
        {"id": 3, "type": "HOSPITAL", "have": dict(row["have"]), "want": dict(row["want"])}]}
    return s


def orders(rule, s, cfg=PLANNER_CONFIG) -> dict:
    props, notes = [], []
    if rule is _soap_rule:
        rule(s, cfg, props, notes, notes.append, Memory())
    elif rule is _supply_rules:
        rule(s, 40, cfg, props, notes)
    else:
        rule(s, cfg, props, notes)
    return {p.action["recipe"]: p.action["amount"] for p in props if p.action.get("type") == "work_order"}


def row(fort, report):
    return copy.deepcopy(next(r for r in ROWS if (r["fort"], r["report"]) == (fort, report)))


@test("plaster: every real report with one bag stored, a kiln, a bag and fuel asks for more; the old rule never")
def _():
    n = 0
    for r in ROWS:
        sup = r["supplies"]
        if not (r["kiln"] and sup["plaster"]):
            continue
        s = state(r)
        assert "make_plaster_powder" not in orders(_kiln_rules, s, OFF), r
        got = orders(_kiln_rules, s).get("make_plaster_powder")
        if sup["empty_bags"] and sup["fuel"]:
            n += 1
            assert got and 1 <= got <= 4 and got <= sup["empty_bags"] and got <= sup["fuel"], (r, got)
        else:
            assert got is None, r
    assert n == 28, n


@test("plaster: made and carried in, the hospital is whole in a few orders, then nothing more; bags on their way count")
def _():
    r = row("DF-AI-C", "254-spring")                  # 150 of 750, 8 bags, 25 fuel
    s = state(r)
    sup, have = s["supplies"], s["locations"]["list"][0]["have"]
    made = []
    for _ in range(10):
        n = orders(_kiln_rules, s).get("make_plaster_powder")
        if not n:
            break
        made.append(n)
        sup["plaster"] += n                           # burnt, still at the kiln
        sup["empty_bags"] -= n
        left = orders(_kiln_rules, s).get("make_plaster_powder", 0)
        assert sum(made) + left <= 4, (made, left)
        have["powder"] += n * 150                     # carried in
    assert sum(made) == 4 and have["powder"] == 750, (made, have)
    assert not orders(_kiln_rules, s)


@test("a part-used bag: the bridge's own count of the hospital's bags keeps it from reading as one on its way")
def _():
    s = state(row("DF-AI-C", "254-spring"))
    s["locations"]["list"][0]["have"]["powder"] = 600   # three whole bags, two of 75
    s["supplies"]["plaster"] = 5
    s["supplies"]["hospital"]["plaster"] = 5
    assert hospital_lacks.lacks(s, s["locations"]["list"][0], "powder") == 1
    assert orders(_kiln_rules, s) == {"make_plaster_powder": 1}


@test("soap: the hospital's bars are in the fort's count already (F's 4 and 5 bars, 696 of 750)")
def _():
    for report in ("254-winter", "255-spring"):
        s = state(row("DF-AI-F", report))
        s["supplies"].update(lye=1, tallow=4)
        assert not orders(_soap_rule, s, OFF), report
        assert orders(_soap_rule, s) == {"make_soap_from_tallow": 1}, (report, orders(_soap_rule, s))
    for n, prio in ((4, 7), (2, 3)):                   # wounds festering: a top-up is no alarm, two bars are
        s = state(row("DF-AI-F", "254-winter"))
        s["supplies"].update(lye=1, soap=n)
        s["locations"]["list"][0]["have"]["soap"] = n * 150
        s["health"]["infected"] = 3
        props = []
        _soap_rule(s, PLANNER_CONFIG, props, [], [].append, Memory())
        assert [p.priority for p in props if p.rule == "soap"] == [prio], props
        assert any(p.rule == "fat_ban" for p in props) == (n == 2), props
    s = state(row("DF-AI-B", "254-spring"))           # five whole bars: enough
    s["supplies"]["lye"] = 1
    assert not orders(_soap_rule, s)
    s = state(row("DF-AI-D", "253-spring"))           # four bars being carried in: DF's count has them, `soap` reads 0
    s["supplies"]["lye"] = 9
    assert orders(_soap_rule, s) == {"make_soap_from_tallow": 1}


def soap(have, infected, ban=False, shops=(), **sup):
    s = state(row("DF-AI-F", "254-winter"))
    s["supplies"].update(dict(dict(soap=have, tallow=0, fat=0, lye=0, ash=0, buckets=5), **sup))
    s["locations"]["list"][0]["have"]["soap"] = have * 150
    s["health"]["infected"] = infected
    for w in shops:
        s["buildings"]["workshops"].pop(w, None)
    m, props = Memory(), []
    m.fat_ban = ban
    _soap_rule(s, PLANNER_CONFIG, props, [], [].append, m)
    return props


@test("review: a soap top-up is never urgent, by the workshops or the rush; the fat ban ends with the alarm")
def _():
    n = PLANNER_CONFIG["soap_rush_infected"]
    keep = max(5, min(PLANNER_CONFIG["soap_keep_max"], -(-n // PLANNER_CONFIG["infected_per_soap"])))
    top = soap(keep - 1, n, fat=5, ash=5)
    assert top and all(p.priority == 7 and p.rule == "soap" for p in top), top
    assert any(p.rule == "soap_rush" for p in soap(1, n, fat=5, ash=5))
    top = soap(4, 3, shops=["SoapMaker"], tallow=4)
    assert len(top) == 1 and top[0].priority == 7 and "urgent" not in top[0].action, top
    assert soap(1, 3, shops=["SoapMaker"], tallow=4)[-1].action.get("urgent") is True
    assert [p.action for p in soap(3, 3, ban=True)] == [{"type": "kitchen_fat", "ban": False}]


@test("review: a part-used bar is topped up from lye and tallow at hand with no wood furnace standing")
def _():
    s = state(row("DF-AI-F", "255-spring"))            # 5 bars, 696 of 750
    s["supplies"].update(lye=1, tallow=4)
    s["buildings"]["furnaces"].pop("WoodFurnace")
    assert orders(_soap_rule, s) == {"make_soap_from_tallow": 1}
    s["supplies"]["lye"] = 0
    assert not orders(_soap_rule, s)


@test("review: the hospital's further bags don't hold the library's paper back, queued or not")
def _():
    import planner_industry_stone as st
    s = state(row("DF-AI-C", "254-spring"))
    s["buildings"]["workshops"].update(Tanners=1, Ashery=1, Craftsdwarfs=1)
    s["supplies"].update(milk_of_lime=2, hides=3, sheets=0, blank_quires=0, quicklime=0, calcium_carbonate=0)
    s["locations"]["list"].append({"id": 2, "type": "LIBRARY", "have": {"paper": 0}, "want": {"paper": 10}})
    assert orders(_kiln_rules, s) == {"make_parchment": 2}
    old = st.queued
    st.queued = lambda s_, recipes, *a: 3 if "make_plaster_powder" in recipes else 0
    try:
        assert orders(_kiln_rules, s) == {"make_parchment": 2}
        s["supplies"]["hides"] = 0                      # the paper waits
        assert not orders(_kiln_rules, s)
    finally:
        st.queued = old
    assert list(orders(_kiln_rules, s)) == ["make_plaster_powder"]


@test("review: a bag where no citizen can walk is not on its way")
def _():
    s = state(row("DF-AI-C", "254-spring"))
    s["locations"]["list"][0]["have"]["powder"] = 600
    s["supplies"]["plaster"] = 5
    assert not orders(_kiln_rules, s)
    s["supplies"]["hospital"].update(plaster=4, cut_off={"plaster": 1, "soap": 0})
    assert orders(_kiln_rules, s) == {"make_plaster_powder": 1}


@test("soap: 24 wounds festering, 2 of 4 bars in the hospital, 8 wanted (Enxah, winter y73): still an alarm, the tallow kept from the cooks")
def _():
    from digest import normalize
    s = normalize(json.loads((ROOT / "tests/fixtures/real/enxah-0.104.52-y73-winter.json").read_text(encoding="utf-8")))
    assert (s["supplies"]["soap"], s["health"]["infected"]) == (4, 24)
    for cfg in (PLANNER_CONFIG, OFF):
        props = []
        _soap_rule(s, cfg, props, [], [].append, Memory())
        assert [p.action["ban"] for p in props if p.rule == "fat_ban"] == [True], props
        assert [p.priority for p in props if p.rule == "soap"] == [3], props


@test("splints: a new hospital nobody has filled yet (B, spring 253: 26 lie ready, 0 of 5 inside) wants no more")
def _():
    s = state(row("DF-AI-B", "253-spring"))
    assert orders(_supply_rules, s, OFF).get("wooden_splint") == 5
    assert "wooden_splint" not in orders(_supply_rules, s)
    s["supplies"].update(splints=3, crutches=20)       # three elsewhere: five more all the same
    assert orders(_supply_rules, s).get("wooden_splint") == 5
    s["locations"]["list"][0]["have"]["splints"] = 3   # (0.104.138) in use elsewhere, 3 of 5 kept: 2 more
    s["supplies"]["splints"] = 6
    assert orders(_supply_rules, s).get("wooden_splint") == 2


@test("bridge: get_supplies counts the hospital's own plaster bags and soap apart, the fort's totals as before")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    harness = re.search(r'HARNESS = r"""(.*?)"""', (ROOT / "tests/test_hygiene_bridge.py").read_text(encoding="utf-8"),
                        re.S).group(1)
    H = lua.execute(harness, (ROOT / "lua/ai-bridge.lua").read_text(encoding="utf-8"), str(ROOT / "lua"))
    r = lua.execute("""local env, H = ...
      local d, df = H.dfhack, H.df
      local ids = {}
      df.items_other_id = setmetatable({}, {__index = function(_, k) return k end})
      local chest, pile, bag_h, bag_f = {id = 50}, {id = 51}, {id = 52, up = 50}, {id = 53, up = 51}
      bag_h.box, bag_f.box = chest, pile
      local hosp = {getType = function() return 1 end, getContents = function() return {building_ids = {9}} end}
      df.abstract_building_type = {[1] = 'HOSPITAL'}
      d.world.getCurrentSite = function() return {buildings = {hosp}} end
      d.matinfo = {decode = function(it) return {getToken = function() return it.tok end,
                                                 material = {flags = {}, reaction_product = {id = {}}}} end}
      d.items = {getContainer = function(it) return it.box end,
                 getHolderBuilding = function(c) return c == chest and {centerx = 1, centery = 1, z = 1}
                                                    or c == pile and {centerx = 2, centery = 2, z = 1} or nil end}
      d.buildings = {findCivzonesAt = function(p) return p.x == 1 and {{id = 9}} or {{id = 4}} end}
      env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
      local function item(tok, box) return {tok = tok, box = box, flags = {}, getStackSize = function() return 1 end} end
      local other = setmetatable({
        POWDER_MISC = {item('INORGANIC:PLASTER', bag_h), item('INORGANIC:PLASTER', bag_f)},
        BAR = {item('CREATURE:COW:SOAP', chest), item('CREATURE:COW:SOAP', chest), item('CREATURE:COW:SOAP', pile)},
      }, {__index = function() return {} end})
      df.global.world = {items = {other = other}}
      env.citizen_walk_groups = function() return {[1] = true} end
      d.items.getPosition = function(it) return (it.box == pile or it.box == bag_f) and 7 or 8, 1, 1 end
      d.maps = {getWalkableGroup = function(p) return p.x == 7 and 2 or 0 end}     -- the pile: behind a shut gate
      local o = env.get_supplies()
      return o.plaster, o.soap, o.hospital.plaster, o.hospital.soap, o.hospital.cut_off.plaster, o.hospital.cut_off.soap
    """, H.module(), H)
    assert tuple(r) == (2, 3, 1, 2, 1, 1), r


if __name__ == "__main__":
    finish()
