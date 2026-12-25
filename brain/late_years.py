"""What an old fort becomes (0.111, 7.3): quirks and ages of years 5 to 12.

Fort A's facts through 0.110's rules: from 253 on one quirk a year made room for another, but the
same four came round again and again (Nobles' Pride 258, Proud of its Legend 260, Scholars' Hold
262), because every quirk was one a young fort can earn; and its ages were numbers in all six forts
("The Age of the Fifth Year", "The Quiet Age"). With `saga_late_on`:

  quirks   those marked "late" in choices.json are earned by what only years give: the fort's age, marches
           home, treasures made, children born, moons lived through, a long peace, the crown, many legends, a
           hundred citizens, five sieges. Each does something by a rule the fort's quirks had already.
           One that made room stays away REST_YEARS_LATE years.
  names    a late quirk has six names, one for each of the six forts (fort_seed.share).
  ages     named after what is the fort's own: its newest treasure, its monarch or mayor, the site it
           marched on; a quiet age after one of twelve words, begun at another word in each fort.
  hermits  a fort that has traded and whose Trade focus is not below 0 is no Hermit Kingdom because no
           caravan came for five years: that quirk would forbid trade for good.

Off: as 0.110. ext["saga"]["count"]: {kind of saga row: how many}, and the last march's site (f_saga).
"""

from __future__ import annotations

from util import as_dict as _d, as_list as _l, is_int as _int

REST_YEARS_LATE = 8
COUNTED = ("raid", "turned", "birth", "wedding", "curse")
QUIET = ("The Quiet Age", "The Long Evening", "The Age of Lamps", "The Still Years", "The Age of Bread and Ale", "The Unhurried Years",
         "The Age of Open Doors", "The Soft Winters", "The Age of Small Hammers", "The Years of Dust", "The Age of Old Songs",
         "The Sleeping Years")


def late_on(cfg: dict | None = None) -> bool:
    import character
    if cfg is None:
        try:
            from planner_core import PLANNER_CONFIG as cfg
        except Exception:  # noqa: BLE001  (a tool without the planner)
            return False
    return character.on(cfg) and cfg.get("saga_late_on") is True


def count(rows: list) -> dict:
    """The saga's rows an old fort is told by."""
    out = {k: 0 for k in COUNTED}
    for r in rows:
        k = r.get("kind")
        if k in out:
            out[k] += 1
        if k == "raid" and r.get("site"):
            out["site"] = str(r["site"])[:40]
    return out


def facts(history: dict, state: dict, ext) -> dict:
    """The numbers the late quirks ask for (only those that are known)."""
    from fort_people import fort_people
    f: dict = {}
    bad = set(_d(state.get("_errors")))
    year = _d(state.get("date")).get("year")
    first = [e["year"] for e in _l(history.get("eras")) if isinstance(e, dict) and _int(e.get("year"))]
    if first and _int(year):
        f["fort_years"] = max(0, year - min(first))
    if "dwarves" not in bad and _int(fort_people(state)):
        f["citizens"] = fort_people(state)
    court = state.get("noble_demands")
    if "noble_demands" not in bad and isinstance(court, dict) and "capital" in court:
        f["crowned"] = 1 if court["capital"] is True else 0
    arts = _d(state.get("artifacts")).get("artifacts")
    if "artifacts" not in bad and isinstance(arts, list):
        f["treasures"] = sum(1 for a in arts if isinstance(a, dict) and a.get("mine") is True)
    n = _d(_d(_d(ext).get("saga")).get("count"))
    for fact, k in (("marches", "raid"), ("moons", "turned"), ("births", "birth")):
        if _int(n.get(k)):
            f[fact] = n[k]
    return f


def no_hermit(qid: str, traits: dict, f: dict) -> bool:
    v = _d(traits).get("trade", 0)
    return qid == "hermit_kingdom" and (f.get("trades") or 0) > 0 and (v if isinstance(v, (int, float)) else 0) >= 0


def own_name(q: dict, seed) -> str:
    """A late quirk's name in this fort."""
    import character
    i, names = character.share(seed), _l(q.get("names"))
    return names[i] if i is not None and i < len(names) else str(q.get("name"))


def _mayor(state: dict) -> str | None:
    if "nobles" in _d(state.get("_errors")):
        return None
    held = {str(n.get("position")): str(n.get("name") or "") for n in _l(state.get("nobles")) if isinstance(n, dict)}
    for k in ("MONARCH", "DUKE", "COUNT", "BARON", "MAYOR", "EXPEDITION_LEADER"):
        name = " ".join(held.get(k, "").split(",")[0].split('"')[0].split())
        if name:
            return name
    return None


def _taken(history: dict, title: str) -> bool:
    return any(_d(e).get("title") == title for e in _l(history.get("eras")))


def _treasure(history: dict, state: dict) -> str | None:
    """The fort's newest treasure with a name no age has yet."""
    mine = [a for a in _l(_d(state.get("artifacts")).get("artifacts")) if isinstance(a, dict) and a.get("mine") is True and a.get("name")]
    mine.sort(key=lambda a: a["id"] if _int(a.get("id")) else -1, reverse=True)
    return next((t for t in (f"The Age of {' '.join(str(a['name']).split())}" for a in mine) if len(t) <= 60 and not _taken(history, t)), None)


def title(what: str, old: str, history: dict, state: dict, ext) -> str:
    """An age's name of the fort's own; `old` when there is none."""
    import character
    new = None
    if what == "treasure":
        new = _treasure(history, state)
    elif what in ("jubilee", "crown"):
        who = _mayor(state)
        new = f"The {'Royal ' if what == 'crown' else ''}Age of {who}" if who else None
    elif what == "march":
        site = _d(_d(_d(ext).get("saga")).get("count")).get("site")
        new = f"The Age after the March on {site}" if site else None
    elif what == "quiet":
        n = sum(1 for e in _l(history.get("eras")) if _d(e).get("event") == "quiet")
        new = QUIET[(2 * (character.share(history.get("seed")) or 0) + n) % len(QUIET)]
    new = character.whole(new, 60) if new else None
    return new if new and not _taken(history, new) else old
