"""planner_military_few (0.107 x3): what one or two armed soldiers are for.

`min_squad_to_fight` (3) kept a small fort's guard out of everything but a lone
intruder with nobody else about: four goblins behind the shut gate and the fifth
inside among the dwarves (B on the bench, 23 Dec, run 2940: "1 enemies can reach
the dwarves and no squad has 3+ armed soldiers to send"), and two armed soldiers
went on training.

- Enemies INSIDE (never a great danger, a flier, a fire breather, a destroyer):
  the few go when the odds are even (planner_matchup's numbers, only weapons in
  hand counted), or at `gear_few_rescue` while one stands on a dwarf: he dies if
  nobody comes.
- Otherwise they stand at the choke between the danger and the civilians' shelter
  (planner_shelter's post), or in the shelter while the alarm is up: whoever comes
  through meets them one at a time. They never go out.
- The insane are no target here: only rows of others_on_map come in."""

from __future__ import annotations

from digest import _d, _l
from planner_core import Proposal, player_rules
from planner_gear_state import on

__all__ = ["CONFIG", "few_rule", "in_hand"]

CONFIG = {
    "gear_few_on": True,        # one or two armed soldiers fight inside at fair odds, else hold the choke
    "gear_few_odds": 1.0,       # their strength against the enemies inside
    "gear_few_rescue": 0.5,     # ...while one of these stands on a dwarf
    "gear_few_near": 5,         # tiles to the nearest dwarf
}


def in_hand(q: dict) -> int:
    """Soldiers who can fight now (a weapon in hand; an older bridge: given)."""
    from planner_muster import ready_n
    return ready_n(q)


def _near(t: dict, tiles) -> bool:
    d = t.get("distance_to_nearest_dwarf")
    return bool(t.get("attacking")) or (isinstance(d, (int, float)) and not isinstance(d, bool) and d <= tiles)


def _plain(t) -> bool:
    return isinstance(t, dict) and not any(t.get(k) for k in ("great_danger", "flier", "fire_breather", "destroyer"))


def two_at_the_beast(s: dict, memory, cfg: dict, q: dict, ids: list, names: str, proposals: list) -> bool:
    """One of the fort's own changed into a beast, among the civilians: every one it
    bites is the next (13 dead in F). Two armed soldiers are sent, not the bare-handed
    ones beside them, who would only be bitten. (Never the insane: `ids` are weres.)"""
    if not on(cfg, "gear_few_on") or in_hand(q) < 2:
        return False
    from planner_muster import _spot
    at = _spot(s, memory, cfg, proposals)
    if not at:
        return False
    proposals.append(Proposal("squad_attack", {"type": "squad_orders", "squad_id": q["id"], "kill": ids, "stay_at": at},
                              f"{names}: the {in_hand(q)} armed of {q.get('name') or 'the squad'} go, the others stay "
                              "at the post without a weapon", 0, guard=True))
    return True


def few_rule(s: dict, cfg: dict, squads: list, targets: list, threats: dict, inside: set,
             proposals: list, notes: list) -> bool:
    """No squad has `min_squad_to_fight` armed and `targets` can reach the
    dwarves: what the few do. True: said here (no other note needed)."""
    if not on(cfg, "gear_few_on"):
        return False
    from planner_military_threats import _players
    few = [q for q in squads if q.get("id") is not None and in_hand(q) > 0 and not _players(q)
           and not q.get("guarding") and not int(q.get("parched") or 0)]
    if not few:
        return False
    n = sum(in_hand(q) for q in few)
    ins = [i for i in targets if i in inside and _plain(threats.get(i))]
    # a great one or a flier among those inside: no fight of two men
    if ins and not any(i in inside and i not in ins for i in targets):
        from planner_matchup import matchup
        from planner_muster import held_view
        rows = [threats[i] for i in ins]
        names = ", ".join(sorted({str(t.get("name") or "?") for t in rows}))[:60]
        ratio = matchup(rows, [held_view(q) for q in few], inside=True)[0]
        near = any(_near(t, cfg.get("gear_few_near", 5)) for t in rows)
        if ratio >= float(cfg.get("gear_few_rescue" if near else "gear_few_odds", 1.0)):
            for q in few:
                if q.get("ai_orders") and set(ins) <= set(_l(q.get("kill_ids"))):
                    continue
                proposals.append(Proposal(
                    "squad_attack", {"type": "squad_orders", "squad_id": q["id"], "kill": ins[:10]},
                    f"{names} inside the fort{' and close to a dwarf' if near else ''}: the {n} armed soldier(s) there "
                    f"are go ({ratio:.1f} to 1), nobody waits for a full squad", 0))
            return True
    from planner_shelter import plan_ready, squad_station_spot
    spot = squad_station_spot(s, cfg, proposals) if plan_ready(s) else None
    at = {k: spot[k] for k in ("x", "y", "z")} if spot else None
    if at:
        go = [q["id"] for q in few if _d(q.get("stationed")) != at]
    elif (s.get("civ_alert") is True and s.get("civ_alert_ready") is True
          and player_rules(s).get("squads_shelter", True) and not plan_ready(s)):
        go = [q["id"] for q in few if not q.get("sheltering")]
    else:
        return False
    where = f"the choke at x{at['x']} y{at['y']} z{at['z']}" if at else "the shelter's way in"
    if go:
        proposals.append(Proposal("shelter_squads", dict({"type": "shelter_squads", "squads": go},
                                                         **({"station": at} if at else {})),
                                  f"{len(targets)} enemies can reach the dwarves, {n} soldier(s) armed: too few to go "
                                  f"out, they hold {where} before the civilians", 0))
    notes.append(f"{len(targets)} enemies can reach the dwarves and only {n} soldier(s) hold a weapon: they hold {where} "
                 "(nobody goes out), the squads are filled and armed meanwhile")
    return True
