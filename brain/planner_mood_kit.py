"""planner_mood_kit (0.105.152 moods): what brings failed strange moods near
zero, beside planner_moods: the standing kit, counts of what a mood can really
take (the bridge's `mood_stock`, lua/ai-feat-moods.lua), DF's own mood clock,
the first unmet request as the only blocker, the end of the refusal loops.

5 Dec 2026, six forts, 58 moods, 9 failed; every insanity was one of them:
  * the dwarf fetches in list order, yet a stalled first item was made again
    only when no later one lacked (F's Fath and Dastot, 25 days each);
  * 62 "metal bars" of which 32 were coal; 12 logs, none in reach for a year,
    and no tree felled (D's Zas, F's Thikut);
  * a bar needs ore, a smelter AND fuel: B's Udib had 16 hematite and 24 logs,
    the smelter was placed on day 0 and nobody ever built a wood furnace;
  * chicks sent to the butcher (B's Zutthan, Udil).

Everything here is off with `moods_on` False: planner_moods then does what it
did before. The defaults live here (f_moods.py hands them to the loader), so a
planner without the feature loader has them too."""

from __future__ import annotations

import zlib

from digest import _d, _l
from planner_core import PLANNER_CONFIG, TICKS_PER_DAY, abs_tick, mood_kind, mood_on_hand

__all__ = ["CONFIG", "on", "opt", "ext", "stock", "kit_want", "kit_count", "first_request", "clock_days", "peek",
           "kit_uses", "blocks_more", "shop_action", "NEW_SHOPS", "stock_wants", "note_cycle", "herd_mark",
           "marked_stale", "free_worth", "add_stalled", "scarce", "asked_by_moods", "liaison_first", "liaison_action"]

CONFIG = {
    "moods_on": True,                     # the whole feature
    "moods_kit_plant_cloth": 3, "moods_kit_silk_cloth": 3, "moods_kit_yarn_cloth": 3,
    "moods_kit_leather": 5,               # (3 while the fort has fewer than moods_kit_full_citizens)
    "moods_kit_bones": 4, "moods_kit_bars": 3, "moods_kit_logs": 5, "moods_kit_rough_gems": 4,
    "moods_kit_cut_gems": 3, "moods_kit_blocks": 5, "moods_kit_green_glass": 3,
    "moods_kit_min_citizens": 15,         # DF's moods begin at 20
    "moods_kit_full_citizens": 40,
    "moods_first_stall_days": 3,          # the first item counted on hand and not fetched: another is made
    "moods_urgent_left_days": 15,         # DF's clock under this: urgent
    "moods_slaughter_again_days": 4,      # no bone or hide after this: the next animal
    "moods_marked_stale_days": 4,         # an animal marked this long and not butchered holds no other
    "moods_order_stale_days": 4,          # an order that has brought nothing in this long is not waited for alone
    "moods_fell": 3,                      # trees marked at a time for a log
    "moods_fell_again_days": 3,
    "moods_liaison_on": True,             # (0.109.1) silk and raw glass asked of the yearly liaison
    "moods_imports_on": True,             # (0.118) what was bought counts as the fort's own (lua/ai-moods.lua traders_item)
    "moods_first_caravan_on": True,       # (0.118) silk and raw glass asked of the caravans from the first one on
    "moods_glass_mine_on": True,          # (0.118) no sand, no raw glass: a glassmaker gets a pick (lua/ai-glass-draft.lua to_mine)
    "moods_glass_mine_cooldown_ticks": 7 * TICKS_PER_DAY,
    "moods_glass_draft_on": True,         # (0.117) no sand, no raw glass: the glassmakers are drafted first (features/f_moods)
}


def opt(cfg, key: str):
    """A setting of this feature: the cfg's, else PLANNER_CONFIG's, else the default here."""
    for c in (cfg, PLANNER_CONFIG):
        if isinstance(c, dict) and key in c:
            return c[key]
    return CONFIG[key]


def on(cfg=None) -> bool:
    return bool(opt(cfg, "moods_on"))


def ext(memory) -> dict:
    """memory.ext["moods"], made when missing; a loose dict without a memory."""
    if memory is None:
        return {}
    if not isinstance(getattr(memory, "ext", None), dict):
        memory.ext = {}
    if not isinstance(memory.ext.get("moods"), dict):
        memory.ext["moods"] = {}
    return memory.ext["moods"]


def peek(memory) -> dict:
    """The same, only read: plan() never changes memory ({} when there is none)."""
    return _d(_d(getattr(memory, "ext", None)).get("moods"))


def _kit_int(v):
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


# --- counts ------------------------------------------------------------------------

def stock(s: dict) -> dict:
    """The bridge's mood_stock, {} when absent or not read (`error`)."""
    st = _d(s.get("mood_stock"))
    return {} if st.get("error") else st


STOCK_KEYS = {"plant_cloth": "plant", "silk_cloth": "silk", "yarn_cloth": "yarn", "leather": "leather",
              "bones": "bones", "rough_gems": "rough", "cut_gems": "cut", "bars": "bars", "blocks": "blocks",
              "logs": "logs", "green_glass": "glass"}


def kit_count(s: dict, k: str, old):
    """What of a kit material a mood could take now: the bridge's own count,
    else (an older bridge) the old one with coal, coke, soap and ash out of the
    bars and only the logs a dwarf can walk to."""
    n = _kit_int(stock(s).get(STOCK_KEYS.get(k, "")))
    if n is not None:
        return n
    if old is None:
        return None
    su = _d(s.get("supplies"))
    if k == "bars":
        return max(0, old - sum(_kit_int(su.get(x)) or 0 for x in ("fuel", "soap", "ash")))
    if k == "logs":
        reach = _kit_int(su.get("wood_reach"))
        return old if reach is None else min(old, max(0, reach))
    return old


def _citizens(s: dict) -> int:
    return _kit_int(_d(s.get("dwarves")).get("total")) or 0


def kit_want(s: dict, cfg: dict, k: str, base: int) -> int:
    """How many the fort keeps: the old reserve, or the kit's when higher (a
    reserve set to 0 stays off)."""
    if base <= 0 or not on(cfg) or _citizens(s) < opt(cfg, "moods_kit_min_citizens"):
        return base
    want = int(opt(cfg, "moods_kit_" + k) or 0)
    if k == "leather" and _citizens(s) < opt(cfg, "moods_kit_full_citizens"):
        want = min(want, 3)
    if k in RARE:
        want = max(want, rare_kit(cfg, k))
    return max(base, want)


RARE = ("silk_cloth", "green_glass")


def rare_kit(cfg: dict, k: str) -> int:
    """(0.110 1.12) A caravan a year brings them: some put by, some to spare (0 while that is switched off)."""
    from planner_health_switch import health_on
    if not health_on(cfg, "health_moods_on"):
        return 0
    return int(cfg.get("health_kit_silk" if k == "silk_cloth" else "health_kit_glass", 0) or 0)


# --- the kit kept from ordinary orders ---------------------------------------------------
#
# Left out on purpose: beds, buckets, barrels, bins, crutches and splints, ropes and
# chains (a well, a jail), the anvil. Under the alarm the soldiers' gear is not held.
GEAR_USES = ("metal_battle_axe", "metal_spear", "metal_mace", "metal_crossbow", "metal_bolts", "metal_mail_shirt",
             "metal_breastplate", "metal_helm", "metal_greaves", "metal_gauntlets", "metal_high_boots", "metal_shield")
KIT_USES = {
    "bones": ("bone_bolts",),
    "bars": ("pig_iron", "metal_table", "metal_chair", "metal_door", "metal_cabinet", "metal_chest", "metal_coffin",
             "metal_armor_stand", "metal_weapon_rack", "metal_trap_blades", "ballista_arrowheads", "metal_pick")
            + GEAR_USES,
    "logs": ("wooden_bolts", "make_ash", "make_charcoal", "wood_crafts", "wooden_cups", "wooden_cage", "wooden_jug",
             "wheelbarrow", "wooden_scroll_rollers", "wooden_book_binding", "wooden_table", "wooden_chair",
             "wooden_cabinet", "wooden_chest", "wooden_armor_stand", "wooden_weapon_rack", "wooden_bookcase",
             "ballista_parts", "catapult_parts", "ballista_arrows", "wooden_shield", "wooden_buckler",
             "wooden_crossbow"),
    "green_glass": ("glass_table", "glass_chair", "glass_door", "glass_cabinet", "glass_chest", "glass_statue",
                    "glass_vial"),
}
KIND_KEYS = {"bone": "bones", "bar": "bars", "log": "logs", "glass_rough": "green_glass"}


def kit_uses(s: dict, cfg: dict, k: str) -> tuple:
    """The further AI recipes that use a kit material up."""
    if not on(cfg) or _citizens(s) < opt(cfg, "moods_kit_min_citizens"):
        return ()
    return _uses(s, k)


def _uses(s: dict, k: str) -> tuple:
    out = KIT_USES.get(k, ())
    return tuple(r for r in out if r not in GEAR_USES) if s.get("civ_alert") is True else out


def blocks_more(s: dict, kind: str, cfg: dict | None = None) -> tuple:
    """The same, for what a mood waits on now."""
    return _uses(s, KIND_KEYS.get(kind, "")) if on(cfg) else ()


# --- the first unmet request and the clock ----------------------------------------------------

def clock_days(s: dict, unit_id) -> float | None:
    """Days left on DF's own mood clock (unit.job.mood_timeout), None when not read."""
    v = _kit_int(_d(stock(s).get("clocks")).get(str(unit_id)))
    return None if v is None or v < 0 else round(v / TICKS_PER_DAY, 1)


def first_request(cfg: dict, i: int, here, stalled) -> bool:
    """The first unmet request counted on hand for days and not fetched: what
    is counted is not what DF takes, so more is made, whatever a later request
    lacks (the dwarf gets to those only after this one)."""
    return i == 0 and bool(here) and isinstance(stalled, int) and stalled >= opt(cfg, "moods_first_stall_days")


def add_stalled(cfg: dict, stalled) -> bool:
    """A mood that has waited this long tries the next route beside an order that has brought nothing."""
    return on(cfg) and isinstance(stalled, int) and stalled >= opt(cfg, "moods_order_stale_days")


# --- shops ------------------------------------------------------------------------------------------

NEW_SHOPS = ("WoodFurnace", "Farmers")          # placed by lua/ai-feat-moods.lua mood_place_shop


def shop_action(kind: str) -> dict:
    return {"type": "mood_place_shop" if kind in NEW_SHOPS else "place_mood_shop", "kind": kind}


# --- animals and the refusal loops -------------------------------------------------------------------------

def herd_mark(s: dict) -> int:
    """The herd, as one number: a refusal stands until it changes."""
    from planner_moods import herd_sig
    return zlib.crc32(repr(herd_sig(s)).encode("utf-8"))


def marked_stale(s: dict, memory, cfg: dict) -> bool:
    """An animal has been marked for the butcher for days and none came of it
    (B's Zutthan: nothing went for 21 days)."""
    since = peek(memory).get("marked_since")
    return (isinstance(since, int)
            and abs_tick(s) - since >= opt(cfg, "moods_marked_stale_days") * TICKS_PER_DAY)


def free_worth(missing: list) -> bool:
    """Freeing items can help: some request the bridge counted shows a forbidden
    or dumped one (or was not counted at all)."""
    for x in missing:
        av = x.get("avail")
        if not isinstance(av, dict) or any(_kit_int(av.get(k)) for k in ("forbidden", "forbidden_reach", "dump")):
            return True
    return False


# --- the caravans -----------------------------------------------------------------------------------------------

WANT_KEYS = (("silk_cloth", "CLOTH:SILK"), ("yarn_cloth", "CLOTH:YARN"), ("plant_cloth", "CLOTH:PLANT"),
             ("leather", "SKIN_TANNED"), ("bars", "BAR:METAL"), ("logs", "WOOD"), ("cut_gems", "SMALLGEM"),
             ("rough_gems", "ROUGH"), ("green_glass", "ROUGH:GLASS:GREEN"))


# (0.109.1) DF's request categories on the liaison's screen. 23-24 Dec, 26 autumn caravans: in the
# 20 after an agreement none carried a silk cloth (the asked-for leather, 70-220 of it, instead); with none in
# force 5 of the 6 read did (10-20). The raw glass came only by a human caravan, 0-3 a year.
LIAISON_ALWAYS = ("ClothSilk", "ThreadSilk", "Glass")
LIAISON_SHORT = (("yarn_cloth", "ClothYarn"), ("plant_cloth", "ClothPlant"), ("leather", "Leather"),
                 ("cut_gems", "SmallCutGems"))
_LIAISON = {"first": None}            # as of the last cycle: the meeting is answered by the main loop, between cycles


def liaison_first(s: dict, cfg: dict) -> list[str]:
    """What the liaison is asked for most of all: silk and raw glass every year (what is there now is gone
    before the caravan after next), and what else the kit is short of. [] when switched off."""
    if not on(cfg) or not opt(cfg, "moods_liaison_on"):
        return []
    from planner_moods import MOOD_RESERVES, mood_reserve_counts
    counts, out = mood_reserve_counts(s, cfg), []
    base = {k: int(_d(cfg).get(MOOD_RESERVES[k][0], PLANNER_CONFIG.get(MOOD_RESERVES[k][0])) or 0) for k in MOOD_RESERVES}
    for c in LIAISON_ALWAYS:
        if base["green_glass" if c == "Glass" else "silk_cloth"] > 0:      # (a reserve set to 0 stays off)
            out.append(c)
    for k, c in LIAISON_SHORT:
        have = counts.get(k)
        if have is not None and have < kit_want(s, cfg, k, base[k]):
            out.append(c)
    return out


def liaison_action() -> dict:
    """The main loop's answer to an open meeting: the bridge's defaults, and the moods' goods first."""
    first = _LIAISON["first"]
    if first is None:                 # no cycle yet since the start
        first = list(LIAISON_ALWAYS) if on() and opt(None, "moods_liaison_on") else []
    from planner_mandates import barony           # (0.110 4.1) a barony offered is taken, by the last cycle's own switch
    from planner_agreements import fields         # (0.111) and what the fort itself is short of
    return {"type": "answer_meeting"} | ({"first": list(first)} if first else {}) | fields() | barony(_LIAISON.get("cfg"))


def stock_wants(s: dict, cfg: dict) -> list[dict]:
    """What the kit is short of, as caravan wants (lua/ai-trade.lua's keys):
    about 20 light items, asked before the food. (0.109.1) Raw green glass from
    every caravan, sand or none (it was asked only without sand). Bone and shells no caravan sells under a key of ours."""
    from planner_moods import MOOD_RESERVES, mood_reserve_counts
    young = _citizens(s) < opt(cfg, "moods_kit_min_citizens")
    if young and not opt(cfg, "moods_first_caravan_on"):
        return []
    counts, out = mood_reserve_counts(s, cfg), []
    st = _d(s.get("stocks"))
    more = {"leather": ("trade_leather", "leather"), "logs": ("trade_wood", "wood")}
    for k, key in WANT_KEYS:
        base = int(cfg.get(MOOD_RESERVES[k][0]) or 0)
        want, have = kit_want(s, cfg, k, base), counts.get(k)
        if young:
            # (0.118) the first caravan had 10 silk cloths in B, C, a Monastery and a War-hold; after the first agreement
            # none came for 3 to 7 years. 17 a cloth, and what isn't put by (3) is cut up within weeks
            if k not in RARE or base <= 0:
                continue
            want = max(want, int(opt(cfg, "moods_kit_" + k) or 0), rare_kit(cfg, k))
        if have is None or have >= want:
            continue
        n = want - have
        if k in more:                 # the fort's ordinary want of it, under the same key
            ckey, skey = more[k]
            n = max(n, int(cfg.get(ckey) or 0) - (_kit_int(st.get(skey)) or 0))
        out.append({"key": key, "count": int(n)})
    return out


# --- every cycle ---------------------------------------------------------------------------------------------------

def note_cycle(s: dict, memory, cfg: dict) -> None:
    """The caravans' list for builder `trade` (memory.ext["moods"]["wants"]: a
    list of {kind, n, why}, the waiting moods' first), and since when an animal
    has waited for the butcher."""
    e = ext(memory)
    _LIAISON["first"], _LIAISON["cfg"] = liaison_first(s, cfg), {"mandates_on": _d(cfg).get("mandates_on")}
    if not on(cfg):
        e.pop("wants", None)
        return
    from planner_moods import marked_waiting, mood_trade_wants
    if marked_waiting(s) > 0:
        if not isinstance(e.get("marked_since"), int) or e["marked_since"] > abs_tick(s):
            e["marked_since"] = abs_tick(s)
    else:
        e.pop("marked_since", None)
    wants, seen = [], set()
    for why, rows in (("a strange mood waits for it", mood_trade_wants(s)),
                      ("kept for strange moods", stock_wants(s, cfg))):
        for w in rows:
            if w["key"] not in seen:
                seen.add(w["key"])
                wants.append({"kind": w["key"], "n": w["count"], "why": why})
            else:                              # (0.118) the kit's gap when it is the greater
                o = next(o for o in wants if o["kind"] == w["key"])
                o["n"] = max(o["n"], w["count"])
    e["wants"] = wants[:20]
    live = {str(m.get("unit_id")) for m in _l(_d(s.get("moods")).get("list")) if isinstance(m, dict)}
    if isinstance(e.get("fell"), dict):
        e["fell"] = {u: t for u, t in e["fell"].items() if u in live or u == "kit"}


def asked_by_moods(s: dict, kind: str, but=None) -> int:
    """(cross round) How many of a kind the crafting moods still wait for (the
    request `but` left out): one mood's orders don't eat another's material."""
    n = 0
    for m in _l(_d(s.get("moods")).get("list")):
        if isinstance(m, dict) and m.get("craft"):
            n += sum(max(1, _kit_int(x.get("quantity")) or 1) for x in _l(m.get("missing"))
                     if isinstance(x, dict) and x is not but and mood_kind(x) == kind)
    return n


def scarce(s: dict, x: dict, cfg: dict | None = None) -> bool:
    """A request counted on hand whose material is nearly gone: an ordinary
    order would take it before the dwarf gets to it."""
    from planner_moods import MOOD_RESERVES, mood_reserve_counts
    from planner_mood_help import mood_want
    kind = mood_kind(x)
    key = {"leather": "leather", "bone": "bones", "rough": "rough_gems", "cut_gem": "cut_gems", "bar": "bars",
           "log": "logs", "glass_rough": "green_glass"}.get(kind)
    if kind == "cloth" and mood_want(x)["fibre"] in ("plant", "silk", "yarn"):
        key = mood_want(x)["fibre"] + "_cloth"
    if key not in MOOD_RESERVES or mood_on_hand(x) is not True:
        return False
    if (_kit_int(_d(x.get("avail")).get("held")) or 0) > 0:
        return False
    have = mood_reserve_counts(s, cfg).get(key)
    return have is not None and have <= max(1, _kit_int(x.get("quantity")) or 1) + 2
