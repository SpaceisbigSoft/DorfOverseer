"""(0.110, split out of planner_missions) A mission's setting out: the wait for DF to send it, and the
way off the map (the AI's own gates)."""

from __future__ import annotations

from digest import _d, _l, game_text
from planner_core import PLANNER_CONFIG, Proposal, TICKS_PER_DAY, abs_tick, reachable_threats, _traits
from planner_missions_base import TRACK_MAX, _m, _seen, _unread_danger
from planner_threats import alarm_held
from util import int_or_none as _int


# --- (0.105.47) setting out: DF's business, watched ----------------------------------
# Live 14 Nov 17:07: a Make contact and a raid set up by hand had no army 15
# game-minutes later (the messenger on the map milling about, path goal
# MarauderMill). A run ends at "mission set up"; the missions report says
# per controller whether an army points at it (`departed`), when it was set
# up (`since`) and, until it leaves, who it waits on (`waiting`: path goal,
# job). The planner notes a mission that hasn't left after
# `mission_depart_wait_days`, and never sends a second one for it meanwhile
# (the controller counts as out: _fort_missions_out, _messenger_out).

def _age_days(s: dict, c: dict):
    since = _d(c.get("since"))
    if not isinstance(since.get("year"), int) or not isinstance(since.get("tick"), int):
        return None
    from planner_core import TICKS_PER_YEAR
    return max(0, (abs_tick(s) - (since["year"] * TICKS_PER_YEAR + since["tick"])) // TICKS_PER_DAY)


def _who_words(c: dict) -> str:
    parts = []
    for w in _l(c.get("waiting"))[:2]:
        w = _d(w)
        doing = w.get("job") or w.get("path_goal") or "nothing"
        pet = ""
        if isinstance(w.get("pet"), dict):          # (0.105.47, J17) the soldier waits for its pet
            from planner_raids import pet_words
            pet = f", waiting for {pet_words(w['pet'])}"
        parts.append(f"unit {w.get('unit_id')} {'on the map' if w.get('on_map') is not False else 'off the map'}, "
                     f"{game_text(str(doing), 24)}{pet}")
    return "; ".join(parts)


def departure_words(s: dict, c: dict, cfg: dict = PLANNER_CONFIG) -> str:
    """Words for a controller's setting out: "" once it left (or when the
    report can't say), else how long it has waited and, past the wait, who
    it waits on."""
    c = _d(c)
    if c.get("departed") is not False or c.get("left_once"):
        return ""
    days = _age_days(s, c)
    wait = cfg.get("mission_depart_wait_days", 14)
    if days is None or days < wait:
        return f"set up{f' {days} day(s) ago' if days is not None else ''}, not yet set out (DF sends it)"
    who = _who_words(c)
    return f"set up {days} days ago and still hasn't set out" + (f" ({who})" if who else "")


def _note_waiting(s: dict, seen: dict, c: dict, days: int) -> None:
    """(0.119) Where the messenger is and what he does, once a day while his mission waits: three missions of one messenger never
    left (Monastery 252 and 253), others waited 30 to 80 days, and no log told whether he ever walked towards the map's edge.
    28 Dec: 13 of the armies' 18 waited past day 14, 11 of them left in the end (20 to 73 days), 2 still waited; he works, eats and
    sleeps meanwhile, then is at the edge within a week;
    `ctl` tells whether DF has given him the mission by then (lua/ai-missions.lua unit_doing)."""
    w = _d((_l(c.get("waiting")) or [None])[0])
    said = _d(seen.get("wait_said"))
    if not w or said.get(str(c["id"])) == days:
        return
    seen["wait_said"] = dict([*((k, v) for k, v in said.items() if k != str(c["id"])), (str(c["id"]), days)][-20:])      # (several wait at once)
    seen.setdefault("journal", []).append(
        {"event": "waits", "messenger": True, "goal": "diplomacy", "site": game_text(c.get("site"), 40) if c.get("site") else None,
         "site_id": c.get("site_id"), "days": days, "way_blocked": c.get("way_blocked"),
         **{k: w.get(k) for k in ("unit_id", "on_map", "x", "y", "z", "job", "path_goal", "ctl", "squad", "acts") if w.get(k) is not None}})


def note_departures(s: dict, memory, cfg: dict = PLANNER_CONFIG) -> list:
    """The fort's missions the AI set up (the sender's `sent_ac`) and the
    ones followed: a note when an army first points at one (it set out),
    and once when one hasn't left after `mission_depart_wait_days`."""
    if memory is None:
        return []
    seen = _seen(memory)
    dep = seen.get("departed")
    if not isinstance(dep, dict):
        dep = seen["departed"] = {}
    late = seen.get("late_said")
    if not isinstance(late, list):
        late = seen["late_said"] = []
    ms = _m(s)
    send = _d(ms.get("send"))
    ours = {str(k) for k in _d(seen.get("out"))}
    for o in list(_d(send.get("last_by_goal")).values()) or [_d(send.get("last"))]:
        if _int(_d(o).get("sent_ac")) is not None:
            ours.add(str(o["sent_ac"]))
    notes = []
    for c in _l(ms.get("controllers")):
        if not isinstance(c, dict) or _int(c.get("id")) is None or str(c["id"]) not in ours:
            continue
        cid = str(c["id"])
        what = (f"{game_text(str(c.get('goal') or 'mission'), 20).lower()}"
                + (f" to {game_text(c.get('site'), 40)}" if c.get("site") else ""))
        if c.get("departed") is True and cid not in dep:
            dep[cid] = abs_tick(s)
            notes.append(f"the mission ({what}) set out: an army left for it")
        elif c.get("departed") is False and cid in dep:
            c["left_once"] = True                    # (0.118v) DF drops the army days before the mission: they have been and gone
        elif c.get("departed") is False:
            days = _age_days(s, c)
            if c.get("goal") == "DIPLOMACY" and days is not None and (days in (2, 7) or days >= cfg.get("mission_depart_wait_days", 14)) \
                    and not c.get("stale"):      # (days 2 and 7: those who leave at once, to compare)
                _note_waiting(s, seen, c, days)
            if cid in late:
                continue
            if days is not None and days >= cfg.get("mission_depart_wait_days", 14):
                late.append(cid)
                notes.append(f"the mission ({what}) {departure_words(s, c, cfg)}; the AI sends no second one meanwhile")
    for k in list(dep)[:-2 * TRACK_MAX]:
        del dep[k]
    del late[:-2 * TRACK_MAX]
    return notes


# --- (0.105.47, live 17:09) the way off the map -------------------------------------
# Neither mission set out: every way off the map was shut by the AI's own
# gates from the last run. Before a send, the travellers (the messenger,
# every member of the squads going) must be able to walk out (the report's
# `way_out`, lua/ai-mission-way.lua); if the AI's own gates hold the way
# shut and nothing threatens, one is opened (mission_way: open_entrance,
# then a day's hold against the watcher's pre-emptive shut) and the send
# waits a cycle; with danger about, the mission waits. A mission set up
# whose travellers still can't walk out after `mission_way_stuck_hours`
# gets the same opening, once.

def gate_danger(s: dict, cfg: dict, memory=None) -> str:
    """Why the gates stay shut ("" when nothing threatens): a threat that
    can reach the dwarves, a siege, the civilian alert, the alarm's hold."""
    if reachable_threats(s, _traits(s), cfg):
        return "a threat that can reach the dwarves"
    if int(_d(s.get("others_on_map")).get("threats_that_can_reach_dwarves") or 0) > 0:
        return "a threat that can reach the dwarves"
    if any(_d(e).get("active") for e in _l(_d(s.get("world")).get("sieges"))):
        return "a siege"
    if s.get("civ_alert") is True:
        return "the civilian alert"
    held = alarm_held(s, memory, cfg)
    if held:
        return f"the alarm ({held})"
    from planner_core import great_present
    if cfg.get("alarm_shutin_on", True) and great_present(s):       # (0.119 n5) the alarm may be down with one before the shut gates
        return "a great danger outside"
    if _unread_danger(s):
        return f"danger unknown ({_unread_danger(s)} unread)"
    return ""


def _way_open(s: dict, cfg: dict, blocked: int, what: str, key: str, proposals: list, notes: list,
              memory=None) -> None:
    """The opening (or why not) for `blocked` travellers who can't walk out."""
    # (0.105.47, J16) the whole fort sealed in: the way-out guard opens it
    # (planner_way_out, the one check), not a second opening here
    from planner_way_out import sealed
    if sealed(s) is True:
        notes.append(f"{what}: {blocked} traveller(s) can't walk off the map; the whole fort is sealed in, "
                     "and the way-out guard opens it: the mission goes once the walk map shows the way")
        return
    wo = _d(_m(s).get("way_out"))
    shut = [e for e in _l(wo.get("shut")) if isinstance(e, dict) and _int(e.get("id")) is not None]
    if not shut:
        notes.append(f"{what}: {blocked} traveller(s) can't walk off the map and none of the AI's gates holds "
                     "the way (a wall, a collapse or the player's own gate): the mission waits")
        return
    danger = gate_danger(s, cfg, memory)
    if danger:
        notes.append(f"the gates are shut for {danger}: the mission ({what}) waits")
        return
    if any(p.action.get("type") == "mission_way" for p in proposals):
        return
    # (0.105.47, 17:23) opened already (the gate's hold is on): a bridge waits
    # for its lever's pull and DF's walk map is redone; the send goes only
    # once a report shows the travellers' walk group joined the outside
    opening = [e for e in shut if e.get("held")]
    if opening:
        notes.append(f"{what}: the AI's gate at x{opening[0].get('x')} y{opening[0].get('y')} is being opened for "
                     "the travellers; the mission goes once the walk map shows them a way out")
        return
    e = shut[0]
    proposals.append(Proposal("mission_way", {"type": "mission_way", "id": e["id"], "mission": key[:40]},
                              f"{what}: {blocked} traveller(s) can't walk off the map, the AI's own "
                              f"{e.get('kind') or 'gate'} at x{e.get('x')} y{e.get('y')} holds the way shut and "
                              "nothing threatens: open it (held open a day; an enemy at the gate still shuts it)", 6))


def way_out_gate(s: dict, cfg: dict, blocked, what: str, key: str, proposals: list, notes: list,
                 memory=None) -> bool:
    """True when the send may go: the travellers can walk out (or the report
    can't say: the watcher looks again once it is set up). Else False, with
    the opening proposed or why it waits."""
    wo = _d(_m(s).get("way_out"))
    if not wo.get("known") or not blocked:
        return True
    _way_open(s, cfg, int(blocked), what, key, proposals, notes, memory)
    return False


def _mission_way_rule(s: dict, cfg: dict, proposals: list, notes: list, memory=None) -> None:
    """A mission set up (an AI one or one followed) that hasn't set out and
    whose waiting travellers can't walk out for `mission_way_stuck_hours`:
    the same opening, once per mission; after that a note."""
    if memory is None:
        return
    # read only (plan() never writes memory): note_missions books the
    # openings from the gate holds the report shows ("ac <id>")
    seen = getattr(memory, "missions_seen", None)
    tried = _l(_d(seen).get("way_opened")) if isinstance(seen, dict) else []
    ms = _m(s)
    hours = cfg.get("mission_way_stuck_hours", 6)
    for c in _l(ms.get("controllers")):
        c = _d(c)
        if c.get("departed") is not False or c.get("left_once") or not (_int(c.get("way_blocked")) or 0) > 0:
            continue
        days = _age_days(s, c)
        since = _d(c.get("since"))
        if days is None or not isinstance(since.get("tick"), int):
            continue
        from planner_core import TICKS_PER_YEAR
        age = abs_tick(s) - (since["year"] * TICKS_PER_YEAR + since["tick"])
        if age < hours * TICKS_PER_DAY // 24:
            continue
        what = (f"the mission ({game_text(str(c.get('goal') or 'mission'), 20).lower()}"
                + (f" to {game_text(c.get('site'), 40)}" if c.get("site") else "") + ")")
        cid = str(c.get("id"))
        if cid in tried:
            notes.append(f"{what} is set up but its travellers still can't walk off the map after the AI opened "
                         "a gate for them once: the AI leaves it (DF may send them another way)")
            continue
        _way_open(s, cfg, int(c["way_blocked"]), f"{what}, set up {age // (TICKS_PER_DAY // 24)} hour(s) ago,",
                  f"ac {cid}", proposals, notes, memory)
