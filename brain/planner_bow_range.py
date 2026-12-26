"""planner_bow_range (0.113 forums): a crossbow squad trains at its range alone.

The DF wiki's training guide and players say that a crossbow squad which also has a barracks to train in
drills there (the crossbow's butt, whatever else its soldiers know) and shoots little. Our forts show both
halves: every crossbow squad on record had a barracks beside its range (planner_military gives every squad
one), and B's ten went from skill 5.8 to 6.6 in 280 days while each melee squad gained 1 to 5 a season; what
they had learned was the axe (planner_squads_train.skill_of). Not proven as the one cause: the range was short
of bolts for part of that time.

  * such a squad of the AI's, on training, with a range it can walk to and bolts to practise with: the
    barracks' TRAIN use goes off (`gear_bow_barracks`); its gear stays there (the other uses are kept);
  * it is not given a barracks again while it has a range it can walk to, unless there was nothing to
    shoot for `gear_bow_dry_days` on end: then the old rule gives it one, and it drills till bolts come.
`gear_bow_range_on` False: as in 0.112 (planner_military gives the barracks back by itself)."""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, Proposal, abs_tick, is_ranged
from planner_gear_state import ai_squad_ids, gear_mem, on
from util import int_or_none as _int

__all__ = ["CONFIG", "bow_barracks", "note_bolts", "range_only"]

CONFIG = {
    "gear_bow_range_on": True,         # all of the above
    "gear_bow_bolts": 20,              # bolts free for practice (beyond the fight's reserve) before the barracks goes
    "gear_bow_dry_days": 28,           # none at all this long: a barracks again
}


def practice_bolts(q: dict) -> int | None:
    """The squad's bolts beyond those kept for the fight (None: not read)."""
    a = _d(q.get("ammo"))
    units = _int(a.get("units"))
    return None if units is None else max(0, units - (_int(a.get("reserve_units")) or 0))


def _bow_squads(s: dict) -> list:
    return [q for q in _l(_d(s.get("military")).get("squads"))
            if isinstance(q, dict) and q.get("id") is not None and is_ranged(q) and (_int(q.get("members")) or 0) > 0]


def note_bolts(s: dict, memory, cfg: dict) -> None:
    """Each cycle before planning: since when a crossbow squad has had nothing to practise with (or its bolts could not be read)."""
    if memory is None or not on(cfg, "gear_bow_range_on") or "military" in _d(s.get("_errors")):
        return
    dry, now, here = gear_mem(memory).setdefault("bow_dry", {}), abs_tick(s), set()
    for q in _bow_squads(s):
        k, n = str(q["id"]), practice_bolts(q)
        here.add(k)
        if not n:                                  # none, or not read: unread for good must not keep a barracks from them
            if not isinstance(dry.get(k), int) or dry[k] > now:
                dry[k] = now
        elif n >= int(cfg.get("gear_bow_bolts", 20)):
            dry.pop(k, None)                       # (a handful between the two changes nothing: no back and forth)
    for k in [k for k in dry if k not in here]:
        dry.pop(k)


def _dry(s: dict, memory, cfg: dict, sid) -> bool:
    t = _d(gear_mem(memory).get("bow_dry")).get(str(sid)) if memory is not None else None
    return isinstance(t, int) and abs_tick(s) - t >= int(cfg.get("gear_bow_dry_days", 28)) * TICKS_PER_DAY


def range_only(s: dict, memory, cfg: dict) -> set:
    """The crossbow squads of the AI's that need no barracks: a range they can walk to, and not long without bolts."""
    if memory is None or not on(cfg, "gear_bow_range_on"):
        return set()
    from planner_squads_train import squad_rooms
    rows = _bow_squads(s)
    mine = set(ai_squad_ids(memory, rows))
    return {q["id"] for q in rows if q["id"] in mine and squad_rooms(s, q)[1] and not _dry(s, memory, cfg, q["id"])}


def bow_barracks(s, ctx, proposals, notes) -> None:
    """(works) One squad a cycle: its barracks no longer a place to train, only for its gear."""
    cfg, memory = ctx.cfg, ctx.memory
    if not on(cfg, "gear_bow_range_on") or "military" in _d(s.get("_errors")) or s.get("civ_alert") is True:
        return
    alone = range_only(s, memory, cfg)
    for q in _bow_squads(s) if alone else []:
        n = practice_bolts(q)
        if (q["id"] not in alone or q.get("orders") or q.get("ai_orders") or q.get("sheltering")
                or "training" not in str(q.get("routine") or "").lower()
                or n is None or n < int(cfg.get("gear_bow_bolts", 20))):
            continue
        b = next((b for b in _l(_d(s.get("military")).get("barracks"))
                  if isinstance(b, dict) and b.get("id") is not None and q["id"] in _l(b.get("squads"))), None)
        if b is not None:
            proposals.append(Proposal("gear_bow", {"type": "gear_bow_barracks", "squad_id": q["id"], "zone_id": b["id"]},
                                      f"{q.get('name') or 'the crossbow squad'} drills in a barracks and shoots little: it trains "
                                      "at its archery range alone (its gear stays in the barracks)", 5))
            return
