"""(0.112, packages 4.4 and 2.10) What the open fort still left lying: petitions for an artifact or a service, rooms for
those who live here, guests who are more than they seem; and the hospital of a private fort, which stood open.

  hospital   Every report kept of 24 and 25 Dec (forts A and B, "private", Outsiders -80) reads its taverns, temples and
             libraries as citizens only and its hospital as open to all visitors: DF makes every location so, and the
             hospital was left out of the rule that shuts the others. Now its visitors stay out too where theirs do.
             Residents are let in still: a wounded one is treated there. Opened again by you: yours, till the Rules
             line "Taverns" changes. In a fort open to all, visitors may enter again.
  asks       A quester's petition for an artifact is refused, always (the owner: never give one away), and its thing is
             among those somebody may come for from then on (planner_visitors.artifacts_at_risk). A service offered (DF's
             OfferService): taken from one of the fort's own, declined from a stranger. Both only stood in a note before.
  rooms      A bedroom of a tavern is what DF gives a resident (DF wiki, Visitor); the AI made none. One free bedroom
             a resident without one is put to the nearest tavern that lets them in, two always left for the citizens; back
             to the citizens when they lack one and nobody holds it.
  marked     lua/ai-guests.lua names the visitors who are a vampire, who plot for one of our artifacts, or who go by
             another's name. A vampire shuts the doors to visitors as a known were does (planner_taverns.heard); a plotter's
             artifact is among those at risk, so shown nowhere; one in disguise is only named.

The keys stand in planner_taverns' feature (f_taverns); each switch off is the fort of 0.111."""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, Proposal, abs_tick
from util import int_or_none as _int

__all__ = ["CONFIG", "asks_rule", "hospital_rule", "marked_note", "note", "record", "rooms_rule", "vampire_guest"]

CONFIG = {
    "taverns_hospital_on": True,        # a private fort's hospital: no visitors
    "taverns_asks_on": True,            # petitions for an artifact or a service answered
    "taverns_rooms_on": True,           # guest rooms for residents
    "taverns_marked_on": True,          # vampires, plotters and the disguised among the guests
    "taverns_rooms_spare": 2,           # free bedrooms always left to the citizens
    "taverns_hospital_cooldown_ticks": TICKS_PER_DAY,
    "taverns_asks_cooldown_ticks": 300,
    "taverns_rooms_cooldown_ticks": 7 * TICKS_PER_DAY,
}
ASKS = ("RetrieveArtifact", "OfferService")
SOUGHT_KEEP = 20


def _on(cfg, key: str) -> bool:
    c = _d(cfg)
    return bool(c.get("taverns_on") and c.get(key))


def _sec(s: dict, name: str):
    v = _d(s.get(name))
    return None if not v or v.get("error") or name in _d(s.get("_errors")) else v


def _x(memory) -> dict:
    return _d(_d(getattr(memory, "ext", None)).get("taverns"))


# --- the hospital's door ----------------------------------------------------------------------------

def _hospital_open(s: dict, memory, cfg) -> bool:
    """May visitors enter this fort's hospital: where its other rooms let them in."""
    from planner_comfort import on
    from planner_petitions import open_fort
    from planner_taverns import CLOSED, _traits
    if open_fort(s, cfg, memory):
        return True
    return not on(cfg, "homes_citizens_only") and int(_traits(s).get("outsiders", 0) or 0) > CLOSED


def hospital_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    memory, cfg = ctx.memory, ctx.cfg
    if not _on(cfg, "taverns_hospital_on") or not isinstance(s.get("settings"), dict) or "settings" in _d(s.get("_errors")):
        return
    from planner_taverns import _locations, _stale
    open_, book = _hospital_open(s, memory, cfg), _d(_x(memory).get("hospitals"))
    ids = []
    for e in _locations(s):
        if e.get("type") != "HOSPITAL" or _stale(s, memory, cfg, e["id"]):
            continue
        lets, ours = "VISITORS_ALLOWED" in e["flags"], str(e["id"]) in book
        # one the AI never shut is let be in an open fort; one it shut that reads open again was opened by you
        if lets and not open_ and not ours or not lets and open_ and ours:
            ids.append(e["id"])
    if ids:
        proposals.append(Proposal("taverns_hospital", {"type": "location_access", "ids": ids, "visitors": open_, "hospital": True,
                                                       "door": "everybody" if open_ else "residents"},
                                  "the fort is open to visitors again: its hospital too" if open_ else
                                  "the fort is for its own: no visitors in the hospital either (residents still welcome)", 6))


# --- petitions for a thing or a service ----------------------------------------------------------------

def _asks(s: dict) -> list:
    pt = _sec(s, "petitions")
    return [e for e in _l(_d(pt).get("pending")) if isinstance(e, dict) and e.get("type") in ASKS and _int(e.get("id")) is not None]


def asks_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    rows = _asks(s) if _on(ctx.cfg, "taverns_asks_on") else []
    if not rows or _d(s.get("petitions")).get("screen_busy"):
        return
    from planner_visitors import _petition_danger
    if _petition_danger(s, ctx.cfg):
        notes.append(f"{len(rows)} petition(s) for an artifact or a service wait: answered once no threat can reach the dwarves")
        return
    e = min(rows, key=lambda r: r["id"])                 # (one a cycle, the oldest first)
    who, a = str(e.get("name") or "a stranger"), {"type": "answer_petition", "id": e["id"], "accept": False}
    if e["type"] == "RetrieveArtifact":
        a["sought"] = str(e.get("artifact_name") or "")
        why = f"{who} asks for {a['sought'] or 'an artifact'}: the fort gives none away"
    elif e.get("own") and not _d(e.get("applicant")).get("dead"):
        a["accept"] = True
        why = f"{who}, one of the fort's own, offers a service: agree"
    else:
        why = f"{who} offers a service the fort has no use for: decline"
    proposals.append(Proposal("taverns_asks", a, why, 6))


# --- rooms for those who live here -----------------------------------------------------------------------

def rooms_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    g, h = _sec(s, "guests"), _sec(s, "homes")
    if not _on(ctx.cfg, "taverns_rooms_on") or g is None or h is None:
        return
    r = _d(g.get("residents"))
    n, rooms, taken, bare = (_int(r.get(k)) for k in ("n", "rooms", "taken", "roomless"))
    free, wanted = _int(h.get("free_bedrooms")), _int(h.get("rooms_wanted"))
    if None in (n, rooms, taken, bare, free, wanted):
        return
    empty = rooms - taken
    if empty > 0 and (wanted > free or not n):
        k = min(empty, max(1, wanted - free) if n else empty, 25)
        proposals.append(Proposal("taverns_rooms", {"type": "rent_rooms", "n": k, "back": True},
                                  (f"{wanted} household(s) of the fort have no bedroom" if n else "nobody but citizens lives here")
                                  + f" and {empty} guest room(s) stand empty: {k} back to the citizens", 6))
        return
    if bare > empty and not any(e.get("type") == "INN_TAVERN" and "NON_CITIZENS_ALLOWED" in _l(e.get("flags"))
                                for e in _l(_d(s.get("locations")).get("list")) if isinstance(e, dict)):
        notes.append(f"{bare} of {n} residents have no room, and no tavern lets them in to give them one")
        return
    spare = free - wanted - int(ctx.cfg.get("taverns_rooms_spare", 2))
    k = min(max(0, bare - empty), spare, 25)
    if k > 0:
        proposals.append(Proposal("taverns_rooms", {"type": "rent_rooms", "n": k},
                                  f"{bare} of {n} residents have no room and {free} bedrooms stand free: {k} put to the tavern as "
                                  "guest rooms (DF gives them out itself)", 6))
    elif bare > empty:
        notes.append(f"{bare} of {n} residents have no room, and no bedroom can be spared for them ({free} free, "
                     f"{wanted} wanted by citizens)")


# --- guests who are more than they seem --------------------------------------------------------------------

def _marked(s: dict) -> list:
    return [r for r in _l(_d(_sec(s, "guests")).get("marked")) if isinstance(r, dict)]


def vampire_guest(s: dict, cfg) -> bool:
    return _on(cfg, "taverns_marked_on") and any("vampire" in _l(r.get("kinds")) for r in _marked(s))


def marked_note(s: dict, ctx, proposals: list, notes: list) -> None:
    if not _on(ctx.cfg, "taverns_marked_on"):
        return
    said = []
    for r in _marked(s):
        k = _l(r.get("kinds"))
        said.append(f"{r.get('name')} " + ("is a vampire" if "vampire" in k else f"is after {r.get('artifact') or 'an artifact'}"
                                           if "thief" in k else "goes by another's name"))
    if said:
        notes.append("among the visitors: " + "; ".join(said[:4]) + (f" and {len(said) - 4} more" if len(said) > 4 else ""))


# --- bookkeeping --------------------------------------------------------------------------------------------

def _seek(memory, names, now: int) -> None:
    names = [n for n in names if n]
    if names:
        book = dict(_d(getattr(memory, "artifacts_sought", None)), **{str(n)[:60]: now for n in names})
        memory.artifacts_sought = dict(sorted(book.items(), key=lambda kv: kv[1])[-SOUGHT_KEEP:])


def note(s: dict, x: dict, memory, cfg) -> None:
    """Before planning: what the plotters are after; the hospitals the AI shut, forgotten when the Rules line changes."""
    now, line = abs_tick(s), _d(s.get("settings")).get("taverns")
    if _int(now) is None:
        return
    if _on(cfg, "taverns_marked_on"):
        _seek(memory, [r.get("artifact") for r in _marked(s) if "thief" in _l(r.get("kinds"))], now)
    if line and x.get("hospital_line") not in (None, line):
        # what stands shut stays the AI's own; what you opened may be shut again
        from planner_taverns import _locations
        shut = {str(e["id"]) for e in _locations(s) if e.get("type") == "HOSPITAL" and "VISITORS_ALLOWED" not in e["flags"]}
        x["hospitals"] = {k: v for k, v in _d(x.get("hospitals")).items() if k in shut}
    if line:
        x["hospital_line"] = line


def record(action: dict, reply: dict, memory, x: dict, now: int) -> None:
    r = _d(reply)
    if r.get("ok") is not True or action.get("dry_run"):
        return
    if action.get("type") == "location_access" and action.get("hospital"):
        book = dict(_d(x.get("hospitals")))
        for i in _l(r.get("changed")):
            if action.get("visitors"):
                book.pop(str(i), None)
            else:
                book[str(i)] = now
        x["hospitals"] = book
    elif action.get("type") == "answer_petition" and action.get("sought"):
        _seek(memory, [action["sought"]], now)
