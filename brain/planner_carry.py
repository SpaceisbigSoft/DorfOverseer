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


def _n(v) -> int:
    return int(v) if type(v) in (int, float) else 0


def promised(s: dict, keys=HOSPITAL_GOODS) -> dict | None:
    """{what: how many still wait to be carried}; None when the report doesn't say."""
    c = s.get("carry")
    if not isinstance(c, dict) or "waiting" not in c:
        return None
    by = _d(c.get("by"))
    return {k: _n(by.get(k)) for k in keys if _n(by.get(k)) > 0}


def carry_rule(s, ctx, proposals, notes) -> None:
    cfg, c = ctx.cfg, _d(s.get("carry"))
    if not cfg.get("carry_first_on", True) or cfg.get("orders_donow_on") is False or s.get("civ_alert") is not False:
        return
    goods = promised(s, HOSPITAL_GOODS + ("goblets", "instruments")) or {}
    n, show, held = sum(goods.values()), _n(c.get("show")), _n(c.get("held"))
    if n + show <= 0:
        return
    tried, came, gone = _n(c.get("tried")), _n(c.get("came")), _n(c.get("gone"))
    if came == 0 and gone >= _n(cfg.get("carry_first_trial", 9)) > 0:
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
