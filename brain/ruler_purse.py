"""Keep the real-day ruler budget and reservation shared by every fort on the PC.

(0.111) Two holes in the cap closed, each only when `cfg` asks for it (ruler_ask.purse_cfg does):
  ruler_window_h   the ceiling holds for any so many hours, not only for a calendar day: a night over midnight had two
                   days' worth (270,000 at a cap of 150,000)
  ruler_margin     a call reserves so many times its estimate until one has told what a call really costs here, then
                   the estimate and what the last calls cost beyond theirs, the dearest of five (0.117: never less than the margin): the year of fort A cost 9,500 a call where the text alone
                   came to some 4,000, and a call let in on too small a guess ends over the cap
"""

from __future__ import annotations

import copy
import errno
import json
import math
import os
import tempfile
import time
import uuid
from contextlib import contextmanager
from datetime import date
from fractions import Fraction
from pathlib import Path

if os.name == "nt":
    import msvcrt
else:
    import fcntl


BOOK_NAME = "ruler-purse.json"
LOCK_WAIT_S = 5
_REPLACE_WAIT_S = 1
_DEFAULT_CAP = 250_000
_DEFAULT_SHARE = 0.9
_DEFAULT_ROOM = 225_000
_DEFAULT_FLIGHT_S = 600
_FIRST_LIMIT_S = 5 * 3600
_MAX_LIMIT_S = 7 * 86400
_OVERAGE_S = 28 * 86400
_WINDOW_MAX_S = 48 * 3600
_CALLS_KEPT = 200
_MORE_KEPT = 5
_ERRORS = (OSError, TypeError, ValueError, OverflowError, RecursionError)


def _nonnegative(value):
    return (type(value) is int and value >= 0
            or type(value) is float and math.isfinite(value) and value >= 0)


def _count(value):
    return type(value) is int and value >= 0


def _label(value):
    return isinstance(value, str) and bool(value.strip())


def _local_day(now_s):
    if _nonnegative(now_s):
        try:
            return date.fromtimestamp(now_s).isoformat()
        except (OSError, OverflowError, ValueError):
            pass
    return None


def _date_key(value):
    if not isinstance(value, str) or len(value) != 10:
        return False
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def _settings(cfg):
    cfg = cfg if isinstance(cfg, dict) else {}
    cap = cfg.get("pc_token_cap")
    share = cfg.get("ruler_day_share")
    elsewhere = cfg.get("used_elsewhere")
    ttl = cfg.get("ruler_flight_s")
    cap = cap if _nonnegative(cap) else _DEFAULT_CAP
    share = share if _nonnegative(share) and share <= 1 else _DEFAULT_SHARE
    elsewhere = elsewhere if _nonnegative(elsewhere) else 0
    ttl = ttl if _nonnegative(ttl) and ttl > 0 else _DEFAULT_FLIGHT_S

    # Decimal config values must land on the right side of whole-token boundaries.
    gross = Fraction(cap if type(cap) is int else str(cap)) * Fraction(str(share))
    other = Fraction(elsewhere if type(elsewhere) is int else str(elsewhere))
    return math.floor(gross), max(0, math.floor(gross - other)), ttl


def _window_s(cfg):
    hours = cfg.get("ruler_window_h") if isinstance(cfg, dict) else None
    return min(_WINDOW_MAX_S, int(hours * 3600)) if _nonnegative(hours) else 0


def _reserve(book, cfg, guess):
    """What a call reckoned at `guess` is let in on: that and the most the last calls cost beyond their own guess
    (the program's own words round the page are the same each time); `ruler_margin` times it while none has told."""
    margin = cfg.get("ruler_margin") if isinstance(cfg, dict) else None
    if not _nonnegative(margin) or margin <= 0:
        return guess
    seen = [x for x in _rows(book, "more") if _count(x)]
    # (0.117) never less than the margin: after five cheap calls a dear one was let in on its bare estimate
    return max(math.ceil(guess * margin), guess + max(seen, default=0))


def _rows(book, key):
    return book[key] if isinstance(book.get(key), list) else []


def _lately(book, now_s, window_s):
    """The tokens charged in the last `window_s` seconds. A call from the future (a clock set back) still counts."""
    return sum(row[1] for row in _rows(book, "recent")
               if isinstance(row, list) and len(row) == 2 and _nonnegative(row[0]) and _count(row[1])
               and now_s - row[0] < window_s)


@contextmanager
def _lock(path):
    """Keep the lock file in place so contenders always lock the same file."""
    flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_BINARY", 0)
    fd = os.open(path, flags, 0o600)
    try:
        deadline = time.monotonic() + LOCK_WAIT_S
        while True:
            try:
                if os.name == "nt":
                    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                else:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError as error:
                busy = error.errno in (errno.EACCES, errno.EAGAIN, errno.EDEADLK)
                if not busy or time.monotonic() >= deadline:
                    raise
                time.sleep(0.01)
        yield
    finally:
        # Closing the descriptor also releases the kernel lock after process death.
        os.close(fd)


def _atomic_write(path, data):
    """Close the synced temporary file before replacing its destination on Windows."""
    fd, temporary = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        deadline = time.monotonic() + _REPLACE_WAIT_S
        while True:
            try:
                os.replace(temporary, path)
                return
            except PermissionError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.02)
    finally:
        try:
            os.unlink(temporary)
        except OSError:
            pass


def _new_day(spent=False):
    return {"used": 0, "by_fort": {}, "by_kind": {}, "calls": 0, "spent": spent}


def _new_book(day, spent):
    return {
        "v": 1,
        "revision": 0,
        "day": day,
        "days": {day: _new_day(spent)},
        "ceiling": _DEFAULT_ROOM,
        "room": _DEFAULT_ROOM,
        "flight": None,
        "blocked_until_s": 0,
        "limit_delay_s": 0,
    }


def _valid_day(record):
    if not isinstance(record, dict) or type(record.get("spent")) is not bool:
        return False
    used, calls = record.get("used"), record.get("calls")
    if not _count(used) or not _count(calls) or calls > used or bool(calls) != bool(used):
        return False
    for key in ("by_fort", "by_kind"):
        counts = record.get(key)
        if not isinstance(counts, dict):
            return False
        if not all(_label(label) and _count(tokens) and tokens > 0 for label, tokens in counts.items()):
            return False
        if sum(counts.values()) != used:
            return False
    return True


def _valid_book(book):
    if not isinstance(book, dict) or not _count(book.get("v")) or book["v"] != 1:
        return False
    if not all(_count(book.get(key)) for key in ("revision", "ceiling", "room", "limit_delay_s")):
        return False
    if book["room"] > book["ceiling"] or book["limit_delay_s"] > _MAX_LIMIT_S:
        return False
    if not _nonnegative(book.get("blocked_until_s")):
        return False
    day, days = book.get("day"), book.get("days")
    if not _date_key(day) or not isinstance(days, dict) or day not in days or len(days) > 2:
        return False
    if not all(_date_key(key) and key <= day and _valid_day(record) for key, record in days.items()):
        return False
    if "flight" not in book:
        return False
    flight = book["flight"]
    if flight is None:
        return True
    return (
        isinstance(flight, dict)
        and all(_label(flight.get(key)) for key in ("ticket", "fort", "kind"))
        and _date_key(flight.get("day"))
        and flight["day"] in days
        and _count(flight.get("estimate"))
        and flight["estimate"] > 0
        and _nonnegative(flight.get("asked_s"))
        and _nonnegative(flight.get("ttl_s"))
        and flight["ttl_s"] > 0
    )


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate purse key")
        result[key] = value
    return result


def _finite_float(text):
    value = float(text)
    if not math.isfinite(value):
        raise ValueError("non-finite purse number")
    return value


def _read(path):
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return None, None
    try:
        book = json.loads(
            raw.decode("utf-8"), object_pairs_hook=_unique_object,
            parse_float=_finite_float, parse_constant=_finite_float,
        )
        if _valid_book(book):
            return book, None
    except (ValueError, RecursionError):
        pass
    return None, raw


def _load(path, backup_path, day):
    primary, bad_primary = _read(path)
    backup, bad_backup = _read(backup_path)
    bad_path = path.with_suffix(path.suffix + ".bad")

    if bad_primary is not None:
        _atomic_write(bad_path, bad_primary)
    elif primary is None and bad_backup is not None:
        _atomic_write(bad_path, bad_backup)

    if primary is not None and backup is not None:
        if primary["revision"] == backup["revision"] and primary != backup:
            raise ValueError("conflicting purse copies")
        book = max((primary, backup), key=lambda copy_: copy_["revision"])
    else:
        book = primary if primary is not None else backup

    if book is not None:
        return book, book != primary or book != backup
    if day is None:
        return None, False
    spent = bad_primary is not None or bad_backup is not None or bad_path.is_file()
    return _new_book(day, spent), True


@contextmanager
def _edit(directory, day=None):
    """Commit the mirror first so recovery can see a reservation before any caller sends it."""
    if isinstance(directory, str) and not directory.strip():
        raise ValueError("empty purse directory")
    root = Path(directory)
    root.mkdir(parents=True, exist_ok=True)
    path = root / BOOK_NAME
    backup = path.with_suffix(path.suffix + ".bak")
    with _lock(path.with_suffix(path.suffix + ".lock")):
        book, repair = _load(path, backup, day)
        before = copy.deepcopy(book)
        yield book
        if book is not None and (repair or book != before):
            book["revision"] += 1
            data = json.dumps(book, separators=(",", ":"), allow_nan=False).encode("utf-8")
            _atomic_write(backup, data)
            _atomic_write(path, data)


def _settle(book, tokens):
    flight = book["flight"]
    record = book["days"][flight["day"]]
    record["used"] += tokens
    record["calls"] += 1
    for field, label in (("by_fort", flight["fort"]), ("by_kind", flight["kind"])):
        counts = record[field]
        counts[label] = counts.get(label, 0) + tokens
    recent = [*_rows(book, "recent"), [int(flight["asked_s"]), tokens]]
    book["recent"] = recent[-_CALLS_KEPT:]
    book["flight"] = None


def _roll_day(book, day):
    """Retain the sending day's counters until a flight can be settled there."""
    flight = book["flight"]
    if day > book["day"]:
        prior = flight["day"] if flight is not None else book["day"]
        book["days"] = {prior: book["days"][prior], day: _new_day()}
        book["day"] = day
        book["room"] = book["ceiling"]


def _advance(book, day, now_s):
    _roll_day(book, day)
    flight = book["flight"]
    if flight is not None and now_s - flight["asked_s"] > flight["ttl_s"]:
        _settle(book, flight["estimate"])


def _left(book, now_s=None):
    record = book["days"][book["day"]]
    if record["spent"]:
        return 0
    flight = book["flight"]
    reserved = flight["estimate"] if flight is not None and flight["day"] == book["day"] else 0
    left = max(0, book["room"] - record["used"] - reserved)
    window = book.get("window_s")
    if now_s is None or not _count(window) or not window:
        return left
    reserved = flight["estimate"] if flight is not None else 0
    return max(0, min(left, book["ceiling"] - _lately(book, now_s, window) - reserved))


def _denied(why):
    return {"ok": False, "ticket": None, "why": why}


def ask(dir, fort, kind, estimate, now_s, cfg):
    """Grant a ticket only after its reservation has reached both copies."""
    day = _local_day(now_s)
    if day is None or not _label(fort) or not _label(kind) or not _nonnegative(estimate) or estimate <= 0:
        return _denied("invalid request")

    try:
        ceiling, room, ttl = _settings(cfg)
        estimate = math.ceil(estimate)
        with _edit(dir, day) as book:
            _advance(book, day, now_s)
            if day < book["day"]:
                return _denied("clock moved back")
            book["ceiling"], book["room"] = ceiling, room
            if now_s < book["blocked_until_s"]:
                return _denied("provider cooldown")
            if book["flight"] is not None:
                return _denied("call in flight")
            book["window_s"], guess = _window_s(cfg), estimate
            estimate = _reserve(book, cfg, estimate)
            if estimate > _left(book):
                return _denied("daily budget")
            if estimate > _left(book, now_s):
                return _denied("night budget")

            ticket = uuid.uuid4().hex
            book["flight"] = {
                "ticket": ticket, "fort": fort, "kind": kind, "estimate": estimate, "guess": guess,
                "day": day, "asked_s": now_s, "ttl_s": ttl,
            }
            return {"ok": True, "ticket": ticket, "why": ""}
    except _ERRORS:
        return _denied("purse unavailable")


def done(dir, ticket, used, now_s, outcome):
    """Settle a matching flight once, using its estimate if usage is unavailable."""
    day = _local_day(now_s)
    if day is None or not _label(ticket):
        return
    outcome = outcome if isinstance(outcome, str) else ""
    try:
        with _edit(dir, day) as book:
            # A late answer to the flight still open brings the real count and the limit's news.
            flight = book["flight"]
            if flight is None or flight["ticket"] != ticket:
                _advance(book, day, now_s)
                return
            _roll_day(book, day)

            tokens = math.ceil(used) if _nonnegative(used) and used > 0 else flight["estimate"]
            if outcome in ("ok", "good", "success") and _nonnegative(used) and used > 0 and _count(flight.get("guess")):
                book["more"] = [*_rows(book, "more"), max(0, tokens - flight["guess"])][-_MORE_KEPT:]
            _settle(book, tokens)
            delay = 0
            if outcome == "limit":
                delay = min(_MAX_LIMIT_S, max(_FIRST_LIMIT_S, 2 * book["limit_delay_s"]))
                book["limit_delay_s"] = delay
            elif outcome == "overage":
                delay = _OVERAGE_S
            elif outcome in ("ok", "good", "success"):
                book["limit_delay_s"] = 0
            if delay:
                book["blocked_until_s"] = max(book["blocked_until_s"], now_s + delay)
    except _ERRORS:
        return


def release(dir, ticket):
    """Give back a matching reservation when the caller sent nothing."""
    if not _label(ticket):
        return
    try:
        with _edit(dir) as book:
            if book is not None and book["flight"] is not None and book["flight"]["ticket"] == ticket:
                book["flight"] = None
    except _ERRORS:
        return


def today(dir, now_s):
    """Report settled usage and the room left after outstanding reservations."""
    day = _local_day(now_s)
    if day is not None:
        try:
            with _edit(dir, day) as book:
                _advance(book, day, now_s)
                record = book["days"][book["day"]]
                used = max(record["used"], book["ceiling"]) if record["spent"] else record["used"]
                return {
                    "used": used,
                    "by_fort": dict(record["by_fort"]),
                    "by_kind": dict(record["by_kind"]),
                    "calls": record["calls"],
                    "left": _left(book, now_s) if day == book["day"] else 0,
                    "blocked_until_s": book["blocked_until_s"],
                }
        except _ERRORS:
            pass
    return {"used": _DEFAULT_ROOM, "by_fort": {}, "by_kind": {}, "calls": 0,
            "left": 0, "blocked_until_s": 0}
