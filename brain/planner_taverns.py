"""(0.110) Who may come into the taverns: the one owner of the fort's doors wherever the Rules line "Taverns" says
other than private, and the second tavern, dug for visitors.

The line (settings `taverns`):
  private   as before: every tavern, temple, library and guildhall for the citizens (planner_visitors). Nothing here acts.
  public    the taverns that stand stay private; one more is dug by the way in, for visitors (lua/ai-feat-taverns.lua).
  open      a welcoming fort (the Monastery): taverns, temples and libraries let everybody in, guildhalls the residents.
            A fort that keeps to itself (Outsiders -50 or lower) stays shut whatever this says.

The doors have three stands: citizens, residents (long-term, no visitors), everybody. `owned` names the locations decided
here; planner_visitors leaves those alone, so no older rule (closed fort, the claimed artifacts, a stranger's meeting,
the mayor's rest) shuts or opens them. They are shut to visitors a while, residents still welcome, for
  a killing by a visitor or an artifact heist   planner_visitors' lockout (Rules: "Shut to visitors a while after a theft")
  a werebeast known among the visitors          until taverns_quiet_days after it was last seen
  a danger that can reach the dwarves           likewise
  the drink running low                         the taverns only, until it is well over that (planner_guests, 0.111)
  nearly as many visitors as citizens           all but the library, until they are half as many (likewise)
  the mayor swamped by visitors                 an open fort only (its own line on the Rules tab)
A door that reads otherwise than it was set, in a report newer than that, was changed by you: left as you have it until
the line is changed.

ext: {"how": the line as last read, "public": [ids], "doors": {id: [stand, tick]}, "yours": {id: tick},
      "danger": [tick, "danger" | "were"], "guests": {"dry" | "crowd": true}, "most": [visitors, tick], "since": tick the building places were first seen full, "refused": [tick, days, why], "drink": tick}
"""

from __future__ import annotations

import math

from digest import _d, _l
from planner_core import TICKS_PER_DAY, Proposal, abs_tick, player_rules, queued, reachable_threats
from planner_guests import CONFIG as GUESTS_CONFIG
from util import int_or_none as _int

__all__ = ["CONFIG", "door_rule", "heard", "how", "note", "owned", "private_deep", "public_ids", "public_rule", "record", "shut_cause", "stand_of"]

CONFIG = {
    "taverns_on": True,                # off: the doors as planner_visitors has them, no second tavern
    "taverns_quiet_days": 7,           # no danger and no were seen for so long: the doors open again
    "taverns_min_citizens": 60,        # a smaller fort digs no second tavern
    "taverns_retry_days": 28,          # no free room by the way in: looked for again after so long
    "taverns_urgent_days": 56,         # the building places full for so long: one of the two places past them
    "taverns_band": 5,                 # levels under the way in it may lie on (the topmost first)
    "taverns_doors_cooldown_ticks": 300,
    "taverns_public_cooldown_ticks": 3 * 1200,
    "taverns_drink_cooldown_ticks": 2 * 1200,
    "taverns_goblets_cooldown_ticks": 14 * 1200,
    **GUESTS_CONFIG,                   # (0.111) the guests counted: planner_guests
}
OPEN_KINDS = ("INN_TAVERN", "TEMPLE", "LIBRARY")       # an open fort lets everybody into these
RESIDENT_KINDS = ("GUILDHALL",)
CLOSED = -50                                           # planner_visitors.outsider_orders: a fort that keeps to itself
FLAGS = {"everybody": (True, True), "residents": (False, True), "citizens": (False, False)}
WHO = {"everybody": "open to everybody", "residents": "for citizens and residents", "citizens": "for the citizens only"}


def opt(cfg, k):
    v = _d(cfg).get(k)
    return CONFIG[k] if v is None else v


def _ext(memory) -> dict:
    return _d(_d(getattr(memory, "ext", None)).get("taverns"))


# --- what is asked for, and which locations that is about ---------------------------------------

def _line(s: dict):
    """The Rules line as this report has it, or None when it wasn't read."""
    v = _d(s.get("settings")).get("taverns")
    return v if v in ("private", "public", "open") and "settings" not in _d(s.get("_errors")) else None


def how(s: dict, memory=None) -> str:
    """private | public | open; a report without the settings: as last read."""
    v = _line(s) or _ext(memory).get("how") or "private"
    if v == "open":
        o = _d(_d(s.get("settings")).get("traits")).get("outsiders", 0) or 0
        if isinstance(o, (int, float)) and o <= CLOSED:
            return "private"
    return v


def _section(s: dict):
    t = _d(s.get("taverns"))
    return None if t.get("error") or "taverns" in _d(s.get("_errors")) or not isinstance(t.get("levels"), list) else t


def _ids(v) -> set:
    return {i for i in _l(v) if _int(i) is not None}


def public_ids(s: dict, memory=None) -> set:
    """The taverns dug for visitors (whatever the line says now)."""
    t = _section(s)
    return _ids(t.get("public")) if t is not None else _ids(_ext(memory).get("public"))


def _locations(s: dict) -> list:
    loc = _d(s.get("locations"))
    if loc.get("error") or "locations" in _d(s.get("_errors")):
        return []
    return [e for e in _l(loc.get("list")) if isinstance(e, dict) and _int(e.get("id")) is not None
            and isinstance(e.get("flags"), list)]


def owned(s: dict, cfg: dict, memory=None) -> set:
    """The ids of the locations whose doors are decided here and nowhere else."""
    if not opt(cfg, "taverns_on"):
        return set()
    h = how(s, memory)
    if h == "public":
        return public_ids(s, memory)
    if h == "open":
        from planner_petitions import open_fort
        if open_fort(s, cfg, memory):
            return {e["id"] for e in _locations(s) if e.get("type") in OPEN_KINDS + RESIDENT_KINDS}
    return set()


def stand_of(e: dict) -> str:
    """Who may come in, as the report has it."""
    f = _l(e.get("flags"))
    return "everybody" if "VISITORS_ALLOWED" in f else "residents" if "NON_CITIZENS_ALLOWED" in f else "citizens"


# --- shut for a while -----------------------------------------------------------------------------

def _traits(s: dict) -> dict:
    from planner_core import _traits as f
    return f(s) if isinstance(s.get("settings"), dict) else {}


def heard(s: dict, cfg: dict):
    """What keeps guests out right now: "were" (one known among the visitors), "danger" (it can reach the dwarves), None."""
    rows = _l(_d(_d(s.get("threats")).get("were")).get("outsiders"))
    if any(isinstance(x, dict) and not x.get("caged") and x.get("trader") is not True for x in rows):
        return "were"
    from planner_openfort import vampire_guest               # (0.112)
    if vampire_guest(s, cfg):
        return "vampire"
    if s.get("civ_alert") is True:
        return "danger"
    try:
        return "danger" if reachable_threats(s, _traits(s), cfg) else None
    except Exception:  # noqa: BLE001  (a report without others_on_map: no danger known)
        return None


def shut_cause(s: dict, memory, cfg: dict):
    """(kind, days left, words) of what shuts the doors to visitors now, or None. No memory is changed."""
    from planner_visitors import heist_lockout, heist_lockout_days, visitor_danger, visitor_shut
    now, days = abs_tick(s), heist_lockout_days(s, cfg, memory)

    def left(t, n):
        return max(1, n - (now - t) // TICKS_PER_DAY)
    k = visitor_danger(s, memory, cfg)
    if k:
        return "killing", left(k[0], days), f"a visitor ({k[1]}) killed one of the fort's own"
    live, seen, quiet = heard(s, cfg), _l(_ext(memory).get("danger")), int(opt(cfg, "taverns_quiet_days"))
    if not live and len(seen) == 2 and _int(seen[0]) is not None and 0 <= now - seen[0] < quiet * TICKS_PER_DAY:
        live = seen[1]
    else:
        seen = [now, live]
    if live:
        return live, left(seen[0], quiet), ("a werebeast is known among the visitors" if live == "were"
                                            else "a vampire is known among the visitors" if live == "vampire"
                                            else "a danger is about")
    h = heist_lockout(s, memory, cfg)
    if h:
        return "heist", left(h[0], days), f"a thief ({h[1]}) came for an artifact"
    from planner_guests import trouble                       # (0.111) the drink runs low, or the fort is overrun
    g = trouble(s, memory, cfg)
    if g and g[0] != "dry":
        return g[0], None, g[1]
    if how(s, memory) == "open":                             # (before "dry": the mayor's rest shuts the temples too)
        w = visitor_shut(s, memory, cfg)
        if w:
            return "mayor", max(1, -(-(int(w["until"]) - now) // TICKS_PER_DAY)), (
                f"{w.get('visitors')} of the mayor's {w.get('meetings')} meetings are with visitors and "
                f"{w.get('unheard')} citizens went unheard")
    return (g[0], None, g[1]) if g else None


def _wanted(e: dict, cause) -> str:
    if e.get("type") in RESIDENT_KINDS:
        return "residents"
    # (item6) scholars come to the library to write: a thief or the mayor's rest leaves it open
    if cause and not (e.get("type") == "LIBRARY" and cause[0] in ("heist", "mayor", "crowd")) \
            and not (cause[0] == "dry" and e.get("type") != "INN_TAVERN"):      # (0.111) only a tavern serves drink
        return "residents"
    return "everybody"


def _stale(s: dict, memory, cfg: dict, i: int) -> bool:
    from planner_visitors import location_stale
    return location_stale(s, memory, cfg, i)


def door_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    memory, cfg = ctx.memory, ctx.cfg
    mine = owned(s, cfg, memory)
    rows = [e for e in _locations(s) if e["id"] in mine and "MEMBERS_ONLY" not in e["flags"]]
    if not rows:
        return
    from planner_visitors import _location_words
    cause, yours = shut_cause(s, memory, cfg), _d(_ext(memory).get("yours"))
    change: dict = {}
    for e in rows:
        want = _wanted(e, cause)
        if stand_of(e) != want and str(e["id"]) not in yours and not _stale(s, memory, cfg, e["id"]):
            change.setdefault(want, []).append(e["id"])
    shut = {e["id"] for e in rows if cause and _wanted(e, None) != _wanted(e, cause) and str(e["id"]) not in yours}
    if shut:
        notes.append(f"visitors kept out of {_location_words(rows, shut)} "
                     + (f"for {cause[1]} more day(s) or so" if cause[1] else "until that is over")
                     + f", residents still welcome: {cause[2]}")
    if yours:
        notes.append(f"you changed who may enter {_location_words(rows, {int(k) for k in yours}) or 'a location'}: the AI "
                     "leaves it so until the Rules line \"Taverns\" is changed")
    w = memory.visitor_shut if isinstance(getattr(memory, "visitor_shut", None), dict) else {}
    for want in ("residents", "everybody"):
        ids = change.get(want)
        if not ids:
            continue
        vis, res = FLAGS[want]
        a = {"type": "location_access", "ids": ids, "visitors": vis, "non_citizens": res, "door": want}
        if want == "residents" and cause and cause[0] == "mayor":
            from planner_visitors import visitor_shut
            v = visitor_shut(s, memory, cfg)
            if v and v.get("new"):                           # the rest begins as the shut goes through
                a["visitor_shut"] = {k: x for k, x in v.items() if k != "new"}
        elif want == "everybody" and isinstance(w.get("until"), int) and abs_tick(s) >= w["until"]:
            from planner_society import _cause_citizens
            a["visitor_shut"] = {"reopened": abs_tick(s), "unheard_at": _cause_citizens(s, "UnableComplain")}
        why = cause[2] if cause and want == "residents" and set(ids) & shut else (
            "the Rules line \"Taverns\": " + ("one for visitors" if how(s, memory) == "public" else "open to all visitors"))
        proposals.append(Proposal("taverns_doors", a, f"{why}: {_location_words(rows, set(ids))} {WHO[want]}",
                                  3 if want == "residents" else 6))


def note(s: dict, memory, cfg: dict) -> None:
    """Before planning: the line, the public taverns, the last danger, and the doors you changed."""
    x, now = memory.ext["taverns"], abs_tick(s)
    if not isinstance(now, int):
        return
    line = _line(s)
    if line and line != x.get("how"):
        for k in ("doors", "yours", "since", "refused"):
            x.pop(k, None)
        x["how"] = line
    if _section(s) is not None:
        x["public"] = sorted(public_ids(s))
    if x.get("how", "private") == "private":
        x.pop("danger", None)
        x.pop("guests", None)
        x.pop("most", None)
        return
    from planner_guests import note as note_guests
    note_guests(s, x, memory, cfg)
    kind = heard(s, cfg)
    if kind:
        x["danger"] = [now, kind]
    pr = _d(s.get("projects"))
    if x["how"] == "public" and "since" not in x and len(_l(pr.get("open"))) >= (_int(pr.get("max_open")) or 2) \
            and int(_d(s.get("dwarves")).get("total") or 0) >= int(opt(cfg, "taverns_min_citizens")):
        x["since"] = now
    mine, rows = owned(s, cfg, memory), _locations(s)
    if not rows:
        return
    built = _int(_d(s.get("locations")).get("built")) or now
    doors, yours, cause = dict(_d(x.get("doors"))), dict(_d(x.get("yours"))), shut_cause(s, memory, cfg)
    here = {str(e["id"]) for e in rows if e["id"] in mine}
    for e in rows:
        k, is_ = str(e["id"]), stand_of(e)
        if k not in here or _stale(s, memory, cfg, e["id"]):
            continue
        if k in yours:
            # as the AI would have it again: the AI's again ((0.111) and not only while a danger shuts it: a tavern you
            # keep to the residents was taken for the AI's at the first alarm, and opened after it)
            if is_ == _wanted(e, cause) == _wanted(e, None):
                del yours[k]
                doors[k] = [is_, built]
        elif k not in doors:
            if is_ == _wanted(e, cause):
                doors[k] = [is_, built]
        elif doors[k][0] != is_:
            del doors[k]
            yours[k] = now
    x["doors"] = {k: v for k, v in doors.items() if k in here}
    x["yours"] = {k: v for k, v in yours.items() if k in here}
    # the mayor's rest over and no door shut for it (as planner_visitors.note_locations does for its own)
    w = getattr(memory, "visitor_shut", None)
    if x["how"] == "open" and isinstance(w, dict) and isinstance(w.get("until"), int) and now >= w["until"] \
            and not any(e["id"] in mine and stand_of(e) != _wanted(e, cause) and "MEMBERS_ONLY" not in e["flags"]
                        and str(e["id"]) not in x["yours"] for e in rows):
        from planner_society import _cause_citizens
        memory.visitor_shut = {"reopened": now, "unheard_at": _cause_citizens(s, "UnableComplain")}


# --- the second tavern ------------------------------------------------------------------------------

def _band(s: dict, memory, traits: dict, cfg: dict):
    """(lo, hi, toward) under the way in: the plan's gate band, else from the entrances' own height."""
    n = max(1, int(opt(cfg, "taverns_band")))
    try:
        import masterplan
        b = masterplan._gate_band(memory, traits, "market_gate")
    except Exception:  # noqa: BLE001  (no plan drawn yet)
        b = None
    if b:
        return b[1] - n + 1, b[1], b[2]
    off = _int(_d(s.get("map")).get("elevation_offset"))
    zs = [e["z"] for e in _l(_d(s.get("entrances")).get("entrances"))
          if isinstance(e, dict) and e.get("kind") == "surface" and _int(e.get("z")) is not None]
    if off is None or not zs:
        return None
    hi = min(zs) + off - 3
    return hi - n + 1, hi, None


def _waits(s: dict, ctx, open_: list):
    """Why no second tavern is begun now, or None."""
    from fort_people import fort_people
    from planner_core import _real_locations, level_refused, young_fort
    memory, cfg, now = ctx.memory, ctx.cfg, abs_tick(s)
    if any(k in _d(s.get("_errors")) for k in ("dwarves", "projects", "locations", "buildings")):
        return "the fort's rooms could not be read"
    n, need = int(fort_people(s) or 0), int(opt(cfg, "taverns_min_citizens"))
    if n < need:
        return f"the fort has {n} citizens, it begins at {need}"
    if young_fort(s, cfg):
        return "the fort is young"
    no = level_refused(s, "tavern", cfg)
    if no:
        return no
    loc = _d(s.get("locations"))
    if not _real_locations(_d(loc.get("count")), "INN_TAVERN", memory, _l(loc.get("list"))):
        return "the citizens' own tavern comes first"
    if any(isinstance(p, dict) and p.get("kind") == "tavern" for p in open_):
        return "another tavern is being built"
    if any(_d(getattr(memory, k, None)).get("since") for k in ("crisis", "recovery")):
        return "the fort is in a crisis"
    cause = shut_cause(s, memory, cfg)
    if cause:
        return cause[2]
    r = _l(_ext(memory).get("refused"))
    if len(r) == 3 and 0 <= now - r[0] < r[1] * TICKS_PER_DAY:
        return f"{r[2]} (looked for again in {r[1] - (now - r[0]) // TICKS_PER_DAY} day(s))"
    return None


def public_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    memory, cfg = ctx.memory, ctx.cfg
    if how(s, memory) != "public":
        return
    sec = _section(s)
    if sec is None:
        return
    levels = [r for r in sec["levels"] if isinstance(r, dict)]
    if levels:
        _supply(s, ctx, levels, proposals)
        return
    import planner_receiving
    if planner_receiving.guest_coming(s, cfg):
        return      # (0.120, 8a) it is dug beside the depot's court, outside the inner bridge
    pr = _d(s.get("projects"))
    open_, traits = _l(pr.get("open")), _traits(s)
    why, now = _waits(s, ctx, open_), abs_tick(s)
    band = None if why else _band(s, memory, traits, cfg)
    if not why and band is None:
        why = "the way in's height isn't known yet"
    full = len(open_) >= (_int(pr.get("max_open")) or 2)
    since = _int(_ext(memory).get("since"))
    urgent = full and since is not None and now - since >= int(opt(cfg, "taverns_urgent_days")) * TICKS_PER_DAY
    if not why and full and not urgent:
        why = f"{len(open_)} building projects are under way, it takes the next place"
    if why:
        notes.append(f"the tavern for visitors waits: {why}")
        return
    from planner_growth import tavern_factor
    citizens = max(1, int(_d(s.get("dwarves")).get("total") or 0))
    a = {"type": "public_tavern", "lo": band[0], "hi": band[1],
         "tables": max(4, min(12, math.ceil(citizens / 15 * tavern_factor(traits)))),
         "plan": _ways(memory, traits, citizens, band[2])}
    if urgent:
        a["urgent"] = True
    proposals.append(Proposal("taverns_public", a,
                              f"the Rules line \"Taverns\" asks for one open to visitors beside the citizens' own: dig it by the "
                              f"way in, with {a['tables']} tables, away from the bedrooms, the tombs and what is on show", 5))


def _ways(memory, traits: dict, citizens: int, toward) -> dict:
    """The corridor grammar and the stair of the fort's plan (nothing of it: the builder's own)."""
    out: dict = {}
    try:
        import masterplan
        from culture import new_history, profile_from
        h = _d(masterplan.hint(memory, "tavern", traits=traits, profile=profile_from(traits, memory.culture or new_history()),
                               action={"type": "start_project", "kind": "tavern"}, citizens=citizens))
        out = {k: h[k] for k in ("spine", "avenue", "corridors", "dirs") if k in h}
    except Exception:  # noqa: BLE001  (no plan yet)
        pass
    if toward:
        out["dirs"] = list(dict.fromkeys([toward] + _l(out.get("dirs"))))[:4]
    return out


def private_deep(s: dict, ctx, proposals: list, notes: list) -> None:
    """With a tavern for visitors by the way in, the citizens' own is dug among the fort's halls: the custom that puts a
    trading fort's tavern by the gate (customs.market_gate) is not theirs then."""
    if how(s, ctx.memory) != "public":
        return
    for p in proposals:
        a = p.action
        if a.get("type") != "start_project" or a.get("kind") != "tavern" or "market_gate" not in _l(a.get("customs")):
            continue
        import masterplan
        from culture import new_history, profile_from
        t = dict(_traits(s))
        t["outsiders"] = min(t.get("outsiders", 0) or 0, 49)          # (market_gate asks for Outsiders 50)
        h = masterplan.hint(ctx.memory, "tavern", traits=t, profile=profile_from(t, ctx.memory.culture or new_history()),
                            action=a, citizens=max(1, int(_d(s.get("dwarves")).get("total") or 0)))
        a["customs"] = [c for c in a["customs"] if c != "market_gate"]
        if h:
            doors = _d(a.get("plan")).get("doors")
            a["plan"] = dict(h, doors=doors) if doors else h
        else:
            a.pop("plan", None)


def _supply(s: dict, ctx, levels: list, proposals: list) -> None:
    """Its drink and its goblets (the keeper: planner_health's posts, every tavern alike)."""
    from planner_core import _has_shop, _location_short
    memory, cfg, now = ctx.memory, ctx.cfg, abs_tick(s)
    rows = {e["id"]: e for e in _locations(s)}
    for r in levels:
        e = rows.get(r.get("id"))
        if not e or r.get("phase") in ("dig", "furnish"):
            continue
        said = _int(_ext(memory).get("drink"))
        if r.get("drink") in ("none", "wrong") and not (said is not None and 0 <= now - said < 14 * TICKS_PER_DAY):
            proposals.append(Proposal("taverns_drink", {"type": "tavern_drink", "id": r["id"]},
                                      "the visitors' tavern has no drink of its own at hand: a small pile for drink in it", 6))
        short = _location_short(e, ("goblets",)).get("goblets")
        if short and _has_shop(_d(s.get("buildings")), "Craftsdwarfs") and not queued(s, {"stone_mugs", "wooden_cups"}) \
                and not any(p.rule == "tavern" for p in proposals):
            from cup_material import cup_recipe
            n = min(10, short[1] - short[0])
            proposals.append(Proposal("taverns_goblets", {"type": "work_order", "recipe": cup_recipe(s, cfg, n), "amount": n},
                                      f"the visitors' tavern has {short[0]} of the {short[1]} goblets it keeps", 6, True))


def record(action: dict, reply: dict, memory, now: int) -> None:
    x, t, r = memory.ext["taverns"], action.get("type"), _d(reply)
    if action.get("dry_run"):
        return
    if t == "location_access" and action.get("door") in FLAGS and not action.get("hospital") and r.get("ok") is True:
        doors = dict(_d(x.get("doors")))
        doors.update({str(i): [action["door"], now] for i in _l(r.get("changed")) if _int(i) is not None})
        x["doors"] = doors
    elif t == "public_tavern":
        if r.get("ok") is True:
            x.pop("refused", None)
            x.pop("since", None)
        elif r.get("ok") is False:
            x["refused"] = [now, CONFIG["taverns_retry_days"] if r.get("room") is False else 5, str(r.get("error") or "refused")[:120]]
    elif t == "tavern_drink" and r.get("ok") is False:
        x["drink"] = now
