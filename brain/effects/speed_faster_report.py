"""(0.110, 2.7) What the faster report must show (plain data: the ledger reads it)."""

PACKAGE = "2.7"
SWITCH = "faster_report_on"
TITLE = "A faster game: the full report every second calm day"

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


MEASURES = [
    {"name": "the report's ms", "read": report_ms, "good": "<= 1000 as the mean of two days in a fort of 90+"},
    {"name": "game days since the labours were read", "read": oldest_labor, "good": "< 2"},
]
DONE = "the AI under 450 seconds a game year in a fort of 90+ (perf.jsonl ms_per_day x 336; 780-980 on 24 Dec)"
