"""The ruler's word held against the game (0.110, packages 2.8 and 4.7). What a report shows, never what an answer said.

    judge(s, memory, lease, now, cfg)      a hall's lease at its number: "wait", ("part", why) or None (nothing against it)
    note_deaths(s, memory, cfg, now)       the fort's dead of the last weeks: "", "pause" or "stop" (kept: grief(memory))
    look(s, memory, book, cfg, now)        the decrees and names the game took, read back: the events
    refused(memory, book, decree, now)     a decree the game will not have
    closed(events, s, memory, cfg, now)    a hall's lease ended: its name goes on the hall, and the story hears of it
    name_steps(s, memory, cfg, now)        the steps that put the names on
    undertakings(memory)                   the last works with their place on the map (for the saga and the camera)
    camera(memory, cfg, now)               (0.111, 4.7) his levels by name, and what his ended works came to, for lua/ai-camera-taste

Evidence: the run of 24 Dec (0.109.4, 200 days). A library was "kept" 27 seconds after its level was closed as stalled
with 11 of 13 pieces standing; its name, House of Ink, stood in our logs only; two rooms "of their own" were the
fort's public dining halls. Fort B (0.109.0) lost 14 dwarves in the year 255, and nothing would have told its ruler.
A field an older bridge does not send changes nothing.
"""

from __future__ import annotations

from digest import _d, _l
from ruler_place import side

__all__ = ["CONFIG", "judge", "note_deaths", "grief", "look", "refused", "closed", "name_steps", "named", "undertakings", "note_asked", "camera"]

DAY = 1200
CONFIG = {
    "ruler_honest_on": True,          # 2.8, the master: off is 0.109.5's word on halls, decrees, rooms and the dead
    "ruler_piece_days": 28,           # a hall closed as finished with pieces missing: so long for them to come, then "part"
    "ruler_use_days": 28,             # a whole hall nobody was seen in: so long, then "part"
    "ruler_deaths_days": 28,          # the dead are counted over so many days
    "ruler_deaths_pause": 2,          # so many of them: his work rests until none has died for so long...
    "ruler_deaths_stop": 3,           # ...so many (and this share of the fort): the undertaking is given up, without blame
    "ruler_deaths_share": 0.04,
    "ruler_decree_look_days": 14,     # a decree the game said yes to is looked for this long, then asked once more
    "ruler_names_on": True,           # 4.7: an undertaking's name on its hall, and its story told
    "ruler_camera_on": True,          # (0.111, 4.7) his works on camera by their names: begun, dug out, and what stands at the end
}
USED = ("temple", "tavern", "library", "dining")          # (a jail or a range may well stand empty)
HALLS = USED + ("jail", "archery", "craft", "nature", "landmark", "great_hall", "petition")
NAME_TRIES = 3
KEEP = 6


def _hnum(v):
    return v if type(v) in (int, float) and v == v and abs(v) < 1e12 else None


def _limit_of(cfg, key):
    v = _hnum(_d(cfg).get(key))
    return CONFIG[key] if v is None else v


def honest(cfg) -> bool:
    return _d(cfg).get("ruler_honest_on", True) is True


# --- the hall -----------------------------------------------------------------------------

def hall_row(s, memory, lease_id) -> dict | None:
    """What stands of the lease's own hall (lua ai-builder-ruler ruler_halls)."""
    pid = _d(_d(side(memory).get("starts")).get(str(lease_id))).get("project")
    if pid is None:                            # (0.110 8.6: a landmark's level is begun by the landmarks' own rule)
        pid = next((_d(w).get("project") for w in _d(side(memory).get("works")).values() if _d(w).get("id") == lease_id), None)
    if pid is None:
        return None
    return next((r for r in _l(_d(_d(s).get("projects")).get("ruler_halls")) if isinstance(r, dict) and r.get("id") == pid), None)


def missing(row: dict) -> tuple[int, int] | None:
    """(standing, wanted) of its furniture. Doors are left out of what was promised: one that met a doorway of the
    level beside it is never placed (a tavern of 43 pieces, 42 placed). None: not told."""
    done, placed = _hnum(row.get("done")), _hnum(row.get("placed"))
    if done is None or placed is None:
        return None
    plan = _d(row.get("promised"))
    want = 0 if row.get("kind") == "workshops" else sum(int(_hnum(n) or 0) for k, n in plan.items() if k != "Door")
    return int(done), int(max(placed, want))


def judge(s, memory, lease, now, cfg):
    """Asked for a lease whose number may be reached: is the hall there, whole and in use?"""
    ident, kind = _d(lease).get("id"), _d(lease).get("kind")
    row = hall_row(s, memory, ident) if kind in HALLS else None
    got = missing(row) if row else None
    book = side(memory).setdefault("halls", {})
    if got is None:
        # (one look without the hall proves nothing: what was last seen of it stands. Never seen: an older bridge)
        r = _d(book.get(str(ident)))
        got = (r["done"], r["want"]) if kind in HALLS and None not in (_hnum(r.get("done")), _hnum(r.get("want"))) else None
        if got is None:
            return None
        row = {"used": r.get("use")}         # (gone from the list it is being furnished no more: its month runs)
    for k in [k for k in book if k != str(ident)][:-KEEP]:
        book.pop(k)
    r = book.setdefault(str(ident), {})
    r.update(done=got[0], want=got[1], use=row.get("used"))
    if row.get("phase") == "furnish":
        r.pop("left", None)
        return "wait"
    if got[0] < got[1]:
        r.pop("stood", None)
        left = r["left"] = r["left"] if type(r.get("left")) is int and r["left"] <= now else now
        return "wait" if now - left < _limit_of(cfg, "ruler_piece_days") * DAY else ("part", f"unfinished: {got[0]} of {got[1]} pieces")
    stood = r["stood"] = r["stood"] if type(r.get("stood")) is int and r["stood"] <= now else now
    if row.get("used") is True:
        r["used"] = True
    if kind not in USED or r.get("used") or not isinstance(row.get("used"), bool):
        return None
    return "wait" if now - stood < _limit_of(cfg, "ruler_use_days") * DAY else ("part", "whole, but nobody uses it")


# --- the dead -----------------------------------------------------------------------------

def _count_dead(s) -> tuple[int, int] | None:
    """(the year they are counted from, how many) without those old age took."""
    d = _d(_d(_d(s).get("dead")).get("deaths"))
    n, since = _hnum(d.get("n")), d.get("since_year")
    if n is None or type(since) is not int or "dead" in _d(_d(s).get("_errors")):
        return None
    return since, max(0, int(n - (_hnum(_d(d.get("by_cause")).get("OLD_AGE")) or 0)))


def note_deaths(s, memory, cfg, now) -> str:
    """The report counts the dead of this year and the last: what is new since the last look is of today."""
    own = side(memory)
    if not honest(cfg):
        own.pop("deaths", None)
        return ""
    b, got = _d(own.get("deaths")), _count_dead(s)
    at = [x for x in _l(b.get("at")) if isinstance(x, list) and len(x) == 2 and type(x[0]) is int
          and 0 <= now - x[0] < _limit_of(cfg, "ruler_deaths_days") * DAY]
    if got is not None:
        since, n = got
        had = b["n"] if type(b.get("n")) is int else n
        old, seen = (int(_hnum(b.get(k)) or 0) for k in ("old", "in"))
        fresh = 0
        if b.get("y") == since:
            fresh = n - had
        elif type(b.get("y")) is int and since == b["y"] + 1:
            # a new year drops the oldest from the count: those known to be its own (`old`) are taken off what was
            # counted. The rest of what is new died since the last look (`in`: seen dying in the year now the older one)
            fresh, old, seen = n - max(0, had - old), seen, 0
        else:
            old = seen = 0
        if fresh > 0:
            at.append([now, fresh])
            seen += fresh
        b = {**b, "y": since, "n": n, "old": old, "in": seen}
    elif not b:
        return ""
    dead, was = sum(x[1] for x in at), b.get("word", "")
    people = _hnum(_d(_d(s).get("dwarves")).get("total")) or 0
    stop = max(_limit_of(cfg, "ruler_deaths_stop"), people * _limit_of(cfg, "ruler_deaths_share"))
    # (off only when the whole window is clear: one more death in it holds what stands)
    word = "stop" if dead >= stop or was == "stop" and dead else "pause" if dead >= _limit_of(cfg, "ruler_deaths_pause") or was and dead else ""
    own["deaths"] = {**b, "at": at[-12:], "word": word, "dead": dead}
    return word


def grief(memory) -> str:
    return str(_d(side(memory).get("deaths")).get("word") or "")


# --- decrees ------------------------------------------------------------------------------

def _failed_section(s, name) -> bool:
    v = _d(s).get(name)
    return name in _d(_d(s).get("_errors")) or not isinstance(v, (dict, list)) or "error" in v


def note_asked(s, memory, decrees) -> None:
    """What the slabs' numbers were when one was first asked for: the change afterwards is its proof."""
    base = side(memory).setdefault("slabs", {})
    for d in decrees:
        if str(d.get("id")).startswith("slab:") and d.get("did") is None and not _failed_section(s, "supplies") and not _failed_section(s, "dead"):
            base[str(d["id"])] = [_hnum(s["supplies"].get("memorial_slabs")) or 0, _hnum(s["dead"].get("memorial_orders")) or 0]


def name_seen(s, ident, what) -> bool | None:
    """Does the hall or the squad carry the name? None: the report can't tell."""
    kind, _, key = str(ident).partition(":")
    where = {"name_hall": ("locations", "list"), "name_squad": ("military", "squads")}.get(kind)
    if where is None or _failed_section(s, where[0]):
        return None
    row = next((x for x in _l(s[where[0]].get(where[1])) if isinstance(x, dict) and str(x.get("id")) == key), None)
    return None if row is None or not isinstance(row.get("name"), str) else str(what) in row["name"]


def carried_out(s, memory, d) -> bool | None:
    """Does this report show it? None: the report can't tell."""
    ident, what = str(d.get("id")), d.get("what")
    kind, _, key = ident.partition(":")
    if kind == "room":
        rows = _d(_d(s).get("projects")).get("ruler_rooms")
        row = next((r for r in reversed(_l(rows)) if isinstance(r, dict) and str(r.get("unit_id")) == key and r.get("kind") == what), None)
        return None if row is None else row.get("owner") == row.get("unit_id")
    if kind == "slab":
        base = _l(_d(side(memory).get("slabs")).get(ident))
        if len(base) != 2 or _failed_section(s, "supplies") or _failed_section(s, "dead"):
            return None
        ready, orders = _hnum(s["supplies"].get("memorial_slabs")) or 0, _hnum(s["dead"].get("memorial_orders")) or 0
        return ready < base[0] if key == "raise" else orders > base[1] or ready > base[0]
    return name_seen(s, ident, what)


def look(s, memory, book, cfg, now) -> list[dict]:
    """The decrees the game took: seen in the report, asked once more, or told as not seen."""
    if not honest(cfg):
        return []
    out = []
    for d in _l(book.get("decrees")):
        if d.get("seen") is not None or d.get("gone") is not None or type(d.get("did")) is not int:
            continue
        shown = carried_out(s, memory, d)
        if shown:
            d["seen"] = now
            out.append({"event": "decree", "id": d["id"], "kind": d["kind"], "what": d["what"], "result": "seen"})
        elif now - d["did"] >= _limit_of(cfg, "ruler_decree_look_days") * DAY:
            if shown is False and not d.get("tries"):
                d["did"], d["tries"] = None, 1                    # (once more)
            else:
                d["gone"] = now
                if shown is False:
                    _not_given(memory, d)
                out.append({"event": "decree", "id": d["id"], "kind": d["kind"], "what": d["what"],
                            "result": "lost" if shown is False else "unread"})
    return out


def _not_given(memory, d) -> None:
    """The honour a report shows was never had may be offered again. (One nobody can read stays given: the game said yes.)"""
    kind, _, key = str(d.get("id")).partition(":")
    key = {"room": key, "name_hall": f"hall:{key}", "name_squad": f"squad:{key}"}.get(kind)
    given = _d(side(memory).get("given"))
    if key in given:
        left = [x for x in _l(given[key]) if x != d.get("what")]
        side(memory)["given"] = {**{k: v for k, v in given.items() if k != key}, **({key: left} if left else {})}


def refused(d: dict, reply, now) -> list[dict]:
    """The game's plain no (a name the owner gave, a room already his): asked three times, not for sixty days."""
    r = _d(reply)
    if r.get("rejected") is not True or r.get("waiting"):
        return []
    d["no"] = (d["no"] if type(d.get("no")) is int else 0) + 1
    if d["no"] < NAME_TRIES:
        return []
    d["gone"] = now
    return [{"event": "decree", "id": d["id"], "kind": d["kind"], "what": d["what"], "result": "refused",
             "why": str(r.get("error") or "")[:120]}]


# --- the name on the hall, and the story ----------------------------------------------------

def undertakings(memory) -> list[dict]:
    """The last works, oldest first: {"id", "name", "kind", "title", "stage" (begun, finished, named), "at", "project", "x", "y",
    "z", "zones", "result", "done", "want"}; a field not known is left out."""
    return [x for x in _l(side(memory).get("told")) if isinstance(x, dict)]


def _told(memory, x: dict, now, **more) -> dict:
    own = side(memory)
    rows = [r for r in undertakings(memory) if r.get("id") != x["id"]]
    old = next((r for r in undertakings(memory) if r.get("id") == x["id"]), {})
    row = {**old, **{k: v for k, v in {**x, **more}.items() if v not in (None, "", [])}, "at": now}
    own["told"] = (rows + [row])[-KEEP:]
    return {"event": "undertaking", **row}


def begun(s, memory, book, cfg, now) -> list[dict]:
    """The level of an open lease stands on the map for the first time."""
    if _d(cfg).get("ruler_names_on", True) is not True:
        return []
    out, had = [], {x.get("id") for x in undertakings(memory)}
    from ruler_place import own_project
    p = own_project(s)
    for e in _l(book.get("leases")):
        pid = _d(_d(side(memory).get("starts")).get(str(e.get("id")))).get("project")
        if e.get("id") in had or p is None or pid is None or p.get("id") != pid:
            continue
        out.append(_told(memory, {"id": e["id"], "name": e.get("name"), "kind": e.get("kind"), "title": e.get("title"),
                                  "project": pid, "z": p.get("z")}, now, stage="begun"))
    return out


def closed(events, s, memory, cfg, now) -> list[dict]:
    if _d(cfg).get("ruler_names_on", True) is not True:
        return []
    out = []
    for e in events:
        r = _d(e.get("row"))
        if e.get("event") != "closed" or r.get("result") not in ("met", "part") or not r.get("did"):
            continue
        row = hall_row(s, memory, r["id"])
        if row is None:
            continue
        kind = str(r.get("row") or "").partition(":")[2]
        got = missing(row) or (None, None)
        x = {"id": r["id"], "name": r.get("name"), "kind": {"workshops": "craft"}.get(row.get("kind"), row.get("kind") or kind),
             "project": row.get("id"), "x": row.get("x"), "y": row.get("y"), "z": row.get("z"), "zones": _l(row.get("zones"))[:4],
             "result": r["result"], "done": got[0], "want": got[1]}
        out.append(_told(memory, x, now, stage="finished"))
        if r.get("name") and x["zones"] and row.get("kind") != "bedrooms":
            own = side(memory)
            own["names"] = [n for n in _l(own.get("names")) if _d(n).get("id") != r["id"]][-2:] + [
                {"id": r["id"], "name": r["name"], "project": row.get("id"), "zones": x["zones"], "at": now, "no": 0}]
    return out


def _location_of(s, zones) -> int | None:
    for x in _l(_d(_d(s).get("locations")).get("list")):
        if isinstance(x, dict) and type(x.get("id")) is int and set(_l(x.get("zones"))) & set(zones):
            return x["id"]
    return None


def _shown_name(s, n) -> str | None:
    row = next((r for r in _l(_d(_d(s).get("projects")).get("ruler_halls")) if _d(r).get("id") == n.get("project")), None)
    return None if row is None else str(row.get("name") or "")


def named(s, memory, cfg, now) -> list[dict]:
    """A name read on its hall: told, and off the list. One not taken after sixty days is let go."""
    own, out, kept = side(memory), [], []
    for n in _l(own.get("names")):
        if not isinstance(n, dict) or type(n.get("at")) is not int or not 0 <= now - n["at"] < 60 * DAY or (n.get("no") or 0) >= NAME_TRIES:
            continue
        if n.get("did") and _shown_name(s, n) == n["name"]:
            out.append(_told(memory, {"id": n["id"], "name": n["name"]}, now, stage="named"))
            continue
        if n.get("did") and now - n["did"] > _limit_of(cfg, "ruler_decree_look_days") * DAY:
            n = dict(n, did=None, no=(n.get("no") or 0) + 1)
        kept.append(n)
    if own.get("names") or kept:
        own["names"] = kept
    return out


def name_steps(s, memory, cfg, now) -> list:
    if _d(cfg).get("ruler_names_on", True) is not True:
        return []
    from ruler_push import _proposal
    out = []
    for n in _l(side(memory).get("names")):
        if n.get("did") or not _l(n.get("zones")):
            continue
        at = _location_of(s, n["zones"])
        where = {"location_id": at} if at is not None else {"zone_id": n["zones"][0]}
        out.append(_proposal({"type": "name_hall", **where, "name": n["name"], "undertaking": n["id"]},
                             f"the ruler's {n['name']} stands: its name goes on the hall"))
    return out[:1]


def note_named(action, reply, memory, now) -> None:
    ident = _d(action).get("undertaking")
    for n in _l(side(memory).get("names")) if ident is not None else ():
        if n.get("id") == ident:
            if _d(reply).get("ok") is True:
                n["did"] = now
            elif _d(reply).get("rejected"):
                n["no"] = (n.get("no") or 0) + 1


# --- on camera (0.111) ----------------------------------------------------------------------

TALE_DAYS = 10          # an ended work is news this long (the camera shows it once)


def camera(memory, cfg, now) -> dict:
    """{"his": {level id: name}, "tales": [{"key", "x", "y", "z", "label", "sub"}]}; {} switched off or with nothing to tell.
    A work is "finished" only when his promise was met; one that stands in part is said so."""
    if _d(cfg).get("ruler_camera_on", True) is not True or _d(cfg).get("ruler_mode", "off") == "off":
        return {}
    ext = _d(getattr(memory, "ext", None))
    slot, his, tales = _d(ext.get("ruler_slot")), {}, []
    leases = {str(_d(e).get("id")): _d(e) for e in _l(_d(ext.get("ruler")).get("leases"))}
    for ident, e in leases.items():
        pid = _d(_d(slot.get("starts")).get(ident)).get("project")
        if pid is None:
            pid = next((_d(w).get("project") for w in _d(slot.get("works")).values() if str(_d(w).get("id")) == ident), None)
        if type(pid) in (int, float) and isinstance(e.get("name"), str) and e["name"]:
            his[str(int(pid))] = e["name"][:60]
    for x in _l(slot.get("told")):
        x = _d(x)
        if x.get("stage") not in ("finished", "named") or not isinstance(x.get("name"), str):
            continue
        if type(x.get("project")) in (int, float):
            his[str(int(x["project"]))] = x["name"][:60]
        if any(type(x.get(k)) is not int for k in ("x", "y", "z", "at")) or not 0 <= now - x["at"] < TALE_DAYS * DAY:
            continue
        done, want = _hnum(x.get("done")), _hnum(x.get("want"))
        whole = x.get("result") == "met"
        part = f" stands, {int(done)} of {int(want)} pieces in place" if None not in (done, want) and done < want else " stands, but nobody uses it yet"
        what = str(x.get("title") or str(x.get("kind") or "hall").replace("_", " "))
        tales.append({"key": str(x.get("id")), "x": x["x"], "y": x["y"], "z": x["z"], "label": x["name"] + (" is finished" if whole else part),
                      "sub": f"the ruler's work: {what[:1].lower()}{what[1:]}"[:90]})
    return {"his": his, "tales": tales[-3:]} if his or tales else {}
