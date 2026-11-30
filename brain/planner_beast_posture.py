"""(FB round, the player 29 Nov) No melee into a forgotten beast's line.

Since F6 began (28 Nov) the squads sent at a forgotten beast died in its line:
F lost 25 soldiers at Baitinsects (before 0.105.137), B 8 Axe Lords at
Crawledace (webs, a latching crippling bite), sent at 2.6x by 0.105.138's
inside rule ("about even" odds inside, the cuts lifted). A beast that reaches
the dwarves kills one every 2-4 s along a line (a stair, a corridor, the hall
at its head); nearly every burst ended in one citizen's brawl, not in a squad
fight (Work\\fb-round\\forensics.md). Of ~214 forgotten beasts a world about 70
are venomous, 29 breathe a cloud, 26 fire, 20 spin webs, 14 dust, 4-5 have a
body of flame (traits.md).

The posture for a "line beast" (a forgotten beast: the great danger that
walks a line through the dwarves; titans came at the surface and died within
a minute, 1-2 dead at most, so they keep their rules):

  * no melee squad goes at it while it has webs, dust, a breath or cloud,
    fire, or a body of flame (planner_matchup.melee_bar), outside or INSIDE
    the fort (0.105.138 lifted those cuts inside: no more for these kinds);
  * one without them is met in melee only at clearly favourable odds
    (`beast_melee_clear_bar`, 2x), never at the inside "about even" bar;
  * meanwhile the crossbows stand at a choke on its way to the civilians'
    shelter (planner_shelter.squad_station_spot: between it and them, never
    in its line), the melee squads fall back behind them or to the shelter
    (planner_army.fall_back), and the shelter leaves out its own level and
    the ones next to it (the stair it climbs).

The beast inside the fort is still answered (0.105.138's principle): by
this posture. Imported inside functions (planner_core/planner/overseer pin
their names).
"""

from __future__ import annotations

from digest import _d, _l

__all__ = ["LINE_KINDS", "BEAST_MELEE_CLEAR", "line_beast", "clear_bar", "line_ids", "clear_odds",
           "line_posture", "fight_on", "line_levels", "station_words"]

LINE_KINDS = ("ForgottenBeast",)    # titans came at the surface and died within a minute (1-2 dead at most)
BEAST_MELEE_CLEAR = 2.0


def line_beast(t) -> bool:
    """A forgotten beast (a great danger of LINE_KINDS)."""
    t = _d(t)
    if not t.get("great_danger"):
        return False
    kinds = {str(k) for k in _l(t.get("kinds"))}
    return bool(kinds & set(LINE_KINDS))


def clear_bar(cfg: dict | None) -> float:
    """The odds a melee fight with a line beast needs (clearly favourable)."""
    v = (cfg or {}).get("beast_melee_clear_bar", BEAST_MELEE_CLEAR)
    try:
        v = float(v)
    except (TypeError, ValueError):
        v = BEAST_MELEE_CLEAR
    return max(1.0, v)


def line_ids(threats: dict, ids) -> set:
    """The line beasts among these threat ids."""
    return {i for i in ids or () if line_beast(threats.get(i))}


def fight_on(s: dict, memory, cfg: dict | None) -> bool:
    """A fight begun within `fight_freeze_days` (fight_or_hide's own no
    flip-flop: it goes on down to three quarters of its bar)."""
    from planner_core import TICKS_PER_DAY, abs_tick
    f = getattr(memory, "fight", None)
    if not (isinstance(f, dict) and f):
        return False
    try:
        return 0 <= abs_tick(s) - int(f.get("tick") or 0) < float((cfg or {}).get("fight_freeze_days", 3)) * TICKS_PER_DAY
    except (TypeError, ValueError):
        return False


def clear_odds(info: dict, cfg: dict | None, going: bool = False) -> tuple[bool, str]:
    """(ok, why not) for a melee fight against line beasts from
    fight_or_hide's `info` (army, need, ratio). `going`: a fight already
    under way keeps fight_or_hide's own hold (no chattering)."""
    info = _d(info)
    if going:
        return True, ""
    r = info.get("ratio")
    bar = clear_bar(cfg)
    if isinstance(r, (int, float)) and not isinstance(r, bool) and r >= bar:
        return True, ""
    rs = f"{float(r):.1f}x" if isinstance(r, (int, float)) and not isinstance(r, bool) else "unknown odds"
    return False, (f"a forgotten beast is met in melee only at clearly favourable odds "
                   f"({bar:g}x; the squads have {rs}): the crossbows hold a choke ahead of it")


def line_posture(s: dict, memory, threats: dict, great, fight: bool, verdict: str, cloud, info: dict, cfg: dict,
                 notes: list) -> tuple[bool, str, set]:
    """(fight, verdict, cloud) for planner_military._military_rules: a fight
    that includes a forgotten beast goes ahead only at clearly favourable odds
    (B: 8 Axe Lords at 2.6x into Crawledace's line), inside the fort too; held,
    the beasts go to the crossbows' rule (_no_melee_beasts: a choke ahead of
    it, the melee squads back to the shelter) when it is inside the fort;
    outside, the gates hold it as before (held back, the squads hide)."""
    from planner_inside_beast import beast_inside
    cloud = set(cloud)
    lg = line_ids(threats, great)
    if fight and lg:
        ok, why = clear_odds(info, cfg, going=fight_on(s, memory, cfg))
        if not ok:
            fight, verdict = False, (f"{verdict}; {why}" if verdict else why)
            notes.append(why)
    if lg and not fight:
        cloud |= {i for i in lg if beast_inside(s, threats.get(i))}
    return fight, verdict, cloud


def line_levels(s: dict, threats: dict | None = None) -> set:
    """The levels a line beast inside the fort is on, and the ones next to
    it (the stair it climbs): no shelter there."""
    from planner_inside_beast import beast_inside
    if threats is None:
        threats = {t.get("id"): t for t in _l(_d(s.get("others_on_map")).get("threats")) if isinstance(t, dict)}
    out = set()
    for t in threats.values():
        if not line_beast(t) or not beast_inside(s, t):
            continue
        z = _d(t.get("pos")).get("z")
        if isinstance(z, int) and not isinstance(z, bool):
            out |= {z - 1, z, z + 1}
    return out


def station_words(spot: dict) -> str:
    return f"x{spot['x']} y{spot['y']} z{spot['z']} ({spot.get('why') or 'a choke ahead of it'})"
