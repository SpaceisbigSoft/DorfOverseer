"""Plan the wagon way and the court beyond the inner depot."""
from __future__ import annotations

from math import isfinite

from digest import _d, _l, game_text
from planner_core import TICKS_PER_DAY, TICKS_PER_YEAR, Proposal, abs_tick, young_fort

WAY_CONFIG = {"wagon_way_on": True, "wagon_way_cooldown_ticks": 1200}      # (each switch its own feature file: a key begins with its name)
GUEST_CONFIG = {"guest_way_on": True}
COURT_CONFIG = {
    "receiving_court_on": True,
    "receiving_low": -40,
    "receiving_street": 25,
    "receiving_ward": 40,
    "receiving_cooldown_ticks": 1200,
}
CONFIG = {**WAY_CONFIG, **GUEST_CONFIG, **COURT_CONFIG, "winter_wells_roads_on": True, "deep_depot_bays_on": True}
_SEASON = 100800
_RECHECK = ("clearing", "blocked", "none")
_SWITCHES = {
    "way": "wagon_way_on",
    "court": "receiving_court_on",
    "guest": "guest_way_on",
}
_COURT_WORDS = {
    "plan": "lay out the receiving court by the inner depot",
    "bridge": "make a bridge for the receiving court",
    "store_lost": "check the missing transfer stockpile",
    "guest": "make a way to the guests' rooms past the inner bridge",
    "street": "keep the outer strip for a street or ward",
}


def _number(value) -> int | float | None:
    if type(value) is int or (type(value) is float and isfinite(value)):
        return value
    return None


def _slider(traits: dict, key: str) -> int | float:
    return _number(_d(traits).get(key)) or 0


def _limit(cfg: dict, key: str) -> int | float:
    value = _number(_d(cfg).get(key))
    return CONFIG[key] if value is None else value


def _on(cfg: dict, key: str) -> bool:
    return bool(_d(cfg).get(key, CONFIG[key]))


def plain(traits: dict, cfg: dict) -> str | None:
    low = _limit(cfg, "receiving_low")
    for key in ("outsiders", "surface", "trade"):
        value = _slider(traits, key)
        if value <= low:
            return f"a plain low entry ({key.capitalize()} {value})"
    return None


def street(traits: dict, cfg: dict) -> bool:
    high = _limit(cfg, "receiving_street")
    return _slider(traits, "trade") >= high and _slider(traits, "growth") >= high


def ward(traits: dict, cfg: dict) -> bool:
    high = _limit(cfg, "receiving_ward")
    return _slider(traits, "fortification") >= high and _slider(traits, "growth") >= high


def guests(s: dict, memory) -> bool:
    try:
        import planner_taverns

        return planner_taverns.how(s, memory) == "public"
    except Exception:
        return False


def depot_bays(traits: dict, cfg: dict) -> bool:
    from design_rules import mix_of, nearest_preset

    mixed = mix_of(traits)
    kind = mixed[0][0] if mixed else nearest_preset(traits)
    return _on(cfg, "deep_depot_bays_on") and kind in ("Deep mine", "Merchant city")


def _section(s: dict, key: str) -> dict:
    s = _d(s)
    sec = _d(s.get(key))
    errors = s.get("_errors")
    if "error" in sec or key in _d(errors) or key in _l(errors):
        return {}
    return sec


def _book(memory) -> dict:
    ext = _d(getattr(memory, "ext", None))
    book = ext.setdefault("receiving", {})
    if not isinstance(book, dict):
        book = ext["receiving"] = {}
    return book


def _why(sec: dict) -> str:
    value = sec.get("why")
    return game_text(value, 160) if isinstance(value, str) else ""


def _reported_switches(s: dict) -> dict:
    on = _d(_section(s, "receiving").get("on"))
    return {"way": _section(s, "wagons_way").get("on"), "court": on.get("court"), "guest": on.get("guest")}


def switch_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    changes = {}
    for key, current in _reported_switches(s).items():
        wanted = _on(ctx.cfg, _SWITCHES[key])
        if isinstance(current, bool) and current != wanted:
            changes[key] = wanted
    winter = _section(s, "wagons_way").get("winter_on")
    wanted = _on(ctx.cfg, "winter_wells_roads_on")
    if isinstance(winter, bool) and winter != wanted:
        changes["winter"] = wanted
    if changes:
        proposals.append(Proposal(
            "receiving_switch", {"type": "receiving_switch", **changes},
            "set the wagon way, court and guest switches as configured", 5,
        ))


def off(s: dict, ctx, proposals: list, notes: list) -> None:
    if any(value is True for value in _reported_switches(s).values()) or _section(s, "wagons_way").get("winter_on") is True:
        proposals.append(Proposal(
            "receiving_switch", {"type": "receiving_switch", **dict.fromkeys(_SWITCHES, False), "winter": False},
            "switch off the wagon way, winter roads, receiving court and guest ways", 1,
        ))


def way_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    sec = _section(s, "wagons_way")
    if sec.get("on") is not True or not _on(ctx.cfg, "wagon_way_on"):
        return

    eligible = sec.get("eligible")
    bridge_eligibility = type(eligible) is bool
    if bridge_eligibility and "wagons_way" in _d(_d(s.get("perf")).get("kept_age")):
        return

    action = {"type": "wagon_way"}
    check_id = sec.get("check_id")
    if bridge_eligibility and isinstance(check_id, str) and check_id:
        action["id"] = check_id

    state = sec.get("state")
    if state is None:
        if not bridge_eligibility or eligible:
            proposals.append(Proposal("wagon_way", action, "claim a way for the wagons", 5))
        return
    if not isinstance(state, str) or not state:
        return
    if state == "blocked":
        why = _why(sec) or "no reason reported"
        notes.append(f"the wagon way is blocked ({why})")

    from planner_siege_lane import lane_quiet

    if not lane_quiet(s, ctx.memory, ctx.traits, ctx.cfg):
        return

    date = _d(s.get("date"))
    year = _number(date.get("year"))
    year_tick = _number(date.get("tick"))
    can_look = sec.get("look_eligible") is True if bridge_eligibility else True
    if can_look and year is not None and year_tick is not None and 140 <= year_tick // TICKS_PER_DAY <= 168:
        book = _book(ctx.memory)
        if book.get("autumn_completed") != year and (bridge_eligibility or book.get("autumn") != year):
            if not bridge_eligibility:
                # Old bridges have no answer that confirms a forced inspection.
                book["autumn"] = year
            look = dict(action, look=True)
            if "id" in look:
                look["id"] += ":look"
            proposals.append(Proposal(
                "wagon_way", look, "look over the wagon way before the autumn caravan", 5,
            ))
            return

    if not bridge_eligibility:
        looked = _number(sec.get("looked"))
        if looked is None or looked < 0 or year is None or year_tick is None:
            return
        now = abs_tick(s)
        eligible = looked // _SEASON != now // _SEASON or (state in _RECHECK and now - looked >= TICKS_PER_DAY)
    if eligible:
        proposals.append(Proposal("wagon_way", action, "check the wagon way again", 5))


def record_way(action: dict, reply: dict, memory, now: int) -> None:
    if (action.get("type") == "wagon_way" and action.get("look") is True
            and action.get("dry_run") is not True and reply.get("dry_run") is not True
            and type(reply.get("ok")) is bool and reply.get("inspection_completed") is True):
        _book(memory)["autumn_completed"] = now // TICKS_PER_YEAR


def court_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    sec = _section(s, "receiving")
    cfg, traits, memory = ctx.cfg, ctx.traits, ctx.memory
    if not sec or not _on(cfg, "receiving_court_on"):
        return

    ways = _number(_d(sec.get("guest")).get("ways"))
    if ways is not None and ways > 0:
        unit = "way" if ways == 1 else "ways"
        notes.append(f"the guests' rooms have {ways} {unit} into the fort past the inner bridge")

    low = plain(traits, cfg)
    joined = _section(s, "inner_depot").get("joined")
    live_join = joined is True or _number(joined) is not None
    bays = live_join and _on(cfg, "wagon_way_on") and depot_bays(traits, cfg)
    reported = _d(sec.get("options"))
    store = _d(sec.get("store"))
    stage = sec.get("stage")
    pending_bay = store.get("bay") is True and (store.get("state") == "ready" or stage == "store_lost")
    if low is not None:
        book = _book(memory)
        if not book.get("plain"):
            notes.append(low)
            book["plain"] = True
        if not bays and not pending_bay and reported.get("bays") is not True:
            return

    if not isinstance(stage, str) or not stage:
        return

    from planner_siege_lane import lane_quiet

    if young_fort(s, cfg) or not lane_quiet(s, memory, traits, cfg):
        return
    why = _why(sec)
    if stage == "wait":
        notes.append(f"the receiving court waits ({why or 'no reason reported'})")

    opts = {
        "want": low is None,
        "guests": low is None and _on(cfg, "guest_way_on") and guests(s, memory),
        "street": low is None and (street(traits, cfg) or ward(traits, cfg)),
    }
    if bays or pending_bay or reported.get("bays") is True:
        opts["bays"] = bays
    has_join = live_join or bool(_d(sec.get("bridge")))
    reports_options = all(type(reported.get(key)) is bool for key in ("want", "guests", "street"))
    current = reported if reports_options else _d(_book(memory).get("sent"))
    refresh = has_join and any(current.get(key) != value for key, value in opts.items())
    if stage in ("none", "wait", "done") and not refresh:
        return

    if stage in ("none", "wait", "done"):
        text = "update the receiving court's plans"
    else:
        text = _COURT_WORDS.get(stage, f"the next step for the receiving court ({stage})")
    if why:
        text += f" ({why})"
    proposals.append(Proposal("receiving", {"type": "receiving", **opts}, text, 7))
    if not reports_options:
        _book(memory)["sent"] = opts


def guest_coming(s: dict, cfg: dict) -> bool:
    if not _on(cfg, "guest_way_on") or not _on(cfg, "receiving_court_on"):
        return False
    sec = _section(s, "receiving")
    opts = _d(sec.get("options"))
    if opts.get("want") is False and (opts.get("bays") is True or _d(sec.get("bridge")).get("bay_only") is True):
        return False
    refused = sec.get("refused")
    return (
        _d(sec.get("bridge")).get("state") in ("ready", "up")
        and _d(sec.get("guest")).get("state") != "done"
        and "guest" not in _d(refused)
        and "guest" not in _l(refused)
    )


def note(s: dict, memory, cfg: dict) -> list:
    for section, field, label in (
        ("wagons_way", "state", "the wagon way"),
        ("receiving", "stage", "the receiving court"),
    ):
        state = _section(s, section).get(field)
        if not isinstance(state, str) or not state:
            continue
        book = _book(memory)
        before = book.get(section)
        if before == state:
            continue
        book[section] = state
        if isinstance(before, str):
            lines = [line for line in _l(book.get("say")) if isinstance(line, str)]
            book["say"] = [*lines, f"{label} ({state})"][-6:]
    return []


def journal(s: dict, memory) -> list[dict]:
    book = _d(_d(getattr(memory, "ext", None)).get("receiving"))
    return [{"kind": "expansion", "text": line} for line in _l(book.pop("say", None)) if isinstance(line, str)]
