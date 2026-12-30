"""Plan cross-links between halls on the same level."""
from __future__ import annotations

import planner_hall_links as links

FEATURE = {
    "name": "links",
    "config": dict(links.CONFIG),
    "rules": [("works", links.rule)],
    "classes": {"hall_link": "expansion"},
    "sections": {"links": {}},
    "words": {"hall_link": "dig a link between two halls"},
    "themes": {"hall_link": "halls that go round"},
    "note_cycle": links.note,
    "record": links.record,
    "journal": links.journal,
}
