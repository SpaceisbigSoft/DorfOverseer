"""6.6 craft for its own sake: the need to craft, the library's copies and own works, the masterpieces counted."""
PACKAGE = "6.6"
SWITCH = None
TITLE = "Craft for its own sake"


def _at(r, *keys):
    for k in keys:
        r = r.get(k) if isinstance(r, dict) else None
    return r if isinstance(r, (int, float)) and not isinstance(r, bool) else None


def craft_need(r):
    """The share of the citizens who badly miss crafting, in %."""
    n, total = _at(r, "needs", "needs", "CraftObject", "badly"), _at(r, "dwarves", "total")
    return None if n is None or not total else round(100.0 * n / total, 1)


def copies(r):
    return _at(r, "paper", "writing", "copies")


def works(r):
    return _at(r, "paper", "writing", "own")


def masterpieces(r):
    """Made in this fort by those who live in it now (lua/ai-homes-furnish.lua, once in three days)."""
    return _at(r, "citizens_taste", "masterpieces", "n")


EFFECTS = []
MEASURES = [{"name": "badly missing the craft, % of the citizens", "read": craft_need, "good": "< 40", "over": "last"},
            {"name": "copies of books in the library", "read": copies, "good": ">= 1", "over": "last"},
            {"name": "works written by the fort's own", "read": works, "good": ">= 2", "over": "last"},
            {"name": "masterpieces made here by the living", "read": masterpieces, "good": "rises", "over": "last"}]
DONE = "craft need under 40% in every fort; one copy made and two works of the fort's own written; the masterpieces counted, more each year"
