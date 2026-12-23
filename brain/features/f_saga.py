"""Feature `saga` (0.106, W10): the fort's story with its people in it.

Once a cycle, before planning, the new lines of the fort's journal and the
report go into logs/forts/<fort>/saga.jsonl (brain/saga.py, docs/saga-format.md),
and what matters of them into the save's chronicle. At a season's turn its story
is told (brain/saga_words.py): in saga.md, the chronicle and report.md. Nothing
here changes what the fort does, and no token is spent.

Off (saga_on False): no files, and the chronicle and the report as before.
"""

from __future__ import annotations

import sys

CHRONICLE = {"death": "death", "slaying": "beast", "killing": "beast", "other_death": "beast", "beast": "beast",
             "artifact": "artifact", "curse": "curse", "turned": "curse", "ghost": "curse", "madness": "madness",
             "mood_failed": "madness", "wedding": "birth", "birth": "birth", "office": "birth", "notable": "birth"}


def _where(s: dict):
    """(the fort's folder, its journal, its key) of the overseer's own cycle, or None:
    a plan made for a test, a replay or another fort writes nothing."""
    ov = getattr(sys.modules.get("overseer_cycle"), "_ov", None)
    last = getattr(ov, "LAST_FORT", None)
    if not isinstance(last, dict) or not last.get("key") or last.get("date") != s.get("date"):
        return None
    import memstore
    path = getattr(ov, "JOURNAL", None)
    path = path if path is not None else memstore.journal_path(last["key"])
    return path.parent, path, last["key"]


def note_cycle(s: dict, memory, cfg: dict):
    at = _where(s)
    if at is None:
        return None
    import chronicle
    import saga
    rows = saga.note(s, *at)
    for r in sorted(rows, key=lambda r: r["t"]):
        if r["kind"] == "story":
            chronicle.add_tale(memory, r)
        elif r["kind"] in CHRONICLE:
            chronicle.add(memory, s, CHRONICLE[r["kind"]], r["what"], when=r)
    return None


FEATURE = {
    "name": "saga",
    "config": {"saga_on": True},
    "sections": {"saga_people": {}},       # lua/ai-feat-saga.lua: couples and legends
    "note_cycle": note_cycle,
}
