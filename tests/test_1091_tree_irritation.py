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
    s["supplies"]["wood_reach"] = 7                      # (short, and more than tree_crisis_logs)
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


@test("the feature loads, the budget is on with package 1.11 (0.110)")
def _():
    features.load()
    assert "tree" in features.FEATURES and not features.ERRORS, features.ERRORS
    assert PLANNER_CONFIG["tree_irritation_on"] is True and PLANNER_CONFIG["tree_on"] is True


@test("off: autochop and fell_near as before, whatever the anger")
def _():
    for off in ("arrivals_birds_on", "tree_irritation_on"):
        p, _n = run(state(), memory(), **{off: False})
        assert any(x.action == CHOP for x in p) and any(x.action["type"] == "fell_near" for x in p), off


def spent(s, m, n, **cfg):
    """The year's budget begun `n` trees ago."""
    c = {**PLANNER_CONFIG, **cfg}
    first = copy.deepcopy(s)
    first["wild"]["trees"] -= n
    m.ext.setdefault("tree", {})
    pt.note(first, m, c)
    return m


@test("the year's trees down: no autochop, no fell_near; a mood's trees and a stuck climber's go on")
def _():
    s = state(counter=1950, chance=0)
    assert kept(s, spent(s, memory(), 5), FELL, CHOP, MOOD, STUCK) == [MOOD, STUCK]
    p, n = run(s, spent(s, memory(), 5))
    assert not any(x.action == CHOP or x.action["type"] == "fell_near" for x in p)
    assert any("no more trees felled for now: 5 of the year's 5 are down" in x for x in n), n
    s["tools"]["autochop"] = True
    p, _n = run(s, spent(s, memory(), 5))
    assert [x.action["enabled"] for x in p if x.action.get("name") == "autochop"] == [False]


@test("by the year: 14 trees at first; later the new year's 500 and half the room; at the minimum 3; past saving 5; clipped, "
      "the marks standing taken off")
def _():
    may = lambda s, m: (kept(s, m), m.ext["tree"]["year"]["may"], pt.allowance(s, m, PLANNER_CONFIG))[1:]  # noqa: E731
    assert may(state(counter=0, trees=0), memory(0)) == (14, 14) and may(state(counter=0, trees=0), Memory()) == (14, 14)
    assert may(state(counter=900), memory()) == (10, 10)                     # five and half of eleven
    assert may(state(counter=1500), memory()) == (7, 5)                      # never past the minimum
    assert may(state(counter=1950), memory())[1] == 3 and may(state(counter=4000), memory())[1] == 3
    assert may(state(), memory()) == (5, 5)                                  # 9,345
    assert may(state(counter=19626, trees=260), memory(8)) == (5, 5)
    s = state(counter=1500, wood={"near_open": 3})
    assert kept(s, memory(), FELL) == [] or kept(s, memory(), FELL)[0]["count"] == 2


@test("seven years on the budget from the first: under 2,000 all the while; the four forts stood at 8,025 to 17,224")
def _():
    m, counter, trees = memory(0), 0, 0
    for year in range(8):
        s = state(counter=counter, trees=trees)
        s["date"]["year"] += year
        kept(s, m)
        n = pt.allowance(s, m, PLANNER_CONFIG)
        assert n >= 3, (year, n)
        counter, trees = counter + 100 * n, trees + n
        assert counter <= 2300, (year, counter)
        counter = max(0, counter - 500)
    assert 45 <= trees <= 70, trees


@test("a fort with five logs left gets two trees more a week, four a year at most, held or not")
def _():
    m = spent(state(), memory(), 5)
    dry = lambda d, **w: (lambda s: (s["supplies"].__setitem__("wood_reach", 4), s)[1])(state(d, **w))  # noqa: E731
    assert kept(state(1), m, FELL) == [], "seven logs: held"
    assert kept(dry(2), m, FELL) == [{"type": "fell_near", "count": 2}]
    assert kept(dry(3, trees=130), m, FELL) == []
    assert kept(dry(10, trees=130), m, FELL) == [{"type": "fell_near", "count": 2}]
    assert kept(dry(30, trees=132), m, FELL) == []


@test("exempt: land that is not savage, a counter unread, no way to mark a tree near the fort")
def _():
    assert kept(state(counter=1950, savagery=60), memory(), FELL) == [FELL]
    assert kept(state(counter=1950, savagery=None), memory(), FELL) == [FELL]
    assert kept(state(counter=None), memory(), FELL) == [FELL]
    s = state()
    s["wood"] = {"error": "x"}
    assert kept(s, memory(), CHOP) == [CHOP]


@test("a caravan is asked for the logs that are short, held or not; a bigger ask stands; the plan's own list is not touched")
def _():
    deal = {"type": "trade_deal", "wants": [{"key": "CLOTH", "count": 3}]}
    for counter in (0, 1950, 19626):
        got = kept(state(counter=counter), memory(), deal)[0]["wants"]
        assert got[0] == {"key": "CLOTH", "count": 3} and got[1]["key"] == "WOOD" and 20 <= got[1]["count"] <= 100, got
    assert len(deal["wants"]) == 1
    big = {"type": "trade_deal", "wants": [{"key": "WOOD", "count": 200}]}
    assert kept(state(counter=1950), memory(), big) == [big]
    full = state(counter=1950)
    full["supplies"]["wood_reach"] = 500
    assert kept(full, memory(), deal) == [deal]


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
