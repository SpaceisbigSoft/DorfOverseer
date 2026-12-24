"""(0.109.1) Tree felling and the anger of the wild: lua/ai-feat-tree.lua, brain/planner_tree.py.

    python tests/test_1091_tree_irritation.py
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402
import features  # noqa: E402
import metrics  # noqa: E402
import planner_tree as pt  # noqa: E402
import report  # noqa: E402
import timeline  # noqa: E402
from planner import Memory, PLANNER_CONFIG, note_cycle, plan  # noqa: E402
from planner_core import Proposal, abs_tick  # noqa: E402
from test_106_wood import state as wood_state  # noqa: E402

FORT_B = {"counter": 9345, "trees": 128, "min": 2000, "sens": 10000, "decay": 500, "savagery": 96, "chance": 73,
          "caverns": [{"layer": "Cavern1", "counter": 1200, "chance": 12}]}


def state(days=0, wood=None, **w):
    s = wood_state(days, **{"near_open": 0, "open": 0, **(wood or {})})
    s["wild"] = {**copy.deepcopy(FORT_B), **w}
    s["tools"] = {**(s.get("tools") or {}), "autochop": False}
    return s


def memory(years=2):
    m = Memory()
    m.chronicle = {"entries": [{"k": "founded", "y": 250 - years}]}
    return m


def run(s, m, **cfg):
    old = {k: PLANNER_CONFIG[k] for k in cfg}
    PLANNER_CONFIG.update(cfg)
    try:
        note_cycle(copy.deepcopy(s), m)
        return plan(copy.deepcopy(s), m)
    finally:
        PLANNER_CONFIG.update(old)


def kept(s, m, *actions, **cfg):
    """What the filter leaves of these proposals."""
    c = {**PLANNER_CONFIG, "tree_irritation_on": True, **cfg}
    m.ext.setdefault("tree", {})
    pt.note(s, m, c)
    props = [Proposal("x", a, "x", 3) for a in actions]
    pt.keep(s, features.context(s, m, c, {}, 7, {}), props, [])
    return [p.action for p in props]


FELL = {"type": "fell_near", "count": 3}
CHOP = {"type": "tool", "name": "autochop", "enabled": True}
MOOD, STUCK = {"type": "mood_fell", "limit": 2}, {"type": "gates_fell_tree", "unit_id": 5}


@test("the feature loads, the budget is off by default")
def _():
    features.load()
    assert "tree" in features.FEATURES and not features.ERRORS, features.ERRORS
    assert PLANNER_CONFIG["tree_irritation_on"] is False and PLANNER_CONFIG["tree_on"] is True


@test("off: autochop and fell_near as before, whatever the anger")
def _():
    p, _n = run(state(), memory())
    assert any(x.action == CHOP for x in p) and any(x.action["type"] == "fell_near" for x in p)


@test("on, at the minimum: no autochop, no fell_near; a mood's trees and a stuck climber's go on")
def _():
    s = state(counter=1950, chance=0)
    assert kept(s, memory(), FELL, CHOP, MOOD, STUCK) == [MOOD, STUCK]
    p, n = run(s, memory(), tree_irritation_on=True)
    assert not any(x.action == CHOP or x.action["type"] == "fell_near" for x in p)
    assert any("no more trees felled for now" in x for x in n), n
    s["tools"]["autochop"] = True
    p, _n = run(s, memory(), tree_irritation_on=True)
    assert [x.action["enabled"] for x in p if x.action.get("name") == "autochop"] == [False]


@test("on, with room: fell_near clipped to it, the marks standing taken off")
def _():
    assert kept(state(counter=1000), memory(), FELL) == [FELL]
    assert kept(state(counter=1500, wood={"near_open": 3}), memory(), FELL) == [{"type": "fell_near", "count": 2}]


@test("two thresholds and a week's hold: one new year's 500 frees 4-5 trees, not one at a time")
def _():
    m, day0 = memory(), 0
    assert kept(state(day0, counter=1950), m, FELL) == []
    assert kept(state(day0 + 20, counter=1750), m, FELL) == [], "2 fit: under the resume line"
    assert kept(state(day0 + 40, counter=1450), m, FELL) == [FELL]
    assert kept(state(day0 + 41, counter=1950), m, FELL) == [], "holding never waits"
    assert kept(state(day0 + 43, counter=1450), m, FELL) == [], "a flip back waits out the week"
    assert kept(state(day0 + 50, counter=1450), m, FELL) == [FELL]


@test("exempt: the first year, land that is not savage, a counter unread, a fort past saving")
def _():
    s = state(counter=1950)
    assert kept(s, memory(0), FELL, CHOP) == [FELL, CHOP]
    assert kept(s, Memory(), FELL) == [FELL], "age unknown: as before"
    assert kept(state(counter=1950, savagery=60), memory(), FELL) == [FELL]
    assert kept(state(counter=1950, savagery=None), memory(), FELL) == [FELL]
    assert kept(state(counter=None), memory(), FELL) == [FELL]
    m = memory()
    assert kept(state(), m, FELL, CHOP) == [FELL, CHOP], "9,345: no calm for ten years"
    assert kept(state(counter=6500), m, FELL, CHOP) == [FELL, CHOP], "between the lines: as it was"
    assert kept(state(counter=5900), m, FELL, CHOP) == []


@test("held: a caravan is asked for the logs that are short; a bigger ask stands; the plan's own list is not touched")
def _():
    deal = {"type": "trade_deal", "wants": [{"key": "CLOTH", "count": 3}]}
    got = kept(state(counter=1950), memory(), deal)[0]["wants"]
    assert got[0] == {"key": "CLOTH", "count": 3} and got[1]["key"] == "WOOD" and 20 <= got[1]["count"] <= 100, got
    assert len(deal["wants"]) == 1
    big = {"type": "trade_deal", "wants": [{"key": "WOOD", "count": 200}]}
    assert kept(state(counter=1950), memory(), big) == [big]
    assert kept(state(counter=0), memory(), deal) == [deal]


@test("the warning from 50%, until under 40%")
def _():
    m = memory()
    say = lambda c: any("tree felling has angered the wild: expect attacks" in x for x in run(state(chance=c), m)[1])
    assert [say(c) for c in (49, 50, 45, 39, 45, 73)] == [False, True, True, False, False, True]


@test("the evidence: a journal line a tree or new year, with what the formula leaves over")
def _():
    m = memory()
    m.ext["tree"] = {}
    c = PLANNER_CONFIG
    pt.note(state(), m, c)
    assert pt.journal(state(), m) == []
    pt.note(state(1, counter=9346), m, c)                              # one fish: no line of its own
    assert pt.journal(state(), m) == []
    pt.note(state(2, counter=9546, trees=130), m, c)
    line = pt.journal(state(), m)[0]
    assert (line["kind"], line["felled"], line["change"], line["other"], line["new_years"]) == ("wild", 2, 201, 1, 0), line
    s = state(2, counter=9046, trees=130)
    s["date"]["year"] += 1
    pt.note(s, m, c)
    line = pt.journal(s, m)[0]
    assert (line["felled"], line["new_years"], line["change"], line["other"]) == (0, 1, -500, 0), line
    pt.note(state(0), m, c)                                            # an older save
    assert pt.journal(state(), m) == [] and m.ext["tree"]["seen"]["trees"] == 128


@test("the timeline's, the metrics' row and the season report carry it; nothing read: blank, no line")
def _():
    s, m = state(), memory(7)
    row = timeline.row_for(s)
    assert (row["irritation"], row["irritation_chance"], row["trees_removed"]) == (9345, 73, 128)
    r = metrics.day_row(1, s, [])
    assert r["irritation"] == 9345 and set(r) == set(metrics.FIELDS)
    timeline.record(s, m)
    assert timeline.days(m)[-1]["irritation_chance"] == 73
    text = report.text_for(s, m, [], None)
    assert "**The wild:**" in text and "would be 9,300" in text and "Cavern1 1,200" in text, text
    for bad in ({}, {"error": "x"}, None):
        s["wild"] = bad
        assert timeline.row_for(s)["irritation"] is None and "The wild" not in report.text_for(s, m, [], None)
        run(s, memory(), tree_irritation_on=True)


@test("an old timeline (without the columns) keeps its days")
def _():
    m = Memory()
    old = [f for f in timeline.FIELDS if f not in ("irritation", "irritation_chance", "trees_removed")]
    m.timeline = {"fields": old, "days": [[84000 if f == "day" else 1 for f in old]], "seasons": [], "years": []}
    assert timeline.days(m)[0]["pop"] == 1 and timeline.days(m)[0]["irritation"] is None


need_lua()
from lupa.lua53 import LuaRuntime  # noqa: E402

GAME = r"""
df = {layer_type = {Surface = -1, Cavern1 = 0, Cavern2 = 1, Cavern3 = 2, MagmaSea = 3, [0] = 'Cavern1', [1] = 'Cavern2', [2] = 'Cavern3'},
  feature_init_subterranean_from_layerst = {is_instance = function(_, f) return f.sub == true end},
  global = {plotinfo = {site_id = 4, outdoor_irritation = 9345, trees_removed = 128,
      main = {custom_difficulty = {wild_irritate_min = 2000, wild_sens = 10000, wild_irritate_decay = 500}}},
    world = {map = {z_count = 100}, worldgen = {worldgen_parms = {levels_above_ground = 15}},
      features = {map_features = {[0] = {sub = true, start_depth = 0, feature = {irritation_level = 1250}},
        {sub = false}, {sub = true, start_depth = 1, feature = {irritation_level = 25000}}}}}}}
asked = 0
dfhack = {maps = {getTileBiomeRgn = function(_, _, z) asked = asked + 1 if z <= 80 then return 3, 4 end end,
  getRegionBiome = function(x, y) return {savagery = SAV or 96} end}}
ipairs = function(t) local i = t[0] ~= nil and -1 or 0 return function() i = i + 1 if t[i] ~= nil then return i, t[i] end end end
"""


def lua(before=""):
    L = LuaRuntime(unpack_returned_tuples=True)
    L.execute(before + GAME + (ROOT / "lua/ai-feat-tree.lua").read_text(encoding="utf-8"))
    return L


@test("lua: the counter, the settings, the savagery and DFHack's chance; the caverns' own")
def _():
    L = lua()
    r = L.globals().report()
    assert (r.counter, r.trees, r.min, r.sens, r.decay, r.savagery, r.chance) == (9345, 128, 2000, 10000, 500, 96, 73)
    assert [(c.layer, c.counter, c.chance) for c in r.caverns.values()] == [("Cavern1", 1250, 12), ("Cavern2", 25000, 100)]
    n = L.globals().asked
    L.globals().report()
    assert L.globals().asked == n, "the land is read once"
    for counter, chance in ((1999, 0), (2000, 0), (2100, 1), (17224, 100)):
        L.execute(f"df.global.plotinfo.outdoor_irritation = {counter}")
        assert L.globals().report().chance == chance
    assert lua("SAV = 65 ").globals().report().chance == 0


@test("lua: nothing readable is no error and no number")
def _():
    L = lua()
    L.execute("df.global = {} dfhack.maps = nil SAVAGERY = nil")
    r = L.globals().report()
    assert r.counter is None and r.chance is None and r.caverns is None
    L.execute("df.global = {plotinfo = {outdoor_irritation = 5000}}")
    r = L.globals().report()
    assert r.counter == 5000 and r.chance is None


if __name__ == "__main__":
    finish()
