"""Keep the overseer running for a long unattended run.

    python brain\\keeper.py            (autopilot, unattended, no AI strategist)
    python brain\\keeper.py --ai       (also lets the strategist review: spends tokens)
    python brain\\keeper.py --preset "War-hold"   (the fort given that preset once, at the start)

It starts `overseer.py --autopilot --unattended`, shows and logs everything it
prints (logs/unattended.log), and restarts it when it stops on an error or
stops answering (its heartbeat file goes stale for 10 minutes), waiting a
little longer after each restart in a row (30 s up to 10 minutes). Ctrl-C
stops both. The overseer still obeys the in-game halt (Ctrl-Shift-H) and the
STOP file; so does this, in that it never restarts anything they stopped:
they don't stop the overseer, they only stop its actions.

With --revive it also gives the game a fresh start every few hours
(config.json "fresh_start_hours", default 3; 0 = off; brain/fresh_start.py):
at a calm moment the game is saved, closed and opened again on that save,
and the keeper itself starts again as a new process.

No tokens are spent unless --ai is given.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import queue
import threading
import time
from datetime import datetime
from pathlib import Path

import long_run
import night_guard
from util import folder_lock

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LOG_DIR = Path(os.environ.get("DFAI_LOG_DIR") or ROOT / "logs")   # (13c) tests: a temp folder
LOG = LOG_DIR / "unattended.log"
STATUS = LOG_DIR / "unattended-status.txt"
HEARTBEAT = LOG_DIR / "heartbeat"
STOP_FILE = LOG_DIR / "keeper-stop"   # (0.105.77) the keepers' window asks a keeper without a console to stop
STALE_S = 600                 # no heartbeat for this long: the overseer is stuck
BACKOFF = [30, 60, 120, 300, 600]
GOOD_RUN_S = 1800             # running this long resets the back-off
QUICK_S = 2                   # (0.111) the first restart after an overseer that had worked: nearly at once ...
QUICK_RUN_S = 120             # ... when it had run this long (one that dies as it starts waits BACKOFF as before)
CONSOLE_MAX = 5_000_000       # (0.111) logs/keeper-console.txt past this: its end kept as .old, the file begun again
CONSOLE_TAIL = 500_000
CONFIG = {"keeper_quick_on": True}   # (0.111) QUICK_S and the overseer's end seen at once; off: 30 s, looked at every 5 s
SHORT_RUNS_LOUD = 5           # (0.105.48, K8) this many short runs in a row: said loudly
LOG_OLD_KEPT = 16               # old copies kept. (0.118: 5 held 34 h of the 0.9 MB an hour measured on 24 Dec; a run of 72 h must be readable whole)
LOG_MAX = 5_000_000           # the log is rotated past this


def switched(name: str) -> bool:
    """(0.111) A switch of this file's: config.json's own word or its "switches_off", else CONFIG."""
    try:
        from dfhack import read_config
        from switches_off import asked
        if asked(name):
            return False
        v = read_config().get(name)
        return v if isinstance(v, bool) else CONFIG[name]
    except Exception:  # noqa: BLE001
        return CONFIG[name]


def restart_wait(streak: int, lived_s: float) -> float:
    """(0.111) How long the overseer's next start waits. The first in a row, after one that had worked for
    QUICK_RUN_S: QUICK_S (25 Dec: killed, seen after 5 s, then 30 s of nobody at the fort). Else the back-off."""
    if streak == 0 and lived_s >= QUICK_RUN_S and switched("keeper_quick_on"):
        return QUICK_S
    return BACKOFF[min(streak, len(BACKOFF) - 1)]


def cap_console() -> None:
    """(0.111) logs/keeper-console.txt (every keeper's errors, each restart appends) grew without end: past
    CONSOLE_MAX its last part goes to keeper-console.old.txt and the file is emptied in place (it is
    held open by the program that started this keeper, so it can't be renamed on Windows). Never raises."""
    f = LOG_DIR / "keeper-console.txt"
    try:
        if f.stat().st_size <= CONSOLE_MAX:
            return
        with f.open("r+b") as h:
            h.seek(-CONSOLE_TAIL, os.SEEK_END)
            tail = h.read()
            f.with_name("keeper-console.old.txt").write_bytes(tail)
            h.truncate(0)
    except OSError:
        pass


def stamp() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


LOCK = threading.Lock()


class Console:
    """(0.118f) The window's lines, written by a thread of their own. A window nobody empties (a full pipe, a line marked with the
    mouse) blocked the print, with it the log's lock and so the whole keeper: its watch on the overseer too. A line is waited for
    WAIT_S; after that the window is taken as stuck: lines go to it as it takes them, and those it has no room for are left out
    (the log file has them all)."""
    WAIT_S = 2.0

    def __init__(self, room: int = 1000):
        self.lines, self.thread, self.stuck = queue.Queue(room), None, False
        self.starting = threading.Lock()        # (0.118p: two threads' first lines started two writers)

    def _write(self) -> None:
        while True:
            out, text, done = self.lines.get()
            try:
                print(text, file=out, flush=True)
            except Exception:  # noqa: BLE001
                pass
            done.set()
            if self.lines.empty():
                self.stuck = False

    def say(self, text: str) -> None:
        try:
            with self.starting:
                if self.thread is None or not self.thread.is_alive():
                    self.thread = threading.Thread(target=self._write, daemon=True)
                    self.thread.start()
            done = threading.Event()
            self.lines.put_nowait((sys.stdout, text, done))
            if not self.stuck and not done.wait(self.WAIT_S):
                self.stuck = True
        except (queue.Full, RuntimeError):
            pass


CONSOLE = Console()


def log(line: str) -> None:
    """To the log file first, then the console; never raises (a failing
    console or a log someone has open must not stop the run)."""
    text = f"[{stamp()}] {line}"
    with LOCK:
        try:
            LOG_DIR.mkdir(parents=True, exist_ok=True)   # (0.105.0) a first run: no logs folder yet
            tmp = LOG.with_suffix(".rotating.log")      # (0.118p) one left over from a try that failed: at every line, not at the next 5 MB
            if tmp.exists() or LOG.exists() and LOG.stat().st_size > LOG_MAX:
                try:
                    # (0.100.1) old copies (unattended.old.log, .old2 ... .old<LOG_OLD_KEPT>):
                    # a whole night stays for the morning's review
                    # (0.105.77, verifier) the live log renamed first: a viewer
                    # holding it (the keepers' window's live log) then shifts
                    # nothing, so the old copies aren't run together line by line
                    # (0.118f) ... and one of the OLD copies held open left 5 MB in a file no report reads: util.rotate
                    from util import rotate
                    names = [LOG.with_suffix(".old.log")] + [LOG.with_suffix(f".old{i}.log") for i in range(2, LOG_OLD_KEPT + 1)]
                    if not tmp.exists():
                        LOG.replace(tmp)
                    rotate(tmp, names)            # (else at the next line)
                except OSError:
                    pass                      # (open in a viewer: rotate later, keep appending)
            with LOG.open("a", encoding="utf-8") as f:
                f.write(text + "\n")
        except OSError:
            pass
    CONSOLE.say(text)


def write_status(started: str, restarts: int, note: str) -> None:
    try:
        from dfhack import write_atomic         # (0.106) whole or not at all
        write_atomic(STATUS, f"keeper started {started}\nrestarts: {restarts}\nlast: {stamp()} {note}\n")
    except OSError:
        pass


def command(ai: bool, preset: str | None = None) -> list[str]:
    cmd = [sys.executable, "-u", str(HERE / "overseer.py"), "--autopilot", "--unattended"]
    # (0.105.4) --preset: the overseer applies it once, before the fort's first
    # cycle, and records it (logs/keeper-preset.json): a restart or a revive
    # passes it again, but it isn't applied again over the player's changes
    return cmd + (["--ai"] if ai else []) + (["--preset", preset] if preset else [])


PUMP_ERRORS_MAX = 20          # (0.105.48, K17) reads failing this many times in a row: the reader gives up


def pump(proc: subprocess.Popen, sleep=time.sleep) -> None:
    """Copy the overseer's output to the console and the log.

    (0.105.48, K17) A read that fails is tried again (a stopped reader would
    block the overseer), but not for ever: a reader that keeps raising spun
    a core at full speed. After PUMP_ERRORS_MAX failures in a row it says so
    and stops; the heartbeat watch still restarts a blocked overseer."""
    errors = 0
    while True:
        try:
            raw = proc.stdout.readline() if hasattr(proc.stdout, "readline") else next(proc.stdout, "")
        except Exception as e:  # noqa: BLE001  (keep reading: a stopped reader would block the overseer)
            errors += 1
            if errors >= PUMP_ERRORS_MAX:
                log(f"Keeper: the overseer's output can't be read ({type(e).__name__}: {str(e)[:120]}), "
                    f"{errors} times in a row: no longer copied to this log.")
                return
            sleep(0.05 * errors)
            continue
        errors = 0
        if not raw:
            return
        line = raw.rstrip("\r\n")
        if line:
            log("  " + line)


# chores while the overseer runs: bringing the game back (--revive), the
# hourly summary of what the AI did (brain/run_summary.py) and the run check
# after each copy of the save (brain/health_check.py)
EXTRAS: dict = {"reviver": None, "run_start": None, "last_summary": None,
                "check_copy": None, "last_check": None, "check_thread": None, "copy_seen_at": 0.0}
SUMMARY_EVERY_S = 3600
CHECK_EVERY_S = 24 * 3600     # (0.104.0) the run check at least this often, copy or not
CHECK_FIRST_S = 3600          # ... the first one an hour into a run (a whole day without a check is long)
COPY_LOOK_S = 60              # backups/last.json looked at this often


def _backup_copy() -> str:
    """The newest copy of the save the overseer made (backups/last.json), or ""."""
    try:
        import backup
        return str(backup._last().get("copy") or "")
    except Exception:  # noqa: BLE001
        return ""


def _run_check(why: str) -> None:
    """The run check (self-test, log review, speed, housekeeping), its short
    form in this log. Runs in its own thread: the self-test takes a minute."""
    try:
        import health_check
        log(f"Check: {why}: the self-test and a look over the last day's logs...")
        flags, _page = health_check.check(24.0, selftest=True)
        for line in health_check.summary(flags):
            log(line)
    except Exception as e:  # noqa: BLE001  (a check never stops the run)
        log(f"Check: couldn't run ({e})")


def check_due(now: float) -> str | None:
    """Why a run check is due now, or None: a new copy of the save, or a
    day since the last check (the first an hour into the run)."""
    if not 0 <= now - EXTRAS.get("copy_seen_at", 0.0) < COPY_LOOK_S:        # (0.111: also after a clock set back)
        EXTRAS["copy_seen_at"] = now
        copy = _backup_copy()
        if EXTRAS.get("check_copy") is None:
            EXTRAS["check_copy"] = copy                 # the copy before this keeper started: not new
        elif copy and copy != EXTRAS["check_copy"]:
            EXTRAS["check_copy"] = copy
            return "after the day's copy of the save"
    last = EXTRAS.get("last_check")
    if last is None or last > now + CHECK_EVERY_S:
        EXTRAS["last_check"] = now - CHECK_EVERY_S + CHECK_FIRST_S
    elif now - last >= CHECK_EVERY_S:
        return "a day since the last check"
    return None


def maybe_check(now: float | None = None, start=None) -> bool:
    """Starts the run check when due and none is running. True if started."""
    now = time.time() if now is None else now
    t = EXTRAS.get("check_thread")
    if t is not None and t.is_alive():
        return False
    why = check_due(now)
    if not why:
        return False
    EXTRAS["last_check"] = now
    if start is None:
        th = threading.Thread(target=_run_check, args=(why,), daemon=True)
        th.start()
        EXTRAS["check_thread"] = th
    else:
        start(why)
    return True


def summary_lines(since=None) -> list[str]:
    try:
        import run_summary
        return run_summary.summarize(since or EXTRAS["run_start"] or datetime.now())
    except Exception as e:  # noqa: BLE001  (a summary never stops the run)
        return [f"(no summary: {e})"]


def pin_fort() -> None:
    """(0.105.0) The fort this run is pinned to (brain/pin.py), taken once the
    overseer has named it (or, with the game at the title, the last one played)."""
    if EXTRAS.get("pinned") or not EXTRAS.get("start_ts"):
        return
    try:
        import pin
        rv = EXTRAS.get("reviver")
        at_title = bool(rv is not None and getattr(rv, "title_since", None))
        EXTRAS["pinned"] = pin.take(EXTRAS["start_ts"], at_title=at_title, log=log)
    except Exception as e:  # noqa: BLE001  (a pin never stops the run)
        # (0.105.33) left None, so the next chore tries again (an error dict
        # was truthy: the run went unpinned for good); said once
        if not EXTRAS.get("pin_error_said"):
            log(f"Keeper: couldn't pin the fort ({e}); trying again")
            EXTRAS["pin_error_said"] = True
        EXTRAS["pinned"] = None


class FreshStartDue(Exception):
    """(0.105.100) A planned restart is due now (brain/fresh_start.py): the
    overseer is stopped and the keeper saves, closes and reopens the game."""

    def __init__(self, info: dict):
        super().__init__(info.get("how"))
        self.info = info


def chore_failed(key: str, words: str, e: Exception) -> None:
    """(0.118f) A look of the keeper's that raised: said, and told as an alert each hour it goes on. Some said nothing at all, the
    others once in three days."""
    now, d = time.monotonic(), EXTRAS.setdefault("chores_failed", {})
    first, said, last = d.get(key) or (now, None, now)
    if now - last > 600:                          # (it worked meanwhile)
        first, said = now, None
    if said is None or now - said >= 3600:
        text = f"{words} failed ({type(e).__name__}: {str(e)[:120]})"
        if said is None:
            log(f"Keeper: {text}.")
        else:
            night_guard.alert(f"{text}, for {(now - first) / 3600:.0f} h now: the fort plays without it.", log)
        said = now
    d[key] = (first, said, now)


def fresh_due() -> dict | None:
    """(0.105.100) A fresh start to do now, or None (off, not due, not calm, another game's turn)."""
    fs = EXTRAS.get("fresh")
    if fs is None:
        return None
    try:
        return fs.check()
    except Exception as e:  # noqa: BLE001  (never stops the run)
        chore_failed("fresh", "Fresh start: the check", e)
        return None


def memory_due() -> dict | None:
    """(0.115) Memory is short on this PC and this fort's turn has come to be saved and closed (brain/fort_memory.py), or None."""
    g = EXTRAS.get("memory")
    if g is None:
        return None
    try:
        return g.due()
    except Exception as e:  # noqa: BLE001  (never stops the run)
        chore_failed("memory_due", "Memory: the check", e)
        return None


def planned_done(rv, now: float | None = None) -> None:
    """(0.105.100) The reopening after a planned close: done once the fort is up
    (said, logs/fresh-start.json marked done); past fresh_start.PLANNED_MAX_S
    without it, the reviver's lines count as any revive's again."""
    if not getattr(rv, "planned", False):
        return
    import fresh_start
    now = time.time() if now is None else now
    since = rv.planned_since if isinstance(rv.planned_since, (int, float)) else now
    if rv.world_since is not None:
        rv.planned = False
        mark = fresh_start.read_mark(now) or {}
        log(f"Fresh start: done: the fort is loaded again, {int(now - since)} s after the planned close"
            + (f" (the save '{mark.get('folder')}')." if mark.get("folder") else "."))
        if mark:
            fresh_start.mark_done(mark, now)
    elif now - since > fresh_start.PLANNED_MAX_S:
        rv.planned = False
        log(f"Fresh start: the game isn't back {int(now - since) // 60} min after the planned close: from now on "
            "its revive lines count as any revive's.")


def respawn(argv: list[str]):
    """(0.105.100) This keeper started again as a new process with the same
    arguments, in the same console (its Python's memory let go); errors to
    logs/keeper-console.txt as start-keepers.ps1's own start. The new process
    (0.105.100, verifier: handover() then waits for it to take the lock), or
    None when it couldn't be started."""
    cmd = [sys.executable, str(HERE / "keeper.py"), *argv]
    err = None
    cap_console()
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        err = open(LOG_DIR / "keeper-console.txt", "a", encoding="utf-8")
    except OSError:
        err = None
    try:
        return subprocess.Popen(cmd, cwd=str(ROOT), stdin=subprocess.DEVNULL, stderr=err or subprocess.DEVNULL,
                                close_fds=True)
    except OSError as e:
        log(f"Fresh start: the keeper couldn't start itself again ({e}); this one runs on.")
        return None
    finally:
        if err is not None:
            err.close()


HANDOVER_S = 120             # (0.105.100, verifier) the new keeper takes the folder's lock within this


def release_lock(f) -> None:
    """(0.105.100, verifier) The folder's lock let go at once: unlocked, then
    closed (Windows may unlock a closed file's region only some time later,
    and the new keeper, finding it still locked, said "Another keeper is
    already running" and ended, the game left closed)."""
    if f is None:
        return
    try:
        if os.name == "nt":
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
    except OSError:
        pass
    try:
        f.close()
    except OSError:
        pass


def handover(proc, clock=time.monotonic, sleep=time.sleep, wait_s: float = HANDOVER_S):
    """(0.105.100, verifier) The new keeper seen taking this folder's lock:
    "taken"; it ended first: its exit code (1: it found the lock held; 2: it
    failed at start, e.g. at import); still starting after `wait_s`: "slow"
    (it is running: left to it). The lock is only tried, never kept: a new
    keeper finding it held that instant tries again (main, after a fresh start)."""
    start = clock()
    while clock() - start < wait_s:
        code = proc.poll()
        if code is not None:
            return code
        probe = single_instance()
        if probe is None:
            return "taken"
        release_lock(probe)
        sleep(1)
    return "slow"


NOT_OURS = "\0another folder's"      # (0.110) a stop file copied along with a logs folder
LAST_STOP_NOTE = ""     # (F5a) who asked and why, from the last stop file taken


def stop_note() -> str:
    """(F5a) Who asked and why, from logs/keeper-stop before it is taken: the
    keepers' window writes JSON {"by", "why", "at"}; an empty file, the old
    plain "stop" or anything unreadable gives "" (fail soft: the stop still
    happens). Said as " (by ..., why: ..., at ...)" after the log line."""
    try:
        import json
        text = STOP_FILE.read_text(encoding="utf-8-sig", errors="replace").strip()
        data = json.loads(text) if text.startswith("{") else None
    except (OSError, ValueError):
        return ""
    if not isinstance(data, dict):
        return ""
    if night_guard.not_ours(data, LOG_DIR):
        return NOT_OURS
    parts = []
    for key, label in (("by", "by "), ("why", "why: "), ("at", "at ")):
        val = data.get(key)
        if val not in (None, ""):
            parts.append(label + " ".join(str(val).split())[:200])
    return f" ({', '.join(parts)})" if parts else ""


def stop_waiting() -> bool:
    """(0.105.100, verifier) logs/keeper-stop is there (the keepers' window's S),
    taken: True. For the fresh start's own steps, where a StopAsked can't go."""
    global LAST_STOP_NOTE
    try:
        if STOP_FILE.exists():
            LAST_STOP_NOTE = stop_note()
            STOP_FILE.unlink(missing_ok=True)
            return LAST_STOP_NOTE != NOT_OURS
    except OSError:
        pass
    return False


CLOSED_STOP_WORDS = ("the game is closed (saved for a fresh start); R in the keepers' window starts this keeper, "
                     "which opens the game and loads that save")


# (F5a) the keeper's planned close: the game's dead-man pause held this long (s)
DEADMAN_HOLD_LUA = "pcall(function() reqscript('ai-status').deadman_hold({s}) end)"

# (0.105.100) tests replace these
FRESH_HOOKS: dict = {"wait_saved": None, "close": None, "respawn": None}


def restart_copy(folder: str) -> str | None:
    """(0.109.1) The save just written copied to backups/ (brain/restart_backup.py). Never raises."""
    try:
        import fresh_start
        import restart_backup
        name, _stamp, path = fresh_start.newest_save()
        return restart_backup.take(path) if name == folder else None
    except Exception as e:  # noqa: BLE001
        return f"no copy of the save at this restart ({type(e).__name__}: {str(e)[:120]})"


def disk_full() -> str | None:
    """(0.111) Too little room for a save on the disk of the logs or the game: the words, or None. Never raises."""
    try:
        if not night_guard.on("night_guard_on"):
            return None
        for p in night_guard.Space(log)._places():
            gb = night_guard.free_gb(p)
            if gb is not None and gb < night_guard.BAD_GB:
                return f"only {gb:.1f} GB free on the disk of {p}: a save now could be torn"
    except Exception:  # noqa: BLE001
        pass
    return None


def fresh_over(fs) -> None:
    """This keeper's PC-wide word taken back: it ends, and opens no game any more."""
    import fresh_start
    if fs is not None:
        fs.busy = fs.busy_since = None
        fresh_start.publish(fs.me, None, None, time.time())


def do_fresh_start(info: dict) -> bool:
    """(0.105.100) Save the game, wait for the save, close the game (by its pid).
    True when the game is closed (the keeper then starts again); False when
    it was put off (the game runs on, the overseer starts again)."""
    import fresh_start
    fs, rv = EXTRAS["fresh"], EXTRAS["reviver"]
    if info.get("still_runs"):
        # (0.118p) it or its dfhack-run could go on with a command in the middle of the save
        fs.put_off(time.time(), "the overseer could not be seen to end")
        return False
    room = disk_full()
    if room:
        # (0.111) a save written on a full disk is a torn one, and the game would be closed on it
        fs.put_off(time.time(), room)
        return False
    log(f"Fresh start: {info['hours']:.1f} h since the game loaded, {info['how']}: saving"
        + (" and closing; it stays closed." if info.get("memory") else ", closing and reopening."))
    # (F5a) the game's dead-man pause (lua/ai-status.lua) held while the save is
    # written and the game closed: the overseer is stopped meanwhile. Best effort
    try:
        rv._dfhack().run("lua", DEADMAN_HOLD_LUA.format(s=fresh_start.SAVE_WAIT_S + 300))
    except Exception:  # noqa: BLE001  (an old bridge, the game busy: the quicksave tells)
        pass
    asked = time.time()
    try:
        out = rv._dfhack().run("quicksave")
    except Exception as e:  # noqa: BLE001  (DFHackError, the game gone)
        fs.put_off(time.time(), f"the save couldn't be asked for: {str(e)[:120]}")
        return False
    log(f"Fresh start: the save asked for ({(out or '').strip()[:100] or 'quicksave'}); waiting until it is "
        "written...")
    wait = FRESH_HOOKS.get("wait_saved")
    downs = {"n": 0, "at": time.time()}
    if wait is None:
        def beat():
            # the PC-wide word kept fresh (the others see this game busy) and
            # the keepers' window's stop still heard while the save is written
            fs.publish_state()
            night_guard.beat()
            stop_asked()
            # (0.105.100, verifier) the game gone meanwhile (a crash mid-save):
            # given up at once, not 15 min with no reviver (it opens it again)
            if time.time() - downs["at"] >= 30:
                downs["at"] = time.time()
                try:
                    downs["n"] = downs["n"] + 1 if rv.probe() == "down" else 0
                except Exception:  # noqa: BLE001
                    pass
                if downs["n"] >= 2:
                    return False
            return True
        try:
            folder = fresh_start.wait_saved(asked, beat=beat, over=lambda: fresh_start.save_over(rv))   # (0.118: never closed in the middle)
        except KeyboardInterrupt:
            fresh_over(fs)                          # (verifier) the others not held by a stopped keeper
            if info.get("memory") and EXTRAS.get("memory") is not None:
                EXTRAS["memory"].done(False)        # (0.117) its claim given back: no other fort could close for half an hour
            raise
    else:
        folder = wait(asked)
    if not folder:
        fs.put_off(time.time(), "the game went down while it saved" if downs["n"] >= 2
                   else f"no save was written within {fresh_start.SAVE_WAIT_S // 60} min")
        return False
    log(f"Fresh start: the save '{folder}' is written (the newest, the one the reviver loads); closing the game.")
    fs.busy = "closing for a fresh start"
    fs.publish_state()
    close = FRESH_HOOKS.get("close") or fresh_start.close_game
    if not close(rv, log):
        fs.put_off(time.time(), "the game couldn't be closed")
        return False
    copy = (FRESH_HOOKS.get("backup") or restart_copy)(folder)     # (0.109.1) the game closed: a whole save
    if copy:
        log(f"Fresh start: {copy}.")
    now = time.time()
    rv.world_since = None       # (0.105.100, verifier) closed: no old load counts (planned_done, the next period)
    run_start = EXTRAS.get("run_start")
    fresh_start.write_mark({
        "phase": "closed", "closed_at": now, "folder": folder, "hours": round(info["hours"], 2),
        "run_start": run_start.isoformat() if isinstance(run_start, datetime) else None,
        "last_check": EXTRAS.get("last_check"), "check_copy": EXTRAS.get("check_copy"),
        "last_summary": EXTRAS.get("last_summary"),
        "fps_usual": fs.pace.base() or fs.pace.before})     # (0.109.1) this game's own usual FPS
    fs.busy, fs.busy_since = "reopening after a fresh start", now
    fs.publish_state()
    return True


def after_fresh(mark: dict | None) -> None:
    """(0.105.100) Started by a fresh start: the run's start, its checks and
    summaries carried over (the run check stays daily, not every 3 h)."""
    if not mark:
        return
    try:
        if mark.get("run_start"):
            EXTRAS["run_start"] = datetime.fromisoformat(mark["run_start"])
    except (TypeError, ValueError):
        pass
    for k in ("last_check", "last_summary"):
        if isinstance(mark.get(k), (int, float)):
            EXTRAS[k] = float(mark[k])
    if isinstance(mark.get("check_copy"), str):
        EXTRAS["check_copy"] = mark["check_copy"]


class StopAsked(KeyboardInterrupt):
    """(0.105.77) logs/keeper-stop found: stopped as Ctrl-C stops it."""


def stop_asked() -> None:
    """(0.105.77) The one-window keepers launcher (start-keepers.ps1) runs the
    keepers with no console of their own, so Ctrl-C can't reach them: it
    writes logs/keeper-stop instead. Found (every 5 s, with the chores): the
    file removed and the keeper stopped as by Ctrl-C (the overseer ended, the
    fort left open, the summary and the status written)."""
    try:
        if not STOP_FILE.exists():
            return
        note = stop_note()
        STOP_FILE.unlink(missing_ok=True)
    except OSError:
        return
    if note == NOT_OURS:
        log("Keeper: logs/keeper-stop was written for another folder's keeper: taken away, not obeyed.")
        return
    log(f"Keeper: asked to stop (logs/keeper-stop, from the keepers' window){note}.")
    raise StopAsked()


def chores() -> None:
    stop_asked()
    night_guard.chore(log)
    long_run.keep_awake()
    pin_fort()
    rv = EXTRAS.get("reviver")
    if rv is not None:
        try:
            rv.tick()
        except Exception as e:  # noqa: BLE001
            log(f"Revive: check failed ({e})")
        try:
            planned_done(rv)
        except Exception as e:  # noqa: BLE001
            chore_failed("planned", "the word of a fresh start's end", e)
    if EXTRAS.get("still") is not None:
        try:
            EXTRAS["still"].look()                  # (0.118) a date that stands: nothing else ever ended that
        except Exception as e:  # noqa: BLE001
            chore_failed("still", "the look for a date that stands", e)
    fs = EXTRAS.get("fresh")
    if fs is not None:
        try:
            fs.publish_state()
        except Exception as e:  # noqa: BLE001
            chore_failed("publish", "Fresh start: the word for the other keepers", e)
    last = EXTRAS.get("last_summary")
    if EXTRAS.get("run_start") and (last is None or not 0 <= time.time() - last < SUMMARY_EVERY_S):
        if last is not None:
            for line in summary_lines():
                log("Summary: " + line)
            write_soak_report()
            cap_console()                           # (0.118f: only a fresh start did, and there may be none for days)
        EXTRAS["last_summary"] = time.time()
    if EXTRAS.get("memory") is not None:
        try:
            EXTRAS["memory"].look()                 # (0.115) once a minute: what this fort takes of the PC's memory
        except Exception as e:  # noqa: BLE001
            chore_failed("memory", "Memory: the look", e)
    if EXTRAS.get("run_start"):
        try:
            maybe_check()
        except Exception as e:  # noqa: BLE001
            log(f"Check: couldn't start ({e})")


def write_soak_report() -> None:
    """logs/soak-report.txt brought up to date (the whole run so far)."""
    try:
        import soak_report
        hours = max(1.0, (datetime.now() - EXTRAS["run_start"]).total_seconds() / 3600)
        text = "\n".join(soak_report.report(round(hours + 0.5, 1)))
        (LOG_DIR / "soak-report.txt").write_text(text + "\n", encoding="utf-8")
    except Exception as e:  # noqa: BLE001  (a report never stops the run)
        log(f"(no soak report: {e})")


def run_once(ai: bool, popen=subprocess.Popen, preset: str | None = None) -> tuple[int | None, str]:
    """Run the overseer until it exits or gets stuck. Returns (exit code or
    None if it was stopped for being stuck, why)."""
    try:
        HEARTBEAT.unlink(missing_ok=True)
    except OSError:
        pass
    old = night_guard.orphan_left(log)
    if old:
        return None, old                         # (0.110) the back-off tries again
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1",   # (dwarves' names have accents)
           "DFAI_PIN": "1"}       # (0.105.0) the overseer acts only on the pinned fort (brain/pin.py)
    proc = popen(command(ai, preset), cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                 text=True, encoding="utf-8", errors="replace", env=env)
    night_guard.note_child(getattr(proc, "pid", None))
    t = threading.Thread(target=pump, args=(proc,), daemon=True)
    t.start()
    try:
        return _watch(proc, t)
    except FreshStartDue as due:
        # (0.105.100) the overseer stopped first: nothing acts on the fort while it is saved and closed
        if not stop_overseer(proc, t):
            due.info["still_runs"] = True        # (0.118p) do_fresh_start puts it off
        raise
    except BaseException:           # (0.110 r3: whatever it is: the next run must not start beside this overseer)
        stop_overseer(proc, t)      # (0.118p: with the dfhack-run it started)
        raise


def stop_overseer(proc, t) -> bool:
    """(0.118f) Ended, and seen to be: with the dfhack-run it had just started. That one, left alive, went on with its command in
    the game about to be saved, and held the output's pipe open, a thread for each restart. True: it is gone, and nobody holds its output any more."""
    pid = getattr(proc, "pid", None)
    try:
        if os.name == "nt" and isinstance(proc, subprocess.Popen) and proc.poll() is None:
            night_guard.kill(pid, tree=True)
    finally:                        # (a second Ctrl-C in there)
        proc.kill()
    if hasattr(proc, "wait"):
        try:
            proc.wait(timeout=10)
        except Exception:  # noqa: BLE001  (night_guard.orphan_left looks again before the next one)
            pass
    t.join(timeout=5)
    return proc.poll() is not None and not t.is_alive()


class Silence:
    """(0.110 r3) How long the overseer has given no heartbeat, by what this keeper itself saw go by between its
    looks: the file's age by the clock alone made a healthy overseer look stuck when the clock was set forward or
    the PC had slept. A step between two looks counts STEP_MAX_S at most."""
    STEP_MAX_S = 60

    def __init__(self, clock=time.monotonic):
        self.clock, self.last, self.mark, self.quiet = clock, clock(), None, 0.0

    def look(self) -> float:
        now, was = self.clock(), self.last
        self.last = now
        self.quiet += min(max(0.0, now - was), self.STEP_MAX_S)
        try:
            mark = HEARTBEAT.stat().st_mtime_ns
        except OSError:
            mark = self.mark
        if mark != self.mark:
            self.mark, self.quiet = mark, 0.0
        return self.quiet


def _watch(proc, t) -> tuple[int | None, str]:
    silence = Silence()
    while True:
        code = proc.poll()
        if code is not None:
            t.join(timeout=5)
            return code, f"the overseer stopped (exit code {code})"
        chores()
        go = memory_due() or fresh_due()
        if go is not None:
            raise FreshStartDue(go)
        if silence.look() > STALE_S:
            stop_overseer(proc, t)
            return None, f"the overseer stopped answering for {STALE_S // 60} minutes; restarted it"
        nap(proc)


def nap(proc, seconds: float = 5) -> None:
    """(0.111) The pause between two looks, over at once when the overseer ends."""
    if isinstance(proc, subprocess.Popen) and switched("keeper_quick_on"):
        end = time.monotonic() + seconds
        while (left := end - time.monotonic()) > 0:
            try:
                proc.wait(timeout=min(1.0, left))      # (a second at a time: on Windows Ctrl-C can't break into it)
                return
            except subprocess.TimeoutExpired:
                pass
    else:
        time.sleep(seconds)


LEAVE_BRIDGE = None        # tests replace this: a factory for the bridge


def leave_fort_open() -> None:
    """(0.105.47, J16) The keeper stopping (Ctrl-C; the overseer it ran was
    killed without a word): the fort left open through the bridge if no
    enemy is in reach (brain/planner_way_out.py leave_open), logged. Never
    raises (the game may be closed)."""
    try:
        import planner_way_out
        if LEAVE_BRIDGE is not None:
            bridge = LEAVE_BRIDGE()
        else:
            from bridge import Bridge
            bridge = Bridge()
        planner_way_out.leave_open(bridge, log)
    except BaseException as e:  # noqa: BLE001 - a second Ctrl-C, no game: the keeper still stops
        log(f"Leaving the fort open: not done ({type(e).__name__}: {str(e)[:100]}).")


def quick_edit_off() -> None:
    """Windows: a click in the console window (QuickEdit) freezes its output,
    which would freeze the overseer behind it. Turned off for this window."""
    if os.name != "nt":
        return
    try:
        import ctypes
        k = ctypes.windll.kernel32
        h = k.GetStdHandle(-10)
        mode = ctypes.c_uint32()
        if k.GetConsoleMode(h, ctypes.byref(mode)):
            k.SetConsoleMode(h, (mode.value & ~0x0040) | 0x0080)
    except Exception:  # noqa: BLE001
        pass


def close_handler(started: str) -> bool:
    """(r1g9) Windows closing the keeper's console (the window closed, a
    logoff, a shutdown): said in the log and the status file before Windows
    ends the process, and the reviver holds from then on (brain/session_end.py):
    on 16 Nov the keepers started and reloaded games while Windows shut down,
    and their logs ended on dfhack-run's exit code 0xC000013A, unexplained.
    Ctrl-C stops the keeper as before. True when installed."""
    def on_signal(words: str) -> None:
        import session_end
        # (0.110) an orderly end: the watchdog starts nothing after it. (0.118f) But only the window closed is the owner's word. Windows
        # that restarts for its updates is nobody's: the marker stays, and a watchdog (which the owner installed) goes on with
        # this fort if Windows is signed in again within its two hours. Without the watchdog nothing starts, as before
        restart = words in (session_end.CTRL_NAMES[5], session_end.CTRL_NAMES[6]) or session_end.windows_ending()
        if not (restart and night_guard.on("long_restart_on")):
            night_guard.end()
        log(f"Keeper: {words}: the console is closing. Nothing is started or loaded again; the keeper and its "
            "overseer end with it.")
        write_status(started, int(EXTRAS.get("restarts") or 0), f"Keeper stopped: {words} (the console was closed)")
    try:
        import session_end
        return session_end.install(on_signal)
    except Exception:  # noqa: BLE001  (no handler: the keeper runs as before)
        return False


def single_instance():
    """An open, locked file (logs/keeper.lock) while this keeper runs: a second
    keeper, or a manual overseer.py --autopilot, refuses (two autopilots on
    one fort would fight). Returns the file, or None."""
    return folder_lock(LOG_DIR)


def sleep_doing_chores(wait: float, step: float = 5.0, sleep=time.sleep) -> None:
    """(0.105.33) The back-off between overseer runs, in 5-s steps with the
    chores between (revive probe, pin, check): a run of overseer crashes no
    longer delays bringing DF back by up to 10 minutes each."""
    left = float(wait)
    while left > 0:
        sleep(min(step, left))
        left -= step
        chores()


def main(argv=None, popen=subprocess.Popen, sleep=None, max_runs: int | None = None) -> int:
    ap = argparse.ArgumentParser(description="Keep the overseer running, unattended.")
    ap.add_argument("--ai", action="store_true", help="let the AI strategist review now and then (spends tokens)")
    ap.add_argument("--revive", action="store_true",
                    help="start Dwarf Fortress again if it closes (config.json \"df_launch\") and load the "
                         "fort's newest save when the game sits at the title screen")
    ap.add_argument("--preset", metavar="NAME",
                    help="apply this built-in or saved preset (e.g. \"War-hold\") to the fort once at the start "
                         "(as the window's Load preset); a restart or revive doesn't apply it again over your changes")
    raw_argv = list(sys.argv[1:] if argv is None else argv)     # (0.105.100) for the fresh start's new keeper
    args = ap.parse_args(argv)
    preset = (args.preset or "").strip() or None
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    lock = single_instance()
    if lock is None and args.revive:
        # (0.105.100, verifier) started by this folder's fresh start: the old
        # keeper may still be letting the lock go (or trying it, handover):
        # tried again for a while rather than ending with the game closed
        try:
            import fresh_start
            m0 = fresh_start.read_mark()
        except Exception:  # noqa: BLE001
            m0 = None
        if m0 and time.time() - float(m0["closed_at"]) < HANDOVER_S + 60:
            for _ in range(30):
                (sleep or time.sleep)(1)
                lock = single_instance()
                if lock is not None:
                    break
    if lock is None:
        log(f"Another keeper is already running for this folder ({LOG_DIR}): not starting a second one.")
        return 1
    try:
        import fresh_start
        mark = fresh_start.read_mark() if args.revive else None
    except Exception:  # noqa: BLE001
        mark = None
    note = stop_note() if mark and STOP_FILE.exists() else None
    if note == NOT_OURS:
        log("Keeper: logs/keeper-stop was written for another folder's keeper: taken away, not obeyed.")
    elif note is not None:
        # (0.105.100, verifier) the keepers' window's S came while the old keeper
        # handed over: honoured, not taken away as an old ask
        try:
            STOP_FILE.unlink(missing_ok=True)
        except OSError:
            pass
        log(f"Keeper: asked to stop (logs/keeper-stop, from the keepers' window){note} as it started after a fresh "
            f"start: {CLOSED_STOP_WORDS}.")
        write_status(stamp(), 0, f"Keeper stopped (asked by the keepers' window): {CLOSED_STOP_WORDS}")
        night_guard.end()
        release_lock(lock)
        return 0
    try:
        STOP_FILE.unlink(missing_ok=True)       # (0.105.77) an old ask never stops a new run (at once: verifier)
    except OSError:
        pass
    cap_console()
    may, game = long_run.game_lock(log, sleep or time.sleep)     # (0.118) another folder's keeper on this very game
    if not may:
        write_status(stamp(), 0, "Keeper stopped: another folder's keeper already plays this game")
        night_guard.end()
        release_lock(lock)
        return 1
    quick_edit_off()
    started = stamp()
    close_handler(started)
    night_guard.begin(raw_argv, log)             # (0.110) wanted from now on; a killed keeper's overseer ended first
    import night_saves
    if not night_saves.mend_own(log, sleep, lambda: (night_guard.beat(), stop_waiting())[1]):
        log(f"Keeper: asked to stop (logs/keeper-stop){LAST_STOP_NOTE} before anything was started.")
        write_status(started, 0, "Keeper stopped (asked by the keepers' window)")
        night_guard.end()
        release_lock(lock)
        release_lock(game)
        return 0
    log(f"Keeper starting: overseer.py {' '.join(command(args.ai, preset)[3:])}. Ctrl-C stops it.")
    if preset:
        log(f"Preset: {preset} asked for: applied to the fort before its first cycle, unless this fort "
            "already had it from --preset (logs/keeper-preset.json).")
    EXTRAS["run_start"] = datetime.now()
    # (0.105.100) started by this folder's own fresh start (logs/fresh-start.json,
    # read above): the same run goes on (its pin kept, its checks carried over)
    if mark:
        after_fresh(mark)
        log(f"Fresh start: this keeper started again after the planned close ({int(time.time() - mark['closed_at'])} "
            f"s ago); the game is opened again and the save '{mark.get('folder')}' loaded.")
    # (0.105.0) a new run pins afresh: the fort the overseer names first
    try:
        import pin
        if not mark:
            pin.clear()
    except Exception:  # noqa: BLE001
        pass
    EXTRAS["start_ts"], EXTRAS["pinned"] = time.time(), None
    port_note()
    from bridge_safety import keeper_versions
    keeper_versions(log)                         # (0.106) DF and DFHack for each other, said loudly if not
    if args.revive:
        try:
            import revive
            EXTRAS["reviver"] = revive.Reviver(log)
            log("Revive is on: a closed game is started again"
                + ("" if revive.launch_command() else " (no \"df_launch\" in config.json yet: it can't be)")
                + ", and a game left at the title screen loads the fort's newest save.")
        except Exception as e:  # noqa: BLE001
            log(f"Revive couldn't start ({e}); running without it.")
        rv = EXTRAS.get("reviver")
        if rv is not None:
            EXTRAS["still"] = long_run.Still(log, rv)
            if mark:
                rv.planned, rv.planned_since = True, float(mark["closed_at"])
            try:
                import fresh_start
                fs = fresh_start.FreshStart(log, rv, after_fresh=bool(mark))
                fs.pace.carry((mark or {}).get("fps_usual"))
                if fs.on() and not revive.launch_command():
                    # (0.118y) it was saved and closed all the same, and nobody could open it again
                    log("Fresh start is off: config.json has no \"df_launch\", so a game closed here could not be opened again.")
                elif fs.on():
                    EXTRAS["fresh"] = fs
                    log(fs.first_line())
            except Exception as e:  # noqa: BLE001
                log(f"Fresh start couldn't start ({e}); running without it.")
            try:
                import fort_memory
                EXTRAS["memory"] = fort_memory.Guard(log, rv, EXTRAS.get("fresh"))
            except Exception as e:  # noqa: BLE001
                log(f"Memory: not measured ({type(e).__name__}: {str(e)[:120]})")
    restarts, streak, runs = 0, 0, 0
    write_status(started, restarts, "running")      # (0.105.48, K8) health_check reads how it ended
    try:
        while max_runs is None or runs < max_runs:
            runs += 1
            t0 = time.monotonic()          # (0.111: a clock set forward made a short run a long one)
            try:
                code, why = run_once(args.ai, popen, preset)
            except FreshStartDue as due:
                # (0.105.100) the planned restart: saved, closed, and this keeper
                # started again as a new process; put off: the overseer starts
                # again at once (not a restart, no back-off)
                try:
                    closed = do_fresh_start(due.info)
                except Exception as e:  # noqa: BLE001  (0.118f: raised in here it ended the keeper, the game left without an AI)
                    log_exception(e)
                    log(f"Fresh start: broke off ({type(e).__name__}: {str(e)[:120]}): the fort plays on.")
                    closed = False
                    try:
                        EXTRAS["fresh"].put_off(time.time(), "it broke off")      # (an hour, not at the next look)
                    except Exception:  # noqa: BLE001
                        EXTRAS["fresh"] = None
                words = EXTRAS["memory"].done(closed) if due.info.get("memory") else ""
                if not closed:
                    if words:
                        log(words)
                    continue
                if words:
                    # (0.115) closed for want of memory: it stays closed, and the watchdog leaves it so
                    night_guard.end()
                    fresh_over(EXTRAS.get("fresh"))      # (0.117: "reopening" stood for ten minutes more, and held the others' fresh starts)
                    write_status(started, restarts, f"Keeper stopped: {words}")
                    return 0
                if stop_waiting():
                    # (0.105.100, verifier) the keepers' window's S during the
                    # close: honoured here (the new keeper would have taken the
                    # file away as an old ask and run on)
                    log(f"Keeper: asked to stop (logs/keeper-stop, from the keepers' window){LAST_STOP_NOTE} "
                        f"during a fresh start: "
                        f"{CLOSED_STOP_WORDS}.")
                    write_status(started, restarts, f"Keeper stopped (asked by the keepers' window): "
                                 f"{CLOSED_STOP_WORDS}")
                    night_guard.end()
                    fresh_over(EXTRAS.get("fresh"))
                    return 0
                write_status(started, restarts, "Keeper restarting itself for a fresh start (the game saved "
                             "and closed)")
                release_lock(lock)
                release_lock(game)
                lock = game = None
                child = (FRESH_HOOKS.get("respawn") or respawn)(raw_argv)
                how = None
                if child and hasattr(child, "poll"):
                    how = (FRESH_HOOKS.get("handover") or handover)(child)
                elif child:
                    how = "taken"
                if how in ("taken", "slow"):
                    log("Fresh start: the keeper starts again as a new process (its Python's memory let go); this "
                        "one ends." + (" (It hasn't taken the folder's lock yet: still starting.)"
                                       if how == "slow" else ""))
                    return 0
                if how == 0:
                    # (0.105.100, verifier) it started and stopped as asked (S)
                    log("Fresh start: the new keeper stopped at once (asked to stop): this one ends too.")
                    return 0
                lock = single_instance()
                if lock is None:
                    log("Fresh start: another keeper took this folder meanwhile: this one ends.")
                    return 0
                may, game = long_run.game_lock(log, tries=1)
                if not may:                         # (0.118: another folder's keeper took this game meanwhile)
                    write_status(started, restarts, "Keeper stopped: another folder's keeper already plays this game")
                    night_guard.end()
                    fresh_over(EXTRAS.get("fresh"))
                    return 1
                if how is not None:
                    # (0.105.100, verifier) it failed at start (exit code `how`): this one
                    # goes on, so the game is opened again (look at logs/keeper-console.txt)
                    log(f"Fresh start: the new keeper ended at start (exit code {how}; logs/keeper-console.txt): "
                        "this one runs on and opens the game again.")
                write_status(started, restarts, "running")
                rv = EXTRAS["reviver"]
                rv.planned, rv.planned_since = True, time.time()
                rv.world_since = None
                fs = EXTRAS.get("fresh")
                if fs is not None:
                    fs.busy = fs.busy_since = None      # (verifier) the reviver's own word ("reopening") from now
                continue
            except Exception as e:  # noqa: BLE001  (0.105.48, K8) e.g. OSError from popen: logged, retried
                code, why = None, f"the overseer couldn't be run ({type(e).__name__}: {str(e)[:200]})"
                log_exception(e)
            log(why)
            lived = time.monotonic() - t0
            if lived >= GOOD_RUN_S:
                streak = 0
            wait = restart_wait(streak, lived)
            streak += 1
            restarts += 1
            EXTRAS["restarts"] = restarts
            if streak >= SHORT_RUNS_LOUD and streak % SHORT_RUNS_LOUD == 0:
                # (0.105.48, K8) the overseer dies at start every time (a bad
                # delivery?): the game runs on with no AI; said loudly
                log(f"Keeper: the overseer has stopped {streak} times in a row, each within "
                    f"{GOOD_RUN_S // 60} minutes (last: {why}): the game is running with no AI. "
                    "Look at logs/overseer-errors.log and this log.")
            write_status(started, restarts, f"{why}; restarting in {wait} s"
                         + (f" ({streak} short runs in a row: the game runs with no AI)"
                            if streak >= SHORT_RUNS_LOUD else ""))
            log(f"Restarting the overseer in {wait} s (restart {restarts}).")
            if sleep is None:
                sleep_doing_chores(wait)
            else:
                sleep(wait)                   # (tests)
    except KeyboardInterrupt as e:
        how = "asked by the keepers' window" if isinstance(e, StopAsked) else "Ctrl-C"
        night_guard.end()
        leave_fort_open()             # (0.105.47, J16) a fort left alone is never sealed
        for line in summary_lines():
            log("Summary: " + line)
        write_soak_report()
        night_guard.end_check(EXTRAS.get("run_start"), log)
        log(f"Keeper stopped ({how}).")
        write_status(started, restarts, f"Keeper stopped ({how})")
        return 0
    except BaseException as e:  # noqa: BLE001  (0.105.48, K8) never silently: logged, status written
        if isinstance(e, SystemExit) and e.code in (0, None):
            raise
        log_exception(e)
        log(f"Keeper stopped unexpectedly ({type(e).__name__}: {str(e)[:200]}); exit status 2. "
            "Nothing restarts the overseer until the keeper is started again.")
        write_status(started, restarts, f"Keeper stopped unexpectedly ({type(e).__name__}: {str(e)[:200]})")
        leave_fort_open()
        return 2
    finally:
        release_lock(lock)
        release_lock(game)
    night_guard.end()
    write_status(started, restarts, f"Keeper stopped (after {runs} runs)")
    return 0


def port_note() -> str | None:
    """(0.105.48, K17) Six keepers run at once, one game each: a config.json
    without its own "dfhack_port" talks to DFHack's 5000 (A's game), and one
    without a df_launch .exe can't tell its game from the others. Said at
    the start; returns the line (None when both are set)."""
    try:
        from dfhack import read_config
        cfg = read_config()
        from util import own_df_folder
    except Exception:  # noqa: BLE001
        return None
    missing = []
    if not isinstance(cfg.get("dfhack_port"), int):
        missing.append('"dfhack_port" (DFHack\'s default 5000 is used: the first game\'s port)')
    if not own_df_folder():
        missing.append('"df_launch" naming this copy\'s Dwarf Fortress.exe (its game can\'t be told from the '
                       "others: no check that the game answering is this folder's)")
    if not missing:
        return None
    line = "Keeper: config.json has no " + "; no ".join(missing) + ". With several games on this PC, set both."
    log(line)
    return line


def log_exception(e: BaseException) -> None:
    """(0.105.48, K8) The traceback into the log (the console window may be
    closed or scrolled away), "Traceback" first so the run check counts it."""
    import traceback
    try:
        text = "".join(traceback.format_exception(type(e), e, e.__traceback__))
    except Exception:  # noqa: BLE001
        text = f"Traceback: {type(e).__name__}: {e}"
    for line in text.rstrip().splitlines()[-30:]:
        log("  " + line)


if __name__ == "__main__":
    try:
        status = main()
    except BaseException as e:  # noqa: BLE001  (0.105.48, K8) e.g. before the loop: still logged
        if isinstance(e, SystemExit):
            raise
        log_exception(e)
        log(f"Keeper stopped unexpectedly ({type(e).__name__}: {str(e)[:200]}); exit status 2.")
        status = 2
    if status:
        log(f"Keeper exit status {status}.")
    sys.exit(status)
