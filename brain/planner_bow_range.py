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
`gear_bow_range_on` False: as in 0.112 (planner_military gives the barracks back by itself).

(0.118y) The quiver. A man who carries the fight's 25 bolts alone fetches none to practise with and never goes to the target. B, 27 Dec:
eight of ten had a practice stack on the first day; the first gear_bolts_sort laid all metal on the reserve, their stacks too, and in
the season reports of that copy's runs 0 to 3 had one from then on (two reports apart, both with half the reserve bare: 5 and 10). Run 173250: 83 days on Constant training, 270 bolts on the range's list,
no point learned, and the skill rusted from 4.6 to 4.2. The scene `archers` (171605): 1.5 points a man a day with 1 man so provided, 3.4
with 2, 20.4 with 9 after the stacks they carried counted as the range's; its second go, begun so, kept 7.5 of them so provided, 48 bolts a man.
So the sort leaves a man the practice stack he carries (`keep`), and one squad on training with bolts for the range and
`gear_bow_quiver_share` of its men or fewer so provided has one stack of each other man's lent to it (`lend`), once in
`gear_bow_quiver_days`: a bar of metal a man at the most. The range's entry is for a fight too: nobody is unarmed by it.
`gear_bow_quiver_on` False: the sort as in 0.114."""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, Proposal, abs_tick, is_ranged
from planner_bow_dose import THIN
from planner_gear_state import ai_squad_ids, gear_mem, on
from util import int_or_none as _int

__all__ = ["CONFIG", "book_lent", "bow_barracks", "fight_ammo", "lends", "note_bolts", "range_only"]

CONFIG = {
    "gear_bow_range_on": True,         # all of the above
    "gear_bow_bolts": 20,              # bolts free for practice (beyond the fight's reserve) before the barracks goes
    "gear_bow_dry_days": 28,           # none at all this long: a barracks again
    "gear_bow_quiver_on": True,        # (0.118y) a practice stack in every quiver
    "gear_bow_quiver_share": 0.6,      # with so many of the men provided, or fewer, stacks are lent
    "gear_bow_quiver_days": 28,        # ...once in so many days
}


def practice_bolts(q: dict) -> int | None:
    """The squad's bolts beyond those kept for the fight (None: not read)."""
    a = _d(q.get("ammo"))
    units = _int(a.get("units"))
    return None if units is None else max(0, units - (_int(a.get("reserve_units")) or 0))


def fight_ammo(q: dict, cfg: dict) -> dict:
    """(0.118y) The squad's bolts with the metal lent to the range in the men's quivers counted as the fight's (switched off, or a
    bridge that doesn't say `lent`: as reported)."""
    a = _d(q.get("ammo"))
    lent = _int(a.get("lent"))
    if not on(cfg, "gear_bow_quiver_on") or not lent or not a.get("reserve"):
        return a
    return dict(a, reserve=a["reserve"] + lent, reserve_units=a["reserve_units"] + lent, reserve_metal=a["reserve_metal"] + lent,
                train_metal=a["train_metal"] - lent)


def lends(s: dict, memory, cfg: dict, q: dict) -> bool:
    """Is a stack out of each quiver to be the range's? `q` with fight_ammo's counts."""
    a, men, has = _d(q.get("ammo")), _int(q.get("members")) or 0, _int(_d(q.get("range")).get("stocked"))
    if (memory is None or not on(cfg, "gear_bow_quiver_on") or _int(a.get("lent")) is None or has is None or men <= 0
            or "training" not in str(q.get("routine") or "").lower()
            or has > men * float(cfg.get("gear_bow_quiver_share", 0.6))
            or a["units"] - a["reserve_units"] - a["train_metal"] < THIN * men):      # (nothing to fetch when the lent stack is shot)
        return False
    # (0.118z) nor with invaders on the map: held off by shut gates with the alarm down, the squads train on, and what is
    # shot at the range (25 metal bolts a man) is wanted at the wall
    if any(isinstance(t, dict) and t.get("invader") and not str(t.get("layer") or "").startswith("Cavern")
           for t in _l(_d(s.get("others_on_map")).get("threats"))):
        return False
    t = _d(gear_mem(memory).get("bow_lent")).get(str(q["id"]))
    return not isinstance(t, int) or not 0 <= abs_tick(s) - t < int(cfg.get("gear_bow_quiver_days", 28)) * TICKS_PER_DAY


def book_lent(action: dict, reply: dict, memory, now) -> None:
    """(the feature's record hook)"""
    a = _d(action)
    if (a.get("type") == "gear_bolts_sort" and a.get("lend") and not a.get("dry_run") and _d(reply).get("ok") is True
            and isinstance(now, int) and memory is not None):
        gm = gear_mem(memory)
        gm["bow_lent"] = dict(_d(gm.get("bow_lent")), **{str(a.get("squad_id")): now})      # (a save turns an empty {} into [])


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
