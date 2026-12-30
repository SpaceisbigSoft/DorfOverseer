"""Plan an emergency store and test the alarm behind the fort's defences."""
from __future__ import annotations

from math import isfinite

from digest import _d, _l
from planner_core import TICKS_PER_DAY, Proposal, young_fort
from util import int_or_none

# These defaults are guesses.
CONFIG = {
    "inner_core_on": True,
    "alarm_test_on": True,
    "inner_core_min_citizens": 20,
    "inner_core_days": 42,
    "inner_core_look_days": 28,
    "inner_core_hold_days": 7,
    "inner_core_levels_max": 6,
    "inner_core_cooldown_ticks": 300,
    "inner_core_switch_cooldown_ticks": 300,
}

PARTS = {
    "beds": "beds",
    "seats": "seats",
    "prayer": "a place of prayer",
    "food": "food",
    "drink": "drink",
    "field": "a field",
    "water": "safe water",
    "hospital": "a hospital",
}

BEDROOMS = ("bedrooms", "suites")
BUILDINGS = {
    "beds": BEDROOMS,
    "seats": ("dining",),
    "prayer": ("temple",),
    "food": ("storage",),
    "drink": ("storage",),
    "field": ("farms",),
    "water": ("well",),
    "hospital": ("hospital",),
}


# (r6 c2) kept local: text and floats may come from the config
def _int(value) -> int | None:
    if type(value) not in (int, float, str):
        return None
    try:
        return int_or_none(value)
    except (OverflowError, TypeError, ValueError):
        return None


def _ordered(value) -> list:
    if not isinstance(value, dict):
        return _l(value)
    entries = []
    for key, item in value.items():
        index = _int(key)
        if index is not None:
            entries.append((index, item))
    return [item for _, item in sorted(entries, key=lambda entry: entry[0])]


def section(s: dict) -> dict:
    s = _d(s)
    sec = _d(s.get("inner_core"))
    errors = s.get("_errors")
    if "error" in sec or "inner_core" in _d(errors) or "inner_core" in _l(errors):
        return {}
    return sec


def _setting(cfg: dict, key: str) -> bool:
    return bool(_d(cfg).get(key, CONFIG[key]))


def _limit(cfg: dict, key: str) -> int:
    value = _int(_d(cfg).get(key))
    return CONFIG[key] if value is None else value


def _saved(memory) -> dict:
    return _d(_d(getattr(memory, "ext", None)).get("inner_core"))


def _book(memory) -> dict:
    ext = _d(getattr(memory, "ext", None))
    book = ext.setdefault("inner_core", {})
    if not isinstance(book, dict):
        book = ext["inner_core"] = {}
    return book


def _due(now: int, previous, interval: int) -> bool:
    tick = _int(previous)
    return tick is None or not 0 <= now - tick < interval


def _number(value) -> bool:
    return type(value) is int or (type(value) is float and isfinite(value))


def care(traits: dict) -> float:
    sliders = [_d(traits).get(key) for key in ("caution", "fortification")]
    return sum(max(-100, min(100, value)) for value in sliders if _number(value)) / 200


def want_days(traits: dict, cfg: dict) -> int:
    level = care(traits)
    return 0 if level <= -0.6 else round(_limit(cfg, "inner_core_days") * (1 + level))


def switch_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    sec = section(s)
    if not sec:
        return
    have = _d(sec.get("switches"))
    want = {"on": _setting(ctx.cfg, "inner_core_on"), "alarm": _setting(ctx.cfg, "alarm_test_on")}
    if any((have.get(key) is True) != value for key, value in want.items()):
        proposals.append(Proposal(
            "inner_core_switch", {"type": "inner_core_switch", "switches": want},
            "the switches of the emergency core as the settings have them", 6,
        ))


def off(s: dict, ctx, proposals: list, notes: list) -> None:
    have = _d(section(s).get("switches"))
    if have.get("on") is True or have.get("alarm") is True:
        proposals.append(Proposal(
            "inner_core_switch", {"type": "inner_core_switch", "switches": {"on": False, "alarm": False}},
            "switch off the emergency core and its alarm", 1,
        ))


def _parts(value) -> list[str]:
    return [part for part in _ordered(value) if isinstance(part, str) and part in PARTS]


def _keep_wish(book: dict, core: dict, citizens: int, traits: dict, cfg: dict) -> None:
    if (_int(core.get("inner")) or 0) < 1:
        book.pop("wish", None)
        return
    kinds = {kind for part in _parts(core.get("missing")) for kind in BUILDINGS.get(part, ())}
    holds = _int(core.get("holds"))
    if holds is not None and holds < citizens:
        kinds.update(BEDROOMS)
    if not kinds:
        book.pop("wish", None)
        return
    cap = max(0, _limit(cfg, "inner_core_levels_max"))
    elevs = [_int(level) for level in _ordered(core.get("elevs"))[:cap]]
    book["wish"] = {
        "kinds": sorted(kinds),
        "elevs": [level for level in elevs if level is not None],
        "weight": max(0.0, min(1.0, 0.5 + 0.5 * care(traits))),
    }


def site_wish(memory, kind, cfg) -> dict | None:
    if not _setting(cfg, "inner_core_on"):
        return None
    wish = _d(_saved(memory).get("wish"))
    kinds = _ordered(wish.get("kinds"))
    weight = wish.get("weight")
    if not isinstance(kind, str) or kind not in kinds or not _number(weight) or not 0 < weight <= 1:
        return None
    inside = _ordered(wish.get("elevs"))
    if not inside or any(type(level) is not int for level in inside):
        return None
    return {"elevs": inside, "weight": weight}


def prefer(memory, kind, elevs, cfg) -> list:
    hint = site_wish(memory, kind, cfg)
    if hint is None or not isinstance(elevs, list) or not elevs or any(type(e) is not int for e in elevs):
        return elevs
    inside = set(hint["elevs"])
    count = 1 + round(hint["weight"] * (len(elevs) - 1))
    front, rest = [], []
    for index, level in enumerate(elevs):
        if index < count and level in inside:
            front.append(level)
        else:
            rest.append(level)
    return front + rest


def _store(s: dict, store: dict, core: dict, ctx, book: dict, now: int, citizens: int, notes: list) -> Proposal | None:
    days = _int(core.get("days"))
    if days is None:
        return None
    cfg = _d(ctx.cfg)
    want = want_days(ctx.traits, cfg)
    state = _d(book.get("store"))
    on = state.get("on") is True
    since = _int(state.get("since"))
    want_on = days < want if on else 2 * days < want
    hold = _limit(cfg, "inner_core_hold_days") * TICKS_PER_DAY
    if want_on != on and _due(now, since, hold):
        on, since = want_on, now
    book["store"] = {"on": on, "since": since}
    if not on or want <= 0 or young_fort(s, cfg):
        if store.get("linked") is True and _due(now, book.get("store_asked"), TICKS_PER_DAY):
            book["store_asked"] = now                        # (full, or not wanted any more: its links end)
            return Proposal("inner_core", {"type": "inner_core", "op": "store", "drink": 0, "meals": 0}, "the emergency store is full: its links end", 5)
        return None

    stocks = _d(s.get("stocks"))
    citizen_days = citizens * want
    drink = (2 * citizen_days + 41) // 42 if (_int(stocks.get("drink")) or 0) >= 4 * citizens else 0
    meals = (citizen_days + 41) // 42 if (_int(stocks.get("prepared_meals")) or 0) >= 2 * citizens else 0
    if not drink and not meals:
        return None

    no = store.get("no")
    refusal = no.strip() if isinstance(no, str) else ""
    interval = (28 if refusal else 1) * TICKS_PER_DAY
    if refusal and _due(now, book.get("store_told"), interval):
        notes.append(f"no place for the emergency store: {refusal}")
        book["store_told"] = now
    if not _due(now, book.get("store_asked"), interval):
        return None

    book["store_asked"] = now
    return Proposal(
        "inner_core", {"type": "inner_core", "op": "store", "drink": drink, "meals": meals},
        f"an emergency store behind the last bridge: food and drink there for {days} of {want} days", 5,
    )


def rule(s: dict, ctx, proposals: list, notes: list) -> None:
    s = _d(s)
    sec = section(s)
    if not sec:
        return
    cfg, traits = _d(ctx.cfg), _d(ctx.traits)
    switches = _d(sec.get("switches"))
    on, alarm = switches.get("on") is True, switches.get("alarm") is True
    core_on = on and _setting(cfg, "inner_core_on")
    citizens = _int(ctx.citizens)
    if not (on or alarm) or citizens is None or citizens < _limit(cfg, "inner_core_min_citizens"):
        if not core_on:
            _saved(ctx.memory).pop("wish", None)
        return

    book = _book(ctx.memory)
    look = _d(sec.get("look"))
    core = _d(look.get("core"))
    if core_on:
        _keep_wish(book, core, citizens, traits, cfg)
    else:
        book.pop("wish", None)

    from planner_siege_lane import _links_short, lane_quiet

    if not lane_quiet(s, ctx.memory, traits, cfg):
        return
    now = _int(ctx.now)
    if now is None:
        return
    tick = _int(look.get("tick"))
    pending = _d(book.get("look"))
    if pending.get("tick") != tick:
        book.pop("look", None)
        pending = {}
    clock = _int(sec.get("now"))                             # (the look is dated by the game's own clock)
    clock = now if clock is None else clock
    age_limit = _limit(cfg, "inner_core_look_days") * TICKS_PER_DAY
    # (a pile or a lever is placed by a look of five days at most: with one still to come it looks sooner)
    piles = _d(sec.get("store"))
    to_come = core_on and _d(book.get("store")).get("on") is True and not piles.get("no") and any(
        _d(piles.get(k)).get("stands") is False for k in ("drink", "meals"))
    if to_come or alarm and any(_d(b).get("what") == "gate" for b in _ordered(_d(look.get("alarm")).get("bad"))):
        age_limit = min(age_limit, 4 * TICKS_PER_DAY)
    if sec.get("looking") is True or tick is None or not 0 <= clock - tick < age_limit:
        tries = _int(pending.get("tries")) or 0
        if tries < 20 or _due(now, pending.get("asked"), TICKS_PER_DAY):
            book["look"] = {"tick": tick, "tries": 1 if tries >= 20 else tries + 1, "asked": now}
            proposals.append(Proposal("inner_core", {"type": "inner_core", "op": "look"}, "look behind the last bridge", 5))
        return

    if core_on:
        proposal = _store(s, _d(sec.get("store")), core, ctx, book, now, citizens, notes)
        if proposal is not None:
            proposals.append(proposal)
            return

    if not alarm or not _setting(cfg, "alarm_test_on") or not _due(now, book.get("lever_asked"), TICKS_PER_DAY):
        return
    for row in _ordered(_d(look.get("alarm")).get("bad")):
        row = _d(row)
        gate_id = _int(row.get("id"))
        if row.get("what") == "gate" and gate_id is not None:
            if not _links_short(s):
                book["lever_asked"] = now
                proposals.append(Proposal(
                    "inner_core", {"type": "inner_core", "op": "lever", "id": gate_id},
                    "give a gate on the alarm line a lever", 5,
                ))
            return


def _shown(value) -> str:
    number = _int(value)
    return "?" if number is None else str(number)


def _core_line(core: dict, *, show_empty: bool = False) -> str:
    holds, days = _shown(core.get("holds")), _shown(core.get("days"))
    text = f"behind the last bridge: beds for {holds}, food and drink for {days} days"
    missing = [PARTS[part] for part in _parts(core.get("missing"))]
    if missing or show_empty:
        text += "; missing: " + (", ".join(missing) or "none")
    if "water" in _parts(core.get("unknown")) or _d(core.get("has")).get("water") == "unknown":
        text += "; water not judged"
    if core.get("flood") is True:
        text += "; the well there could flood it"
    return text


def note(s: dict, memory, cfg: dict) -> list:
    look = _d(section(s).get("look"))
    tick = _int(look.get("tick"))
    if tick is None:
        return []
    book = _book(memory)
    if tick == _int(book.get("seen_tick")):
        return []
    alarm = _d(look.get("alarm"))
    ok = alarm.get("ok")
    worse = book.get("alarm_ok") is True and ok is False
    book["seen_tick"] = tick
    book["alarm_ok"] = ok if isinstance(ok, bool) else None
    told = _int(book.get("told"))
    if told is not None and (tick == told or (not worse and tick - told < 84 * TICKS_PER_DAY)):
        return []
    line = alarm.get("line")
    lines = [line] if isinstance(line, str) and line.strip() else []
    lines.append(_core_line(_d(look.get("core"))))
    book["told"] = tick
    return lines


def journal(s: dict, memory) -> list[dict]:
    look = _d(section(s).get("look"))
    if not look:
        return []
    lines = [_core_line(_d(look.get("core")), show_empty=True)]
    alarm = _d(look.get("alarm"))
    if alarm:
        left, bad = _shown(alarm.get("n_left")), _shown(alarm.get("n_bad"))
        lines.append(f"alarm test: {left} left, {bad} bad")
    return [{"kind": "defence", "text": line} for line in lines]
