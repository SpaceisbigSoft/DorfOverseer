"""(0.110, 2.7) What the faster report must show (plain data: the ledger reads it)."""

PACKAGE = "2.7"
SWITCH = "faster_report_on"
TITLE = "A faster game: the slow sections by turns, the full report every fourth day"

EFFECTS = []        # it does nothing in the fort


def _perf(report):
    p = report.get("perf") if isinstance(report, dict) else None
    return p if isinstance(p, dict) else {}


def report_ms(report):
    v = _perf(report).get("total_ms")
    return v if isinstance(v, (int, float)) else None


def oldest_labor(report):
    """The game days since the slowest-changing dear section was read."""
    v = (_perf(report).get("kept_age") or {}).get("labor")
    d = v.get("days") if isinstance(v, dict) else None
    return d if isinstance(d, (int, float)) else (0 if _perf(report) else None)


def oldest_in_danger(report):
    """In danger: the age in game days of the oldest section a danger may need (none over a day)."""
    ages = _perf(report).get("kept_age")
    if not isinstance(ages, dict) or not ((report.get("others_on_map") or {}).get("threats") if isinstance(report.get("others_on_map"), dict) else None):
        return None
    need = ("siege", "killzones", "siege_lane", "food_store", "supplies", "health", "threats", "deep")
    old = [a.get("days") for k, a in ages.items() if k in need and isinstance(a, dict) and isinstance(a.get("days"), (int, float))]
    return max(old, default=0)


def lua_mb(report):
    v = _perf(report).get("lua_mb")
    return v[1] if isinstance(v, list) and len(v) == 2 and isinstance(v[1], (int, float)) else None


def scripts_asked(report):
    v = _perf(report).get("scripts")
    return v.get("asked") if isinstance(v, dict) and isinstance(v.get("asked"), (int, float)) else None


MEASURES = [
    {"name": "script look-ups a report no longer makes on the disk", "read": scripts_asked, "good": "any: each was three or more file reads"},
    {"name": "with threats on the map: days since the oldest section they need was read", "read": oldest_in_danger, "good": "<= 1.1"},
    {"name": "DFHack's Lua memory after a report, MB", "read": lua_mb, "good": "steady over the years"},
    {"name": "the report's ms", "read": report_ms, "good": "<= 1000 as the mean of two days in a fort of 90+"},
    {"name": "game days since the labours were read", "read": oldest_labor, "good": "<= 2.5"},
]
DONE = "the AI under 450 seconds a game year in a fort of 90+ (perf.jsonl ms_per_day x 336; 780-980 on 24 Dec)"
