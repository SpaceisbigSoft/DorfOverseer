"""(0.110, split out of planner_missions) The World-screen sender's stopped runs: what a stop means,
how long it blocks its goal, and the sites DF said no to."""

from __future__ import annotations

from digest import _d, _l, game_text
from planner_core import PLANNER_CONFIG, TICKS_PER_DAY, TICKS_PER_YEAR, abs_tick, ask_player
from planner_messenger import on, screen_wait
from planner_missions_base import MISSION_WORDS, _m, _seen
from util import int_or_none as _int


# --- the target ---------------------------------------------------------------------

def last_of_goal(send: dict, goal: str) -> dict:
    """(0.105.39 review) The sender's last run of this goal: `last_by_goal`
    (one outcome per goal, so a Make contact run never hides a stopped
    rescue); an older bridge's single `last` only when it is this goal's
    (no goal: make_contact). {} when there is none."""
    send = _d(send)
    by = send.get("last_by_goal")
    if isinstance(by, dict):
        return _d(by.get(goal))
    last = _d(send.get("last"))
    if (last.get("goal") or "make_contact") == goal:
        return last
    return {}


# (0.105.39 review 2) a run the player interrupted (took the game back, or it
# ran out of time / went stale): tried again after a day, not a year, and no
# "nobody recorded" Needs you
INTERRUPTED = ("player_busy", "timeout", "stale")


def interrupted(last: dict) -> bool:
    return _d(last).get("reason") in INTERRUPTED


def click_missed(last: dict) -> bool:
    """(r12, live 22 Nov) DF didn't take the AI's click on the site on the
    World screen (the bridge's 'click_missed'; or 0.105.68's surprise with
    the same words): tried again the next day, not in a year."""
    last = _d(last)
    # (0.105.74) the goal's word not read on New mission: the next day too
    if last.get("reason") in ("click_missed", "goal_unread"):
        return True
    why = str(last.get("why") or "")
    if (last.get("reason") == "unexpected" and last.get("step") == "site"
            and "still on world/NORMAL after the click (" in why and "miss " not in why):
        return True
    # (R29, live 25 Nov) past 3 a DF session the bridge books a miss as a
    # surprise ('unexpected' at the site, 'not_found' at the goal with
    # "(unread N"): no longer a year's block (every fort sat in one after its
    # 4th try), but a week's (stuck_retry_ticks)
    return stuck_click(last)


def stuck_click(last: dict) -> bool:
    """(R29) A missed click or unread goal past the bridge's 3 a DF session
    (its why says "(miss N this DF session)" / "(unread N ...)")."""
    last = _d(last)
    why = str(last.get("why") or "")
    if (last.get("step") == "site" and last.get("reason") == "unexpected" and "still on world/NORMAL after" in why
            and "(miss " in why):
        return True
    if last.get("step") == "goal" and last.get("reason") in ("not_found", "unexpected") and "(unread " in why:
        return True
    return False


STUCK_RETRY_DAYS = 7       # (R29) a click DF kept missing: tried again a week later


# (0.105.47) a run that stopped for a reason the AI handles itself, not a
# step nobody recorded: DF said the site is INACCESSIBLE (the site is
# dropped: unreachable_sites) or listed no messenger (the messenger rule
# appoints one): the goal isn't blocked and nothing waits for the player
# (r9) and DF's "not OKAY" for that goal at that site (NO_CIV, ALREADY_IN_CONTACT,
# OWN_CIV...: reason 'unavailable'): that goal skips that site (unavailable_sites)
# and tries the next, instead of the nearest site blocking the goal a year
SOFT_STOPS = ("inaccessible", "no_messenger", "unavailable", "not_offered", "not_listed", "other_site")   # (0.110) the last three


def retry_ticks(last: dict, year_ticks: int) -> int:
    """How long a stopped run blocks its goal: a day when the player
    interrupted it (or (0.105.47) DF listed no messenger), else `year_ticks`
    (a step nobody recorded, a surprise)."""
    if stuck_click(last):
        return min(year_ticks, STUCK_RETRY_DAYS * TICKS_PER_DAY)      # (R29)
    # (0.106 missions) a screen the AI couldn't read: tried again by itself, a day, then further apart
    if on("missions_retry") and not interrupted(last) and not click_missed(last) \
            and _d(last).get("reason") not in ("no_messenger", "not_recorded"):
        return min(year_ticks, screen_wait(last))
    return (TICKS_PER_DAY if interrupted(last) or click_missed(last) or _d(last).get("reason") == "no_messenger"
            else year_ticks)


def retry_words(last: dict, year_ticks: int) -> str:
    """(item6) The true wait of a stopped run, from retry_ticks: "tried again
    in 1 day", "tried again in 7 days" (a click DF kept missing,
    STUCK_RETRY_DAYS), "tried again in a year". Was "tomorrow" for all but
    the year, a week's wait too."""
    ticks = retry_ticks(last, year_ticks)
    if ticks >= TICKS_PER_YEAR:
        return "tried again in a year"
    n = max(1, -(-ticks // TICKS_PER_DAY))
    return f"tried again in {n} day" + ("" if n == 1 else "s")


def note_unreachable(s: dict, memory, cfg: dict = PLANNER_CONFIG) -> None:
    """(0.105.47) Each goal's last run that DF stopped at the site with
    INACCESSIBLE (lua/ai-mission-send.lua, reason 'inaccessible'): the site
    remembered as unreachable (memory.missions_seen["unreachable"], site id
    -> tick), forgotten after `mission_unreachable_ticks`."""
    if memory is None:
        return
    seen = _seen(memory)
    un = seen.get("unreachable")
    if not isinstance(un, dict):
        un = seen["unreachable"] = {}
    send = _d(_m(s).get("send"))
    outs = list(_d(send.get("last_by_goal")).values()) or [_d(send.get("last"))]
    for o in outs:
        o = _d(o)
        sid, t = _int(o.get("site_id")), _int(o.get("tick"))
        if o.get("reason") == "inaccessible" and sid is not None:
            un[str(sid)] = t if t is not None else abs_tick(s)
    # (r9, audit A8 #7) DF's "not OKAY" for one goal at one site (reason
    # 'unavailable'): remembered as "goal:site" so that goal tries the next site
    na = seen.get("unavailable")
    if not isinstance(na, dict):
        na = seen["unavailable"] = {}
    for g, o in (list(_d(send.get("last_by_goal")).items()) or [(_d(send.get("last")).get("goal") or "make_contact", send.get("last"))]):
        o = _d(o)
        sid, t = _int(o.get("site_id")), _int(o.get("tick"))
        g = o.get("goal") or g
        if o.get("reason") == "unavailable" and sid is not None and g:
            na[f"{g}:{sid}"] = t if t is not None else abs_tick(s)
        _note_absent(seen, na, g, o, sid, t, cfg)
    now = abs_tick(s)
    keep = cfg.get("mission_unreachable_ticks", 3 * 403200)
    for d in (un, na):
        for k in [k for k, v in d.items() if not isinstance(v, int) or not 0 <= now - v < keep]:
            del d[k]


def _note_absent(seen: dict, na: dict, goal: str, o: dict, sid, tick, cfg: dict) -> None:
    """(0.109.1) DF's New mission without this goal's word for a site it did open: `mission_absent_tries` times,
    and the goal passes that site over as one DF said no to (24 Dec: "Raid" at Findkiss, 15-19 tries in each of
    four forts over 4 years, while "pillage" at the next site went out every time)."""
    tries = cfg.get("mission_absent_tries", 3)
    if not tries or sid is None or tick is None or o.get("step") != "intent" \
            or o.get("reason") not in ("not_found", "not_offered"):
        return
    book = seen.get("absent")
    if not isinstance(book, dict):
        book = seen["absent"] = {}
    k = f"{goal}:{sid}"
    b = _d(book.get(k))
    if b.get("at") == tick:
        return                       # the same run, read again
    book[k] = {"n": (_int(b.get("n")) or 0) + 1, "at": tick}
    if book[k]["n"] >= tries:
        na[k] = tick                 # for mission_unreachable_ticks; then again so many tries
        book[k]["n"] = 0


def _still(s: dict, o: dict, cfg: dict) -> bool:
    """(0.118v) A run's refusal counts as long as the remembered ones: the sender keeps a goal's last run until the
    next, so with one site alone there was no next, for ever."""
    t = _int(_d(o).get("tick"))
    return t is None or abs_tick(s) - t < cfg.get("mission_unreachable_ticks", 3 * 403200)


def unavailable_sites(s: dict, goal: str, memory=None, cfg: dict = PLANNER_CONFIG) -> set:
    """(r9, audit A8 #7) The sites DF's New mission said "not OKAY" to for
    this goal (NO_CIV, ALREADY_IN_CONTACT, CANNOT_COMMUNICATE, OWN_CIV...):
    remembered (note_unreachable) and the goal's last run that just said so.
    Without this the nearest such site was picked again every year."""
    out = set()
    seen = getattr(memory, "missions_seen", None) if memory is not None else None
    if isinstance(seen, dict) and isinstance(seen.get("unavailable"), dict):
        now = abs_tick(s)
        keep = cfg.get("mission_unreachable_ticks", 3 * 403200)
        for k, v in seen["unavailable"].items():
            g, _, sid = str(k).partition(":")
            if g == goal and isinstance(v, int) and 0 <= now - v < keep and sid.lstrip("-").isdigit():
                out.add(int(sid))
    last = last_of_goal(_d(_m(s).get("send")), goal)
    if last.get("reason") == "unavailable" and _int(last.get("site_id")) is not None and _still(s, last, cfg):
        out.add(last["site_id"])
    return out


def unreachable_sites(s: dict, memory=None, cfg: dict = PLANNER_CONFIG) -> set:
    """(0.105.47) The sites a mission can't go to: remembered from DF's
    INACCESSIBLE (memory) and the sender's runs that just said so."""
    out = set()
    seen = getattr(memory, "missions_seen", None) if memory is not None else None
    if isinstance(seen, dict) and isinstance(seen.get("unreachable"), dict):
        now = abs_tick(s)
        keep = cfg.get("mission_unreachable_ticks", 3 * 403200)
        for k, v in seen["unreachable"].items():
            if isinstance(v, int) and 0 <= now - v < keep and str(k).lstrip("-").isdigit():
                out.add(int(k))
    send = _d(_m(s).get("send"))
    for o in list(_d(send.get("last_by_goal")).values()) or [_d(send.get("last"))]:
        o = _d(o)
        if o.get("reason") == "inaccessible" and _int(o.get("site_id")) is not None and _still(s, o, cfg):
            out.add(o["site_id"])
    return out


def _stopped(s: dict, goal: str, cfg: dict) -> dict | None:
    """The sender's last run for this goal when it stopped (or failed) within
    `mission_retry_ticks` (a day when the player interrupted it): not tried
    again until then. (0.105.47) A site DF said is INACCESSIBLE blocks only
    that site (unreachable_sites), not the goal."""
    last = last_of_goal(_d(_m(s).get("send")), goal)
    if last.get("result") not in ("stopped", "error"):
        return None
    if last.get("reason") in ("inaccessible", "unavailable"):
        return None             # (r9) 'unavailable' too: only that goal at that site (unavailable_sites)
    from planner_errands import own_stop
    if own_stop({"goal": goal, **last}, cfg):       # (0.110) that site's or that target's own (planner_errands)
        return None
    t = _int(last.get("tick"))
    if t is None or not 0 <= abs_tick(s) - t < retry_ticks(last, cfg["mission_retry_ticks"]):
        return None
    return last


def _stopped_needs_you(s: dict, goal: str, cfg: dict, notes: list) -> None:
    """(0.105.39 review) After a run of this goal stopped: one Needs you
    (the same words each cycle, so listed once) saying where it stopped and
    what the AI does meanwhile, a controller left behind included."""
    last = _stopped(s, goal, cfg)
    if not last or interrupted(last) or click_missed(last) or last.get("reason") in SOFT_STOPS:
        return                       # interrupted by the player: a short note (retry_words: its true wait)
    site = game_text(last.get("site") or f"site {last.get('site_id')}", 40)
    if on("missions_retry", cfg):    # (0.106) logged, never the player's to do
        return
    ask_player(notes, f"missions (13b): the AI's try to {MISSION_WORDS.get(goal, goal)} at \"{site}\" stopped at the "
                      f"World screen's \"{game_text(last.get('step'), 20)}\" step: "
                      f"{game_text(last.get('why') or last.get('reason'), 120)}. "
                      + ("A new army controller was left behind on the World screen's missions. "
                         if last.get("controller_left") else "")
                      + "The AI can't press a step nobody has recorded (DFHack can't make the mission itself): "
                      "the soldiers stay home and the AI tries again in a year; a mission sent by hand while "
                      "python brain\\probe_missions.py --watch runs records the steps for it")
