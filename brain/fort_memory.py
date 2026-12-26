"""(0.115) What a fort takes of the PC's memory: measured, never guessed twice.

    python brain/fort_memory.py            this folder's fort: what each load of its game took, and what grew with it
    python brain/fort_memory.py fits --docs <folder> --want "A B" [--with "C"]     (keepers-common.ps1 asks this)

No log before 0.115 held a figure; "5 GB a game" was one look on 24 Dec. Now the keeper looks once a minute at its
own game (its private memory: what it asked Windows for, in the RAM or paged out; the overseer and the keeper with it):

  * logs/memory.jsonl, a row every 10 minutes: hours since the load, the game, the AI, what the PC has left, and beside
    them what might grow: units, the dead among them, DFHack's Lua memory, the game's tick. `growth` reads them.
  * <PC-wide folder>/fort-memory/<folder>.json: the last loads (first, last, peak, hours) and this keeper's word.

`need` turns the loads into one figure: the highest peak, the growth the longest load never got to (a fresh start
comes every 3 hours), a tenth more. Until a load of an hour was seen, CAREFUL_GB or its peak if that is higher; another
fort's figure is never borrowed. `fits` is the start check of the keepers' window, the watchdog and the single start:
the running forts' own growth is set aside first, then the forts are let in by importance, and RESERVE_GB stays free.
The order of importance is that of the letters in DF-AI/logs/forts-on.txt (no such file: A to F): the last goes first.

Memory short while forts run (`Guard`): under LOW_GB for HOLD_S (BAD_GB: BAD_HOLD_S), and not over again until it is
above LOW_GB + CLEAR_MORE_GB. Then one fort, the least important that has been calm for CALM_S by fresh_start.read_calm
(no siege, no alarm, no shut gate, DF not saving, no season's end), is saved and closed the way a fresh start does it,
and stays closed. One at a time over the whole PC (closing.json), never the last one. Closing is on trial
(`memory_close_on`, switches_off.TRIAL); as shipped the least important fort's keeper only says so in alerts.txt.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

CONFIG = {"memory_check_on": True}     # the measure, the start check, the word when memory is short (memory_close_on: planner_config_features)
GB = 1e9
CAREFUL_GB = 5.0              # a fort without a measured load (one look, 24 Dec: 4.8; the bench's game stood at 2.9 on 25 Dec)
RESERVE_GB = 2.0              # stays free at a start
LOW_GB, CLEAR_MORE_GB, HOLD_S = 1.5, 1.0, 300
BAD_GB, BAD_HOLD_S = 0.7, 60
CALM_S = 120
BEFORE_S = 150                # calm for so much longer before a fort closes ahead of a less important one (the words are up to a minute old)
LOOK_S, ROW_S = 60, 600
FULL_H = 1.0                  # a load this long counts as measured
SETTLED_H = 0.25              # ... its growth is counted from here (the load itself is over)
PERIOD_H = 3.0                # a game is started fresh about this often
MARGIN = 1.1
LOADS_KEPT = 8
ALIVE_S = 240                 # another keeper's word older than this: that fort isn't counted as running
CLOSED_HOLD_S = 600           # after a close nobody closes another: the memory comes back first
CLOSING_MAX_S = 1800          # a close under way for longer than this: its keeper is gone
RETRY_S = 1800                # a close that could not be done
PIDS_AGAIN_S = 300
ROWS_MAX = 2_000_000
LETTERS = {"DF-AI": "A", "DF-AI-B": "B", "DF-AI-C": "C", "DF-AI-D": "D", "DF-AI-E": "E", "DF-AI-F": "F"}
SHORT, HELD, HOW = "memory runs short", "HELD", "calm, memory runs short on this PC"


def _good(v) -> float | None:
    import math
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v >= 0 else None


def _cfg() -> dict:
    try:
        from dfhack import read_config
        c = read_config()
        return c if isinstance(c, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def _own(name: str, default: float) -> float:
    v = _good(_cfg().get(name))
    return default if v is None else v


def check_on() -> bool:
    c = _cfg()
    off = c.get("switches_off")
    return c.get("memory_check_on") is not False and not (isinstance(off, list) and "memory_check_on" in off)


def close_on() -> bool:
    """On trial: only by this fort's own config.json "switches_on" (the keeper's process has no PLANNER_CONFIG applied)."""
    c = _cfg()
    want, off = c.get("switches_on"), c.get("switches_off")
    return isinstance(want, list) and "memory_close_on" in want and not (isinstance(off, list) and "memory_close_on" in off)


# --- the figures Windows (or Linux, for the tests) gives ---------------------------------------------------------------

def process_gb(pid) -> tuple[float, float] | None:
    """(private, in the RAM) of one process, or None."""
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0:
        return None
    if os.name != "nt":
        try:
            text = Path(f"/proc/{pid}/status").read_text(encoding="utf-8", errors="replace")
        except OSError:
            return None
        v = {k: int(n) * 1024 / GB for k, n in re.findall(r"^(VmRSS|RssAnon|VmSwap):\s+(\d+) kB", text, re.M)}
        return (v.get("RssAnon", 0.0) + v.get("VmSwap", 0.0), v["VmRSS"]) if "VmRSS" in v else None
    import ctypes
    from ctypes import wintypes

    class Counters(ctypes.Structure):                      # PROCESS_MEMORY_COUNTERS_EX
        _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [(n, ctypes.c_size_t) for n in (
            "peak_ws", "ws", "peak_paged", "paged", "peak_nonpaged", "nonpaged", "pagefile", "peak_pagefile", "private")]
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.restype = wintypes.HANDLE
    k.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    k.K32GetProcessMemoryInfo.argtypes = (wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD)
    k.K32GetProcessMemoryInfo.restype = wintypes.BOOL
    k.CloseHandle.argtypes = (wintypes.HANDLE,)
    for rights in (0x1010, 0x1000):                        # QUERY_LIMITED_INFORMATION, with VM_READ first
        h = k.OpenProcess(rights, False, pid)
        if not h:
            continue
        try:
            c = Counters()
            c.cb = ctypes.sizeof(c)
            if k.K32GetProcessMemoryInfo(h, ctypes.byref(c), c.cb):
                return c.private / GB, c.ws / GB
        finally:
            k.CloseHandle(h)
    return None


def pc_gb() -> tuple[float, float] | None:
    """(RAM free, what may still be asked for: RAM and page file together), or None when it can't be told."""
    if os.name != "nt":
        try:
            m = re.search(r"MemAvailable:\s+(\d+)", Path("/proc/meminfo").read_text())
        except OSError:
            return None
        return (int(m[1]) * 1024 / GB,) * 2 if m else None
    import ctypes

    class Status(ctypes.Structure):                        # MEMORYSTATUSEX
        _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in (
            "total", "free", "limit", "commit", "virtual", "virtual_free", "extended")]
    s = Status()
    s.length = ctypes.sizeof(s)
    return (s.free / GB, s.commit / GB) if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s)) else None


def free_gb() -> float | None:
    """The scarcer of the two: with the page file full a game dies though the RAM has room."""
    v = pc_gb()
    return min(v) if v else None


# --- the books ----------------------------------------------------------------------------------------------------------

def books_dir() -> Path:
    import fresh_start
    return fresh_start.pc_dir().parent / "fort-memory"


def _file(folder: Path) -> Path:
    import fresh_start
    return books_dir() / f"{fresh_start._safe(Path(folder).name)}.json"


def book(folder) -> dict:
    """That folder's own book; {} when there is none, or it is another folder's of the same name."""
    from util import load_json, same_path
    d = load_json(_file(Path(folder)), {})
    return d if same_path(d.get("folder"), str(folder)) else {}


def books() -> list[dict]:
    from util import load_json
    try:
        got = [load_json(f, {}) for f in sorted(books_dir().glob("*.json")) if f.name != "closing.json"]
    except OSError:
        return []
    return [d for d in got if isinstance(d.get("folder"), str)]


def _write(path: Path, data: dict) -> None:
    from dfhack import write_atomic
    path.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(path, json.dumps(data))


def need(b: dict) -> tuple[float, bool]:
    """(GB this fort is to be given, whether that was measured)."""
    loads = [x for x in b.get("loads") or [] if isinstance(x, dict) and _good(x.get("peak")) is not None and _good(x.get("hours")) is not None] \
        if isinstance(b.get("loads"), list) else []
    full = [x for x in loads if x["hours"] >= FULL_H]
    peak = max((x["peak"] for x in loads), default=0.0)
    if not full:
        return max(CAREFUL_GB, peak * MARGIN), False
    grown = [(x["last"] - x["first"]) / (x["hours"] - SETTLED_H) for x in full if _good(x.get("first")) is not None and _good(x.get("last")) is not None]
    more = max(0.0, max(grown, default=0.0)) * max(0.0, PERIOD_H - max(x["hours"] for x in full))
    return (peak + more) * MARGIN, True


def note_load(loads: list, born, hours: float, gb: float) -> list:
    """This look put into the load it belongs to (the game's own beginning names it)."""
    loads = [x for x in loads if isinstance(x, dict)] if isinstance(loads, list) else []
    if not loads or loads[-1].get("born") != born:
        loads.append({"born": born, "hours": 0.0, "first": None, "last": gb, "peak": gb, "at": f"{datetime.now():%Y-%m-%d %H:%M}"})
    x = loads[-1]
    if x.get("first") is None and hours >= SETTLED_H:
        x["first"] = round(gb, 3)
    # (a keeper started again counts its hours anew: the longer count stands)
    x.update(hours=round(max(hours, _good(x.get("hours")) or 0.0), 3), last=round(gb, 3), peak=round(max(gb, _good(x.get("peak")) or 0.0), 3))
    return loads[-LOADS_KEPT:]


# --- importance ---------------------------------------------------------------------------------------------------------

def order(docs) -> list[str]:
    """The forts' letters, the most important first (forts-on.txt as written; the rest after it)."""
    letters = list("ABCDEF")
    try:
        lines = (Path(docs) / "DF-AI" / "logs" / "forts-on.txt").read_text(encoding="utf-8-sig", errors="replace").splitlines()
    except OSError:
        return letters
    line = next((s.strip() for s in lines if s.strip() and not s.strip().startswith("#")), "")
    if not re.fullmatch(r"[A-Fa-f](\s*[,\s]\s*[A-Fa-f])*", line):
        return letters
    said = list(dict.fromkeys(re.findall(r"[A-F]", line.upper())))
    return said + [x for x in letters if x not in said]


def rank(folder) -> int:
    """0: the most important. A folder that is no fort's (a bench) comes after them all."""
    folder = Path(folder)
    x = LETTERS.get(folder.name)
    return order(folder.parent).index(x) if x else len(LETTERS)


# --- the start check ----------------------------------------------------------------------------------------------------

def _cached(run):
    seen: dict = {}

    def go(cmd, **kw):
        if tuple(cmd) not in seen:
            seen[tuple(cmd)] = run(cmd, **kw)
        return seen[tuple(cmd)]
    return go


def open_now(folder: Path, run) -> float:
    """What this fort's game holds already (0: it isn't open, or that can't be told)."""
    import night_guard
    from util import load_json
    b = book(folder)
    pid = b.get("pid") if night_guard.same(b.get("pid"), b.get("born")) else None
    if pid is None:
        import revive
        exe = load_json(folder / "config.json", {}).get("df_launch")
        pids = revive._exe_pids(exe, run) if isinstance(exe, str) and exe.lower().endswith(".exe") else None
        pid = pids[0] if pids else None
    got = process_gb(pid) if pid else None
    return got[0] if got else 0.0


def fits(docs, want: list[str], started: list[str] = (), free: float | None = None, held=None, run=subprocess.run) -> tuple[list[str], list[str]]:
    """(the letters of `want` that may start, the lines to say). `started`: started a moment ago, their games not up yet.
    What can't be told holds nobody back."""
    import night_guard
    docs, held, run = Path(docs), held or open_now, _cached(run)
    free = free_gb() if free is None else free
    if free is None or not check_on():
        return list(want), []
    folder = {v: docs / k for k, v in LETTERS.items()}
    reserve, line, ok = _own("memory_reserve_gb", RESERVE_GB), order(docs), []
    left, out = free - reserve, []
    for x in line:
        if x not in want and (x in started or night_guard.marked("keeper-wanted.json", folder[x] / "logs")):
            left -= max(0.0, need(book(folder[x]))[0] - held(folder[x], run))         # (the growth it has still before it)
    for x in line:
        if x not in want:
            continue
        gb, sure = need(book(folder[x]))
        more = max(0.0, gb - held(folder[x], run))
        if more <= left or more == 0:
            ok.append(x)
            left -= more
        else:
            out.append(f"{x}: not started, too little memory: it takes {gb:.1f} GB ({'measured' if sure else 'not measured yet, a careful guess'}), "
                       f"and {max(0.0, left):.1f} are left for it ({free:.1f} GB free, {reserve:g} kept free, the forts that run or start before it counted).")
    return ok, out


# --- while the forts run --------------------------------------------------------------------------------------------------

def _grown_with(folder: Path) -> dict:
    """The newest perf.jsonl's last row: what the memory may have grown with."""
    try:
        f = max(folder.glob("forts/*/perf.jsonl"), key=lambda p: p.stat().st_mtime)
        with f.open("rb") as h:
            h.seek(max(0, f.stat().st_size - 8192))
            r = json.loads(h.read().decode("utf-8", "replace").strip().splitlines()[-1])
    except (OSError, ValueError, IndexError):
        return {}
    u, lua = r.get("units") if isinstance(r.get("units"), dict) else {}, r.get("lua_mb")
    return {"tick": r.get("tick"), "units": u.get("all"), "dead": u.get("dead"), "pop": r.get("pop"),
            "lua_mb": max(lua) if isinstance(lua, list) and lua and all(_good(v) is not None for v in lua) else None}


class Guard:
    """The keeper's own: the measure (`look`, from its chores) and whose turn it is when memory is short (`due`)."""

    def __init__(self, log, rv, fs=None, clock=time.time, free=pc_gb, size=process_gb, pids=None, folder: Path | None = None, logs: Path | None = None):
        import night_guard
        from dfhack import PROJECT_ROOT
        self.log, self.rv, self.fs, self.clock, self.free, self.size = log, rv, fs, clock, free, size
        self.pids, self.folder, self.logs = pids or self._pids, Path(folder or PROJECT_ROOT), Path(logs or night_guard.logs())
        self.at = self.row_at = self.pids_at = self.retry_at = float("-inf")
        self.pid = self.born = self.word = self.calm_since = self.short_since = self.bad_since = None
        self.gb, self.said = None, set()
        self.loads = book(self.folder).get("loads") or []

    @staticmethod
    def _pids() -> list[int] | None:
        import revive
        exe = revive.game_exe()
        return revive._exe_pids(exe, subprocess.run) if exe else None

    def _game(self, now: float) -> int | None:
        import night_guard
        if self.pid and night_guard.same(self.pid, self.born):
            return self.pid
        self.pid = None
        if now - self.pids_at >= PIDS_AGAIN_S or now < self.pids_at:
            self.pids_at = now
            got = self.pids()
            if got and len(got) == 1:
                self.pid, self.born = got[0], night_guard.born(got[0])
        return self.pid

    def look(self, now: float | None = None) -> None:
        now = self.clock() if now is None else now
        if 0 <= now - self.at < LOOK_S or not check_on():
            return
        self.at = now
        since = getattr(self.rv, "world_since", None)
        pc = self.free()
        self._short(min(pc) if pc else None, now)
        pid = self._game(now) if since is not None else None
        got = self.size(pid) if pid else None
        if not got:
            self.gb = None
            return
        import night_guard
        ai = sum((self.size(p) or (0.0, 0.0))[0] for p in (os.getpid(), night_guard.marked("overseer-child.json", self.logs)) if p)
        hours = max(0.0, (now - since) / 3600)
        self.gb = got[0] + ai
        self.loads = note_load(self.loads, self.born, hours, self.gb)
        import fresh_start
        calm, why, _threat = fresh_start.read_calm(now)
        busy = getattr(self.fs, "busy", None) or fresh_start.reviver_busy(self.rv)[0]
        self.calm_since = (self.calm_since or now) if calm and not busy else None
        self.word = {"folder": str(self.folder), "at": now, "pid": self.pid, "born": self.born, "gb": round(self.gb, 3), "rank": rank(self.folder), "loads": self.loads,
                     "may_close": bool(close_on() and self.fs is not None and self.fs.on() and now >= self.retry_at),
                     "calm": self.calm_since is not None and now - self.calm_since >= CALM_S, "why": [str(busy)] if busy else why[:3]}
        _write(_file(self.folder), self.word)
        if not 0 <= now - self.row_at < ROW_S:
            self.row_at = now
            self._row(now, hours, got, ai, pc)

    def _row(self, now, hours, got, ai, pc) -> None:
        f = self.logs / "memory.jsonl"
        if f.exists() and f.stat().st_size > ROWS_MAX:
            f.replace(f.with_name("memory.old.jsonl"))
        row = {"time": datetime.fromtimestamp(now).isoformat(timespec="seconds"), "load": self.born, "hours": round(hours, 2), "game_gb": round(got[0], 3),
               "in_ram_gb": round(got[1], 3), "ai_gb": round(ai, 3), "free_gb": round(pc[0], 2) if pc else None, "commit_gb": round(pc[1], 2) if pc else None,
               **_grown_with(self.logs)}
        with f.open("a", encoding="utf-8") as h:
            h.write(json.dumps(row) + "\n")

    def _short(self, free: float | None, now: float) -> None:
        """Two marks and a hold: when it began to be short (None: it isn't)."""
        low = _own("memory_low_gb", LOW_GB)
        self.left, self.low = free, low
        if free is None or free >= low + CLEAR_MORE_GB:
            self.short_since = self.bad_since = None
            self.said.clear()
            return
        if free < low and self.short_since is None:
            self.short_since = now
        self.bad_since = (self.bad_since or now) if free < BAD_GB else None

    def _now_short(self, now: float) -> bool:
        return (self.left is not None and self.left < self.low and self.short_since is not None
                and (now - self.short_since >= HOLD_S or self.bad_since is not None and now - self.bad_since >= BAD_HOLD_S))

    def _say(self, key: str, text: str) -> None:
        if key not in self.said:
            self.said.add(key)
            import night_guard
            night_guard.alert(text, self.log, self.logs)

    def due(self, now: float | None = None) -> dict | None:
        """This fort is to be saved and closed now ({"hours", "how", "memory"}), or None."""
        now = self.clock() if now is None else now
        if self.gb is None or self.word is None or now - self.word["at"] >= ALIVE_S or not self._now_short(now):
            return None
        from util import same_path
        here = str(self.folder)
        import night_guard
        # (a word is up to four minutes old: a fort counts only while its very game still runs, or the last one would close itself)
        forts = [b for b in books() if _good(b.get("at")) is not None and 0 <= now - b["at"] < ALIVE_S and isinstance(b.get("rank"), int)
                 and night_guard.same(b.get("pid"), b.get("born"))]
        forts.sort(key=lambda b: (-b["rank"], b["folder"]))
        if not any(same_path(b["folder"], here) for b in forts):
            return None
        mine_last = same_path(forts[0]["folder"], here)                # the least important says what is to be said
        name = lambda b: Path(b["folder"]).name  # noqa: E731
        free = f"{SHORT}: {self.left:.1f} GB free with {len(forts)} fort(s) running"
        if len(forts) < 2:
            self._say("alone", f"{free}. Only this one runs, so it plays on: close other programs.")
            return None
        if closing(now):
            return None                                                # one closes or has just closed: its memory comes back first
        may = [b for b in forts if b.get("may_close") is True]
        if not may:
            if mine_last:
                self._say("off", f"{free}. Needs you: the least important is {name(forts[0])}: save and close it, or close other programs "
                                 "(memory_close_on is on trial and off: no fort is closed by itself).")
            return None
        ready = [b for b in may if b.get("calm") is True]
        if not ready:
            if mine_last:
                self._say("none", f"{free}, and none can be closed now ("
                          + "; ".join(f"{name(b)}: {', '.join(map(str, b.get('why') or [])) or 'calm for too short a time'}" for b in may) + "): it is looked at again every minute.")
            return None
        if not same_path(ready[0]["folder"], here):
            return None
        if may[0] is not ready[0] and now - (self.calm_since or now) < CALM_S + BEFORE_S:
            return None                                                # (a less important one may have calmed down with this one)
        import fresh_start
        if fresh_start.read_calm(now)[0] is not True or self.fs._held() or getattr(self.fs, "busy", None):
            return None                                                # (looked at again: the word is up to a minute old)
        if self.bad_since is None and fresh_start.others_busy(self.fs.me, now):
            return None                                                # another game is being closed and opened: that gives memory back too
        if not claim(here, now):
            return None
        self.fs.busy, self.fs.busy_since = "saving to be closed (memory)", now
        fresh_start.publish(self.fs.me, self.fs.busy, now, now)
        self.log(f"Memory: {free}, for {(now - self.short_since) / 60:.0f} min: this fort is the least important that is calm "
                 f"(it holds {self.gb:.1f} GB): it is saved and closed.")
        return {"hours": max(0.0, (now - (getattr(self.rv, "world_since", None) or now)) / 3600), "how": HOW, "memory": True}

    def done(self, closed: bool, now: float | None = None) -> str:
        """After the try: the words for the log and the status."""
        now = self.clock() if now is None else now
        f = books_dir() / "closing.json"
        if not closed:
            self.retry_at = now + RETRY_S
            if _claimed_by(self.folder):
                f.unlink(missing_ok=True)
            return f"Memory: the fort could not be saved and closed: it plays on; not tried again for {RETRY_S // 60} min."
        _write(f, {"folder": str(self.folder), "at": now, "closed": True})
        _write(_file(self.folder), {**(self.word or {}), "at": 0, "pid": None, "born": None})
        import night_guard
        words = (f"memory ran short ({self.left:.1f} GB free): this fort ({self.folder.name}), the least important that was calm, was saved and closed. "
                 "It stays closed; R in the keepers' window (or its own starter) opens it again when there is room")
        night_guard.alert(words + ".", self.log, self.logs)
        return words


def closing(now: float) -> bool:
    """A fort is being closed for memory, or was a moment ago."""
    from util import load_json
    d = load_json(books_dir() / "closing.json", {})
    at = _good(d.get("at"))
    return at is not None and 0 <= now - at < (CLOSED_HOLD_S if d.get("closed") else CLOSING_MAX_S)


def _claimed_by(folder) -> bool:
    from util import load_json, same_path
    return same_path(load_json(books_dir() / "closing.json", {}).get("folder"), str(folder))


def _lock(h) -> None:
    """The system's own lock on this open file, or OSError: another has it. It ends with the process, whatever happens to it."""
    if os.name == "nt":
        import msvcrt
        h.seek(0)
        msvcrt.locking(h.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.flock(h, fcntl.LOCK_EX | fcntl.LOCK_NB)


def claim(folder: str, now: float) -> bool:
    """The one close at a time on this PC. Looked at and written under one lock: two keepers at once took an old claim away and,
    the second, the first one's new one with it."""
    f = books_dir() / "closing.json"
    try:
        with (books_dir() / "closing.lock").open("a+b") as h:
            _lock(h)
            if closing(now):
                return False
            _write(f, {"folder": folder, "at": now})
            return True
    except OSError:
        return False


# --- what it shows ----------------------------------------------------------------------------------------------------------

def rows(logs: Path) -> list[dict]:
    out = []
    for n in ("memory.old.jsonl", "memory.jsonl"):
        try:
            for s in (Path(logs) / n).read_text(encoding="utf-8", errors="replace").splitlines():
                try:
                    r = json.loads(s)
                except ValueError:
                    continue
                if isinstance(r, dict) and _good(r.get("game_gb")) is not None and _good(r.get("hours")) is not None:
                    out.append(r)
        except OSError:
            pass
    return out


def growth(got: list[dict]) -> list[str]:
    """A line a load: what it took at first, at last, an hour's growth, and what else changed meanwhile."""
    loads: dict = {}
    for r in got:
        loads.setdefault(r.get("load"), []).append(r)
    out = []
    for mine in loads.values():
        a = next((r for r in mine if r["hours"] >= SETTLED_H), mine[0])
        b, span = mine[-1], mine[-1]["hours"] - a["hours"]
        text = f"{mine[0].get('time')}: {b['hours']:.1f} h, the game {a['game_gb']:.2f} -> {b['game_gb']:.2f} GB (most {max(r['game_gb'] for r in mine):.2f}"
        text += f", {(b['game_gb'] - a['game_gb']) / span:+.2f} an hour)" if span >= 0.5 else "; too short to tell its growth)"
        for key, word in (("ai_gb", "the AI, GB"), ("lua_mb", "DFHack's Lua, MB"), ("units", "units"), ("dead", "the dead among them"), ("free_gb", "free on the PC, GB")):
            if _good(a.get(key)) is not None and _good(b.get(key)) is not None:
                text += f"; {word} {a[key]:g} -> {b[key]:g}"
        out.append(text)
    return out


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(prog="fort_memory.py")
    ap.add_argument("what", nargs="?", choices=("show", "fits"), default="show")
    ap.add_argument("--docs", type=Path)
    ap.add_argument("--want", default="")
    ap.add_argument("--with", dest="started", default="")
    a = ap.parse_args(argv)
    if a.what == "fits":
        pick = lambda s: re.findall(r"[A-F]", s.upper())  # noqa: E731
        ok, said = fits(a.docs or Path(__file__).resolve().parents[2], pick(a.want), pick(a.started))
        print("FITS " + " ".join(ok))
        for s in said:
            print(f"{HELD} {s}")
        return 0
    import night_guard
    from dfhack import PROJECT_ROOT
    gb, sure = need(book(PROJECT_ROOT))
    print(f"This fort is given {gb:.1f} GB at a start ({'measured' if sure else 'a careful guess: no load of an hour was measured yet'}).")
    for s in growth(rows(night_guard.logs())) or ["No rows yet (logs/memory.jsonl): the keeper writes one every 10 minutes."]:
        print("  " + s)
    return 0


if __name__ == "__main__":
    sys.exit(main())
