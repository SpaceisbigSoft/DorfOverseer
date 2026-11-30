"""(r138, the player 29 Nov) A great beast INSIDE the fort is fought.

Overnight 28-29 Nov ~120 citizens died to forgotten beasts that walked among
the civilians (A, C, E, F: dust and cloud; D: fireballs) while every squad was
held by the safety cuts and a 2x bar, and "the shelter stays the whole fort"
meant hiding was impossible; a lone axedwarf or a noble then killed the beast
in a brawl. The player: War-hold keeps the safety cuts OUTSIDE; a great
beast INSIDE, among the dwarves, is fought: the dust/cloud/web cuts lifted,
the odds bar about even; a fire breather inside gets melee only when the
shelter can't separate the civilians from it.

  * beast_inside(s, t): the threat is inside the fort (the gate scan's
    intruders inside, the hunt's "inside" targets: planner_holdfast._inside_ids;
    the row's own `inside`; planner_great_hold.great_inside). Not the layer
    `upper_levels` alone: the bridge's layer_at gives it to the surface too.
  * beast_not_below(s, t): inside, or above the first cavern: no cavern seal
    or lure holds it (planner_threats._beast_hunt, planner_lure).
  * no_refuge(s, cfg, memory): the shelter can't separate the civilians from
    a danger inside (the data behind planner_shelter's "the shelter stays the
    whole fort", "0 steps from the shelter", "no level away from it can hold
    the civilians").
  * safety_cuts(...): (fire, cloud, inside) for planner_military._military_rules.
  * _lifted(t): the row as judged inside (planner_military_threats.fight_or_hide
    inside=True's fallback when planner_matchup has no inside judgement).

Imported inside functions (planner_core/planner/overseer pin their names).
"""

from __future__ import annotations

from digest import _d, _l

__all__ = ["beast_inside", "beast_not_below", "no_refuge", "safety_cuts", "strict_inside_ids"]


def beast_inside(s: dict, t: dict) -> bool:
    """(r138, the player 29 Nov) A threat row inside the fort, among the
    dwarves: the gate scan's intruders inside and the hunt's "inside" targets
    (planner_holdfast._inside_ids), the row's own `inside`, great_inside's
    notion. There the safety cuts (dust, cloud, webs) give way and the odds
    bar is about even: hiding protects nobody. NOT the row's layer
    `upper_levels` alone: the bridge's layer_at gives it to the surface too
    (everything above the first cavern), and outside the cuts stay."""
    t = _d(t)
    i = t.get("id")
    if t.get("inside") is True:
        return True
    if i is None or str(t.get("layer") or "").startswith("Cavern"):
        return False
    return i in strict_inside_ids(s)


def strict_inside_ids(s: dict) -> set:
    """(0.105.139, the verifier) The ids truly inside the fort: the gate scan's
    intruders inside, thieves inside, the hunt's targets whose region is
    inside, and interrupters only when their own row says inside.
    planner_holdfast._inside_ids takes every interrupter (any unit keeping the
    dwarves from food, drink or sleep, a cavern beast blocking the fishers
    included): there it lifted the safety cuts for a beast still below."""
    from util import int_or_none as _int
    out = {x for x in _l(_d(s.get("entrances")).get("intruders_inside")) if _int(x) is not None}
    th = _d(s.get("threats"))
    for key in ("thieves", "interrupters"):
        out |= {x.get("id") for x in _l(_d(th.get(key)).get("list"))
                if isinstance(x, dict) and _int(x.get("id")) is not None and x.get("inside") is True}
    out |= {t.get("id") for t in _l(_d(s.get("hunt")).get("targets"))
            if isinstance(t, dict) and _int(t.get("id")) is not None and t.get("region") == "inside"
            and not str(t.get("layer") or "").startswith("Cavern")}
    return out


def beast_not_below(s: dict, t: dict) -> bool:
    """(r138) A great beast no cavern seal or lure holds: inside the fort
    (beast_inside) or its layer `upper_levels` (above the first cavern: the
    fort or the surface, never "sealed in the caverns")."""
    return beast_inside(s, t) or _d(t).get("layer") == "upper_levels"


def no_refuge(s: dict, cfg: dict | None = None, memory=None) -> bool:
    """(r138) The shelter can't separate the civilians from a danger inside:
    the data behind planner_shelter's notes "the shelter stays the whole
    fort" (no levels away from it hold them), "0 steps from the shelter"
    (the whole fort is the shelter and the danger is in it, held so) and
    "no level away from it can hold the civilians" / none safe / none
    farther. False without a shelter plan (nothing known: as before) or
    with the player's own alert burrow."""
    from planner_shelter import _citizens, _held, _levels, _now, _same, choose_shelter
    cfg = cfg or {}
    raw = _d(s.get("shelter_plan"))
    if not raw or raw.get("error") or raw.get("walking") or raw.get("stale"):
        return False
    if s.get("civ_alert_shelter") not in (None, "ai"):
        return False
    cur = _levels(_d(raw.get("current")).get("levels"))
    civs = _citizens(s)
    flee = int(cfg.get("shelter_flee_tiles", 20))
    close = []
    for t in _l(raw.get("dangers")):
        if isinstance(t, dict) and t.get("inside"):
            d = t.get("to_shelter")
            if not cur or (isinstance(d, (int, float)) and not isinstance(d, bool) and d <= flee):
                close.append(t)

    def unfit(ch) -> bool:
        return not ch or not ch.get("safe") or not ch.get("livable") or not ch.get("drink")
    if close:
        if not cur and memory is not None and _held(getattr(memory, "shelter_hold", None), raw, _now(s), cfg) is not None:
            return True               # the whole fort is the shelter, held for it: the civilians stay in it
        ch = choose_shelter(raw, cfg, exclude=cur, citizens=civs)
        return unfit(ch) or _same(ch["levels"], cur)
    if cur:
        return False                  # a picked shelter, the danger not near it
    return unfit(choose_shelter(raw, cfg, citizens=civs))


def safety_cuts(s: dict, cfg: dict, memory, threats: dict, reach: list, policy: str) -> tuple[set, set, set]:
    """(r138) (fire, cloud, inside) for _military_rules: the fire breathers no
    melee squad goes at, the great beasts whose breath, dust or webs keep
    melee off (no_melee_great), and the great dangers inside the fort. Inside
    (beast_inside) a dust/cloud/web beast is in neither (fought as any great
    danger, at the inside bar); a fire breather inside only when the shelter
    can't separate the civilians from it (no_refuge). Outside: as 0.105.137."""
    # (FB round, 29 Nov) a forgotten beast (LINE_KINDS; titans keep r138) inside keeps its
    # cuts (webs, dust, breath, fire, flame body) and is met in melee only at
    # clear odds (planner_beast_posture): B's 8 Axe Lords at Crawledace
    from planner_beast_posture import line_ids
    ins = {i for i in reach if _d(threats.get(i)).get("great_danger") and beast_inside(s, threats[i])}
    ins -= line_ids(threats, ins)
    fire = {i for i in reach if _d(threats.get(i)).get("fire_breather") is True}
    if fire & ins and no_refuge(s, cfg, memory):
        fire -= ins
    from planner_military_threats import no_melee_great
    cloud = no_melee_great(threats, reach, policy) - fire - ins
    return fire, cloud, ins


def _lifted(t: dict) -> dict:
    """(r138) A great danger's row as judged inside the fort (fight_or_hide
    inside=True): its dust, cloud and webs left out of the squads' weights, its
    fire too (its breath counted once, in its strength: planner_matchup's
    judge inside=True). The row itself when nothing changes."""
    br = [str(b) for b in _l(t.get("breath"))]
    fire = t.get("fire_breather") is True or bool(set(br) & {"fire", "dragonfire"})
    if not (fire or t.get("webs") or set(br) & {"dust", "poison_gas", "deadly", "web"}):
        return t
    return dict(t, fire_breather=False, webs=False, breath=[])
