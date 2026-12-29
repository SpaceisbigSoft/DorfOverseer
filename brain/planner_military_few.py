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

__all__ = ["CONFIG", "few_rule", "guards_in", "guards_at_beast", "in_hand", "is_bare", "bare_rule", "bare_last"]

CONFIG = {
    "gear_few_on": True,        # one or two armed soldiers fight inside at fair odds, else hold the choke
    "gear_few_odds": 1.0,       # their strength against the enemies inside
    "gear_few_rescue": 0.5,     # ...while one of these stands on a dwarf
    "gear_bare_in_on": True,    # (0.109) a squad with no weapon in hand shelters with the civilians
    "gear_fight_in_hand_on": True,  # (0.109) sent or posted by weapons on them, not given (planner_core.can_fight, can_post)
    "gear_few_near": 5,         # tiles to the nearest dwarf
    "gear_guards_few": 5,       # (0.109) ...a guard of this many armed or fewer only at the few's odds (0: at any)
    "gear_breach_odds": 2.0,    # (0.118d) more than `lone_intruder_max` inside: guards leave the gate up to these odds; one squad stays if the others match them
    "gear_guards_in_on": True,  # (0.107.3) the gate guards turn round for an enemy inside
}


HANDS = "nobody comes near the gate it keeps"      # (0.119) more_hands' words: planner_holdfast's odds don't send them back
HANDS_CLEAR = 30


def breach_odds(cfg: dict, n: int) -> float:
    """(0.118d) The odds wanted against `n` enemies inside the fort (0: one or two of them, the rules as they were)."""
    return float(cfg.get("gear_breach_odds", CONFIG["gear_breach_odds"])) if n > int(cfg.get("lone_intruder_max", 2)) else 0.0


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


def guards_in(s: dict, cfg: dict, squads: list, ins: list, threats: dict, recalled: set, proposals: list) -> None:
    """(0.107.3) Enemies INSIDE while a siege stands outside: every squad able to fight
    is on the gate guard's order (a burrow by the gate), and the kill orders skip a
    guard: 52 soldiers stood at the shut gate while two goblins killed behind them
    (A's fort of autumn 253, played on). The strongest guards go, as few as match the
    ones inside beside the squads already on them; the others keep the gate, and
    theirs is taken up again when the inside is clear (_gate_guard_rule)."""
    from planner_matchup import matchup
    from planner_military_threats import _players
    if not on(cfg, "gear_guards_in_on") or not ins:
        return
    sent = {p.action.get("squad_id") for p in proposals if p.action.get("type") == "squad_orders"
            and set(ins) & set(_l(p.action.get("kill")))}
    there = [q for q in squads if q.get("id") in sent or (
        q.get("ai_orders") and not q.get("guarding") and set(ins) & set(_l(q.get("kill_ids"))))]
    rows = [threats[i] for i in ins]
    names = ", ".join(sorted({str(t.get("name") or "?") for t in rows}))[:60]
    guards = sorted((q for q in squads if q.get("guarding") and q.get("id") not in recalled | sent
                     and not _players(q) and not int(q.get("parched") or 0) and in_hand(q) > 0),
                    key=lambda q: (-in_hand(q), -int(q.get("members") or 0), q["id"]))
    # (0.109) a handful leaves it at the few's own odds only (few_rule): the bench's three recruits,
    # 23 Dec, were sent from the gate at one goblin of five, about 0.7 to 1; two died
    if guards and sum(in_hand(q) for q in guards) <= int(cfg.get("gear_guards_few", CONFIG["gear_guards_few"])):
        from planner_muster import held_view
        near = any(_near(t, cfg.get("gear_few_near", 5)) for t in rows) or any(
            q.get("ai_orders") and set(ins) & set(_l(q.get("kill_ids"))) for q in there)      # (on them already)
        if matchup(rows, [held_view(q) for q in there + guards], inside=True)[0] \
                < float(cfg.get("gear_few_rescue" if near else "gear_few_odds", 1.0)):
            return
    # (0.118d) a breach is no even fight to be risked: 27 Dec, army 8, 25 got in by one gate, three squads went at 1.0 to
    # 1.1x and three stood 1,700 to 2,400 ticks at another; six dead at the way in meanwhile
    many = breach_odds(cfg, len(rows))
    for n, q in enumerate(guards):
        at = matchup(rows, there, inside=True)[0] if there else 0.0
        if at >= max(float(cfg.get("gear_few_odds", 1.0)), many) or (
                many and there and at >= float(cfg.get("gear_few_odds", 1.0)) and n == len(guards) - 1):
            break
        there.append(q)
        proposals.append(Proposal("squad_attack", {"type": "squad_orders", "squad_id": q["id"], "kill": ins[:50]},
                                  f"{len(ins)} enemies inside the fort ({names}) behind the gate guard: "
                                  f"{q.get('name') or 'the squad'} leaves the gate for them", 0))
    for q in more_hands(s, cfg, guards, there, rows, threats):
        proposals.append(Proposal("squad_attack", {"type": "squad_orders", "squad_id": q["id"], "kill": ins[:50]},
                                  f"{len(ins)} enemies inside the fort ({names}): {q.get('name') or 'the squad'} goes too, {HANDS}", 0))


def more_hands(s: dict, cfg: dict, guards: list, there: list, rows: list, threats: dict) -> list:
    """(0.119) An army's men are inside and more stand outside: the guards of a gate nobody comes near go as well, whatever
    the odds of those already sent, one squad stays. One or two inside: the nearest guard, till two squads are on them.
    28 Dec 16:30, army 4: one squad at 25 to 1 ran after them, three stood 2,100 ticks at another, shut gate; nine civilians
    died. A squad whose place isn't told, or with an enemy within HANDS_CLEAR tiles, stays."""
    from planner_army_round import _flat
    from planner_matchup import _pos
    ins = {t.get("id") for t in rows}
    def cavern(t):
        return str(t.get("layer") or "").startswith("Cavern")

    from planner_holdfast import _fit
    outside = [_pos(t) for i, t in threats.items() if i not in ins and t.get("invader") and not cavern(t)]
    few = int(cfg.get("lone_intruder_max", 2))
    if not any(t.get("invader") for t in rows) or len(outside) <= few:
        return []
    busy = {q["id"] for q in there}
    left = [q for q in guards if q["id"] not in busy]
    where, foes, idle = _d(_d(s.get("muster")).get("where")), [p for p in outside if p], []
    if len(foes) < len(outside):
        return []                                 # (somebody unseen may stand at that gate)
    foes += [_pos(t) for i, t in threats.items() if i not in ins and not t.get("invader") and not cavern(t) and _pos(t)
             and (t.get("great_danger") or t.get("destroyer"))]      # (review) a beast at that gate is of no army
    for q in _fit(rows, left, inside=True):       # (review: nor axes at a fire breather among them)
        at = _pos({"pos": _d(where.get(str(q["id"])))})
        if at and all(_flat(at, p) > HANDS_CLEAR for p in foes):
            near = [_flat(at, _pos(t)) + 3 * abs(at["z"] - _pos(t)["z"]) for t in rows if _pos(t)]
            idle.append((min(near, default=0), len(idle), q))
    if len(rows) <= few:
        n = min(max(0, 2 - len(there)), len(left) - 1)
        return [q for _d_, _n, q in sorted(idle, key=lambda r: r[:2])[:max(0, n)]]
    return [q for _d_, _n, q in idle][:max(0, len(left) - 1)]      # (the strongest first: the weakest keeps the gate)


def guards_at_beast(cfg: dict, squads: list) -> list:
    """(0.107.3) One of the fort's own changed into a beast inside and no other squad
    free: the gate guards, all but one (the only one goes too). Never one with no
    weapon in hand (only bitten); the parched last."""
    from planner_military_threats import _players
    if not on(cfg, "gear_guards_in_on"):
        return []
    g = [q for q in squads if q.get("guarding") and not _players(q)]
    armed = sorted((q for q in g if in_hand(q) > 0),
                   key=lambda q: (int(q.get("parched") or 0) > 0, -in_hand(q), q["id"]))
    return armed[:max(1, len(g) - 1)]


def _resting(s: dict, memory) -> set:
    """(0.109 clash) The squads let out of the shelter to eat and drink (_shelter_squads_rule's book): the
    next cycle called them back in, 15 seconds after, and so every three days for as long as it went on."""
    from planner_core import abs_tick
    now = abs_tick(s)
    return {k for k, t in _d(getattr(memory, "shelter_rest", None)).items() if isinstance(t, int) and t > now}


def is_bare(q: dict, cfg: dict) -> bool:
    """A squad with nobody who holds a weapon: the alarm's shelter is its place, no choke and no post.
    (Crossbows without bolts are not: they keep what the other rules give them.)"""
    from planner_muster import held_n
    return on(cfg, "gear_bare_in_on") and int(q.get("members") or 0) > 0 and held_n(q) == 0


def bare_rule(s: dict, memory, cfg: dict, proposals: list, notes: list, guards=False) -> None:
    """(0.109 clash) After the squads' own rules, whatever they do: few_rule is asked only while no squad
    is fit to fight and an enemy can walk in, so one armed squad, the shut gate or a beast among the
    dwarves left an unarmed pair at its work outside the shelter for the whole alarm."""
    bare_in(s, cfg, [q for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict) and is_bare(q, cfg)],
            proposals, notes, memory, guards)


def _bare_shelters(s: dict, cfg: dict) -> bool:
    return (on(cfg, "gear_bare_in_on") and s.get("civ_alert") is True and s.get("civ_alert_ready") is True
            and bool(player_rules(s).get("squads_shelter", True)))


def bare_last(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    """(0.109 review) bare_rule again once the filters have judged the squads' orders (after the muster's).
    can_fight counts weapons given, so the goblins' squad of 23 Dec (3 given, 0 held, the gate shut on
    them) was sent at the enemy, read as sent, and stayed at its work when the odds dropped the order;
    held off at the gates, it was posted at the gate with its bare hands."""
    from planner_military_threats import _players
    if not _bare_shelters(s, cfg):
        return
    bare = {q.get("id") for q in _l(_d(s.get("military")).get("squads"))
            if isinstance(q, dict) and is_bare(q, cfg) and not _players(q)}
    for p in list(proposals):
        a = _d(p.action)
        if a.get("type") != "guard_gate" or not bare & set(_l(a.get("squads"))):
            continue
        go = [i for i in a["squads"] if i not in bare]
        if go:
            p.action = dict(a, squads=go)
        else:
            proposals.remove(p)
    bare_rule(s, memory, cfg, proposals, notes, guards=True)       # (one posted at the gate already too)


def bare_in(s: dict, cfg: dict, squads: list, proposals: list, notes: list, memory=None, guards=False) -> None:
    """(0.109) A squad with no weapon in hand goes into the shelter as the civilians do: the alarm
    holds civilians only. The bench's Cyclops (23 Dec): the militia commander of an unarmed pair
    went on fishing, 94 tiles out, and was killed there."""
    from planner_military_threats import _players
    if not _bare_shelters(s, cfg):
        return
    # (0.109 clash) an order only: a squad being filled, a cycle each, read as sent and never sheltered
    from actuator_claims import ordered_squads
    sent = {i for p in proposals for i in ordered_squads(p.action)}
    out = _resting(s, memory)
    go = [q["id"] for q in squads if q.get("id") is not None and int(q.get("members") or 0) > 0 and in_hand(q) == 0
          and not _players(q) and (guards or not q.get("guarding")) and not q.get("sheltering")
          and (guards and q.get("guarding") or not q.get("stationed"))
          and not int(q.get("parched") or 0) and not _l(q.get("kill_ids")) and q["id"] not in sent
          and str(q["id"]) not in out]
    if go:
        proposals.append(Proposal("shelter_squads", {"type": "shelter_squads", "squads": go[:20]},
                                  f"{len(go)} squad(s) with no weapon in hand and enemies about: into the shelter with "
                                  "the civilians", 0))


def few_rule(s: dict, cfg: dict, squads: list, targets: list, threats: dict, inside: set,
             proposals: list, notes: list, memory=None) -> bool:
    """No squad has `min_squad_to_fight` armed and `targets` can reach the
    dwarves: what the few do. True: said here (no other note needed)."""
    bare_in(s, cfg, squads, proposals, notes, memory)
    if not on(cfg, "gear_few_on"):
        return False
    from planner_military_threats import _players
    few = [q for q in squads if q.get("id") is not None and in_hand(q) > 0 and not _players(q)
           and not q.get("guarding") and not int(q.get("parched") or 0)]
    # (0.107.3) one after a beast among the dwarves stays on it (_hazard_rules sent it): called to the choke
    # here and sent back there, a cycle each
    from planner_military_weres import live_kills, were_ids
    beasts = were_ids(s)
    if any(beasts & set(live_kills(s, q)) for q in few):
        few = [q for q in few if not beasts & set(live_kills(s, q))]
        if not few:
            notes.append("the few armed are after the beast inside: nobody else to hold the choke")
            return True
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
        # (0.107.3) or the few are on them already: a goblin stepping from 5 tiles to 6 off a dwarf turned
        # them back to the choke, and at 5 out again
        near = any(_near(t, cfg.get("gear_few_near", 5)) for t in rows) or any(
            q.get("ai_orders") and set(ins) & set(_l(q.get("kill_ids"))) for q in few)
        if ratio >= float(cfg.get("gear_few_rescue" if near else "gear_few_odds", 1.0)):
            for q in few:
                # on them already, and on nobody outside (one on the list too: it would go out after him)
                have = set(live_kills(s, q))
                if have and have <= set(ins) and (set(ins) <= have or len(have) >= 10):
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
    out = _resting(s, memory)
    go = [i for i in go if str(i) not in out]
    where = f"the choke at x{at['x']} y{at['y']} z{at['z']}" if at else "the shelter's way in"
    if go:
        proposals.append(Proposal("shelter_squads", dict({"type": "shelter_squads", "squads": go},
                                                         **({"station": at} if at else {})),
                                  f"{len(targets)} enemies can reach the dwarves, {n} soldier(s) armed: too few to go "
                                  f"out, they hold {where} before the civilians", 0))
    notes.append(f"{len(targets)} enemies can reach the dwarves and only {n} soldier(s) hold a weapon: they hold {where} "
                 "(nobody goes out), the squads are filled and armed meanwhile")
    return True
