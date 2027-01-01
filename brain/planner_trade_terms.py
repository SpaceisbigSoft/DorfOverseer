"""(0.106, W5 2.5) Trade that closes, buys what the fort lacks and sells what it
has too much of.

The 5 Dec run (six forts, five years, 52 offers): 14 of the 36 made at 1.2
times the price were refused and the visit ended there, none of the 16 at 1.5
or more; the bridge answered "ok" to each refusal, so nothing was learned, and
D never closed a deal. 83% of the value bought was food, with 7-16 meals a
dwarf in store.

  * civ_margin: the margin to open with, learned for each civilisation in
    memory.ext["trade"]["civs"] (record_trade): a refusal raises it to the step
    that was taken (or the next one), `trade_margin_wins` deals in a row lower
    it a little, never under the fort's own (Greed), never over
    `trade_margin_cap`;
  * lacks: what to buy, most needed first: the moods' goods and other rules'
    wants (memory.ext["moods"]["wants"]), food and drink only when short, then
    metal, cloth, leather, an anvil, weapons, seeds, wood;
  * trade_terms_rule: the terms the bridge deals by (lua/ai-feat-trade.lua):
    the tries after a refusal, the cap, the surplus meals and spare armour to
    sell, the cut gems kept for moods. Sent only when a caravan is about and
    they differ from those in force; `trade_on` off takes them back.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import Proposal, TICKS_PER_DAY, _traits, abs_tick, player_rules
from util import num_or_none as _num
import planner_trade_wide as WIDE       # (0.110 4.2) its switch: tradewide_on

__all__ = ["DEFAULTS", "conf", "enabled", "ext", "civ_margin", "record_trade", "asked_wants", "lacks",
           "fallback_wants", "surplus", "terms_for", "trade_terms_rule", "dealt", "kept_cups",
           "goods_wait", "first_goods_rule", "first_goods_filter", "take_back", "note_trade", "trade_journal"]

DEFAULTS = {
    "trade_on": True,
    "trade_live_bans_on": True,
    "trade_mixed_bin_on": False,
    "trade_retries": 2,                 # offers made again after a refusal, in the same visit (1.5, then 2.0)
    "trade_margin_cap": 2.0,            # never more than this many times what is bought
    "trade_margin_wins": 3,             # deals in a row closed at the first offer before a civ's margin comes down...
    "trade_margin_down": 0.1,           # ...by this much
    "trade_food_plenty_per_dwarf": 6,   # (0.119) with this many a dwarf at home no food is wanted, one stack at most fills a deal (some nine months' meals)
    "trade_food_short_per_dwarf": 10,   # food is bought only under this many a dwarf (meals and raw food)...
    "trade_drink_short_per_dwarf": 8,   # ...drink under this many
    "trade_sell_meals": True,           # surplus prepared meals are goods to sell
    "trade_meals_keep_per_dwarf": 10,   # meals a dwarf kept home (the fort's meals, not its raw food)
    "trade_meals_max": 200,             # at most this many servings a visit
    "trade_sell_armor": True,           # spare metal helms, body armour and shields (never steel) are goods to sell
    "trade_armor_keep": 5,              # spares of each kept past what the soldiers still want
    "trade_gems_keep": 6,               # cut gems kept home for moods
    "trade_weapons_max": 10,            # weapons bought a visit for soldiers without one
    "trade_armor_max": 6,               # body armour, and helms, bought a visit
    "trade_seeds_min": 40,              # seeds bought under this many
    "trade_leather_min": 15,            # leather kept (moods, bags, armour)
    "trade_wood_reach_min": 20,         # wood bought when fewer logs than this can be reached
    "trade_stop_after_deal": True,      # (0.107) no more goods hauled out once this visit's deal is made
    "trade_goods_wait_days": 3,         # (0.107) the deal waits this long for goods still on their way (0: never)
    "trade_first_wood": True,           # (0.118) no stone anywhere (an aquifer under the whole land): of wood
    "trade_first_goods": 30,            # (0.107) goods to sell the fort has ready for the autumn caravan (0: no such rule)
    "trade_first_depot": True,          # (0.111) a depot stands before the first autumn, in a small fort too
    "trade_cups_home": True,            # (0.109) cups to drink from stay home: one a dwarf to 10, then one for three
    "trade_first_arms": 3,              # (0.107) soldiers armed before cloth and leather are bought
    "trade_bare_first_on": True,        # (0.118d) no forge: the first soldiers' weapons, mail and helms before the mood kit
}

STEPS = (1.5, 2.0)                      # lua/ai-feat-trade.lua RETRY_STEPS

# what another rule may ask for in memory.ext["moods"]["wants"] -> the bridge's key
KIND_KEYS = {
    "silk": "CLOTH:SILK", "silk_cloth": "CLOTH:SILK", "yarn": "CLOTH:YARN", "yarn_cloth": "CLOTH:YARN",
    "plant": "CLOTH:PLANT", "plant_cloth": "CLOTH:PLANT", "cloth": "CLOTH", "thread": "THREAD",
    "leather": "SKIN_TANNED", "bar": "BAR:METAL", "bars": "BAR:METAL", "metal_bar": "BAR:METAL",
    "metal_bars": "BAR:METAL", "metal": "BAR:METAL", "log": "WOOD", "logs": "WOOD", "wood": "WOOD",
    "glass": "ROUGH:GLASS", "raw_glass": "ROUGH:GLASS", "glass_rough": "ROUGH:GLASS", "green_glass": "ROUGH:GLASS:GREEN",
    "rough_gem": "ROUGH", "rough_gems": "ROUGH", "gem_rough": "ROUGH", "cut_gem": "SMALLGEM",
    "cut_gems": "SMALLGEM", "gem": "SMALLGEM", "gem_cut": "SMALLGEM", "stone": "BOULDER", "boulder": "BOULDER",
    "block": "BLOCKS", "blocks": "BLOCKS", "anvil": "ANVIL", "seeds": "SEEDS",
}
KIT_MAX = 5             # leather and logs of the mood kit (planner_mood_kit) asked before metal and cloth
KEY_HEADS = {"CLOTH", "THREAD", "SKIN_TANNED", "BAR", "WOOD", "ROUGH", "SMALLGEM", "BOULDER", "BLOCKS", "ANVIL",
             "SEEDS", "SOAP", "TALLOW", "FOOD", "DRINK"}


def conf(cfg: dict, key: str):
    v = _d(cfg).get(key)
    return DEFAULTS[key] if v is None else v


def enabled(cfg: dict) -> bool:
    return bool(conf(cfg, "trade_on"))


def ext(memory, write: bool = False) -> dict:
    """memory.ext["trade"] (a new dict, not kept, when there is none)."""
    e = getattr(memory, "ext", None)
    if not isinstance(e, dict):
        if not write or memory is None:
            return {}
        e = {}
        try:
            memory.ext = e
        except Exception:  # noqa: BLE001
            return {}
    t = e.get("trade")
    if not isinstance(t, dict):
        t = {}
        if write:
            e["trade"] = t
    return t


def _count(d: dict, key: str):
    """A count from the report; None when it isn't there (never read as 0)."""
    v = _num(d.get(key))
    return None if v is None else int(v)


# --- the margin, learned for each civilisation --------------------------------------------

def civ_margin(memory, civ, base: float, cfg: dict) -> float:
    """The margin to open with: the civ's learned one, never under the fort's
    own (`base`), never over the cap."""
    cap = float(conf(cfg, "trade_margin_cap"))
    m = _num(_d(_d(ext(memory).get("civs")).get(str(civ))).get("m")) if civ is not None else None
    return round(min(cap, max(base, m or 0)), 2)


def record_trade(action: dict, reply: dict, memory, now: int, cfg: dict | None = None) -> None:
    """After a trade_deal: the margin that closed or was refused, by civ."""
    if _d(action).get("type") != "trade_deal" or not isinstance(reply, dict) or not enabled(cfg or {}):
        return
    civ, m = reply.get("civ", action.get("civ")), _num(reply.get("margin"))
    if civ is None or m is None or not reply.get("answer"):
        return                                       # not pressed: nothing learned
    cfg = cfg or {}
    cap = float(conf(cfg, "trade_margin_cap"))
    t = ext(memory, True)
    civs = t.setdefault("civs", {})
    c = _d(civs.get(str(civ)))
    tries = [x for x in _l(reply.get("tries")) if isinstance(x, dict)]
    traded = bool(reply.get("traded"))
    counter = _d(reply.get("counter"))
    if not traded:
        if reply.get("refused") and not (reply.get("too_heavy") and not tries):      # (0.118) their carts were full: no word on the price
            refused_at = max([_num(x.get("margin")) or 0 for x in tries] or [m])
            c["m"] = min(cap, next((s for s in STEPS if s > refused_at + 0.05), cap))
            c["refused"] = int(c.get("refused") or 0) + 1
            c["wins"] = 0
    else:
        c["deals"] = int(c.get("deals") or 0) + 1
        if tries:
            c["m"], c["wins"] = min(cap, m), 0         # what it took this time
        elif counter.get("accepted") and _num(counter.get("buy")):
            paid = ((_num(counter.get("give")) or 0) + (_num(counter.get("value")) or 0)) / counter["buy"]
            c["m"], c["wins"] = round(min(cap, max(m, paid * 1.05)), 2), 0
        else:
            c["wins"] = int(c.get("wins") or 0) + 1
            c.setdefault("m", m)
            if c["wins"] >= int(conf(cfg, "trade_margin_wins")):
                c["m"], c["wins"] = round(max(1.05, c["m"] - float(conf(cfg, "trade_margin_down"))), 2), 0
    c["tick"] = now
    civs[str(civ)] = c
    while len(civs) > 12:                             # the longest unseen forgotten
        civs.pop(min(civs, key=lambda k: _num(_d(civs[k]).get("tick")) or 0))
    log = t.setdefault("log", [])
    log.append({"kind": "trade_outcome", "civ": civ, "traded": traded, "margin": m, "answer": reply.get("answer"),
                "buy": reply.get("buy_value"), "give": reply.get("give_value"),
                "refused_at": [x.get("margin") for x in tries], "next_margin": c.get("m")})
    del log[:-10]


def note_trade(s: dict, memory, cfg: dict) -> None:
    """(note_cycle) A refused deal's back-off (planner_core_refusals: longer
    each time, to 84 days) forgotten once the screen is closed: the caravan is
    done for the visit anyway, and the next one's screen opened with the deal
    still held would stand open, the game's time stopped."""
    ref = getattr(memory, "refusals", None)
    if not _d(_d(s.get("trade")).get("trader")).get("at_depot") and "wait_since" in ext(memory):
        ext(memory).pop("wait_since", None)          # (0.107) nobody waits to trade: the next wait is its own
    if enabled(cfg) and isinstance(ref, dict) and not _d(_d(s.get("trade")).get("screen")).get("open"):
        for k in [k for k in ref if str(k).startswith("trade_deal:")]:
            ref.pop(k, None)


def trade_journal(memory) -> list:
    """The outcomes not yet in the journal (each written once)."""
    t = ext(memory)
    out = [e for e in _l(t.get("log")) if isinstance(e, dict)]
    if out:
        t["log"] = []
    return out


# --- what to buy ------------------------------------------------------------------------------

def asked_wants(memory) -> list[dict]:
    """memory.ext["moods"]["wants"] ({kind, n, why}) as the bridge's wants; a
    kind that isn't known is left out."""
    out, seen = [], set()
    for w in _l(_d(_d(getattr(memory, "ext", None)).get("moods")).get("wants")):
        if not isinstance(w, dict):
            continue
        kind, n = str(w.get("kind") or "").strip(), _num(w.get("n"))
        key = KIND_KEYS.get(kind.lower().replace(" ", "_"))
        if key is None and kind == kind.upper() and kind.split(":")[0] in KEY_HEADS:
            key = kind
        if key is None and kind.upper().startswith("BAR:"):
            key = kind.upper()
        if key and key not in seen and n and n >= 1:
            seen.add(key)
            out.append({"key": key, "count": min(int(n), KIT_MAX if key in ("SKIN_TANNED", "WOOD") else 50)})
    return out[:12]


def lacks(s: dict, cfg: dict, citizens: int, traits: dict, memory) -> list[dict]:
    """What to buy, most needed first (trade_wants's list, reordered, food and
    drink only when short, and the gear, anvil and seeds it never asked for).
    A count the report doesn't have is no want."""
    from planner_moods import mood_trade_wants, reserve_trade_wants
    from planner_trade import metal_trade_wants
    st, su = _d(s.get("stocks")), _d(s.get("supplies"))
    gear = _d(_d(s.get("military")).get("gear"))
    citizens = max(1, citizens)
    out: list[dict] = []

    def want(key: str, n) -> None:
        n = int(n or 0)
        # asked before (the mood kit's 5 logs, then the fort's 50): the rest of it, at this place
        n -= sum(w["count"] for w in out if w["key"] == key)
        if n > 0:
            out.append({"key": key, "count": min(n, 500)})

    def short(key: str, line, have) -> None:
        if have is not None:
            want(key, line - have)

    for w in mood_trade_wants(s):                    # a mood that waits now: a life
        want(w["key"], w["count"])
    food = (sum(int(st.get(k) or 0) for k in ("prepared_meals", "meat", "fish", "cheese", "eggs", "plants"))
            if "prepared_meals" in st else None)
    drink = _count(st, "drink")

    from planner_barren import barren, lines             # (0.118) where nothing grows: enough until the next caravan, before all else
    food_line, drink_line = lines(s, cfg, memory, citizens, citizens * conf(cfg, "trade_food_short_per_dwarf"),
                                  citizens * conf(cfg, "trade_drink_short_per_dwarf"))
    if food is not None and food_plenty(s, cfg, memory, citizens):
        food_line = 0
    first = 1000 if barren(memory, cfg) else 4
    meals = [("DRINK", drink_line, drink), ("FOOD", food_line, food)]
    # hunger or thirst near: what is short, the shorter first, before the mood kit (asked_wants:
    # planner_mood_kit fills it every cycle, mood or none) and before what isn't
    for key, line, have in sorted((m for m in meals if m[2] is not None and m[2] < first * citizens), key=lambda m: m[2]):
        want(key, line - have)
    urgent = len(out)                                # (0.110 4.2) a mood's and a hungry fort's go before a noble's
    # (0.118d) a fort without a forge has its soldiers' iron from the caravans alone: the War-hold of 27 Dec gave 400 of its 580
    # for a cut gem no mood waited for, with two helms on sale and three soldiers bareheaded for 20 months
    if conf(cfg, "trade_bare_first_on") and _count(gear, "forges") == 0 and player_rules(s).get("make_gear", True):
        first_men = min(int(conf(cfg, "trade_first_arms")), _count(gear, "on_duty") or 0)
        for key, held, sp in (("WEAPON:METAL", "armed", "weapons"), ("HELM:METAL", "helmed", "helms"), ("ARMOR:METAL", "armored", "body")):
            have, spare_n = _count(gear, held), _count(_d(gear.get("spare")), sp)
            if have is not None and spare_n is not None:
                want(key, first_men - have - spare_n)
    for w in asked_wants(memory):
        want(w["key"], w["count"])
    for w in reserve_trade_wants(s, cfg):
        if w["key"] != "SEEDS":
            # the kit's leather and logs only; the fort's own come at their places below
            want(w["key"], min(w["count"], KIT_MAX) if w["key"] in ("SKIN_TANNED", "WOOD") else w["count"])
    for key, line, have in reversed(meals):
        short(key, line, have)
    # (0.107) the first few soldiers with bare hands: a weapon each before metal and cloth
    ge_duty, ge_armed = _count(gear, "on_duty"), _count(gear, "armed")
    if ge_duty and ge_armed is not None and player_rules(s).get("make_gear", True):
        spare_w = _count(_d(gear.get("spare")), "weapons")
        if spare_w is not None:
            want("WEAPON:METAL", min(int(conf(cfg, "trade_first_arms")), ge_duty) - ge_armed - spare_w)
    for key, n in metal_trade_wants(s, cfg, traits):
        want(key, n)
    short("CLOTH", max(cfg["cloth_min"], citizens * cfg["cloth_per_dwarf"]), _count(st, "cloth"))
    from planner_armoury import leather_wanted         # (0.110 3.2) and the soldiers' quivers and waterskins
    short("SKIN_TANNED", max(cfg["trade_leather"], conf(cfg, "trade_leather_min")) + leather_wanted(s, cfg), _count(st, "leather"))
    # an anvil: only made at a forge that stands on one; the second forge's too
    forges = _count(gear, "forges")
    if forges is not None and forges < (2 if citizens >= 40 else 1) and _count(su, "anvils") == 0 and citizens >= 15:
        want("ANVIL", 1)
    if player_rules(s).get("make_gear", True):
        duty, spare = _count(gear, "on_duty"), _d(gear.get("spare"))
        for key, held, sp, most in (("WEAPON:METAL", "armed", "weapons", "trade_weapons_max"),
                                    ("ARMOR:METAL", "armored", "body", "trade_armor_max"),
                                    ("HELM:METAL", "helmed", "helms", "trade_armor_max")):
            have = _count(gear, held)
            if duty is not None and have is not None and _count(spare, sp) is not None:
                want(key, min(conf(cfg, most), duty - have - _count(spare, sp)))
    from planner_table import plot_seeds
    seeds = plot_seeds(s, cfg, _count(st, "seeds"))      # (0.112) a tree's seed grows on no plot
    if seeds is not None:
        want("SEEDS", conf(cfg, "trade_seeds_min") - seeds)
    for w in reserve_trade_wants(s, cfg):               # a fibre crop's seeds
        want(w["key"], w["count"])
    short("THREAD", cfg["trade_thread"], _count(st, "thread"))
    short("BAR:COAL", cfg["coke_when_fuel_below"], _count(su, "fuel"))
    wood, reach = _count(st, "wood"), _count(su, "wood_reach")
    short("WOOD", cfg["trade_wood"], wood)
    if reach is not None and reach < conf(cfg, "trade_wood_reach_min"):
        want("WOOD", cfg["trade_wood"] - reach)       # logs lying where nobody can walk are no logs
    if _d(_d(s.get("locations")).get("count")).get("HOSPITAL"):
        soap = _count(su, "soap")
        short("SOAP", cfg["soap_keep"], soap)
        if soap is not None and soap < cfg["soap_keep"] and not su.get("tallow") and not su.get("fat"):
            want("TALLOW", cfg["soap_keep"] - soap)
    return WIDE.wide_wants(s, cfg, citizens, out, urgent, memory)


def food_plenty(s: dict, cfg: dict, memory, citizens: int) -> bool:
    """(0.119) So much food at home that none is bought: `trade_food_plenty_per_dwarf` a head; under it the fort buys up to its
    `trade_food_short_per_dwarf`. The Monastery of 28 Dec asked for 376 with 624 in store for 100, had 963 meals a season later, and
    its piles were full. Never where nothing grows: there the caravans are the food."""
    from planner_barren import barren
    st = _d(s.get("stocks"))
    if "prepared_meals" not in st or barren(memory, cfg):
        return False
    food = sum(int(st.get(k) or 0) for k in ("prepared_meals", "meat", "fish", "cheese", "eggs", "plants"))
    return food >= conf(cfg, "trade_food_plenty_per_dwarf") * max(1, citizens)


def fallback_wants(cfg: dict, wants: list, plenty: bool = False) -> list[dict]:
    """What any fort can use, when nothing it lacks is on sale: food and drink
    last. (0.119) With plenty of food at home one stack of it, the very last: a deal never fails for want of something to buy."""
    have = {w["key"] for w in wants}
    out = [{"key": k, "count": min(int(n), 5) if plenty and k == "FOOD" else int(n)}
           for k, n in (_d(cfg.get("h5_trade_fallback_wants"))).items() if int(n) > 0 and k not in have]
    return sorted(out, key=lambda w: (w["key"] in ("FOOD", "DRINK"), plenty and w["key"] == "FOOD"))


# --- what to sell -----------------------------------------------------------------------------

def surplus(s: dict, cfg: dict, memory=None) -> dict:
    """{meals, helms, armor, shields}: what the fort can sell besides its
    crafts, over what it keeps; 0 where a count isn't known."""
    out = {"meals": 0, "helms": 0, "armor": 0, "shields": 0}
    st, su, dw = _d(s.get("stocks")), _d(s.get("supplies")), _d(s.get("dwarves"))
    citizens = _count(dw, "total")
    meals = [n for n in (_count(st, "prepared_meals"), _count(su, "meal_servings")) if n is not None]
    if conf(cfg, "trade_sell_meals") and citizens and meals:
        over = min(meals) - citizens * int(conf(cfg, "trade_meals_keep_per_dwarf"))
        from planner_farms_supply import meals_cap          # the farms' own surplus: none in an alarm or a crisis
        cap = meals_cap(memory, cfg)
        over = over if cap is None else min(over, cap)
        most, line = int(conf(cfg, "trade_meals_max")), int(conf(cfg, "trade_meals_keep_per_dwarf"))
        out["meals"] = max(0, min(most, over // 25 * 25))
        import planner_trade_city as CITY                   # (0.116c) a trading fort's lower line; what is for sale stays so
        out["meals"] = CITY.meals(s, cfg, memory, min(meals), citizens, out["meals"], line, most)
    gear = _d(_d(s.get("military")).get("gear"))
    duty, spare = _count(gear, "on_duty"), _d(gear.get("spare"))
    if duty is not None:                             # every soldier, those off duty too: none's helm is sold
        duty = max(duty, _count(_d(s.get("military")), "soldiers") or 0)
    import customs
    if conf(cfg, "trade_sell_armor") and duty is not None and customs.TABOO != customs.TABOO_ARMS:   # (dev109)
        for kind, held, sp, most in (("helms", "helmed", "helms", 40), ("armor", "armored", "body", 20),
                                     ("shields", "shielded", "shields", 20)):
            have, n = _count(gear, held), _count(spare, sp)
            if have is not None and n is not None:
                out[kind] = max(0, min(most, n - max(0, duty - have) - int(conf(cfg, "trade_armor_keep"))))
    return out


def _shut(s: dict, memory) -> bool:
    """A fort that doesn't trade (Trade -50 or lower, the hermits)."""
    from quirks import has_rule
    from planner_core import _traits
    traits = _traits(s) if isinstance(s.get("settings"), dict) else {}
    return ((traits.get("trade", 0) or 0) <= -50
            or has_rule(getattr(memory, "culture", None), "no_trade"))


def terms_for(s: dict, cfg: dict, memory) -> dict:
    """The terms the bridge should deal by now."""
    from planner_moods import mood_trade_wants
    from planner_ban_memory import terms as ban_terms     # (0.117) the kinds a noble forbids again and again
    from planner_stores import sell_terms                 # (0.111) every craft, the dearest load first
    must = []                       # a waiting mood's goods alone: the kit's (asked_wants) are bought within the cap
    for w in mood_trade_wants(s):
        if w["key"] not in must:
            must.append(w["key"])
    return {"retries": int(conf(cfg, "trade_retries")), "cap": float(conf(cfg, "trade_margin_cap")),
            **(surplus(s, cfg, memory) if not _shut(s, memory) else dict.fromkeys(("meals", "helms", "armor", "shields"), 0)),
            "keep_gems": int(conf(cfg, "trade_gems_keep")), "must": must[:12],
            **WIDE.good_terms(s, cfg, memory, _traits(s) if isinstance(s.get("settings"), dict) else {}),
            **sell_terms(s, cfg), **_for_barony(s, cfg, memory), **ban_terms(cfg, memory)}


def _for_barony(s: dict, cfg: dict, memory) -> dict:
    """(0.114) The worth still to be sold for a barony, while that alone lacks."""
    from planner_barony import export_lack
    n = 0 if _shut(s, memory) else export_lack(s, cfg)
    return {"export_lack": n} if n else {}


def _same(now: dict, want: dict) -> bool:
    """Close enough not to be sent again: the amounts drift every day."""
    for k in ("retries", "cap", "keep_gems"):
        if _num(now.get(k)) != want[k]:
            return False
    if "wide" in want or "wide" in now:                  # (0.110 4.2) goodwill
        if any((_num(now.get(k)) or 0) != (_num(want.get(k)) or 0) for k in ("good_share", "good_profit")):
            return False
    if any((now.get(k) is True) != (want.get(k) is True) for k in ("any_craft", "by_load")):      # (0.111)
        return False
    sold, lack = _num(now.get("export_lack")) or 0, want.get("export_lack", 0)
    if (sold > 0) != (lack > 0) or abs(sold - lack) > 100:
        return False                                     # (0.114; none in force, or none lacking, is never close enough)
    if set(_l(want.get("ban_kinds"))) != set(_l(now.get("ban_kinds"))):      # (0.117)
        return False
    if set(want["must"]) != set(x for x in _l(now.get("must")) if isinstance(x, str)):
        return False
    for k, slack, over in (("meals", 50, 25), ("helms", 5, 0), ("armor", 5, 0), ("shields", 5, 0)):
        have = _num(now.get(k)) or 0
        # selling more than there is to spare is never close enough (0.114: but one step of meals, eaten and cooked daily)
        if have > want[k] + (over if want[k] else 0) or want[k] - have >= slack:
            return False
    return True


def take_back(tr: dict, proposals: list) -> None:
    """trade_on is off and the bridge still has terms: the plain deal again."""
    proposals.append(Proposal("trade_terms", {"type": "trade_terms", "off": True},
                              "the trade's new terms are switched off: back to the plain deal", 1))


def trade_terms_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    """The terms sent when a caravan is about and they differ from those in
    force (trade.terms: false none, absent: a bridge without them)."""
    tr = _d(s.get("trade"))
    if "terms" not in tr:
        return
    now = tr.get("terms")
    now = now if isinstance(now, dict) else None
    if not enabled(ctx.cfg):
        return                                       # planner_trade takes them back
    if not tr.get("depot") or not [c for c in _l(tr.get("caravans")) if isinstance(c, dict)]:
        return
    want = terms_for(s, ctx.cfg, ctx.memory)
    if not want["must"] and _shut(s, ctx.memory):
        return                                       # no trade at all: nothing to set
    if now is not None and _same(now, want):
        return
    title = f"; goods worth {want['export_lack']} still to be sold for a barony" if want.get("export_lack") else ""
    sells = [f"{want[k]} {w}" for k, w in (("meals", "meals"), ("helms", "spare helms"), ("armor", "spare armour"),
                                           ("shields", "spare shields")) if want[k]]
    proposals.append(Proposal("trade_terms", {"type": "trade_terms", **want},
                              f"a caravan is about: a refused offer is made again up to {want['cap']:g} times the "
                              "price" + (", and " + ", ".join(sells) + " are for sale" if sells else "") + title, 1))


# --- the visit's hauling, and something to sell (0.107) ------------------------------------

def dealt(tr: dict, cs: list, cfg: dict) -> bool:
    """The caravan at the depot has been dealt with and no other is about: what
    goes out to the depot now only comes back (5 Dec: 380 hauls after the
    deal in the six forts, some 1700 goods out and in again). (0.119 f) Two at
    the depot, both dealt with, too: `fresh` is true while any there is not
    (old fort A 258: 249 loads after both deals, in two visits)"""
    return (enabled(cfg) and bool(conf(cfg, "trade_stop_after_deal")) and len(cs) > 0
            and all(str(c.get("state")) == "AtDepot" for c in cs) and _d(tr.get("trader")).get("fresh") is False)


def goods_wait(s: dict, tr: dict, cfg: dict, memory) -> str:
    """Why the trade screen isn't opened yet, or "": the goods that pay for the
    deal are still on their way (B, Malachite 253: an alarm's three weeks indoors,
    the trader first at the depot, "none of the fort's crafts are at the depot",
    and 66 of them there the next days; a visit gives one deal), at most
    trade_goods_wait_days; with nothing there at all and nothing coming, the
    screen stays shut (it would only use the visit up)."""
    days = float(conf(cfg, "trade_goods_wait_days"))
    here, coming = _count(tr, "at_depot"), _count(tr, "goods_coming")
    if not enabled(cfg) or days <= 0 or here is None or coming is None:
        return ""                    # an older bridge, or unread: as before
    e = ext(memory, True)
    now = abs_tick(s)
    since = _num(e.get("wait_since"))
    if since is None or not 0 <= now - since < 40 * TICKS_PER_DAY:
        since = e["wait_since"] = now
    if here == 0 and coming == 0:
        return "none of the fort's goods are at the depot, and none on the way"
    if here == 0:                    # (0.118) opened with nothing to pay with, the visit was used up as the goods came in
        return f"{coming} of the fort's goods are still on their way to the depot, and none is there yet"
    import planner_trade_city as CITY
    # (0.118t) nine in ten there, as the city: at half, up to half of the load came in after the visit's one deal
    if coming * 9 > here and now - since < days * TICKS_PER_DAY or CITY.wait(s, cfg, memory, here, coming, now - since):
        return f"{coming} of the fort's goods are still on their way to the depot ({here} there)"
    return ""


def nothing_came(s: dict, tr: dict, cfg: dict, memory) -> bool:
    """(0.118) None of the fort's goods is at the depot, and none on the way, or nothing has come of those on the way for
    trade_goods_wait_days (one hauling job left of an alarm held up the food of a barren fort): the hauling begins again."""
    here, coming, days = _count(tr, "at_depot"), _count(tr, "goods_coming"), float(conf(cfg, "trade_goods_wait_days"))
    e = ext(memory, True) if memory is not None else {}
    if here != 0 or not coming:
        e.pop("none_came", None)
        return here == 0 and coming == 0
    if not enabled(cfg) or days <= 0:
        return False
    was, now = _l(e.get("none_came")), abs_tick(s)          # [since, how many were on the way]: a new load has its own days
    if len(was) != 2 or coming > was[1] or not 0 <= now - was[0] < 40 * TICKS_PER_DAY:
        was = [now, coming]
    e["none_came"] = [was[0], coming]
    return now - was[0] >= days * TICKS_PER_DAY


def kept_cups(s: dict, cfg: dict) -> int:
    """(0.109) The free cups that don't go to a caravan. The bench, 23 Dec: 48 free cups, all
    taken to the depot for 27 days and nine sold; the next day five of eleven had drunk without
    one, none was free, and ten were ordered. A location's own (never for sale) aren't counted."""
    if not enabled(cfg) or not conf(cfg, "trade_cups_home"):
        return 0
    cl = _d(_d(s.get("needs")).get("clothing"))
    free = _count(cl, "free_cups")
    if free is None:
        return 0                     # not counted: as before
    free -= _count(_d(_d(cl.get("free_cups_detail")).get("why")), "location") or 0
    pop = _count(_d(s.get("dwarves")), "total") or 0
    return max(0, min(free, max(min(10, pop), -(-pop // 3))))


FIRST_WINDOW = (201_600 - 70 * TICKS_PER_DAY, 201_600 + 12 * TICKS_PER_DAY)     # before the home caravan (Limestone)
FIRST_ORDER = 12                # orders of rock mugs (each makes several)
FIRST_WOOD = 8                  # (0.118) orders of wooden crafts where there is no stone at all
FIRST_AGAIN = 21                # days between two of them, two a year


def first_caravan_due(s: dict, cfg: dict, citizens: int, memory=None) -> bool:
    """(0.111) A depot before the first autumn, also in a fort of five to nine or without farms yet: DF sends the caravan
    from home whatever the fort's size (B, 250: its depot placed on 20 Limestone, the merchants came on the 26th, met
    by a depot six days old and goods still on their way). From midsummer to the middle of Limestone, with food in store."""
    if not enabled(cfg) or not conf(cfg, "trade_first_depot") or citizens < 5 or s.get("civ_alert") is True:
        return False
    tick = _d(s.get("date")).get("tick")
    from planner_barren import barren
    from planner_core import food_per_dwarf
    drink = _count(_d(s.get("stocks")), "drink")
    if barren(memory, cfg):              # (0.118) nothing grows here: the caravan is the food, whatever is left of it now
        return isinstance(tick, int) and tick < 201_600 + 40 * TICKS_PER_DAY
    return (isinstance(tick, int) and FIRST_WINDOW[0] <= tick < 201_600 + 14 * TICKS_PER_DAY
            and food_per_dwarf(s) >= 4 and drink is not None and drink >= 2 * citizens)


def first_goods_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    """Rock mugs for the autumn caravan. The six forts met their first one with
    0-31 goods worth 0-440 (a young fort made none to sell: planner_trade's
    crafts wait for idle hands and a fed fort), and F, with none, bought nothing.
    Mugs, not rings and figurines: those stay home while dwarves want a trinket."""
    cfg, memory = ctx.cfg, ctx.memory
    want = int(conf(cfg, "trade_first_goods"))
    d = _d(s.get("date"))
    tick, year = d.get("tick"), d.get("year")
    from planner_barren import barren
    bare = bool(barren(memory, cfg))              # (0.118) nothing grows: the goods buy the year's food, and hunger is no reason to wait
    if not enabled(cfg) or want <= 0 or not isinstance(tick, int) or not (0 if bare else FIRST_WINDOW[0]) <= tick < FIRST_WINDOW[1]:
        return
    want *= 4 if bare else 1
    if _shut(s, memory):
        return
    from planner_core import _has_shop, food_per_dwarf, queued, stone_short
    pop = _count(_d(s.get("dwarves")), "total") or 0
    drink = _count(_d(s.get("stocks")), "drink")
    # (0.118) over an aquifer under the whole land there is no stone to be had: figures of wood, if logs are to spare
    wood = (stone_short(s, 1) and conf(cfg, "trade_first_wood") is True
            and (_count(_d(s.get("stocks")), "wood") or 0) >= FIRST_WOOD + 5 + pop)
    if (pop < 5 or not _has_shop(_d(s.get("buildings")), "Craftsdwarfs") or not wood and stone_short(s, FIRST_ORDER + 10)
            or not bare and (food_per_dwarf(s) < 4 or drink is None or drink < 4 * pop)):
        return
    tr = _d(s.get("trade"))
    # without a depot the goods aren't counted yet: the year's two orders bound it
    # (0.118) without the cups that stay home: 30 free mugs in a fort of 90 were goods enough here and none to haul there
    if max(0, (_count(tr, "goods") or 0) - kept_cups(s, cfg)) + (_count(tr, "at_depot") or 0) >= want:
        return
    # (0.107.3) the dwarves' own trinkets (stone_crafts) stay home: they are no goods, and never in the way
    # (0.118n) nor are mugs on order with the last stone gone: they are not made, and the wood was not asked for
    if not isinstance(s.get("orders"), list) or queued(s, {"wood_crafts" if wood else "stone_mugs"}) \
            or any(_d(p.action).get("recipe") in ("stone_mugs", "wood_crafts") for p in proposals):
        return
    e = ext(memory, True)
    had = [t for t in _l(e.get("first_goods")) if isinstance(t, int) and 0 <= abs_tick(s) - t < 200 * TICKS_PER_DAY]
    if len(had) >= (4 if bare else 2) or (had and abs_tick(s) - had[-1] < FIRST_AGAIN * TICKS_PER_DAY):
        return
    if wood:
        proposals.append(Proposal("first_goods", {"type": "work_order", "recipe": "wood_crafts", "amount": FIRST_WOOD},
                                  f"the autumn caravan is due, the fort has {_count(tr, 'goods') or 0} goods to sell and no stone: "
                                  f"{FIRST_WOOD} orders of wooden crafts", 5, True))
        return
    proposals.append(Proposal("first_goods", {"type": "work_order", "recipe": "stone_mugs", "amount": FIRST_ORDER},
                              f"the autumn caravan is due and the fort has {_count(tr, 'goods') or 0} goods to sell: "
                              f"{FIRST_ORDER} orders of rock mugs", 5, True))


def first_goods_filter(s: dict, ctx, proposals: list, notes: list) -> None:
    """(0.107.3) One craftsdwarf's shop, and the mugs for the autumn caravan on order: no new
    trinkets beside them (six forts, 250: 20 stone and 15 wooden crafts, 20 pots and 10 mugs
    at one shop took some 80 days, 16 of 20 crafts left after 56)."""
    from planner_barren import barren
    d, cfg = _d(s.get("date")), ctx.cfg
    tick = d.get("tick")
    if not enabled(cfg) or int(conf(cfg, "trade_first_goods")) <= 0 or not isinstance(tick, int) \
            or not (0 if barren(ctx.memory, cfg) else FIRST_WINDOW[0]) <= tick < FIRST_WINDOW[1]:
        return
    from planner_core import queued, shop_count
    e = ext(ctx.memory)
    lately = any(isinstance(t, int) and 0 <= abs_tick(s) - t < 82 * TICKS_PER_DAY for t in _l(e.get("first_goods")))
    if not (any(p.rule == "first_goods" for p in proposals) or (lately and queued(s, {e.get("first_kind") or "stone_mugs"}))) \
            or shop_count(_d(s.get("buildings")), "Craftsdwarfs") > 1:
        return
    kept = [p for p in proposals if p.rule not in ("trinket_orders", "needs_finery")]
    if len(kept) < len(proposals):
        proposals[:] = kept
        notes.append("no new trinkets while the one craftsdwarf's shop makes the goods for the autumn caravan")


def record_first_goods(action: dict, reply: dict, memory, now: int) -> None:
    """The order is counted once the bridge took it (its rule isn't in the
    action: the recipe and the season say it)."""
    a = _d(action)
    if a.get("type") == "cancel_work_order" and a.get("sale") == (ext(memory).get("first_kind") or "stone_mugs") and _d(reply).get("cancelled"):
        # (0.107.4) taken off for something needed (planner_work_clash.sale_yields): not made, asked again
        e = ext(memory, True)
        e["first_goods"] = _l(e.get("first_goods"))[:-1]
        return
    if a.get("type") == "work_order" and (a.get("recipe"), a.get("of", a.get("amount"))) in (("stone_mugs", FIRST_ORDER), ("wood_crafts", FIRST_WOOD)) \
            and _d(reply).get("ok") and not _d(reply).get("dry_run"):
        e = ext(memory, True)
        e["first_goods"] = [t for t in _l(e.get("first_goods")) if isinstance(t, int)][-3:] + [now]
        e["first_kind"] = a["recipe"]
