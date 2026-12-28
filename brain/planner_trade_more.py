"""(0.112, 4.2) What the caravans of the night of 23-24 Dec left on the table, and every visit written down.

62 caravans in four forts, 58 deals, 24,949 bought (tools/caravan_rows.py prints them, a row each):

    whose        deals   bought a deal   what held it
    humans          17   1,006           nine times all the fort had at the depot was given
    our own         23   303             90-230 leather there, up to 4,000 of the fort's goods unused: nothing more was wanted
    elves           18    48             100-230 goods there, no want of the fort's among them but fruit and logs

  * wear_wants    clothes of a dwarf's size (our own people's and the elves'; humans' are too big): a spare
                  piece a dwarf of what covers body, legs and feet, less what lies free;
  * short_of      goods to sell kept in store, whether an agreement pays for a kind or not: the fort of 257-258 stood at
                  1,400 to 2,400 worth, under what one caravan's shopping costs;
  * visits        one journal line a caravan: came, reached the depot, hauled, offered, bought, left, or why
                  nothing was traded.

`trademore_on` off: none of it. State: memory.ext["trademore"] = {"now": {people: visit}, "log": [], "sum": {}}.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, abs_tick

CONFIG = {
    "trademore_on": True,
    "trademore_wear": 40,                   # pieces of a kind bought a visit at most
    "trademore_stock_a_dwarf": 45,          # worth of goods to sell kept in store, a dwarf...
    "trademore_stock": 4500,                # ...and at most
    "trademore_hauled": 8000,               # (0.113) goods worth so much on their way to one caravan: no more (the dearest of 59 deals: 4,816)
}
# the wardrobe's name (needs.clothing.wearable) -> the bridge's (lua/ai-feat-trade.lua wear_category), pieces a dwarf
WEAR = (("body", "WEAR:BODY", 1), ("legs", "WEAR:LEGS", 1), ("shoes", "WEAR:FEET", 2))


def _n(v, default=0) -> int:
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else default


def _opt(cfg, key):
    v = _d(cfg).get(key)
    return CONFIG[key] if v is None else v


def hauled_enough(memory, cfg: dict) -> int:
    """(0.113) The worth taken to the caravan that is here, once it is more than any deal takes; else 0. B y258: 10,042 in the
    first load, four more loads of 251 goods behind it; 790 paid, and nine calls to carry 338 goods back out."""
    if not _opt(cfg, "trademore_on") or memory is None:
        return 0
    here = [v for v in _ext(memory)["now"].values() if isinstance(v, dict) and not v.get("traded")]
    # (two at once share the depot, and record() puts every load to one of them: so much for each, together)
    n = sum(_n(v.get("hauled_value")) for v in here)
    return n if here and n >= _n(_opt(cfg, "trademore_hauled")) * len(here) else 0


# --- clothes to buy -----------------------------------------------------------------------

def wear_wants(s: dict, cfg: dict, citizens: int) -> list:
    """The spare clothes the fort hasn't; none where the wardrobe isn't counted."""
    if not _opt(cfg, "trademore_on"):
        return []
    free = _d(_d(_d(s.get("needs")).get("clothing")).get("wearable"))
    out = []
    for part, key, each in WEAR:
        r = _d(free.get(part))
        if not isinstance(r.get("stockpile"), int):
            continue
        n = min(_n(_opt(cfg, "trademore_wear")), citizens * each - r["stockpile"] - _n(r.get("workshop")))
        if n > 0:
            out.append({"key": key, "count": n})
    return out


# --- goods to sell ------------------------------------------------------------------------

def short_of(s: dict, cfg: dict):
    """(worth in store, worth wanted) when the fort has too little to sell; None otherwise."""
    if not _opt(cfg, "trademore_on"):
        return None
    tr = _d(s.get("trade"))
    have, people = tr.get("goods_value"), _n(_d(s.get("dwarves")).get("total"))
    if not tr.get("depot") or not isinstance(have, (int, float)) or isinstance(have, bool) or people < 10:
        return None
    import planner_trade_city as CITY                          # (0.116c) a trading fort's caravan is worth more shopping
    want = min(_n(_opt(cfg, "trademore_stock")), people * _n(_opt(cfg, "trademore_stock_a_dwarf")) * CITY.stock(s, cfg))
    from planner_barony import stock_wanted                    # (0.114) what a barony still asks to be sold
    want = max(want, stock_wanted(s, cfg, _n(_opt(cfg, "trademore_stock"))))
    return None if have >= want else (int(have), want)


def ware(s: dict, cfg: dict, n: int, citizens: int, precious: bool = True):
    """({recipe, amount, material}, of what) for goods to sell: gold and silver to spare first (a craft is worth its
    material), then rock (the fort of 258 had 351 stones, all but a few of them ores and clays the masons leave alone),
    then bone and wood; None when nothing is to spare. `precious` False: gold and silver are kept for the court."""
    from planner_bans import banned_items
    from planner_core import stone_short
    from planner_trade import precious_metal
    metal = precious_metal(s, cfg) if precious else None
    if metal:
        over = _n(_d(_d(_d(s.get("military")).get("gear")).get("all_bars")).get(metal)) - _n(_d(cfg).get("precious_crafts_bars"))
        return {"recipe": "metal_crafts", "amount": max(3, min(n, over)), "material": f"INORGANIC:{metal}"}, metal.lower().replace("_", " ")
    if not stone_short(s, n + 20):
        banned = banned_items(s)
        # mugs: three to a stone, and no dwarf keeps them for a trinket; else what the nobles let out
        for item, recipe in (("GOBLET", "stone_mugs"), ("FIGURINE", "stone_figurine"), ("SCEPTER", "stone_scepter"), ("CROWN", "stone_crown")):
            if item not in banned:
                return {"recipe": recipe, "amount": n}, "rock"
        return None
    if _n(_d(s.get("needs")).get("bones")) >= n + _n(_d(cfg).get("bone_crafts_min")):
        return {"recipe": "bone_crafts", "amount": n}, "bone"
    if _n(_d(s.get("stocks")).get("wood")) - citizens * float(_d(cfg).get("wood_per_dwarf") or 1) >= n + 5:
        return {"recipe": "wood_crafts", "amount": n}, "wood"
    return None


PRECIOUS_ORES = ("NATIVE_PLATINUM", "NATIVE_GOLD", "NATIVE_SILVER", "HORN_SILVER")      # four bars a stone, worth 40, 30, 10 and 10 times plain rock


def precious_ore(s: dict, cfg: dict):
    """(ore, stones) to smelt for goods to sell, or None. Four forts in six years never smelted one: their only
    smelting rule stops at the metals of war, and four to nine stones of native platinum lay by (36 bars, some 14,000 as
    plain crafts; a caravan's shopping is 3,000). A few at a time, after the iron
    has had its order, with fuel to spare."""
    from planner_core import player_rules
    from planner_trade import precious_metal
    furnaces = _d(_d(s.get("buildings")).get("furnaces"))
    magma, fuel = bool(furnaces.get("MagmaSmelter")), _n(_d(s.get("supplies")).get("fuel"))
    if (not (furnaces.get("Smelter") or magma) or not _d(_d(s.get("military")).get("gear")).get("forges")
            or not player_rules(s).get("import_smelting") or precious_metal(s, cfg)
            or any(_d(o).get("recipe") == "smelt_ore" and str(_d(o).get("material")).split(":")[-1] in PRECIOUS_ORES for o in _l(s.get("orders")))):
        return None
    stock = _d(_d(s.get("industry")).get("ore_stock_by"))
    ore = next((o for o in PRECIOUS_ORES if _n(_d(stock.get(o)).get("n")) > 0), None)
    n = min(4, _n(_d(stock.get(ore)).get("n")) if ore else 0)
    # (the crafts want fuel too, and the smelter of iron keeps its own)
    return (ore, n) if n and (magma or fuel >= _n(_d(cfg).get("fuel_min")) + n + 10) else None


# --- each visit written down ----------------------------------------------------------------

def _ext(memory) -> dict:
    if not isinstance(getattr(memory, "ext", None), dict):
        memory.ext = {}
    e = memory.ext.get("trademore")
    if not isinstance(e, dict):
        e = memory.ext["trademore"] = {}
    for k, kind in (("now", dict), ("log", list), ("sum", dict)):
        if not isinstance(e.get(k), kind):
            e[k] = kind()
    return e


def why_not(v: dict) -> str:
    """Why this visit gave no deal: the first that holds."""
    if v.get("depot") is None:
        return "it never reached the depot"
    if v.get("said"):
        return v["said"]
    if not v.get("there"):
        return "none of the fort's goods were at the depot"
    if not v.get("trader"):
        return "nobody came to the depot to trade"
    return "the trade screen was not opened"


def _row(name: str, v: dict, now: int) -> dict:
    row = {"kind": "caravan", "civ": name, "came": v["came"], "days": (now - v["came"]) // TICKS_PER_DAY,
           "to_depot_days": None if v.get("depot") is None else (v["depot"] - v["came"]) // TICKS_PER_DAY,
           "hauled": v.get("hauled", 0), "hauled_value": v.get("hauled_value", 0), "there": v.get("there", 0),
           "traded": bool(v.get("traded"))}
    for k in ("offered", "brought", "bought", "gave", "margin", "missing"):
        if v.get(k) is not None:
            row[k] = v[k]
    if not row["traded"]:
        row["why"] = why_not(v)
    row["text"] = (f"the caravan from {name} has gone: " + (f"bought {row.get('bought', 0)} for {row.get('gave', 0)}" if row["traded"]
                                                           else f"nothing traded ({row['why']})"))
    return row


def note(s: dict, memory, cfg: dict) -> None:
    """(note_cycle) Who came, who stands at the depot, who has gone."""
    tr = _d(s.get("trade"))
    if not _opt(cfg, "trademore_on") or memory is None or not isinstance(tr.get("caravans"), list):
        return
    e, now = _ext(memory), abs_tick(s)
    seen = {}
    for c in tr["caravans"]:
        name = _d(c).get("civ")
        if not isinstance(name, str) or not name:
            continue
        v = _d(e["now"].get(name))
        if not isinstance(v.get("came"), int) or v["came"] > now or now - v["came"] > 100 * TICKS_PER_DAY:
            v = {"came": now}                        # (a save gone back, or a year-old entry: a new visit)
        if isinstance(c.get("id"), int):
            v["id"] = c["id"]
        if c.get("state") == "AtDepot":
            v.setdefault("depot", now)
            v["there"] = max(v.get("there", 0), _n(tr.get("at_depot")))
            if _d(tr.get("trader")).get("at_depot"):
                v["trader"] = True
        seen[name] = v
    for name, v in e["now"].items():
        if name not in seen and isinstance(_d(v).get("came"), int) and v["came"] <= now:
            row = _row(name, v, now)
            e["log"].append(row)
            t = e["sum"]
            t["n"], t["bought"] = _n(t.get("n")) + 1, _n(t.get("bought")) + _n(row.get("bought") if row["traded"] else 0)
            t["traded"] = _n(t.get("traded")) + row["traded"]
    del e["log"][:-12]
    e["now"] = seen
    s["trade_visits"] = dict(e["sum"])


def record(action, reply, memory, now) -> None:
    """What the bridge said of the goods and the deal, put to the visit at the depot (or the only one)."""
    a, r = _d(action), _d(reply)
    kind = a.get("type")
    if kind not in ("bring_goods", "open_trade", "trade_deal") or a.get("dry_run") or memory is None or r.get("waiting"):
        return
    now_here = _ext(memory)["now"]
    # (0.118d) two at the depot: the deal is the one's it names (the Deep mine of 27 Dec had them the wrong way round)
    whose = r.get("civ") if isinstance(r.get("civ"), int) else a.get("civ")
    # (0.118p) and never put to a visit known to be another's
    may = [x for x in now_here.values() if not isinstance(whose, int) or x.get("id") in (None, whose)]
    v = next((x for x in may if whose is not None and x.get("id") == whose), None) \
        or next((x for x in may if x.get("depot") is not None and not x.get("traded")), None) \
        or (may[0] if len(now_here) == 1 and may else None) \
        or (next((x for x in may if not x.get("traded")), None) if kind == "bring_goods" and r.get("ok") else None)      # (0.118t) two still on their way
    if v is None:
        return
    if kind == "bring_goods" and r.get("ok"):
        v["hauled"], v["hauled_value"] = v.get("hauled", 0) + _n(r.get("items")), v.get("hauled_value", 0) + _n(r.get("value"))
    elif kind == "trade_deal" and r.get("traded"):
        v["traded"] = True
        v.pop("said", None)
        for k, f in (("bought", "buy_value"), ("gave", "give_value"), ("offered", "offered"), ("brought", "brought"), ("margin", "margin")):
            if isinstance(r.get(f), (int, float)):
                v[k] = r[f]
        v["missing"] = [k for k, n in _d(r.get("on_sale")).items() if n == 0][:8] or None
    elif r.get("ok") is False and r.get("error") and not v.get("traded"):
        v["said"] = str(r["error"])[:200]
        if isinstance(r.get("offer_value"), (int, float)):
            v["offered"] = r["offer_value"]


def journal(s: dict, memory) -> list:
    e = _ext(memory)
    out, e["log"] = e["log"], []
    return out
