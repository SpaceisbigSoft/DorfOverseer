"""Feature `artifacts` (0.106): the fort's artifacts really on display, and the
camera's log.

Why none of 47 was shown (5 Dec, six forts). DF keeps "show this item here" as an
assignment (a reference on the item and its id in the furniture's displayed_items)
and makes the hauling job itself; DFHack's own pedestal window sets just that and
makes no job. The AI made a job and no assignment: A's 37 jobs were answered ok and
all gone. In B-F the rule stopped sooner: all 27 loose artifacts lay in a bin or
chest, which it read as "no display helps", so not even a pedestal was ordered.

Now, one artifact at a time (ext["artifacts"]["job"]):
  assign (show_artifact) -> shown: done, the next one
                         -> still in its bin after artifacts_wait_days and _minutes:
                            laid on the bin's tile (takeout_artifact), waited for again
                         -> still not shown: the assignment taken back (unshow_artifact)
                            and the artifact held a week and 6 real hours, doubling
Three given up with none ever shown: the whole rule rests half a year and a real
day, said once. "Shown" is only what the report reads (state "displayed").

Where: rooms shut in by doors, closed to visitors before open ones, then by the
fort's character (TASTE). A fort with no such room (C) shows what nobody claims in
a roofed room closed to visitors: a hall is no worse than an open stockpile.

The camera (lua/ai-camera.lua): each shot it logged goes to the journal (kind
"camera"); its switch and the saga's cast go to it with the status report."""

from __future__ import annotations

import re

import planner_artifacts as PA
from digest import _d, _l, game_text
from planner_core import TICKS_PER_DAY, Proposal, abs_tick, queued, stone_short
from util import int_or_none as _id, paced_age

CONFIG = {
    "artifacts_on": True,                # off: nothing is put on display (0.111: the older way never showed one and is gone)
    "artifacts_camera_on": True,         # the director's second version (off: 0.104.90's); the log runs either way
    "artifacts_open_halls": True,        # no room behind doors: unclaimed ones in a hall closed to visitors
    "artifacts_wait_days": 3,            # an assignment waited for: game days...
    "artifacts_wait_minutes": 6,         # ...and real minutes, both, before the next step
    "artifacts_give_up": 3,              # this many given up and none ever shown: the rule rests
    "artifacts_rest_days": 168, "artifacts_rest_minutes": 24 * 60,
    "artifact_show_cooldown_ticks": 1200,
    "artifact_takeout_cooldown_ticks": 1200,
    "artifact_unshow_cooldown_ticks": 1200,
}
NAME = "artifacts"
REST = "_all"                            # the whole rule's hold (ext "rest"); the items' are ext "holds"
HOLDS_KEEP, NO_KEEP = 12, 12
NO_DAYS, NO_MINUTES = 7, 60              # a refused pair (artifact, display) waits both
# the place each trait would show its treasures in; the hall where all eat is a war-hold's
TASTE = {"TEMPLE": ("piety",), "INN_TAVERN": ("outsiders",), "LIBRARY": ("engineering",), "GUILDHALL": ("deference",),
         "DiningHall": ("militarism", "grandeur"), "MeetingHall": ("militarism", "grandeur")}
ARMS = ("WEAPON", "ARMOR", "HELM", "SHIELD", "GLOVES", "SHOES", "PANTS", "AMMO")


def ext(memory) -> dict:
    e = getattr(memory, "ext", None)
    if not isinstance(e, dict):
        e = memory.ext = {}
    if not isinstance(e.get(NAME), dict):
        e[NAME] = {}
    return e[NAME]


def opt(cfg, k):
    v = _d(cfg).get(k)
    return CONFIG[k] if v is None else v


def _num(v) -> float:
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


def taste(room: dict, traits) -> float:
    ks = TASTE.get(str(room.get("type")), ())
    return max((_num(_d(traits).get(k)) for k in ks), default=0.0)


def rooms_for(a: dict, cfg: dict, traits, memory=None) -> tuple[list, bool]:
    """(the rooms fit to show in, best first; whether they are shut in by doors)."""
    rooms = [r for r in PA.artifact_rooms(a, dict(cfg, artifact_display_need_doors=True)) if not r.get("unread")]
    shut = True
    if not rooms and (opt(cfg, "artifacts_open_halls") or not cfg.get("artifact_display_need_doors", True)):
        shut = False
        rooms = [r for r in PA.artifact_rooms(a, dict(cfg, artifact_display_need_doors=False))
                 if r.get("visitors") is False and r.get("outside") is False and not r.get("unread")]
    # (0.110 6.3) of rooms alike in that, the hall in hand first: an artifact adds its worth to it
    here = _d((_d(memory.ext) if memory is not None and _d(cfg).get("showhalls_on") else {}).get("showhalls")).get("zone")
    rooms.sort(key=lambda r: (bool(r.get("visitors")), bool(r.get("outside")), -taste(r, traits), r.get("zone_id") != here,
                              int(r.get("displays") or 0), r["zone_id"]))
    return rooms, shut


def _rows(s) -> list:
    return [r for r in _l(_d(_d(s).get("artifacts")).get("artifacts"))
            if isinstance(r, dict) and r.get("mine") and _id(r.get("item_id")) is not None]


def _name(r) -> str:
    return game_text(_d(r).get("name") or "an artifact", 40)


def _danger(s) -> bool:
    """The alarm is on, or could not be read."""
    s = _d(s)
    return s.get("civ_alert") is not False or "civ_alert" in (s.get("_errors") or ())


def _holds(memory) -> dict:
    return ext(memory).setdefault("holds", {})


def _pair(item, building) -> str:
    return f"{item}:{building}"


def _refused(st, s, item, building) -> bool:
    from planner_switch import wall_now
    rec = _d(_d(st.get("no")).get(_pair(item, building)))
    if not rec:
        return False
    now, at, wu = abs_tick(s), rec.get("at"), rec.get("wu")
    return (0 <= now - at < NO_DAYS * TICKS_PER_DAY) or wu is None or 0 <= paced_age(wu, wall_now(s)) < 60 * NO_MINUTES


# --- the job followed --------------------------------------------------------------------

def _line(st: dict, **kw) -> None:
    st["say"] = (_l(st.get("say")) + [kw])[-6:]


def note_cycle(s: dict, memory, cfg) -> list:
    """The assignment under way judged by the report alone, and what comes next (job["do"])."""
    from planner_switch import wall_now
    st, a, now = ext(memory), _d(_d(s).get("artifacts")), abs_tick(s)
    job = st.get("job") if isinstance(st.get("job"), dict) else None
    if job is not None:
        job.pop("do", None)                             # decided anew from this report, or not at all
    for rec in _d(st.get("no")).values():               # record() has no wall clock of the cycle's
        if rec.get("wu") is None:
            rec["wu"] = wall_now(s)
    if not a or not isinstance(now, int):
        return []                                       # nothing read: nothing known
    out: list = []
    rows = {r["item_id"]: r for r in _rows(s)}
    if job is None:                                     # an assignment of the AI's with no record here (a lost memory)
        mine = {d.get("id") for d in _l(a.get("displays")) if isinstance(d, dict) and d.get("ai")}
        r = next((r for r in rows.values() if r.get("state") == "loose" and r.get("assigned") in mine
                  and r.get("assigned_by_ai") is True), None)
        if r is None:
            return out
        job = st["job"] = {"item": r["item_id"], "b": r["assigned"], "at": now, "wu": wall_now(s), "name": _name(r)}
    if job.get("wu") is None:
        job["wu"] = wall_now(s)
    if job["at"] > now:                                 # an older save loaded
        job.update(at=now, wu=wall_now(s))
    read_at = _id(a.get("read_at"))
    if read_at is None or read_at <= job["at"]:
        return out                                      # the report is older than the step
    r = rows.get(job["item"])
    name = job.get("name") or "an artifact"
    if r is not None and r.get("state") == "displayed":
        st["shown"] = int(st.get("shown") or 0) + 1
        st["fails"] = 0
        st.pop("job")
        st.pop("rest", None)
        _line(st, what="shown", item=job["item"], building=job["b"], artifact=name, from_bin=job.get("bin") is not None,
              taken_out=bool(job.get("took")), days=round((now - job["at"]) / TICKS_PER_DAY, 1))
        return [f"artifacts: {name} is on display"]
    if job.get("undone") and r is not None and r.get("assigned") == job["b"]:
        job.pop("undone")                               # said undone, still standing: waited for and asked again
        job.update(at=now, wu=wall_now(s))
    if job.get("undone"):                               # taken back: held, the next one's turn
        st.pop("job")
        st["fails"] = int(st.get("fails") or 0) + 1
        why = "never shown, taken out of its bin too" if job.get("took") else "never shown"
        PA.hold_item(memory, s, job["item"], "streak", why, _holds(memory), HOLDS_KEEP)
        _line(st, what="given up", item=job["item"], building=job["b"], artifact=name, why=why,
              state=_d(r).get("state") or "not on the map", why_not=_l(job.get("why")) or _l(_d(r).get("why_not"))[:4])
        out.append(f"artifacts: {name} would not go on display ({why}); it waits a week at least")
        if st["fails"] >= opt(cfg, "artifacts_give_up") and not st.get("shown"):
            rest(memory, s, cfg)
            st["fails"] = 0
            out.append("artifacts: none of the fort's artifacts would go on display: left alone for half a year")
        return out
    if _danger(s):                                      # everyone is inside: the wait starts anew
        job.update(at=now, wu=wall_now(s))
        return out
    state = _d(r).get("state") or "not listed"          # no row (a cut list, off the map): the game is asked by unshow
    loose = state == "loose"
    if not loose and not job.get("held"):               # a hauler has it: the wait starts anew, once
        job.update(at=now, wu=wall_now(s), held=state)
        return out
    if (now - job["at"] < opt(cfg, "artifacts_wait_days") * TICKS_PER_DAY
            or 0 <= paced_age(job["wu"], wall_now(s)) < 60 * opt(cfg, "artifacts_wait_minutes")):
        return out
    # (0.109.2) DF made its own job and no hauler took it yet (C, 256: two assignments taken back over such a job):
    # not "never shown" before artifacts_haul_days; ai-carry asks for that job first meanwhile
    if "job_pending" in _l(_d(r).get("why_not")) and now - job["at"] < _num(_d(cfg).get("artifacts_haul_days", 28)) * TICKS_PER_DAY:
        return out
    # (0.110 6.3) why, before the assignment is taken back: afterwards nothing shows it (8 of the 18 given up on
    # 24 Dec had no reason at all)
    job["why"] = [c for c in _l(_d(r).get("why_not")) if isinstance(c, str)][:4] or [
        "not_listed" if r is None else "no_job" if loose and r.get("assigned") == job["b"] else str(state)]
    job["do"] = "takeout" if loose and r.get("in_container") is not None and not job.get("took") else "unshow"
    return out


def rest(memory, s, cfg) -> None:
    from planner_switch import wall_now
    ext(memory)["rest"] = {REST: {"tu": abs_tick(s) + opt(cfg, "artifacts_rest_days") * TICKS_PER_DAY,
                                   "wu": wall_now(s) + 60.0 * opt(cfg, "artifacts_rest_minutes"), "w0": wall_now(s), "n": 1, "k": "streak",
                                   "why": "none ever shown", "at": abs_tick(s)}}


def _keep_no(st, item, building, now) -> None:
    book = st.setdefault("no", {})
    book[_pair(item, building)] = {"at": now, "wu": None}
    while len(book) > NO_KEEP:
        del book[min(book, key=lambda k: book[k]["at"])]


def record(action, reply, memory, now) -> None:
    a, r, st = _d(action), _d(reply), ext(memory)
    kind = a.get("type")
    if kind == "place_display" and not a.get("dry_run") and r.get("ok") is False:
        # (0.118v) the room is full: it waits and the next one is tried (21 of 30 refusals, in two forts, were full rooms asked for again)
        if re.search(r"no free floor|at none of the spots|^no zone|is no location or hall", str(r.get("error") or "")):
            _keep_no(st, "room", a.get("zone_id"), now)
        return
    if a.get("dry_run") or kind not in ("show_artifact", "takeout_artifact", "unshow_artifact"):
        return
    ok = r.get("ok") is True
    if kind == "show_artifact":
        if ok:
            st["job"] = {"item": a.get("item_id"), "b": a.get("building_id"), "at": now, "wu": None,
                         "name": game_text(r.get("name") or "an artifact", 40), "bin": r.get("in_container")}
        else:                                           # refused: this pair waits, another display or artifact first
            _keep_no(st, a.get("item_id"), a.get("building_id"), now)
        return
    job = st.get("job")
    if not isinstance(job, dict) or job.get("item") != a.get("item_id"):
        return
    job.pop("do", None)
    if kind == "takeout_artifact":
        job["took"] = 1                                 # once, whatever the answer: no second try
        job.update(at=now, wu=None)
    elif ok and r.get("shown"):
        job.update(at=now)                              # it is there after all: the next report says so
    elif ok or r.get("gone") is True:                   # taken back, or no longer the AI's: the next report confirms
        job.update(at=now, wu=None, undone=1)
    else:                                               # refused (another job holds it): asked again after the wait
        job.update(at=now, wu=None)


# --- the rule ----------------------------------------------------------------------------

def show_rule(s, ctx, proposals, notes) -> None:
    memory, cfg, traits = ctx.memory, ctx.cfg, ctx.traits
    a = _d(s.get("artifacts"))
    if not a or not _d(ctx.rules).get("display_artifacts", True):
        return
    st = ext(memory)
    job = st.get("job")
    if _danger(s):
        return
    if isinstance(job, dict):
        name = job.get("name") or "an artifact"
        if job.get("do") == "takeout":
            proposals.append(Proposal("artifact_takeout", {"type": "takeout_artifact", "item_id": job["item"],
                                                              "building_id": job["b"]},
                                      f"no hauler fetched {name} from its bin for its display: laid on the floor "
                                      "beside it", 7))
        elif job.get("do") == "unshow":
            proposals.append(Proposal("artifact_unshow", {"type": "unshow_artifact", "item_id": job["item"],
                                                             "building_id": job["b"]},
                                      f"{name} never reached its display: the assignment is taken back", 7))
        return                                          # one at a time
    if PA.item_held(memory, s, REST, _d(st.get("rest"))) is not None:
        return
    loose = [r for r in _rows(s) if r.get("state") == "loose" and r.get("assigned") is None
             and not any(c in ("unreachable", "near_danger", "written") for c in _l(r.get("why_not")))
             and PA.item_held(memory, s, r["item_id"], _holds(memory)) is None]
    if not loose:
        return
    rooms, shut = rooms_for(a, cfg, traits, memory)
    if not shut:                                        # what others want stays in store until a door shuts it in
        loose = [r for r in loose if not r.get("claimed_by") and not r.get("sought")]
    if not rooms or not loose:
        notes.append("the fort's artifacts wait in store: none of the AI's temples, libraries, taverns or halls "
                     "is fit to show them in (shut in by doors, or closed to visitors)")
        return
    warlike = _num(_d(traits).get("militarism")) >= 50
    loose.sort(key=lambda r: (not r.get("claimed_by"), warlike and r.get("kind") in ARMS, _id(r.get("id")) or 0))
    ok = {r["zone_id"]: i for i, r in enumerate(rooms)}
    mine = [d for d in _l(a.get("displays")) if isinstance(d, dict) and d.get("ai") and _id(d.get("id")) is not None
            and d.get("zone_id") in ok]
    left = sorted((d for d in mine if d.get("built") and int(d.get("items") or 0) < PA._holds(d, cfg)),
                  key=lambda d: (ok[d["zone_id"]], int(d.get("items") or 0), d["id"]))
    ids = {d["id"] for d in mine}
    proved = bool(st.get("shown")) or any(r.get("state") == "displayed" and r.get("building_id") in ids for r in _rows(s))
    if left:
        pair = next(((d, r) for r in loose for d in left if not _refused(st, s, r["item_id"], d["id"])), None)
        if pair is None:
            return                                      # each refused lately: they wait
        d, art = pair
        room = rooms[ok[d["zone_id"]]]
        why = f"{_name(art)} goes on display in the {PA.display_room(room)}" + (" (behind doors)" if shut else "")
        if art.get("in_container") is not None or "in_container" in _l(art.get("why_not")):
            why += ", out of its bin"
        if art.get("claimed_by"):
            why += f"; {PA._claimed_words(art)} claim it"
        proposals.append(Proposal("artifact_show", {"type": "show_artifact", "item_id": art["item_id"],
                                                    "building_id": d["id"]}, why, 7))
        return
    if any(not d.get("built") for d in mine):
        return                                          # one is being built
    if mine and not proved:
        return                                          # one full display and none ever shown: no second one yet
    room, free = next((r for r in rooms if not _refused(st, s, "room", r["zone_id"])), None), _d(a.get("free"))
    if room is None:
        return                                          # every room is full: asked again in a week
    proud = _num(_d(traits).get("grandeur")) > 0 or _num(_d(traits).get("caution")) >= 50
    kind = next((k for k in (("case", "pedestal") if proud else ("pedestal", "case")) if int(free.get(k) or 0) > 0), None)
    if kind:
        proposals.append(Proposal("artifact_furniture", {"type": "place_display", "zone_id": room["zone_id"], "kind": kind},
                                  f"{len(loose)} of the fort's artifacts wait in store: a "
                                  f"{'display case' if kind == 'case' else 'pedestal'} in the {PA.display_room(room)} "
                                  "to show them", 7))
        return
    if queued(s, {"stone_pedestal"}) or stone_short(s, cfg["artifact_pedestal_stone_min"]):
        return
    n = max(1, min(cfg["artifact_pedestals_max"], len(loose))) if proved else 1     # one, until one works
    proposals.append(Proposal("artifact_pedestals", {"type": "work_order", "recipe": "stone_pedestal", "amount": n},
                              f"{len(loose)} of the fort's artifacts wait in store and no pedestal is free: "
                              "make stone pedestals to show them on", 8, True))


# --- the camera --------------------------------------------------------------------------

def camera_extra(memory) -> dict:
    """What the camera is told beside its districts and news (overseer_words.camera_feed)."""
    from planner_core import PLANNER_CONFIG as cfg
    on = bool(cfg.get("artifacts_on")) and bool(cfg.get("artifacts_camera_on"))
    cam = _d(_d(_d(getattr(memory, "ext", None)).get(NAME)).get("cam"))
    out = {"director": on, "log_run": cam.get("run"), "log_seq": cam.get("seq")}
    if on:                                              # the saga's cast, when it keeps one: {unit id: a line}
        cast = _d(_d(_d(getattr(memory, "ext", None)).get("saga")).get("cast"))
        lines = {}
        for k, v in cast.items():
            v = v.get("line") if isinstance(v, dict) else v
            if isinstance(v, str) and v:
                lines[str(k)] = v[:80]
        out["cast"] = dict(list(lines.items())[:20])
    return out


def journal(s, memory) -> list:
    """The steps of the display, and each camera shot once."""
    st, out = ext(memory), []
    for e in _l(st.pop("say", None)):
        out.append({"kind": "artifact_display", **_d(e)})
    c = _d(_d(s).get("camera_shots"))
    run, seen = c.get("run"), _d(st.get("cam"))
    last = seen.get("seq") if seen.get("run") == run and isinstance(seen.get("seq"), int) else 0
    for h in _l(c.get("shots")):
        h = _d(h)
        n = h.get("seq")
        if not isinstance(n, int) or n <= last:
            continue
        last = n
        out.append({"kind": "camera", **{k: v for k, v in h.items() if k != "kind"}, "shot": h.get("kind")})
    if run is not None and out:
        st["cam"] = {"run": run, "seq": last}
    return out


FEATURE = {
    "name": NAME,
    "config": CONFIG,
    "rules": [("works", show_rule)],
    "classes": {"artifact_show": "expansion", "artifact_takeout": "expansion", "artifact_unshow": "expansion",
                "show_artifact": "expansion", "takeout_artifact": "expansion", "unshow_artifact": "expansion",
                "artifact_furniture": "expansion", "artifact_pedestals": "expansion"},
    "sections": {"camera_shots": {}},
    "words": {"show_artifact": "assign one of the fort's artifacts to a display",
              "takeout_artifact": "take an artifact out of its bin for its display",
              "unshow_artifact": "take back an artifact's place on a display"},
    "themes": {"artifact_show": "show the fort's artifacts", "artifact_takeout": "show the fort's artifacts",
               "artifact_unshow": "show the fort's artifacts"},
    "note_cycle": note_cycle,
    "record": record,
    "journal": journal,
}
