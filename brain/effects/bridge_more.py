"""3.9, 0.112: checks for the actions of 24 and 25 Dec that had none (1,410 of 35,501 done): the ones a report can judge.
Not judged, for want of a word in the report: restrict_water, join_levels, unstick_uniforms, alarm_work_in, explore_dig.
Another package's check of the same action goes before these (BASE)."""

from __future__ import annotations

from effects._ways import at, num, row, rows

PACKAGE = "3.9.1"
SWITCH = None
BASE = True
TITLE = "Fifteen more kinds of steps looked at afterwards"
DONE = "95% of a night's actions have a check"


def _out_of_squad(before, now, a, r):
    """He is still listed as unhappy: with a squad or without. Off the list: no word."""
    q = row(now, "needs.stressed", "id", a.get("unit_id"))
    return not q.get("squad") if q else None


def _sealed(before, now, a, r):
    v = at(now, "threats.sealed")
    return None if v is None else bool(v) and (str(a.get("layer") or "all caverns") in v or "all caverns" in v)


def _unsealed(before, now, a, r):
    v = at(now, "threats.sealed")
    return None if v is None else not v or str(a.get("layer") or "all caverns") not in v


def _display(before, now, a, r):
    q = row(now, "artifacts.displays", "id", (r or {}).get("building_id"))
    return None if q is None else q.get("built") is True


def _off_display(before, now, a, r):
    b, n = (row(x, "artifacts.displays", "id", a.get("building_id")) for x in (before, now))
    if not b or n is None or not isinstance(b.get("items"), int):
        return None
    return True if not n else n.get("items", 0) < b["items"] or n.get("items") == 0


def _ore(before, now, a, r):
    """Boulders of it came, or its vein got smaller."""
    ore, metal = (r or {}).get("ore"), a.get("metal")
    b, n = (at(x, f"industry.ore_stock_by.{ore}") or {} for x in (before, now))
    if at(now, "industry.ore_stock_by") is None or at(before, "industry.ore_stock_by") is None:
        return None
    if (n.get("n") or 0) > (b.get("n") or 0):
        return True
    tb, tn = num(before, f"industry.ores.{metal}.tiles"), num(now, f"industry.ores.{metal}.tiles")
    return None if tb is None or tn is None else tn < tb


def _stands(*kinds):
    """More of the building than before, standing or begun."""
    def check(before, now, a, r):
        have = [[(at(x, "buildings.other") or {}).get(k, 0) + (at(x, "buildings.being_built") or {}).get(k, 0) for k in kinds]
                if at(x, "buildings.other") is not None else None for x in (before, now)]
        return None if None in have else sum(have[1]) > sum(have[0])
    return check


def _posts(before, now, a, r):
    jobs = (row(now, "locations.list", "id", a.get("location_id")) or {}).get("jobs")
    asked = a.get("posts") or []
    return all((jobs.get(p) or {}).get("posts", 0) > 0 for p in asked) if isinstance(jobs, dict) and asked else None


def _tools_back(before, now, a, r):
    """(An axeman's own axe counts there too: fewer is enough.)"""
    b, n = ([num(x, f"labor.jobs.{j}.soldier_tools") for j in a.get("jobs") or []] for x in (before, now))
    return None if not n or None in b + n else sum(n) == 0 or sum(n) < sum(b)


def _carried(before, now, a, r):
    """Less waits for the library, or it has more."""
    b, n = ([num(x, f"paper.to_carry.{k}") for k in ("paper", "books")] for x in (before, now))
    return None if None in b + n else sum(n) < sum(b) or sum(n) == 0


def _near(before, now, a, r):
    v = at(now, "near_gates.on")
    return v is (a.get("on") is not False) if isinstance(v, bool) else None


def _replaced(before, now, a, r):
    """None of the pieces placed again still waits. (The list tells the longest waiting only while it is cut.)"""
    ids, q = (r or {}).get("placed"), rows(now, "built_watch.list")
    if q is None or not isinstance(ids, list) or not ids:
        return None
    left = [x for x in q if x.get("id") in ids]
    # (0.119) placed again a piece stands last in buildingplan's queue, and the one it had goes to another: of 25 "never" of the night of
    # 28 Dec 21 of the 22 pieces that a season's report shows waited for a piece not made yet. That is the orders' word (work_order), not this one's
    return None if left and all(x.get("wants") for x in left) else not left


def _benches(before, now, a, r):
    b, n = num(before, "needs.idle_crafting.workshops"), num(now, "needs.idle_crafting.workshops")
    return None if b is None or n is None else n > b


def _bench_n(before, now, a, r):
    n = num(now, "needs.idle_crafting.workshops")
    return None if n is None else n == a.get("shops")


def _floors(before, now, a, r):
    n = num(now, "syndromes.floors.tiles")
    return None if n is None else n == 0


def _shuts(a, r):
    return a.get("open") is not True and not a.get("recall_only") and not (r or {}).get("recall_only")


EFFECTS = [
    {"action": "squad_swap", "what": "the man is out of his squad", "within_days": 3, "check": _out_of_squad},
    {"action": "stress_release", "what": "the man is out of his squad", "within_days": 3, "check": _out_of_squad},
    {"action": "seal_cavern", "what": "the caverns are sealed", "within_days": 2, "check": _sealed, "when": _shuts, "class": "defence", "hold_days": 0},
    {"action": "seal_cavern", "what": "the seal is off", "within_days": 2, "check": _unsealed, "when": lambda a, r: a.get("open") is True, "hold_days": 0},
    {"action": "place_display", "what": "the pedestal stands", "within_days": 56, "check": _display},
    {"action": "unshow_artifact", "what": "the display has let go of it", "within_days": 3, "check": _off_display},
    {"action": "mine_ore", "what": "ore came in, or the vein is smaller", "within_days": 28, "check": _ore, "when": lambda a, r: a.get("metal") != "GEM", "hold_days": 0},
    {"action": "place_surface", "what": "the depot stands or is begun", "within_days": 14, "check": _stands("TradeDepot"),
     "when": lambda a, r: a.get("kind") == "depot"},
    {"action": "nest_boxes", "what": "more nest boxes", "within_days": 28, "check": _stands("NestBox"), "when": lambda a, r: bool((r or {}).get("placed"))},
    {"action": "add_posts", "what": "the location has the posts", "within_days": 2, "check": _posts},
    {"action": "gear_tools", "what": "fewer miners' and woodcutters' tools in soldiers' hands", "within_days": 7, "check": _tools_back, "hold_days": 0},
    {"action": "library_first", "what": "less waits to be carried to the library", "within_days": 7, "check": _carried, "hold_days": 0},
    {"action": "near_gates", "what": "the watch near the gates is as set", "within_days": 1, "check": _near, "hold_days": 0},
    {"action": "built_replan", "what": "none of the pieces placed again still waits", "within_days": 28, "check": _replaced},
    {"action": "idle_crafting", "what": "one more bench for the idle", "within_days": 2, "check": _benches, "hold_days": 0, "when": lambda a, r: not a.get("shops") and bool((r or {}).get("added"))},
    {"action": "idle_crafting", "what": "as many benches for the idle as asked", "within_days": 4, "check": _bench_n, "hold_days": 0, "when": lambda a, r: bool(a.get("shops"))},
    {"action": "clean_contaminants", "what": "no floor is soiled with it", "within_days": 2, "check": _floors, "hold_days": 0},
]
MEASURES = []
