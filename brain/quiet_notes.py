"""Quiet notes (0.110, 4.5): one line a standing matter, and a Needs you only for
what the owner can do.

Last night's logs held 1,000 to 1,700 note lines a year a fort: the same matter said
again each time its words moved (a raving dwarf in another room, miasma on other
tiles). Here a note's *matter* is what it is about: its first words without numbers,
places, titles and what follows the first colon. A matter is printed when it is new,
then once in REMIND_DAYS while it stands. Every line still goes where it went before
(standing.json, the panel, the memory), and each change of words into the fort's own
notes.log; only the night's log is quiet.

(0.111) The first game of 0.110 wrote 171 lines in 27 days: 49 of them were said twice, because the overseer had
been started again and what was printed was known to the process only. It is kept beside notes.log now
(quiet.json); an autosave loaded after a crash, a few days back, makes nothing new. The AI's own workings (OWN_WORK:
a step held, a level's placement, a mission's turn) go to notes.log alone; a thirsty or mad dwarf is one matter,
whichever rule speaks of them.

Off (`saga_notes_book_on`): the notes as 0.110 printed them.

A failing rule ("rule x failed ...") is never quiet: loud() lines are printed as before.
"""

from __future__ import annotations

import json
import re

REMIND_DAYS = 336            # a year: a matter standing so long is said again
AGAIN_DAYS = 168              # gone this long and back: new again
BACK_DAYS = 84               # a save this much older is another story: all is new again; less is a crash's autosave
SAVE_DAYS = 7                # the book is written at least so often while nothing new is said
BOOK = "quiet.json"
KEPT = 600                   # matters remembered a fort
LOUD = re.compile(r"^(?:rule |quiet rule:|cycle |\w+ failed)", re.I)   # (run_digest reads the quiet rules in the log)

FULL_BYTES = 3_000_000       # notes.log, and one old copy
_FULL: dict = {}
_SAVED: dict = {}            # {fort key: the day its book was last written}
SEEN: dict = {}              # {fort key: {matter: [last seen day, last printed day]}}

_QUOTED = re.compile(r'\s*[“"][^“”"]*[”"]')
_PAREN = re.compile(r"\([^()]*\)")
_NUM = re.compile(r"[-+~]?\d[\d.,%/]*")
_PLACE = re.compile(r"\b(?:at )?[xyz]N\b|\belevation N\b|\bzN\b")
_PERSON = re.compile(r'^[^"“:;()]{2,60} ["“][^"”]*["”],? [^:;()]*?(?= (?:has|is|stays|was|carries|would|lies)\b|:|$)')
_NAMED = re.compile(r'[^\W\d_][\w\'’-]* [^\W\d_][\w\'’-]* ["“][^"”]*["”](?:, [A-Z][a-z]+(?: [A-Z][a-z]+)?)?')
GRAVE = re.compile(r"\b(?:insane|raving|berserk|melancholy|catatonic|starving|dehydrated|thirsty|dying|bleed|no way to drink|walk to a drink|drink in reach)", re.I)   # each dwarf's own
THIRST = re.compile(r"\b(?:thirsty|parched|dehydrated|dying of thirst|no way to drink|unconscious in bed and close to dying)\b", re.I)
MAD = re.compile(r"\binsane\b|\braving mad\b", re.I)
_WHO = re.compile(r"([^\W\d_][\w'’-]* [^\W\d_][\w'’-]*) [\"“]")
# the AI's own workings: true, and of use to whoever mends it, but nothing stands or falls in the fort by them
OWN_WORK = re.compile("|".join((
    r"^held: ", r"refused \d+ times in a row for the same reason", r"^stuck: the AI's \S+ order", r"went to the classic placement",
    r"^next level by the fort's temperament", r"^the water survey is due", r"^design: the fort's language is written by rules",
    r"^World screen: .+ set up \(", r"one mission at a time$", r"^the next building place that comes free", r"has no more room for the .+: the next",
    r"^the season's \w+ (?:waits|goes ahead)", r"\bwaits? apart for\b", r"^the alarm stays up", r"stay inside a while yet",
    r"but not while (?:a threat is near|the civilian alert is on)", r"^the alarm is up: the squads are left", r"\bkey workers?\b.* haul\b",
    r"\bnot asked again\b", r"^work leash:", r"^soldier far from his post",
    # (0.118) read as a player reads them, a third of a year's lines were the AI's own book-keeping
    r"^the cavern wells' watcher: ", r"^cavern well \d+: ", r"^\d+ planned building\(s\) wait for parts", r"^\d+ building\(s\) ordered over \d+ days ago",
    r"^\d+ work order\(s\) haven't moved", r"^\d+ of the AI's work order\(s\)", r"^\d+ unfinished building projects fill", r"^care judged: ",
    r"^the digging at x\d", r"\(project \d+: \d+ of \d+ tiles dug", r"\(project \d+\): \w+, ", r"and not built yet: no second one asked", r"^halls: the \w+ \(zone",
    r"^why the loose cups", r"^\d+ loose cup\(s\) wait", r"^\d+ bodies and rotten things marked", r"^\d+ rotting thing\(s\) near the miasma lie in a stockpile",
    r"^World screen: .+ stopped at", r"^the messenger's last send stopped", r"^a mission to \w+ waits: the last try stopped", r": held: .+ asked \d+ times",
    r"^\d+ new level\(s\) or well\(s\) wait for", r"^why no cavern|^no cistern site: ", r"^the last building (?:slot|place)\b", r"^workshops level #", r"^\d+ spare \w+(?: \w+)? (?:lie|not picked)",
    r"^(?:.+: )?(?:\d+(?:, \d+)* )goes \(\d", r"^the muddied farm|^farm plots no", r"^raids: the civ the fort is making contact")))
MIASMA = re.compile(r"^miasma\b")
VAMPIRE = re.compile(r"\bis a vampire\b")
SHORT = 14                   # a first part this short names a rule, not the matter: the next part counts too


def book_on() -> bool:
    try:
        from planner_core import PLANNER_CONFIG as cfg
    except Exception:  # noqa: BLE001  (a tool without the planner)
        return True
    return cfg.get("saga_notes_book_on", True) is True


def matter(note: str) -> str:
    """What a note is about."""
    s = str(note)
    who = _WHO.search(s) if book_on() else None
    if who and (MAD.search(s) or THIRST.search(s)):       # one dwarf's trouble, by whichever rule
        return f"{'mad' if MAD.search(s) else 'thirst'} {who[1].lower()}"
    if who and VAMPIRE.search(s):                         # (0.118) found out by one rule, sent away by another
        return f"vampire {who[1].lower()}"
    if book_on() and MIASMA.match(s):                     # (0.118) three rules, three lines the same day
        return "miasma far off" if "none where the dwarves live" in s else "miasma"
    if not GRAVE.search(s):
        s = _NAMED.sub("one", _PERSON.sub("one", s))    # "X, Axe Lord stays in the squad": the matter, not the man
    s = _QUOTED.sub("", s)
    for _ in range(3):
        s = _PAREN.sub("", s)
    s = _NUM.sub("N", s)
    s = _PLACE.sub("", s)
    parts = re.split(r"[:;]\s", s, maxsplit=2)
    head = parts[0]
    if len(head.strip()) < SHORT and len(parts) > 1:
        head += ": " + parts[1].split(",")[0]
    return re.sub(r"\W+", " ", head).strip().lower()[:80]


def loud(note: str) -> bool:
    return bool(LOUD.match(str(note)))


def fresh(key: str, notes: list, day: int, seen: dict | None = None) -> list:
    """The quiet notes to print this cycle; the rest stand as they stood."""
    book = (SEEN if seen is None else seen).setdefault(key, {})
    ahead = max((v[0] for v in book.values()), default=day)
    if ahead - day >= (BACK_DAYS if book_on() else 1):
        book.clear()                          # an older save: everything is new again
    elif ahead > day:                         # a crash's autosave, some days back: what stood stands
        for v in book.values():
            v[0], v[1] = min(v[0], day), min(v[1], day)
    out = []
    for n in notes:
        if loud(n):
            continue
        m = matter(n)
        v = book.pop(m, None)
        new = v is None or day - v[0] >= AGAIN_DAYS or day - v[1] >= REMIND_DAYS
        book[m] = [day, day if new else v[1]]
        if new:
            out.append(n)
    while len(book) > KEPT:
        del book[next(iter(book))]
    return out


# --- Needs you ---------------------------------------------------------------------------
# The AI's own work that hasn't come right yet. The owner can't do more about these than
# the AI, which goes on trying: they are told as notes. (24 Dec: 29 of 34 were these.)
OWN = (re.compile(r"^(?:LONG WAIT: )?(?:the|a) [\w -]+ planned at .+ has waited \d+ days"),
       re.compile(r"^LONG WAIT: .+ is the cavern way's"),
       re.compile(r"in bed, can't stand to walk to a drink and the AI could not get water"),
       re.compile(r"has no way to drink and the AI could not open one"),
       re.compile(r"is dehydrated with drink in reach and the AI found nothing"),
       re.compile(r"^(?:missions|Make contact) \(13b\): the AI's try to .+ stopped"))


def load(folder, key: str) -> None:
    """What was printed before the overseer was started again."""
    if folder is None or key in SEEN:
        return
    try:
        rows = json.loads((folder / BOOK).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        rows = {}
    SEEN[key] = {k: list(v) for k, v in (rows.items() if isinstance(rows, dict) else ())
                 if isinstance(v, list) and len(v) == 2 and all(isinstance(x, int) and not isinstance(x, bool) for x in v)}


def save(folder, key: str, day: int, new: bool) -> None:
    last = _SAVED.get(key)
    if folder is None or not new and last is not None and 0 <= day - last < SAVE_DAYS:
        return
    folder.mkdir(parents=True, exist_ok=True)
    part = folder / (BOOK + ".part")
    part.write_text(json.dumps(SEEN.get(key) or {}, ensure_ascii=False), encoding="utf-8")
    part.replace(folder / BOOK)
    _SAVED[key] = day


LEVER = re.compile(r"^lever \d+'s link job .+: the AI cancels the job")       # (0.111) asked for again by the AI itself


def printed(folder, key: str, notes: list, day: int, stamp: str) -> list:
    """What the log shows of this cycle's notes; every changed one goes to the
    fort's own notes.log, so nothing a later look needs is lost. Never raises."""
    from memstore import cap_file
    kept = book_on()
    if kept:
        load(folder, key)
    new = [n for n in fresh(key, notes, day) if not (kept and OWN_WORK.search(n))]
    try:
        if kept:
            save(folder, key, day, bool(new))
        old = _FULL.get(key, set())
        now = {re.sub(r"\d+", "#", n): n for n in notes}
        more = [n for sh, n in now.items() if sh not in old]
        if folder is None:
            _FULL[key] = old & set(now)      # nothing written: what is new now is written once there is a folder
        elif more:
            folder.mkdir(parents=True, exist_ok=True)
            cap_file(folder / "notes.log", FULL_BYTES)
            with (folder / "notes.log").open("a", encoding="utf-8") as f:
                f.write("".join(f"[{stamp}] {n}\n" for n in more))
        if folder is not None:
            _FULL[key] = set(now)            # only now: a write that failed is tried again
    except OSError:
        pass
    return new


def his(todo: list) -> tuple[list, list]:
    """(what only the owner can do, what the AI is still at)."""
    own = [t for t in todo if any(p.search(t) for p in (OWN + (LEVER,) if book_on() else OWN))]
    return [t for t in todo if t not in own], own
