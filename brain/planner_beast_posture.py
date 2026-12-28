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
           "line_posture", "fight_on", "line_levels", "station_words",
           "NO_ANSWER_ALL_OUT_DAYS", "NO_ANSWER_CALL_OFFS", "bad_traits", "no_answer_stage", "no_answer",
           "all_out_ids"]

LINE_KINDS = ("ForgottenBeast",)    # titans came at the surface and died within a minute (1-2 dead at most)
BEAST_MELEE_CLEAR = 2.0
NO_ANSWER_ALL_OUT_DAYS = 2.0        # (FB fix) a clean beast inside with no ranged answer: melee at the choke, all-out after this
NO_ANSWER_CALL_OFFS = 2             # (FB fix 2) a no-answer all-out called off for its losses this often: hold for good while it lives
NO_ANSWER_STALE_DAYS = 3            # (FB fix) its record unjudged this long (no cycles; a reload back in time): its wait begins again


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


def fight_on(s: dict, memory, cfg: dict | None, ids=None) -> bool:
    """A MELEE fight on these beasts begun within `fight_freeze_days`
    (fight_or_hide's own no flip-flop: it goes on down to three quarters of
    its bar). (FB fix, the 0.105.141 verifier's 3) Only a fight the military
    rules marked melee (_note_fight(melee=True)) on the same beasts (`ids`;
    an old record without ids: any): the crossbows' post or kill order
    (_no_melee_beasts) notes a ranged fight, which never lowers the 2x bar
    (1.1x, the crossbows engage, the next cycle: still no melee). Not tied to
    the squads' kill orders in the report (one cycle behind the orders)."""
    from planner_core import TICKS_PER_DAY, abs_tick
    f = getattr(memory, "fight", None)
    if not (isinstance(f, dict) and f and f.get("melee") is True):
        return False
    try:
        start = int(f.get("melee_tick") or f.get("tick") or 0)
        if not 0 <= abs_tick(s) - start < float((cfg or {}).get("fight_freeze_days", 3)) * TICKS_PER_DAY:
            return False
    except (TypeError, ValueError):
        return False
    want = {i for i in (ids or ()) if isinstance(i, int)}
    if not want:
        return True
    had = {i for i in _l(f.get("ids")) if isinstance(i, int)}
    return not had or bool(had & want)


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
    from planner_beast_strike import breathers_inside
    on_plan = breathers_inside(s) if (cfg or {}).get("beast_waves_on") else {}     # (0.113) in the fort's own stair
    # (FB fix) no forgotten beast inside any more: the no-answer wait begins again next time
    if (isinstance(getattr(memory, "line_beast", None), dict) and memory.line_beast
            and not on_plan and not any(line_beast(t) and beast_inside(s, t) for t in threats.values())):
        memory.line_beast = {}
    elif isinstance(getattr(memory, "line_beast", None), dict) and memory.line_beast:
        # (FB fix 2) still inside, the fight the military rules' own (the resumed
        # all-out as a melee fight going): the record stays judged, so when that
        # fight lapses the no-answer stage goes on where it was (not a new wait
        # and the squads called back: a slow alternation)
        # (only while judged without a gap: days with no cycles, or a reload back
        # in time, still begin its wait again in no_answer)
        from planner_core import TICKS_PER_DAY, abs_tick
        seen, now = memory.line_beast.get("seen"), abs_tick(s)
        if isinstance(seen, int) and 0 <= now - seen <= NO_ANSWER_STALE_DAYS * TICKS_PER_DAY:
            memory.line_beast["seen"] = now
    if fight and lg:
        ok, why = clear_odds(info, cfg, going=fight_on(s, memory, cfg, lg))
        if not ok:
            fight, verdict = False, (f"{verdict}; {why}" if verdict else why)
            notes.append(why)
    if lg and not fight:
        cloud |= {i for i in lg if beast_inside(s, threats.get(i))}
    return fight, verdict, cloud


def line_levels(s: dict, threats: dict | None = None, near: bool = True) -> set:
    """The levels a line beast inside the fort is on, and (`near`) the ones
    next to it (the stair it climbs): no shelter there. near=False: its own
    level only (the shelter's last resort in a small fort)."""
    from planner_inside_beast import beast_inside
    if threats is None:
        threats = {t.get("id"): t for t in _l(_d(s.get("others_on_map")).get("threats")) if isinstance(t, dict)}
    out = set()
    for t in threats.values():
        if not line_beast(t) or not beast_inside(s, t):
            continue
        z = _d(t.get("pos")).get("z")
        if isinstance(z, int) and not isinstance(z, bool):
            out |= {z - 1, z, z + 1} if near else {z}
    return out


def station_words(spot: dict) -> str:
    return f"x{spot['x']} y{spot['y']} z{spot['z']} ({spot.get('why') or 'a choke ahead of it'})"


# --- (FB fix, the 0.105.141 verifier's 6) a forgotten beast inside with no ranged answer ---

def bad_traits(t) -> str:
    """Why no melee squad may ever face this beast ("" when none): webs, dust,
    a breath or cloud, fire, a body of flame (planner_matchup.melee_bar)."""
    from planner_matchup import melee_bar
    t = _d(t)
    why = melee_bar(t)
    if not why and t.get("fire_breather") is True:
        why = "it breathes fire"
    return why


def _short_behind(s: dict, memory, since: int) -> str:
    """The civilians behind the shelter run short ("" if not): the shelter's
    last fill with the alarm up (no drink, no food), or a citizen dead of
    thirst or hunger since `since` (an insane dwarf's never counts)."""
    sup = _d(getattr(memory, "shelter_supply", None)) if memory is not None else {}
    if s.get("civ_alert") is True:
        short = [str(sup[k]) for k in ("no_water", "drink_short", "no_food") if sup.get(k)]
        if sup.get("dry") and not short:
            short = ["no drink in the shelter"]
        if short:
            return f"the shelter runs short ({'; '.join(short)[:80]})"
    for sect, what in (("thirst", "thirst"), ("hunger", "hunger")):
        dead = [d for d in _l(_d(s.get(sect)).get("deaths"))
                if isinstance(d, dict) and isinstance(d.get("tick"), int) and d["tick"] >= since
                and d.get("reason") != "insane"]
        if dead:
            return f"{len(dead)} citizen(s) died of {what} behind the shelter"
    return ""


def no_answer_stage(s: dict, memory, cfg: dict | None, t: dict, since: int, off_tick=None) -> tuple[str, str]:
    """(stage, why) for a forgotten beast inside the fort that the crossbows
    can't answer: "wait" (webs, dust, breath, fire, flame body: no melee ever;
    the shelter holds and crossbows are wanted), "hold" (melee squads held at
    the choke between it and the shelter) or "all_out" (they go at it: after
    `beast_no_answer_days` (NO_ANSWER_ALL_OUT_DAYS) inside unanswered, or at
    once when the civilians behind the shelter run short). A fight called off
    for its losses (`off_tick`) waits that long again before the next all-out."""
    from planner_core import TICKS_PER_DAY, abs_tick
    bad = bad_traits(t)
    if bad:
        return "wait", bad
    now = abs_tick(s)
    try:
        days_max = float((cfg or {}).get("beast_no_answer_days", NO_ANSWER_ALL_OUT_DAYS))
    except (TypeError, ValueError):
        days_max = NO_ANSWER_ALL_OUT_DAYS
    start = max(since, off_tick) if isinstance(off_tick, int) else since
    days = (now - start) / TICKS_PER_DAY
    short = _short_behind(s, memory, since)
    if isinstance(off_tick, int) and days < days_max:
        return "hold", (f"its fight was called off for its losses {days:.1f} days ago: the melee squads hold the "
                        f"choke (all-out again after {days_max:g} days)")
    if short:
        return "all_out", short
    if days >= days_max:
        return "all_out", f"inside the fort {days:.1f} days with no crossbow answer ({days_max:g} at most)"
    return "hold", (f"inside {days:.1f} days with no crossbow answer: the melee squads hold the choke between it "
                    f"and the shelter (all-out after {days_max:g} days, or at once if the shelter runs short)")


def no_answer(s: dict, memory, cfg: dict, threats: dict, ids, squads: list, ordered: set, proposals: list,
              notes: list, off=None) -> set:
    """The answer to forgotten beasts inside the fort that no crossbow squad
    takes (none, too weak, no safe spot, the Rules tab's never attack: an
    enemy inside is never left loose among the dwarves, R32 c). Keeps
    memory.line_beast {since, stage} per beast (dropped when it is answered or
    gone) and returns the ids now at "all_out" (their melee squads are not
    called back). Proposals: "hold": the free melee squads station at the
    choke (planner_shelter.squad_station_spot), else into the shelter;
    "all_out": kill orders for them (a melee fight: _note_fight(melee=True),
    whose losses still call it off); "wait": a note, and the crossbows wanted
    (memory.ranged_need: the ranged squad and bowyer rules form and arm one)."""
    from planner_core import Proposal, abs_tick, can_fight
    from planner_matchup import shoots
    from planner_core import TICKS_PER_DAY
    rec = memory.line_beast if isinstance(getattr(memory, "line_beast", None), dict) else {}
    since_b = {k: v for k, v in _d(rec.get("since")).items() if isinstance(v, int)}
    ids = [i for i in ids or () if isinstance(i, int) and i in threats]
    now = abs_tick(s)
    seen = rec.get("seen")
    if isinstance(seen, int) and not 0 <= now - seen <= NO_ANSWER_STALE_DAYS * TICKS_PER_DAY:
        since_b = {}            # not judged for days (or a reload back in time): its wait begins again
    keep = {str(i) for i in ids}
    since_b = {k: v for k, v in since_b.items() if k in keep}
    stage_b = {}
    co = _d(getattr(memory, "called_off", None))
    # (FB fix 2, the re-verification's 1) one owner: the military rules' call-off
    # recall (planner_military) pulls back squads on a called-off beast, and the
    # all-out here only begins again once its wait is over, by taking the beast
    # off the called-off list (a new fight: its soldiers counted from now, so a
    # loss calls it off again with a fresh tick). Counted per beast: after
    # NO_ANSWER_CALL_OFFS call-offs the melee squads hold the choke for good.
    offs_raw = _d(getattr(memory, "beast_offs", None))
    offs = {k: dict(v) for k, v in offs_raw.items()
            if isinstance(v, dict) and str(k).lstrip("-").isdigit() and int(k) in threats}
    try:
        k_max = int((cfg or {}).get("beast_no_answer_call_offs", NO_ANSWER_CALL_OFFS))
    except (TypeError, ValueError):
        k_max = NO_ANSWER_CALL_OFFS
    allout = set()
    melee = [q for q in squads if isinstance(q, dict) and can_fight(q, cfg) and not shoots(q)
             and not int(q.get("orders") or 0) > int(q.get("ai_orders") or 0) and q.get("id") not in ordered]
    for i in ids:
        t = threats[i]
        since = since_b.setdefault(str(i), now)
        off_tick = co.get(str(i)) if off and i in off else None
        off_tick = off_tick if isinstance(off_tick, int) else None
        ob = offs.setdefault(str(i), {"n": 0, "last": None})
        if off_tick is not None and ob.get("last") != off_tick:
            ob["n"], ob["last"] = int(ob.get("n") or 0) + 1, off_tick     # a new call-off for its losses
        if int(ob.get("n") or 0) >= k_max and not bad_traits(t):     # (also once taken off the list elsewhere)
            stage, why = "hold", (f"its fight was called off {ob['n']} times for its losses: the melee squads "
                                  "hold the choke while it lives (no more all-outs)")
        else:
            stage, why = no_answer_stage(s, memory, cfg, t, since, off_tick)
        if stage == "all_out" and off_tick is not None:
            # the wait after a call-off is over: a new all-out, its losses counted from now
            co.pop(str(i), None)
            try:
                memory.called_off = co
                memory.fight = {}
            except Exception:  # noqa: BLE001
                pass
        stage_b[str(i)] = stage
        name = t.get("name") or "a forgotten beast"
        if stage == "hold" and int(ob.get("n") or 0) >= k_max:
            # (verifier 141) held for good: crossbows are its only answer left, so form and arm them
            try:
                memory.ranged_need = {"tick": now, "why": f"a forgotten beast the melee squads may no longer face ({name})"}
            except Exception:  # noqa: BLE001  (an old memory object)
                pass
        from planner_beast_strike import strike      # (0.113) a squad at a time, when waiting costs more
        if stage == "wait" and strike(s, memory, cfg, t, since, squads, ordered, proposals, notes):
            stage_b[str(i)] = "all_out"               # (its squads are not called back: all_out_ids)
            allout.add(i)
            continue
        if stage == "wait":
            notes.append(f"{name} is inside the fort ({why}): no melee; no answer: waiting for crossbows "
                         "(the civilians stay in the shelter)")
            try:
                memory.ranged_need = {"tick": now, "why": f"a forgotten beast no melee may face ({name})"}
            except Exception:  # noqa: BLE001  (an old memory object)
                pass
            continue
        if stage == "all_out":
            allout.add(i)
            go = [q for q in melee if q["id"] not in ordered and not ({x for x in _l(q.get("kill_ids")) if isinstance(x, int)} & {i})]
            for q in go:
                proposals.append(Proposal("squad_attack", {"type": "squad_orders", "squad_id": q["id"], "kill": [i]},
                                          f"{name} is inside the fort and no crossbow squad answers it ({why}): "
                                          f"{q.get('name') or 'the squad'} goes at it", 0))
                ordered.add(q["id"])
            if go or any({x for x in _l(q.get("kill_ids")) if isinstance(x, int)} & {i} for q in melee):
                from planner_military_threats import _note_fight
                _note_fight(s, memory, [t], True)
            notes.append(f"{name}: no crossbow answer; all-out: {why}")
            continue
        # hold: the melee squads at the choke between it and the shelter
        from planner_shelter import squad_station_spot
        spot = squad_station_spot(s, cfg, proposals, archers=True)
        free = [q for q in melee if q["id"] not in ordered and (not q.get("ai_orders") or q.get("sheltering"))]
        if spot and spot.get("kind") == "choke":
            at = {"x": spot["x"], "y": spot["y"], "z": spot["z"]}
            for q in free:
                if {k: _d(q.get("stationed")).get(k) for k in ("x", "y", "z")} == at:
                    continue
                proposals.append(Proposal("squad_attack", {"type": "squad_station", "squad_id": q["id"], **at,
                                                           "what": "a choke between the beast and the shelter"},
                                          f"{name}: {why}; {q.get('name') or 'the squad'} holds "
                                          f"{station_words(spot)}", 0))
                ordered.add(q["id"])
            notes.append(f"{name}: no crossbow answer; {why}")
        else:
            notes.append(f"{name}: no crossbow answer and no choke found: the melee squads stay in the shelter "
                         f"({why})")
    if memory is not None:
        try:
            memory.line_beast = {"since": since_b, "stage": stage_b, "seen": now} if since_b else {}
            memory.beast_offs = {k: v for k, v in offs.items() if int(v.get("n") or 0) > 0}
        except Exception:  # noqa: BLE001
            pass
    return allout


def all_out_ids(memory) -> set:
    """The beasts whose no-answer stage was "all_out" last cycle (their melee
    squads' kill orders are not called back meanwhile)."""
    rec = _d(getattr(memory, "line_beast", None))
    return {int(k) for k, v in _d(rec.get("stage")).items() if v == "all_out" and str(k).lstrip("-").isdigit()}
