r"""The scenario bench's group `firsts` (0.109): features that were built and never seen working in a game.

    python brain\scenario_bench.py firsts --slot-dir ... --game-dir ... --save "autosave 3" --out-dir ... [--late-save PATH] [--minutes 90]
    python brain\scenario_bench.py firsts --saves --game-dir ...       (the old forts' saves it could use; plays nothing)

Two saves. EARLY is the slot's own (B's autosave 3: 11 dwarves, one year old, a messenger held, a temple, a
tavern; the overseer makes its first squad on the first day): the messenger and the names run there. It has no
artifact, no library, no hospital, too few dwarves for a hall of the ruler's or an inner depot (20) and is too
young for a renewal (3 years), so everything else runs on LATE: a fort of 5 Dec with 90-100 dwarves out of some game's
old-saves folder. Best is F's (99 dwarves, a library with its scribe, artifacts, free mechanisms); B's own of
that day has no library. A save that lacks what its scenario needs is void at once, and says what it lacks.

What is staged (lua/ai-scenario-firsts.lua, marked copies only) is raw goods, never the thing judged:
empty bags and gypsum for the hospital, sheets for the library, finer tables and chairs for the renewal.

How it is judged: note() writes the fields named in FIELD out of every cycle's own report to
firsts-watch.jsonl, in the overseer the bench starts; a verdict compares the first row with the later
ones. A fail carries `first.bundle`: those rows, the feature's journal lines, and for the messenger the
text of the World screen. This file imports nothing of the overseer's at its top (scenario_defs loads it).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import scenario_found as FO         # (0.113) a fort's first year
from util import as_dict as _d, as_list as _l

DAY = 1200
WATCH = "firsts-watch.jsonl"
SETTINGS = "firsts-run.json"
EARLY, LATE = "early", "late"
ROWS_KEEP, JOURNAL_KEEP, TEXT_MAX = 12, 14, 420

_RULER = {"ruler_mode": "scripted", "ruler_on": True, "ruler_arm_days": 2}


def _entry(feature, about, days, save=LATE, stage=None, **more) -> dict:
    return {"about": about, "stage": stage, "when": {"day": 1 if stage else 0}, "days": days, "save": save,
            "rule": {"kind": "first", "feature": feature}, **more}


# in the order they are played: the short ones first, the long dig last
SCENARIOS: dict[str, dict] = {
    "first_contact": _entry(
        "contact", "the messenger sent by the World screen, home again, and the site no longer NoContact", 18, EARLY,
        # (three bench runs of 23 Dec: named two weeks before, he left on day 9 and was home 9 days later)
        config={"contact_initial_gap_days": 1}),
    "first_names": _entry(
        "names", "the free ruler names a hall and a squad, and the game shows both names", 10, EARLY,
        ruler=dict(_RULER), ask={"firsts": True}),
    "first_display": _entry(
        "display", "one of the fort's own artifacts stands on a display", 28,
        config={"artifacts_wait_minutes": 1}),                  # (six real minutes are 30 game days on the bench)
    "first_renewal": _entry(
        "renewal", "finer tables and chairs lie in store: old ones of a hall give way to them", 35,
        stage=("goods", {"what": "furniture", "count": 4}), config={"renewal_kinds": ["furniture"]}),
    "first_hospital": _entry(
        "hospital", "with bags and gypsum in store: the hospital short of nothing, plaster too, and all of it carried in", 35,
        stage=("goods", {"what": "plaster", "count": 6})),
    # (0.112) the envoy to an enemy, off as shipped: whatever the fort's character, and before any other errand of his
    "first_peace": _entry(
        "peace", "the messenger sent to a people at war with the fort to offer peace, and home again", 40,
        config={"missions_peace_envoy": True, "missions_peace_any": True, "peoples_on": False}),
    "first_place": _entry(
        "place", "the free ruler's own hall is dug in its own building place", 35, ruler=dict(_RULER)),
    "first_books": _entry(
        "books", "with sheets in store: a work written or copied by the fort's own dwarves", 56,
        stage=("goods", {"what": "sheets", "count": 10})),
    "first_depot": _entry(
        "depot", "the depot hall dug, its gate seen to shut, then joined to the fort", 95,
        config={"depot_where": "inside"}),
}
SCENARIOS.update(FO.SCENARIOS)
GROUP = tuple(n for n in SCENARIOS if n not in ("first_peace", "found"))      # (0.112: these only when asked for by name)
FIELD = {               # where a later report shows it
    "contact": "missions.sites.nearest[].relation of the site sent to: not NoContact (and memory missions_seen.proven)",
    "peace": "missions.send.last_by_goal.request_peace: sent; memory missions_seen.messenger_back; the relation in world.civs[] / raid_sites",
    "names": "military.squads[].name; the hall: the zone's own name, read from the game (no report section holds it)",
    "display": "artifacts.counts.displayed",
    "renewal": "renewal.past[] with ok true (renewal.n)",
    "hospital": "locations.list[type HOSPITAL].have against .want, and carry.by: none of it still to be carried",
    "place": "projects.open[] with ruler true, its dig.dug over 0",
    "books": "paper.writing.own or .copies",
    "depot": "inner_depot.joined",
    "found": FO.FIELD,
}
MIN_CITIZENS = 20
BLIND_DAYS = 2           # the feature unread for so long at the end: a fail would rest on old rows
SILENT_DAYS = 7          # (found) no row at all for so long at the end (a cycle is 1.2 days at most, 26 Dec)
# the journal's lines that belong to a feature (rule, action type or kind)
ABOUT = {
    "contact": re.compile(r"^(contact|messenger|mission|mission_opts|send_mission)$"),
    "peace": re.compile(r"^(contact|envoy|messenger|mission|mission_opts|send_envoy)$"),
    "names": re.compile(r"^(ruler|name_hall|name_squad)$"),
    "display": re.compile(r"artifact|^(place_display|carry_first)$"),
    "renewal": re.compile(r"renewal"),
    "hospital": re.compile(r"^(kiln|hospital.*|supplies|staff|carry_first)$"),
    "place": re.compile(r"^(ruler|ruler_step)$"),
    "books": re.compile(r"^(paper.*|kiln|staff|add_posts|staff_location)$"),
    "depot": re.compile(r"depot"),
    "found": re.compile(r"^(found|build|homes_dig|depot|trade|contact|squad_make|well|winter_water)$"),
}


def _n(v) -> int:
    return int(v) if type(v) in (int, float) else 0


def grouped(name: str) -> bool:
    return name in SCENARIOS


# --- in the overseer's process -----------------------------------------------------------------------

def write_settings(rundir, name: str) -> None:
    if grouped(name):
        from dfhack import write_atomic
        write_atomic(Path(rundir) / SETTINGS, json.dumps({"feature": SCENARIOS[name]["rule"]["feature"]}))


def install(rundir) -> str | None:
    """After scenario_ruler.install: one row of the feature's own fields a cycle, and the two ruler
    scenarios' choices narrowed to what they ask (which halls and names is still the free chooser's)."""
    p = Path(rundir) / SETTINGS if rundir else None
    if p is None or not p.is_file():
        return None
    feature = json.loads(p.read_text(encoding="utf-8"))["feature"]
    import ruler_loop
    real, out = ruler_loop.cycle, Path(rundir) / WATCH

    def cycle(s, memory, cfg):
        try:
            return real(s, memory, cfg)
        finally:
            note(out, feature, s, memory)
    ruler_loop.cycle = cycle
    if feature in ("names", "place"):
        import ruler_arms
        if feature == "names":
            ruler_arms.feasible = always(ruler_arms.feasible)
        ruler_arms.scripted = narrowed(ruler_arms.scripted, feature)
    return feature


class _Turn(list):
    """No row at all, and a council all the same."""
    def __bool__(self) -> bool:
        return True


def always(feasible):
    """ruler_loop holds no council, and so gives no name, while no work of the menu can begin: so it is
    in a fort of 11 (the save of 23 Dec), and the names were never tried."""
    return lambda *a: feasible(*a) or _Turn()


def narrowed(real, feature: str):
    """The free chooser: `place` is offered halls only (bolts and suits need no place); `names` decrees one
    hall's and one squad's name at once (its own pace is one decree in 60 days)."""
    def scripted(book, menu, decrees, now, cfg, needs=None, state=None):
        import ruler_arms as arms
        if feature == "place":
            from ruler_catalog import HALLS
            menu = [r for r in menu if _d(r).get("kind") in HALLS]
        got = real(book, menu, decrees, now, cfg, needs, state)
        if feature == "names":
            had = {_d(x).get("id") for x in _l(_d(book).get("decrees"))}
            got["decrees"] = []
            for kind, names in (("name_hall", arms.HALL_NAMES), ("name_squad", arms.SQUAD_NAMES)):
                ids = [r["id"] for r in _l(decrees) if _d(r).get("kind") == kind]
                if ids and not any(str(i).startswith(kind) for i in had):
                    got["decrees"].append({"id": ids[0], "param": arms._pick(names, ids[0], _d(book).get("next"))})
        return got
    return scripted


def note(path: Path, feature: str, s: dict, memory) -> None:
    """A row, or nothing: a measure never stops the fort. A feature that could not be read is told as such."""
    try:
        date = s["date"]
        row = {"tick": date["year"] * 403200 + date["tick"], "pop": _d(s.get("dwarves")).get("total")}
        try:
            row["f"] = READ[feature](s, memory)
        except Exception as e:  # noqa: BLE001
            row["f"], row["unread"] = None, f"{type(e).__name__}: {str(e)[:120]}"
        with Path(path).open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, separators=(",", ":"), ensure_ascii=False) + "\n")
    except Exception:  # noqa: BLE001
        pass


def _section(s, name: str) -> dict:
    v = s.get(name)
    if not isinstance(v, dict) or "error" in v or name in _d(s.get("_errors")):
        raise ValueError(f"the report's {name} was not read")
    return v


def _contact(s, memory) -> dict:
    m = _section(s, "missions")
    o = _d(_d(_d(m.get("send")).get("last_by_goal")).get("make_contact"))
    near = _l(_d(m.get("sites")).get("nearest"))
    return {"messenger": _d(m.get("messenger")).get("held_by"),
            "last": {k: o.get(k) for k in ("tick", "result", "step", "reason", "why", "site", "site_id", "sent_ac") if o.get(k) is not None},
            "steps": [f"{_d(r).get('step')} {_d(r).get('result')}" for r in _l(o.get("results"))],
            "relations": {str(x["id"]): x.get("relation") for x in near if isinstance(x, dict) and "id" in x},
            "out": [{k: c.get(k) for k in ("id", "site_id", "departed", "away", "epp", "returning")} for c in _l(m.get("controllers"))
                    if _d(c).get("goal") == "DIPLOMACY"][:6],
            "proven": _d(getattr(memory, "missions_seen", None)).get("proven"), "reports": _d(m.get("reports")).get("n")}


def _peace(s, memory) -> dict:
    m = _section(s, "missions")
    o = _d(_d(_d(m.get("send")).get("last_by_goal")).get("request_peace"))
    from planner_mission_outcomes import HOSTILE, standings
    seen = _d(getattr(memory, "missions_seen", None))
    return {"messenger": _d(m.get("messenger")).get("held_by"), "proven": seen.get("proven"),
            "last": {k: o.get(k) for k in ("tick", "result", "step", "reason", "why", "site", "site_id", "sent_ac") if o.get(k) is not None},
            "steps": [f"{_d(r).get('step')} {_d(r).get('result')}" for r in _l(o.get("results"))],
            "enemies": {str(r["site_id"]): r.get("relation") for r in _l(_d(m.get("raid_sites")).get("rows"))
                        if isinstance(r, dict) and "site_id" in r and r.get("relation") in HOSTILE},
            "stand": standings(s), "back": _n(seen.get("messenger_back"))}


def _names(s, memory) -> dict:
    from ruler_catalog import HALL_WORDS
    halls = [x for x in _l(_section(s, "locations").get("list")) if _d(x).get("type") in HALL_WORDS]
    ext = _d(getattr(memory, "ext", None))
    return {"squads": {str(q["id"]): q.get("name") for q in _l(_section(s, "military").get("squads")) if isinstance(q, dict) and "id" in q},
            "halls": {str(x.get("id")): x.get("zones") for x in halls if not x.get("over_dining")},
            "decrees": [[_d(x).get("id"), _d(x).get("what")] for x in _l(_d(ext.get("ruler")).get("decrees"))]}


def _display(s, memory) -> dict:
    a = _section(s, "artifacts")
    st = _d(_d(getattr(memory, "ext", None)).get("artifacts"))
    mine = [r for r in _l(a.get("artifacts")) if _d(r).get("mine")]
    return {"displayed": _d(a.get("counts")).get("displayed"), "free": a.get("free"),
            "mine": [{k: r.get(k) for k in ("item_id", "state", "why", "assigned")} for r in mine][:12],
            "displays": [{k: d.get(k) for k in ("id", "kind", "built", "items", "location")} for d in _l(a.get("displays")) if isinstance(d, dict)][:6],
            "rooms": len(_l(a.get("rooms"))), "job": st.get("job"), "rest": bool(st.get("rest")),
            "refused": len(_d(st.get("no"))), "carry": _carry(s)}


def _renewal(s, memory) -> dict:
    from planner_renewal import years
    r = _section(s, "renewal")
    return {"n": r.get("n"), "now": r.get("now"), "can": r.get("can"), "past": _l(r.get("past"))[-3:], "errors": r.get("errors"),
            "years": years(s, memory), "idle": _d(s.get("dwarves")).get("idle_adults"),
            "old_hauls": _d(_d(s.get("hauling")).get("backlog")).get("old")}


def _carry(s) -> dict | None:
    """What waits to be carried to a location or a display, and what became of the jobs marked "do now" beside
    the others (lua/ai-carry.lua); None from a bridge before 0.109.2."""
    c = s.get("carry")
    if not isinstance(c, dict) or "waiting" not in c:
        return None
    return {k: c.get(k) for k in ("waiting", "by", "show", "held", "tried", "came", "gone", "plain", "plain_came")}


def _hospital(s, memory) -> dict:
    from planner_core import _location_short
    rows = [x for x in _l(_section(s, "locations").get("list")) if _d(x).get("type") == "HOSPITAL"]
    sup, b = _section(s, "supplies"), _d(s.get("buildings"))
    return {"hospitals": len(rows), "short": {str(x.get("id")): _location_short(x, tuple(k for k in _d(x.get("want")) if k in _d(x.get("have")))) for x in rows},
            "store": {k: sup.get(k) for k in ("gypsum", "empty_bags", "fuel", "plaster", "soap", "splints")},
            "kiln": _d(b.get("furnaces")).get("Kiln"), "carry": _carry(s),
            "inside": {k: _d(sup.get("hospital")).get(k) for k in ("plaster", "soap", "thread", "cloth")}}


def _place(s, memory) -> dict:
    pr = _section(s, "projects")
    if not isinstance(pr.get("open"), list):
        raise ValueError("the report's projects were not read")
    book = _d(_d(getattr(memory, "ext", None)).get("ruler"))
    rows = [{"id": p.get("id"), "kind": p.get("kind"), "phase": p.get("phase"), "ruler": p.get("ruler") is True,
             "dug": _d(p.get("dig")).get("dug"), "total": _d(p.get("dig")).get("total")} for p in pr["open"] if isinstance(p, dict)]
    return {"open": rows, "leases": [{k: _d(x).get(k) for k in ("row", "state", "did")} for x in _l(book.get("leases"))]}


def _books(s, memory) -> dict:
    p = _section(s, "paper")
    lib = [x for x in _l(_section(s, "locations").get("list")) if _d(x).get("type") == "LIBRARY"]
    if not isinstance(p.get("writing"), dict):
        raise ValueError("the report's paper.writing was not read")
    return {"writing": p["writing"], **{k: p.get(k) for k in ("sheets", "sheets_in_shops", "quires_blank", "quires_written", "scrolls_blank")},
            "libraries": [{"id": x.get("id"), "paper": _d(x.get("have")).get("paper"), "want": _d(x.get("want")).get("paper"),
                           "books": x.get("books"), "blank": x.get("blank"), "jobs": x.get("jobs"),
                           "copying": x.get("copying"), "copies_want": _d(x.get("want")).get("copies")} for x in lib], "carry": _carry(s)}


def _depot(s, memory) -> dict:
    d = _section(s, "inner_depot")
    return {**{k: d.get(k) for k in ("step", "waiting", "why", "inside", "joined", "moved", "gate_up", "old", "proven_by") if d.get(k) is not None},
            "mechanisms": _d(s.get("entrances")).get("free_mechanisms")}


READ = {"contact": _contact, "peace": _peace, "names": _names, "display": _display, "renewal": _renewal, "hospital": _hospital,
        "place": _place, "books": _books, "depot": _depot, "found": FO.read}


# --- what a run left behind --------------------------------------------------------------------------

def read(rundir) -> dict:
    """{"rows": how many, "unread", "blind": ticks since the last row read, "start": the first row read, "good":
    those read}: the judge's evidence."""
    from perf import read_rows
    rows = read_rows(Path(rundir) / WATCH)
    good = [r for r in rows if isinstance(r, dict) and isinstance(r.get("f"), dict)]
    return {"rows": len(rows), "unread": next((r["unread"] for r in reversed(rows) if _d(r).get("unread")), None),
            "blind": max(0, _n(_d(rows[-1]).get("tick")) - _n(good[-1].get("tick"))) if good else 0,
            "start": good[0] if good else None, "good": good}


def changes(rows: list[dict]) -> list[dict]:
    """The rows in which something changed: the first, and the last ROWS_KEEP."""
    out: list[dict] = []
    for r in rows:
        if not out or out[-1].get("f") != r.get("f"):
            out.append(r)
    return out if len(out) <= ROWS_KEEP else [out[0], *out[1 - ROWS_KEEP:]]


def _short(v, n: int = TEXT_MAX):
    if isinstance(v, str):
        return v if len(v) <= n else v[:n] + "..."
    if isinstance(v, list):
        return [_short(x, n) for x in v[:14]]
    if isinstance(v, dict):
        return {k: _short(x, n) for k, x in list(v.items())[:30]}
    return v


def screens(rundir, last: dict, goal: str = "make_contact") -> dict | None:
    """The run whose outcome the report's `last` tells: its steps, and the text of its last three looks. The game
    keeps the file beside its folder, so it holds other copies' runs too (23 Dec): only one that ended at
    `last`'s own moment, with its result, is this run's."""
    for p in sorted(Path(rundir).glob("forts/*/mission-send.json")):
        try:
            runs = json.loads(p.read_text(encoding="utf-8"))["runs"]
        except (OSError, ValueError, KeyError, TypeError):
            continue
        runs = [r for r in _l(runs) if _d(r).get("goal") == goal and r.get("result") == last.get("result")
                and type(r.get("started")) is int and 0 <= _n(last.get("tick")) - r["started"] <= DAY]
        if not runs:
            continue
        r = runs[-1]                              # (they are added at the end)

        def text(rows):
            return [re.sub(r" {2,}", "  ", str(x))[:160] for x in _l(rows) if str(x).split("|", 1)[-1].strip()][:40]
        return {**{k: _short(r.get(k)) for k in ("result", "step", "reason", "why", "site", "results", "tick_by", "ticked", "squad_ids") if r.get(k) is not None},
                "looks": [{"step": _d(x).get("step"), "held": _short(_d(x).get("held")), "text": text(_d(x).get("rows"))} for x in _l(r.get("shots"))[-3:]],
                "last_screen": text(_d(r.get("screen")).get("rows"))}
    return None


def bundle(rundir, feature: str, journal: list[dict]) -> dict:
    """What a fail (or a void) is read by, small enough to be pasted."""
    rows, want = read(rundir)["good"], ABOUT[feature]
    lines = []
    for r in journal:
        a = _d(r.get("action"))
        if any(isinstance(x, str) and want.search(x) for x in (r.get("rule"), a.get("type"), r.get("kind"))):
            lines.append(_short({k: r[k] for k in ("date", "kind", "rule", "reason", "action", "result", "event", "step", "steps",
                                                   "why", "what", "text", "state") if r.get(k) is not None}))
    out = {"field": FIELD[feature], "rows": [{"tick": r["tick"], **r["f"]} for r in changes(rows)],
           "journal_n": len(lines), "journal": lines[-JOURNAL_KEEP:]}
    if feature in ("contact", "peace"):
        a, b = (rows[0]["f"]["last"], rows[-1]["f"]["last"]) if rows else ({}, {})
        out["screen"] = screens(rundir, b, "request_peace" if feature == "peace" else "make_contact") if b.get("tick") != a.get("tick") else None      # (None: never on the screen)
    if feature in ("names", "place"):
        try:
            card = json.loads((Path(rundir) / "ruler.json").read_text(encoding="utf-8"))
            out["ruler"] = {k: _short(card.get(k)) for k in ("mode", "waiting", "now", "decrees")}
        except (OSError, ValueError, AttributeError):
            out["ruler"] = None
    return out


# --- the judge: (track, rule, final) -> None or (outcome, reasons) -------------------------------------

def lacks(feature: str, row: dict, rows=()) -> str | None:
    """Why the save can't show it, or None."""
    f, n = row["f"], row.get("pop")
    if feature == "found":
        return FO.lacks(row, rows)
    if feature in ("place", "depot") and _n(n) < MIN_CITIZENS:
        return f"{_n(n)} dwarves, {MIN_CITIZENS} needed"
    if feature == "contact" and "NoContact" not in f["relations"].values():
        return "no site without contact among the nearest"
    if feature == "peace" and not f["enemies"]:
        return "no site of a people at war with the fort in reach"
    if feature == "peace" and f["proven"] is None:
        return "no messenger of this fort has gone and come home yet"
    if feature == "names" and not f["halls"]:          # (a squad the overseer makes itself: _first asks at the end)
        return "no tavern, temple, library, hospital or guildhall"
    if feature == "display" and not any(r.get("state") == "loose" for r in f["mine"]):
        return "no artifact of the fort's own that lies loose"
    if feature == "renewal" and (f["years"] is None or f["years"] < 3):
        return f"the fort is {'of unknown age' if f['years'] is None else str(f['years']) + ' year(s) old'}, 3 needed"
    if feature == "hospital" and (not f["hospitals"] or not (any(f["short"].values()) or to_carry(f))):
        return "no hospital" if not f["hospitals"] else "its hospital is short of nothing already, and nothing waits to be carried in"
    if feature == "books" and not f["libraries"]:
        return "no library"
    if feature == "depot" and f.get("joined") is not None:
        return "its depot stands inside already"
    return None


def to_carry(row: dict) -> dict:
    """The hospital's goods that are only promised: {what: jobs waiting}."""
    from planner_carry import promised
    return promised({"carry": row.get("carry")}) or {}


def carried(row: dict) -> str:
    """Whether the mark helped, in words ('' while nothing was marked)."""
    c = _d(row.get("carry"))
    if not _n(c.get("tried")):
        return ""
    return f"; of the carrying jobs {_n(c['tried'])} were marked first: {_n(c.get('came'))} came, {_n(c.get('gone'))} ended without; " \
           f"unmarked: {_n(c.get('plain_came'))} of {_n(c.get('plain'))} ended came"


def shown(feature: str, a: dict, b: dict, tr) -> str | None:
    """The effect in row b against the first row a, in words; None: not there."""
    if feature == "contact":
        o = b["last"]
        site = str(o.get("site_id"))
        # (`proven` is stamped by the overseer when he is back: DF changes the relation before)
        if o.get("result") == "sent" and o.get("tick") != a["last"].get("tick") \
                and b["proven"] is not None and b["proven"] != a["proven"] and a["relations"].get(site) == "NoContact" \
                and b["relations"].get(site) not in (None, "NoContact"):
            return f"{o.get('site')}: NoContact is now {b['relations'][site]}"
    elif feature == "peace":
        o = b["last"]
        if o.get("result") == "sent" and o.get("tick") != a["last"].get("tick") and b["back"] > a["back"]:
            turned = [f"civ {k}: {v} is now {b['stand'][k]}" for k, v in a["stand"].items() if b["stand"].get(k, v) != v]
            return f"sent to {o.get('site')} and home again; " + ("; ".join(turned) or "nobody's standing changed")
    elif feature == "names":
        now, was = _d(_d(tr.last).get("names")), _d(_d(tr.base).get("names"))
        halls = [v for k, v in _d(now.get("zones")).items() if v and v != _d(was.get("zones")).get(k)]
        squads = [v for k, v in _d(now.get("squads")).items() if v and v != _d(was.get("squads")).get(k)
                  and v == b["squads"].get(k) and v != a["squads"].get(k)]
        if halls and squads:
            return f"the hall '{halls[0]}' and the squad '{squads[0]}'"
    elif feature == "display":
        if _n(b["displayed"]) > _n(a["displayed"]):
            return f"{_n(b['displayed'])} artifact(s) on display, {_n(a['displayed'])} before"
    elif feature == "renewal":
        old = _n(a["n"])
        done = [p for p in b["past"] if _n(_d(p).get("n")) > old and p.get("ok") is True]
        if done:
            return f"{done[-1].get('what')}: {done[-1].get('became')}"
    elif feature == "hospital":
        had = [k for k, v in a["short"].items() if v]
        # (every ward: the goods of one must not come out of another's)
        # (0.109.2) DF counts a thing from the moment its carrying job is made: A read 5 of 5 plaster for years, none inside
        if had and all(k in b["short"] for k in had) and not any(b["short"].values()) and b["hospitals"] >= a["hospitals"] \
                and not to_carry(b):
            return "short of nothing; before: " + ", ".join(sorted({x for k in had for x in a["short"][k]}))
        # (fort A: full by DF's count from the first day, its goods never carried in) the promises of the first day kept
        due, c = to_carry(a), _d(b.get("carry"))
        moved = sum(_n(c.get(k)) - _n(_d(a.get("carry")).get(k)) for k in ("came", "plain_came"))
        if not had and due and not any(b["short"].values()) and b["hospitals"] >= a["hospitals"] and c and not to_carry(b) \
                and moved >= sum(due.values()):
            return "all that waited to be carried in is there: " + ", ".join(f"{v} {k}" for k, v in due.items()) + carried(b)
    elif feature == "place":
        old = {p["id"] for p in a["open"]}
        for p in b["open"]:
            if p["ruler"] and p["id"] not in old and _n(p["dug"]) > 0:
                return f"project {p['id']} ({p['kind']}) of the ruler's: {p['dug']} of {p['total']} tiles dug beside " \
                       f"{sum(1 for q in b['open'] if not q['ruler'])} of the fort's own"
    elif feature == "books":
        for k, words in (("own", "written by a citizen"), ("copies", "copied")):
            if _n(b["writing"].get(k)) > _n(a["writing"].get(k)):
                return f"{_n(b['writing'][k]) - _n(a['writing'].get(k))} work(s) {words}"
    elif feature == "depot":
        if b.get("inside") and b.get("joined") is not None:
            return f"the hall is joined to the fort behind its gate (step {b.get('step')})"
    return None


def short_of(feature: str, a: dict, b: dict, tr) -> str:
    """How far it got, for a fail."""
    if feature in ("contact", "peace"):
        o = b["last"]
        if not b["messenger"]:
            return "nobody holds the messenger's post"
        if not o or o.get("tick") == a["last"].get("tick"):
            return "the messenger was never sent (no new run on the World screen)"
        if o.get("result") != "sent":
            return f"the World screen stopped at '{o.get('step')}': {o.get('reason') or ''} {o.get('why') or ''}".strip()
        if feature == "peace":
            return f"sent to {o.get('site')}; he did not come home"
        return f"sent to {o.get('site')}, whose relation still reads {b['relations'].get(str(o.get('site_id')))}" \
               + ("" if b["proven"] not in (None, a["proven"]) else "; he did not come home")
    if feature == "names":
        return f"decrees {b['decrees'] or 'none'}; in the game: {_d(tr.last).get('names') or 'no name of the AI`s'}"
    if feature == "display":
        return "no display was built" if not any(d.get("built") for d in b["displays"]) else \
            f"a display stands; the job under way: {b['job'] or 'none'}" + ("; the rule rests" if b["rest"] else "") + carried(b)
    if feature == "renewal":
        return f"under way: {_d(b['now']).get('what')}" if b["now"] else f"none was begun; it could: {', '.join(_d(b['can'])) or 'nothing'}"
    if feature == "hospital":
        if not any(b["short"].values()) and to_carry(b):
            return "full by DF's count, and still to be carried in: " + ", ".join(f"{v} {k}" for k, v in to_carry(b).items()) + carried(b)
        return "still short of " + ("; ".join(f"{k} ({v[0]} of {v[1]})" for x in b["short"].values() for k, v in x.items()) or "nothing it can read") + carried(b)
    if feature == "place":
        mine = [p for p in b["open"] if p["ruler"]]
        return f"project {mine[0]['id']} stands at {mine[0]['dug']} tiles dug" if mine else f"no project of the ruler's; leases: {b['leases'] or 'none'}"
    if feature == "books":
        lib = b["libraries"][0] if b["libraries"] else {}
        return f"own {b['writing'].get('own')}, copies {b['writing'].get('copies')}; the library holds {lib.get('paper')} of {lib.get('want')} " \
               f"paper, posts {lib.get('jobs') or 'none'}; {b['sheets']} sheet(s) and {b['quires_blank']} blank quire(s) loose" + carried(b)
    return f"at step '{b.get('step')}': {b.get('why') or 'under way'}"


def _first(tr, rule, final):
    ev, what = getattr(tr.more, "first", None) or {}, rule["feature"]
    if not ev.get("start"):
        return ("void", [f"no row of the report was read ({ev.get('unread') or 'no ' + WATCH})"]) if final else None
    a, good = ev["start"], ev["good"]
    why = lacks(what, a, good)
    if why:
        return "void", [f"this save will not do: {why}"]
    if what == "found":                           # (its year whole, then its goals one by one)
        if FO.over(tr):                           # (0.118f) no row and no date comes after that: it was a void ("the game stood still")
            return "fail", [f"nobody is left: {len(tr.deaths)} died, the last on day {max(d['day'] for d in tr.deaths):g}", *FO.so_far(ev, FO.is_long(rule))]
        got = FO.verdict(good, final, rule.get("days"))
        if got and got[0] == "pass" and FO.is_long(rule) and tr.unknown:
            got = "pass", got[1] + [f"{len(tr.unknown)} citizen(s) vanished and what became of them could not be read (counted with the dead)"]
        # (0.117) what was missed was seen to be missed; but no pass on an end nobody read: rows unread, or none written at all
        if got and got[0] == "pass" and (_n(ev.get("blind")) > BLIND_DAYS * DAY or tr.now - good[-1]["tick"] > SILENT_DAYS * DAY):
            return "void", ["the report's fields were not read at the end"]
        return got
    if tr.sc["stage"]:                            # what the fort did in the day before the goods came is not their doing
        good = [r for r in good if r["tick"] > (tr.start or 0)]
        if not good:
            return ("void", ["no row of the report was read after the goods came"]) if final else None
        a = good[0]
    for r in reversed(good):                      # (seen once is seen: a hall finished since is gone from the open
        words = shown(what, a["f"], r["f"], tr)   # projects, a second messenger is out, a patient used the plaster)
        if words:
            return "pass", [f"{words}, by day {tr.day()} ({FIELD[what]})"]
    if not final:
        return None
    if _n(ev.get("blind")) > BLIND_DAYS * DAY:
        return "void", [f"the report's fields were not read in the last {ev['blind'] // DAY} days ({ev.get('unread')})"]
    if what == "names":
        if not all(isinstance(_d(f).get("names"), dict) for f in (tr.base, tr.last)):
            return "void", ["the names in the game could not be read"]
        if not any(r["f"]["squads"] for r in good):
            return "void", ["this save will not do: no squad, and none was made"]
    words = short_of(what, a["f"], good[-1]["f"], tr)
    if tr.others:
        return "void", ["a danger of the game's own came (" + ", ".join(map(str, list(tr.others.values())[:3])) + f"), and: {words}"]
    return "fail", [words, f"looked for: {FIELD[what]}"]


KINDS = {"first": _first}


# --- the command ------------------------------------------------------------------------------------------

BEST = ("DF-F", "Dwarf Fortress", "DF-E", "DF-D", "DF-C", "DF-B")      # 5 Dec: five have a library, F also sheets and mechanisms


def old_saves(game_dir) -> list[dict]:
    """The saves in the old-saves folders of this game and of those beside it (DF-*, Dwarf Fortress), the best for LATE first: by game,
    then the largest world (a world's file grows with its years), then the newest."""
    game = Path(game_dir)
    homes = {game.resolve()} | {p.resolve() for p in (*game.parent.glob("DF-*"), game.parent / "Dwarf Fortress") if p.is_dir()}
    out = []
    for home in homes:
        for w in {*home.glob("old-saves*/*/world.sav"), *home.glob("old-saves*/*/*/world.sav"), *home.glob("old-saves*/*/*/*/world.sav")}:
            if w.parent.name == "current" or "2023" in str(w.relative_to(home)):       # (the player's own forts are no test)
                continue
            st = w.stat()
            out.append({"path": str(w.parent), "game": home.name, "mb": round(st.st_size / 1e6, 1), "mtime": int(st.st_mtime)})
    order = {n: i for i, n in enumerate(BEST)}
    return sorted(out, key=lambda r: (order.get(r["game"], 99), -r["mb"], -r["mtime"], r["path"]))


def saves_text(rows: list[dict]) -> str:
    from datetime import datetime
    return "\n".join(f"{r['mb']:>7.1f} MB  {datetime.fromtimestamp(r['mtime']):%Y-%m-%d %H:%M}  {r['path']}" for r in rows) \
        or "no save in an old-saves folder of this game or of the DF-* folders beside it"


def pick_late(rows: list[dict]) -> str | None:
    import save_check
    return next((r["path"] for r in rows if not save_check.damage(Path(r["path"]))), None)


def saves_for(names, early: str, late: str | None) -> dict:
    return {n: late if SCENARIOS[n]["save"] == LATE else early for n in names if grouped(n) and (late or SCENARIOS[n]["save"] == EARLY)}


# --- for brain/scenario_fake.py ----------------------------------------------------------------------------

def fake_script(name: str, play: str) -> dict:
    return {"first_days": 6 if play == "pass" else None, "first_void": play == "void"}


def fake_read(name: str, done: bool, void: bool, at: int = 0, now: int = 10 ** 9) -> dict:
    """The rows a made-up run leaves: the save's own (one before the staging, one at `at`), and the effect once it is there."""
    if name == "found":
        good = FO.fake_rows(done, void, at, now)
        return {"rows": len(good), "unread": None, "blind": 0, "start": good[0], "good": good}
    b0 = {"id": 1, "kind": "bedrooms", "phase": "dig", "ruler": False, "dug": 50, "total": 90}
    lib = {"id": 5, "paper": 0, "want": 10, "books": 3, "blank": 0, "jobs": {}}
    rows = {
        "contact": ({"messenger": "Kol", "last": {"tick": 1, "result": "stopped"}, "steps": [], "relations": {"1211": "Peace" if void else "NoContact"},
                     "out": [], "proven": None, "reports": 0},
                    {"last": {"tick": 9, "result": "sent", "site": "Pantswordy", "site_id": 1211}, "relations": {"1211": "Peace"}, "proven": 9}),
        "peace": ({"messenger": "Kol", "proven": 1, "last": {}, "steps": [], "enemies": {} if void else {"674": "TotalWar"}, "stand": {"1317": "TotalWar"}, "back": 1},
                  {"last": {"tick": 9, "result": "sent", "site": "Amusedtalk", "site_id": 674}, "back": 2}),
        "names": ({"squads": {"7": "The First"}, "halls": {} if void else {"3": [30]}, "decrees": []}, {"squads": {"7": "Ash and Iron"}}),
        "display": ({"displayed": 0, "free": {}, "mine": [] if void else [{"item_id": 8, "state": "loose"}], "displays": [], "rooms": 1, "job": None,
                     "rest": False, "refused": 0}, {"displayed": 1}),
        "renewal": ({"n": 0, "now": None, "can": {}, "past": [], "errors": None, "years": 1 if void else 5, "idle": 3, "old_hauls": 1},
                    {"n": 1, "past": [{"n": 1, "ok": True, "what": "4 old tables", "became": "4 finer pieces"}]}),
        "hospital": ({"hospitals": 0 if void else 1, "short": {"3": {"powder": [1, 5]}}, "store": {}, "kiln": 1}, {"short": {"3": {}}}),
        "place": ({"open": [b0], "leases": []}, {"open": [b0, {**b0, "id": 2, "kind": "temple", "ruler": True}]}),
        "books": ({"writing": {"own": 0, "copies": 0}, "sheets": 0, "quires_blank": 0, "libraries": [] if void else [lib]}, {"writing": {"own": 1, "copies": 0}}),
        "depot": ({"step": "plan"}, {"step": "lower", "inside": True, "joined": 0}),
    }[SCENARIOS[name]["rule"]["feature"]]
    pop = 11 if void else 99
    good = [{"tick": t, "pop": pop, "f": rows[0]} for t in (0, at)] + ([{"tick": now, "pop": pop, "f": {**rows[0], **rows[1]}}] if done else [])
    return {"rows": len(good), "unread": None, "blind": 0, "start": good[0], "good": good}


def from_evidence(more, ev: dict) -> None:
    if ev.get("first"):
        more.first = ev["first"]

