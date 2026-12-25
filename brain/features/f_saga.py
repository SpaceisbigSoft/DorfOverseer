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
import zlib

CHRONICLE = {"death": "death", "slaying": "beast", "killing": "beast", "other_death": "beast", "beast": "beast",
             "artifact": "artifact", "curse": "curse", "turned": "curse", "ghost": "curse", "madness": "madness",
             "mood_failed": "madness", "wedding": "birth", "birth": "birth", "office": "birth", "notable": "birth"}


WINDOW = 14 * 1200        # rows this far back are looked at again: a crash can part the file from the save
MARKS_MAX = 250


def _where(s: dict):
    """(the fort's folder, its journal, its key) of the overseer's own cycle, or None:
    a plan made for a test, a replay or another fort writes nothing."""
    ov = getattr(sys.modules.get("overseer_cycle"), "_ov", None)
    last = getattr(ov, "LAST_FORT", None)
    if not isinstance(last, dict) or not last.get("key") or last.get("date") != s.get("date") \
            or ov.fort_key(s) != last["key"]:
        return None
    import memstore
    path = getattr(ov, "JOURNAL", None)
    path = path if path is not None else memstore.journal_path(last["key"])
    return path.parent, path, last["key"]


def _mark(r: dict) -> str:
    """A row as the save remembers having told it (a story told again is another)."""
    return f"{zlib.crc32(f"{r['id']}|{r['t']}|{r.get('text') or ''}".encode()):08x}"


def tell(memory, s: dict, rows: list) -> None:
    """The saga's rows into the save's chronicle, each once. What was told is kept in
    the same save as the chronicle, not in the saga's files: a crash between the two,
    or an older save, leaves neither a gap nor an entry of what hasn't happened."""
    import chronicle
    from util import date_tick
    now = date_tick(s.get("date"))
    mine = memory.ext.setdefault("saga", {})
    chronicle.forget_after(memory, now)
    if not isinstance(mine.get("from"), int) or mine["from"] > now:
        mine.update({"from": now, "told": []})       # from here on: the past before the first look is in the file only
    # an event can come a season's turn late; the window goes back from now, never before the start
    near = [r for r in rows if max(mine["from"] - 1200, now - WINDOW) <= r["t"] <= now + 1200]
    told = [m for m in mine.get("told") or [] if isinstance(m, str)]
    had = set(told)
    for r in near:
        m = _mark(r)
        if m in had:
            continue
        if r["kind"] == "story":
            chronicle.add_tale(memory, r)
        elif r["kind"] in CHRONICLE:
            chronicle.add(memory, s, CHRONICLE[r["kind"]], r["what"], when=r)
        told.append(m)
    keep = {_mark(r) for r in near}
    mine["told"] = [m for m in told if m in keep][-MARKS_MAX:]


def note_cycle(s: dict, memory, cfg: dict):
    at = _where(s)
    if at is None:
        return None
    import saga
    saga.note(s, *at, tales=cfg.get("saga_worth_on") is True)
    tell(memory, s, saga.read(at[0]))
    return None


FEATURE = {
    "name": "saga",
    "config": {"saga_on": True,
               "saga_quiet_notes_on": True,     # (0.110, 4.5) one log line a standing matter; Needs you only for his own acts (brain/quiet_notes.py)
               "saga_worth_on": True},     # (0.110, 4.5) people counted, raids and works told, a yearly chapter (brain/saga_tales.py)
    "sections": {"saga_people": {}},       # lua/ai-feat-saga.lua: couples and legends
    "note_cycle": note_cycle,
}
