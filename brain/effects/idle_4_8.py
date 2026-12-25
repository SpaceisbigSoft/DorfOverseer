"""The honest bridge (0.110 4.8): what the game's own count of the writes says."""

from __future__ import annotations

from effects._ways import num

PACKAGE, SWITCH, TITLE = "4.8", "safety_honest_bridge_on", "An honest bridge"


def refused_share(report):
    """Percent of the writes refused since the game was started (waits are no refusals); None under 200."""
    n = num(report, "action_book.asked")
    r = num(report, "action_book.refused")
    return None if r is None or n is None or n < 200 else round(100.0 * r / n, 2)


def other_version(report):
    return num(report, "action_book.other_version")


EFFECTS = []
MEASURES = [{"name": "writes refused, % (since the game was started)", "read": refused_share, "good": "<= 1.5", "over": "last"},
            {"name": "writes of another version held back", "read": other_version, "good": "== 0", "over": "last"}]
DONE = "under 1.5% of the writes are refused (4% before), and none runs twice or for another version"
