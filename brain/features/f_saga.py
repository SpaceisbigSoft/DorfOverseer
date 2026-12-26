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

import planner_slider_ends as _ends
import planner_slider_shows as _shows
import planner_squad_names as _squads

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
    told = f"{r['id']}|{r['t']}|{r.get('text') or ''}"
    return f"{zlib.crc32(told.encode()):08x}"


def _worth() -> bool:
    from planner_core import PLANNER_CONFIG as cfg
    return cfg.get("saga_worth_on") is True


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
    if _worth():
        import saga_tales
        rows = saga_tales.without_moons(rows)            # (0.118) one cursed dwarf's every moon was the fort's story, three lines of four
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


def _short(text: str, n: int) -> str:
    from character import whole
    return whole(text, n)


_KEPT: dict = {}          # (0.118) the rows as last read, whose file they are and the cast made of them


def _rows(folder) -> list:
    """The saga's rows, read again only once the file changed: it grows for as long as the fort stands, and reading it and
    making the cast of it had grown from 3 to 100 of a cycle's ms in thirteen years more (tools/play_forward.py, fort A).
    For readers only: nobody may change a row of them."""
    import saga
    try:
        st = (folder / saga.FILE).stat()
        at = (str(folder), st.st_size, st.st_mtime_ns)
    except OSError:
        at = None
    if at is None or _KEPT.get("at") != at:
        _KEPT.clear()
        _KEPT.update(at=at, rows=saga.read(folder))
    return _KEPT["rows"]


def _cast(rows: list) -> dict:
    """The living cast, a line each."""
    import saga
    if rows is _KEPT.get("rows") and "cast" in _KEPT:
        return dict(_KEPT["cast"])
    cast: dict = {}
    for h in saga.heroes(rows, 24):
        if h["alive"] and isinstance(h.get("unit"), int) and len(cast) < 12:
            # (0.118) an office is no deed: the camera says it from the game ("became chief medical dwarf (250), the chief
            # medical dwarf"), and one who lost it was shown as its holder
            deeds = [d for d in h["deeds"] if not d.startswith("became ") or " legendary " in d]
            if deeds:
                cast[str(h["unit"])] = _short(deeds[-1], 70)
    if rows is _KEPT.get("rows"):
        _KEPT["cast"] = cast
    return dict(cast)


def for_camera(memory, s: dict, rows: list) -> None:
    """(0.110, 4.7) What the camera is told of the saga: the living cast, a line each,
    and the names of the fort's works by their levels' ids. Kept with the memory."""
    mine = memory.ext.setdefault("saga", {})
    mine["cast"] = _cast(rows)
    lm = s.get("landmarks")
    works = {}
    for e in (lm.get("list") if isinstance(lm, dict) else None) or []:
        if isinstance(e, dict) and e.get("name"):
            for i in e.get("project_ids") or []:
                works[str(i)] = _short(str(e["name"]), 60)
    mine["works"] = dict(list(works.items())[-10:])


def camera_extra(memory) -> dict:
    """For overseer_words.camera_feed."""
    from planner_core import PLANNER_CONFIG as cfg
    if cfg.get("saga_on") is not True or cfg.get("saga_camera_taste_on") is not True:
        return {"taste": False}
    mine = (getattr(memory, "ext", None) or {}).get("saga") or {}
    out = {"taste": True, "works": mine.get("works") or {}}
    try:
        from ruler_honest import camera        # (0.111, 4.7) the ruler's works by name, and what they came to
        now = ((getattr(memory, "ext", None) or {}).get("ruler") or {}).get("_tick")
        out.update(camera(memory, cfg, now) if isinstance(now, int) else {})
    except Exception:  # noqa: BLE001  (the captions go on without them)
        pass
    return out


def note_cycle(s: dict, memory, cfg: dict):
    at = _where(s)
    if at is None:
        return None
    import saga
    saga.note(s, *at, tales=cfg.get("saga_worth_on") is True, news=cfg.get("saga_news_on") is True)
    rows = _rows(at[0])
    tell(memory, s, rows)
    import late_years
    if late_years.late_on(cfg):
        memory.ext.setdefault("saga", {})["count"] = late_years.count(rows)
    if cfg.get("saga_camera_taste_on") is True:
        for_camera(memory, s, rows)
    return None


def _record(action: dict, reply: dict, memory, now: int) -> None:
    _shows.record(action, reply, memory, now)
    _squads.record(action, reply, memory, now)


FEATURE = {
    "name": "saga",
    "config": {**_squads.CONFIG,       # (0.112, 7.4) every squad a name of its own (brain/planner_squad_names.py)
               **_shows.CONFIG,        # (0.110, 7.2) Craft, Piety, Justice, Outsiders, Deference in a grown fort (brain/planner_slider_shows.py)
               "saga_on": True,
               "saga_camera_taste_on": True,    # (0.110, 4.7) stories to their end, people before places (lua/ai-camera-taste.lua)
               "saga_character_on": True,       # (0.110, 7.3) quirks and ages after year one, names of their own (brain/character.py)
               "saga_late_on": True,            # (0.111, 7.3) quirks and ages only years give, a fort's own names for them (brain/late_years.py)
               "saga_quiet_notes_on": True,     # (0.110, 4.5) one log line a standing matter; Needs you only for his own acts (brain/quiet_notes.py)
               "saga_notes_book_on": True,      # (0.111, 4.5) what was printed is kept over a restart; the AI's own workings to notes.log alone
               "saga_news_on": True,            # (0.112, 4.5) a vampire sent away, a breach, an heir, a people met (brain/saga_news.py)
               "saga_worth_on": True},     # (0.110, 4.5) people counted, raids and works told, a yearly chapter (brain/saga_tales.py)
    "sections": {"saga_people": {}},       # lua/ai-feat-saga.lua: couples and legends
    "note_cycle": note_cycle,
    "rules": [("late", _shows.rule), ("late", _squads.rule), ("late", _ends.withhold)],
    "classes": {r: "expansion" for r in _shows.RULES + _squads.RULES},
    "themes": {r: "what the fort cares for" for r in _shows.RULES + _squads.RULES},
    "record": _record,
}
