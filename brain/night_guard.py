"""(0.110, 1.5) Never a lost night: what the keeper itself keeps an eye on.

  * logs/keeper-wanted.json: written when a keeper starts, touched while it lives, gone when it is
    stopped in order (S, Ctrl-C, its window closed, Windows logging off). Left behind, it means the keeper
    died: the watchdog (tools/launch/keeper-watchdog.ps1) starts that fort's keeper again, and no other's.
    It holds this keeper's process id with the time that process began (`same`), and the full path of its logs folder.
  * logs/overseer-child.json: the overseer this keeper runs. A new keeper ends one left over from a
    keeper that was killed (looked at again by its command line): two would fight over one fort.
  * three failed tries (`Tries`, asked by brain/revive.py): starts without a load end the trying, loads of
    one save pass on to the next older one, and with none left (or 8 loads in all) nothing more is tried:
    an alert, once, and logs/revive-gave-up.json. A fort up for ten minutes clears the count.
  * the free space on the disks the saves and the logs are on (`Space`): an alert under 10 GB, a loud
    one under 3 GB (a save written on a full disk is a torn save).
  * a stop file meant for another folder's keeper (a logs folder copied along) is not obeyed.

Alerts: one line each in logs/alerts.txt and the keeper's log. No game, no tokens. Nothing here ever
raises into the keeper. Off: config.json "night_guard_on": false (or in "switches_off").
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

CONFIG = {
    "night_guard_on": True,      # 1.5: all of this file but the saves put back (night_saves.mend_own: always)
    "night_queue_on": True,      # 1.3: tools/night_queue.py starts and closes games by itself, when started; no real game has shown it yet
    "long_awake_on": True,       # (0.118) brain/long_run.py: the PC kept awake while a keeper lives ...
    "long_still_on": True,       # ... a game whose date stands for an hour saved, closed and opened again
    "long_one_game_on": True,    # ... one keeper a game over the whole PC
    "long_restart_on": True,     # (0.118f) Windows restarting (its updates) is no owner's stop: with the watchdog installed the fort goes on after it
    "crash_drill_on": True,      # 2.11: a "drill" job may kill what it started itself, on a copy
}
TRIES_MAX = 3                    # starts in a row without a load; loads of one save without a fort that stands
TOTAL_MAX = 8                    # ... and loads in all
GAVE_UP = "revive-gave-up.json"
GOOD_S = 600                     # the fort up this long: it is back
LONG_GOOD_S = 3600               # ... and this long: the loads so far no longer count towards TOTAL_MAX
TOUCH_S = 60
LOW_GB, LOW_CLEAR_GB = 10.0, 12.0
BAD_GB, BAD_CLEAR_GB = 3.0, 4.0
SPACE_EVERY_S = 600
ALERTS_MAX = 500_000


def on(name: str) -> bool:
    try:
        from dfhack import read_config
        from switches_off import asked
        if asked(name):
            return False
        v = read_config().get(name)
        return v if isinstance(v, bool) else CONFIG[name]
    except Exception:  # noqa: BLE001
        return CONFIG[name]


def logs() -> Path:
    from dfhack import logs_dir
    return logs_dir()


def alert(text: str, log=None, folder: Path | None = None) -> None:
    """A line for logs/alerts.txt and the log. Never raises."""
    if log:
        log(f"ALERT: {text}")
    try:
        f = Path(folder or logs()) / "alerts.txt"
        f.parent.mkdir(parents=True, exist_ok=True)
        if f.exists() and f.stat().st_size > ALERTS_MAX:
            f.replace(f.with_suffix(".old.txt"))
        with f.open("a", encoding="utf-8") as h:
            h.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {text}\n")
    except OSError:
        pass


def _write(name: str, data: dict) -> None:
    from dfhack import write_atomic
    p = logs() / name
    p.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(p, json.dumps(data), sure=True)


def _read(name: str, folder: Path | None = None) -> dict:
    from util import load_json
    return load_json(Path(folder or logs()) / name, {})


# --- processes --------------------------------------------------------------------------

def born(pid) -> int | None:
    """When this process began, as the system counts it: with its number it names one process and no later one."""
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0:
        return None
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.OpenProcess.restype = wintypes.HANDLE
        k.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        k.GetProcessTimes.argtypes = (wintypes.HANDLE, *[ctypes.POINTER(wintypes.FILETIME)] * 4)
        k.CloseHandle.argtypes = (wintypes.HANDLE,)
        h = k.OpenProcess(0x1000, False, pid)              # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return None
        try:
            t = [wintypes.FILETIME() for _ in range(4)]
            if not k.GetProcessTimes(h, *[ctypes.byref(x) for x in t]):
                return None
            return t[0].dwHighDateTime << 32 | t[0].dwLowDateTime
        finally:
            k.CloseHandle(h)
    try:
        with open(f"/proc/{pid}/stat", encoding="utf-8", errors="replace") as f:
            return int(f.read().rpartition(")")[2].split()[19])
    except (OSError, IndexError, ValueError):
        return None


def same(pid, was) -> bool:
    """This very process still runs: its number alive, and begun when it was (`was`: born() of then). A number
    alone is never enough: Windows gives it to the next program."""
    return was is not None and pid_alive(pid) and born(pid) == was


def marked(name: str, folder: Path | None = None) -> int | None:
    """The process a marker (keeper-wanted.json, overseer-child.json) names, if it is that very one still."""
    d = _read(name, folder)
    pid = d.get("pid") if isinstance(d, dict) else None
    return pid if same(pid, d.get("born")) else None


def pid_alive(pid) -> bool:
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0:
        return False
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.OpenProcess.restype = wintypes.HANDLE
        k.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        k.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
        k.CloseHandle.argtypes = (wintypes.HANDLE,)
        h = k.OpenProcess(0x00100000, False, pid)          # SYNCHRONIZE
        if not h:
            return ctypes.get_last_error() == 5            # there, but not ours to open
        try:
            return k.WaitForSingleObject(h, 0) == 0x102    # WAIT_TIMEOUT: still running
        finally:
            k.CloseHandle(h)
    try:
        with open(f"/proc/{pid}/stat", encoding="utf-8", errors="replace") as f:
            return f.read().rpartition(")")[2].split()[0] != "Z"
    except (OSError, IndexError):
        return False


# (0.118) before a PowerShell question whose answer holds a path: its own code page is not Python's, so a folder like
# "Jose" with its accent came back as another one: the own game "not running", an old overseer "not ours"
PS_UTF8 = "try { [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false } catch { }; "
PS_READ = {"capture_output": True, "text": True, "encoding": "utf-8", "errors": "replace", "timeout": 30}


def command_line(pid: int, run=subprocess.run) -> str | None:
    """The process's command line, or None (gone, or it can't be told)."""
    if os.name != "nt":
        try:
            return Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\0", b" ").decode("utf-8", "replace").strip()
        except OSError:
            return None
    try:
        r = run(["powershell", "-NoProfile", "-Command",
                 PS_UTF8 + f"(Get-CimInstance Win32_Process -Filter 'ProcessId = {int(pid)}').CommandLine"], **PS_READ)
        return (r.stdout or "").strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def kill(pid: int, tree: bool = False) -> bool:
    """That one process ended (with `tree`: what it started too). True when it is gone."""
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", *(["/T"] if tree else []), "/PID", str(pid)],
                           capture_output=True, timeout=30)
        else:
            os.kill(pid, 9)
    except (OSError, subprocess.SubprocessError):
        pass
    for _ in range(50):
        if not pid_alive(pid):
            return True
        time.sleep(0.1)
    return False


# --- the keeper's life ------------------------------------------------------------------

_BEAT = {"at": float("-inf")}
_WANTED: dict = {}               # the marker as begin() wrote it, while this keeper is wanted


def begin(argv, log) -> None:
    """A keeper has this folder's lock: it is wanted from now on. Never raises."""
    try:
        if not on("night_guard_on"):
            for name in ("keeper-wanted.json", GAVE_UP):
                (logs() / name).unlink(missing_ok=True)
            return
        _WANTED.clear()
        _WANTED.update({"logs": str(logs().resolve()), "pid": os.getpid(), "born": born(os.getpid()), "argv": list(argv),
                        "since": datetime.now().isoformat(timespec="seconds")})
        _BEAT["unwritten"] = True                 # (0.118u: before what may fail below, or the beat kept an older marker young)
        end_orphan(log)
        (logs() / GAVE_UP).unlink(missing_ok=True)
        _write("keeper-wanted.json", _WANTED)
        _BEAT.update(at=time.time(), unwritten=False)
    except Exception as e:  # noqa: BLE001
        log(f"Night guard: not begun ({type(e).__name__}: {str(e)[:120]})")


def end() -> None:
    """Stopped in order: nobody is to start it again. Never raises."""
    _WANTED.clear()
    try:
        (logs() / "keeper-wanted.json").unlink(missing_ok=True)
    except OSError:
        pass


def beat(now: float | None = None) -> None:
    """Still alive (a touch once a minute: a rewrite could be cut short by a blue screen)."""
    now = time.time() if now is None else now
    if 0 <= now - _BEAT["at"] < TOUCH_S:          # (a clock set back must not stop the beat)
        return
    _BEAT["at"] = now
    if not on("night_guard_on"):                  # switched off meanwhile: gone, not left to grow old ("it hangs")
        return end()
    try:
        if _WANTED and _BEAT.get("unwritten"):    # (0.118p) an older keeper's marker may lie there: never kept young for it
            _write("keeper-wanted.json", _WANTED)
            _BEAT["unwritten"] = False
        os.utime(logs() / "keeper-wanted.json", None)
    except FileNotFoundError:                     # (0.118f) one failed write at the start, and no watchdog for three days
        try:
            if _WANTED:
                _write("keeper-wanted.json", _WANTED)
        except Exception:  # noqa: BLE001
            pass
    except OSError:
        pass


def note_child(pid) -> None:
    try:
        if isinstance(pid, int) and on("night_guard_on"):
            _write("overseer-child.json", {"pid": pid, "born": born(pid)})
    except Exception:  # noqa: BLE001
        pass


def orphan() -> int | None:
    """The overseer this folder's keeper started last, if it still runs."""
    pid = marked("overseer-child.json")
    line = command_line(pid) if pid else None
    here = str(Path(__file__).resolve().parent)
    if line and (not re.search(r"--unattended(\s|$)", line) or here.lower() not in line.lower()):
        return None                      # (none read: its number and beginning are those of the overseer started here)
    return pid


def orphan_left(log) -> str | None:
    """Before an overseer is started: why it must not be, as an old one can't be ended (the keeper's back-off
    tries again), or None. Two overseers would act on one fort."""
    try:
        if not on("night_guard_on") or orphan() is None or end_orphan(log) or orphan() is None:
            return None
        return "an overseer from before still runs and could not be ended: no second one is started beside it"
    except Exception:  # noqa: BLE001
        return None


def end_orphan(log) -> bool:
    """The overseer of a keeper that was killed ended, if it still runs."""
    pid = orphan()
    if pid is None:
        return False
    gone = kill(pid)
    log(f"Keeper: an overseer left over from a keeper that is gone (process {pid}) "
        + ("was ended first." if gone else "could not be ended."))
    return gone


def not_ours(data, folder: Path) -> str | None:
    """The logs folder a stop note was written for, when it is another one's."""
    if not isinstance(data, dict) or not isinstance(data.get("logs"), str) or not data["logs"].strip():
        return None
    from util import same_path
    return None if same_path(data["logs"], folder) or not on("night_guard_on") else data["logs"]


# --- three tries --------------------------------------------------------------------------

class Tries:
    """The reviver's tries that did not end in a fort standing for GOOD_S. Three starts in a row that never
    reached a load: the end. Three loads of one save, as it was written (a fort that comes up and is gone
    within minutes counts too: until 0.110 that went on for ever): the next older save's turn. TOTAL_MAX
    loads in all without LONG_GOOD_S of play (a fort that dies a quarter of an hour after each load went on
    for ever too), or no save left: the end."""

    def __init__(self, log, clock=time.time):
        self.log, self.clock, self.up_since, self.said = log, clock, None, False
        self.starts, self.total, self.loads = 0, 0, {}

    def state(self, state: str, site) -> None:
        now = self.clock()
        if state == "world" and site not in (None, ""):
            self.up_since = now if self.up_since is None else self.up_since
            up = now - self.up_since
            if (self.starts or self.total or self.said) and up >= GOOD_S:      # (0.118f: said without a try: no save was left)
                # (given up, and up again: somebody has seen to it)
                self.total = 0 if self.said or up >= LONG_GOOD_S else self.total
                self.starts, self.loads, self.said = 0, {}, False
                try:
                    (logs() / GAVE_UP).unlink(missing_ok=True)
                except OSError:
                    pass
        elif state in ("down", "title"):
            self.up_since = None

    def worn(self, folder: str, stamp) -> bool:
        return self.loads.get((folder, stamp), 0) >= TRIES_MAX and on("night_guard_on")

    def held(self, launch: bool = False) -> bool:
        """No more loads (`launch`: no more starts)? The third start that reaches its title still gets its load."""
        starts = launch and self.starts >= TRIES_MAX
        if not starts and self.total < TOTAL_MAX or not on("night_guard_on"):
            return False
        self.give_up(f"the game was started {self.starts} times in a row and no save could be loaded"
                     if starts else f"{self.total} loads did not bring the fort back")
        return True

    def give_up(self, why: str) -> None:
        if self.said or not on("night_guard_on"):
            return
        self.said = True
        alert(f"{why}: nothing more is tried. Needs you: look at the log above, then start this keeper again.", self.log)
        try:
            _write(GAVE_UP, {"why": why, "at": datetime.now().isoformat(timespec="seconds")})
        except OSError:
            pass

    def start(self) -> None:
        self.starts += 1

    def refused(self) -> None:
        """The title screen would not begin a load: no try of any save, and no start that came to a load."""
        self.total += 1

    def load(self, folder: str, stamp) -> None:
        self.starts, self.total = 0, self.total + 1
        self.loads[(folder, stamp)] = self.loads.get((folder, stamp), 0) + 1


# --- the disk -----------------------------------------------------------------------------

def free_gb(p: Path) -> float | None:
    p = Path(p)
    while not p.exists() and p != p.parent:
        p = p.parent
    try:
        return shutil.disk_usage(p).free / 1e9
    except OSError:
        return None


class Space:
    """Tells when a disk runs full; two marks each way, so it never flickers."""

    def __init__(self, log, places=None, free=free_gb):
        self.log, self.places, self.free, self.level, self.at = log, places, free, {}, float("-inf")

    def _places(self) -> list[Path]:
        if self.places is not None:
            return list(self.places)
        from util import own_df_folder
        game = own_df_folder()
        return [logs()] + ([Path(game)] if game else [])

    def look(self, now: float) -> int:
        """0 enough, 1 low, 2 nearly full (the worst disk)."""
        if 0 <= now - self.at < SPACE_EVERY_S:          # (0.118f: a clock set back stopped the looking)
            return max(self.level.values(), default=0)
        self.at = now
        for p in self._places():
            gb = self.free(p)
            if gb is None:
                continue
            key, was = (Path(p).anchor or str(p)), self.level.get(Path(p).anchor or str(p), 0)
            new = 2 if gb < BAD_GB or was == 2 and gb < BAD_CLEAR_GB else 1 if gb < LOW_GB or was and gb < LOW_CLEAR_GB else 0
            if new > was:
                alert(f"only {gb:.1f} GB free on the disk of {p}"
                      + (": the next save may be torn. Needs you: make room now." if new == 2 else ": make room soon."), self.log)
            self.level[key] = new
        return max(self.level.values(), default=0)


_SPACE: list = []


def chore(log, now: float | None = None) -> None:
    """The keeper's own, every few seconds. Never raises."""
    try:
        now = time.time() if now is None else now
        beat(now)
        if not _SPACE:
            _SPACE.append(Space(log))
        if not 0 <= now - _SPACE[0].at < SPACE_EVERY_S and on("night_guard_on"):
            _SPACE[0].look(now)
    except Exception:  # noqa: BLE001
        pass


# --- the check at the night's end -----------------------------------------------------------

def end_check(run_start, log, min_hours: float = 0.5) -> bool:
    """(R1) The run check over this very run, as the keeper stops: until now it ran twelve minutes into the
    night, on the day before. Without the self-test (the player waits for the keeper's end)."""
    try:
        if not on("night_guard_on") or not isinstance(run_start, datetime):
            return False
        hours = (datetime.now() - run_start).total_seconds() / 3600
        if hours < min_hours:
            return False
        import health_check
        log(f"Check: the run's end: a look over its {hours:.1f} hours...")
        flags, _page = health_check.check(round(hours + 0.05, 2), selftest=False)
        for line in health_check.summary(flags):
            log(line)
        return True
    except Exception as e:  # noqa: BLE001
        log(f"Check: couldn't run at the end ({type(e).__name__}: {str(e)[:120]})")
        return False


if __name__ == "__main__":
    sys.exit("nothing to run here: brain/keeper.py uses this file")
