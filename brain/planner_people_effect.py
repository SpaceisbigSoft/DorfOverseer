"""(0.112, 6.1) The care for the unhappy, judged man by man by the stress itself.

119 season reports of A, B, C and F (years 252 to 257), 441 pairs "one of the eight worst, a season later", the median
change of DF's stress in a season (and who fell by over 1,000):

    stress           in a squad        at his work       lighter days      recreation burrow
    50,000 and up    -2,660 (62%)      -620 (36%)        -8,020 (73%)      -5,820 (66%)
    20 to 50,000       -200 (48%)    -2,090 (53%)        -2,410 (62%)      -2,190 (56%)
    10 to 20,000        +40 (21%)      -110 (34%)          -125 (36%)        -316 (45%)
    off the list         0 of 68         51 of 153          1 of 12           3 of 23        (10 to 20,000)

So lighter days are the best cure there is for the worst; of 18 that ended, 9 ended "better", after 52 to 1,271 days (median
241). 0.111 ended them after half a year because LONG-TERM stress rose: it rises for everyone who is still very unhappy,
mending or not. And a plain unhappy soldier stays one: not one of 68 left the list. The burrow does little for the plain
unhappy, who took up to a fifth of B's fort off its work.
  * `note`: the stress of each of the worst, a mark every 28 days, a year back
  * `still`: has it stood still for so many days? (planner_stress_years.stuck ends lighter days by it)
  * `places`: lighter days for each of the miserable, a tenth of the fort and eight at most (four were full in B, for years)
  * `soldiers`: who has been unhappy in a squad for half a year without mending goes home (one a month)
  * `mending`: who is on lighter days or still unhappy is not drafted (game 2, 1 Limestone: Alath, B's longest unhappy, was
    put into a squad off his lighter days, and sent home three weeks later)
  * `plain`: the burrow is for the very unhappy and the lonely
  * trials: each cure is judged on its man 28 days later, beside those left alone; the journal and `words` tell it.

ext["health"]["people"] = {marks: {id: [[tick, stress], ...]}, open: {id: {kind, at, was, who}}, tally: {kind: {verdict: n}}, sent: tick, home: [id]}"""

from __future__ import annotations

from digest import _d, _l
from planner_health_switch import health_on

__all__ = ["note", "still", "places", "soldiers", "mending", "plain", "record", "words"]

DAY = 1200
MARK, KEEP, GONE = 28, 336, 56          # days: between two marks, how far back, how long one unseen is remembered
STEP = 2000                             # a fall that counts, in a season
LISTED = 8                              # the report's list of the worst is full from here (ai-society-needs)
JUDGE = 28
KINDS = {"quiet": "lighter days", "out": "out of the squad", "burrow": "the recreation burrow", "alone": "left at their work", "squad": "left in a squad"}


def _peopleef_whole(v):
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def _book(memory) -> dict:
    ext = getattr(memory, "ext", None)
    return ext.setdefault("health", {}).setdefault("people", {}) if isinstance(ext, dict) else {}


def _worst(s: dict) -> dict | None:
    """{id: row with its stress} of the citizens this report names; None when it wasn't read."""
    if {"needs", "minds"} & set(_d(s.get("_errors"))) or not isinstance(_d(s.get("needs")).get("stressed"), list):
        return None
    out = {}
    for r in _l(_d(s.get("minds")).get("list")):
        if _peopleef_whole(_d(r).get("id")) is not None and _peopleef_whole(r.get("stress_now")) is not None:
            out[r["id"]] = r
    for x in _l(_d(s.get("needs")).get("stressed")):
        if _peopleef_whole(_d(x).get("id")) is not None and _peopleef_whole(x.get("stress_now")) is not None:
            out[x["id"]] = {**out.get(x["id"], {}), **x}
    return out


def _judged(e: dict, row, full: bool) -> str:
    if row is None:
        return "unread" if full else "better"             # not among the worst any more
    step = max(1000, e["was"] * 0.03)
    return "helped" if e["was"] - row["stress_now"] >= step else "hurt" if row["stress_now"] - e["was"] >= step else "none"


def note(s: dict, memory, cfg: dict, now: int) -> list[dict]:
    """Every cycle: the marks renewed, the due trials judged. The journal's lines."""
    if not health_on(cfg, "health_people_on"):
        _book(memory).pop("home", None)
        return []
    rows, book, lines = _worst(s), _book(memory), []
    if rows is None:
        return []
    full = len(_l(_d(s.get("needs")).get("stressed"))) >= LISTED
    marks = {k: v for k, v in _d(book.get("marks")).items()
             if isinstance(v, list) and v and all(isinstance(m, list) and len(m) == 2 and _peopleef_whole(m[0]) is not None and m[0] <= now for m in v)}
    for k in list(marks):
        marks[k] = [m for m in marks[k] if now - m[0] < KEEP * DAY]
        if not marks[k] or int(k) not in rows and (not full or now - marks[k][-1][0] >= GONE * DAY):
            del marks[k]
    for i, r in rows.items():
        m = marks.setdefault(str(i), [])
        if not m or now - m[-1][0] >= MARK * DAY:
            m.append([now, r["stress_now"]])
    book["marks"] = marks
    open_ = book["open"] = {k: e for k, e in _d(book.get("open")).items()
                            if isinstance(e, dict) and e.get("kind") in KINDS and _peopleef_whole(e.get("at")) is not None and e["at"] <= now and _peopleef_whole(e.get("was"))}
    for k, e in list(open_.items()):
        if now - e["at"] < JUDGE * DAY:
            continue
        del open_[k]
        v = _judged(e, rows.get(int(k)), full)
        if v == "unread":
            continue
        t = book.setdefault("tally", {}).setdefault(e["kind"], {})
        t[v] = (_peopleef_whole(t.get(v)) or 0) + 1
        if e["kind"] not in ("alone", "squad"):
            lines.append({"kind": "care", "what": "person: " + KINDS[e["kind"]], "who": e.get("who"), "unit": int(k), "before": e["was"],
                          "after": _d(rows.get(int(k))).get("stress_now"), "days": (now - e["at"]) // DAY, "verdict": v})
    quiet = {_d(r).get("id") for r in _l(_d(s.get("minds")).get("list"))} - {None}
    book["home"] = sorted(quiet | {i for i, r in rows.items() if not r.get("squad") and r["stress_now"] >= 10000}) if health_on(cfg, "health_people_soldier_on") else []
    digs = {_d(r).get("id") for r in _l(_d(s.get("dig_crew")).get("mend"))}        # (0.118) told by planner_minds_pick.journal
    for i in digs:
        open_.pop(str(i), None)
    for i, r in rows.items():                 # those nothing is done for: what a month does by itself
        if str(i) not in open_ and i not in quiet and i not in digs and r["stress_now"] >= 10000 and not r.get("child"):
            open_[str(i)] = {"kind": "squad" if r.get("squad") else "alone", "at": now, "was": r["stress_now"]}
    return lines


def record(a: dict, r: dict, memory, now: int) -> None:
    """A cure the game took: the man's trial opens."""
    book = _book(memory)
    marks, who = _d(book.get("marks")), []
    if not marks:
        return
    if a.get("type") == "mind_quiet" and a.get("release") is not True:
        who, kind = [a.get("unit_id")], "quiet"
    elif a.get("type") in ("stress_release", "captain_relief"):
        who, kind = [a.get("unit_id")], "out"
        if a.get("stuck"):
            book["sent"] = now
    elif a.get("type") == "recreation" and a.get("release") is not True:
        kind, names = "burrow", {str(n) for n in _l(r.get("added")) if isinstance(n, str) and not n.endswith(")")}
        who = [k for k, n in _d(book.get("names")).items() if n in names]
    for i in who:
        m = marks.get(str(i))
        if m:
            book.setdefault("open", {})[str(i)] = {"kind": kind, "at": now, "was": m[-1][1], "who": _d(book.get("names")).get(str(i)) or r.get("name")}


def names(s: dict, memory) -> None:
    """The names of the marked (the burrow's answer has names alone)."""
    book, rows = _book(memory), _worst(s)
    if rows is not None and book.get("marks"):
        book["names"] = {k: n for k, n in {**_d(book.get("names")), **{str(i): str(r.get("name") or i) for i, r in rows.items()}}.items() if k in book["marks"]}


def still(memory, uid, days: int, now: int) -> bool | None:
    """Has his stress stood still (or grown) over the last `days`? None: not known that long."""
    m = [x for x in _l(_d(_book(memory).get("marks")).get(str(uid))) if isinstance(x, list) and len(x) == 2]
    old = [x for x in m if now - x[0] >= days * DAY]
    if not old:
        return None
    return old[-1][1] - m[-1][1] < STEP * max(1, days // 84)


def places(s: dict, cfg: dict, most: int) -> int:
    """How many may have lighter days: each of the miserable, a tenth of the fort and eight at most."""
    if not health_on(cfg, "health_people_places_on"):
        return most
    d = _d(s.get("dwarves"))
    bad, total = _peopleef_whole(_d(d.get("stress")).get("miserable")) or 0, _peopleef_whole(d.get("total")) or 0
    return max(most, min(8, bad, total // 10))


def soldiers(s: dict, memory, cfg: dict, now: int) -> list:
    """Who has been unhappy in a squad for half a year (very unhappy: a season) and does not mend, one a month."""
    if not health_on(cfg, "health_people_on") or not health_on(cfg, "health_people_soldier_on"):
        return []
    sent = _peopleef_whole(_book(memory).get("sent"))
    if sent is not None and 0 <= now - sent < 28 * DAY:
        return []
    out = []
    for x in _l(_d(s.get("needs")).get("stressed")):
        if not isinstance(x, dict) or x.get("squad") is not True or x.get("leader") or x.get("child") or _peopleef_whole(x.get("id")) is None:
            continue
        days = {"very_unhappy": 84, "miserable": 84, "unhappy": 168}.get(x.get("stress"))
        if days and still(memory, x["id"], days, now):
            out.append(dict(x, stuck=days))
    return sorted(out, key=lambda x: (-(_peopleef_whole(x.get("stress_now")) or 0), x["id"]))


def mending(memory) -> list:
    """The ids no fill may draft: a squad is where the unhappy stay unhappy."""
    return [i for i in _l(_d(_d(_d(getattr(memory, "ext", None)).get("health")).get("people")).get("home")) if _peopleef_whole(i) is not None]


def plain(s: dict, cfg: dict, proposals: list, notes: list) -> None:
    """The burrow without the plain unhappy: only who is very unhappy, lonely or a soldier off duty is worth the work lost."""
    if not health_on(cfg, "health_people_plain_on"):
        return
    d = _d(_d(s.get("dwarves")).get("stress"))
    low = (_peopleef_whole(d.get("miserable")) or 0) + (_peopleef_whole(d.get("very_unhappy")) or 0)
    inside = _peopleef_whole(_d(_d(s.get("society")).get("recreation")).get("members")) or 0
    for p in list(proposals):
        a = _d(p.action)
        if a.get("type") != "recreation" or a.get("unhappy") is not True or a.get("release"):
            continue
        if low or inside or a.get("friends") or a.get("soldiers"):
            p.action = {k: v for k, v in a.items() if k != "unhappy"}
            p.reason += "; the plain unhappy stay at their work (a stay changed nothing for them)"
        else:
            proposals.remove(p)
            notes.append("the recreation burrow is left out: only plain unhappy civilians, whom a stay never helped")


def words(memory) -> str:
    """Which cure helped, beside those left alone, once enough are judged."""
    out = []
    for k, t in _d(_book(memory).get("tally")).items():
        n = sum(_peopleef_whole(v) or 0 for v in _d(t).values())
        if k in KINDS and n >= 5:
            good = (_peopleef_whole(t.get("helped")) or 0) + (_peopleef_whole(t.get("better")) or 0)
            out.append(f"{KINDS[k]} {good} of {n}")
    return "unhappy citizens better 28 days on: " + ", ".join(sorted(out)) if out else ""
