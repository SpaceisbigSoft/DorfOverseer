"""Ask for a cross-link between halls on one level and remember the reply."""
from __future__ import annotations

from math import isfinite

from digest import _d, _l
from planner_core_base import TICKS_PER_DAY, abs_tick
from util import int_or_none as _int

BOOK = "links"
CONFIG = {
    "links_on": True,
    "links_long_on": True,
    # These numbers are guesses.
    "links_from_pop": 20,
    "links_rest_days": 56,
    "links_none_days": 84,
    "links_rest_free": 3,
    "links_rest_step": 3,
    "links_rest_most": 5,
    "links_paced_least": 8,
    "links_tiles": 40,
    "links_guard": 40,
}

_KINDS = ("ring", "short", "second")
_HABITS = ("war", "prayer", "trade", "solitude", "dig", "life")
# (a stair work asked for in the same cycle is no reason to wait: a second staircase whose search never ends asks for years)
_CONFLICTS = ("found_fort", "hall_link")


def _book(memory) -> dict | None:
    if memory is None:
        return None
    ext = getattr(memory, "ext", None)
    if not isinstance(ext, dict):
        ext = {}
        try:
            memory.ext = ext
        except (AttributeError, TypeError):
            return None
    book = ext.get(BOOK)
    if not isinstance(book, dict):
        book = ext[BOOK] = {}
    return book


def _number(value, default=0):
    if type(value) is int or type(value) is float and isfinite(value):
        return value
    return default


def _integer(value) -> int | None:
    if type(value) not in (int, float, str):
        return None
    try:
        return _int(value)
    except (TypeError, ValueError, OverflowError):
        return None


def _days(value, default: int) -> int:
    days = _integer(value)
    return default if days is None or days < 0 else days


# (r6 c2) kept local: unlike util's helpers (a float that is whole counts)
def _whole(value) -> int | None:
    value = _number(value, None)
    if value is None or value < 0:
        return None
    whole = int(value)
    return whole if whole == value else None


def character(traits, memory) -> dict:
    try:
        from planner_habits import parts

        blend = parts(traits, memory)
    except (ImportError, AttributeError, KeyError, TypeError, ValueError, OverflowError):
        blend = []

    shares = []
    for part in _l(blend):
        if isinstance(part, (list, tuple)) and len(part) == 2:
            word, share = part
            if word in _HABITS and _number(share, None) is not None:
                shares.append((word, share))

    who = max(shares, key=lambda part: part[1], default=(None, 0))[0]
    if who in ("war", "solitude"):
        return {"kinds": ["second"], "first": None, "who": who}
    ring = who == "prayer" or any(word == "prayer" and share >= 0.4 for word, share in shares)
    return {"kinds": list(_KINDS), "first": "ring" if ring else None, "who": who}


def _paced(s, memory) -> bool:
    book = _d(_d(getattr(memory, "ext", None)).get(BOOK))
    until = _whole(book.get("round_until"))
    if until is None:
        return False
    try:
        return 0 < until - abs_tick(s) <= 1400 * TICKS_PER_DAY
    except Exception:
        return False


def ask(s, memory, cfg, traits) -> dict:
    cfg = _d(cfg)
    style = character(traits, memory)
    paced = len(style["kinds"]) > 1 and _paced(s, memory)
    action = {"type": "hall_link", "kinds": ["second"] if paced else style["kinds"]}
    if paced:
        action["least"] = _days(cfg.get("links_paced_least"), CONFIG["links_paced_least"])
    elif style["first"] is not None:
        action["first"] = style["first"]
    guard = _number(cfg.get("links_guard"), CONFIG["links_guard"])
    if _number(_d(traits).get("fortification")) >= guard:
        action["guard"] = True
    if cfg.get("links_long_on") is not False:
        action["shoulders"] = True
        who = style["who"]
        if who != "solitude" and (who != "war" or action.get("guard") is True):
            action["long"] = True
    return action


def rule(s, ctx, proposals, notes) -> None:
    memory = getattr(ctx, "memory", None)
    cfg = {**CONFIG, **_d(getattr(ctx, "cfg", None))}
    if memory is None or cfg["links_on"] is False:
        return

    s = _d(s)
    population = _integer(_d(s.get("dwarves")).get("total")) or 0
    if population < _number(cfg["links_from_pop"], CONFIG["links_from_pop"]):
        return
    errors = s.get("_errors")
    if any(key in _d(errors) or key in _l(errors) for key in ("links", "projects")):
        return
    links = s.get("links")
    if not isinstance(links, dict) or "error" in links or _number(links.get("marked")) > 0:
        return
    projects = _l(_d(s.get("projects")).get("open"))
    if any(_d(_d(project).get("summary")).get("hall_link") is True for project in projects):
        return
    if any(_d(getattr(p, "action", None)).get("type") in _CONFLICTS for p in proposals):
        return

    book = _book(memory)
    if book is None:
        return

    from planner_core import Proposal
    import planner_dig_budget as dig_budget
    from planner_stairs_wide import quiet

    cfg = {**dig_budget.CONFIG, **cfg}
    rest = _integer(book.get("rest_until"))
    try:
        if rest is not None and 0 < rest - abs_tick(s) <= 672 * TICKS_PER_DAY:
            return
        if quiet(s, memory, cfg, proposals)[0] is not True:
            return
        if cfg["dig_budget_on"] is not False:
            budget = dig_budget.budget(s, memory, cfg)
            tiles = _number(cfg["links_tiles"], CONFIG["links_tiles"])
            limit = _number(cfg["dig_budget_over"], dig_budget.CONFIG["dig_budget_over"])
            if budget is not None and dig_budget.load(budget, tiles, 0, cfg) > limit:
                return
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
        return

    action = ask(s, memory, cfg, getattr(ctx, "traits", None))
    if action.get("first") == "ring":
        reason = "the rings of halls closed, a way round for every walk"
    elif action["kinds"] == ["second"]:
        reason = "a second way where rooms hang on one crossing"
    else:
        reason = "the halls of a level joined where the way is long or hangs on one crossing"
    proposals.append(Proposal("hall_link", action, reason, 7))


def note(s, memory, cfg) -> None:
    book = _book(memory)
    if book is not None:
        cfg = _d(cfg)
        book["rest_days"] = _days(cfg.get("links_rest_days"), CONFIG["links_rest_days"])
        book["none_days"] = _days(cfg.get("links_none_days"), CONFIG["links_none_days"])
        book["rest_free"] = _days(cfg.get("links_rest_free"), CONFIG["links_rest_free"])
        book["rest_step"] = max(1, _days(cfg.get("links_rest_step"), CONFIG["links_rest_step"]))
        book["rest_most"] = max(1, _days(cfg.get("links_rest_most"), CONFIG["links_rest_most"]))

        links = _d(_d(s).get("links"))
        standing = _whole(links.get("open"))
        if "error" not in links and standing is not None:
            book["standing"] = standing


def _lines(value) -> list[dict]:
    return [
        {"kind": BOOK, "text": line["text"]}
        for line in _l(value)[-6:]
        if isinstance(line, dict) and isinstance(line.get("text"), str)
    ]


def _link_text(reply: dict) -> str:
    tiles = _integer(reply.get("tiles"))
    elevation = _integer(reply.get("elevation"))
    text = f"a link of {tiles} tiles" if tiles is not None and tiles > 0 else "a link"
    text += " begun between two halls"
    if elevation is not None:
        text += f" at elevation {elevation}"

    details = []
    kind = reply.get("kind")
    if kind == "ring":
        details.append("closes a ring")
    elif kind == "short":
        details.append("shortens a walk")
    elif kind == "second":
        lost = _integer(reply.get("lost"))
        details.append(f"a second way for {lost} rooms" if lost is not None and lost > 0 else "a second way")

    walk = _integer(reply.get("walk"))
    if walk is not None and 0 < walk < 200:
        details.append(f"the way round was {walk} steps")
    if details:
        text += " (" + "; ".join(details) + ")"
    if reply.get("bridge") is True:
        text += ", a place kept for a bridge"
    return text


def record(action, reply, memory, now) -> None:
    action = _d(action)
    if action.get("type") != "hall_link" or action.get("dry_run") or not isinstance(reply, dict) or reply.get("dry_run"):
        return
    now = _integer(now)
    if now is None:
        return
    book = _book(memory)
    if book is None:
        return

    if reply.get("ok") is True:
        days = _days(book.get("rest_days"), CONFIG["links_rest_days"])
        n = (_whole(book.get("standing")) or 0) + 1
        free = _days(book.get("rest_free"), CONFIG["links_rest_free"])
        step = max(1, _days(book.get("rest_step"), CONFIG["links_rest_step"]))
        most = max(1, _days(book.get("rest_most"), CONFIG["links_rest_most"]))
        # Keep the factor as a fraction until converting to whole ticks.
        numerator = min(most * step, step + max(0, n - free))
        # (a second way dug meanwhile doesn't put the rings off again: with one found each time they would never come)
        until = _whole(book.get("round_until"))
        if until is None or not 0 < until - now <= 1400 * TICKS_PER_DAY:
            book["round_until"] = now + days * TICKS_PER_DAY * numerator // step
        book["standing"] = n
        book["nones"] = 0
        book["nos"] = 0
        book["say"] = [*_lines(book.get("say")), {"kind": BOOK, "text": _link_text(reply)}][-6:]
    elif any(reply.get(flag) is True for flag in ("searching", "timed_out", "waiting")):
        days = 1
    elif reply.get("none") is True:
        days = _days(book.get("none_days"), CONFIG["links_none_days"])
        nones = _days(book.get("nones"), 0)
        book["nones"] = nones + 1
        if nones:
            days *= 2
        rest_until = now + days * TICKS_PER_DAY
        round_until = _whole(book.get("round_until"))
        if round_until is not None and round_until > now:
            rest_days = _days(book.get("rest_days"), CONFIG["links_rest_days"])
            rest_until = min(rest_until, max(round_until, now + rest_days * TICKS_PER_DAY))
        book["rest_until"] = rest_until
        return
    elif reply.get("rejected") is True or reply.get("ok") is False:
        nos = _days(book.get("nos"), 0)
        days = 14 * 2 ** min(nos, 3)
        book["nos"] = nos + 1
    else:
        return
    book["rest_until"] = now + days * TICKS_PER_DAY


def _floor_id(value) -> bool:
    return type(value) is int or isinstance(value, str) and bool(value)


def journal(s, memory) -> list[dict]:
    book = _book(memory)
    if book is None:
        return []
    lines = _lines(book.pop("say", None))
    told = dict.fromkeys(floor for floor in _l(book.get("told"))[-20:] if _floor_id(floor))
    links = _d(_d(s).get("links"))
    for row in _l(links.get("weak")):
        row = _d(row)
        floor, meeting = row.get("floor"), row.get("meeting")
        if not _floor_id(floor):
            continue
        if meeting is True:
            told.pop(floor, None)
        elif meeting is False and floor not in told:
            elevation = _integer(row.get("elevation"))
            rooms = (_integer(row.get("beds_lost")) or 0) + (_integer(row.get("food_lost")) or 0)
            if elevation is not None and rooms > 0:
                text = f"closing the meeting hall at elevation {elevation} would cut {rooms} rooms off"
                lines.append({"kind": BOOK, "text": text})
                told[floor] = None
    book["told"] = list(told)[-20:]
    return lines
