"""(0.118y) Idle-crafting with the shops full: fort B, 257-259 (run 134249-7364), all 8 Craftsdwarf's workshops marked for it,
MakeCrafts jobs in every season's state with no order for crafts, 286 to 464 goods lying in the shops.

    python tests/test_118y_idlecraft_brake.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "brain"))
from harness import test, finish
import test_idle_crafting as IC
from planner_care_effect import kind_of
from planner_core import PLANNER_CONFIG
from features import f_stores
import planner_society as PS
import planner_tantrums as PT

CFG = {**PLANNER_CONFIG, **f_stores.FEATURE["config"]}


def fort(goods=464, distracted=41, badly=12, soldiers=12, sell=500, trade=0, held=None, since=None, shops=8, n=None, used=45, **k):
    ic = {"enabled": True, "workshops": n if n is not None else held or shops}
    ic.update({x: v for x, v in (("held", held), ("since", since)) if v is not None})
    return {"needs": {"needs": {"CraftObject": {"have": 89, "distracted": distracted, "badly": badly, "badly_soldiers": soldiers}},
                      "idle_crafting": ic, "craft_shops": shops},
            "logistics": {"storage": {"finished_goods": {"in_workshops": goods, "used": used, "tiles": 81}}},
            "trade": {"goods": sell}, "settings": {"traits": {"trade": trade}}, "dwarves": {"total": 93},
            "buildings": {"workshops": {"Craftsdwarfs": shops}},
            "date": {"year": 259, "tick": 1200}, "orders": [], "stocks": {}, **k}


def asked(s, **cfg):
    out: list = []
    for _where, r in f_stores.FEATURE["rules"]:
        if _where == "needs":
            r(s, SimpleNamespace(cfg={**CFG, **cfg}, memory=None, now=0), out, [])
    return [p.action.get("shops", "all") for p in out if p.action["type"] == "idle_crafting"]


@test("fort B's eight shops: as few as the need asks while the goods lie there, never none")
def _():
    assert asked(fort()) == [4]                                             # 41 distracted, the badly ones all soldiers
    assert asked(fort(distracted=14, badly=7, soldiers=7)) == [2]
    assert asked(fort(distracted=14, badly=12, soldiers=0)) == [3]          # civilians badly so
    assert asked(fort(distracted=0, badly=0, soldiers=0)) == [1]
    assert asked(fort(goods=70)) == [] and asked(fort(goods=70, used=78)) == [4]      # (the piles full)
    assert asked(fort(shops=1)) == [] and asked(fort(sell=10)) == []


@test("two lines and a hold: it neither lets go between them nor within four weeks, but gives a shop more after one")
def _():
    assert asked(fort(held=4, since=30, goods=80)) == [] and asked(fort(held=4, since=30, goods=50)) == ["all"]
    assert asked(fort(held=4, since=27, goods=50)) == [] and asked(fort(since=27)) == [] and asked(fort(since=28)) == [4]
    assert asked(fort(held=2, since=6)) == [] and asked(fort(held=2, since=7)) == [4]
    assert asked(fort(held=4, since=27, distracted=14)) == [] and asked(fort(held=4, since=28, distracted=14)) == [2]
    assert asked(fort(held=4, since=1, n=3)) == [4]                         # one was taken down


@test("a Merchant city holds twice the goods before the brake; unread, nothing; switched off, it lets go")
def _():
    assert asked(fort(goods=150)) == [4] and asked(fort(goods=150, trade=90)) == [] and asked(fort(goods=200, trade=90)) == [4]
    assert asked(fort(_errors={"logistics": "x"})) == [] and asked(fort(held=4, since=99, goods=0, _errors={"needs": "x"})) == []
    assert asked(fort(held=4, since=1), stores_idle_on=False) == ["all"] and asked(fort(), stores_idle_on=False) == []
    out: list = []
    f_stores.FEATURE["off"](fort(held=4, since=1), SimpleNamespace(cfg={**CFG, "stores_on": False}, memory=None, now=0), out, [])
    assert [p.action for p in out] == [{"type": "idle_crafting"}], out


@test("while it holds, no other rule opens every shop again or builds more; and the brake is not judged as care")
def _():
    s = fort(held=4, since=3, distracted=70)
    for held, want in ((None, True), (4, False)):
        s["needs"]["idle_crafting"]["held"] = held
        out: list = []
        PS._needs_rules(s, CFG, out)
        assert ("idle_crafting" in [p.action["type"] for p in out]) is want, (held, out)
        assert bool(PT.chronic_need_actions(s, CFG, {"id": 9, "unmet": ["CraftObject"]})) is want
    assert kind_of({"type": "idle_crafting", "shops": 4}) is None and kind_of({"type": "idle_crafting"}) == "idle_crafting"


def world():
    lua = IC.LuaRuntime(unpack_returned_tuples=True)
    env = lua.execute(IC.FAKE, IC.SRC)
    lua.execute("""local env = ...
        local list = env.df.global.world.buildings.other.WORKSHOP_ANY
        for i, n in ipairs({0, 0, 60, 5, 20, 1}) do
            local id = 9 + i
            if not list[i] then list[i] = {id = id, type = 5, profile = {permitted_workers = {}}, getType = list[1].getType,
                getBuildStage = list[1].getBuildStage, getMaxBuildStage = list[1].getMaxBuildStage} end
            list[i].contained_items = {}
            for k = 1, n do list[i].contained_items[k] = k end
            list[i].profile.links = {take_from_pile = {}}
        end
        list[6].profile.links.take_from_pile = {1}
        env.df.building = {find = function(id) for _, b in ipairs(list) do if b.id == id then return b end end end}
        env.df.global.cur_year, env.df.global.cur_year_tick = 257, 1200""", env)
    return lua, env


def marked(env):
    return sorted(env.SAVED["idle-crafting"].allowed)


@test("the bridge: marked in so many shops, those with the least in them, the need's mild cases left out; and all of it back")
def _():
    lua, env = world()
    assert env.idle_crafting(False).ok and marked(env) == ["12", "13", "14", "15"]
    env.SAVED["idle-crafting"].thresholds = lua.table(10000, 1000, 500)
    assert env.idle_crafting(True, 2).dry_run and len(marked(env)) == 4
    r = env.idle_crafting(False, 2)
    assert r.ok and r.workshops == 2 and marked(env) == ["13", "14"], marked(env)
    assert list(env.SAVED["idle-crafting"].thresholds.values()) == [10000, 1000, 1000]        # (the tool's own list keeps its length)
    lua.execute("local env = ...; env.df.global.cur_year_tick = 1200 * 9", env)
    st = env.idle_crafting_status()
    assert (st.enabled, st.workshops, st.held, st.since) == (True, 2, 2, 8), dict(st)
    assert env.idle_crafting(False, 2).rejected and env.idle_crafting(False, 3).ok and marked(env) == ["12", "13", "14"]
    assert env.idle_crafting(False).ok and marked(env) == ["12", "13", "14", "15"]
    assert list(env.SAVED["idle-crafting"].thresholds.values()) == [10000, 1000, 500]
    st = env.idle_crafting_status()
    assert st.held is None and st.since == 0 and not env.idle_crafting(False).ok


@test("the bridge: a brake that did not start leaves the shops as they were; thresholds the player set since stay")
def _():
    lua, env = world()
    assert env.idle_crafting(False).ok
    lua.execute("local env = ...; H = env.dfhack.onStateChange['idle-crafting']; env.dfhack.onStateChange['idle-crafting'] = function() error('boom') end", env)
    assert not env.idle_crafting(False, 1).ok and len(marked(env)) == 4 and env.idle_crafting_status().held is None
    lua.execute("local env = ...; env.dfhack.onStateChange['idle-crafting'] = H", env)
    assert env.idle_crafting(False, 1).ok
    env.SAVED["idle-crafting"].thresholds = lua.table(5000)
    assert env.idle_crafting(False).ok and list(env.SAVED["idle-crafting"].thresholds.values()) == [5000]


if __name__ == "__main__":
    finish()
