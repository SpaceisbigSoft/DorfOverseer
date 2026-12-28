"""(0.105.39, phase 13b offence) Missions on the world map: a rescue, an
artifact recovered, a ruin explored and, only behind the Rules switch at
'all', a raid, pillage, tribute demand or conquest.

The `missions` report (lua/ai-missions.lua) lists the fort's controllers
(its missions out), its squads (members, away, controller), the reports and
spoils that came back, and `targets`: what a mission could go for, best
first (goal, site, distance, the civ, why, a kidnapped citizen or a stolen
artifact, hostile / at war, and `ready`: what DF's open World screen said).
`send` (lua/ai-mission-send.lua) is the World-screen sender: a run under
way, the last run and where it stopped, and per goal whether its buttons
were shown to the AI (`goals`).

  * mission_reserve(): how many soldiers stay home, from the Militarism
    slider (-100: three quarters, 0: half, +100: a quarter), never fewer than
    the guard (3);
  * _mission_rule(): one mission at a time, never while a threat can reach
    the dwarves or a siege is on, the best target the `missions` switch
    allows (raids and the like only against a civilisation at war or
    hostile, and only at 'all'), whole squads beyond the reserve that are
    home, armed, without orders and not hiding; proposed as send_mission
    when `send_missions` is on and the goal's buttons were shown, else named
    in a note (and one Needs you for recording the World screen's last steps);
  * note_missions(): each mission followed to its return; the report and
    spoils (game text, quoted and cut short) in the journal and the
    chronicle, the outcomes counted in memory.missions_seen.

(0.110) Split: planner_missions_base (goals, reserve, squads), _stops (stopped runs, sites refused),
_way (setting out, the gates), _follow (out and home); every name is still found here.

Without `missions.targets` in the report (an older bridge) nothing here
proposes or says anything.
"""

from __future__ import annotations

from digest import _d, _l, game_text
from planner_core import (PLANNER_CONFIG, Proposal, TICKS_PER_DAY, TICKS_PER_YEAR, abs_tick, ask_player, player_rules,
                          reachable_threats, _traits)
from planner_threats import alarm_held
from util import int_or_none as _int
from planner_messenger import (_q, first_contact_waits, note_messenger_trips, note_send_runs, on, opts_rule, proven, screen_wait,  # noqa: F401
                               send_steps)   # (0.106) the sender's outcomes and the messenger's trips
from planner_missions_base import (JOURNAL_MAX, MISSION_GOALS, MISSION_LEVELS, MISSION_WORDS, MISSIONS_SWITCH,  # noqa: F401
                                   OFFENSIVE_GOALS, SEND_SWITCH, TRACK_MAX, _away_squads, _home_share, _m, _seen,
                                   _soldiers, _squad_free, _unread_danger, allowed_goals, mission_reserve,
                                   sendable_squads)
from planner_missions_stops import (INTERRUPTED, SOFT_STOPS, STUCK_RETRY_DAYS, _note_absent, _stopped,  # noqa: F401
                                    _stopped_needs_you, click_missed, interrupted, last_of_goal, note_unreachable,
                                    retry_ticks, retry_words, stuck_click, unavailable_sites, unreachable_sites)
from planner_missions_way import (_age_days, _mission_way_rule, _way_open, _who_words, departure_words,  # noqa: F401
                                  gate_danger, note_departures, way_out_gate)
from planner_missions_follow import (GOAL_FROM_DF, INTENT_GOAL, _fort_missions_out, _goal_of, mission_journal,  # noqa: F401
                                     mission_line, note_missions)

__all__ = ["MISSION_GOALS", "OFFENSIVE_GOALS", "MISSION_LEVELS", "allowed_goals", "mission_reserve",
           "sendable_squads", "mission_target", "_mission_rule", "note_missions", "mission_journal",
           "mission_line", "MISSION_WORDS", "last_of_goal", "MISSIONS_SWITCH", "SEND_SWITCH",
           "unreachable_sites", "unavailable_sites", "note_unreachable", "SOFT_STOPS", "click_missed", "stuck_click", "retry_words", "departure_words", "note_departures",
           "gate_danger", "way_out_gate", "_mission_way_rule"]


def left_open_needs_you(s: dict, notes: list) -> None:
    """(0.105.39 review 2) A run that couldn't shut the World screen because
    the player's window was over it (left_open) while the World screen is
    still open: one Needs you."""
    ms = _m(s)
    send = _d(ms.get("send"))
    outs = list(_d(send.get("last_by_goal")).values()) or [_d(send.get("last"))]
    if not ms.get("screen") or not any(_d(o).get("left_open") for o in outs):
        return
    ask_player(notes, "missions (13b): the AI's World screen was left open under your window (the AI never "
                      "presses a key into a window of yours): close it (Esc) when you're done; the AI sends no "
                      "mission and no messenger while it is open")


def mission_target(s: dict, cfg: dict = PLANNER_CONFIG, memory=None, squads=None) -> tuple[dict | None, list]:
    """(the best target the switch allows, the goals skipped for a stopped
    run). Goal order first, then the nearest; a target DF's screen said no
    to is passed over, (0.105.47) and so is a site DF said is INACCESSIBLE
    (unreachable_sites). (0.105.47, J17) The offensive goals only when
    nothing else is to be done, and then as the raid policy picks
    (planner_raids: aggressive / reactive / timid by the sliders, the
    matchup against `squads`, the cooldown); the target carries `policy`
    and `why`."""
    allowed = allowed_goals(s)
    order = {g: i for i, g in enumerate(MISSION_GOALS)}
    from ruler_offers import mission_first
    if (first := mission_first(cfg)) is not None:
        order[first] = 0.5                 # (0.110 8.6) the ruler's sort, a rescue still before it
    stopped, cands, offensive = [], [], []
    gone = unreachable_sites(s, memory, cfg)
    from planner_errands import explore_targets, passed_over
    from planner_mission_outcomes import beats
    fit_to_go = sendable_squads(s, cfg)[0] if squads is None else squads

    def usable(t) -> bool:
        if t["site_id"] in gone or t.get("inaccessible"):
            return False
        if t["site_id"] in unavailable_sites(s, t["goal"], memory, cfg):
            return False        # (r9) DF said "not OKAY" for this goal there: the next site
        if t.get("ready") not in (None, "OKAY"):
            return False
        if passed_over(s, t, memory, cfg):
            return False        # (0.110) by turns; never a site that offers no such thing
        if fit_to_go and t["goal"] in ("rescue", "recover_artifact", "explore") and not beats(s, t, fit_to_go, cfg, memory):
            return False        # (0.112) too strong for all who may go: it holds up nothing else
        if _stopped(s, t["goal"], cfg):
            if t["goal"] not in stopped:
                stopped.append(t["goal"])
            return False
        return True
    for t in _l(_m(s).get("targets")) + explore_targets(s, memory, cfg):
        if not isinstance(t, dict) or t.get("goal") not in allowed or _int(t.get("site_id")) is None:
            continue
        if not usable(t):
            continue
        (offensive if t["goal"] in OFFENSIVE_GOALS else cands).append(t)
    if cands:
        from planner_errands import times_failed        # (0.110) one that failed at DF's list goes behind the others
        best = min(cands, key=lambda t: (order[t["goal"]], times_failed(s, t, memory)[0], _int(t.get("dist")) if _int(t.get("dist")) is not None
                                         else 10 ** 6, t["site_id"]))
        return best, stopped
    if "raid" not in allowed:
        return None, stopped
    from planner_raids import raid_candidates, raid_choice
    if squads is None:
        # the squads that may go; none only for their pets: those (the rule swaps the soldier out)
        squads = sendable_squads(s, cfg)[0] or sendable_squads(s, cfg, ignore_pets=True)[0]
    best, _ = raid_choice(s, cfg, memory, squads, offensive)

    def manned(t) -> bool:               # (0.118v) the policy weighs all the free squads; who goes (no recruits) must beat it too
        from planner_missions_party import party
        return not fit_to_go or not on("missions_party_on", cfg) or bool(party(s, cfg, t, fit_to_go, memory))
    if best is not None and not (usable(best) and manned(best)):
        # the policy's own rows (raid_sites) pass the same filters
        rest = [t for t in raid_candidates(s, cfg, memory, squads, offensive)[0]
                if t["goal"] in allowed and usable(t)]
        best = next((t for t in rest if manned(t)), rest[0] if rest else None)
    return best, stopped


def _target_words(t: dict) -> str:
    goal = t.get("goal")
    site = game_text(t.get("site") or f"site {t.get('site_id')}", 40)
    if goal == "rescue":
        what = f"rescue {game_text(t.get('hf'), 40)} from {site}" if t.get("hf") else f"rescue a citizen from {site}"
    elif goal == "recover_artifact":
        what = (f"recover {game_text(t.get('artifact'), 40)} from {site}" if t.get("artifact")
                else f"recover a stolen artifact from {site}")
    else:
        what = f"{MISSION_WORDS.get(goal, goal)} {site}"
    if t.get("civ"):
        what += f" ({game_text(t.get('civ'), 40)})"
    if _int(t.get("dist")) is not None:
        what += f", {t['dist']} away"
    return what


# the goal buttons on DF's New mission panel (lua/ai-mission-send.lua GOALS)
# ((0.105.47) the site invasions share one button, Attack, found by its word)
_GOAL_BUTTON = {"rescue": "Rescue", "recover_artifact": "Recover", "explore": "Attack", "raid": "Attack",
                "pillage": "Attack", "tribute": "Attack", "conquer": "Attack", "make_contact": "Diplomacy"}


# --- (0.105.47, J17) the raid policy's words; the raid party's pets --------------------

def _raid_notes(s: dict, cfg: dict, notes: list, memory=None) -> None:
    """No mission to go: why no raid (the policy's own words, two at most)."""
    from planner_raids import raid_choice
    _, words = raid_choice(s, cfg, memory)
    for w in words[:2]:
        notes.append(f"raids: {w}")


def _too_strong_note(s: dict, cfg: dict, notes: list, memory=None) -> None:
    """(0.112) Nothing to go for, and a citizen is held where the squads free to go would not clearly win: said."""
    from planner_mission_outcomes import beats
    held = [t for t in _l(_m(s).get("targets")) if isinstance(t, dict) and t.get("goal") == "rescue"]
    squads = sendable_squads(s, cfg)[0] if held else []
    if squads:
        for t in held:
            if not beats(s, t, squads, cfg, memory):
                notes.append(f"a mission would {_target_words(t)}, but the squads free to go don't clearly beat those who "
                             "live there: it waits for more or better soldiers")
                return


def _pets_release(s: dict, squads: list, what: str, proposals: list, notes: list) -> bool:
    """True when the soldiers' pets held in the AI's own zones are let out
    first (the send waits a cycle)."""
    from planner_raids import releasable_pets, pet_words
    pets = releasable_pets(s, [q["id"] for q in squads])
    if not pets:
        return False
    if not any(p.action.get("type") == "mission_pets" for p in proposals):
        proposals.append(Proposal("mission_pets", {"type": "mission_pets", "op": "release",
                                                   "pet_ids": [p["pet_id"] for p in pets[:12]]},
                                  f"a mission to {what}: {len(pets)} soldier(s)' pet(s) held at home would hold them "
                                  f"at the map edge (unit {pets[0].get('unit_id')}: {pet_words(pets[0])}): let them "
                                  "out of the AI's zone for the trip, put back once home", 6))
    return True


def _pet_swap(s: dict, cfg: dict, rules: dict, what: str, proposals: list, notes: list) -> bool:
    """No squad can go only because a soldier's pet is held where the AI
    can't let it out (a cage, a chain, the player's zone): that soldier
    swapped out (squad_swap, never for another soldier whose pet is held).
    True when proposed or said."""
    from planner_raids import stuck_pets, pet_words
    if not sendable_squads(s, cfg, ignore_pets=True)[0]:
        return False
    mil = _d(s.get("military"))
    ids = [q["id"] for q in _l(mil.get("squads")) if isinstance(q, dict) and q.get("id") is not None]
    stuck = [p for p in stuck_pets(s, ids) if _int(p.get("unit_id")) is not None]
    if not stuck:
        return False
    p = stuck[0]
    if not rules.get("fill_squads", True) or any(x.action.get("type") == "squad_swap" for x in proposals):
        notes.append(f"a mission could {what}, but soldier {p.get('unit_id')}'s pet is held where the AI can't let "
                     f"it out ({pet_words(p)}): the squad stays home")
        return True
    owners = sorted({x["unit_id"] for x in _l(_d(_d(s.get("missions")).get("pets")).get("held"))
                     if isinstance(x, dict) and _int(x.get("unit_id")) is not None})
    from planner_killers import held_killer_ids     # (0.105.97) never a held killer drafted in his place
    _held = held_killer_ids(s)
    owners = sorted(_held) + [o for o in owners if o not in _held]
    proposals.append(Proposal("mission_pets", {"type": "squad_swap", "unit_id": p["unit_id"], "avoid": owners[:40]},
                              f"a mission could {what}, but soldier {p['unit_id']}'s pet is held where the AI can't "
                              f"let it out ({pet_words(p)}) and would hold the squad at the map edge: swap the soldier "
                              "out for one without such a pet", 6))
    return True


def _pets_restore_rule(s: dict, cfg: dict, proposals: list, notes: list) -> None:
    """The pets let out for a mission put back in their zone once they and
    their owners are home, no mission of the fort is out and no send is
    under way."""
    from planner_raids import restore_due
    due = restore_due(s, cfg)
    if not due or _fort_missions_out(s):
        return
    send = _d(_m(s).get("send"))
    if _d(send.get("running")):
        return
    for o in list(_d(send.get("last_by_goal")).values()):
        t = _int(_d(o).get("tick"))
        if _d(o).get("result") == "sent" and t is not None and 0 <= abs_tick(s) - t < cfg["mission_sent_wait_ticks"]:
            return
    proposals.append(Proposal("mission_pets", {"type": "mission_pets", "op": "restore"},
                              f"{len(due)} pet(s) let out for a mission are home again: put them back in their "
                              "pasture", 3))


def _mission_rule(s: dict, cfg: dict, proposals: list, notes: list, memory=None) -> None:
    """(0.105.39) The best mission the Rules allow, once nothing else is out,
    no threat or siege is near and enough soldiers beyond the reserve are
    free. Sent by the World screen when `send_missions` is on and the goal's
    buttons were shown, else named for the player."""
    ms = _m(s)
    left_open_needs_you(s, notes)
    opts_rule(s, cfg, proposals, memory)                       # (0.106) the sender's switches as the config has them
    _mission_way_rule(s, cfg, proposals, notes, memory)     # (0.105.47) a set-up mission shut in
    _pets_restore_rule(s, cfg, proposals, notes)             # (0.105.47, J17) pets let out, put back
    # (0.105.47, J17) the raid policy's own sites count as something to go for
    if (not isinstance(ms.get("targets"), list) or not ms["targets"]) and not _l(_d(ms.get("raid_sites")).get("rows")):
        return                       # nothing to go for (or an older bridge): silent
    rules = player_rules(s)
    if not allowed_goals(s):
        return                       # the switch is off
    out = _fort_missions_out(s)
    if out:
        c = out[0]
        dw = departure_words(s, c, cfg)          # (0.105.47) set up but not yet left
        notes.append(f"a mission is out ({game_text(c.get('goal') or 'a squad', 20).lower()}"
                     + (f" to {game_text(c.get('site'), 40)}" if c.get("site") else "")
                     + (", on the way home" if c.get("returning") else "")
                     + (f", {dw}" if dw else "") + "): one mission at a time")
        return
    send = _d(ms.get("send"))
    if _d(send.get("running")):
        notes.append(f"the World screen is being driven (step {game_text(_d(send['running']).get('step'), 20)}): "
                     "a mission waits, one at a time")
        return
    if any(p.action.get("type") in ("send_mission", "send_envoy") for p in proposals):
        return                       # the messenger goes first this cycle (0.112: on his other errands too; 25 Dec,
        #                              a raid and "improve trade" in one cycle: "a mission is being sent already")
    if first_contact_waits(s, memory, cfg):
        notes.append("missions wait: one messenger must first go out and come home (Make contact), so the World "
                     "screen's sending is known to work; the soldiers stay home")
        return
    target, stopped = mission_target(s, cfg, memory)
    if stopped:
        _stopped_needs_you(s, stopped[0], cfg, notes)
    if target is None and "raid" in allowed_goals(s):
        _raid_notes(s, cfg, notes, memory)
    if target is None:
        if stopped:
            g = stopped[0]
            if interrupted(_stopped(s, g, cfg)):
                notes.append(f"a mission to {MISSION_WORDS.get(g, g)} waits: the last try was interrupted by the "
                             f"player; {retry_words(_stopped(s, g, cfg), cfg['mission_retry_ticks'])}")
            elif click_missed(_stopped(s, g, cfg)):        # (r12 v6)
                why = ("the goal's button wasn't read on New mission"
                       if _d(_stopped(s, g, cfg)).get("reason") == "goal_unread" else
                       "DF didn't take the AI's click on the site on the World screen")
                notes.append(f"a mission to {MISSION_WORDS.get(g, g)} waits: {why}; "
                             f"{retry_words(_stopped(s, g, cfg), cfg['mission_retry_ticks'])}")
            else:
                st = _stopped(s, g, cfg)
                notes.append(f"a mission to {MISSION_WORDS.get(g, g)} waits: the last try stopped at a World-screen step "
                             + (f"({game_text(_d(st).get('step'), 20)}: {game_text(_d(st).get('why') or _d(st).get('reason'), 100)}); "
                                f"{retry_words(st, cfg['mission_retry_ticks'])}" if on("missions_retry", cfg)
                                else "nobody has recorded; tried again in a year"))
        _too_strong_note(s, cfg, notes, memory)
        return
    what = _target_words(target)
    unread = _unread_danger(s)
    if unread:
        notes.append(f"a mission could {what}, but {unread} couldn't be read, so whether a threat is near isn't "
                     "known (the soldiers stay home)")
        return
    held = alarm_held(s, memory, cfg)
    if (reachable_threats(s, _traits(s), cfg) or any(_d(e).get("active") for e in _l(_d(s.get("world")).get("sieges")))
            or _d(s.get("world")).get("active_no_civ") is True      # (inbox2) refused by the bridge otherwise
            or s.get("civ_alert") is True or held):
        notes.append(f"a mission could {what}, but not while a threat is near (the soldiers stay home)"
                     + (f": {held}" if held else ""))
        return
    squads, sent, reserve = sendable_squads(s, cfg)
    if not squads:
        if _pet_swap(s, cfg, rules, what, proposals, notes):
            return
        notes.append(f"a mission could {what}, but too few soldiers are free beyond the {reserve} who stay home "
                     f"(at least {cfg['mission_min_soldiers']} in whole squads, home, armed, without orders"
                     + ("; never more than a third of the army away" if on("missions_away_cap", cfg) else "") + ")")
        return
    if on("missions_party_on", cfg):                   # (0.111) as many as it needs, no recruits, no remnants
        from planner_missions_party import at_home, party
        squads = party(s, cfg, target, squads, memory)
        sent = sum(max(0, (_int(q.get("members")) or 0) - (_int(_d(_away_squads(s).get(q["id"])).get("gone")) or 0)) for q in squads)
        reserve = at_home(s, sent)                     # (in the words below: who stays, not the least that must)
        if sent < cfg["mission_min_soldiers"]:
            notes.append(f"a mission could {what}, but the squads free to go are recruits, or too few or weak for it: they stay home")
            return
    names = ", ".join(game_text(q.get("name") or f"squad {q.get('id')}", 30) for q in squads[:4]) \
        + (f" and {len(squads) - 4} more" if len(squads) > 4 else "")
    goal = target["goal"]
    g = _d(_d(send.get("goals")).get(goal))
    if rules["send_missions"] and g.get("button") is True:
        last = last_of_goal(send, goal)
        lt = _int(last.get("tick"))
        if (last.get("result") == "sent" and lt is not None
                and 0 <= abs_tick(s) - lt < cfg["mission_sent_wait_ticks"]):
            return                   # sent lately: its controller shows in `missions` soon
        # (0.105.48, K9) the World button shown (this save or any on this PC):
        # without it the bridge refuses every send (needs_button), so nothing is
        # proposed and no pet is let out for a send that can't start
        if "World" not in set(str(b) for b in _l(send.get("buttons"))):
            notes.append(f"a mission could {what}: {names} ({sent} soldiers, {reserve} stay home) are free to go, "
                         "but the AI hasn't been shown DF's World button yet")
            ask_player(notes, f"missions (13b): to {what}, the AI needs DF's World button shown once (the mouse "
                              "on it and python brain\\probe_missions.py --here World); meanwhile "
                              f"{names} stay home and the AI names the target in its notes")
            return
        # (0.105.47) every member of the squads going must be able to walk out
        wo_sq = _d(_d(ms.get("way_out")).get("squads"))
        blocked = sum(_int(wo_sq.get(str(q["id"]))) or 0 for q in squads)
        if not way_out_gate(s, cfg, blocked, f"a mission to {what}", f"{goal} {target['site_id']}",
                            proposals, notes, memory):
            return
        # (0.105.47, J17) a soldier's pet held in the AI's own zone: let out first
        if _pets_release(s, squads, what, proposals, notes):
            return
        action = {"type": "send_mission", "goal": goal, "site_id": target["site_id"],
                  "squad_ids": [q["id"] for q in squads]}
        for k in ("hf_id", "artifact_id"):
            if _int(target.get(k)) is not None:
                action[k] = target[k]
        if goal in OFFENSIVE_GOALS and target.get("policy"):
            action["policy"] = target["policy"]      # (0.105.47, J17) why the bridge may let it go
            if goal == "raid" and on("missions_or_explore_on", cfg) and "explore" in allowed_goals(s):
                action["or_explore"] = True          # (0.113) no civilized soul there: explored on the same visit
        proposals.append(Proposal("mission", action,
                                  f"send {names} ({sent} soldiers; {reserve} stay home) to {what}, by the World "
                                  "screen" + (f": {target['why']}" if target.get("why") else ""), 7))
        return
    button = _GOAL_BUTTON.get(goal, goal.title())
    if target.get("why"):
        what = f"{what} ({target['why']})"
    notes.append(f"a mission could {what}: {names} ({sent} soldiers, {reserve} stay home) are free to go; "
                 + (f"the AI doesn't send it ({SEND_SWITCH} is off)" if not rules["send_missions"]
                    else f"the AI hasn't been shown this mission's World-screen button ({button}) yet"))
    if rules["send_missions"]:
        # (0.105.39 review) the button not shown: the probe command for it, the target and the squads
        ask_player(notes, f"missions (13b): to {what}, the AI needs DF's {button} button shown once: with a site's "
                          f"New mission showing, the mouse on {button} and python brain\\probe_missions.py --here "
                          f"{button}; meanwhile {names} stay home and the AI names the target in its notes")
    else:
        ask_player(notes, f"missions (13b): to {what}, send {names} by hand (or turn on {SEND_SWITCH}) while "
                          "python brain\\probe_missions.py --watch runs, so the AI can learn the last steps; "
                          "meanwhile the AI names the target and the squads free to go in its notes, and keeps the "
                          "soldiers home")
