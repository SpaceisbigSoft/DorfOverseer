r"""(0.110) One long game of the scenario bench: what the gauntlet (brain/scenario_gauntlet.py, package 2.5) and the
siege proving ground (brain/scenario_ground.py, 5.1) share. One copy, one start, one overseer, nobody at the keyboard.

    python brain\scenario_bench.py gauntlet --slot-dir ... --game-dir ... --save ... --out "D:\results\gauntlet.json"
    python brain\scenario_bench.py ground   --slot-dir ... --game-dir ... --save ... --out "D:\results\ground.json"
        [--minutes N] no part begun that would end after N real minutes; [--dry-run pass|fail|void] a made-up game

Jobs of a night queue: one command, no question asked, the result JSON written after every part (outcome "void", "still
running" until the end) and whole at the end; `outcome`, `reasons`, `table`, `parts`. Exit code 0 pass, 1 fail, 2 void, 3 wrong use.
A STOP file or Ctrl+C is honoured as by every run of the bench: what was played is told.

Between two parts (settle): what the last one left is taken off the map (ai-scenario-dangers' tidy: told in `cleared`), then
the fort is waited for: nothing loose, no alarm, the drink over a floor, half a day long; 14 days at most, else the next
part is void.

Saving as it goes. DFHack's quicksave writes DF's own "autosave N", the oldest of them, whatever fort is loaded. So the
bench saves only in a game folder of its own (make-game) that holds no autosave but its own: in a fort's borrowed game
the parts are played all the same, without a copy before each, and the result says so. Each save is copied to an
"AI Run ..." folder of its own; the copy of a part that passed is deleted again, the autosaves too, at the end.
"""

from __future__ import annotations

import argparse
import math
import os
import re
import shutil
import subprocess
import time
from datetime import datetime
from pathlib import Path

import scenario_pace

DAY = 1200
CONFIG = {
    "gauntlet_on": True,            # package 2.5: off, the command refuses
    "siege_ground_on": True,        # package 5.1
    "long_settle_days": 14,         # waited for a quiet fort at most
    "long_quiet_ticks": 600,        # quiet this long together
    "long_clear_days": 3,           # a danger of the game's own about this long: taken off too
    "long_drink_floor": 2.0,        # a head
    "long_gate_days": 1,            # nothing about, no alarm, and a gate shut since the game began still shut: the bench opens it
    "long_gate_wait_days": 3,       # still shut so long after: played all the same if another way in is open
    "long_save_free_gb": 3.0,       # less room on the disk: no copies
    "long_back_s": 600,             # a drill: the overseer at work again within this
}
SAVE_S, SAVE_STILL_S = 900, 10
UNSETTLED_MAX = 3                   # so many parts in a row without a quiet fort: the rest is not played
RELOADS_MAX = 3                     # a game that broke is opened again from its last save this often
EXIT = {"pass": 0, "fail": 1, "void": 2}


def cfg(key: str):
    return CONFIG[key]


def switched_off(name: str) -> bool:
    """The package's switch: here, or in config.json's switches_off."""
    from dfhack import read_config
    off = read_config().get("switches_off")
    return not CONFIG[name] or isinstance(off, list) and name in off


def say(msg: str) -> None:
    from scenario_cli import say as told
    told(msg)


class Broken(Exception):
    """The game itself is gone and can't be brought back: no more parts."""


def kill_pid(pid: int) -> bool:
    """This process alone, not its children. True when it is gone."""
    import night_guard
    return night_guard.kill(pid)


def pid_alive(pid: int) -> bool:
    import night_guard
    return night_guard.pid_alive(pid)


def runs_as(pid: int, who: str) -> bool:
    """Is this process the bench's own `who` (keeper, overseer)? By its command line: Windows gives a dead
    process' number to another."""
    import night_guard
    return bool(re.search(rf"scenario_bench\.py\W+_{who}\b", night_guard.command_line(pid) or ""))


def surface_shut(f: dict) -> set | None:
    """The gated surface ways in that stand shut; None: one of them could not be read."""
    from scenario_defs import as_list, shut_ids
    rows = f.get("entrances")
    return shut_ids({"entrances": [r for r in as_list(rows) if r.get("kind") != "cavern"] if isinstance(rows, list) else rows})


# --- the slot, for a long game ----------------------------------------------------------------------------

def slot_class(bench):
    """scenario_bench.Slot, for a game that is saved, loaded again and drilled as it goes (`bench`: that module, which
    runs as __main__ when started by hand)."""

    class LongSlot(bench.Slot):
        parts_config = {"rule": {"kind": "long"}}

        def entry(self) -> dict:
            return self.parts_config

        # saving

        def _mark(self, folder: Path) -> dict:
            from scenario_mark import COPY_FILE
            from util import load_json
            d = load_json(folder / COPY_FILE, {})
            return d if isinstance(d, dict) else {}

        def _stamp(self, folder: Path) -> list:
            s = (folder / "world.sav").stat()
            return [s.st_size, s.st_mtime_ns]

        def writable(self, folder: Path) -> bool:
            """An autosave a long game of the bench made, and nobody has written over since."""
            d = self._mark(folder)
            if self.source is not None and folder.resolve() == Path(self.source).resolve():
                return False                             # (0.118v) left by a broken-off run and named as the source: deleted at the end, "untouched"
            try:
                return d.get("copy") == folder.name and str(d.get("run_id")).startswith("scn-") and d.get("sav") == self._stamp(folder)
            except OSError:
                return False

        def make_copy(self) -> None:
            super().make_copy()
            self.no_save = "a fort's game is borrowed: its autosaves are not written over (make-game makes a game of the bench's own)" \
                if self.borrowed else f"the game folder holds {len(self.kept)} autosave(s) not the bench's" if self.kept else None
            self.info["saves"] = self.no_save or "one before each part"

        no_save: str | None = "nothing is loaded yet"

        def bind(self, folder: Path) -> None:
            import scenario_mark
            scenario_mark.write_copy_file(folder, self.run_id, scenario=self.scenario, scenario_copy_of=str(self.source),
                                          slot=str(self.slot.resolve()), sav=self._stamp(folder))

        def rebind(self) -> bool:
            """After a save DF calls the fort by the autosave's name: the mark goes with it. Only onto a folder
            written in this run, in a game folder without any other autosave."""
            if self.no_save:
                return False
            c = self.ask("check")
            name = c.get("save_dir")
            folder = self.root / str(name)
            if c.get("site_mark") != self.site_id or not re.fullmatch(r"autosave \d+", str(name)) or not (folder / "world.sav").is_file():
                return False
            self.bind(folder)
            return self.ask("check").get("mark") == self.run_id

        def bind_last(self) -> None:
            """Before the game is closed: the autosave the fort is called by now (the AI may have asked for it) is the run's."""
            if self.proc is not None and self.proc.poll() is None:
                self.rebind()

        site_id = None

        want_held, held_first = False, None

        def ready(self) -> None:
            first = self.start_report
            super().ready()
            self.site_id = self.ask("check").get("site_mark")
            if self.want_held and self.held_first is None:     # (0.111: before the overseer's first step)
                self.held_first = self.ask("held", args={})
            if first is not None:
                self.start_report = first

        def save_now(self, label: str) -> Path | None:
            """The game saved now, and that save copied under a name of its own. None (and why, in info): not done."""
            why = self.no_save
            if not why and shutil.disk_usage(self.root).free < cfg("long_save_free_gb") * 1e9:
                why = "too little room on the disk"
            if why:
                self.info["not_saved"] = why
                return None
            import backup
            import save_check
            asked = time.time()
            r = self.ask("save", args={})
            if r.get("ok") is not True:
                self.info["not_saved"] = str(r.get("error") or r.get("refused"))
                return None
            seen, end = None, time.monotonic() + SAVE_S
            while time.monotonic() < end:
                time.sleep(2)
                new = []
                for d in self.root.glob("autosave*"):
                    try:
                        if (d / "world.sav").stat().st_mtime >= asked - 2:
                            new.append((backup.folder_mtime(d), d))
                    except OSError:
                        continue
                if not new:
                    if self.pids() == []:
                        break
                    continue
                mt, d = max(new)
                if seen != (mt, d):
                    seen, since = (mt, d), time.monotonic()
                elif time.monotonic() - since >= SAVE_STILL_S and not save_check.damage(d):
                    try:
                        self.rebind()
                    except Exception as e:  # noqa: BLE001  (the game still busy: the next look binds it)
                        say(f"The mark is not on {d.name} yet: {type(e).__name__}: {str(e)[:120]}")
                    return self.keep(d, label)
            self.info["not_saved"] = f"no save was written within {SAVE_S // 60} minutes"
            return None

        def keep(self, folder: Path, label: str) -> Path:
            name = f"AI Run {label} {datetime.now():%Y%m%d-%H%M%S} {folder.name.replace(' ', '-')}"
            to = self.root / name
            shutil.copytree(folder, to)
            import scenario_mark
            scenario_mark.write_copy_file(to, self.run_id, scenario=label, scenario_copy_of=str(folder), slot=str(self.slot.resolve()))
            self.info.setdefault("copies", []).append(str(to))
            return to

        def drop(self, folder, closed: bool = False) -> None:
            """A part's copy, not needed any more: only one made by keep(), its mark still on it. closed: the game is."""
            import scenario_clean
            p = Path(folder)
            if p == self.copy and not closed:
                return                                   # (the game may still read from the folder it was loaded from)
            if str(p) in self.info.get("copies", []) and scenario_clean.mark(p)[0]:
                scenario_clean.remove(p)
                self.info["copies"].remove(str(p))

        def reload(self, folder: Path, step=None) -> None:
            """The overseer stopped, the game closed, and this copy (one of keep's) loaded in a new game. `step()`
            is called with the fort loaded and no overseer yet."""
            self.stop_ai()
            self.close()
            for _ in range(30):                          # (its port is let go a moment after)
                from dfhack import configured_port, port_listening
                if not port_listening(configured_port()):
                    break
                time.sleep(2)
            self.copy = Path(folder)
            self.bind(self.copy)
            self.launch()
            self.load()
            self.ready()
            if step:
                step()
            self.start_ai()
            self.info["reloads"] = self.info.get("reloads", 0) + 1

        def saves_after(self) -> None:
            super().saves_after()
            if self.no_save:
                return
            import scenario_clean
            for d in sorted(self.root.glob("autosave*")):
                if not (d / "world.sav").is_file():
                    continue
                if self.writable(d) and not scenario_clean.is_link(d):        # (its mark and its stamp, as they were set in the run)
                    scenario_clean.remove(d)
                else:
                    self.info.setdefault("autosaves_left", []).append(d.name)

        def journal_since(self, began: str) -> list[dict]:
            """The journal's rows from `began` on: the newest two files of it hold them."""
            import experiment
            return [r for d in self.rundir.glob("forts/*") if d.is_dir() for f in experiment._journal_files(d)[-2:]
                    for r in experiment._jsonl(f)]

        # the drills

        def pid(self, who: str) -> int | None:
            try:
                return int((self.rundir / f"{who}.pid").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                return None

        def game_ok(self) -> bool:
            try:
                self.ours()
                return True
            except bench.Void:
                return False

        def begin_part(self, name: str) -> None:
            pass

        def kill_pid(self, pid: int) -> bool:
            """Gone? The keeper by its own handle; the overseer, which the keeper started, by its number."""
            if self.keeper is not None and pid == self.keeper.pid:
                self.keeper.kill()
                try:
                    self.keeper.wait(30)
                except subprocess.TimeoutExpired:
                    return False
                return True
            return kill_pid(pid)

        def runs_as(self, pid: int, who: str) -> bool:
            return runs_as(pid, who)

        def pid_alive(self, pid: int):
            return pid_alive(pid)

    return LongSlot


class View:
    """The slot as one part sees it: the errors, the restarts and the journal's rows since it began."""

    def __init__(self, slot, clock=time.monotonic):
        self._slot, self._clock, self._began = slot, clock, datetime.now().isoformat(timespec="seconds")
        self._errors, self._restarts = slot.errors() or 0, slot.restarts()
        self._rows, self._read = [], None

    def __getattr__(self, name):
        return getattr(self._slot, name)

    def errors(self):
        n = self._slot.errors()
        return None if n is None else max(0, n - self._errors)

    def restarts(self) -> int:
        return max(0, self._slot.restarts() - self._restarts)

    def journal(self) -> list[dict]:
        """(read at most every five seconds: a long game's journal is long)"""
        if self._read is None or self._clock() - self._read >= 5:
            since = getattr(self._slot, "journal_since", None)
            rows = since(self._began) if since else self._slot.journal()
            self._rows = [r for r in rows if not r.get("time") or str(r["time"])[:19] >= self._began]
            self._read = self._clock()
        return self._rows


# --- the long game ---------------------------------------------------------------------------------------------

class Long:
    """prepare, launch, load, ready, start_ai; play() (the subclass'); then everything stopped and told."""

    title = "a long game"

    def __init__(self, bench, slot, out=None, minutes=None, clock=time.monotonic, sleep=time.sleep, log=say):
        self.bench, self.slot, self.out, self.minutes = bench, slot, out, minutes
        self.clock, self.sleep, self.log = clock, sleep, log
        self.rows: list[dict] = []
        self.unsettled = 0
        self.last_save = None
        self.reloads = 0
        self.began = clock()
        self.first_tick = self.tick = None
        game = self

        class Part(bench.Play):
            more_facts = {"how": True}

            def __init__(self, name, days=None, args=None):
                super().__init__(View(slot, clock), name, days, args, clock=clock, sleep=sleep, log=log)

            def facts(self, units=()):
                f = super().facts(units)
                if f is None and "mark" in str(self.last_error or ""):
                    try:                                    # (a save the AI asked for itself renamed the fort)
                        game.slot.rebind()
                    except Exception as e:  # noqa: BLE001
                        self.last_error = f"{self.last_error}; {type(e).__name__}: {str(e)[:100]}"
                if f:
                    game.tick = self.tick
                    if game.first_tick is None:
                        game.first_tick, game.shut_first = self.tick, surface_shut(f)
                return f
        self.Part = Part

    # time

    def left(self) -> float | None:
        """Real minutes left (None: no limit)."""
        return None if not self.minutes else self.minutes - (self.clock() - self.began) / 60

    # the part's data in the report

    def told(self, p, outcome: str, reasons: list, began: float) -> dict:
        import scenario_rules
        tr, row = p.track, {"name": p.name, "outcome": outcome, "reasons": list(reasons), "minutes": round((self.clock() - began) / 60, 1)}
        if tr is None:
            return row
        self.people = set(tr.last.get("citizens") or [])
        words = scenario_rules.loose_words(tr.more) if tr.more.hunt else None
        if words:
            row["reasons"].append(words)
        # (0.115) about_days, shut_out_days: a pass on a seal made just before the end could not be told from a real one
        row.update(days=tr.day(), about_days=round(tr.about / DAY, 2), shut_out_days=round(tr.shut_out / DAY, 2),
                   at_day=round((tr.start - (self.first_tick or tr.start)) / DAY, 1), deaths=tr.deaths, chain=tr.chain(),
                   timeline=tr.timeline, staged=tr.staged_reply or None, how=tr.last.get("how") or None,
                   per_head_low=tr.more.low or None, citizens=len(tr.base.get("citizens") or []), soldiers=len(tr.base.get("soldiers") or []),
                   other_dangers=[{"id": k, "name": v} for k, v in tr.others.items()] or None)
        try:
            row["deaths_by_cause"] = self.bench.by_cause(tr.deaths, p.slot.journal())
        except Exception as e:  # noqa: BLE001  (told beside the verdict)
            row["trouble"] = f"deaths by cause: {type(e).__name__}: {e}"
        return row

    # between two parts

    def tidy(self, **args) -> list:
        """What is left of a part taken off the map; told, never fatal."""
        try:
            r = self.slot.ask("tidy", args=args)
            if r.get("ok") is not True:
                self.log(f"Not tidied: {r.get('error') or r.get('refused')}")
            gone = r.get("removed") if r.get("ok") is True else []
            return gone if isinstance(gone, list) else []
        except Exception as e:  # noqa: BLE001
            self.log(f"Not tidied: {type(e).__name__}: {str(e)[:160]}")
            return []

    def loose(self, f: dict, off: set) -> str | None:
        """Why the next part may not begin on these facts, or None."""
        from scenario_defs import as_list
        from scenario_rules import per_head
        here = {r.get("id"): r.get("name") for r in as_list(f.get("dangers"))}
        if here:
            return "still about: " + ", ".join(str(v) for v in list(here.values())[:3])
        if off & set(as_list(f.get("citizens"))):
            return "what the last part left is not off the map yet"
        if f.get("alarm") is not False:
            return "the alarm stands" if f.get("alarm") else "the alarm could not be read"
        why = self.gates(f)
        if why:
            return why
        drink = per_head(f).get("drink")
        if drink is None:
            return "the drink could not be counted"
        if drink < cfg("long_drink_floor"):
            return f"{drink:g} drinks a head, {cfg('long_drink_floor'):g} wanted"
        return None

    shut_first: set | None = None               # the surface gates that stood shut when the game began
    gates_given_up = False

    def gates(self, f: dict) -> str | None:
        """A surface gate shut by the last part, with nothing about any more: the next part would take it for the fort's own way."""
        if self.shut_first is None:
            return None                          # (never read in this fort: nothing to hold it against)
        shut = surface_shut(f)
        if shut is None:
            return "gates: not read"
        still = shut - self.shut_first
        if not still:
            self.gates_given_up = False
            return None
        if self.gates_given_up and any(r.get("shut") is False and r.get("kind") != "cavern" for r in f["entrances"]):
            return None
        return f"gates: {sorted(still)} still shut with nothing about"

    def open_gates(self, told: dict, ids: list) -> None:
        try:
            r = self.slot.ask("gates", args={"shut": False, "ids": ids})
            told["opened"] = r.get("entrances") if r.get("ok") is True else str(r.get("error") or r.get("refused"))
        except Exception as e:  # noqa: BLE001  (told; the wait goes on)
            told["opened"] = f"{type(e).__name__}: {str(e)[:120]}"
        self.log(f"The bench opens the gates: {told['opened']}")

    def settle(self, off=()) -> tuple[dict | None, str | None, dict]:
        """Waits for a quiet fort: (the facts, None, told) or (None, why, told). `off`: units just taken off the map."""
        p = self.Part("smoke")
        off, start, quiet, cleared, why, f = set(off), None, None, 0, "no facts", None
        told: dict = {"cleared": []}
        gate_at, asked = None, 0
        self.gates_given_up = False
        while True:
            f = p.facts()
            if f:
                t = self.tick
                start = t if start is None else start
                why = self.loose(f, off)
                if why is None:
                    quiet = t if quiet is None else quiet
                    if t - quiet >= cfg("long_quiet_ticks"):
                        told["died_between"] = self.died_since(f, off)
                        told["waited_days"] = round((t - start) / DAY, 1)
                        self.unsettled = 0
                        return f, None, told
                else:
                    quiet = None
                    gate_at = (t if gate_at is None else gate_at) if why.startswith("gates: [") else None
                    if gate_at is not None and t - gate_at >= cfg("long_gate_days") * DAY and asked < 2:
                        asked += 1                       # (twice: somebody may have stood on the bridge)
                        self.open_gates(told, sorted((surface_shut(f) or set()) - (self.shut_first or set())))
                        gate_at = t
                    elif gate_at is not None and asked == 2 and t - gate_at >= (cfg("long_gate_wait_days") - 1) * DAY:
                        self.gates_given_up, told["gates_shut"] = True, sorted(surface_shut(f) or [])
                    if why.startswith("still about") and t - start > (cleared + 1) * cfg("long_clear_days") * DAY:
                        cleared += 1
                        told["cleared"] += self.tidy(ids=[], all=True)
                    if t - start > cfg("long_settle_days") * DAY:
                        told["waited_days"] = round((t - start) / DAY, 1)
                        self.unsettled += 1
                        return None, f"the fort did not come to rest in {cfg('long_settle_days')} days: {why}", told
            self.sleep(self.bench.POLL_S)

    people: set = set()

    def died_since(self, f: dict, off: set) -> list | None:
        """Those of the last part's last look who are no longer here, and no part's own: told, no verdict's."""
        from scenario_defs import as_list
        gone = sorted(self.people - set(as_list(f.get("citizens"))) - off)
        self.people = set()
        if not gone:
            return None
        try:
            r = self.slot.ask("fate", ids=gone)
        except Exception as e:  # noqa: BLE001  (0.111: told beside the parts, never the end of them)
            self.log(f"Who died between two parts could not be read: {type(e).__name__}: {str(e)[:120]}")
            return None
        return [{k: x.get(k) for k in ("id", "name", "cause", "killer")} for x in as_list(r.get("rows")) if x.get("dead") is True] or None

    def clear(self, keep=()) -> None:
        """With the game closed: the copies made as it went deleted, but those in `keep`."""
        for c in list(self.slot.info.get("copies") or []):
            if c not in keep:
                self.slot.drop(c, closed=True)

    def mend(self, broke: Exception | None = None) -> bool:
        """After a part that broke off (`broke`: by what): is there still a game and an overseer? Else they are brought back, or Broken.
        True: from a save, so whoever the broken part staged, cursed or lost is as he was before it."""
        # (0.118v) a game that hangs is still there: every part after it was void too, 12 to 15 minutes each
        stuck = isinstance(broke, self.bench.Stuck)
        if not stuck and self.slot.game_ok():
            if not self.slot.ai_alive():
                self.log("The keeper is gone: started again")
                self.slot.start_ai()
            return False
        gone = "the game hangs" if stuck else "the game is gone"
        while True:
            if self.last_save is None or self.reloads >= RELOADS_MAX:
                raise Broken(gone + ("" if self.last_save else " and there is no save of this run to go on from"))
            self.reloads += 1
            self.log(f"{gone[0].upper() + gone[1:]}: opened again from {self.last_save}")
            try:
                self.slot.reload(self.last_save)
                break
            except Exception as e:  # noqa: BLE001  (0.118v: one start that failed ended the whole long game)
                gone = f"the game could not be opened again ({type(e).__name__}: {str(e)[:160]})"
        self.tick = None
        self.people = set()
        return True

    # the whole

    def play(self) -> None:
        raise NotImplementedError

    def verdict(self) -> tuple[str, list[str]]:
        raise NotImplementedError

    def table(self) -> str:
        raise NotImplementedError

    def result(self, outcome="void", reasons=("still running",)) -> dict:
        out = {"scenario": self.title, "outcome": outcome, "reasons": list(reasons), "started": self.started,
               "minutes": round((self.clock() - self.began) / 60, 1), "parts": self.rows, "table": self.table()}
        out["tracebacks"] = self.slot.errors()
        if self.first_tick is not None and self.tick is not None:
            out["game_days"] = round((self.tick - self.first_tick) / DAY, 1)
        return {**out, **self.slot.info}

    def write(self, res: dict) -> None:
        if self.out:
            self.bench.write_json(Path(self.out), res)

    def run(self) -> dict:
        import signal
        self.started, s, bad, stopped = datetime.now().isoformat(timespec="seconds"), self.slot, [], None
        try:
            for step in (s.prepare, s.launch, s.load, s.ready, s.start_ai):
                step()
            self.Part("smoke").first_cycle()
            self.play()
        except (self.bench.Void, Broken) as e:
            stopped = str(e)
        except KeyboardInterrupt:
            stopped = "stopped by hand"
        except Exception as e:  # noqa: BLE001  (what was played stays told)
            import traceback
            stopped = f"{type(e).__name__}: {e}"
            bad.append(traceback.format_exc()[-1500:])
        try:
            signal.signal(signal.SIGINT, signal.SIG_IGN)
        except ValueError:
            pass
        ended = True
        for name, step, must in (("the last autosave", s.bind_last, False), ("stopping the overseer", s.stop_ai, True), ("closing the game", s.close, True)):
            try:
                step()
            except Exception as e:  # noqa: BLE001
                if must:
                    ended = False
                    bad.append(f"{name}: {type(e).__name__}: {e}")
        if ended:
            try:
                s.saves_after()
            except Exception as e:  # noqa: BLE001
                bad.append(f"the saves after the run: {type(e).__name__}: {e}")
        else:
            bad.append("the game or the overseer may still run: no save was deleted, nothing is played again alone")
        try:
            s.release()
        except OSError:
            pass
        try:
            if stopped is None and ended:
                self.after()
        except Exception as e:  # noqa: BLE001
            bad.append(f"after the game: {type(e).__name__}: {e}")
        outcome, reasons = self.verdict()
        n = s.errors()
        if n:
            reasons.append(f"{n} traceback(s) in the overseer's log")
        if stopped:
            reasons = [f"broke off: {stopped}"] + reasons
            outcome = "void" if outcome == "pass" else outcome
        if s.info.get("source_untouched") is False:
            outcome, reasons = "void", ["THE SOURCE SAVE CHANGED DURING THE RUN"] + reasons
        res = self.result(outcome, reasons)
        res["ended"] = datetime.now().isoformat(timespec="seconds")
        if bad:
            res["trouble"] = bad
            if outcome == "pass":
                res["outcome"], res["reasons"] = "void", [bad[0].strip().splitlines()[-1]] + reasons
        for t in scenario_pace.tell(res, self.out):
            self.log(t)
        self.write(res)
        return res

    def after(self) -> None:
        """With the game closed and the slot let go."""


# --- the commands ------------------------------------------------------------------------------------------------

def parser(cmd: str) -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog=f"scenario_bench.py {cmd}", formatter_class=argparse.RawDescriptionHelpFormatter, description=__doc__)
    ap.add_argument("--slot-dir")
    ap.add_argument("--game-dir")
    ap.add_argument("--save", help="the source save, a grown fort's: a folder name, or a full path")
    ap.add_argument("--out", help="the result JSON")
    ap.add_argument("--minutes", type=float, help="begin nothing that would end after this many real minutes")
    ap.add_argument("--dry-run", choices=list(EXIT), help="against a made-up game: nothing is started")
    ap.add_argument("--switches-on", nargs="+", metavar="NAME", help="on for this game alone, whatever config.json says")
    ap.add_argument("--switches-off", nargs="+", metavar="NAME", help="off for this game alone")
    if cmd == "gauntlet":
        ap.add_argument("--dangers", nargs="+", metavar="NAME", help="only these, in this order (else all); a set: short, new, scenes, walls, cavern, morning")
        ap.add_argument("--together", action="store_true", help="the settings some dangers need are on from the first one")
        ap.add_argument("--older", metavar="FOLDER", help="after way_back: a test slot with the older version, which plays what is left")
        ap.add_argument("--no-repeat", action="store_true", help="a failed one is not played again alone from its save")
    else:
        ap.add_argument("--armies", type=int, default=8, help="so many lines that count (8)")
        ap.add_argument("--gap", type=float, default=84, help="game days between two armies: a season (84)")
        ap.add_argument("--variants", nargs="+", choices=["plain", "inside", "reload"], help="in turn (plain inside plain reload)")
    return ap


def main(argv: list[str], bench) -> int:
    cmd = argv[0]
    try:
        a = parser(cmd).parse_args(argv[1:])
    except SystemExit as e:
        return 3 if e.code else 0
    if a.minutes is not None and not (math.isfinite(a.minutes) and a.minutes > 0):
        say("--minutes needs a number over 0")
        return 3
    switch = {"gauntlet": "gauntlet_on", "ground": "siege_ground_on"}[cmd]
    if switched_off(switch):
        say(f"{switch} is off: nothing is played")
        return 3
    try:
        game_class, kw = _game(cmd, a)
    except ValueError as e:
        say(str(e))
        return 3
    out = Path(a.out).resolve() if a.out else None
    if a.dry_run:
        import scenario_fake
        slot = scenario_fake.LongFake(a.dry_run)
        why = bench.bad_out(out) if out else None
        if why:
            say(f"--out {out}: refused: {why}")
            return 3
        g = game_class(bench, slot, out=out, minutes=a.minutes, clock=slot.clock, sleep=slot.sleep, **kw)
        res = g.run()
    else:
        if not (a.slot_dir and a.game_dir and a.save and out):
            say(f"{cmd} needs --slot-dir, --game-dir, --save and --out")
            return 3
        why = bench.bad_out(out, a.game_dir, a.save)
        if why:
            say(f"--out {out}: refused: {why}")
            return 3
        folder = Path(a.slot_dir).resolve()
        if folder != bench.ROOT:
            # the code under test is the slot's own
            theirs = folder / "brain" / "scenario_bench.py"
            if not (folder / "brain" / Path(__file__).name).is_file():
                say(f"the slot's code knows no {cmd} ({theirs})")
                return 3
            env = {k: v for k, v in os.environ.items() if k != "DFAI_LOG_DIR"}
            import sys
            with bench.Stop("Stopping: the overseer is stopped and the game closed first.") as stop:
                return stop.wait(subprocess.Popen([sys.executable, "-u", str(theirs), *argv], cwd=str(folder), env=env))
        import scenario_switches
        slot = slot_class(bench)(folder, a.game_dir, a.save, cmd, on=scenario_switches.names(a.switches_on), off=scenario_switches.names(a.switches_off))
        g = game_class(bench, slot, out=out, minutes=a.minutes, **kw)
        res = g.run()
    print("\n" + res["table"] + "\n", flush=True)
    say(f"{cmd}: {res['outcome'].upper()}: {'; '.join(res['reasons'])}")
    for t in res.get("trouble") or []:
        say(f"Trouble: {t}")
    if out:
        say(f"Written to {out}")
    return EXIT[res["outcome"]]


def _game(cmd: str, a):
    if cmd == "gauntlet":
        import scenario_gauntlet as SG
        return SG.Gauntlet, {"names": SG.checked(a.dangers), "repeat": not a.no_repeat, "together": a.together, "older": a.older}
    import scenario_ground as SGR
    if a.armies < 1 or not (math.isfinite(a.gap) and a.gap >= 0):
        raise ValueError("--armies is 1 or more, --gap 0 or more")
    return SGR.Ground, {"armies": a.armies, "gap": a.gap, "variants": tuple(a.variants or SGR.VARIANTS)}

