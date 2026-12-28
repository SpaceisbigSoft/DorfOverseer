"""planner_carry (0.109.2): what DF promised a hospital, tavern, temple or display, carried there.

DF counts a thing as a location's own from the moment its carrying job is made
(lua/ai-carry.lua: fort A's hospital read 750 of 750 plaster for eleven seasons
with none of the 5 bags in it), and gives those jobs out after all other hauling.
So a few at a time are asked for first; `carry` in the report says what waits,
and whether the marked ones really move."""

from __future__ import annotations

from digest import _d
from planner_core import Proposal

__all__ = ["carry_rule", "promised", "HOSPITAL_GOODS"]

HOSPITAL_GOODS = ("powder", "thread", "cloth", "splints", "crutches", "soap", "buckets")
PLACES = 3                  # ai-carry's CARRY_MAX
SHOP_PLACES = 6             # ... and SHOP_MAX
MEAL_PLACES = 2             # ... and MEALS_MAX
SHOP_FROM = 5               # so many haul jobs for things in the workshops before they are asked for


def _n(v) -> int:
    return int(v) if type(v) in (int, float) else 0


def promised(s: dict, keys=HOSPITAL_GOODS) -> dict | None:
    """{what: how many still wait to be carried}; None when the report doesn't say."""
    c = s.get("carry")
    if not isinstance(c, dict) or "waiting" not in c:
        return None
    by = _d(c.get("by"))
    return {k: _n(by.get(k)) for k in keys if _n(by.get(k)) > 0}


def _stuck(cfg: dict, c: dict) -> bool:
    return _n(c.get("came")) == 0 and _n(c.get("gone")) >= _n(cfg.get("carry_first_trial", 9)) > 0


def _full(s: dict) -> bool:
    """(0.119) No "do now" place for ordinary work: the War-hold, 28 Dec, 214 of 348 asks for the workshops' goods got none."""
    d = _d(s.get("do_now"))
    return type(d.get("on")) is int and type(d.get("cap_rest")) is int and d["on"] >= d["cap_rest"]


def _shops(cfg: dict, c: dict, goods: dict, proposals: list, notes: list, full: bool = False) -> bool:
    """(0.111) Goods lie in the workshops with tiles free (B, 25 Dec: 296): their haul jobs before other work too, behind
    what was promised. True: asked, for both. Every day anew: DF drops these jobs after 1,000 ticks and makes others."""
    b = _d(c.get("shop"))
    stuck = _stuck(cfg, c)                      # (the promised things don't move: the workshops' alone, or they'd fill all places)
    held = _n(b.get("held"))
    if (full or not cfg.get("carry_shops_on", True) or _n(b.get("waiting")) < SHOP_FROM or held >= SHOP_PLACES - PLACES
            or not stuck and held + _n(c.get("held")) >= SHOP_PLACES):
        return False
    if not _n(b.get("came")) and _n(b.get("gone")) >= 4 * SHOP_PLACES:
        notes.append(f"{_n(b.get('waiting'))} haul jobs wait for things in the workshops; asking for them first moved none of "
                     f"{_n(b.get('gone'))}: left to the haulers")
        return False
    also = 0 if stuck else sum(goods.values()) + _n(c.get("show"))
    proposals.append(Proposal("carry_first", {"type": "carry_first", "shops": True, **({"goods": False} if stuck else {})},
                              f"{_n(b.get('waiting'))} haul jobs wait for things that lie in the workshops"
                              + (f" and {also} for the hospital, taverns and displays" if also else "")
                              + ": a few of them before other work", 6))
    return not stuck                            # (then carry_rule says so of the promised)


def carry_rule(s, ctx, proposals, notes) -> None:
    cfg, c = ctx.cfg, _d(s.get("carry"))
    if not cfg.get("carry_first_on", True) or cfg.get("orders_donow_on") is False or s.get("civ_alert") is not False:
        return
    meals = _d(_d(c.get("shop")).get("meals"))
    others, said = [], []
    _others(cfg, c, others, said, _full(s))
    if cfg.get("carry_shops_on", True) and _n(meals.get("held")) < min(MEAL_PLACES, _n(meals.get("waiting"))) \
            and not (meals.get("last") is True and others):
        # (0.116) before cups and instruments: DF hauls a meal like any other thing, and it rots in the kitchen after 16 days.
        # (0.116e) turn about with the others while those wait: DF makes an untaken haul job anew every day, unmarked, and the
        # meals nobody came for were asked for each time, a hospital's plaster never.
        # Two at a time: with a third waiting, the same two were asked for at every look and nothing else ever was
        proposals.append(Proposal("carry_first", {"type": "carry_first", "meals": True},
                                  f"{_n(meals.get('waiting'))} stack(s) of cooked meals have lain in the kitchen for two days "
                                  "and nobody carries them to a stockpile (they rot there): before other work", 4))
        return
    proposals += others
    notes += said


def _others(cfg: dict, c: dict, proposals: list, notes: list, full: bool = False) -> None:
    """What was promised to a hospital, tavern, temple or display, and the workshops' goods."""
    goods = promised({"carry": c}, HOSPITAL_GOODS + ("goblets", "instruments")) or {}
    if _shops(cfg, c, goods, proposals, notes, full):
        return
    n, show, held = sum(goods.values()), _n(c.get("show")), _n(c.get("held"))
    if n + show <= 0:
        return
    gone = _n(c.get("gone"))
    if _stuck(cfg, c):
        notes.append(f"{n + show} things wait to be carried to the hospital, taverns and displays; asking for them first "
                     f"moved none of {gone}: left to the haulers")
        return
    away = _n(c.get("away"))                    # (those out of reach at the last call hold no place open)
    if _n(c.get("fresh_show")) <= 0 and (held or away) and held >= min(PLACES, max(0, n + show - away)):
        return                                  # those asked for keep their places for a week
    med = [f"{v} {k}" for k, v in goods.items() if k in HOSPITAL_GOODS]
    parts = ([f"the hospital's {', '.join(med)}"] if med else []) + ([f"{show} artifact(s) for display"] if show else []) \
        + ([f"{n - sum(v for k, v in goods.items() if k in HOSPITAL_GOODS)} cups and instruments"]
           if any(k not in HOSPITAL_GOODS for k in goods) else [])
    proposals.append(Proposal("carry_first", {"type": "carry_first"},
                              f"{'; '.join(parts)} wait to be carried where they belong: a few of them before other work", 6))
