"""(0.105.119 item32) A werebeast in beast form is a top threat at once.

Live 25 Nov 15:00-18:30 (fresh run): F's Wereskink visitor killed two
(15:09, 15:59): the alarm sounded, the three squads' kill orders were made
and dropped by the matchup filter ("183 not sent at ... Wereskink: the
squads free are too weak for them (0.4x, 1x needed); the gates and the
alarm hold them off meanwhile") while it was inside, killing; the squad went
only once it had changed back into a human. The Werellama Child (17:07) the
same (0.7x). A (16:33, 16:38, y253): seven werepanther citizens changed at
once; the berserk rule sent one squad a cycle (able[0]) while 54 soldiers
stood by. The alarm came down "no threat for 3 cycles" with one still loose.

Now (any were in beast form: a citizen changed, a visitor, a migrant):
  * the alarm sounds and stays up while one is loose (hazard_alert);
  * every free armed squad gets a kill order on it, whatever the Rules
    tab's attack policy, the matchup's odds or a lone-intruder's one squad
    (_military_rules, _hazard_rules, planner_holdfast._squad_matchup_filter);
  * a peaceful fort's "hide rather than draft" (planner_defence_floor
    .hidden_from) never counts it as the great danger hidden from;
  * the order comes off when it is dead or changes back: a citizen in
    dwarf form is never a target (the bridge reports `kill_spared`, the
    ids of an AI kill order it would refuse now: one of the fort's own,
    sane, in their own form), and the squad's order is given again without
    them or cleared (were_spare_rules). A citizen changed back goes to their
    cell (the threats rules, planner_threats / planner_killers).
"""

from __future__ import annotations

import re

from digest import _d, _l
from planner_core import Proposal, can_fight

__all__ = ["were_name", "were_threat_rows", "were_beasts", "were_ids", "were_alert", "were_spare_rules",
           "sealed_were_ids", "held_mad_ids", "live_kills", "with_live", "done_order", "yield_clears", "loose_berserk", "berserk_unseen", "guard_order", "were_fit", "were_fight_filter"]

# DF's readable name of a were in beast form: "<name>, Wereskink",
# "<name>, Werellama Child", "<name>, Werepanther Bowman"
WERE_NAME = re.compile(r",\s*Were[a-z]")


def were_name(name) -> bool:
    return isinstance(name, str) and WERE_NAME.search(name) is not None


def sealed_were_ids(s: dict) -> set:
    """(R30b) The fort's weres held by stone and a raised bridge now: the
    threats report's were rows with `sealed` (lua ai-threats-actions
    cell_sealed: a were cell locked, its bridge raised and still, its shell
    sealed, DF's walk map parting it from the corridor, the dwarf inside).
    A, 25 Nov 19:21-22:24: 105 squad orders at Zuglar in beast form, six
    squads every moon, while he stood locked in such a cell. No squad goes
    at one of these and no alarm sounds for them; one loose or escaped (not
    `sealed`) is a target as before."""
    w = _d(_d(s.get("threats")).get("were"))
    return {x["id"] for x in _l(w.get("list"))
            if isinstance(x, dict) and x.get("sealed") is True and x.get("locked") and isinstance(x.get("id"), int)}


def held_mad_ids(s: dict) -> set:
    """(0.107.1) The berserk dwarves shut away unhurt by the game's own look (section
    `insane_spared`, lua/ai-feat-safety.lua mad_look): in a walled cell or a locked room."""
    if "insane_spared" in _d(s.get("_errors")):
        return set()
    return {r["id"] for r in _l(_d(s.get("insane_spared")).get("mad"))
            if isinstance(r, dict) and r.get("held") in ("vault", "cell") and isinstance(r.get("id"), int)}


def loose_berserk(s: dict) -> list:
    """(R30b) The hazards' berserk rows but the weres sealed in their cells, and
    (0.107.1) the berserk dwarves shut away."""
    from planner_lurkers import walled_ids                   # (0.115) a vampire walled in for good: no squad reaches him, nor he anybody
    sealed = sealed_were_ids(s) | held_mad_ids(s) | walled_ids(s, sure=True)
    return [b for b in _l(_d(s.get("hazards")).get("berserk"))
            if isinstance(b, dict) and not (b.get("id") in sealed)]


def berserk_unseen(s: dict) -> int:
    """(0.115) The berserk the tantrum report counts beyond those known to be shut away: it counts these too, and one in his
    cell kept the fort from ever reading calm."""
    from planner_lurkers import walled_ids
    n = _d(s.get("tantrums")).get("berserk")
    if not isinstance(n, (int, float)) or isinstance(n, bool):
        return 0
    rows = {b.get("id") for b in _l(_d(s.get("hazards")).get("berserk")) if isinstance(b, dict) and not b.get("changed")}
    return max(0, int(n) - len(held_mad_ids(s) | rows & walled_ids(s, sure=True)))


def were_threat_rows(s: dict) -> list:
    """The threats (others_on_map: visitors, migrants, wanderers) that are a
    werebeast in beast form now: the bridge's `transformed` (their race not
    their own) or, from an older bridge, a night creature named "..., Were<x>".
    Caged or chained ones are no threat."""
    out = []
    sealed = sealed_were_ids(s)
    for t in _l(_d(s.get("others_on_map")).get("threats")):
        if not isinstance(t, dict) or t.get("id") is None or t.get("caged") or t.get("id") in sealed:
            continue
        tr = t.get("transformed")
        if tr is True or (tr is None and "NightCreature" in _l(t.get("kinds")) and were_name(t.get("name"))):
            out.append(t)
    return out


def were_beasts(s: dict) -> list:
    """Every were in beast form on the map: [{id, name, own}] (own: one of the
    fort's own, the bridge's hazards.berserk rows with `changed`)."""
    out, seen = [], set()
    for b in loose_berserk(s):
        if isinstance(b, dict) and b.get("changed") and b.get("id") is not None and b["id"] not in seen:
            seen.add(b["id"])
            out.append({"id": b["id"], "name": b.get("name"), "own": True})
    for t in were_threat_rows(s):
        if t["id"] not in seen:
            seen.add(t["id"])
            out.append({"id": t["id"], "name": t.get("name"), "own": False})
    return out


def were_ids(s: dict) -> set:
    return {w["id"] for w in were_beasts(s)}


def were_alert(s: dict) -> str:
    """Why the alarm sounds and stays up for a visiting were in beast form
    ("" if none): one that the walk groups don't say can't reach the dwarves
    (a were breaks doors; DF's groups ignore that). The fort's own changed
    ones are hazard_alert's berserk rows already."""
    rows = [t for t in were_threat_rows(s) if t.get("can_reach_dwarves") is not False]
    if not rows:
        return ""
    name = str(rows[0].get("name") or "a werebeast")
    more = f" and {len(rows) - 1} more" if len(rows) > 1 else ""
    return f"{name}{more}: a werebeast in beast form among the dwarves"


def were_spare_rules(s: dict, cfg: dict, proposals: list, notes: list) -> None:
    """A squad whose AI kill order names one the bridge would refuse now
    (`kill_spared`: one of the fort's own, sane and in their own form: a
    were changed back, a berserk dwarf calmed): the order is given again
    without them, or cleared when nobody is left. Priority 0: not held by
    the kill-order hold (planner_holdfast._kill_hold_filter)."""
    for q in _l(_d(s.get("military")).get("squads")):
        if not isinstance(q, dict) or q.get("id") is None or not q.get("ai_orders"):
            continue
        spared = {x for x in _l(q.get("kill_spared")) if isinstance(x, int)}
        # (R30b) a were sealed in their cell is no target either (A: Zuglar, locked, 105 orders)
        spared |= {x for x in _l(q.get("kill_ids")) if isinstance(x, int)} & sealed_were_ids(s)
        # (0.105.120) the dead or gone are no target either: E asked 228 times in 40 min
        # "none of those units is on the map and alive" for an order of dead weres
        dead = {x for x in _l(q.get("kill_dead")) if isinstance(x, int)}
        ids = {x for x in _l(q.get("kill_ids")) if isinstance(x, int)}
        if not spared and not (dead and ids and ids <= dead):
            continue
        rest = [x for x in _l(q.get("kill_ids")) if isinstance(x, int) and x not in spared and x not in dead]
        who = q.get("name") or f"squad {q['id']}"
        if rest:
            proposals.append(Proposal("squad_attack", {"type": "squad_orders", "squad_id": q["id"],
                                                       "kill": list(dict.fromkeys(rest))[:50]},
                                      f"{len(spared)} of {who}'s targets are the fort's own in their own form "
                                      f"now (changed back or calm){f', {len(dead)} dead' if dead else ''}: "
                                      "never a target, the order goes on for the others", 0, guard=True))
        else:
            proposals.append(Proposal("squad_recall", {"type": "squad_orders", "squad_id": q["id"], "clear": True},
                                      (f"{who}'s target(s) are dead or gone: the squad is called back"
                                       if not spared else
                                       f"{who}'s target(s) are the fort's own in their own form now (a were "
                                       "changed back, or calm) or dead: never a target, the squad is called back "
                                       "(a were goes to their cell)"), 0))
            proposals[-1].gives_way = not spared


def live_kills(s: dict, q: dict) -> list:
    """(0.107.3) The targets of a squad's AI kill order still about: on the map's list of
    threats or a were in beast form, not dead, gone or spared."""
    if not q.get("ai_orders"):
        return []
    here = {t.get("id") for t in _l(_d(s.get("others_on_map")).get("threats")) if isinstance(t, dict)} | were_ids(s)
    off = set(_l(q.get("kill_dead"))) | set(_l(q.get("kill_spared")))
    return [x for x in _l(q.get("kill_ids")) if isinstance(x, int) and x in here and x not in off]


def with_live(s: dict, q: dict, ids: list) -> list:
    """(0.107.3) These targets and the ones the squad is on now still about: sent at a lone
    intruder off a beast among the dwarves, and back at it, a cycle each."""
    return list(dict.fromkeys(list(ids) + live_kills(s, q)))[:50]


def done_order(q: dict) -> bool:
    """(0.107.3) An AI kill order whose targets are all dead or gone: the squad is free."""
    ids = {x for x in _l(q.get("kill_ids")) if isinstance(x, int)}
    return bool(q.get("ai_orders") and ids and ids <= {x for x in _l(q.get("kill_dead")) if isinstance(x, int)}
                and not q.get("guarding") and not q.get("sheltering") and not q.get("stationed"))


def yield_clears(proposals: list) -> None:
    """(0.107.3) The recall of a squad whose targets are dead gives way to the next order for
    it this cycle (which takes the old one off itself): it went first, and the squad stood a
    cycle, a game day at speed, with the next enemy among the dwarves."""
    import actuator_claims
    busy = {i for p in proposals if not _d(p.action).get("clear") for i in actuator_claims.ordered_squads(_d(p.action))}
    proposals[:] = [p for p in proposals if not (getattr(p, "gives_way", False) and _d(p.action).get("squad_id") in busy)]


# --- (0.106 weres) who fights a beast -----------------------------------------------------
# F, 5 Dec: the curse goes by the bite, and the bite to whoever fights hand to hand.
# All four squads went at one were in the open and it bit a recruit drafted ten days
# before; 4 of the 6 cursed after him were soldiers sent at the next beasts.

def _n(v) -> int | None:
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def were_fit(s: dict, q: dict) -> str:
    """"ranged" (shooters with bolts, half the squad at the least), "melee" (every
    soldier armed, in body armour, none without a weapon skill), "part" (half armed and half
    armoured) or "no". Soldier by soldier from the watcher's `squads` (werewatch, read
    while a beast is loose), else the squad's own `power`; a count unread is no "yes"."""
    from planner_moon import watch_of
    p, members = _d(q.get("power")), _n(q.get("members")) or 0
    if members <= 0:
        return "no"
    armed, armored, shooters = _n(p.get("armed")), _n(p.get("armored")), _n(p.get("ranged")) or 0
    skill = p.get("skill")
    green = 0 if isinstance(skill, (int, float)) and not isinstance(skill, bool) and skill >= 1 else members
    one = next((x for x in _l(watch_of(s).get("squads")) if isinstance(x, dict) and x.get("id") == q.get("id")), None)
    if one and (_n(one.get("n")) or 0) > 0 and None not in (_n(one.get(k)) for k in ("unarmed", "bare", "green")):
        members = _n(one["n"])
        armed, armored = members - (_n(one.get("unarmed")) or 0), members - (_n(one.get("bare")) or 0)
        green, shooters = _n(one.get("green")) or 0, _n(one.get("shooters")) or 0
    if shooters and 2 * shooters >= members:
        return "ranged"
    if armed is None or armored is None:
        return "no"
    if armed >= members and armored >= members and green == 0:
        return "melee"
    return "part" if 2 * armed >= members and 2 * armored >= members else "no"


def guard_order(s: dict, squads: list) -> list:
    """The squads that may stand at a cell's door: crossbows first, then the fit for hand to hand, the best covered first."""
    rank = {"ranged": 0, "melee": 1}
    fit = [(rank[k], -float(_d(q.get("power")).get("coverage") or 0), i, q)
           for i, q in enumerate(squads) for k in [were_fit(s, q)] if k in rank]
    return [q for *_x, q in sorted(fit, key=lambda x: x[:3])]


def together(s: dict, ids: set, mine: list, proposals: list, notes: list, spared: bool = False) -> None:
    """(0.109) No more beasts at a time than two armed soldiers each: the others wait. The bench, 23 Dec
    22:44: three recruits sent at three beasts in three rooms, each alone; two died, 6.39 and 7.19 days on.
    First the one already fought, then the one with most civilians by it."""
    from planner_moon import loose_rows
    squads = {q.get("id"): q for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict)}
    out = [p for p in mine if any(p is x for x in proposals) and ids & set(_l(_d(p.action).get("kill")))]
    if not out:
        return

    from planner_moon import watch_of
    look = {x.get("id"): x for x in _l(watch_of(s).get("squads")) if isinstance(x, dict)}

    def armed(q) -> int:
        w = _d(_d(q).get("power"))
        n = w.get("in_hand") if isinstance(w.get("in_hand"), int) else w.get("armed")
        n = n if isinstance(n, int) else 0
        one = _d(look.get(_d(q).get("id")))
        if spared and _n(one.get("n")):      # (r2) those the order leaves inside fight nobody; all go when under two would
            fit = _n(one.get("fit"))         # (r3) counted man by man; an older bridge: at most so many
            fit = fit if fit is not None else _n(one["n"]) - max(_n(one.get(k)) or 0 for k in ("unarmed", "bare", "green"))
            n = min(n, fit) if fit >= 2 else n
        return n
    on = {q["id"]: q for q in squads.values() if q.get("ai_orders") and ids & set(_l(q.get("kill_ids")))}
    going = set(on) | {p.action.get("squad_id") for p in out}
    n = max(1, sum(armed(squads.get(i)) for i in going) // 2)
    if n >= len(ids):
        return
    fought = {i for q in on.values() for i in _l(q.get("kill_ids"))}
    near = {x.get("id"): x.get("near") if isinstance(x.get("near"), int) else 0 for x in loose_rows(s)}
    first = sorted(ids, key=lambda i: (i not in fought, -near.get(i, 0), i))[:n]
    for p in out:
        kill = [x for x in p.action["kill"] if x not in ids or x in first]
        q = _d(squads.get(p.action.get("squad_id")))
        if not kill and q.get("ai_orders") and (_l(q.get("kill_spared")) or sealed_were_ids(s) & set(_l(q.get("kill_ids")))):
            # (r3) the order it holds names one of the fort's own back in dwarf form: off it all the same
            proposals[next(i for i, x in enumerate(proposals) if x is p)] = Proposal(
                "squad_recall", {"type": "squad_orders", "squad_id": p.action.get("squad_id"), "clear": True}, p.reason, 0)
        elif set(kill) == set(_l(q.get("kill_ids"))) or not kill:
            proposals.remove(p)
        else:
            p.action = dict(p.action, kill=kill)
    notes.append(f"{len(ids)} werebeasts and too few armed soldiers for all: together at {n}, the others after")


def spare_raw(s: dict, cfg: dict, mine: list, proposals: list, memory) -> None:
    """(0.110, 1.12) The recruits of a squad sent at a were stay inside: `green` in stay_at (the game's side judges
    man by man: no weapon in hand, no weapon skill, no body armour; all go when under two others would).
    F, summer of 253: two cooks drafted that week, armed and unskilled, went with their squad and died."""
    if cfg.get("weres_spared_on", True) is False:
        return
    at = None
    for p in mine:
        if not any(p is x for x in proposals) or _d(p.action).get("clear"):
            continue
        have = _d(p.action.get("stay_at"))
        if not have and at is None:
            from planner_muster import _spot
            try:
                at = _d(_spot(s, memory, cfg, proposals))
            except Exception:  # noqa: BLE001  (no shelter read: they go as before)
                at = {}
        if have or at:
            p.action = dict(p.action, stay_at=dict(have or at, green=True))


def were_fight_filter(s: dict, cfg: dict, proposals: list, notes: list, memory=None) -> None:
    """The kill orders of this cycle that name a were in beast form, squad by squad.
    Out in the open (every one of them read as outside, none of the fort's own
    civilians within 10 tiles of it): the crossbows, else the
    squads fit for hand to hand, else nobody: the gates and the alarm hold it off, and a wild
    were changes back within two days. Indoors, or its place unread: at once, the
    fit ones; none fit: the half-armoured; none: whoever was to go, a beast among
    the dwarves is never left alone. Another target in the same order keeps it."""
    from planner_moon import loose_rows
    ids = were_ids(s)
    if not ids:
        return
    where = {x.get("id"): x.get("outside") is True and x.get("near") == 0 for x in loose_rows(s)}
    outdoors = all(where.get(i) is True for i in ids)
    squads = {q.get("id"): q for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict)}
    mine = [p for p in proposals if _d(p.action).get("type") == "squad_orders" and set(_l(p.action.get("kill"))) & ids]
    kinds = {id(p): were_fit(s, _d(squads.get(p.action.get("squad_id")))) for p in mine}
    # (squads already on it count: with crossbows there, no hand to hand squad joins them outdoors)
    there = {were_fit(s, q) for q in squads.values() if q.get("ai_orders") and set(_l(q.get("kill_ids"))) & ids}
    have = set(kinds.values()) | there
    if outdoors:
        go = {"ranged"} if "ranged" in have else {"melee"}
    elif have & {"ranged", "melee"}:
        go = {"ranged", "melee"}
    elif "part" in have:
        go = {"part"}
    else:
        go = {"no"}                          # whoever was to go; its recruits stay all the same (spare_raw)
    back = []
    for p in mine:
        if kinds[id(p)] in go:
            continue
        rest = [x for x in _l(p.action.get("kill")) if x not in ids]
        back.append(str(_d(squads.get(p.action.get("squad_id"))).get("name") or f"squad {p.action.get('squad_id')}"))
        if rest:
            p.action = dict(p.action, kill=rest)
        elif _l(_d(squads.get(p.action.get("squad_id"))).get("kill_spared")):
            # the order it holds names one of the fort's own back in dwarf form: off it all the same
            proposals[proposals.index(p)] = Proposal("squad_recall", {"type": "squad_orders", "squad_id": p.action.get("squad_id"),
                                                                      "clear": True}, p.reason, 0)
        else:
            proposals.remove(p)
    if cfg.get("weres_together_on", True) is not False:
        together(s, ids, mine, proposals, notes, cfg.get("weres_spared_on", True) is not False)
    spare_raw(s, cfg, [p for p in mine if ids & set(_l(_d(p.action).get("kill")))], proposals, memory)
    if back:
        left = len(mine) - len(back)
        notes.append(f"a werebeast {'outdoors' if outdoors else 'indoors'}: {', '.join(back[:4])} kept from it (its bite "
                     "passes the curse on, and they are not all armed, armoured and trained)"
                     + ("" if left or there else "; no squad fit for it: the gates and the alarm hold it off"))
