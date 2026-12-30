"""Record fort events and apply each one to the next level it concerns."""

from __future__ import annotations

from fractions import Fraction


EVENTS = {
    "migrants": {
        "kinds": ("bedrooms", "dining"),
        "zone": None,
        "role": None,
        "hall": {"arms_more": 1},
        "why": "{n} newcomers in a season: another arm to grow into",
    },
    "followers": {
        "kinds": ("temple", "library"),
        "zone": "near",
        "role": "common",
        "hall": {},
        "why": "{n} follow one god: its place on the daily way",
    },
    "fallen": {
        "kinds": ("memorial", "tombs"),
        "zone": "near",
        "role": "guard",
        "hall": {},
        "why": "{n} dead: the memorial by the guard's landing",
    },
    "siege": {
        "kinds": ("storage",),
        "zone": "near",
        "role": "common",
        "hall": {},
        "why": "after {n} sieges: rations by the inner stair",
    },
    "wounded": {
        "kinds": ("hospital",),
        "zone": None,
        "role": "common",
        "hall": {},
        "why": "{n} wounded: the ward by the daily rooms",
    },
    "vein_out": {
        "kinds": ("storage", "workshops"),
        "zone": "far",
        "role": None,
        "hall": {},
        "why": "a vein ran out: what comes next goes past the old forges",
    },
    "rich_year": {
        "kinds": ("workshops", "tavern"),
        "zone": "near",
        "role": None,
        "hall": {"node": 5},
        "why": "a rich caravan year: a square on the way to the trade",
    },
    "wet_rock": {
        "kinds": ("bedrooms", "storage", "workshops"),
        "zone": None,
        "role": None,
        "hall": {"run_less": 0.6},
        "why": "wet rock: the hall turns before it",
    },
}

# Guesses.
LIMITS = {
    "migrants": 8,
    "followers_share": 0.3,
    "followers_least": 8,
    "fallen": 3,
    "siege": 1,
    "wounded_share": 0.12,
    "wounded_least": 4,
    "vein_low": 40,
    "vein_had": 120,
    "rich": 1.5,
}

KEEP_DAYS = 672
_SEASON_DAYS = 84
_YEAR_DAYS = 336
_OPEN_LIMIT = 12
_MARKS = (
    "pop", "followers", "dead", "sieges", "wounded", "ore", "exported", "wet",
    "followers_told", "wounded_told", "ore_top", "exported_grew",
)


def _integer(value: object) -> int | None:
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    return None


def _dict(value: object) -> dict:
    return value if isinstance(value, dict) else {}


def facts(state: object, history: object) -> dict[str, int | None]:
    """Read the counts available in a fort report."""
    state = _dict(state)
    errors = state.get("_errors")
    if not isinstance(errors, (dict, list)):
        errors = ()

    def section(name: str) -> object:
        return None if name in errors else state.get(name)

    dwarves = _dict(section("dwarves"))
    needs = _dict(section("needs"))
    followers = None
    for name in ("worship", "deities"):
        numbers = (_integer(value) for value in _dict(needs.get(name)).values())
        followers = max((number for number in numbers if number is not None), default=None)
        if followers is not None:
            break

    if "history" in errors:
        history = None
    dead = _integer(history.get("citizen_deaths", 0)) if isinstance(history, dict) else None
    sieges = _integer(history.get("sieges", 0)) if isinstance(history, dict) else None

    ores = _dict(section("industry")).get("ores")
    ore = None
    if isinstance(ores, dict):
        ore = 0
        for deposit in ores.values():
            tiles = _integer(_dict(deposit).get("tiles"))
            if tiles is None:
                ore = None
                break
            ore += tiles

    floors = section("floors")
    wet = None
    if isinstance(floors, dict):
        last = _dict(floors.get("last"))
        why = last.get("why")
        wet = int(
            last.get("ok") is False
            and isinstance(why, str)
            and any(word in why.lower() for word in ("aquifer", "damp", "water"))
        )

    return {
        "pop": _integer(dwarves.get("total")),
        "followers": followers,
        "dead": dead,
        "sieges": sieges,
        "wounded": _integer(dwarves.get("needs_medical_care")),
        "ore": ore,
        "exported": _integer(_dict(section("wealth")).get("exported")),
        "wet": wet,
    }


def _age(entry: dict) -> tuple[int, int]:
    return entry["day"], entry["id"]


def clean(rec: object) -> dict:
    """Return a fresh version-one record from saved data."""
    source = _dict(rec)
    old_seen = _dict(source.get("seen"))
    seen = {key: number for key in _MARKS if (number := _integer(old_seen.get(key))) is not None}

    by_id = {}
    entries = source.get("open")
    if isinstance(entries, list):
        for item in entries:
            entry = _dict(item)
            event = entry.get("event")
            event_id = _integer(entry.get("id"))
            day = _integer(entry.get("day"))
            n = _integer(entry.get("n"))
            if not isinstance(event, str) or event not in EVENTS:
                continue
            if event_id is None or event_id < 1 or day is None or n is None:
                continue
            if event_id not in by_id or day >= by_id[event_id]["day"]:
                by_id[event_id] = {"id": event_id, "event": event, "n": n, "day": day}

    return {
        "v": 1,
        "seen": seen,
        "at": _integer(source.get("at")),
        "year_at": _integer(source.get("year_at")),
        "open": sorted(by_id.values(), key=_age)[-_OPEN_LIMIT:],
        "next": max(_integer(source.get("next")) or 1, max(by_id, default=0) + 1),
    }


def _year(record: dict, exported: int, day: int) -> int | None:
    seen = record["seen"]
    year_at = record["year_at"]
    mark = seen.get("exported")
    if year_at is None or mark is None:
        record["year_at"] = day
        seen["exported"] = exported
        seen.pop("exported_grew", None)
        return None
    if day - year_at < _YEAR_DAYS:
        return None

    growth = exported - mark
    previous_growth = seen.get("exported_grew", 0)
    record["year_at"] = day
    seen["exported"] = exported
    seen["exported_grew"] = growth
    if mark > 0 and previous_growth > 0 and growth >= Fraction(str(LIMITS["rich"])) * previous_growth:
        return growth
    return None


def look(rec: dict, state: object, history: object, day: int) -> list[str]:
    """Update the record and return the names of newly opened events."""
    if _integer(day) is None or not isinstance(rec, dict):
        return []

    record = clean(rec)
    seen = record["seen"]
    previous = seen.copy()
    report = {key: number for key, number in facts(state, history).items() if number is not None}
    found: dict[str, int] = {}

    for key, event in (("pop", "migrants"), ("dead", "fallen")):
        if key in report and key in previous:
            change = report[key] - previous[key]
            if change >= LIMITS[event]:
                found[event] = change
                seen[key] = report[key]

    pop = report.get("pop")
    followers = report.get("followers")
    if followers is not None and pop is not None and "followers" in previous:
        line = max(LIMITS["followers_least"], Fraction(str(LIMITS["followers_share"])) * pop)
        if followers >= line and seen.get("followers_told") != 1:
            found["followers"] = followers
            seen["followers_told"] = 1
        elif 2 * followers < line:
            seen["followers_told"] = 0

    sieges = report.get("sieges")
    if sieges is not None and "sieges" in previous and sieges - previous["sieges"] >= LIMITS["siege"]:
        found["siege"] = sieges

    wounded = report.get("wounded")
    if wounded is not None and "wounded" in previous:
        if wounded in (0, 1):
            seen["wounded_told"] = 0
        elif pop is not None and not seen.get("wounded_told"):
            line = max(LIMITS["wounded_least"], Fraction(str(LIMITS["wounded_share"])) * pop)
            if wounded >= line:
                found["wounded"] = wounded
                seen["wounded_told"] = 1

    ore = report.get("ore")
    if ore is not None:
        top = max(ore, previous.get("ore_top", previous.get("ore", ore)))
        if top >= LIMITS["vein_had"] and ore <= LIMITS["vein_low"]:
            found["vein_out"] = top - ore
            top = ore
        seen["ore_top"] = top

    if "exported" in report:
        growth = _year(record, report["exported"], day)
        if growth is not None:
            found["rich_year"] = growth

    if report.get("wet") == 1 and previous.get("wet") == 0:
        found["wet_rock"] = 1

    at = record["at"]
    season_ended = at is None or day < at or day - at >= _SEASON_DAYS
    if season_ended:
        record["at"] = day
    for key, number in report.items():
        if key == "exported":
            continue
        if key not in ("pop", "dead") or season_ended or key not in seen:
            seen[key] = number

    entries = [entry for entry in record["open"] if day - entry["day"] <= KEEP_DAYS]
    opened = []
    for event in EVENTS:
        if event not in found:
            continue
        pending = next((entry for entry in entries if entry["event"] == event), None)
        if pending is not None:
            pending["n"] = max(pending["n"], found[event])
        else:
            entries.append({"id": record["next"], "event": event, "n": found[event], "day": day})
            record["next"] += 1
            opened.append(event)

    record["open"] = sorted(entries, key=_age)[-_OPEN_LIMIT:]
    rec.clear()
    rec.update(record)
    return opened


def lean(rec: object, kind: str) -> dict | None:
    """Read the oldest open event that concerns this level kind."""
    for entry in clean(rec)["open"]:
        event = entry["event"]
        rule = EVENTS[event]
        if kind in rule["kinds"]:
            return {
                "id": entry["id"],
                "event": event,
                "zone": rule["zone"],
                "role": rule["role"],
                "hall": rule["hall"].copy(),
                "why": rule["why"].format(n=entry["n"]),
            }
    return None


def used(rec: dict, id: int) -> bool:
    """Remove an open event by ID."""
    if _integer(id) is None or not isinstance(rec, dict):
        return False
    record = clean(rec)
    for index, entry in enumerate(record["open"]):
        if entry["id"] == id:
            del record["open"][index]
            rec.clear()
            rec.update(record)
            return True
    return False


def bend(hall: dict | None, lean_hall: dict | None) -> dict:
    """Copy a hall grammar and apply the event's changes."""
    result = dict(hall or {})
    if not lean_hall:
        return result

    if "arms_more" in lean_hall and "arms_max" in result:
        result["arms_max"] = min(4, result["arms_max"] + lean_hall["arms_more"])
    if "node" in lean_hall:
        result["node"] = lean_hall["node"]
    if "run_less" in lean_hall and "run_max" in result:
        result["run_max"] = max(12, round(result["run_max"] * lean_hall["run_less"]))
        if "run_min" in result:
            result["run_min"] = min(result["run_min"], result["run_max"])
    return result
