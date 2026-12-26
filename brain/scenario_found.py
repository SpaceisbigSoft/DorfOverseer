r"""(0.113) The bench's scene `found`: a fort of seven from its first day to its first spring. No fort had been founded since
23 December; every game of 0.110 to 0.112 played an old one.

    python brain\scenario_bench.py run --scenario found --slot-dir ... --game-dir ... --save "D:\DF-B\first-save\region4" --out ...

The bench cannot embark, but every fort's game keeps its untouched embark in `first-save\<region>` (what fresh_fort puts
back): the bench plays a copy of that. Another ground: any save made right after an embark, by hand.
Nothing is staged. 340 game days, some 70 to 100 real minutes.

The goals are what forts A, B, C and F did in the same seasons (250, journals and reports of 23 and 24 Dec), the slowest
of the four with a month to spare. Judged at the end, from the report's own fields, one row a cycle (scenario_firsts.note).
Merged into scenario_firsts. Pure: no game, no clock."""

from __future__ import annotations

from util import as_dict as _d, as_list as _l

DAY = 1200
HANDS = 10                              # fewer dwarves than this: nobody is sent out (contact_from_dwarves)
FED_FROM = 30                           # the wagon's food and drink last so long: from then on at least one of each a head
SHOPS = ("Still", "Kitchen", "Carpenters")
SCENARIOS = {"found": {
    "about": "a fort of seven from its embark to its first spring: stairs, still, kitchen, beds, a depot and goods in time, "
             "nobody hungry or thirsty, nobody sent away by the first hands, one dead at most",
    "stage": None, "when": {"day": 0}, "days": 340, "save": "early",
    "rule": {"kind": "first", "feature": "found", "deaths_max": 1}}}
FIELD = "founding.stairs, buildings.workshops, buildings.other.Bed and TradeDepot, trade.goods, stocks, missions.controllers"
# (key, days after the first look, in words, what the four forts did: day of the year)
GOALS = (
    ("stairs", 14, "the first staircase", "day 18"),
    ("shops", 115, "still, kitchen and carpenter's standing", "days 61 to 126"),
    ("depot", 165, "a trade depot", "placed on days 110 to 133"),
    ("goods", 185, "goods to sell", "goods carried to the depot from day 180"),
    ("beds", 265, "four beds for five dwarves", "13 to 16 beds for 11 to 16 dwarves on day 254"),
)


def _n(v) -> int:
    return int(v) if type(v) in (int, float) else 0


def read(s: dict, memory=None) -> dict:
    """The row of one cycle; ValueError: the sections were not read."""
    b, st = s.get("buildings"), s.get("stocks")
    n = _n(_d(s.get("dwarves")).get("total"))
    if not isinstance(b, dict) or not isinstance(st, dict) or not n or {"buildings", "stocks", "dwarves"} & set(_d(s.get("_errors"))):
        raise ValueError("the report's buildings or stocks were not read")
    other, shops, tr = _d(b.get("other")), _d(b.get("workshops")), _d(s.get("trade"))
    food = sum(_n(st.get(k)) for k in ("prepared_meals", "meat", "fish", "plants", "plant_growths", "cheese", "eggs"))
    goods = _n(tr.get("goods")) + _n(tr.get("at_depot"))
    away = [c.get("site") for c in _l(_d(s.get("missions")).get("controllers"))
            if _d(c).get("goal") == "DIPLOMACY" and (_n(c.get("away")) or c.get("departed") is True)]
    return {"stairs": _d(s.get("founding")).get("stairs") is True, "shops": all(_n(shops.get(k)) for k in SHOPS),
            "beds": 5 * _n(other.get("Bed")) >= 4 * n, "bed_n": _n(other.get("Bed")), "depot": bool(_n(other.get("TradeDepot"))),
            "goods": goods > 0, "goods_n": goods, "drink": round(_n(st.get("drink")) / n, 1), "food": round(food / n, 1),
            "away": away[:2], "well": _n(other.get("Well")), "soldiers": _n(_d(s.get("dwarves")).get("in_squads")),
            "levels": [[_d(p).get("kind"), _d(p).get("phase")] for p in _l(_d(s.get("projects")).get("open"))][:6]}


def lacks(row: dict) -> str | None:
    n = _n(row.get("pop"))
    if row["f"]["stairs"] or n > 10:
        return f"it is not a fort's first day ({n} dwarves{', a staircase dug' if row['f']['stairs'] else ''}): the embark's own save is " \
               "wanted (first-save in the game folder)"
    return None


def told(good: list[dict]) -> tuple[list, list]:
    """(what was missed, what was reached), each in words."""
    start, missed, reached = good[0]["tick"], [], []
    for key, within, words, forts in GOALS:
        at = next((r["tick"] for r in good if r["f"].get(key) is True), None)
        day = None if at is None else round((at - start) / DAY)
        (reached if day is not None and day <= within else missed).append(
            f"{words}: " + (f"after {day} days" if day is not None else "never") + f" (at most {within}; the four forts: {forts})")
    for key in ("drink", "food"):
        low = min((r for r in good if r["tick"] - start >= FED_FROM * DAY), key=lambda r: r["f"][key], default=None)
        if low is not None:
            words = f"least {key} a head {low['f'][key]:g} on day {round((low['tick'] - start) / DAY)}"
            (missed if low["f"][key] < 1 else reached).append(words)
    sent = next((r for r in good if r["f"]["away"] and _n(r.get("pop")) < HANDS), None)
    if sent:
        missed.append(f"one of {sent['pop']} dwarves sent away on day {round((sent['tick'] - start) / DAY)}")
    last = good[-1]
    reached.append(f"at the end {last.get('pop')} dwarves, {last['f']['bed_n']} beds, {last['f']['soldiers']} soldiers, "
                   f"{last['f']['well']} well(s), {last['f']['goods_n']} goods")
    return missed, reached


def verdict(good: list[dict], final: bool):
    if not final:
        return None
    if len(good) < 2:
        return "void", ["too few rows of the report were read"]
    missed, reached = told(good)
    return ("fail", missed + ["reached: " + "; ".join(reached)]) if missed else ("pass", reached)


def fake_rows(done: bool, void: bool, at: int, now: int) -> list[dict]:
    """For brain/scenario_fake.py: the first day, and a week later all of it, or nothing."""
    def row(tick, ok):
        return {"tick": tick, "pop": 7, "f": {**dict.fromkeys(("stairs", "shops", "beds", "depot", "goods"), ok), "bed_n": 7 * ok, "goods_n": 9 * ok,
                                             "drink": 8.0, "food": 6.0, "away": [], "well": 0, "soldiers": 0, "levels": []}}
    return [row(at, void)] + ([row(at + 7 * DAY, done)] if now >= at + 7 * DAY else [])
