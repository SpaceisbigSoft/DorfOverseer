r"""(0.110, 1.3) One long run of the night queue: hours of play with nobody there, then everything closed again.

    python brain\night_long.py run <job folder>      (tools/night_queue.py starts it; job.json lies in the folder)
    python brain\night_long.py end <job folder>      a fort whose runner died: saved and closed, nothing played

Two kinds:
  long   a copy of a save (or of a starting point) played in a slot's game. Everything the bench does before a
         run holds here too (brain/scenario_bench.py Slot: the locks, the one game, the copy and its mark, a test
         slot's own lua). Unlike there, DF saves its seasons, the keeper runs with --revive and restarts the game
         every few hours; the fort whose game it is has its autosaves moved aside meanwhile (night_saves.aside).
  fort   the slot folder's own fort goes on from where it is, by its own keeper, as "Start keepers" would do it.

It ends when the wanted game years are played, at its clock time, when the job folder's `stop` is there, or when
going on is pointless (the fort fell, the reviver gave up, no new cycle for HANG_S). Then: the keeper stopped,
the game saved and closed, the night's check made, the saves put back, result.json written.
A run broken off by a crash is taken up again where it was (`run` once more on the same folder).

job.json: {"kind", "slot_dir", "game_dir", "save", "years", "until" (epoch), "preset", "config": {...}, "drill": [...]}
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
THIS = Path(__file__).resolve()
sys.path.insert(0, str(HERE))

import night_guard  # noqa: E402
import night_saves  # noqa: E402
import scenario_bench as SB  # noqa: E402
import scenario_slot  # noqa: E402
from scenario_bench import Void, say, write_json  # noqa: E402

POLL_S = 5.0
HANG_S = 3600                # no new cycle for this long: the run is over (the keeper mends sooner what it can)
START_S = 1500               # the first cycle within this
STOP_S = 150                 # the keeper stops by itself within this (it leaves the fort open, sums up, checks)
SAVE_S = 600
SAVE_AGAIN_S = 60            # a real fort's save failed: once more after this
JUMP_S = 600                 # so long between two looks: the PC slept, nothing hung
KEEPERS_MAX = 5              # keepers started again after a death, in all
YEAR = 403200
# the only keys of config.json a job may lay over the slot's own, for its run alone
CONFIG_KEYS = ("switches_off", "switches_on", "ruler_mode", "ruler_charter", "game_speed_cap", "fresh_start_hours", "fort_seed",
               "fresh_start_max_wait_hours", "restart_backup_on")


def bad_job(job: dict) -> str | None:
    """Why this job can't be played, or None."""
    if job.get("kind") not in ("long", "fort"):
        return f"no kind of long run: {job.get('kind')}"
    if not job.get("slot_dir") or not job.get("game_dir"):
        return "it needs slot_dir and game_dir"
    if job["kind"] == "long" and not job.get("save"):
        return "a long run needs a save"
    y = job.get("years")
    if y is not None and (isinstance(y, bool) or not isinstance(y, (int, float)) or y <= 0):
        return "years must be a number over 0"
    if y is None and not job.get("until"):
        return "it needs years or a time to end"
    cfg = job.get("config") or {}
    if not isinstance(cfg, dict) or [k for k in cfg if k not in CONFIG_KEYS]:
        return f"config takes only {', '.join(CONFIG_KEYS)}"
    off = cfg.get("switches_off")
    if isinstance(off, list) and "night_guard_on" in off:
        return "night_guard_on can't be off in a long run: its keeper is followed by that guard's marker"
    if cfg.get("ruler_mode", "off") not in ("off", "scripted"):
        return "ruler_mode may be off or scripted: a night spends no tokens"
    if job["kind"] == "fort" and (cfg or job.get("drill")):
        return "a real fort is played by its own config.json, and is never drilled: only a copy is"
    return None


# --- the keeper and its overseer, inside a copy's run -----------------------------------------------

def _own(rundir: Path) -> None:
    """This process's settings and backups are the run's, not the slot's."""
    import scenario_ruler
    scenario_ruler.install(rundir, SB.THIS)
    own_backups(rundir)


def own_backups(rundir: Path) -> None:
    import backup
    backup.BACKUP_DIR = rundir / "backups"
    backup.STATE = backup.BACKUP_DIR / "last.json"


def _keeper(argv: list[str]) -> int:
    """The real keeper with --revive; its overseer, and itself after a planned restart, through this file."""
    from dfhack import logs_dir, read_config
    _own(logs_dir())
    import keeper
    import revive
    real = keeper.command
    keeper.command = lambda ai, preset=None: [sys.executable, "-u", str(THIS), "_overseer"] + real(False, preset)[3:]
    keeper.FRESH_HOOKS["respawn"] = respawn
    if scenario_slot.is_slot(read_config()):
        revive.Reviver = pointing(revive.Reviver, ROOT / "lua")
    return keeper.main(argv)


def respawn(argv):
    with open(night_guard.logs() / "keeper-console.txt", "a", encoding="utf-8") as err:
        return subprocess.Popen([sys.executable, "-u", str(THIS), "_keeper", *argv], cwd=str(ROOT), stdin=subprocess.DEVNULL,
                                stdout=err, stderr=err, **_flags())


def pointing(base, lua: Path):
    """The reviver of a test slot: each game it finds at the title is pointed at this folder's lua first."""
    class Pointing(base):
        pointed = False

        def probe(self):
            state = super().probe()
            if state == "down":
                self.pointed = False
            if state in ("title", "world") and not self.pointed:
                try:
                    why = (scenario_slot.point if state == "title" else scenario_slot.check)(self._dfhack(), lua)
                except Exception as e:  # noqa: BLE001
                    why = f"{type(e).__name__}: {str(e)[:160]}"
                self.pointed = why is None
                if why:
                    self.broken_why = why
                    return "broken"
            return state
    return Pointing


def _overseer(argv: list[str]) -> int:
    from dfhack import logs_dir
    _own(logs_dir())
    import overseer
    sys.argv = ["overseer.py", *argv]
    return overseer.main()


def _flags() -> dict:
    return {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
            "start_new_session": os.name != "nt"}


# --- the slots ------------------------------------------------------------------------------------------

class Common:
    """What a copy's run and a fort's run share: the keeper as a process, the cycles, the end."""

    job: dict
    proc_keeper = None
    drill_lock = None

    def keeper_cmd(self) -> list[str]:
        raise NotImplementedError

    def args(self) -> list[str]:
        p = str(self.job.get("preset") or "").strip()
        return ["--revive"] + (["--preset", p] if p else [])

    def start_keeper(self) -> None:
        (self.rundir / "keeper-stop").unlink(missing_ok=True)
        env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
        with (self.rundir / "keeper-console.txt").open("a", encoding="utf-8") as out:
            self.proc_keeper = subprocess.Popen(self.keeper_cmd(), cwd=str(self.slot), stdin=subprocess.DEVNULL, stdout=out,
                                                stderr=out, env=env, **_flags())
        self.keeper_since = time.monotonic()

    def keeper_pid(self) -> int | None:
        """The keeper now at work: after a planned restart it is another process than the one started here."""
        started = self.proc_keeper is not None and self.proc_keeper.poll() is None      # (poll: a dead child is taken off)
        pid = night_guard.marked("keeper-wanted.json", self.rundir)
        if pid:
            return pid
        return self.proc_keeper.pid if started else None

    def lock_held(self) -> bool:
        """Does a keeper hold this run's folder? It takes the lock before it writes its marker, and lets it go only
        after the marker is gone and its last work (the fort left open, the check) is done."""
        from util import folder_lock
        lock = folder_lock(self.rundir)
        if lock is None:
            return True
        from keeper import release_lock
        release_lock(lock)
        return False

    def keeper_there(self) -> bool:
        return self.keeper_pid() is not None or self.lock_held()

    def overseer_pid(self) -> int | None:
        return night_guard.marked("overseer-child.json", self.rundir)

    def ticks(self) -> tuple[int, float] | None:
        """(the game's date, when) of the overseer's last full cycle."""
        from perf import read_rows
        files = sorted(self.rundir.glob("forts/*/perf.jsonl"), key=lambda p: p.stat().st_mtime)
        key = [(str(f), f.stat().st_mtime_ns, f.stat().st_size) for f in files[-1:]]
        if key != self.seen_perf[0]:
            self.seen_perf = (key, self._ticks(files, read_rows))
        return self.seen_perf[1]

    seen_perf: tuple = (None, None)

    @staticmethod
    def _ticks(files, read_rows) -> tuple[int, float] | None:
        for f in reversed(files):
            rows = [r for r in read_rows(f) if isinstance(r, dict) and type(r.get("tick")) is int]
            if rows:
                try:
                    return rows[-1]["tick"], datetime.fromisoformat(rows[-1]["time"]).timestamp()
                except (KeyError, TypeError, ValueError):
                    return rows[-1]["tick"], f.stat().st_mtime
        return None

    def told(self) -> str | None:
        """Why going on is pointless, or None."""
        if (self.rundir / night_guard.GAVE_UP).exists():
            return "the game could not be brought back: " + str(night_guard._read(night_guard.GAVE_UP, self.rundir).get("why"))
        if (self.rundir / "fallen.json").exists():
            return "the fort has fallen"
        return None

    def stop_keeper(self, why: str) -> None:
        """Asked to stop, and waited for until it is all over: its marker goes at the beginning of its end (0.110 r3:
        the save, the game's close and a new keeper came while it still worked). RuntimeError: one is there still."""
        seen: dict = {}                              # every keeper met on the way: {process: its beginning}

        def there() -> bool:
            pid = self.keeper_pid()
            if pid is not None:
                seen.setdefault(pid, night_guard.born(pid))
            return pid is not None or self.lock_held()
        end, asked = time.monotonic() + STOP_S, float("-inf")
        while there() and time.monotonic() < end:
            if time.monotonic() - asked > 10 * POLL_S and not (self.rundir / "keeper-stop").exists():
                asked = time.monotonic()             # (a keeper that just starts takes an old stop file away)
                write_json(self.rundir / "keeper-stop", {"by": "the night queue", "why": why, "logs": str(self.rundir.resolve()),
                                                         "at": datetime.now().isoformat(timespec="seconds")})
            time.sleep(min(1.0, POLL_S))
        (self.rundir / "keeper-stop").unlink(missing_ok=True)
        if there():
            self.info["keeper_killed"] = True
            for _ in range(3):                       # (a planned restart hands over: the new one too)
                for pid, born in list(seen.items()):
                    if night_guard.same(pid, born):
                        night_guard.kill(pid)
                if not there():
                    break
            else:
                raise RuntimeError("a keeper is still at work in this folder and could not be ended")
        self.end_leftovers()
        (self.rundir / "keeper-wanted.json").unlink(missing_ok=True)

    def end_leftovers(self) -> None:
        pid = self.overseer_pid()
        line = night_guard.command_line(pid) if pid is not None else ""
        if pid is not None and (line is None or "--unattended" in line):      # (none read: number and beginning tell)
            night_guard.kill(pid)

    def save_game(self) -> str | None:
        """The game saved (DFHack's quicksave, waited for): the save's folder; why not is told."""
        import fresh_start
        import keeper
        self.info["save_ok"] = False                 # (0.117: the rehearsal asks for it)
        try:
            df = self.bridge.df
            if self.rv.probe() != "world":
                self.info["last_save"] = "none: no fort is loaded"
                return None
            try:
                df.run("lua", keeper.DEADMAN_HOLD_LUA.format(s=SAVE_S + 120))
            except Exception:  # noqa: BLE001
                pass
            asked = time.time()
            df.run("quicksave")
            name = fresh_start.wait_saved(asked, wait_s=SAVE_S)
        except Exception as e:  # noqa: BLE001
            self.info["last_save"] = f"none: {type(e).__name__}: {str(e)[:160]}"
            return None
        self.info["last_save"] = name or f"none within {SAVE_S // 60} minutes"
        self.info["save_ok"] = bool(name)
        return name

    def save_or_keep(self) -> None:
        """The last save. A real fort (`real`) without one is not closed: tried twice, then its keeper goes back
        to work on the running game, and the night says so. A copy is closed whatever comes."""
        if self.never_played or self.save_game() or not self.real or not self.loaded():
            return
        say(f"The fort's last save: {self.info.get('last_save')}: once more in {SAVE_AGAIN_S} s")
        time.sleep(SAVE_AGAIN_S)
        if self.save_game() or not self.loaded():
            return
        self.info["left_open"] = f"it could not be saved ({self.info.get('last_save')}): not closed, its keeper plays it on"
        night_guard.alert("the night is over, but this fort " + self.info["left_open"] + ". Needs you: save and close it by hand.", say, self.rundir)
        self.start_keeper()

    real = False

    @property
    def never_played(self) -> bool:
        """The run ended before its keeper was started: of the games here only the one it opened itself is its own."""
        return self.proc_keeper is None and self.proc is not None

    def loaded(self) -> bool:
        """May there be a fort in the game with something to lose? When it can't be told: yes."""
        if self.pids() == []:
            return False
        try:
            return self.rv.probe() != "title"        # ("down" with its process there: DFHack doesn't answer)
        except Exception:  # noqa: BLE001
            return True

    def close(self) -> None:
        """Every game of this slot's own .exe: before the run there was none (idle), so they are its."""
        if self.info.get("left_open"):
            return
        if self.never_played:
            if self.proc.poll() is None:
                self.proc.kill()
                self.proc.wait(SB.CLOSE_S)
            for _ in range(4):
                pids = self.pids()
                if pids == []:
                    self.info["game_closed"] = True
                    return
                time.sleep(min(2.0, POLL_S))
            # (not "False": what runs is not this run's to close, for the queue neither)
            self.info["game_closed"] = None
            raise RuntimeError(f"another game of this folder runs, or it can't be told ({pids}): not this run's, left alone")
        for _ in range(4):
            pids = self.pids()
            if pids == []:
                break
            for pid in pids or []:
                night_guard.kill(pid)
            if self.proc is not None:
                self.proc.poll()
            time.sleep(min(2.0, POLL_S))
        pids = self.pids()
        self.info["game_closed"] = pids == []
        if pids != []:
            raise RuntimeError(f"the game could not be closed (processes {pids})")

    def check(self, hours: float) -> None:
        """The night's check over exactly this run; the keeper made one as it stopped, unless it was killed."""
        f = self.rundir / "health-check.json"
        if not (f.is_file() and time.time() - f.stat().st_mtime < STOP_S + SAVE_S + 300):
            import health_check
            health_check.check(round(max(0.1, hours), 2), selftest=False)
        self.info["flags"] = json.loads(f.read_text(encoding="utf-8")).get("flags")

    def deaths(self, since: float) -> int | None:
        import experiment
        n = 0
        for d in self.rundir.glob("forts/*"):
            for r in experiment.journal_rows(d) if d.is_dir() else []:
                if r.get("kind") == "event" and experiment._citizen_death(r.get("event") or {}):
                    try:
                        n += datetime.fromisoformat(r["time"]).timestamp() >= since
                    except (KeyError, TypeError, ValueError):
                        continue
        return n


class CopyRun(Common, SB.Slot):
    """A copy of a save, for hours. `again`: what run.json held of a run that broke off."""

    def __init__(self, job: dict, jobdir: Path, again: dict | None = None):
        SB.Slot.__init__(self, job["slot_dir"], job["game_dir"], job["save"], "long")
        self.job, self.jobdir, self.again = job, jobdir, again
        if again:
            self.run_id, self.rundir = again["run_id"], Path(again["logs"])
            self.info = {"run_id": self.run_id, "logs": str(self.rundir), "taken_up_again": True}

    def ask(self, op, **q):
        if op == "guard":
            return {"ok": True}                      # DF's season saves stay on: they go where the fort's own were
        return SB.Slot.ask(self, op, **q)

    def begin(self) -> None:
        if self.again:
            return self.take_up()
        self.prepare()
        own_backups(self.rundir)
        import scenario_ruler
        from dfhack import read_config
        cfg = {"ruler_mode": "off", **(self.job.get("config") or {}), "night_guard_on": True}      # (the keeper is followed by its marker)
        off = cfg.get("switches_off", read_config().get("switches_off"))
        if isinstance(off, list) and "night_guard_on" in off:
            cfg["switches_off"] = [x for x in off if x != "night_guard_on"]                          # (the slot's own list)
        scenario_ruler.write_settings(self.rundir, {"config": cfg})
        self.info["config"] = cfg
        self.launch()
        self.load()
        self.ready()
        import revive
        fort = self.start_report.get("fort") or {}
        # the reviver knows the copy from the first minute on, not only after the first full cycle
        revive.write_last_fort(str(self.game), self.copy.name, f"{fort.get('world')}#{fort.get('site_id')}", world=fort.get("world"),
                               run=fort.get("fort_run"))
        self.start_keeper()

    def make_copy(self) -> None:
        if night_saves.pending(self.game):
            night_saves.put_back(self.game)
        SB.Slot.make_copy(self)
        write_json(self.jobdir / "run.json", {"run_id": self.run_id, "logs": str(self.rundir), "copy": str(self.copy),
                                              "source": str(self.source), "before": self.before})
        self.info["set_aside"] = night_saves.aside(self.game, self.run_id)
        self.kept = {}                                 # (moved, not copied: put_back answers for them)
        import shutil
        shutil.rmtree(self.rundir / "keep", ignore_errors=True)

    def take_up(self) -> None:
        """After a crash of the PC or of the queue: the same copy, its newest whole save, the same logs."""
        from util import folder_lock
        self.lock = folder_lock(self.slot / "logs")
        if self.lock is None:
            raise Void("a keeper (or another run) is at work in this slot's folder")
        self.borrow()
        os.environ["DFAI_LOG_DIR"] = str(self.rundir)
        own_backups(self.rundir)
        import revive
        self.exe = revive.own_exe()
        self.idle()
        if not (self.rundir / "last-fort.json").is_file() or self.run_id not in [b.name for b in night_saves.pending(self.game)]:
            raise Void("the run that broke off left nothing to go on from")
        self.copy, self.source, self.root = Path(self.again["copy"]), Path(self.again["source"]), self.game / "save"
        self.before = self.again["before"]
        from bridge import Bridge
        self.bridge = Bridge()
        self.rv = revive.Reviver(say, dfhack=self.bridge.df)
        (self.rundir / night_guard.GAVE_UP).unlink(missing_ok=True)
        self.start_keeper()                            # its reviver opens the game and loads the newest whole save

    def keeper_cmd(self) -> list[str]:
        return [sys.executable, "-u", str(THIS), "_keeper", *self.args()]

    def save_roots(self) -> list[Path]:
        return sorted(p for p in self.root.glob("autosave*") if (p / "world.sav").is_file())

    def saves_after(self) -> None:
        if self.copy is None:
            return
        got = night_saves.put_back(self.game)
        self.info["run_saves"], self.info["put_back"] = got["run"], got["back"]
        self.info["source_untouched"] = json.loads(json.dumps(SB.stamps(self.source))) == json.loads(json.dumps(self.before))
        if not self.info["source_untouched"] and not Path(self.source).resolve().is_relative_to(Path(self.game).resolve()):
            # (0.118y) another game's save: this run's game can't write there, that fort was played meanwhile. The run holds.
            self.info["source_note"] = f"the source save was written by its own game meanwhile, not by this run: {self.source}"
            say(self.info["source_note"])
        elif not self.info["source_untouched"]:
            raise RuntimeError(f"THE SOURCE SAVE CHANGED DURING THE RUN: {self.source}")


class FortRun(Common):
    """The fort of the folder itself. Its keeper holds the lock; this only starts it, watches and ends it."""

    pids, idle = SB.Slot.pids, SB.Slot.idle
    copy, real = None, True

    def __init__(self, job: dict, jobdir: Path, again: dict | None = None):
        self.job, self.jobdir, self.again = job, jobdir, again
        self.slot, self.game = Path(job["slot_dir"]).resolve(), Path(job["game_dir"])
        self.rundir, self.proc = self.slot / "logs", None
        self.info = {"logs": str(self.rundir)}

    def begin(self) -> None:
        from bridge import Bridge
        from dfhack import read_config
        from util import folder_lock, own_df_folder, same_path
        if scenario_slot.is_slot(read_config()):
            raise Void("a test slot has no fort of its own: give a save (kind long)")
        if not night_guard.on("night_guard_on"):
            raise Void("night_guard_on is off: a fort's keeper can't be followed through its restarts")
        if (self.slot / "STOP").exists():
            raise Void("a STOP file stands in the fort's folder")
        if self.again and (self.keeper_pid() or self.pids_now()):
            self.attach()                              # (its runner died, the fort did not: watched on)
            if self.keeper_pid() is None:
                self.start_keeper()
            return
        lock = folder_lock(self.rundir)
        if lock is None:
            raise Void("this fort's keeper (or a run) is already at work")
        lock.close()
        import revive
        self.exe = revive.own_exe()
        if not self.exe or not same_path(own_df_folder(), self.game):
            raise Void(f"the folder's df_launch ({self.exe}) is not the .exe of the game folder {self.game}")
        self.idle()
        self.bridge = Bridge()
        self.rv = revive.Reviver(say, dfhack=self.bridge.df)
        if not self.again:
            write_json(self.jobdir / "run.json", {"logs": str(self.rundir)})
        (self.rundir / night_guard.GAVE_UP).unlink(missing_ok=True)      # (an earlier day's word would end this run at once)
        self.start_keeper()

    def attach(self) -> None:
        """The fort of a run whose runner died, as it plays now."""
        import revive
        from bridge import Bridge
        self.exe, self.attached = revive.own_exe(), True
        self.bridge = Bridge()
        self.rv = revive.Reviver(say, dfhack=self.bridge.df)
        self.info["taken_up_again"] = True

    attached = False

    def pids_now(self) -> list[int]:
        import revive
        self.exe = revive.own_exe()
        return self.pids() or []

    def keeper_cmd(self) -> list[str]:
        return [sys.executable, "-u", str(self.slot / "brain" / "keeper.py"), *self.args()]

    def saves_after(self) -> None:
        pass

    def release(self) -> None:
        pass


# --- the run ----------------------------------------------------------------------------------------------

class Long:
    def __init__(self, slot, job: dict, jobdir: Path, again: dict | None = None):
        self.s, self.job, self.jobdir, self.again = slot, job, jobdir, again or {}
        self.first = self.again.get("first_tick")
        self.last = None
        self.starts = 0
        self.drill = None
        if job.get("drill"):
            import night_drill
            off = (job.get("config") or {}).get("switches_off")       # (the job's own list is no config.json yet)
            self.drill = night_drill.Drill(slot, job["drill"], say, off=isinstance(off, list) and "crash_drill_on" in off)

    def keep(self, **more) -> None:
        f = self.jobdir / "run.json"
        self.again = {**(json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}), **more}
        write_json(f, self.again)

    def years(self) -> float:
        return 0.0 if self.first is None or self.last is None else max(0, self.last - self.first) / YEAR

    def over(self) -> tuple[str, str] | None:
        """(outcome, why) when the run is to end now."""
        if (self.jobdir / "stop").exists():
            try:
                word = (self.jobdir / "stop").read_text(encoding="utf-8", errors="replace").strip()
            except OSError:
                word = ""
            return ("broke", word) if word.startswith("no sign of life") else ("done", "asked to stop")
        why = self.s.told()
        if why:
            return "fell" if "fallen" in why else "broke", why
        if self.drill and self.drill.finished:
            bad = [x for x in self.drill.rows if x["outcome"] != "pass"]
            if bad:
                return ("fail" if any(x["outcome"] == "fail" for x in bad) else "void",
                        "the drill is over: " + "; ".join(f"{x['fault']} {x['outcome']}" for x in bad))
            return "done", "the drill is over"
        if self.job.get("years") and self.years() >= self.job["years"]:
            said = f"{self.job['years']:g} game years played"
            return ("void", said + ", the drill is not over") if self.drill else ("done", said)
        if self.job.get("until") and time.time() >= self.job["until"]:        # (0.117: last, a fallen fort is no "time was up")
            if self.last is None:
                return "void", "its time was up before the AI's first cycle"
            return ("void", "its time was up, the drill is not over") if self.drill else ("done", "its time was up")
        return None

    def play(self) -> tuple[str, str]:
        moved, bad = time.monotonic(), 0
        looked = moved
        while True:
            now = time.monotonic()
            if now - looked > JUMP_S:
                moved += now - looked
            looked = now
            try:
                got = self.s.ticks()
                bad = 0
            except OSError:                           # (Windows: a file just being written; not a night's end)
                got, bad = None, bad + 1
                if bad > 60:
                    raise
            if got and got != self.base and got[0] != self.last:      # (not by its time: a clock set back would hide it)
                self.last, moved = got[0], time.monotonic()
                if self.first is None:
                    self.first = got[0]
                    self.keep(first_tick=self.first)
            end = self.over()
            if end:
                return end
            still = time.monotonic() - moved
            if still > (START_S if self.last is None else HANG_S):
                return "broke", f"no new cycle for {still / 60:.0f} minutes"
            if not self.s.keeper_there():
                if self.starts >= KEEPERS_MAX:
                    return "broke", f"the keeper ended {self.starts + 1} times"
                self.starts += 1
                night_guard.alert(f"the keeper of this run was gone: started again ({self.starts})", say, self.s.rundir)
                self.s.start_keeper()
            if self.drill:
                self.drill.tick()
            time.sleep(POLL_S)

    def run(self, end: bool = False) -> dict:
        """`end`: nothing is played: a fort left running by a runner that died is saved and closed."""
        s, began = self.s, time.time()
        try:
            self.base = s.ticks() if isinstance(s, FortRun) else None      # what an earlier run left in the fort's log
        except OSError:
            self.base = None
        out = {"job": self.job, "started": datetime.now().isoformat(timespec="seconds"), "outcome": "void", "why": "", "trouble": []}
        try:
            if end:
                s.attach()
                out["outcome"], out["why"] = "broke", "its runner had died: ended in order by another"
            else:
                if self.drill and self.drill.finished:
                    raise Void("; ".join(f"{x['fault']}: {x['why']}" for x in self.drill.rows) or "crash_drill_on is off: nothing is drilled")
                s.begin()
                out["outcome"], out["why"] = self.play()
        except Void as e:
            out["why"] = str(e)
        except KeyboardInterrupt:
            out["outcome"], out["why"] = "done" if self.first else "void", "stopped by hand"
        except Exception as e:  # noqa: BLE001
            import traceback
            out["why"], out["traceback"] = f"{type(e).__name__}: {e}", traceback.format_exc()
        say(f"Ending: {out['why']}")
        started = getattr(s, "exe", None) is not None and (s.proc is not None or s.proc_keeper is not None or getattr(s, "attached", False))
        steps = [("stopping the keeper", lambda: s.stop_keeper(out["why"])), ("the last save", s.save_or_keep),
                 ("closing the game", s.close), ("the check", lambda: s.check((time.time() - began) / 3600))] if started else []
        for name, step in [*steps, ("the saves", s.saves_after)]:
            if s.info.get("left_open"):
                continue
            if s.info.get("keeper_left"):
                s.info["game_closed"] = False        # (it would open the game again; the queue ends both)
                if name == "closing the game":
                    continue
            if name == "the saves" and started and s.info.get("game_closed") is not True:
                out["trouble"].append("the game still runs: the fort's own autosaves stay aside until it is closed")
                continue
            try:
                step()
            except Exception as e:  # noqa: BLE001
                out["trouble"].append(f"{name}: {type(e).__name__}: {str(e)[:300]}")
                if name == "stopping the keeper":
                    s.info["keeper_left"] = True
                if name == "stopping the keeper" and s.real:
                    s.info["left_open"] = f"its keeper could not be stopped ({str(e)[:160]}): neither saved nor closed under it"
                    night_guard.alert("the night is over, but this fort still runs: " + s.info["left_open"] + ". Needs you.", say, s.rundir)
                if name != "the check" and out["outcome"] == "done":
                    out["outcome"], out["why"] = "broke", f"{out['why']}, but {name} failed"
        try:
            out["deaths"] = s.deaths(began) if self.last is not None else None
        except Exception as e:  # noqa: BLE001
            out["trouble"].append(f"counting the dead: {type(e).__name__}: {e}")
        if s.info.get("save_ok") is False and not s.real and self.last is not None:
            out["trouble"].append(f"its last save failed ({s.info.get('last_save')})")
        if s.info.get("left_open"):
            out["trouble"].append("THE FORT STILL RUNS: " + s.info["left_open"])
            out["outcome"] = "broke" if out["outcome"] == "done" else out["outcome"]
        hours = (time.time() - began) / 3600
        out.update(ended=datetime.now().isoformat(timespec="seconds"), hours=round(hours, 2), years=round(self.years(), 2),
                   keepers_started_again=self.starts, drill=self.drill.rows if self.drill else None)
        if self.last is not None and self.first is not None and hours > 0:
            out["ticks_s"] = round((self.last - self.first) / (hours * 3600), 1)
        f = Path(s.rundir) / "alerts.txt"
        if f.is_file():
            out["alerts"] = [x for x in f.read_text(encoding="utf-8").splitlines()
                             if x[:19] >= f"{datetime.fromtimestamp(began):%Y-%m-%d %H:%M:%S}"][-40:]
        try:
            s.release()
        except OSError:
            pass
        out.update(s.info)
        return out


def play_job(jobdir: Path, end: bool = False) -> dict:
    jobdir = Path(jobdir).resolve()
    job = json.loads((jobdir / "job.json").read_text(encoding="utf-8-sig"))
    why = bad_job(job)
    again = None
    if not why and (jobdir / "run.json").is_file():
        again = json.loads((jobdir / "run.json").read_text(encoding="utf-8"))
    if why:
        out = {"job": job, "outcome": "void", "why": why, "trouble": []}
    else:
        kind = CopyRun if job["kind"] == "long" else FortRun
        out = Long(kind(job, jobdir, again), job, jobdir, again).run(end and job["kind"] == "fort")
        if again and out["outcome"] == "void" and "nothing to go on from" in out["why"]:
            say("Begun afresh: " + out["why"])
            (jobdir / "run.json").unlink()
            out = Long(kind(job, jobdir), job, jobdir).run()
    write_json(jobdir / "result.json", out)
    say(f"{out['outcome'].upper()}: {out['why']}; {out.get('years', 0)} game years" + "".join(f"\nTrouble: {t}" for t in out["trouble"]))
    return out


def main(argv: list[str]) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if argv[:1] == ["_keeper"]:
        return _keeper(argv[1:])
    if argv[:1] == ["_overseer"]:
        return _overseer(argv[1:])
    if len(argv) != 2 or argv[0] not in ("run", "end"):
        print(__doc__)
        return 3
    return {"done": 0, "void": 2}.get(play_job(Path(argv[1]), argv[0] == "end")["outcome"], 1)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
