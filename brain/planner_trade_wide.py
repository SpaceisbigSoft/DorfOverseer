"""(0.110, 4.2) Trade that matters: bigger wants, the goods the agreements pay for, and the
civilisations' feelings read and answered.

The night of 23-24 Dec, 62 deals: 58 closed, 25,000 bought in all, while each autumn caravan
carried 70-220 leather at 5-7 apiece (15 at most were taken) and up to 5,000 worth of crafts
lay at the depot. DF's own line on arrival ("Overall trade sentiments are ...") fell every
year in every fort and for every civilisation, "lukewarm" to "terrible" by 255; nothing read it.
DF judges by what the merchants gain against what they came with (the wiki, Trade).
(The first caravans' four lost deals, y250, were made by 0.105.152: the second offer of 0.106
and the wait for the goods of 0.107 came after; here a people never dealt with is asked at 1.5,
which none of 16 refused.)

  * wide_wants    after what the fort lacks: a mandate's leather and bars, leather for a hide a
                  dwarf, drinks and seeds it has none of, bars of any metal, an anvil, thread;
  * good_terms    what may be given over the price: more the worse they feel (lua give_target);
  * exports       the crafts made anyway are of the kind an agreement pays for, and ten a month
                  through the year;
  * note_feelings each new word kept by civilisation and written in the journal.

`tradewide_on` off: none of it. State: memory.ext["tradewide"] = {"feel": {civ: [word, year]}, "log": []}.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import Proposal, TICKS_PER_DAY, _has_shop, abs_tick, queued, stone_short

CONFIG = {
    "tradewide_on": True,
    "tradewide_cut_off_days": 1,            # (0.118c) a merchant who can reach neither depot nor edge so long: taken to the depot (0: never)
    "tradewide_leather_per_dwarf": 0.8,     # leather bought up to this many a dwarf...
    "tradewide_leather_max": 80,            # ...and at most
    "tradewide_drinks": 75,                 # units of drinks the fort has none of, a visit
    "tradewide_seeds": 10,
    "tradewide_bags": 20,                   # (0.111) empty bags kept, one for four dwarves
    "tradewide_bars": 20,                   # bars of any metal, while there is a forge
    "tradewide_steel_a_level": 10,          # (0.111) steel bars kept for each level (from 3 on) the wealth has reached
    "tradewide_first_margin": 1.5,          # asked of a people never dealt with
    "tradewide_goods": 1.5,                 # times the crafts taken to the depot at a time (the dearest first)
    "tradewide_export_pct": 120,            # an agreement's price from which a kind is made for it
    "tradewide_export_days": 28,            # between two orders of it
    "tradewide_export_amount": 10,
    "tradewide_caravan_days": 14,           # a caravan leaving this long is told to walk off (28 without)
}

# DF's words from worst to best, as far as the logs know them; any other word is a good one
WORDS = ("terrible", "tenuous", "lukewarm", "cautious")
# by the word's place: (share of the goods at the depot that may go over the price, the gain aimed at of what they came with)
GOOD = ((0.6, 0.15), (0.5, 0.12), (0.4, 0.10), (0.3, 0.08))
GOOD_UNKNOWN, GOOD_WELL = (0.3, 0.08), (0.15, 0.04)

# an agreement's item -> the craft a craftsdwarf makes of rock (all of them goods the AI takes to the depot)
EXPORTS = {"FIGURINE": "stone_figurine", "SCEPTER": "stone_scepter", "CROWN": "stone_crown", "AMULET": "stone_amulet",
           "BRACELET": "stone_bracelet", "RING": "stone_ring", "EARRING": "stone_earring", "GOBLET": "stone_mugs",
           "TOY": "stone_toy"}
WARES = ("metal_crafts", "bone_crafts", "wood_crafts")       # (0.112) made to sell where no agreement asks (planner_trade_more.ware)
CRAFT_RULES = ("crafts", "idle", "export")


def on(cfg) -> bool:
    return bool(_d(cfg).get("tradewide_on"))


def _n(v, default=0) -> int:
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else default


def _opt(cfg, key):
    v = _d(cfg).get(key)
    return CONFIG[key] if v is None else v


def _ext(memory) -> dict:
    if memory is None:
        return {"feel": {}, "log": []}
    if not isinstance(getattr(memory, "ext", None), dict):
        memory.ext = {}
    e = memory.ext.get("tradewide")
    if not isinstance(e, dict):
        e = memory.ext["tradewide"] = {}
    if not isinstance(e.get("feel"), dict):
        e["feel"] = {}
    if not isinstance(e.get("log"), list):
        e["log"] = []
    return e


# --- how they feel -----------------------------------------------------------------------

def rank(word):
    """0 the worst .. 3, 4 for any better word; None for no word at all."""
    if not word:
        return None
    w = str(word).lower()
    return next((i for i, x in enumerate(WORDS) if x in w), len(WORDS))


def note_feelings(s: dict, memory, cfg: dict) -> None:
    if not on(cfg) or memory is None:
        return
    e = _ext(memory)
    names = {str(c.get("id")): c.get("name") for c in _l(_d(s.get("world")).get("civs")) if isinstance(c, dict)}
    home = _d(s.get("trade")).get("home_civ")
    lv = arms_level(s)
    if lv > _n(e.get("level")):                      # (0.111) said once a level
        e["level"] = lv
        e["log"].append({"kind": "danger_level", "level": lv,
                         "text": f"the fort's wealth has reached level {lv} of 5 on the scale that draws sieges: "
                                 f"{lv * _n(_opt(cfg, 'tradewide_steel_a_level'))} bars of steel are kept for its soldiers"})
    for civ, f in _d(_d(s.get("trade")).get("feelings")).items():
        f = _d(f)
        word, year = f.get("word"), f.get("year")
        old = _l(e["feel"].get(str(civ)))
        if not isinstance(word, str) or old == [word, year]:
            continue
        a, b = rank(old[0]) if old else None, rank(word)
        e["feel"][str(civ)] = [word, year]
        who = names.get(str(civ)) or ("our own people" if home is None or str(home) == str(civ) else f"civ {civ}")
        turn = "" if a is None or a == b else " (worse than before)" if b < a else " (better than before)"
        e["log"].append({"kind": "trade_feeling", "civ": civ, "name": who, "word": word, "rank": b, "before": old[0] if old else None,
                         "text": f"{who}: trade sentiments are {word}{turn}"})
    del e["log"][:-12]


def journal(s: dict, memory) -> list:
    e = _ext(memory)
    out, e["log"] = e["log"], []
    return out


def here(s: dict) -> list:
    """The civs (ids as strings) whose caravans are about."""
    return [str(c.get("civ_id")) for c in _l(_d(s.get("world")).get("caravans"))
            if isinstance(c, dict) and c.get("civ_id") is not None and not c.get("tribute")]


def good_terms(s: dict, cfg: dict, memory, traits: dict) -> dict:
    """The terms' goodwill for the caravan about; the worst feeling of those here."""
    if not on(cfg):
        return {}
    feel = _ext(memory)["feel"] if memory is not None else {}
    ranks = [r for r in (rank(_l(feel.get(c))[0] if _l(feel.get(c)) else None) for c in here(s)) if r is not None]
    share, profit = GOOD_UNKNOWN if not ranks else GOOD_WELL if min(ranks) >= len(GOOD) else GOOD[min(ranks)]
    from planner_trade_feel import home_profit                 # (0.118) our own people, whom no envoy wins back
    profit = home_profit(s, cfg, memory, profit)
    # a grasping fort gives less over the price, a generous one more
    f = max(0.3, min(1.15, 1 - (_d(traits).get("greed", 0) or 0) / 200))
    from planner_slider_deeds import goodwill                  # (0.111 7.2) Trade focus +50
    f *= goodwill(traits, cfg)
    return {"wide": True, "good_share": round(min(share * f, max(share, 0.7)), 2),
            "good_profit": round(min(profit * f, 0.3), 3)}         # (0.118t) lua GOOD_PROFIT_MAX: over it the terms never matched, sent every cycle


def first_margin(memory, civ, margin: float, cfg: dict) -> float:
    """The margin for a people the fort never dealt with."""
    from planner_trade_terms import conf, ext
    if not on(cfg) or civ is None or str(civ) in _d(ext(memory).get("civs")):
        return margin
    return round(min(float(conf(cfg, "trade_margin_cap")), max(margin, float(_opt(cfg, "tradewide_first_margin")))), 2)


# --- what is bought besides ----------------------------------------------------------------

def wide_wants(s: dict, cfg: dict, citizens: int, wants: list, urgent: int = 0, memory=None) -> list:
    """`wants` (what the fort lacks) with a mandate's needs after its first `urgent` (a mood that
    waits, hunger, thirst) and the wider wants at its end."""
    from planner_mandates import wants as mandate_wants
    noble = [dict(w) for w in mandate_wants(s, cfg, memory)]
    got: dict = {}
    for w in noble:
        got[w["key"]] = got.get(w["key"], 0) + w["count"]
    out = [dict(w) for w in wants[:urgent]] + noble
    for w in wants[urgent:]:                         # (the same goods asked further down: less what is asked already)
        less = min(got.get(w["key"], 0), w["count"])
        if less:
            got[w["key"]] -= less
        if w["count"] > less:
            out.append(dict(w, count=w["count"] - less))
    from features.f_court import wants as court_wants          # (0.110 6.5) gold and silver for the court's statues
    out += court_wants(cfg, memory)
    if not on(cfg):                                  # (a mandate's goods are bought by its own switch)
        return out
    st, su = _d(s.get("stocks")), _d(s.get("supplies"))
    gear = _d(_d(s.get("military")).get("gear"))

    def more(key: str, n) -> None:
        n = _n(n) - sum(w["count"] for w in out if w["key"] == key)
        if n > 0:
            out.append({"key": key, "count": min(n, 200)})
    if isinstance(st.get("leather"), int):
        line = min(_n(_opt(cfg, "tradewide_leather_max")), int(citizens * float(_opt(cfg, "tradewide_leather_per_dwarf"))))
        more("SKIN_TANNED", line - st["leather"])
    if isinstance(st.get("drink"), int):             # (a store nobody read is no want)
        more("DRINK:NEW", _opt(cfg, "tradewide_drinks"))
    if isinstance(st.get("seeds"), int):
        more("SEEDS:NEW", _opt(cfg, "tradewide_seeds"))
        more("SEEDS:PLUMP", _opt(cfg, "tradewide_seeds"))      # (0.111) none sold as such while the fort has twenty
    if isinstance(su.get("empty_bags"), int):
        more("BAG", min(_n(_opt(cfg, "tradewide_bags")), max(5, citizens // 4)) - su["empty_bags"])
    if gear.get("forges"):
        if su.get("anvils") == 0 and citizens >= 30:
            more("ANVIL", 1)
        more("BAR:METAL", _opt(cfg, "tradewide_bars"))
        steel = _d(gear.get("bars")).get("STEEL")
        if arms_level(s) and (steel is None or isinstance(steel, int)):       # (0.111) what draws sieges pays for steel
            more("BAR:STEEL", _n(_opt(cfg, "tradewide_steel_a_level")) * arms_level(s) - _n(steel))
    if isinstance(st.get("thread"), int):
        more("THREAD", 20 - st["thread"])
    from planner_slider_deeds import hoard_wants               # (0.111 7.2) Greed +50: gems, gold and silver, last of all
    from planner_trade_more import wear_wants                  # (0.112) spare clothes of a dwarf's size
    return out + wear_wants(s, cfg, citizens) + hoard_wants(s, cfg)


def arms_level(s: dict) -> int:
    """(0.111) How far the fort's wealth has gone on DF's scale of sieges (lua/ai-siege-odds.lua: 0-5): from 3 on, with
    soldiers to wear it, more steel is kept the higher it stands. 0: nothing asked."""
    from planner_core import player_rules
    n = _n(_d(_d(_d(s.get("siege_odds")).get("levels")).get("wealth")).get("level"))
    return n if n >= 3 and _n(_d(s.get("military")).get("soldiers")) >= 10 and player_rules(s).get("make_gear", True) else 0


# --- what is made for them -------------------------------------------------------------------

def best_export(s: dict, memory, cfg: dict):
    """(item, recipe, percent, civ) of the craft the agreements pay the most for, or None."""
    from planner_bans import banned_items
    from planner_world import export_wishes
    banned = banned_items(s)
    best = None
    for item, w in export_wishes(s, memory).items():
        w = _d(w)
        pct = _n(w.get("pct"))
        if item in EXPORTS and item not in banned and pct >= _n(_opt(cfg, "tradewide_export_pct")) \
                and (best is None or pct > best[2]):
            best = (item, EXPORTS[item], pct, w.get("civ"))
    return best


def for_sale(p) -> bool:
    """Is this order made only to be sold (an export, or crafts for idle hands)? It waits for hands like all luxury."""
    return p.rule == "export_stock" or (p.rule in CRAFT_RULES and p.action.get("recipe") in EXPORTS.values())


def exports(s: dict, ctx, proposals: list, notes: list) -> None:
    """(filter) Rock crafts ordered for idle hands are of the kind paid for."""
    cfg = ctx.cfg
    if not on(cfg):
        return
    for p in proposals:
        if p.action.get("type") == "inner_depot":
            p.action = dict(p.action, mend=True)            # lua/ai-depot-spot.lua
            step = _d(s.get("inner_depot")).get("step")
            if step in ("dig", "depot"):                    # (0.110 r3) named, so that a rest of this step never holds the gate's
                p.action["step"] = step
    crafts = [p for p in proposals if p.rule in CRAFT_RULES and p.action.get("recipe") == "stone_crafts"]
    if not crafts:
        return
    b = best_export(s, ctx.memory, cfg)
    if not b or queued(s, {b[1]}) > 0:
        return
    p = crafts[0]
    p.action = dict(p.action, recipe=b[1])
    p.reason = f"{p.reason} ({b[0].lower()}s: {b[3] or 'a caravan'} pays {b[2]}% for them)"


def export_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    """Ten of the best-paid craft a month, all year, while rock and drink are there and no alarm is up."""
    cfg, memory = ctx.cfg, ctx.memory
    if not on(cfg) or s.get("civ_alert") or not isinstance(s.get("orders"), list):
        return
    from planner_trade_terms import _shut
    b = best_export(s, memory, cfg)
    from planner_trade_more import precious_ore, short_of, ware
    from planner_slider_deeds import trade_more                # (0.111 7.2) Trade focus +100: twice as many
    n = _n(_opt(cfg, "tradewide_export_amount")) * trade_more(s, cfg)
    if _shut(s, memory):
        return
    low = short_of(s, cfg)                                     # (0.112) little to sell, whatever the agreements pay for
    ore = precious_ore(s, cfg) if low and not any(p.action.get("recipe") == "smelt_ore" for p in proposals) else None
    if ore:
        proposals.append(Proposal("export_ore", {"type": "work_order", "recipe": "smelt_ore", "amount": ore[1], "material": f"INORGANIC:{ore[0]}"},
                                  f"the goods to sell are worth {low[0]}, a caravan's shopping some {low[1]}: smelt {ore[1]} "
                                  f"{ore[0].lower().replace('_', ' ')} into bars for crafts (worth far more than rock's)", 6, True))
    from planner_trade import precious_metal
    from features.f_court import holds_metal
    spare = not holds_metal(s, memory, cfg)
    metal = precious_metal(s, cfg) if low and spare else None            # (a forge's work, and worth more than any agreement's rock)
    from planner_trade_city import in_the_way                  # (0.116c) amulets for the dwarves themselves held it up all winter
    held = in_the_way(s, cfg, {*EXPORTS.values(), *WARES, "stone_crafts"}, {"stone_mugs", "stone_figurine", "stone_scepter", "stone_crown", "stone_toy", "metal_crafts"})
    if not (metal or _has_shop(_d(s.get("buildings")), "Craftsdwarfs")) or queued(s, held) > 0:
        return
    if metal or stone_short(s, n + 20):
        b = None
    e, now = _ext(memory), abs_tick(s)
    last = e.get("export")
    if isinstance(last, int) and 0 <= now - last < _n(_opt(cfg, "tradewide_export_days")) * TICKS_PER_DAY:
        return
    made = ware(s, cfg, n, _n(_d(s.get("dwarves")).get("total")), spare) if low and not b else None
    if made:
        proposals.append(Proposal("export_stock", {"type": "work_order", **made[0]},
                                  f"the goods to sell are worth {low[0]}, a caravan's shopping some {low[1]}: {made[0]['amount']} orders of "
                                  f"goods of {made[1]} for the next one", 6, True))
    if not b:
        return
    proposals.append(Proposal("export_stock", {"type": "work_order", "recipe": b[1], "amount": n},
                              f"{b[3] or 'a caravan'}'s agreement pays {b[2]}% for {b[0].lower()}s: {n} made for the next caravan",
                              6, True))


def record(action, reply, memory, now) -> None:
    a = _d(action)
    if a.get("type") == "work_order" and a.get("recipe") in (*EXPORTS.values(), *WARES) and _d(reply).get("ok") and not a.get("dry_run") \
            and _d(reply).get("_rule") in (None, "export_stock", *CRAFT_RULES):      # (0.118t) a tavern's mugs and the dwarves' rings held the goods up a month
        _ext(memory)["export"] = now


def stuck_days(cfg: dict, days: int) -> int:
    """How long a caravan may be leaving before its merchants are told to walk off (planner_outside)."""
    return min(days, _n(_opt(cfg, "tradewide_caravan_days"))) if on(cfg) else days
