"""Plan the width of the main stair and decide when the fort needs another.

The stair book keeps the crowding clock, the landing wait, the refusal delays,
and up to six journal lines.
"""
from __future__ import annotations

from digest import _d, _l
from planner_core_base import TICKS_PER_DAY, abs_tick
from util import int_or_none as _int

BOOK = "stairs"
YEAR = 336
GAP_DAYS = 14
FOOD_EACH, DRINK_EACH = 10, 5       # under this a dwarf no stair work is begun (guesses)
CONFIG = {
    "stairs_on": True,
    "stairs_wide_on": True,
    "stairs_second_on": True,
    # These numbers are guesses.
    "stairs_crowd_pct": 12,
    "stairs_clear_pct": 6,
    "stairs_least_looks": 400,
    "stairs_hold_days": 28,
    "stairs_great_days": 84,
    "stairs_review_pop": 50,
    "stairs_guess_pop": 80,
    "stairs_landing_days": 28,
    "stairs_rest_days": 84,
    "stairs_wide_score": 40,
}


def _book(memory) -> dict:
    book = memory.ext.get(BOOK)
    if not isinstance(book, dict):
        book = memory.ext[BOOK] = {}
    return book


def _say(book: dict, text: str) -> None:
    book["say"] = [*_l(book.get("say")), {"kind": "stairs", "text": text}][-6:]


def _open_projects(s: dict) -> list:
    return _l(_d(s.get("projects")).get("open"))


def _second_state(s: dict):
    return _d(_d(s.get("stairs")).get("second")).get("state")


def _population(s: dict) -> int:
    return _int(_d(s.get("dwarves")).get("total")) or 0


def style_wants(traits, culture) -> int:
    from culture import profile_from
    from quirks import has_rule

    history = culture if isinstance(culture, dict) else None
    try:
        want = profile_from(_d(traits), history).get("stairwells")
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
        want = None
    if type(want) is not int or want not in (1, 2, 4):
        want = 1
    return want + (2 if has_rule(_d(history), "many_stairs") else 0)


def _wide_wanted(traits, culture, wide_score) -> tuple[bool, str]:
    sliders = {
        name: value if type(value) in (int, float) and -200 <= value <= 200 else 0
        for name, value in _d(traits).items()
    }
    want = style_wants(sliders, culture)
    growth = sliders.get("growth", 0)
    if sliders.get("caution", 0) >= 50 and want != 1:
        return False, "cautious"
    if growth <= -40:
        return False, "a small hold"
    if sliders.get("outsiders", 0) <= -100:
        return False, "a hermit's hold"
    if want == 1:
        return True, "one great stair"
    score = (4 * growth + 3 * sliders.get("trade", 0) + 3 * sliders.get("industriousness", 0)
             - 3 * sliders.get("fortification", 0)) / 10
    if score >= wide_score:
        return True, "a busy fort"
    return False, "its sliders ask for no more"


def wide_wanted(traits, culture) -> tuple[bool, str]:
    return _wide_wanted(traits, culture, CONFIG["stairs_wide_score"])


def found_filter(s: dict, ctx, proposals: list, notes: list) -> None:
    cfg = _d(ctx.cfg)
    c = {k: cfg.get(k, v) for k, v in CONFIG.items()}
    if c["stairs_wide_on"] is False or cfg.get("grandplan_on"):
        return
    for p in proposals:
        action = _d(p.action)
        if action.get("type") != "found_fort" or action.get("dry_run") or "wide_stair" in action:
            continue
        traits = getattr(ctx, "traits", None)
        culture = getattr(getattr(ctx, "memory", None), "culture", None)
        wide, why = _wide_wanted(traits, culture, c["stairs_wide_score"])
        if wide:
            p.action = dict(action, wide_stair=True)
            p.reason += f"; its stair is planned three wide from the second level down ({why})"


def note(s: dict, memory, cfg: dict) -> None:
    c = {k: _d(cfg).get(k, v) for k, v in CONFIG.items()}
    book, now = _book(memory), abs_tick(s)
    # The reply handler has no config argument.
    book["rest_days"] = c["stairs_rest_days"]
    since = _int(book.get("since"))
    if since is not None and since > now:
        book["since"] = since = now

    use = _d(_d(s.get("stairs")).get("use"))
    looks = _int(use.get("looks")) or 0
    pct = use.get("pct")
    if (not use or "stairs" in _d(s.get("_errors")) or looks < c["stairs_least_looks"]
            or type(pct) not in (int, float) or not 0 <= pct <= 100):
        book["measured"] = False
        # a report without looks now and then is nothing; two weeks of it, and the days counted so far prove no lasting crowd
        gap = _int(book.get("gap"))
        if gap is None or gap > now:
            book["gap"] = now
        elif now - gap > GAP_DAYS * TICKS_PER_DAY:
            book["crowded"] = False
            book.pop("since", None)
        return

    book.pop("gap", None)
    book["measured"], book["pct"] = True, pct
    was_crowded = book.get("crowded") is True
    if pct >= c["stairs_crowd_pct"]:
        book["crowded"] = True
    elif pct < c["stairs_clear_pct"]:
        book["crowded"] = False

    if book.get("crowded") is True:
        if not was_crowded or since is None:
            book["since"] = now
    elif pct < c["stairs_clear_pct"]:
        book.pop("since", None)


def quiet(s: dict, memory, cfg: dict, proposals=()) -> tuple[bool, str]:
    from planner_core import food_per_dwarf, has_farms, shop_count

    if s.get("civ_alert") is True:
        return False, "the alarm"
    if _d(s.get("others_on_map")).get("threats_that_can_reach_dwarves"):
        return False, "a threat can reach the dwarves"
    if getattr(memory, "crisis", None):
        return False, "a crisis"
    drink = _int(_d(s.get("stocks")).get("drink")) or 0
    pop = max(1, _population(s))
    if not has_farms(s) or food_per_dwarf(s) < FOOD_EACH or drink < DRINK_EACH * pop:
        return False, "hunger"
    buildings = _d(s.get("buildings"))              # (0.120 w2) before any work that is not needed yet: links, wide halls, stairs
    if (shop_count(buildings, "Still") < 1 or shop_count(buildings, "Kitchen") < 1
            or (_int(_d(buildings.get("other")).get("Bed")) or 0) < 5):
        return False, "still, kitchen and beds first"
    if (_int(_d(s.get("labor")).get("miners")) or 0) < 1:
        return False, "no miner"
    if any(_d(project).get("urgent") is True for project in _open_projects(s)):
        return False, "urgent work"
    if any(getattr(p, "urgent", None) is True or _d(getattr(p, "action", None)).get("urgent") is True for p in proposals):
        return False, "urgent work"
    return True, ""


def crowd_asks(s: dict, memory, cfg: dict, want: int) -> tuple[bool, str]:
    c = {k: _d(cfg).get(k, v) for k, v in CONFIG.items()}
    if c["stairs_second_on"] is False or _second_state(s) in ("open", "marked"):
        return False, ""

    book, now = _book(memory), abs_tick(s)
    rest = _int(book.get("rest_until"))
    if rest is not None and 0 < rest - now <= YEAR * TICKS_PER_DAY:
        return False, ""

    pop = _population(s)
    if book.get("measured") is not True:
        if want >= 2 and pop >= c["stairs_guess_pop"]:
            return True, f"a guess from {pop} dwarves without enough looks"
        return False, ""

    since = _int(book.get("since"))
    if book.get("crowded") is not True or since is None:
        return False, ""
    days = (now - since) // TICKS_PER_DAY
    hold = c["stairs_great_days"] if want == 1 else c["stairs_hold_days"]
    review = c["stairs_review_pop"]
    if days >= hold and (pop >= review or (days >= 2 * hold and 2 * pop >= review)):
        return True, f"{book.get('pct')}% of looks crowded, {days} days of crowding, {pop} dwarves"
    return False, ""


def landing_first(s: dict, memory, cfg: dict, now: int) -> bool:
    c = {k: _d(cfg).get(k, v) for k, v in CONFIG.items()}
    book = _book(memory)
    main = _d(_d(s.get("stairs")).get("main"))
    if (_int(main.get("blocked")) or 0) <= 0:
        book.pop("landing_at", None)
        return False
    at = _int(book.get("landing_at"))
    if at is None:
        book["landing_at"] = at = now
    return now - at < c["stairs_landing_days"] * TICKS_PER_DAY


def stair_action(s: dict, memory, cfg: dict, want: int, have: int, proposals) -> tuple[dict | None, str]:
    state = _second_state(s)
    if _d(cfg).get("stairs_second_on") is False or state not in ("none", "kept", "given"):
        return None, ""
    ready, why = quiet(s, memory, cfg, proposals)
    if not ready:
        return None, why

    pop, book, now = _population(s), _book(memory), abs_tick(s)
    rest = _int(book.get("rest_until"))
    if rest is not None and 0 < rest - now <= YEAR * TICKS_PER_DAY:
        return None, ""
    by_style = have < want and pop >= 30 and state == "kept" and not book.get("style_no")
    if by_style:
        reason = "style"
        why = f"the fort's style asks for {want} stairwells and ground was kept for one"
    else:
        by_crowd, why = crowd_asks(s, memory, cfg, want)
        if not by_crowd:
            return None, ""
        if landing_first(s, memory, cfg, abs_tick(s)):
            return None, "the landings at the stair first"
        reason = "crowd"
    return {"type": "second_stair", "form": "block" if pop >= 100 else "row", "reason": reason}, why


def rule(s: dict, ctx, proposals: list, notes: list) -> None:
    from planner_core import Proposal, shop_count

    memory, cfg = ctx.memory, ctx.cfg
    if memory is None or _d(cfg).get("stairs_wide_on") is False:
        return
    main = _d(_d(s.get("stairs")).get("main"))
    if (_int(main.get("planned")) or 0) < 3 or (_int(main.get("due")) or 0) <= 0 or main.get("under_way"):
        return
    if not quiet(s, memory, cfg, proposals)[0]:
        return
    buildings = _d(s.get("buildings"))
    beds = _int(_d(buildings.get("other")).get("Bed")) or 0
    if shop_count(buildings, "Still") < 1 or shop_count(buildings, "Kitchen") < 1 or beds < 5:
        return
    for project in _open_projects(s):
        project = _d(project)
        if project.get("phase") == "dig" and project.get("kind") == "way_in":
            return
    until = _int(_book(memory).get("sides_until"))
    if until is not None and until > abs_tick(s):
        return
    proposals.append(Proposal("stairs_sides", {"type": "stair_sides"},
                              "the main stair was planned three wide and its side steps can now be cut", 6))


def record(action: dict, reply: dict, memory, now: int) -> None:
    r, kind = _d(reply), action.get("type")
    if memory is None or action.get("dry_run") or r.get("dry_run"):
        return

    ok = r.get("ok") is True
    if kind == "found_fort":
        if not ok:
            return
        book = _book(memory)
        wide, narrow = r.get("wide_stair"), r.get("narrow_stair")
        if isinstance(wide, dict):
            for key in ("from_elevation", "elevation", "from_z", "z", "from", "top"):
                elevation = _int(wide.get(key))
                if elevation is not None:
                    _say(book, f"stair planned three wide from elevation {elevation}")
                    break
            else:
                _say(book, "stair planned three wide")
        if isinstance(narrow, str) and narrow:
            _say(book, f"stair planned narrow ({narrow})")
        return

    if kind not in ("stair_sides", "second_stair"):
        return
    second = kind == "second_stair"
    book = _book(memory)
    until = "rest_until" if second else "sides_until"
    if ok:
        book["nos"] = 0
        if second:
            book[until] = now + (_int(book.get("rest_days")) or CONFIG["stairs_rest_days"]) * TICKS_PER_DAY
            book["crowded"] = False
            book.pop("since", None)
            _say(book, "digging begun on a second staircase")
        else:
            book.pop(until, None)
            _say(book, "cutting begun on the side steps of the main stair")
        return

    if r.get("waiting") or r.get("timed_out"):
        days = 1
    elif r.get("rejected") or r.get("ok") is False:
        nos = _int(book.get("nos")) or 0
        days = 14 * 2 ** min(nos, 3)
        book["nos"] = nos + 1
        if second and action.get("reason") == "style":
            book["style_no"] = True
    else:
        return
    book[until] = now + days * TICKS_PER_DAY


def journal(s: dict, memory) -> list[dict]:
    return _l(_book(memory).pop("say", None))
