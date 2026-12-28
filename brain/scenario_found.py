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

import os

from util import as_dict as _d, as_list as _l

DAY = 1200
GAP_MAX = 20                            # days without a row of the report, or before the year's end: more, and the year was not seen
HANDS = 10                              # fewer dwarves than this: nobody is sent out (contact_from_dwarves)
FED_FROM = 30                           # the wagon's food and drink last so long: from then on at least one of each a head
EATEN = ("prepared_meals", "meat", "fish", "plants", "plant_growths", "cheese", "eggs")
SHOPS = ("Still", "Kitchen", "Carpenters")


def _years() -> int:
    """(0.118) DFAI_BENCH_YEARS: so many years instead of one, the first year's goals as before (a night's long run)."""
    v = os.environ.get("DFAI_BENCH_YEARS", "")
    return min(max(int(v), 1), 10) if v.isdigit() else 1


SCENARIOS = {"found": {
    "about": "a fort of seven from its embark to its first spring: stairs, still, kitchen, beds, a depot and goods in time, "
             "nobody hungry or thirsty, nobody sent away by the first hands, one dead at most",
    "stage": None, "when": {"day": 0}, "days": 340 + 336 * (_years() - 1), "save": "early",
    "rule": {"kind": "first", "feature": "found", "deaths_max": 1 if _years() == 1 else 4 * _years()}}}
STAND_LONG_S = 900                      # (0.118f) longer than the keeper needs to replace a hung overseer (600 s without a heartbeat)
if _years() > 1:                        # (0.118f) the years are wanted whole: the 17th death in the third does not end them, a lost fort does (over)
    SCENARIOS["found"]["rule"]["to_end"] = ("fail",)
    SCENARIOS["found"]["stand_s"] = STAND_LONG_S


def for_days(sc: dict, days: float) -> dict:
    """(0.118f) The scene for --days as DFAI_BENCH_YEARS would make it: 1,348 days asked for so were judged as one year's (one dead
    at most, and nothing said of the three years nobody saw)."""
    years = max(1, 1 + round((days - 340) / 336))
    out = {**sc, "days": days, "rule": {**sc["rule"], "days": days, "deaths_max": 1 if years == 1 else 4 * years}}
    if years > 1:
        out["rule"]["to_end"] = ("fail",)
        out["stand_s"] = 900
    else:
        out["rule"].pop("to_end", None)
        out.pop("stand_s", None)
    return out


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


def _tenth(v) -> float:
    return int(v * 10) / 10             # (cut, not rounded: 23 drinks for 24 dwarves are not one each)


def read(s: dict, memory=None) -> dict:
    """The row of one cycle; ValueError: the sections were not read."""
    b, st = s.get("buildings"), s.get("stocks")
    n = _n(_d(s.get("dwarves")).get("total"))
    if not isinstance(b, dict) or not isinstance(st, dict) or not n or {"buildings", "stocks", "dwarves"} & set(_d(s.get("_errors"))):
        raise ValueError("the report's buildings or stocks were not read")
    other, shops, tr = _d(b.get("other")), _d(b.get("workshops")), _d(s.get("trade"))
    if any(type(st.get(k)) not in (int, float) for k in ("drink", *EATEN)):         # (0.117: unread is not none)
        raise ValueError("the report's drink or food was not read")
    food = sum(_n(st.get(k)) for k in EATEN)
    goods = _n(tr.get("goods")) + _n(tr.get("at_depot"))
    # (0.118f) a section that failed is not "none": its goals were missed, or a messenger's going hidden, by one slow report
    bad = {k for k in ("trade", "founding", "missions") if not isinstance(s.get(k), dict) or "error" in s[k] or k in _d(s.get("_errors"))}
    away = [c.get("site") for c in _l(_d(s.get("missions")).get("controllers"))
            if _d(c).get("goal") == "DIPLOMACY" and (_n(c.get("away")) or c.get("departed") is True)]
    return {"stairs": None if "founding" in bad else _d(s.get("founding")).get("stairs") is True, "shops": all(_n(shops.get(k)) for k in SHOPS),
            "beds": 5 * _n(other.get("Bed")) >= 4 * n, "bed_n": _n(other.get("Bed")), "depot": bool(_n(other.get("TradeDepot"))),
            "goods": None if "trade" in bad else goods > 0, "goods_n": goods, "drink": _tenth(_n(st.get("drink")) / n), "food": _tenth(food / n),
            "away": away[:2], **({"unread": sorted(bad)} if bad else {}), "out": _n(_d(s.get("dwarves")).get("away")), "well": _n(other.get("Well")), "soldiers": _n(_d(s.get("dwarves")).get("in_squads")),
            "levels": [[_d(p).get("kind"), _d(p).get("phase")] for p in _l(_d(s.get("projects")).get("open"))][:20]}       # (6 until 0.117: the War-hold had 6 open a third of the year)


def lacks(row: dict, rows=()) -> str | None:
    n = _n(row.get("pop"))
    if row["f"]["stairs"] is None and n <= 10:       # (0.118p) unread is no "none": the first look that read it says
        if next((r["f"]["stairs"] for r in rows if r["f"].get("stairs") is not None), None):
            return "whether a staircase stood on its first day was not read, and one stood at the first look that read it"
        return None
    if row["f"]["stairs"] or n > 10:
        return f"it is not a fort's first day ({n} dwarves{', a staircase dug' if row['f']['stairs'] else ''}): the embark's own save is " \
               "wanted (first-save in the game folder)"
    return None


def people(row: dict) -> int:
    """The fort's dwarves, the messengers and soldiers on their way with them: `pop` has only those on the map, and the
    report's own dwarves.away (`out`) only soldiers."""
    return _n(row.get("pop")) + len(row["f"]["away"]) + _n(row["f"].get("out"))


def told(good: list[dict]) -> tuple[list, list, list]:
    """(what was missed, what was reached, what nobody saw), each in words."""
    start, missed, reached, unseen = good[0]["tick"], [], [], []
    for key, within, words, forts in GOALS:
        i = next((i for i, r in enumerate(good) if r["f"].get(key) is True), None)
        # (0.118f) the last row before it that READ this one: a section that failed for weeks saw nothing missed
        at = None if i is None else good[i]["tick"]
        before = next((r["tick"] for r in reversed(good[:i]) if r["f"].get(key) is not None), start)
        due = start + within * DAY
        # (0.113) not there at the last row before it was due, and no row soon after: it may have come in time
        blind = before < due and (at is None or at > due and at - before > GAP_MAX * DAY)
        day = None if at is None else round((at - start) / DAY, 1)
        (reached if at is not None and at <= due else unseen if blind else missed).append(
            f"{words}: " + (f"after {day:g} days" if day is not None else "never") + f" (at most {within}; the four forts: {forts})")
    for key in ("drink", "food"):
        low = min((r for r in good if r["tick"] - start >= FED_FROM * DAY), key=lambda r: r["f"][key], default=None)
        if low is not None:
            words = f"least {key} a head {low['f'][key]:g} on day {round((low['tick'] - start) / DAY)}"
            (missed if low["f"][key] < 1 else reached).append(words)
    # (0.116) with him who is away: a fort of ten that sent one read as "one of 9" (26 Dec, the Garden fort)
    # (0.117) counted when he leaves: one of ten who dies while he is out makes no nine who sent him
    # (0.118f) the rows that read the missions: one unread between two made the messenger underway leave a second time
    saw = [r for r in good if "missions" not in _l(r["f"].get("unread"))]
    ticks = [start, *(r["tick"] for r in saw), good[-1]["tick"]]
    if max(b - a for a, b in zip(ticks, ticks[1:])) > GAP_MAX * DAY:
        unseen.append("who was sent away: the missions were not read for weeks")
    more = [(was, r) for was, r in zip([None, *saw], saw) if len(r["f"]["away"]) > (len(was["f"]["away"]) if was else 0) and people(r) < HANDS]
    # (0.118p) he left while the missions were unread, and there were hands enough at the look before: when is not known
    dark = [r for was, r in more if was and people(was) >= HANDS and any(was["tick"] < x["tick"] < r["tick"] for x in good)]
    sent = next((r for _, r in more if r not in dark), None)
    if dark and not sent:
        unseen.append(f"how many dwarves there were when one was sent away, before day {round((dark[0]['tick'] - start) / DAY)}")
    if sent:
        missed.append(f"one of {people(sent)} dwarves sent away on day {round((sent['tick'] - start) / DAY)}")
    last = good[-1]
    reached.append(f"at the end {last.get('pop')} dwarves, {last['f']['bed_n']} beds, {last['f']['soldiers']} soldiers, "
                   f"{last['f']['well']} well(s), {last['f']['goods_n']} goods")
    return missed, reached, unseen


def is_long(rule: dict) -> bool:
    return rule.get("feature") == "found" and "to_end" in rule


def over(tr) -> bool:
    """(0.118f) Nobody of the fort is left: its citizens read, none among them, some dead, nobody on a mission or lost from sight."""
    last = getattr(tr, "last", None)
    c = last.get("citizens") if isinstance(last, dict) else None
    return isinstance(c, list) and not c and bool(tr.deaths) and not tr.unknown and not (tr.missions & tr.gone)


def years_told(good: list[dict]) -> list[str]:
    """(0.118f) A run of several years: each year's dwarves and its least drink and food a head."""
    out, start = [], good[0]["tick"]
    for y in range(_n((good[-1]["tick"] - start) / DAY) // 336 + 1):
        rows = [r for r in good if (r["tick"] - start) // (336 * DAY) == y and r["tick"] - start >= FED_FROM * DAY]
        if rows:
            low = {k: min(r["f"][k] for r in rows) for k in ("drink", "food")}
            out.append(f"year {y + 1}: {_n(rows[0].get('pop'))} to {_n(rows[-1].get('pop'))} dwarves, least drink {low['drink']:g} and food {low['food']:g} a head")
    return out


def so_far(ev, long: bool = True) -> list[str]:
    """(0.118f) What the rows show beside a verdict that is none of theirs (too many dead, a crash in year 3). Never raises."""
    try:
        good = _l(_d(ev).get("good"))
        if len(good) < 2 or lacks(_d(ev)["start"], good):
            return []
        missed, reached, _ = told(good)
        days = (good[-1]["tick"] - good[0]["tick"]) / DAY
        return [f"until day {days:.0f}: " + "; ".join((["missed: " + ", ".join(missed)] if missed else []) + reached + (years_told(good) if long else []))]
    except (KeyError, TypeError, ValueError, AttributeError):
        return []


def verdict(good: list[dict], final: bool, days: float | None = None):
    days = days or SCENARIOS["found"]["days"]
    if not final:
        return None
    if len(good) < 2:
        return "void", ["too few rows of the report were read"]
    missed, reached, unseen = told(good)
    reached += years_told(good) if days >= 340 + 336 / 2 else []        # (0.118p: by the days asked for, as for_days; not by the environment)
    gap = max(b["tick"] - a["tick"] for a, b in zip(good, good[1:]))
    end = good[-1]["tick"] - good[0]["tick"]
    if not missed and (unseen or gap > GAP_MAX * DAY or end < (days - GAP_MAX) * DAY):      # (what nobody saw is no pass)
        return "void", [f"the report was read for {end / DAY:.0f} of {days:g} days, at most {gap / DAY:.0f} days without a row", *unseen]
    return ("fail", missed + ["reached: " + "; ".join(reached)]) if missed else ("pass", reached)


def fake_rows(done: bool, void: bool, at: int, now: int) -> list[dict]:
    """For brain/scenario_fake.py: the first day, then each week to the end all of it, or nothing."""
    def row(tick, ok):
        return {"tick": tick, "pop": 7, "f": {**dict.fromkeys(("stairs", "shops", "beds", "depot", "goods"), ok), "bed_n": 7 * ok, "goods_n": 9 * ok,
                                             "drink": 8.0, "food": 6.0, "away": [], "well": 0, "soldiers": 0, "levels": []}}
    return [row(at, void)] + [row(at + d * DAY, done) for d in range(7, SCENARIOS["found"]["days"] + 1, 7) if now >= at + d * DAY]
