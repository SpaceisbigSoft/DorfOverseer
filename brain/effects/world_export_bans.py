"""4.1 (0.117, lane world): what keeping a noble's known wishes off the caravans' table must show later."""

from effects._ways import at, book

PACKAGE = "4.1"
SWITCH = "mandates_ban_memory_on"
TITLE = "No sale a noble forbids afterwards"


def crimes(report):
    k = book(at(report, "justice.crimes.kinds"))
    return None if k is None else sum(n for name, n in k.items() if name == "ExportViolation")     # (the kinds are DF's own names)


def kept(report):
    t = at(report, "trade.terms")
    return len(t.get("ban_kinds") or []) if isinstance(t, dict) else None


EFFECTS = []
MEASURES = [
    {"name": "export crimes on record", "read": crimes, "good": "no more than at the start"},
    {"name": "kinds of goods kept home for the nobles", "read": kept, "good": "any"},
]
DONE = "no crime of a broken export ban in 4 forts over 6 years (fort F: 29 in one instant)"
