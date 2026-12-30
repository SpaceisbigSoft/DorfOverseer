"""Plan occasional widening of halls and garden courts in a grown fort."""
from __future__ import annotations

from digest import _d, _l
from planner_core_base import TICKS_PER_DAY, abs_tick
from planner_stairs_wide import quiet

BOOK = "halls_forms"
YEAR = 336
CONFIG = {
    "halls_forms_on": True,
    # These numbers are guesses.
    "halls_forms_pop": 50,
    "halls_forms_trade_pop": 30,
    "halls_forms_rest_days": 28,
}


def _book(memory) -> dict:
    book = memory.ext.get(BOOK)
    if not isinstance(book, dict):
        book = memory.ext[BOOK] = {}
    return book


def _say(book: dict, text: str) -> None:
    book["say"] = [*_l(book.get("say")), {"kind": "halls", "text": text}][-6:]


# (r6 c2) kept local: unlike util's helpers (a float that is whole counts)
def _whole(value) -> int | None:
    if type(value) is int:
        return value
    if type(value) is float and value.is_integer():
        return int(value)
    return None


def _tick(s) -> int | None:
    try:
        return _whole(abs_tick(_d(s)))
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
        return None


def _pop_limit(cfg: dict, key: str) -> int | float:
    value = cfg.get(key)
    if type(value) in (int, float) and 0 <= value < float("inf"):
        return value
    return CONFIG[key]


def _rest_days(value) -> int:
    days = _whole(value)
    if days is not None and 1 <= days <= YEAR:
        return days
    return CONFIG["halls_forms_rest_days"]


def on(cfg) -> bool:
    return _d(cfg).get("halls_forms_on", True) is not False


def hint_keys(cfg) -> dict:
    return {"forms": True} if on(cfg) else {}


def gaps_hint(s, traits, cfg) -> dict:
    if _d(cfg).get("floor_gaps_on", True) is False:
        return {}
    from design_rules import PRESET_SLIDERS, nearest_preset

    preset = _d(_d(s).get("settings")).get("preset")
    fort = preset if isinstance(preset, str) and preset in PRESET_SLIDERS else nearest_preset(traits)
    fortification = _d(traits).get("fortification", 0)
    if fort == "Hermit hold" or (fort == "War-hold" and not (type(fortification) in (int, float) and fortification < 40)):
        return {}
    return {"gaps": True}


def grown(s, traits, cfg) -> tuple[bool, str]:
    cfg = _d(cfg)
    pop = _whole(_d(_d(s).get("dwarves")).get("total")) or 0
    if pop >= _pop_limit(cfg, "halls_forms_pop"):
        return True, f"{pop} dwarves walk these halls"
    trade = _d(traits).get("trade")
    if type(trade) in (int, float) and trade >= 50 and pop >= _pop_limit(cfg, "halls_forms_trade_pop"):
        return True, f"trade has grown, with {pop} dwarves"
    return False, ""


def rule(s, ctx, proposals: list, notes: list) -> None:
    from planner_core import Proposal

    memory, cfg = ctx.memory, _d(ctx.cfg)
    if memory is None or not on(cfg):
        return
    s = _d(s)
    forms = _d(s.get("halls_forms"))
    if (_whole(forms.get("due")) or 0) <= 0 or forms.get("under_way"):
        return

    now = _tick(s)
    if now is None:
        return
    until = _whole(_book(memory).get("until"))
    if until is not None and 0 < until - now <= YEAR * TICKS_PER_DAY:
        return
    ready, why = grown(s, getattr(ctx, "traits", None), cfg)
    if not ready:
        return
    try:
        if not quiet(s, memory, cfg, proposals)[0]:
            return
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
        return

    for project in _l(_d(s.get("projects")).get("open")):
        project = _d(project)
        if project.get("phase") == "dig" and project.get("kind") in ("bedrooms", "dining", "hospital"):
            return

    import planner_dig_budget
    if planner_dig_budget.full(s, memory, cfg, 24):
        return

    reason = f"the bare shoulders of a hall can be dug ({why})"
    if forms.get("what") == "court":
        reason = f"a garden court can grow ({why})"
    proposals.append(Proposal("halls_forms_widen", {"type": "widen_hall"}, reason, 5))


def record(action, reply, memory, now: int) -> None:
    action, reply = _d(action), _d(reply)
    gave = _d(_d(reply.get("floor")).get("gave"))
    if memory is not None and action.get("type") == "start_project" and reply.get("ok") is True and gave and not reply.get("dry_run"):
        words = "; ".join(str(gave[k])[:80] for k in ("size", "form") if gave.get(k))
        _say(_book(memory), f"the ground gave no more on elevation {_d(reply.get('floor')).get('elevation')}: {words}")
        return
    if memory is None or action.get("type") != "widen_hall" or action.get("dry_run") or reply.get("dry_run"):
        return
    now = _whole(now)
    if now is None:
        return

    if reply.get("ok") is True:
        book = _book(memory)
        book["until"] = now + _rest_days(book.get("rest_days")) * TICKS_PER_DAY
        book["nos"] = 0
        place = "a garden court" if reply.get("what") == "court" else "a hall"
        elevation = _whole(reply.get("elevation"))
        if elevation is None:
            elevation = _whole(reply.get("z"))
        where = f" on elevation {elevation}" if elevation is not None else ""
        tiles = _whole(reply.get("tiles")) or 0
        text = f"{place} is widened{where}: {tiles} tiles"
        left = _whole(reply.get("left"))
        if left is not None and left > 0:
            text += f", {left} left as rock"
        _say(book, text)
    elif reply.get("waiting") or reply.get("searching") or reply.get("timed_out"):
        _book(memory)["until"] = now + TICKS_PER_DAY
    else:
        book = _book(memory)
        nos = max(0, _whole(book.get("nos")) or 0)
        book["until"] = now + 14 * 2 ** min(nos, 3) * TICKS_PER_DAY
        book["nos"] = nos + 1


def note(s, memory, cfg) -> None:
    if memory is None:
        return
    book = _book(memory)
    book["rest_days"] = _rest_days(_d(cfg).get("halls_forms_rest_days"))
    now, until = _tick(s), _whole(book.get("until"))
    if now is not None and until is not None and until - now > YEAR * TICKS_PER_DAY:
        book.pop("until")


def journal(s, memory) -> list[dict]:
    if memory is None:
        return []
    return [
        line for line in _l(_book(memory).pop("say", None))
        if _d(line).get("kind") == "halls" and isinstance(line.get("text"), str)
    ]
