"""(0.111, 4.2) What the liaison is asked to bring: from the fort's own counts.

The meeting is answered by the main loop, which sent the moods' silk and glass and no wishes: for seven years every fort
asked for the same ten kinds of goods, wood, anvils and meat among them, with 235 logs, 8 anvils and 800 meals in store.
DF does bring what is asked (the logs' autumn caravans: 70 to 220 leather, no silk). So:

  * asks()    the wishes, the most needed first: what the fort would buy now (planner_trade_terms.lacks) and what it runs
              through in a year; a kind it has plenty of is not asked for, so the load goes to the rest;
  * metals    of the metal bars only those it uses: steel, iron and pig iron with a forge, gold and silver for a noble's
              statue (lua/ai-agreements.lua; when DF's list can't be told apart, all of them, as before);
  * stone     flux and iron ore only, and only by name: never a load of plain rock.

`agreements_on` off: the ten kinds as before. Nothing is kept but the last cycle's answer.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import PLANNER_CONFIG

CONFIG = {
    "agreements_on": True,
    "agreements_first": 7,              # kinds asked for most of all (DF's highest priority, the moods' among them)
    "agreements_leather": 1.0,          # hides a dwarf the fort may hold before none are asked for...
    "agreements_cloth": 1.5,            # ...and cloth
}
# a caravan want (lua/ai-trade.lua's keys) -> DF's categories on the Requests screen
KINDS = {"FOOD": ("Meat", "Cheese"), "DRINK": ("Drinks",), "CLOTH": ("ClothPlant", "ClothYarn"),
         "SKIN_TANNED": ("Leather",), "THREAD": ("ThreadPlant",), "THREAD:SILK": ("ThreadSilk",), "THREAD:YARN": ("ThreadYarn",),
         "THREAD:PLANT": ("ThreadPlant",), "WOOD": ("Wood",), "SEEDS": ("Seeds",),
         "ANVIL": ("Anvils",), "CLOTH:SILK": ("ClothSilk", "ThreadSilk"), "CLOTH:YARN": ("ClothYarn",), "CLOTH:PLANT": ("ClothPlant",),
         "ROUGH:GLASS": ("Glass",), "SMALLGEM": ("SmallCutGems",), "WEAPON:METAL": ("Weapons",), "BAG": ("BagsPlant", "BagsLeather"),
         "TALLOW": ("Extracts",), "SOAP": ("Extracts",)}
_ASK: dict = {"fields": None}         # as of the last cycle: the main loop answers the meeting between cycles


def on(cfg=None) -> bool:
    return bool(_opt(cfg, "agreements_on"))


def _opt(cfg, key):
    for c in (_d(cfg), PLANNER_CONFIG):
        if c.get(key) is not None:
            return c[key]
    return False if key == "agreements_on" else CONFIG[key]     # (a planner without the feature: as before)


def _kinds(key: str) -> tuple:
    if key.startswith("BAR:") and key != "BAR:COAL":
        return ("MetalBars",)
    if key.startswith("BOULDER:"):
        return ("Stone",)
    return KINDS.get(key) or KINDS.get(key.removesuffix(":NEW")) or KINDS.get(key.rpartition(":")[0]) or ()


def _count(d: dict, k: str):
    v = d.get(k)
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def asks(s: dict, cfg: dict, memory=None, first=()) -> dict:
    """{first, wishes, metals, stones} for the bridge's answer_meeting; `first`: the moods' own categories."""
    from planner_core import _traits
    from planner_trade_terms import lacks
    from planner_world import WISHES_MAX
    st, su = _d(s.get("stocks")), _d(s.get("supplies"))
    n = max(1, int(_count(_d(s.get("dwarves")), "total") or 1))
    gear = _d(_d(s.get("military")).get("gear"))
    if not st or "stocks" in _d(s.get("_errors")):
        return {}                                    # nothing counted: the bridge's own ten
    wants = lacks(s, cfg, n, _traits(s) if isinstance(s.get("settings"), dict) else {}, memory)
    top, rest, metals, stones = [], [], [], []

    def ask(kinds, to) -> None:
        for c in kinds:
            if c not in top and c not in rest and c not in _l(first):
                to.append(c)
    keys = [str(w.get("key")) for w in wants]
    forge = bool(gear.get("forges")) or any(k.startswith("BAR:") for k in keys)
    if forge:
        metals += ["STEEL", "IRON", "PIG_IRON"]
        ask(("MetalBars",), top)
    metals += [k[4:] for k in keys if k.startswith("BAR:") and k not in ("BAR:METAL", "BAR:COAL") and k[4:] not in metals]
    if any(k in ("BAR:STEEL", "BAR:PIG_IRON") for k in keys):
        stones.append("FLUX")
    for k in keys:
        if k == "BOULDER:FLUX" and "FLUX" not in stones:
            stones.append("FLUX")
        if k == "BOULDER:ORE_IRON":
            stones.append("ORE_IRON")
    total: dict = {}
    for w in wants:                                  # (the same goods are asked at several places of the list)
        total[str(w.get("key"))] = total.get(str(w.get("key")), 0) + (_count(w, "count") or 0)
    for k, c in total.items():                       # what it would buy now: a deep want goes among the first
        deep = (k == "SKIN_TANNED" and c >= n * 0.3) or (k in ("FOOD", "DRINK") and c >= n) or (k == "CLOTH" and c >= n * 0.3) \
            or k == "BOULDER:FLUX" or (k == "DRINK:NEW" and len(_d(su.get("drink_by_kind"))) <= 2)
        ask(_kinds(k), top if deep else rest)
    leather, cloth = _count(st, "leather"), _count(st, "cloth")
    if leather is not None and leather < n * float(_opt(cfg, "agreements_leather")):
        ask(("Leather",), rest)
    if cloth is not None and cloth < n * float(_opt(cfg, "agreements_cloth")):
        ask(("ClothPlant", "ClothYarn"), rest)
    ask(("Drinks", "Cheese"), rest)                  # another taste, whatever is in store
    if stones:
        ask(("Stone",), rest)
    if (_count(su, "empty_bags") or 0) < 10:
        ask(("BagsPlant",), rest)
    first = [c for c in _l(first)] + top
    most = max(len(_l(first)) - len(top), int(_opt(cfg, "agreements_first")))
    over = first[most:]
    return {"first": first[:most], "wishes": (over + rest)[:WISHES_MAX], "metals": metals, "stones": stones}


def note_cycle(s: dict, memory, cfg: dict) -> None:
    from planner_mood_kit import liaison_first
    _ASK["fields"] = asks(s, cfg, memory, liaison_first(s, cfg)) if on(cfg) else None


def fields() -> dict:
    """(planner_mood_kit.liaison_action) what is added to the main loop's answer; {} before the first cycle or when off."""
    return {k: list(v) for k, v in _d(_ASK["fields"]).items() if v or k == "wishes"}     # (no wishes: none, not the bridge's ten)
