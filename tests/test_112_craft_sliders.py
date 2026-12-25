"""(0.112 craft, 7.1, 7.2) Craft +50 sets the idle cut gems into the fort's furniture; the Deep mine mines beside its
levels; the presets as the replay reads them. On the saved reports of six forts.

    python tests/test_112_craft_sliders.py
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
from harness import finish, need_lua, test  # noqa: E402

sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tools")]
import planner  # noqa: E402,F401
import features  # noqa: E402
import planner_slider_shows as S  # noqa: E402
import preset_replay as P  # noqa: E402
import replay_states as R  # noqa: E402
from design_rules import PRESET_SLIDERS  # noqa: E402
from planner_core import PLANNER_CONFIG, Memory, Proposal  # noqa: E402

features.load()
STATES = {p.name[:-8]: R.read_state(p) for d in ("f106", "f110") for p in sorted((ROOT / f"tests/fixtures/{d}/states").glob("*.json.gz"))}


def ask(s, traits, before=(), **cfg):
    s = copy.deepcopy(s)
    s.setdefault("settings", {})["traits"] = traits
    m = Memory()
    m.ext = {"saga": {}}
    ps = list(before)
    S.rule(s, NS(memory=m, cfg={**PLANNER_CONFIG, **cfg}, citizens=(s.get("dwarves") or {}).get("adults") or 0, traits=traits), ps, [])
    return {p.rule: p for p in ps}


@test("Craft +100 changes an order in a third of the 38 reports (0.111: 10)")
def _():
    assert not features.ERRORS, features.ERRORS
    assert len(STATES) >= 38
    acts = [k for k, s in STATES.items() if [p.action for p in ask(s, {"craftsmanship": 100}).values()] != [p.action for p in ask(s, {}).values()]]
    assert len(acts) * 3 >= len(STATES), (len(acts), acts)
    assert not any("saga_gems" in ask(s, {}) for s in STATES.values()), "nothing new at 0"


@test("the gems: six stay for the moods, what is ordered already is left, twice the amount at +100, none for a hoarder or a mood")
def _():
    s = copy.deepcopy(STATES["b-y252-summer"])
    a = ask(s, {"craftsmanship": 100})["saga_gems"].action
    assert a["recipe"] == "encrust_furniture" and a["amount"] == 6 and a["material"] == s["trade"]["cut_gem"]["token"]
    assert ask(s, {"craftsmanship": 50})["saga_gems"].action["amount"] == 3
    assert "saga_gems" not in ask(s, {"craftsmanship": 100, "greed": 80}), "hoarded: Greed's own"
    assert "saga_gems" not in ask(s, {"craftsmanship": 100}, saga_gems_on=False)
    s["orders"].append({"id": 1, "recipe": "encrust_goods", "material": a["material"], "amount_left": 5, "by_ai": True})
    assert ask(s, {"craftsmanship": 100})["saga_gems"].action["amount"] == 2
    s["orders"][-1]["recipe"] = "encrust_furniture"
    assert "saga_gems" not in ask(s, {"craftsmanship": 100}), "one order at a time"
    s["orders"].pop()
    s["trade"]["cut_gem"]["total"] = 7
    assert "saga_gems" not in ask(s, {"craftsmanship": 100})
    s["trade"]["cut_gem"]["total"] = 30
    goods = Proposal("encrust", {"type": "work_order", "recipe": "encrust_goods", "amount": 7, "material": a["material"]}, "", 6, True)
    assert "saga_gems" not in ask(s, {"craftsmanship": 100}, before=[goods]), "the wares' order takes that kind this time"


@test("a mood that waits for a cut gem takes the furniture's order off as it does the wares'")
def _():
    import planner_moods as M
    assert "encrust_furniture" in M.MOOD_CONSUMERS["cut_gem"] and "encrust_furniture" in M.MOOD_BLOCKS["cut_gem"]
    import planner_order_life as L
    import planner_stock_word as W
    assert L.DECOR["encrust_furniture"] == "cut" and W.heap_of("encrust_furniture", "INORGANIC:ONYX") == "cut:INORGANIC:ONYX"


@test("the Deep mine asks a vein beside its levels in half its grown reports; no other preset does; not over 40 waiting tiles a miner")
def _():
    grown = {k: s for k, s in STATES.items() if (s["dwarves"].get("adults") or 0) >= 40}
    for who, traits in PRESET_SLIDERS.items():
        n = sum("saga_vein" in ask(s, traits) for s in grown.values())
        assert n >= len(grown) // 2 if who == "Deep mine" else n == 0, (who, n, len(grown))
    s = copy.deepcopy(STATES["f-y253-summer"])
    a = ask(s, {"mining": 150})["saga_vein"].action
    assert a["type"] == "mine_ore" and a["count"] == 40 and a["prospect"] is True
    s["labor"]["dig"] = 40 * s["labor"]["miners"]
    assert "saga_vein" not in ask(s, {"mining": 150})
    assert "saga_vein" not in ask(STATES["f-y253-summer"], {"mining": 99})
    assert "saga_vein" not in ask(STATES["f-y253-summer"], {"mining": 150}, saga_veins_on=False)


@test("the replay's presets are the window's, and their rules lie where the planner reads them")
def _():
    from planner_core import player_rules
    cast = P.presets()
    assert {k: v["traits"] for k, v in cast.items()} == PRESET_SLIDERS
    s = P.dressed({"settings": {"attack_policy": "all", "levels": {"garden": True}}}, cast["Monastery"])
    assert player_rules(s)["attack_policy"] == "never" and s["settings"]["levels"] == {"garden": True, "barracks": False, "archery": False, "jail": False}
    assert P.apart({1, 2}, {2, 3}) == 0.667 and P.apart(set(), set()) == 0


need_lua()


@test("the bridge knows the order: the same job as the wares', the furniture ticked")
def _():
    src = (ROOT / "lua/ai-bridge-orders.lua").read_text(encoding="utf-8")
    assert "encrust_furniture = {job = 'EncrustWithGems', item_category = {'furniture'}, kind = 'gem'}" in src


if __name__ == "__main__":
    sys.exit(finish())
