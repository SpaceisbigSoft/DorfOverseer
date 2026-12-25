"""(0.110, 3.9) What was marked beside the garbage dump: gone, and not lying there again a fortnight later.

DF may leave beside a zone what a hauler dumps there; marked again each week it goes round for ever. The general check of
`mark_dump` (report_base: the heap of marked things got smaller) calls each round a success. After three rounds the rule
rests (effect_ledger.HOLD_RULES): longer each time, and a new dump place is another matter."""

from effects._ways import rows

PACKAGE = "3.9.1"
SWITCH = "effect_holds_on"
TITLE = "The dump's edge not marked round and round"
DONE = "nothing beside a dump marked again more than six times a year"


def _beside(report):
    """Refuse the bridge would mark beside flat zones (an older bridge: all that lies there unmarked)."""
    zones = rows(report, "disposal.dump_zones")
    if zones is None:
        return None
    n = [z["near_refuse"] if type(z.get("near_refuse")) is int else z.get("near_unmarked") for z in zones if not z.get("ramp_edge")]
    return sum(k for k in n if type(k) is int) if any(type(k) is int for k in n) else None


def gone(before, now, action, result):
    a, b = _beside(before), _beside(now)
    return None if a is None or b is None else b < max(1, a / 2)


EFFECTS = [{"action": "mark_dump", "rule": "disposal_dump_near", "what": "what lay beside the dump is gone and stays gone", "within_days": 14, "hold_days": 28, "check": gone}]
MEASURES = [{"name": "refuse beside the dump", "read": _beside, "good": "<= 20"}]
