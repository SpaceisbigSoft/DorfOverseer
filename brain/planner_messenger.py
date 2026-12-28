"""(0.106, phase 13b) The World-screen sender's outcomes and the messenger's trips.

The 5 Dec run: 31 runs, none sent. 29 stopped on Mission details, each left an
empty army controller, and the second one of Make contact's blocked the
messenger for good ("a Diplomacy mission is out", 94 of 124 reports). So:

  * is_leftover(): a controller with no squads, no messenger and no army is
    nobody's mission, whatever run left it (the counts read, not assumed);
  * screen_wait(): a run that stopped for a screen reason is tried again by
    itself, RETRY_DAYS apart by its stops in a row; nothing for the player;
  * proven(): one messenger (or mission) went out and came home. Until then
    only Make contact is sent (missions_contact_first);
  * envoy_plan(): 53.13's other errands (open or improve trade, make peace),
    behind missions_other_goals, off by default, and only once proven.

Moved here from planner_missions (its size): send_steps, note_send_runs,
note_messenger_trips. The config: brain/features/f_missions.py; without that
file, or with missions_on False, everything is as in 0.105.152.
"""

from __future__ import annotations

from digest import _d, _l, game_text
from planner_core import PLANNER_CONFIG, Proposal, TICKS_PER_DAY, abs_tick, player_rules
from util import int_or_none as _int

__all__ = ["on", "is_leftover", "riders", "screen_wait", "proven", "note_innocent_sites", "envoy_plan", "opts_rule",
           "send_steps", "note_send_runs", "note_messenger_trips", "RETRY_DAYS"]

TRACK_MAX = 10                       # trips followed at most (as planner_missions)
RETRY_DAYS = (1, 3, 7, 28, 84)       # after the 1st, 2nd, ... stop in a row of a goal
HOSTILE = ("TotalWar", "Skirmishing")
ENVOY_GOALS = ("improve_trade", "open_trade", "request_peace")


# (0.110) switches a config without them has off: older configs must behave as they did
OPT_IN = ("missions_turns_on", "missions_errands_on", "missions_away_ours_on", "missions_peace_envoy",
          "missions_outcomes_on", "missions_need_on", "missions_explore_folk_on", "missions_peace_any",
          "missions_or_explore_on")


def on(key: str, cfg=None) -> bool:
    """A switch of the missions feature: on only with missions_on, and only when the feature's config is loaded."""
    c = cfg if isinstance(cfg, dict) and "missions_on" in cfg else PLANNER_CONFIG
    return bool(c.get("missions_on")) and bool(c.get(key, key not in OPT_IN))


def other_goals_on(cfg=None) -> bool:
    """The messenger's errands besides Make contact: the old switch, or (0.110) the errands'."""
    return on("missions_other_goals", cfg) or on("missions_errands_on", cfg)


def riders(c: dict) -> int | None:
    """How many messengers a controller holds (the report's `epp`: a count, a list in old reports), None unread."""
    e = _d(c).get("epp")
    return len(e) if isinstance(e, list) else _int(e)


def is_leftover(c: dict) -> bool:
    """An empty controller a stopped run left: no squads, no messenger, no army.
    What wasn't read never counts as empty (`army_members` is only there when there are any,
    and `departed` False only when the armies were read and none is this one's)."""
    c = _d(c)
    return (c.get("squads") == [] and riders(c) == 0 and _int(c.get("away")) == 0
            and not (_int(c.get("army_members")) or 0) and c.get("departed") is False)


def not_out(c: dict, left: set, cfg=None) -> bool:
    """A Diplomacy controller that is no mission out: a leftover, one home again
    (note_messenger_trips marks it), or one DF never sent in missions_stale_days."""
    if not on("missions_leftovers", cfg):
        return c.get("id") in left
    if is_leftover(c) or c.get("home") is True:
        return True
    return c.get("departed") is False and c.get("stale") is True


def _home_hf(s: dict) -> int | None:
    """The figure holding the messenger's post, read alive and on the map; else None."""
    m = _d(_d(s.get("missions")).get("messenger"))
    if m.get("away") or m.get("stale") or m.get("unknown") or _int(m.get("holder_unit")) is None:
        return None
    return _int(m.get("holder_hf"))


def screen_wait(last: dict) -> int:
    """Ticks until a stopped run's goal is tried again, by its stops in a row."""
    n = max(1, _int(_d(last).get("stops")) or 1)
    return RETRY_DAYS[min(n, len(RETRY_DAYS)) - 1] * TICKS_PER_DAY


def proven(memory) -> bool:
    seen = getattr(memory, "missions_seen", None) if memory is not None else None
    return isinstance(seen, dict) and _int(seen.get("proven")) is not None


def first_contact_waits(s: dict, memory, cfg=None) -> bool:
    """(0.118v) The squads stay home until a messenger has been out and home, but not for ever: a fort without the post, with
    nobody to reach or with the messenger switched off never sent a soldier. A year after the first look, as initial_pending."""
    if not on("missions_contact_first", cfg) or proven(memory):
        return False
    from planner_contact import contact_book
    rules = player_rules(s)
    if not (rules["make_contact"] and rules["send_messenger"]):
        return False
    first = _int(contact_book(memory).get("first_look"))
    return first is None or abs_tick(s) - first < int(_d(cfg).get("contact_initial_wait_days", 336)) * TICKS_PER_DAY


def mark_controllers(s: dict, memory, cfg=None) -> None:
    """The report's Diplomacy controllers marked `home` (followed out and back)
    or `stale` (set up and never sent), for _messenger_out's callers."""
    seen = _d(getattr(memory, "missions_seen", None))
    days = int(_d(cfg).get("missions_stale_days", 84))
    now = abs_tick(s)
    last = _d(_d(_d(_d(s.get("missions")).get("send")).get("last_by_goal")).get("make_contact"))
    if last.get("data_lost") is True and isinstance(getattr(memory, "missions_seen", None), dict):
        memory.missions_seen["data_failed"] = True             # (0.107) DF took him off again: the boxes from now on
    for c in _l(_d(s.get("missions")).get("controllers")):
        if not isinstance(c, dict) or c.get("goal") != "DIPLOMACY":
            continue
        if c.get("id") in _l(seen.get("trips_home")):
            c["home"] = True
        since = _d(c.get("since"))
        if c.get("departed") is False and isinstance(since.get("year"), int) and isinstance(since.get("tick"), int):
            from planner_core import TICKS_PER_YEAR
            if now - (since["year"] * TICKS_PER_YEAR + since["tick"]) >= days * TICKS_PER_DAY:
                c["stale"] = True
                if last.get("sent_ac") == c.get("id") and any(_d(t).get("by") == "data" for t in _l(last.get("tick_by"))) \
                        and isinstance(getattr(memory, "missions_seen", None), dict):
                    memory.missions_seen["data_failed"] = True     # (0.107) written on, never sent by DF: the boxes next time


def note_innocent_sites(s: dict, memory) -> None:
    """The contact book gives up on a site after 3 stopped runs; a run that
    stopped on Mission details says nothing about the site: the book's entry open again."""
    from planner_contact import contact_book
    from planner_missions import last_of_goal
    last = last_of_goal(_d(_d(s.get("missions")).get("send")), "make_contact")
    if last.get("step") not in ("goal", "make_contact", "messenger", "confirm") or last.get("result") == "sent":
        return
    e = _d(contact_book(memory)["sites"].get(str(last.get("site_id"))))
    if e.get("st") == "failed" and str(e.get("why") or "").startswith("gave up after"):
        e["st"], e["tries"] = "tried", 0


def opts_rule(s: dict, cfg: dict, proposals: list, memory=None) -> None:
    """The bridge's sender switches (row_ticks, other_goals) set to the config's, when they differ."""
    if "missions_on" not in PLANNER_CONFIG:
        return                       # the feature isn't loaded: nothing to say
    send = _d(_d(s.get("missions")).get("send"))
    want = {"row_ticks": on("missions_rows", cfg), "other_goals": other_goals_on(cfg)}
    if "errands" in send:            # (0.110) a bridge that knows DF's lists of the missing and of artifacts
        want["errands"] = on("missions_errands_on", cfg)
    if "data_tick" in send:          # (0.107) a bridge that can write the messenger on his mission
        want["data_tick"] = on("missions_data", cfg) and not _d(getattr(memory, "missions_seen", None)).get("data_failed")
    if any(isinstance(send.get(k), bool) and send[k] != v for k, v in want.items()):
        proposals.append(Proposal("mission_opts", {"type": "mission_opts", **want},
                                  "the World-screen sender's switches set as the config has them", 3))


def envoy_plan(s: dict, memory, cfg: dict) -> dict | None:
    """{goal, site, why} for a messenger with nobody left to make contact with,
    or None: only with missions_other_goals, once a messenger has come home, one
    a missions_other_days. Trade with a people at peace first, then peace with
    an enemy (never an aggressive fort's, nor when the Rules refuse peace)."""
    if not other_goals_on(cfg) or not proven(memory):
        return None
    errands = on("missions_errands_on", cfg)
    ms = _d(s.get("missions"))
    by = _d(_d(ms.get("send")).get("last_by_goal"))
    now = abs_tick(s)
    import planner_peoples as peoples               # (0.111) the errands in turn, by people
    wait = peoples.errand_gap(cfg, int(cfg.get("missions_other_days", 168)), memory) * TICKS_PER_DAY
    from planner_missions import _stopped, unavailable_sites, unreachable_sites
    from planner_raids import raid_stance
    asked = on("missions_peace_envoy", cfg) and on("missions_peace_any", cfg)
    for g in ("request_peace",) if asked else ENVOY_GOALS:
        t = _int(_d(by.get(g)).get("tick"))
        if _d(by.get(g)).get("result") == "sent" and t is not None and 0 <= now - t < wait:
            return None
        # (0.110) one that DF said no to, or that stopped: one try a month, not a site a cycle
        if errands and t is not None and 0 <= now - t < int(cfg.get("missions_envoy_try_days", 28)) * TICKS_PER_DAY:
            return None
    gone = unreachable_sites(s, memory, cfg)
    traders = _d(_d(_d(getattr(memory, "missions_seen", None)).get("raids")).get("traders"))
    rows = [x for x in _l(_d(ms.get("sites")).get("nearest"))
            if isinstance(x, dict) and _int(x.get("id")) is not None and x["id"] not in gone and not x.get("inaccessible")]
    if errands:                      # (0.110) the peoples' own towns too: the nearest sites are mostly monuments
        have = {x["id"] for x in rows}
        rows += [{"id": r["site_id"], "name": r.get("site"), "dist": r.get("dist"), "owner_civ": r.get("civ_id"),
                  "relation": r.get("relation"), "type": r.get("type")}
                 for r in _l(_d(ms.get("raid_sites")).get("rows"))
                 if isinstance(r, dict) and _int(r.get("site_id")) is not None and r.get("owner_kind") == "SiteGovernment"
                 and r["site_id"] not in gone and r["site_id"] not in have]
        rows = [x for x in rows if x.get("type") != "Monument"]
        if on("missions_peace_envoy", cfg):          # (0.112) an enemy's camp holds no "site government": he was never found
            have = {x["id"] for x in rows}
            rows += [{"id": r["site_id"], "name": r.get("site"), "dist": r.get("dist"), "owner_civ": r.get("civ_id"),
                      "relation": r.get("relation"), "type": r.get("type")}
                     for r in _l(_d(ms.get("raid_sites")).get("rows"))
                     if isinstance(r, dict) and _int(r.get("site_id")) is not None and r.get("relation") in HOSTILE
                     and _int(r.get("civ_id")) is not None and r["site_id"] not in gone and r["site_id"] not in have]
    from planner_trade_feel import home_rows          # (0.118) the fort's own people's halls, on trial
    rows += [x for x in home_rows(s, cfg) if x["id"] not in gone and x["id"] not in {y["id"] for y in rows}]
    rows.sort(key=lambda x: (_int(x.get("dist")) if _int(x.get("dist")) is not None else 999, x["id"]))
    # (0.110) nobody has seen what an enemy does with an envoy: by the errands' switch alone, trade only
    peace_ok = asked or ((on("missions_other_goals", cfg) or on("missions_peace_envoy", cfg)) and raid_stance(s, cfg)[0] != "aggressive" and player_rules(s)["peace"] != "refuse")
    if asked:                        # (0.112) the bench's scene: this errand and no other
        no = unavailable_sites(s, "request_peace", memory, cfg)
        x = next((x for x in rows if x.get("relation") in HOSTILE and x["id"] not in no), None)
        return None if x is None or _stopped(s, "request_peace", cfg) else \
            {"goal": "request_peace", "site": x, "why": "at war with the fort: an offer of peace"}
    if peoples.on(cfg):
        return peoples.errand(s, memory, cfg, rows, lambda g: None if _stopped(s, g, cfg) else unavailable_sites(s, g, memory, cfg),
                              peace_ok, traders)
    for g in ENVOY_GOALS:
        if _stopped(s, g, cfg):
            continue
        no = unavailable_sites(s, g, memory, cfg)
        for x in rows:
            trades = str(x.get("owner_civ")) in traders
            fits = (x.get("relation") in HOSTILE and peace_ok if g == "request_peace"
                    else x.get("relation") == "Peace" and trades == (g == "improve_trade"))
            if fits and x["id"] not in no:
                why = {"request_peace": "at war with the fort: an offer of peace",
                       "improve_trade": "its caravans come here: ask for more trade",
                       "open_trade": "at peace, and no caravan of theirs has come: open trade"}[g]
                return {"goal": g, "site": x, "why": why}
    return None


# --- the runs and the trips -----------------------------------------------------------

def _q(v, n: int = 40) -> str:
    """Game text quoted as data: one line, cut short, in double quotes."""
    return '"' + game_text(v, n).replace('"', "'") + '"'


def send_steps(o: dict) -> list[str]:
    """(R29) A World-screen run's steps as words: "open ok", "site ok (2
    clicks)", "goal stop: not_found (...)" (the bridge's `results`)."""
    out = []
    for r in _l(_d(o).get("results"))[:12]:
        r = _d(r)
        w = f"{game_text(r.get('step') or '?', 16)} {game_text(r.get('result') or '?', 30)}"
        extra = []
        if _int(r.get("clicks")):
            extra.append(f"{_int(r.get('clicks'))} click(s)")
        if _int(r.get("tries")):
            extra.append(f"read {_int(r.get('tries'))} times")
        if extra:
            w += " (" + ", ".join(extra) + ")"
        if r.get("why") and str(r.get("result") or "").startswith("stop"):
            w += ": " + game_text(r.get("why"), 100)
        out.append(w)
    return out


def note_send_runs(s: dict, seen: dict, pending: list) -> list[str]:
    """(R29) Each World-screen run once, when its outcome first shows in the
    report (`missions.send.last_by_goal`, by its tick): a journal entry with
    the goal, the site, how it ended and each step's result, so a live run
    tells exactly where it stops. Returns notes."""
    send = _d(_d(s.get("missions")).get("send"))
    by = _d(send.get("last_by_goal")) or ({"_": send.get("last")} if _d(send.get("last")) else {})
    had = seen.get("send_seen")
    first = not isinstance(had, dict)
    if first:
        had = seen["send_seen"] = {}
    from planner_missions import MISSION_WORDS
    notes = []
    for g, o in by.items():
        o = _d(o)
        t = _int(o.get("tick"))
        goal = str(o.get("goal") or g)
        if t is None or had.get(goal) == t:
            continue
        had[goal] = t
        if first:
            continue                 # outcomes from before this memory: not journalled again
        steps = send_steps(o)
        e = {"event": "send", "goal": goal, "site": _q(o.get("site"), 40) if o.get("site") else None,
             "site_id": o.get("site_id"), "result": game_text(o.get("result") or "?", 12),
             "step": game_text(o.get("step"), 20) if o.get("step") else None,
             "reason": game_text(o.get("reason"), 20) if o.get("reason") else None,
             "why": game_text(o.get("why"), 160) if o.get("why") else None, "steps": steps}
        for k in ("popup", "popup_closed", "dismissed", "closed", "dump", "removed", "data_why", "confirm_by"):
            if o.get(k) is not None:
                e[k] = o[k] if isinstance(o[k], bool) else game_text(o[k], 20)
        pending.append(e)
        words = (f"World screen: {MISSION_WORDS.get(goal, goal)}"
                 + (f" {e['site']}" if e["site"] else "")
                 + (" set up (" if o.get("result") == "sent" else f" stopped at {e['step'] or '?'} (")
                 + ("; ".join(steps) or "no steps recorded") + ")")
        notes.append(words)
    return notes


ERRAND_WORDS = {"make_contact": "make contact", "open_trade": "open trade", "improve_trade": "ask for more trade", "request_peace": "offer peace"}


def _errand_of(send: dict, cid) -> str:
    """(0.112) What this messenger went for: the run that made his controller. Every trip was told as "make contact"."""
    for g, o in _d(send.get("last_by_goal")).items():
        if _int(_d(o).get("sent_ac")) is not None and str(o["sent_ac"]) == str(cid) and (_d(o).get("goal") or g) in ERRAND_WORDS:
            return str(_d(o).get("goal") or g)
    return "make_contact"


def note_messenger_trips(s: dict, seen: dict, pending: list, now: int, memory=None, cfg=None) -> list[str]:
    """(R29, Phase 13b's exit: a messenger appointed, sent and back) The
    fort's own Diplomacy controllers with a messenger on them (the report's
    `controllers`, `epp`, a count; not one a stopped run left behind) followed: an
    "out" entry when first seen, a "back" entry once it is gone from the
    world. Returns notes."""
    ms = _d(s.get("missions"))
    send = _d(ms.get("send"))
    left = set()
    for o in list(_d(send.get("last_by_goal")).values()) + [send.get("last")]:
        left |= {x for x in _l(_d(o).get("left_ids")) if _int(x) is not None}
    trips = seen.get("trips")
    if not isinstance(trips, dict):
        trips = seen["trips"] = {}
    if "missions" in _d(s.get("_errors")) or not isinstance(ms.get("controllers"), list):
        return []                    # the report couldn't be read: nothing judged gone
    notes = []
    current = {}
    for c in _l(ms.get("controllers")):
        c = _d(c)
        cid = _int(c.get("id"))
        if cid is None or c.get("goal") != "DIPLOMACY" or \
                (cid in left and not (riders(c) and c.get("departed") is True)):   # (a stopped run's: only if DF sent it)
            continue
        if not riders(c) and str(cid) not in trips:
            continue                 # no messenger on it (yet): not a trip
        current[str(cid)] = c
    for cid, c in current.items():
        if cid in trips or len(trips) >= TRACK_MAX or int(cid) in _l(seen.get("trips_home")):
            continue
        site = _q(c.get("site"), 40) if c.get("site") else None
        trips[cid] = {"site": site, "site_id": c.get("site_id"), "since": now,
                      "reports": _int(_d(ms.get("reports")).get("n")) or 0, "hf": _int(_d(ms.get("messenger")).get("holder_hf"))}
        seen["messenger_sent"] = (_int(seen.get("messenger_sent")) or 0) + 1
        goal = _errand_of(send, cid)
        if goal != "make_contact":
            trips[cid]["goal"] = goal
        from planner_mission_outcomes import set_out
        set_out(s, memory, trips[cid], [], cfg)
        pending.append({"event": "out", "goal": goal, "site": site, "site_id": c.get("site_id"),
                        "messenger": True})
        notes.append(f"the messenger set off to {ERRAND_WORDS.get(goal, 'make contact')}" + (f" with {site}" if site else ""))
    home_hf = _home_hf(s)            # a controller gone alone is no proof: he may have died out there
    for cid in list(trips):
        c = current.get(cid)
        if c is not None:
            if c.get("returning"):
                trips[cid]["returning"] = True
            if c.get("departed") is True:
                trips[cid]["departed"] = True
            # (0.106) DF may keep the controller listed: home once he had left and no army of his is out
            if not (trips[cid].get("departed") and c.get("departed") is False and home_hf is not None
                    and home_hf == trips[cid].get("hf")):
                continue
            home = seen.setdefault("trips_home", [])
            home.append(int(cid))
            del home[:-2 * TRACK_MAX]
        t = trips.pop(cid)
        if t.get("departed") and home_hf is not None and home_hf == t.get("hf"):
            seen["proven"] = now     # (0.106) gone and come back: the sender works
        seen["messenger_back"] = (_int(seen.get("messenger_back")) or 0) + 1
        days = max(0, (now - int(t.get("since") or now)) // TICKS_PER_DAY)
        goal = t.get("goal") or "make_contact"
        e = {"event": "back", "goal": goal, "site": t.get("site"), "site_id": t.get("site_id"), "messenger": True, "days": days}
        from planner_mission_outcomes import envoy_home
        more = envoy_home(s, memory, {**t, "goal": goal}, e, cfg)
        pending.append(e)
        notes.append(f"the messenger's mission to {ERRAND_WORDS.get(goal, 'make contact')}" + (f" with {t['site']}" if t.get("site") else "")
                     + f" is over after {days} day(s) (" + ("he is home" if c is not None else
                                                             "its controller gone from the world") + ")"
                     + "".join(f"; {w}" for w in more))
    return notes
