"""Character that goes on (0.110, 7.3): what a fort becomes after its first year.

On the night of 24 December four forts filled their four quirks by 251 and had one style, one era
and one set of names for six years. With `saga_character_on`:

  quirks (brain/quirks.py asks here)
      a quirk that follows from the sliders alone has a place of its own: the LIMIT of quirk_limits
      is for what the fort lived through; when that is full, the oldest one held HELD_YEARS makes room
      for a new one, once a year at the most, and doesn't come back for REST_YEARS. A quirk that
      guards the fort (GUARDS) never makes room. None is earned while what would end it holds.
  ages
      a great event begins an age: an era (culture's `eras`, with an `event`) in the style the fort
      has, so the plan opens a new wing and the fort's design language moves on. One a year at the
      most. Two years without any change at all are an age too.
  names
      twelve words for each kind of district, two for each of the six forts (fort_seed.share), and a
      word of the fort's own before a library hall's name.

Off: as before. State: history["ages"], in the save with the culture. No tokens.
"""

from __future__ import annotations

import re

from util import YEAR_TICKS, as_dict as _d, as_list as _l, is_int as _int

HELD_YEARS, REST_YEARS, SWAP_YEARS = 2, 4, 1
GUARDS = {"drink_hoard", "inner_keep", "early_winter_stores", "lay_the_dead", "harden_after_siege", "more_soldiers",
          "more_traps", "doored_levels"}
CROWDS = (50, 100, 150, 200)
TREASURES = 10                # every so many artifacts of our own
GRAVES = 5                    # so many dead within a year
JUBILEE = 5                   # every so many years
QUIET_YEARS = 2
AGE_ERAS = 40                 # eras kept once ages are among them (culture.MAX_ERAS without)

WORDS = {1: "First", 2: "Second", 3: "Third", 4: "Fourth", 5: "Fifth", 6: "Sixth", 7: "Seventh", 8: "Eighth", 9: "Ninth", 10: "Tenth"}


def on(cfg: dict | None = None) -> bool:
    if cfg is None:
        try:
            from planner_core import PLANNER_CONFIG as cfg
        except Exception:  # noqa: BLE001  (a tool without the planner)
            return False
    return cfg.get("saga_character_on") is True


# --- quirks ---------------------------------------------------------------------------

def by_sliders(info) -> bool:
    """A quirk earned by the sliders alone: every part of its reason is one ("Spacing -60")."""
    from weights import TRAIT_NAMES
    names = "|".join(re.escape(n) for n in sorted(TRAIT_NAMES.values(), key=len, reverse=True))
    parts = [p for p in str(_d(info).get("why") or "").split(", ") if p]
    return bool(parts) and all(re.fullmatch(rf"(?:{names}) [+-]?\d+", p) for p in parts)


def lived(held: dict) -> list[str]:
    return [q for q, info in held.items() if not by_sliders(info)]


def resting(history: dict, qid: str, now: int, years: int = REST_YEARS) -> bool:
    """It made room for another not long ago."""
    t = _d(history.get("quirk_rest")).get(qid)
    return _int(t) and 0 <= now - t < years * YEAR_TICKS


def room_for(history: dict, held: dict, why: str, limit: int, year: int, now: int, rules) -> str | None:
    """Room for a new quirk with this reason: "" there is, a quirk's id: it makes room, None: there isn't.
    rules(qid): the rules of a quirk."""
    mine = lived(held)
    if by_sliders({"why": why}):
        return "" if len(held) - len(mine) < limit else None
    if len(mine) < limit:
        return ""
    last = history.get("quirk_swap")
    if _int(last) and 0 <= now - last < SWAP_YEARS * YEAR_TICKS:
        return None
    old = [q for q in mine if _int(_d(held[q]).get("year")) and year - held[q]["year"] >= HELD_YEARS
           and not GUARDS & set(_l(rules(q)))]
    return min(old, key=lambda q: held[q]["year"], default=None)


def made_room(history: dict, qid: str, now: int, years: int = REST_YEARS) -> None:
    history["quirk_swap"] = now
    rest = {k: t for k, t in _d(history.get("quirk_rest")).items() if _int(t) and 0 <= now - t < years * YEAR_TICKS}
    rest[qid] = now
    history["quirk_rest"] = rest


# --- ages -----------------------------------------------------------------------------

def nth(n: int) -> str:
    end = "th" if n % 100 in (11, 12, 13) else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return WORDS.get(n, f"{n}{end}")


def trimmed(eras: list) -> list:
    """The newest AGE_ERAS; the founding and the last change of style stay among them (quirks.facts counts by those)."""
    if len(eras) <= AGE_ERAS:
        return eras
    keep = {0, *[i for i, e in enumerate(eras) if i and not e.get("event")][-3:]}
    for i in range(len(eras) - 1, 0, -1):
        if len(keep) >= AGE_ERAS:
            break
        keep.add(i)
    return [eras[i] for i in sorted(keep)]


def _counts(history: dict, state: dict) -> dict:
    """What an age is told by, as it stands now; None: not read."""
    from fort_people import fort_people
    bad = set(_d(state.get("_errors")))
    pop = None if "dwarves" in bad else fort_people(state)
    arts = _d(state.get("artifacts")).get("artifacts") if "artifacts" not in bad else None
    court = state.get("noble_demands") if "noble_demands" not in bad else None
    return {"beasts": len(_l(history.get("beasts_slain"))), "sieges": history.get("sieges") if _int(history.get("sieges")) else 0,
            "dead": history.get("citizen_deaths") if _int(history.get("citizen_deaths")) else 0,
            "crowd": sum(1 for n in CROWDS if pop >= n) if _int(pop) else None,
            "arts": sum(1 for a in arts if isinstance(a, dict) and a.get("mine") is True) // TREASURES if isinstance(arts, list) else None,
            "crown": 1 if _d(court).get("capital") is True else 0 if isinstance(court, dict) and "capital" in court else None}


def _event(history: dict, was: dict, now_: dict, year: int, first: int | None) -> tuple[str, str] | None:
    """The greatest thing since the last age: (what, the age's name)."""
    def more(k):
        return _int(now_.get(k)) and _int(was.get(k)) and now_[k] > was[k]
    if more("crown"):
        return "crown", "The Royal Age"
    if more("beasts"):
        return "beast", f"The Age after {str(_l(history.get('beasts_slain'))[-1])}"
    if more("sieges"):
        return "siege", f"The Age after the {nth(now_['sieges'])} Siege"
    if now_["dead"] - was["dead"] >= GRAVES:
        return "graves", f"The Age of the {now_['dead']} Graves"
    if more("crowd"):
        return "crowd", f"The Age of {CROWDS[now_['crowd'] - 1]} Dwarves"
    if more("arts"):
        return "treasure", f"The Age of the {now_['arts'] * TREASURES} Treasures"
    if more("marches"):
        return "march", "The Age of the Long Road"
    if first is not None and year > first and (year - first) % JUBILEE == 0:
        return "jubilee", f"The Age of the {nth(year - first)} Year"
    return None


def changed_year(history: dict) -> int | None:
    """The last year a quirk or an era changed."""
    ys = [_d(e).get("year") for e in _l(history.get("eras")) + _l(history.get("quirk_log"))]
    return max((y for y in ys if _int(y)), default=None)


def age(history: dict, state: dict, now: int, ext=None) -> str | None:
    """A new age, when a great event began one: its name (added to the eras), or None."""
    year = _d(state.get("date")).get("year")
    eras = [e for e in _l(history.get("eras")) if isinstance(e, dict)]
    if not _int(year) or not eras:
        return None
    is_ = _counts(history, state)
    import late_years
    late = late_years.late_on()
    if late:                                      # (0.111) every third march home
        n = _d(_d(_d(ext).get("saga")).get("count")).get("raid")
        is_["marches"] = n // 3 if _int(n) else None
    mine = history.get("ages")
    if not isinstance(mine, dict) or not _int(mine.get("at")) or mine["at"] > now:
        # from here on: what the fort had done before the first look began no age
        first = [e["year"] for e in eras if _int(e.get("year"))]
        history["ages"] = {**is_, "at": now, "year": min(first, default=year), "dead_at": now}
        return None
    for k, v in is_.items():
        # read for the first time, or less than it was (treasure lost): from here. A crowd that shrank and grew again is no new one
        if v is not None and (not _int(mine.get(k)) or v < mine[k] and k != "crowd"):
            mine[k] = v
    if now - (mine.get("dead_at") if _int(mine.get("dead_at")) else now) >= YEAR_TICKS and is_["dead"] - mine["dead"] < GRAVES:
        mine["dead"], mine["dead_at"] = is_["dead"], now    # five in one year, not five in ten
    ages = [e for e in eras if e.get("event")]
    if now - mine["at"] < YEAR_TICKS or eras[-1].get("year") == year:
        return None
    got = _event(history, mine, is_, year, mine.get("year") if _int(mine.get("year")) else None)
    if got is None:
        last = changed_year(history)
        if last is not None and year - last >= QUIET_YEARS:
            n = mine["quiets"] = (mine["quiets"] if _int(mine.get("quiets")) else sum(1 for e in ages if e.get("event") == "quiet")) + 1
            got = ("quiet", "The Quiet Age" if n == 1 else f"The {nth(n)} Quiet Age")
    if got is None:
        return None
    what, title = got
    for k, v in is_.items():
        if v is not None:
            mine[k] = max(v, mine[k]) if k == "crowd" and _int(mine.get(k)) else v
    mine["at"] = mine["dead_at"] = now
    title = whole(late_years.title(what, title, history, state, ext) if late else title, 60)
    history["eras"] = trimmed(eras + [{"year": year, "title": title, "style": eras[-1].get("style"), "event": what}])
    return title


# --- names ----------------------------------------------------------------------------

NOUNS = {
    "homes": ["Hearths", "Homesteads", "Sleeping Deeps", "Warm Halls", "Bedrocks", "Quiet Ways", "Lamp Rows", "Family Halls",
              "Pillow Stones", "Night Halls", "Kin Halls", "Long Rows"],
    "halls": ["Great Halls", "Halls of Memory", "High Halls", "Echoing Halls", "Gathering Deeps", "Song Halls", "Pillar Halls",
              "Old Courts", "Feast Deeps", "Lantern Halls", "Elder Halls", "Broad Halls"],
    "storage": ["Vaults", "Stores", "Deep Larders", "Hoards", "Cellars", "Barrel Rows", "Strongrooms", "Coffers", "Granaries",
                "Keeping Halls", "Undercrofts", "Heaps"],
    "industry": ["Forges", "Workings", "Anvil Deeps", "Smoke Halls", "Hammer Rows", "Benches", "Kiln Deeps", "Bellows", "Craft Halls",
                 "Chisel Rows", "Furnaces", "Maker's Halls"],
    "farms": ["Fields", "Mud Gardens", "Under-farms", "Root Halls", "Plump Beds", "Spore Rows", "Seed Deeps", "Moss Gardens", "Cave Acres",
              "Furrows", "Harvest Halls", "Damp Gardens"],
    "defence": ["Gatehold", "Bulwark", "Wardens' Rise", "Shield Halls", "Watch Deeps", "Spear Halls", "Bastion", "Sentry Rows", "Iron Stair",
                "Ramparts", "Guard Halls", "Axe Halls"],
}
# a library hall's name begins with one of the fort's own six
HALL_WORDS = ["Ashen", "Broken", "Copper", "Drowsy", "Eastern", "Faded", "Granite", "Hollow", "Ivory", "Jagged", "Kindled", "Lonely",
              "Mossy", "Northern", "Oaken", "Patient", "Quarried", "Rusted", "Salted", "Thundering", "Umber", "Velvet", "Whispering", "Amber",
              "Bitter", "Candlelit", "Dusty", "Embered", "Frosted", "Gleaming", "Humming", "Inked", "Jade", "Knotted", "Lucky", "Misty"]


def share(seed) -> int | None:
    """Which of the six forts this seed is, None for a twin's or an older one."""
    from fort_seed import share as of
    got = of(seed)
    return got[0] if got else None


def nouns(kind: str, seed) -> list[str] | None:
    """The fort's own two words for this kind of district, None: the old ones."""
    i = share(seed)
    return NOUNS[kind][2 * i:2 * i + 2] if i is not None and kind in NOUNS and on() else None


def hall_name(name: str, seed, n: int) -> str:
    """'The Shield Hall' -> 'The Hollow Shield Hall': the fort's nth hall with a word of its own."""
    i = share(seed)
    if i is None or not on():
        return name
    w = HALL_WORDS[6 * i + n % 6]
    return f"The {w} {name[4:]}" if name.startswith("The ") else f"{w} {name}"


def whole(text: str, n: int) -> str:
    """At most n letters, cut between words, with no 'of the' left hanging."""
    t = str(text).strip()
    if len(t) <= n:
        return t
    cut = t[:n + 1].rsplit(" ", 1)[0] if " " in t[:n + 1] else t[:n]
    while " " in cut and cut.rsplit(" ", 1)[1].lower() in ("of", "the", "by", "and", "a", "an", "in", "to"):
        cut = cut.rsplit(" ", 1)[0]
    return cut.strip()
