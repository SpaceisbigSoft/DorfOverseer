"""(0.119 x-yearone) In a fort's first year rooms and goods to sell come before the metal level (brain/planner_metal_later.py).

    python tests/test_119_yearone_metal_later.py          (plays four first years on the model: about half a minute)

The Deep mine of 27 Dec 2026 (scn-20261227163719-99de) asked for wood furnace, smelter and forge on day 70 with seven dwarves, met its first
autumn caravan with 8,300 of wealth and five of twelve without a room, and stayed at 25 dwarves after two years.
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, test  # noqa: E402
import planner  # noqa: E402
import features  # noqa: E402

features.load()
import design_rules  # noqa: E402
import planner_capacity as CAP  # noqa: E402
import planner_metal_later as ML  # noqa: E402
import scenario_switches  # noqa: E402
import type_years as TY  # noqa: E402
from planner import Memory, plan  # noqa: E402
from planner_core import PLANNER_CONFIG as C, Proposal  # noqa: E402

DAY = 1200
TRIO = {"Smelter", "MetalsmithsForge"}


def fort(day: int = 100, name: str = "Deep mine", **traits) -> dict:
    """A real fort's first summer (seven dwarves, ore and wood in reach, no furnace), its basic benches standing."""
    s = json.loads((ROOT / "tests/fixtures/f116/found-250-summer.json").read_text(encoding="utf-8"))
    s["date"]["tick"] = day * DAY + 10
    s.setdefault("settings", {})["traits"] = dict(design_rules.PRESET_SLIDERS[name], **traits)
    s["buildings"]["workshops"] = {k: 1 for k in ("Still", "Kitchen", "Carpenters", "Masons", "Craftsdwarfs", "Butchers", "Mechanics")}
    s["buildings"]["furnaces"] = {}
    s["buildings"]["other"].update(Bed=3, FarmPlot=3)
    s["projects"].update(open=[], max_open=2)
    s["homes"].update(adults_roomless=0)
    s["trade"].update(goods=0, at_depot=0, home_caravan="gone", caravans=[], depot=True)
    s["others_on_map"].update(threats=[], threats_that_can_reach_dwarves=0)
    s["civ_alert"] = False
    s["supplies"]["wood_reach"] = 60
    s["labor"].update(picks=3, soldier_picks=0, built_picks=0)
    s["military"].setdefault("gear", {}).update(on_duty=0, armed=0, spare={"weapons": 2})
    s["wood"] = {"axes": {"all": 2}}
    return s


def ready(s: dict) -> dict:
    s["buildings"]["other"]["Bed"] = 9
    s["trade"]["goods"] = 40
    return s


def look(m, s) -> str:
    """One cycle's decision: why the metal level waits, "" when it may begin."""
    ML.note(s, m, C)
    return ML.waits(s, m, C)


def asked(s, m) -> set:
    """The metal shops a whole cycle asks for, and the vein."""
    planner.note_cycle(s, m)
    out = set()
    for p in plan(copy.deepcopy(s), m)[0]:
        out |= TRIO & set(p.action.get("shops") or []) | ({"vein"} if p.rule == "ore" else set())
    return out


@test("day 70, seven dwarves, three beds, no goods: no smelter, no forge, no vein is asked for, with a reason; switched off, all as before")
def _():
    s, m = fort(70), Memory()
    assert not asked(s, m)
    why = ML.waits(s, m, C)
    assert "3 beds for 7 dwarves" in why and "0 of 30 goods" in why, why
    assert any(str(n).startswith("the metal level waits") for n in plan(copy.deepcopy(s), m)[1])
    assert not [w for w in CAP.wants(s, C, m) if w.shop in TRIO]            # (nor does it count as a bench long overdue)
    C["metal_later_on"] = False
    try:
        assert TRIO <= asked(s, Memory()) and TRIO <= asked(s, m)           # (also with a wait still in its book)
    finally:
        C["metal_later_on"] = True


@test("rooms for all and goods in store let it begin after three days, for good; goods at the line do not make it flicker")
def _():
    m = Memory()
    assert look(m, fort(100))
    half = ready(fort(101))
    half["trade"]["goods"] = 10
    assert "10 of 30 goods" in look(m, half)
    assert look(m, ready(fort(102)))
    dip = ready(fort(104))
    dip["trade"]["goods"] = 25                                              # (under the 30 that count, over the 20 that keep)
    assert look(m, dip)
    assert not look(m, ready(fort(105)))
    assert not look(m, fort(120)) and TRIO <= asked(fort(121), m)           # (a wave comes, beds are short again: it stays begun)
    m = Memory()
    look(m, ready(fort(100)))
    look(m, fort(102))                                                      # (a bed short: the days begin anew)
    assert look(m, ready(fort(104))) and look(m, ready(fort(106))) and not look(m, ready(fort(107)))


@test("the first autumn caravan leaves: it begins; one of spring, or none seen yet, says nothing")
def _():
    m, here = Memory(), fort(60)
    here["trade"]["home_caravan"] = "here"
    assert look(m, here) and look(m, fort(100)) and look(m, fort(180))
    here = fort(190)
    here["trade"]["home_caravan"] = "here"
    assert look(m, here) and look(m, here) and not look(m, fort(204)) and "caravan" in m.ext["firstyear"]["metal"]["open"]


@test("never for ever: 1 Timber at the latest, not in a second year, not in a grown fort, and unread reports hold nothing longer")
def _():
    m = Memory()
    assert look(m, fort(223)) and not look(m, fort(224))
    blind = fort(224)
    blind["_errors"] = {k: "?" for k in ("buildings", "projects", "dwarves", "trade", "military", "labor", "others_on_map", "homes")}
    m = Memory()
    look(m, fort(100))
    assert not look(m, blind)
    m = Memory()
    assert look(m, fort(100)) and ML.waits(fort(103), m, C) and not ML.waits(fort(104), m, C)      # (note() failed since: no word stands for ever)
    m = Memory()
    m.chronicle = {"entries": [{"k": "founded", "y": 249}]}
    assert not look(m, fort(100))
    grown = fort(100)
    grown["dwarves"]["total"] = 60
    assert not look(Memory(), grown)


@test("an older save loaded: what was decided later is forgotten")
def _():
    m = Memory()
    look(m, fort(100))
    assert not look(m, fort(230)) and look(m, fort(100))


@test("a siege, a great beast, an enemy in reach for two days, soldiers with empty hands, no pick, no axe: it does not wait, nor for two weeks after")
def _():
    def with_(way, change, day=100):
        s = fort(day)
        s[way].update(change)
        return s
    for way, change in (("others_on_map", {"threats": [{"invader": True, "can_reach_dwarves": False}]}),
                        ("others_on_map", {"threats": [{"great_danger": True}]}), ("labor", {"picks": 0}), ("wood", {"axes": {"all": 0}})):
        m = Memory()
        assert look(m, fort(99)) and not look(m, with_(way, change)), (way, change)
        assert not look(m, fort(113)) and look(m, fort(114)), (way, change)
    s, m = fort(100), Memory()
    s["military"]["gear"].update(on_duty=2, armed=1, spare={"weapons": 0})
    assert not look(m, s)
    s["military"]["gear"]["spare"] = {"weapons": 1}                         # (an axe lies there for him)
    assert look(Memory(), s)
    m, near = Memory(), {"threats": [{"name": "Deer"}], "threats_that_can_reach_dwarves": 1}
    deer = with_("others_on_map", near, 140)
    deer["civ_alert"] = True
    assert look(m, deer) and look(m, fort(141)) and look(m, with_("others_on_map", near, 142))
    assert not look(m, with_("others_on_map", near, 144))


@test("a War-hold's forge is asked for as early as before; a Deep mine's waits, and so does a hermit's, for its rooms alone")
def _():
    s, m = fort(70, "War-hold"), Memory()
    assert TRIO <= asked(s, m) and not ML.waits(s, m, C)
    assert not asked(fort(70), Memory())
    s, m = fort(100, "Hermit hold"), Memory()
    assert "goods" not in look(m, s).split("(")[1].split(")")[0]
    s["buildings"]["other"]["Bed"] = 7
    look(m, s)
    s["date"]["tick"] += 3 * DAY
    assert not look(m, s)


@test("the filter: the other shops of a level go on, a mood's shop and a wood furnace by itself too; gems are still mined")
def _():
    m = Memory()
    s = fort(100)
    look(m, s)

    def left(rule, action):
        props = [Proposal(rule, action, "why", 5)]
        ML.sweep(s, m, C, props, [])
        return [p.action.get("shops") or p.action.get("kind") or p.action.get("metal") for p in props]

    def level(*shops, **more):
        return {"type": "start_project", "kind": "workshops", "shops": list(shops), **more}
    assert left("build", level("Masons", "Smelter")) == [["Masons"]]
    assert left("arms_forge", level("WoodFurnace", "Smelter", "MetalsmithsForge")) == []
    assert left("mood_reserve", level("WoodFurnace", "Jewelers", "Smelter")) == [["Jewelers"]]
    assert left("kiln", level("WoodFurnace")) == [["WoodFurnace"]] and left("mood", level("Smelter")) == [["Smelter"]]
    assert left("bottleneck", {"type": "place_mood_shop", "kind": "Smelter"}) == []
    assert left("mood", {"type": "place_mood_shop", "kind": "MetalsmithsForge"}) == ["MetalsmithsForge"]
    assert left("ore", {"type": "mine_ore", "metal": "IRON"}) == [] and left("prospect", {"type": "mine_ore", "metal": "GEM"}) == ["GEM"]


@test("a storage level lets the bedrooms under way go first while the metal waits; not a pressed one, not with a bed for each, not switched off")
def _():
    def kept(s, cfg=C, **more):
        m = Memory()
        look(m, s)
        props = [Proposal("build", {"type": "start_project", "kind": "storage", **more}, "why", 6)]
        ML.sweep(s, m, cfg, props, [])
        return len(props)
    s = fort(100)
    s["projects"]["open"] = [{"kind": "bedrooms", "phase": "dig"}]
    s["dwarves"]["stress"] = {"fine": 7, "unhappy": 0}
    assert kept(s) == 0 and kept(s, urgent=True) == 1 and kept(s, {**C, "metal_later_storage_on": False}) == 1
    beds = copy.deepcopy(s)
    beds["buildings"]["other"]["Bed"] = 7
    assert kept(beds) == 1 and kept(fort(100)) == 1


@test("a smelter standing or on its way is not stopped")
def _():
    s = fort(100)
    s["projects"]["open"] = [{"kind": "workshops", "phase": "dig", "summary": {"workshops": ["WoodFurnace", "Smelter", "MetalsmithsForge"]}}]
    assert not look(Memory(), s)


@test("the bench knows the switch")
def _():
    assert scenario_switches.unknown([], ["metal_later_on"]) == []


@test("twins on the bench: one fort_seed gives copies with different run marks one seed; without it each keeps its own")
def _():
    import fort_seed
    keys = [f"Usnuspbuzong@scn-20261228{n}#1430" for n in ("200000-aaaa", "220000-bbbb")]
    for want in (0, "yearone"):
        assert len({fort_seed.make(k, "run", {"fort_seed": want}) for k in keys}) == 1, want
    assert fort_seed.make(keys[0], "run", {"fort_seed": 0}) == "Usnuspbuzong#1430"
    assert len({fort_seed.make(k, "run", {}, folder="DFBench-2", port=5091) for k in keys}) == 2


@test("a first year on the model: the Deep mine's hall and beds stand sooner, its forge still stands that year; the War-hold's year is the same")
def _():
    cast = ["Deep mine", "War-hold"]
    new, old = TY.play(1, cast, 2), TY.play(1, cast, 2, off=("metal_later_on",))
    forge = {k: next((lv[0] for lv in o["Deep mine"]["levels"] if "MetalsmithsForge" in lv[2]), None) for k, o in (("new", new), ("old", old))}
    a, b = TY.lives_by(new["Deep mine"]), TY.lives_by(old["Deep mine"])
    assert forge["old"] < 110 and 200 <= forge["new"] <= 260, forge
    assert a["hall"] < b["hall"] and a["a bed for each"] <= b["a bed for each"] and a["hospital"] <= b["hospital"], (a, b)
    assert new["War-hold"]["levels"] == old["War-hold"]["levels"]
    assert not new["Deep mine"]["crashes"]


if __name__ == "__main__":
    raise SystemExit(finish())
