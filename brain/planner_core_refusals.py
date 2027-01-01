"""planner_core_refusals: part of planner_core (split out of planner_core.py in r7, which re-exports
every name): the back-offs: refusals, labor caps, timeouts, full zones, loop limits and no-effect
holds."""

from __future__ import annotations
import json
from digest import _d, _l
from planner_config import PLANNER_CONFIG
from planner_core_base import EMERGENCY, TICKS_PER_DAY, TICKS_PER_YEAR, watch_since
from planner_backoff import (WAIT_BACKOFF_TYPES, WAIT_BACKOFF_MAX_DAYS, NO_EFFECT_COUNT,  # noqa: F401
                             NO_EFFECT_DROP, _no_effect_same, CARE_POST_MAX_DAYS, care_post,
                             care_cap_ticks)


# One back-off for everything the game refuses: the same action refused
# again waits twice as long each time (1 day, 2, 4 ... up to 4 weeks), and a
# success clears it. Responses to an attack never wait.
REFUSAL_FIRST_DAYS = 1
REFUSAL_MAX_DAYS = 84                # (the overnight run: a spot that never fits was asked about every 28 days)
REFUSAL_IDLE_DAYS = 336              # (0.104.138) refused as nothing to do (every chair paired, all water restricted)
REFUSAL_KEYS = ("type", "kind", "recipe", "job", "entrance_id", "project_id", "name", "squad_id",
                "lever_id", "target_id", "tool", "unit_id",      # (0.103.12) unit_id: one dwarf's refusal isn't another's
                "zone_id", "order_id", "location_id",            # (0.104.81) nor one zone's, order's or location's
                "building_id",                                   # (0.104.138) nor one workshop's feeder another's
                "accept",                                        # (0.105.9) declining isn't agreeing
                "pile_id",                                       # (0.105.41, item 2) nor one pile's barrows or link another's
                # (0.105.48, K6) nor one target's refusal another target's: a site, a
                # mission's goal, an item, a landmark, a stone, a metal, a district, a
                # library, an entrance or lever by "id", a group of units (lists sorted)
                "id", "ids", "units", "site_id", "goal", "item_id", "landmark_id", "stone", "metal",
                "district", "library",
                # (0.105.48, K3) a release isn't the confine of the same rule:
                # calm_burrow / calm_burrow release were one key, so the confine's
                # loop hold and refusals held the letting-out for weeks
                "release", "on",
                # (0.105.112 item7) nor one post's: the hospital's doctor given (location 3)
                # cleared the surgeon's back-off there, so "nobody free" for the surgeon began
                # again at a day (B, 24 Nov: staff refused 91 times in 12 h)
                "post",
                # (0.105.148 B3) an entrance by its spot ("x,y,z"): stamped on every action
                # with an entrance_id, and then the key in its place (refusal_key), since a
                # rescan numbers the entrances anew
                "entrance_spot")


def is_release(a) -> bool:
    """(0.105.48, K3) An action that only lets go (a burrow emptied, the
    alarm lowered, a keep-in or a lock lifted): {"release": true} or
    {"on": false}. Never loop-held."""
    a = _d(a)
    return a.get("release") is True or a.get("on") is False


# (v35 fix) labour rules that add dwarves every cooldown while their need
# lasts: each gives at most its config key's dwarves in a game year
LABOR_CAPS = {"care_feed": "care_feed_labor_cap", "care_clean": "care_clean_labor_cap",
              "care_diagnose": "care_diagnose_labor_cap", "ghost_mason": "ghost_mason_labor_cap",
              "waterworks_pump_labor": "pump_labor_cap"}


def labor_given(memory, rule: str, now: int) -> int:
    """(v35 fix) Dwarves the AI gave this rule's labour in the last game year."""
    rows = _l(_d(getattr(memory, "labor_given", None)).get(rule))
    return sum(int(r[1]) for r in rows if isinstance(r, list) and len(r) == 2 and isinstance(r[0], int)
               and isinstance(r[1], int) and 0 <= now - r[0] < TICKS_PER_YEAR)


def note_labor_given(memory, p, r: dict, now: int) -> None:
    """(v35 fix) A LABOR_CAPS rule's labour given: booked (the dwarves named,
    else the count asked). (0.105.36) An unknown answer (ok None: a timeout
    that may have gone through) books the count asked, to be safe against
    passing the yearly cap, as the cooldown does."""
    ok = _d(r).get("ok")
    if p.rule not in LABOR_CAPS or _d(p.action).get("type") != "assign_labor" or ok is False:
        return
    names = _d(r).get("assigned") if ok is True else None
    n = len(names) if isinstance(names, list) else int(_d(p.action).get("count") or 0)
    if n <= 0:
        return
    if not isinstance(getattr(memory, "labor_given", None), dict):
        memory.labor_given = {}
    rows = [x for x in _l(memory.labor_given.get(p.rule)) if isinstance(x, list) and len(x) == 2
            and isinstance(x[0], int) and 0 <= now - x[0] < TICKS_PER_YEAR]
    memory.labor_given[p.rule] = rows + [[now, n]]


# (v35 fix) actions whose "id" names one entrance: one entrance's refusal (the
# cavern seal, an enemy near it) isn't another's
REFUSAL_ID_TYPES = ("open_entrance",)
# (v35 fix) rules whose proposals for different entrances each keep their own
# cooldown (and may act for several entrances in one cycle)
PER_ID_COOLDOWN = {"stranded"}


def _key_value(v):
    """(0.105.48, K6) A refusal key's value: a list of ids in a stable order."""
    if isinstance(v, (list, tuple)):
        try:
            return sorted(v)
        except TypeError:
            return [str(x) for x in v]
    return v


def refusal_key(p: Proposal) -> str:
    a = _d(p.action)
    # (0.105.48, K6) "id" is in REFUSAL_KEYS for every action now (was only REFUSAL_ID_TYPES')
    # (r11 n1 fixes) one office's swap refused isn't another's, nor the interim's swap-out a better holder's
    keys = REFUSAL_KEYS + (("office", "interim_out") if p.rule == "office_swap" else ())
    keys += ("office",) if p.rule == "law_swap" else ()        # (0.105.99) the sheriff's refusal isn't the captain's
    keys += ("office",) if p.rule == "office_free" else ()     # (r14 m1) one stale post's refusal isn't another's
    # (0.106.2) "all restricted already" is said of that water: a later survey's other water is asked at
    # once, not a year on (fort B, 23 Dec: held 313 days while 16 new tiles by the ice lay open)
    # (0.107.3) nor of the ponds past its radius: the month's 60 tiles met is not the ice's 120
    keys += ("levels", "x", "y", "radius") if a.get("type") == "restrict_water" else ()
    # (0.109.2) nor the cistern's next step its shut, relink or retire
    keys += ("shut", "relink", "retire", "swim") if a.get("type") == "cistern_step" else ()
    keys += ("fix",) if a.get("type") == "dfhack_repair" else ()       # (0.113) a bucket fix refused is not the lost squad's
    if isinstance(a.get("entrance_spot"), str):                # (0.105.148 B3) the spot, not the renumbered id
        keys = tuple(k for k in keys if k != "entrance_id")
    # (0.107.1) the ice's rule and the month's ask the same thing of the same water: one record
    rule = "water_traffic" if a.get("type") == "restrict_water" else p.rule
    if a.get("type") == "restrict_water":       # (0.111) the fort's middle drifts by a tile or two: that is the same water
        a = {**a, **{k: a[k] // 8 for k in ("x", "y") if isinstance(a.get(k), int)}}
    return rule + ":" + json.dumps({k: _key_value(a.get(k)) for k in keys if k in a},
                                     sort_keys=True, default=str)


def cooldown_key(p: Proposal) -> str:
    """(v35 fix) The key of p's cooldown in memory.last_fired: its rule, or for
    a PER_ID_COOLDOWN rule's action on one entrance, the rule and that id."""
    a = _d(getattr(p, "action", None))
    if p.rule in PER_ID_COOLDOWN and a.get("id") is not None:
        return f"{p.rule}:{a['id']}"
    if p.rule == "office_swap" and a.get("office"):      # (r11 n1) a season per office
        return f"office_swap:{a['office']}"
    if p.rule == "law_swap" and a.get("office"):         # (0.105.99) one law office's swap, not the other's
        return f"law_swap:{a['office']}"
    if p.rule == "syndrome_clean" and a.get("dry_run"):   # (0.118y) its trial, which cleans nothing, held the first true clean a day
        return "syndrome_clean:trial"
    return p.rule


# (0.105.36) actions whose rule paces its own tries after a refusal: no
# refusal back-off on top (the shelter's "tried again in 1 day(s)" stretched
# to weeks under a siege: SHELTER_RETRY_*_DAYS is its pace)
# (0.105.114) moon_cell too: E, 25 Nov, its refusals held it "13 time(s) in a
# row; tries again in 308 day(s)" before a werepanther outbreak (it paces
# itself by DF's moon phase and moon_cell_cooldown_ticks)
OWN_PACE = {"setup_shelter", "moon_cell"}


def _refused_wait(memory: Memory, p: Proposal, now: int, bridge: str | None = None, state: dict | None = None) -> int | None:
    """Days left before a refused action may be tried again, or None. A
    refusal booked under another bridge version is tried again at once: new
    code may do what the old couldn't (0.81: squads refused for want of a
    captain's post waited up to 84 days after the bridge learned to add one)."""
    if p.rule in EMERGENCY or p.action.get("type") in OWN_PACE:
        return None
    r = _d((memory.refusals or {}).get(refusal_key(p)))
    from planner_landmark_report import saved_opening_search
    from planner_ready_bolts import is_readiness_wait
    if is_readiness_wait(p.action, r.get("why")) or saved_opening_search(p.action, r.get("why"), state):
        return None
    if bridge and r and r.get("v") != bridge:   # (refusals from before 0.81 carry no version: once more)
        return None
    until = r.get("until")
    if isinstance(until, int) and isinstance(r.get("at"), int) and care_post(p):
        # (item7) patients wait now: a day; (item20) or the real minutes booked with it (a fast fort)
        cap = r.get("care_cap") if isinstance(r.get("care_cap"), int) else CARE_POST_MAX_DAYS * TICKS_PER_DAY
        until = min(until, r["at"] + max(CARE_POST_MAX_DAYS * TICKS_PER_DAY, cap))
    if isinstance(until, int) and 0 <= now < until:
        from planner_backoff import REFUSAL_CHANGED_DAYS, refusal_facts      # (0.118y) local: this part's names are pinned
        if r.get("f") and isinstance(r.get("at"), int) and now - r["at"] >= REFUSAL_CHANGED_DAYS * TICKS_PER_DAY:
            facts = refusal_facts(p, state, r.get("why"))
            if any(k in facts and facts[k] != v for k, v in _d(r["f"]).items()):
                return None                     # (0.118y) the fort is another than the one that was refused
        return max(1, -(-(until - now) // TICKS_PER_DAY))
    return None


# (0.105.26) a search the bridge cut short (timed_out in its answer: no spot
# found in the time it had, not "there is none") is tried again in a day or
# two, with no back-off and no "could not be placed" in Needs you, this many
# times in a row; then it counts as a refusal (the cistern's always times out)
TIMEOUT_TRIES = 3


def timeout_streak(memory, key: str) -> int:
    """(0.105.26) How many searches in a row under this refusal key were cut
    short before this one."""
    return int(_d(_d(getattr(memory, "refusals", None)).get(key)).get("t") or 0)


def brief_timeout(memory, p: Proposal, r: dict) -> bool:
    """(0.105.26) A search cut short that is still to be tried again soon: not
    a lasting failure (see TIMEOUT_TRIES). (B6) Or a search going on
    (searching: see SEARCHING_TRIES)."""
    if r.get("ok") is False and r.get("searching") is True:
        from planner_entrance_spots import SEARCHING_TRIES
        return timeout_streak(memory, refusal_key(p)) + 1 < SEARCHING_TRIES
    return (r.get("ok") is False and bool(r.get("timed_out"))
            and timeout_streak(memory, refusal_key(p)) + 1 < TIMEOUT_TRIES)


# (item7) a zone with no free floor for a statue or other furniture: no
# place_in_zone there for ZONE_FULL_FIRST_DAYS, doubling each refusal in a
# row, at most ZONE_FULL_MAX_DAYS (B, 13 Nov: the tavern's zone 139 and the
# mayor's bedroom refused "no free floor in zone N" 33 times; the general
# back-off began again at a day with each new bridge version)
ZONE_FULL_FIRST_DAYS = 28
ZONE_FULL_MAX_DAYS = 336


def zone_full_days(memory, zone_id, now: int) -> int | None:
    """Days left before furniture is put into this zone again, or None."""
    rec = _d(_d(getattr(memory, "place_full", None)).get(str(zone_id)))
    until = rec.get("until")
    if isinstance(until, int) and 0 <= now < until and until - now <= ZONE_FULL_MAX_DAYS * TICKS_PER_DAY:
        return max(1, -(-(until - now) // TICKS_PER_DAY))
    return None


def note_zone_full(memory, p: Proposal, r: dict, now: int) -> None:
    """A place_in_zone answered: "no free floor" books the zone full (longer
    each time in a row); a placement there clears it."""
    a = _d(p.action)
    if a.get("type") != "place_in_zone" or a.get("zone_id") is None or a.get("dry_run"):
        return
    if not isinstance(getattr(memory, "place_full", None), dict):
        memory.place_full = {}
    k = str(a["zone_id"])
    if r.get("ok") is True:
        memory.place_full.pop(k, None)
        return
    if r.get("ok") is False and "no free floor" in str(r.get("error") or ""):
        n = int(_d(memory.place_full.get(k)).get("n") or 0) + 1
        days = min(ZONE_FULL_MAX_DAYS, ZONE_FULL_FIRST_DAYS * 2 ** (n - 1))
        memory.place_full[k] = {"n": n, "until": now + days * TICKS_PER_DAY, "at": now,
                                "what": str(a.get("what") or "")}
    for z in [z for z, v in memory.place_full.items()
              if not isinstance(v, dict) or not isinstance(v.get("until"), int)
              or not -ZONE_FULL_MAX_DAYS * TICKS_PER_DAY <= now - v["until"] < 2 * ZONE_FULL_MAX_DAYS * TICKS_PER_DAY]:
        memory.place_full.pop(z, None)


def note_refusal(memory: Memory, p: Proposal, r: dict, now: int, bridge: str | None = None,
                 state: dict | None = None) -> None:
    """Book a refusal (or clear the count after a success), with the bridge
    version that refused it. (item20) state: the fort's fps, for a care post's
    cap in real minutes."""
    if not isinstance(memory.refusals, dict):
        memory.refusals = {}
    key = refusal_key(p)
    if r.get("ok") is True and p.action.get("type") == "polish" and r.get("designated") == 0:
        r = {"ok": False, "error": r.get("note") or "nothing to smooth or engrave"}   # nothing done: back off
    try:                           # (F2b) every answer into the one attempt ledger (planner_attempts)
        from planner_attempts import record_attempt
        record_attempt(memory, p, r, now, state)
    except Exception:  # noqa: BLE001  (the ledger never stops the back-offs here)
        pass
    if r.get("ok") is True and p.action.get("type") == "restrict_water" and not r.get("dry_run"):
        # (0.107.1) every tile over that water is restricted now, just done or long since: rested
        from planner_upkeep import cfg_of
        rest = int(cfg_of(PLANNER_CONFIG, "upkeep_water_rest_days"))
        if rest > 0:
            memory.refusals[key] = {"n": 0, "at": now, "until": now + rest * TICKS_PER_DAY, "met": True,
                                    "why": "the tiles over that water are all restricted"}
            from planner_water_facts import open_water
            n_ = open_water(state)
            if n_ is not None:
                memory.refusals[key]["water"] = n_
            if bridge:
                memory.refusals[key]["v"] = str(bridge)
            return
    if r.get("ok") is True:
        # (0.104.138) a success halves the count rather than wiping it: one
        # success among many refusals began the back-off again at a day
        old = _d(memory.refusals.get(key))
        if int(old.get("n") or 0) >= 3:
            memory.refusals[key] = {k: v for k, v in dict(old, n=int(old["n"]) // 2, until=now).items()
                                    if k not in ("why", "t", "f")}
        else:
            memory.refusals.pop(key, None)
        return
    if r.get("ok") is not False or r.get("halted") or p.rule in EMERGENCY or p.action.get("type") in OWN_PACE:
        return                     # unknown, or stopped by the in-game halt: not the game saying no
    from planner_landmark_report import opening_search_reply
    if opening_search_reply(p.action, r):
        return                     # the next slice needs the checker state before it expires
    from planner_ready_bolts import is_readiness_wait
    if is_readiness_wait(p.action, r.get("error")):
        return                     # ready bolts pace their own readiness checks
    from planner_cistern_wait import cistern_never_waits
    if cistern_never_waits(p, r):  # (0.109.2) the cistern's floodgate not shut: asked again at once
        return
    if r.get("waiting") and p.action.get("type") in WAIT_BACKOFF_TYPES:
        # (item4) the same "wait" again and again: longer each time it comes
        # back word for word (counts too), the refusal count kept (an answer
        # to wait between two refusals no longer begins the back-off again)
        old = _d(memory.refusals.get(key))
        why = str(r.get("error") or "")[:120]
        w = int(old.get("w") or 0) + 1 if old.get("why") == why else 1
        from planner_backoff import WAIT_BACKOFF_CAPS
        days = min(WAIT_BACKOFF_CAPS.get(p.action.get("type"), WAIT_BACKOFF_MAX_DAYS), 2 * 2 ** (w - 1))
        memory.refusals[key] = {"n": int(old.get("n") or 0), "w": w, "until": now + days * TICKS_PER_DAY,
                                "at": now, "why": why}
        if bridge:
            memory.refusals[key]["v"] = str(bridge)
        return
    if r.get("waiting"):           # work under way (trees being felled): look again in 2 days, no back-off
        memory.refusals[key] = {"n": 0, "until": now + 2 * TICKS_PER_DAY, "at": now,
                                "why": str(r.get("error") or "")[:120]}
        if bridge:
            memory.refusals[key]["v"] = str(bridge)
        return
    old = _d(memory.refusals.get(key))
    if r.get("searching") is True:
        # (0.105.148 B6) the search walks on at each call: asked again soon, no back-off
        # (planner_entrance_spots: SEARCHING_TRIES in a row, then a refusal)
        from planner_entrance_spots import SEARCHING_TRIES, SEARCHING_WAIT_DAYS
        t = int(old.get("t") or 0) + 1
        if t < SEARCHING_TRIES:
            memory.refusals[key] = {"n": int(old.get("n") or 0), "t": t, "at": now,
                                    "until": now + SEARCHING_WAIT_DAYS * TICKS_PER_DAY,
                                    "why": ("search going on: " + str(r.get("error") or ""))[:120]}
            if bridge:
                memory.refusals[key]["v"] = str(bridge)
            return
    if r.get("timed_out"):
        # (0.105.26) a search cut short: again in a day or two, no back-off,
        # TIMEOUT_TRIES times in a row (one timed-out well search began an
        # 84-day back-off and said "no well could be placed")
        t = int(old.get("t") or 0) + 1
        if t < TIMEOUT_TRIES:
            memory.refusals[key] = {"n": int(old.get("n") or 0), "t": t, "at": now,
                                    "until": now + min(2, t) * TICKS_PER_DAY,
                                    "why": ("search cut short: " + str(r.get("error") or ""))[:120]}
            if bridge:
                memory.refusals[key]["v"] = str(bridge)
            return
    n = int(old.get("n") or 0) + 1
    from planner_attempts import other_fault
    if bridge and old.get("v") not in (None, str(bridge)) and other_fault(old.get("why"), r.get("error")):
        n = 1        # (0.111) another version's count of another fault (B, 25 Dec: 27 calls of a leash whose command failed
        #              in 0.109, then one "not known yet" at the load of 0.110: no leash for 84 days)
    days = min(REFUSAL_MAX_DAYS, REFUSAL_FIRST_DAYS * 2 ** (n - 1))
    if r.get("nothing_to_do") and p.action.get("type") == "well_safety":
        # (0.106.3) asked for only when the bridge lists something to do: "nothing to do" means the
        # watcher in the game was quicker, not that the goal is met for good (B, 23 Dec: one such
        # answer held every step of it, the wells' doors and their watcher, 336 days)
        days = min(days, 4)
    elif r.get("nothing_to_do"):
        days = REFUSAL_IDLE_DAYS   # (0.104.138) the goal is met: a year, not a loop
    if p.action.get("type") == "squad_release" and "longs to fight or train" in str(r.get("error") or ""):
        days = max(days, 56)       # (0.104.34) a need that lasts: Enxah asked 368 times, 10 dwarves, all refused
    ticks = days * TICKS_PER_DAY
    care_cap = None
    if care_post(p):
        # (item7) patients wait: a free dwarf is looked for once a game day; (item20) or once
        # REAL_CAP_MINUTES real minutes where a day is less (E, 25 Nov: 217 asks in 2.5 h)
        care_cap = care_cap_ticks(state, TICKS_PER_DAY)
        ticks = min(ticks, care_cap)
    memory.refusals[key] = {"n": n, "until": now + ticks, "at": now,
                            "why": str(r.get("error") or "")[:120]}
    from planner_backoff import REFUSAL_CHANGED_DAYS, refusal_facts
    if ticks > REFUSAL_CHANGED_DAYS * TICKS_PER_DAY and not r.get("nothing_to_do"):
        facts = refusal_facts(p, state, r.get("error"))
        if facts:
            memory.refusals[key]["f"] = facts
    if care_cap is not None and care_cap > CARE_POST_MAX_DAYS * TICKS_PER_DAY:
        memory.refusals[key]["care_cap"] = care_cap
    if r.get("timed_out") or r.get("searching") is True:
        memory.refusals[key]["t"] = int(old.get("t") or 0) + 1   # still cut short: the streak goes on
    if bridge:
        memory.refusals[key]["v"] = str(bridge)
    # forget refusals nothing has asked about for two months
    # (0.104.38) but not one still waiting out its back-off: a 56-84 day wait
    # was forgotten at 60 and began again at 1 day (feeder piles refused 120
    # times overnight, squad releases 78)
    # (item20) nor, for four times its last wait (at most a year), one that waited long: C, 25 Nov:
    # a storage level refused 6 times, its 32-day wait ended, and when it was asked again 113 days
    # after the last refusal the record was gone: the back-off began again at a day
    for k in [k for k, v in memory.refusals.items()
              if not isinstance(v, dict) or not isinstance(v.get("at"), int)
              or (now - v["at"] > 60 * TICKS_PER_DAY
                  and not (isinstance(v.get("until"), int)
                           and now < v["until"] + 30 * TICKS_PER_DAY)
                  and not (isinstance(v.get("until"), int)
                           and now - v["at"] <= min(TICKS_PER_YEAR, 4 * (v["until"] - v["at"]))))]:
        memory.refusals.pop(k, None)


# the same action (refusal_key) this many times in a game year looks like a
# loop (the soak run: 125 soap-maker levels, 184 meal orders): held a while.
# Rules that repeat by design aren't counted.
LOOP_LIMITS = {"start_project": 12, "place_surface": 12, "place_well": 12, "make_pasture": 20,
               "deep_depot": 12,                                # (0.105.23) the underground depot's road
               "dismiss_alerts": 400, "answer_petition": 400}   # (0.105.9) residency batches by the hundred
LOOP_LIMITS["break_fights"] = 400   # (0.105.47) now on every tantrum report too (harmless when nothing is wrong)
LOOP_LIMITS["fight_watch"] = 400    # (item1) armed again after every reload (harmless when armed)
# (0.110) looked over every arrivals_leash_refresh_days (3), 112 times a year: at 80 the work leash, and the burrow for birds
# with it, could not be drawn for 28 days
LOOP_LIMITS["arrivals_leash"] = 400
# (0.114) asked once a day by design, each order three times at most by its own count: at 80 a year fort B's needed jobs went
# unhurried for weeks (game 4: 21 holds in 180 days, the first 20 days in)
LOOP_LIMITS["orders_first"] = 400
# (0.118y) ...and three more that ask daily by design, each thing with its own pace and its own giving up (a patch five days,
# a haul that moves nothing left to the haulers): in 8 of the games of 27 Dec the 80 were used up within the year, and the
# hospital's goods, the kitchens' meals, stale digging and the rotting dead then lay for 28 days at a time
LOOP_LIMITS.update({"carry_first": 400, "dig_stale": 400, "bodies_clear": 400})
LOOP_LIMIT_DEFAULT = 80
LOOP_EXEMPT = {"entrances", "needs_trinkets", "trinket_orders", "excess_shops", "cistern", "call_trader", "open_trade",
               "trade_deal", "close_trade", "trade", "train", "water", "project"}


def _loop_count(memory: Memory, p: Proposal, now: int) -> int | None:
    """How often this action was done in the last game year, when that is
    over its limit and it was done again recently (else None)."""
    if p.rule in LOOP_EXEMPT or (p.rule in EMERGENCY and not getattr(p, "guard", False)):
        return None
    # (0.119 n5) nor a killer on the way to his cell: night of 29 Dec, two forts: 80 asks in a year and he walked free for 28 days each
    # time, 7 times over. What asks in vain is spaced out by the bridge itself (`idle`)
    if p.action.get("type") == "killer_cell" and PLANNER_CONFIG.get("cell_hold_on", True) is not False:
        return None
    if is_release(p.action):          # (0.105.48, K3) letting go is never a loop to hold
        return None
    log = (getattr(memory, "action_log", None) or {}).get(refusal_key(p)) or []
    recent = [t for t in log if isinstance(t, int) and 0 <= now - t < TICKS_PER_YEAR]
    limit = LOOP_LIMITS.get(str(p.action.get("type")), LOOP_LIMIT_DEFAULT)
    if len(recent) >= limit and recent and now - max(recent) < PLANNER_CONFIG["loop_hold_days"] * TICKS_PER_DAY:
        return len(recent)
    return None


# (0.105.24) Rules whose action can succeed without changing what asked for
# it: a crossbow made that never reaches the squad, a quiver handed out that
# the game takes back. Done no_effect_max times in a row for the very same
# reason (the same counts in its words), the rule waits no_effect_hold_days,
# then tries once more. C (2-5 Nov) ordered a crossbow every week for 35 game
# years, "4 crossbow soldiers and 3 with a crossbow" each time (962 orders);
# F gave the same one quiver 171 times ("1 without a quiver and 1 free").
NO_EFFECT_RULES = {"arms", "quivers", "gather_trim"}
NO_EFFECT_WHY = {"arms": "the crossbows made don't reach the crossbow squad (a hunter may take them, or the "
                         "uniform asks for another kind): look in the game",
                 "quivers": "the quiver handed out doesn't stay with the soldier (the game takes it back): "
                            "look in the game",
                 "gather_trim": "the cancelled plant-gathering jobs come back (a fruit-gathering zone makes them "
                                "again, or plants still marked): look in the game"}


def note_no_effect(memory: Memory, p: Proposal, ok, now: int) -> None:
    """(0.105.24) Count a done action of a NO_EFFECT_RULES rule: again for the
    same reason, or a new count."""
    if p.rule not in NO_EFFECT_RULES or ok is not True:
        return
    if not isinstance(getattr(memory, "no_effect", None), dict):
        memory.no_effect = {}
    k = refusal_key(p)
    old = _d(memory.no_effect.get(k))
    same = _no_effect_same(p, old)
    n = int(old.get("n") or 0) + 1 if same else 1
    memory.no_effect[k] = {"reason": p.reason, "n": n, "tick": now}
    if same:                       # (F2b) the last one done changed nothing: the ledger's "none"
        try:
            from planner_attempts import record_no_effect
            record_no_effect(memory, p, now)
        except Exception:  # noqa: BLE001
            pass
    if p.rule in NO_EFFECT_COUNT:     # (item4) the count the streak began with
        c = NO_EFFECT_COUNT[p.rule](p)
        memory.no_effect[k]["count"] = old.get("count") if same else c
    if len(memory.no_effect) > 40:
        for kk in sorted(memory.no_effect, key=lambda x: int(_d(memory.no_effect[x]).get("tick") or 0))[:-40]:
            del memory.no_effect[kk]


def no_effect_wait(memory: Memory, p: Proposal, now: int, cfg: dict = PLANNER_CONFIG) -> int | None:
    """(0.105.24) Days left to wait when this action was done no_effect_max
    times in a row for this same reason (else None)."""
    if p.rule not in NO_EFFECT_RULES:
        return None
    r = _d(_d(getattr(memory, "no_effect", None)).get(refusal_key(p)))
    most = cfg.get("no_effect_max", PLANNER_CONFIG["no_effect_max"])
    if not _no_effect_same(p, r) or int(r.get("n") or 0) < most or not isinstance(r.get("tick"), int):
        return None
    left = r["tick"] + cfg.get("no_effect_hold_days", PLANNER_CONFIG["no_effect_hold_days"]) * TICKS_PER_DAY - now
    return max(1, -(-left // TICKS_PER_DAY)) if 0 < left else None


def _stalled_days(memory: Memory, recipe: str, now: int) -> int | None:
    """Days the AI's longest-waiting order of this recipe has stood still (None: no
    unfinished AI order of it). More copies of an order that doesn't move only
    pile up (0.75 overnight prep: drink orders were placed and cancelled as stuck
    in turn, all evening)."""
    best = None
    for w in (getattr(memory, "order_watch", None) or {}).values():
        if (isinstance(w, dict) and w.get("by_ai") and str(w.get("what")) == recipe
                and isinstance(w.get("since"), int) and (w.get("left") or 0) > 0):
            days = max(0, (now - watch_since(w)) // TICKS_PER_DAY)
            best = days if best is None else max(best, days)
    return best
