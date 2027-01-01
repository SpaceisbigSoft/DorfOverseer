r"""The scenario bench (f106): one unattended command that plays a staged danger on
a marked copy of a save and writes a verdict.

    python brain\scenario_bench.py list
    python brain\scenario_bench.py run --scenario goblins --slot-dir "D:\DF-AI-B" --game-dir "D:\DF-B" --save region4 --out "D:\results\goblins.json" [--days N] [--args count=3]
    python brain\scenario_bench.py batch --scenarios smoke goblins stranded mood --slot-dir "D:\DF-AI-B" --game-dir "D:\DF-B" --save region4 --out-dir "D:\results" [--days N]
        those scenarios (or: all) one after another in one slot. A void or a fail does
        not stop the rest. Ctrl+C ends the run at work cleanly (its overseer stopped, its
        game closed: a minute or two) and starts no other. A table at the end
    python brain\scenario_bench.py batch --scenario goblins --slots slots.json --out-dir "D:\results"
        one scenario on several slots at once;
        slots.json: [{"slot_dir": ..., "game_dir": ..., "save": ...}, ...]
    python brain\scenario_bench.py clean --game-dir "D:\DF-B" [--delete]
        the copies the runs left in that game's save folder, with their sizes; --delete
        deletes them for good (nothing but the bench's own marked copies, and nothing
        while that game runs)
    python brain\scenario_bench.py batch --scenarios all --minutes 90 --slot-dir ... --game-dir ... --save ... --out-dir ...
        no scenario is started that by its estimate (see list) would end after 90 real
        minutes: it is told as skipped, and a shorter one after it may still fit
    python brain\scenario_bench.py firsts --slot-dir ... --game-dir ... --save "autosave 3" --out-dir ...
        the built features never seen working in a game (brain/scenario_firsts.py; not in `all`)
    python brain\scenario_bench.py batch --scenarios own_order do_now irritation birds leash --slot-dir ... --game-dir ... --save (a grown fort's) --out-dir ...
        five open questions, three of them without the overseer (brain/scenario_orders.py; not in `all`)
    python brain\scenario_bench.py compare "D:\old\1-grow.json" "D:\new\1-grow.json" [--out "D:\results\compare.json"]
        two results' numbers side by side (two versions on the same save)
        with ruler_off.json and ruler_scripted.json (or ruler_live.json): the pair, and what was lost with the ruler
    python brain\scenario_bench.py run --scenario ruler_live --spend-tokens --slot-dir ... --game-dir ... --save ... --out ...
        the one scenario that spends subscription tokens; refused without --spend-tokens, and left out of `all`
    python brain\scenario_bench.py make-slot --from "C:\...\DF-AI-D"
        this folder (a fresh checkout) made a test slot on a resting fort's game (brain/scenario_slot.py)
    python brain\scenario_bench.py dry-run --scenario goblins [--play pass|fail|void]
        the whole run against a made-up game (brain/scenario_fake.py): nothing is started

    python brain\scenario_bench.py gauntlet --slot-dir ... --game-dir ... --save ... --out "D:\results\gauntlet.json" [--minutes 240]
        nineteen dangers and two crash drills one after another in ONE game (brain/scenario_gauntlet.py)
    python brain\scenario_bench.py ground --slot-dir ... --game-dir ... --save ... --out "D:\results\ground.json" [--armies 8]
        army after army of DF's own through years on one copy of a grown fort (brain/scenario_ground.py)
    python brain\scenario_bench.py make-game --from "C:\...\DF-AI-D" --to "D:\DF-Bench" --port 5090
        a game folder of the bench's own (no fort's autosaves in it): only there the two above can save as they go

In PowerShell: quotes round a path with spaces, no backslash before the closing
quote; --args as name=value,name=value (PowerShell drops the quotes of JSON).

A run: the source save copied under a new name ("AI Run <scenario> ..."); the
slot's own game started (config.json's df_launch) and the copy loaded; the
bridge's version checked, the copy marked with a run id, DF's autosave turned
off in that game's memory; the real keeper and overseer started, at their own
pace; the danger staged at its moment (lua/ai-feat-scenario.lua, which refuses
an unmarked fort itself); the facts followed until the rule or the deadline
decides (brain/scenario_defs.py). Then the overseer is stopped, the one game
this run started is closed without saving, and the JSON is written.

What it never does: load or write the source save, act beside a running keeper
(it holds the slot's keeper.lock) or a running game of that slot, close a game
it did not start, pass without evidence. The run's own logs (journal, memory,
last-fort.json, pin) go to <slot>/logs/scenario-runs/<run id>/, so the slot's
real fort is not disturbed. No save but its own copy is ever written: the save
folder must be the game's own (a portable copy's, shared with no other game), and
should DF write over an "autosave N" all the same, the run is void, says so, and
leaves the copy it took first in that folder's keep/ for you to put back.

Exit code: 0 pass, 1 fail, 2 void, 3 wrong use.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import secrets
import shutil
import signal
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
THIS = Path(__file__).resolve()
sys.path.insert(0, str(HERE))

import scenario_dangers  # noqa: E402
import scenario_firsts  # noqa: E402
import scenario_orders  # noqa: E402
import scenario_pace  # noqa: E402
import scenario_probe  # noqa: E402
import scenario_probe_trade  # noqa: E402
import scenario_probe_ground  # noqa: E402
import scenario_works  # noqa: E402
import scenario_rules  # noqa: E402
import scenario_ruler  # noqa: E402
import scenario_hatch  # noqa: E402
import scenario_lane  # noqa: E402
import scenario_caverns  # noqa: E402
import scenario_scenes  # noqa: E402
import scenario_thrower  # noqa: E402
import scenario_waited  # noqa: E402
import scenario_archers  # noqa: E402
import scenario_brook  # noqa: E402
import scenario_dry  # noqa: E402
import scenario_short  # noqa: E402
import scenario_stair  # noqa: E402
import scenario_fetch  # noqa: E402
import scenario_slot  # noqa: E402
import scenario_staging  # noqa: E402
import scenario_switches  # noqa: E402
import scenario_tail  # noqa: E402
import scenario_times  # noqa: E402
from scenario_cli import (BATCH_HELP, CLEAN_HELP, EXIT, Stop, bad_out, parse_args, result_row, say,  # noqa: E402
                          table)
from scenario_defs import BITTEN_DAYS, DAY, SCENARIOS, Track, abs_tick, as_list, judge  # noqa: E402

POLL_S = 3.0
UP_S = 300                 # the game at its title screen within this
OURS_AGAIN_S = 5      # between two looks at whose game answers, while that can't be told
LOAD_S = 900               # the copy loaded within this
FIRST_CYCLE_S = 600        # the overseer's first cycle within this
STAND_S = 720              # the date not moving this long: no evidence. (0.118f: 420 was over before the overseer leaves a meeting nobody
                           # can answer, overseer_loop.MEETING_CLOSE_S, 600)
BLIND_S = 240              # no facts for this long: no evidence
BLIND_LIVE_S = 900         # ... while the very process this run started still lives (four games side by side; a save took up to ten minutes)
IDLE_DAYS, IDLE_S = 20, 900     # (0.118f) so many game days, and real seconds, without one cycle of the overseer: nobody plays that fort.
                                # (seen in 24 runs of a year or two: 1.3 days and 41 s at most; its keeper replaces one that hangs in 600 s)
STOP_S = 90                # the keeper stops by itself within this
STOP_RUN = "stop-run"      # (0.110) a file in the run's folder: the run ends as by Ctrl+C
CLOSE_S = 120
CRASH_KEEP = 2_000_000       # (0.118) the last bytes kept of each file a crashed game left
WORKS_S = 60               # an answer of the works bench within this
ELSEWHERE_DAYS = 40        # (0.115) what the bench itself ordered at another place: no longer waited for
PHASE_DAYS = 28            # a moon: the longest wait for its phase
RUN_CONFIG = "scenario-config.json"
REFUSED_DAYS = 21              # (0.117) a place looked for in vain is looked for again after 28 days (REFUSED_RETRY, lua): one refused in the last week is given up
SEASON_DAYS, SPRING_TRIES_DAYS = 200, 14      # (0.118y) the longest wait for a season the scene can be staged in, and for what is in the way after it
STAGE_TRIES_DAYS = 3       # a refused staging (another danger about) is tried again this long


class Void(Exception):
    """The run can't give a verdict; the words say why."""


class Stuck(Void):
    """(0.118v) The game itself says nothing any more, or its date stands: a long game that plays on in it plays nothing."""


class Failed(Void):
    """(0.112) What the AI had to build before the danger never came to be, and that is the finding."""
    outcome = "fail"


def write_json(path: Path, data: dict) -> None:
    from dfhack import write_atomic
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(path, json.dumps(data, indent=1, ensure_ascii=False))


def stamps(folder: Path) -> dict:
    """{relative path: [size, mtime_ns]} of a save, to see it wasn't touched."""
    return {str(p.relative_to(folder)): [p.stat().st_size, p.stat().st_mtime_ns]
            for p in sorted(folder.rglob("*")) if p.is_file()}


def md5(path: Path) -> str:
    h = hashlib.md5()
    with Path(path).open("rb") as f:
        for part in iter(lambda: f.read(1 << 20), b""):
            h.update(part)
    return h.hexdigest()


def copy_name(scenario: str, source: str, now: datetime) -> str:
    src = re.sub(r"[^A-Za-z0-9_-]+", "-", source).strip("-")[:24] or "save"
    return f"AI Run {scenario} {now:%Y%m%d-%H%M%S} {src}"


# --- one slot, for real -----------------------------------------------------------

class Slot:
    """The slot's saves, game and overseer. Imports the brain's modules only
    once DFAI_LOG_DIR points at the run's own folder (several read it on import)."""

    def __init__(self, slot_dir, game_dir, save: str, scenario: str, now: datetime | None = None,
                 spend: bool = False, on=(), off=()):
        self.on, self.off = list(on), list(off)      # (0.111) this run's own switches (brain/scenario_switches.py)
        self.spend = spend                       # (0.109) may ruler_live call the real model?
        self.slot, self.game, self.save, self.scenario = Path(slot_dir), Path(game_dir), save, scenario
        self.now = now or datetime.now()
        self.run_id = f"scn-{self.now:%Y%m%d%H%M%S}-{secrets.token_hex(2)}"
        self.rundir = self.slot / "logs" / "scenario-runs" / self.run_id
        self.info: dict = {"run_id": self.run_id, "logs": str(self.rundir)}
        self.fort_lock = None                    # (0.109) a test slot: the lock of the fort whose game it borrows
        self.lock = self.bridge = self.copy = self.source = self.start_report = None
        self.exe = self.proc = self.keeper = None
        self.kept: dict[str, dict] = {}
        self.tails, self.counted = {}, {}

    def entry(self) -> dict:
        """The scenario's own data; (0.110) a long game (brain/scenario_long.py) has its own."""
        return SCENARIOS.get(self.scenario) or {}          # (a long run of the night, a probe: no scenario of the bench)

    def writable(self, folder: Path) -> bool:
        """(0.110) May DF write over this "autosave N"? Never here (a long game in a game folder of its own: yes)."""
        return False

    # the saves

    def prepare(self) -> None:
        if not (self.slot / "config.json").is_file():
            raise Void(f"no config.json in the slot folder {self.slot}")
        if (self.slot / "STOP").exists():
            raise Void("a STOP file stands in the slot's folder: the overseer would only watch")
        from util import folder_lock, own_df_folder, same_path
        self.lock = folder_lock(self.slot / "logs")
        if self.lock is None:
            raise Void("a keeper (or another run) is already at work in this slot's folder")
        self.borrow()
        self.rundir.mkdir(parents=True)
        os.environ["DFAI_LOG_DIR"] = str(self.rundir)
        learned = self.slot / "logs" / "player-memory.json"
        if learned.is_file():
            shutil.copy2(learned, self.rundir / learned.name)      # what the AI has learned: as in a real run
        import revive
        self.exe = revive.own_exe()
        if not self.exe or not same_path(own_df_folder(), self.game):
            raise Void(f"the slot's df_launch ({self.exe}) is not the .exe of the game folder {self.game}")
        self.idle()
        self.known_switches()
        self.make_copy()

    def known_switches(self) -> None:
        config = self.entry().get("config") or {}
        bad = scenario_switches.unknown(self.on, self.off, config) if self.on or self.off or config else []
        if bad:
            raise Void(f"the AI has no such switch or setting: {', '.join(bad)}: the run would test nothing")

    def borrow(self) -> None:
        """(0.109) Whose lua the game loads: this slot's own; or, in a test slot (brain/scenario_slot.py),
        a fort's: its keeper's lock is held, and launch() points the running game here."""
        from dfhack import read_config
        from util import folder_lock, same_path
        fort = scenario_slot.fort_folder(self.game)
        self.borrowed = scenario_slot.is_slot(read_config())
        if not self.borrowed:
            if fort is not None and not same_path(fort, self.slot.resolve()):
                raise Void(f"the game loads the lua of {fort}, not of this slot (its script-paths.txt): make this "
                           "folder a test slot (make-slot --help)")
            return
        if fort is None or same_path(fort, self.slot.resolve()) or not (fort / "logs").is_dir():
            raise Void(f"a test slot borrows a fort's game, and {self.game}'s script-paths.txt names none ({fort})")
        self.fort_lock = folder_lock(fort / "logs")
        if self.fort_lock is None:
            raise Void(f"the fort's own keeper (or a run) is at work in {fort}: its game is not borrowed")
        self.info["borrowed_from"] = str(fort)

    borrowed = False

    def own_lua(self, look) -> None:
        """(0.109) A test slot: the game's DFHack uses this folder's lua (`look`: point it there, or check), or Void."""
        if self.borrowed:
            why = look(self.bridge.df, self.slot.resolve() / "lua")
            if why:
                raise Void(why)
            self.info["lua"] = str(self.slot.resolve() / "lua")

    def pids(self) -> list[int] | None:
        import revive
        return revive._exe_pids(self.exe, subprocess.run)

    def idle(self) -> None:
        """The slot's game must be closed: a run never takes over a game."""
        from dfhack import configured_port, port_listening
        for look in range(6):
            pids = self.pids()                   # (0.117: as in ours(): the last part's game just closing can't be read for a moment)
            if pids is not None or look == 5:
                break
            time.sleep(OURS_AGAIN_S)
        if pids is None:
            raise Void("whether the slot's game is running can't be told: not started")
        if pids:
            raise Void("the slot's game is already running: close it first (this run closes only its own game)")
        port = configured_port()
        if not port:
            raise Void('the slot\'s config.json has no "dfhack_port": its game can\'t be told from the others')
        if port_listening(port):
            raise Void(f"another game answers on this slot's port {port}")

    def make_copy(self) -> None:
        import backup
        import save_check
        from dfhack import save_root
        root = save_root(self.game)
        if root is None or root.resolve() != (self.game / "save").resolve():
            raise Void(f"the game's saves are not in its own folder ({root}): other games may share them, so nothing "
                       "is played there (a portable copy, prefs/portable.txt, is needed)")
        src = Path(self.save)
        if not (src.is_absolute() and src.is_dir()):
            src = (save_root(self.game, self.save) or root) / self.save
        if not (src / "world.sav").is_file():
            raise Void(f"no save at {src}")
        why = save_check.damage(src)
        if why:
            raise Void(f"the source save is damaged: {why}")
        name = copy_name(self.scenario, src.name, self.now)
        if not backup.safe_save_dir(name) or (root / name).exists():
            raise Void(f"the copy's name can't be used: {name}")
        self.source, self.root = src, root
        self.before = stamps(src)
        self.info.update(source=str(src), source_md5=md5(src / "world.sav"), copy=str(root / name))
        for d in sorted(root.glob("autosave*")):       # DF writes seasons over these, whatever it has loaded
            if (d / "world.sav").is_file() and not self.writable(d):
                shutil.copytree(d, self.rundir / "keep" / d.name)
                self.kept[d.name] = stamps(d)
        say(f"Copying {src} to {root / name}")
        (root / name).mkdir()                    # (an error if it is there: what follows is this run's own)
        self.copy = root / name
        try:
            shutil.copytree(src, self.copy, dirs_exist_ok=True)
            if md5(self.copy / "world.sav") != self.info["source_md5"]:
                raise Void("the copy differs from the source save")
            if stamps(src) != self.before:
                raise Void("the source save was written while it was copied (its own game is running?)")
            import scenario_mark
            scenario_mark.write_copy_file(self.copy, self.run_id, scenario_copy_of=str(src), scenario=self.scenario,
                                          slot=str(self.slot.resolve()))
        except BaseException:                    # (Ctrl+C too)
            # a copy half made carries no mark: `clean` would never touch it
            shutil.rmtree(self.copy, ignore_errors=True)
            raise

    def saves_after(self) -> None:
        """With the game closed: were the source and the player's autosaves left as they were?
        Looks only: a real save is never moved or written here."""
        if self.proc is not None and self.info.get("game_closed") is not True:
            raise RuntimeError("the game is still running: its saves are left as they are"
                               + (f"; copies of the autosaves are in {self.rundir / 'keep'}" if self.kept else ""))
        if self.source is not None:
            self.info["source_untouched"] = stamps(self.source) == self.before
        for name, before in self.kept.items():
            d = self.root / name
            if d.is_dir() and stamps(d) == before:
                continue
            self.info.setdefault("autosaves_changed", []).append(name)
        if self.info.get("autosaves_changed"):
            raise RuntimeError(f"changed during the run: {self.info['autosaves_changed']}; as they were before: "
                               f"{self.rundir / 'keep'}")
        shutil.rmtree(self.rundir / "keep", ignore_errors=True)       # this run's own copies

    # the game

    def launch(self) -> None:
        import revive
        from bridge import Bridge
        from dfhack import configured_port, port_env
        say(f"Starting {self.exe}")
        self.launched_at = time.time() - 2
        self.proc = subprocess.Popen([self.exe], cwd=str(Path(self.exe).parent), env=port_env(configured_port()),
                                     creationflags=getattr(subprocess, "DETACHED_PROCESS", 0))
        self.bridge = Bridge()
        self.rv = revive.Reviver(say, dfhack=self.bridge.df)
        end = time.monotonic() + UP_S
        while True:
            state = self.rv.probe()
            if state == "title":
                break
            if state in ("foreign", "world"):
                raise Void(f"the game on this slot's port is not the one just started ({state})")
            if time.monotonic() > end:
                raise Void(f"the game did not reach its title screen in {UP_S} s ({state})")
            time.sleep(3)
        self.ours()
        self.own_lua(scenario_slot.point)

    def listener(self) -> int | None:
        """The process listening on the slot's DFHack port (None: can't tell)."""
        import revive
        from dfhack import configured_port
        try:
            out = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True, timeout=30).stdout
        except (OSError, subprocess.SubprocessError):
            return None
        return revive._listening_pid(configured_port(), out or "")

    def ours(self) -> None:
        """The game that answers is the very process this run started, or Void."""
        if self.proc is None or self.proc.poll() is not None:
            raise Void("the game this run started has ended: whatever runs now is not this run's, and is left alone")
        for look in range(6):
            # (0.109.1) "can't tell" (None) is no answer yet: another slot's game that starts or closes can't be read for a moment
            pids, at_port = self.pids(), self.listener()
            if pids is not None and at_port is not None or look == 5 or self.proc.poll() is not None:
                break
            time.sleep(OURS_AGAIN_S)
        if pids is None and at_port == self.proc.pid and self.proc.poll() is None:
            pids = [self.proc.pid]               # (0.118) another place's game hangs unreadable: ours lives by its own handle and has the port
        if pids != [self.proc.pid] or at_port != self.proc.pid:
            raise Void(f"the game answering (process {at_port}; running: {pids}) is not the one this run started "
                       f"({self.proc.pid}): nothing is loaded or staged in it")

    def load(self) -> None:
        from dfhack import DFHackError, GameNotRunning
        name, tries, asked = self.copy.name, 0, False
        end = time.monotonic() + LOAD_S
        while time.monotonic() < end:
            time.sleep(3)
            try:
                if not asked:
                    if tries >= 4:
                        raise Void(f"the title screen would not load the copy: {self.info.get('load')}")
                    tries += 1
                    self.ours()
                    r = self.bridge.df.run_json("ai-title", "load", name)
                    self.info["load"] = r.get("error") or "started"
                    asked = r.get("ok") is True
                    continue
                state = self.rv.probe()
                c = self.ask("check") if state == "world" else {}
                if c.get("loaded") is True:
                    if c.get("save_dir") != name:
                        raise Void(f"the game loaded '{c.get('save_dir')}', not the copy '{name}'")
                    if self.bridge.status().get("in_fort"):
                        self.info["load"] = "loaded"
                        return
                elif state == "title":
                    kind, step = self.rv._title_progress(name)
                    if kind == "stalled":
                        self.info["load"], asked = step, False
                elif state == "down" and self.pids() == []:
                    raise Void("the game closed while it loaded the copy")
            except GameNotRunning as e:
                if self.pids() == []:
                    raise Void("the game closed while it loaded the copy") from e
            except DFHackError as e:              # (busy loading: no answer for a while)
                self.info["load"] = str(e)[:200]
        raise Void(f"the copy did not load in {LOAD_S} s ({self.info.get('load')})")

    def ask(self, op: str, **q) -> dict:
        # (0.117) a water or magma work's place is tried on paper for up to 12 s in the game: at the ten seconds of any other
        # question it was no answer, and the pool already in the rock
        more = {"timeout": WORKS_S} if op in ("works", "short_siege", "fetch") else {}      # ((0.119) ninety goblins armed in one frame; n5: an arm of the cavern looked for)
        return self.bridge.df.run_json("ai-feat-scenario", json.dumps(
            {"op": op, "run": self.run_id, **q}, separators=(",", ":")), **more)

    def ready(self) -> None:
        """Versions on both sides, the mark, DF's autosave off."""
        from expected_bridge import EXPECTED_BRIDGE_VERSION as want
        from util import same_path
        self.ours()
        self.own_lua(scenario_slot.check)
        info = self.bridge.handshake()
        if info.get("bridge_version") != want:
            raise Void(f"the game runs ai-bridge {info.get('bridge_version')}, this code expects {want}")
        c = self.ask("check")
        if c.get("version") != want:
            raise Void(f"ai-feat-scenario.lua is {c.get('version')}, this code expects {want}")
        state = self.bridge.state(include_units=False)
        if state.get("_bridge_stale"):
            raise Void(state["_bridge_stale"])
        fort = state.get("fort") if isinstance(state.get("fort"), dict) else {}
        if fort.get("save_dir") != self.copy.name or c.get("save_dir") != self.copy.name:
            raise Void(f"the fort loaded is '{fort.get('save_dir')}', not the copy")
        if not same_path(c.get("df_path"), self.game):
            raise Void(f"the game answering runs from {c.get('df_path')}, not {self.game}")
        if self.bridge.status().get("halted") is not False:
            raise Void("the AI is halted in this save (or its switch can't be read)")
        if not c.get("site_mark"):                 # (a copy of a marked copy carries one; the folder's file decides)
            self.bridge.act({"type": "mark_run", "run_id": self.run_id})
        c = self.ask("check")
        if c.get("mark") != self.run_id or c.get("refused"):
            raise Void(f"the copy does not carry the mark: {c.get('refused')}")
        g = self.ask("guard")
        if g.get("ok") is not True:
            raise Void(f"DF's autosave could not be turned off: {g.get('error')}")
        self.start_report = state
        self.info.update(mark=self.run_id, bridge_version=want, dfhack_version=info.get("dfhack_version"),
                         start_date=state.get("date"), world=fort.get("world"),
                         population=(state.get("dwarves") or {}).get("total"))

    def close(self) -> None:
        """The process this run started, by its own handle; never one found by name, path or port."""
        if self.proc is None:
            return
        if self.proc.poll() is not None:
            self.keep_crash()
        else:
            self.proc.kill()
            self.proc.wait(CLOSE_S)                 # (TimeoutExpired: told, and the run is void)
        self.info["game_closed"] = self.proc.poll() is not None
        try:                                        # (0.119) how fast this one process ran
            now = datetime.now().isoformat(timespec="seconds")
            p = scenario_pace.of_process(self.rundir, datetime.fromtimestamp(getattr(self, "launched_at", 0)).isoformat(timespec="seconds"), now)
            if p and p["from"] not in [x["from"] for x in self.info.get("processes") or []]:       # (closed twice: told once)
                self.info.setdefault("processes", []).append(p)
        except Exception as e:  # noqa: BLE001
            self.info["processes_unread"] = f"{type(e).__name__}: {e}"[:200]
        others = self.pids()
        if others:
            self.info["left_running"] = others      # not this run's: only named

    def keep_crash(self) -> None:
        """(0.118) The game ended by itself: what it wrote of that goes to the run's folder before the next start of this
        copy empties stderr.log, where DFHack puts the Lua lines that ran (27 Dec: two crashes, both lost that way)."""
        self.info["game_died"] = self.proc.poll()
        try:
            home, out = Path(self.exe).parent, self.rundir / "game-crash"
            since = getattr(self, "launched_at", 0)
            found = [home / n for n in ("stderr.log", "stdout.log", "errorlog.txt", "crashlog.txt")]
            found += sorted((home / "crashlogs").glob("*")) if (home / "crashlogs").is_dir() else []
            kept = []
            for f in found:
                try:                                    # (0.118o: one that can't be read costs none of the others)
                    if f.is_file() and f.stat().st_mtime >= since:
                        out.mkdir(parents=True, exist_ok=True)
                        with f.open("rb") as src:       # (its end alone is read: a dump may be larger than the memory)
                            src.seek(max(0, f.stat().st_size - CRASH_KEEP))
                            (out / f.name).write_bytes(src.read(CRASH_KEEP))
                        kept.append(f.name)
                except OSError as e:
                    self.info.setdefault("crash_unread", []).append(f"{f.name}: {e}"[:200])
            self.info["crash_files"] = kept
        except OSError as e:
            self.info["crash_files"] = f"not kept: {e}"

    # the overseer

    def ruler_settings(self) -> None:
        """(0.109) The run's own ruler_... keys, for the overseer it starts; config.json is only read."""
        from dfhack import read_config
        if scenario_ruler.spends(self.scenario) and not self.spend:
            raise Void(f"{self.scenario} spends subscription tokens: not started without --spend-tokens")
        d = scenario_ruler.settings(self.entry(), self.rundir, self.slot.resolve().name, read_config())
        self.info["ruler_config"] = d["config"] or None
        plan, over = scenario_switches.settings(self.entry().get("config"), self.on, self.off, read_config())
        d["config"] = {**d["config"], **over}
        scenario_ruler.write_settings(self.rundir, d)
        write_json(self.rundir / RUN_CONFIG, plan)      # for this run's overseer alone (run_config)
        self.info["switches"] = scenario_switches.told(plan, over)

    def ruler(self) -> dict:
        return scenario_ruler.read(self.rundir, self.journal())

    def first(self) -> dict:
        return scenario_firsts.read(self.rundir)

    def first_bundle(self) -> dict:
        return scenario_firsts.bundle(self.rundir, SCENARIOS[self.scenario]["rule"]["feature"], self.journal())

    solo = False                                 # (0.109.1) this run has no overseer: nothing to be alive

    def start_ai(self) -> None:
        self.solo = self.entry().get("solo") is True
        if self.solo:
            return
        self.ruler_settings()
        scenario_firsts.write_settings(self.rundir, self.scenario)
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        self.console = (self.rundir / "keeper-console.txt").open("a", encoding="utf-8")      # (0.110: may be started again)
        self.keeper = subprocess.Popen([sys.executable, "-u", str(THIS), "_keeper"], cwd=str(ROOT),
                                       stdin=subprocess.DEVNULL, stdout=self.console, stderr=subprocess.STDOUT,
                                       creationflags=flags, start_new_session=os.name != "nt")

    def ai_alive(self) -> bool:
        return self.solo or self.keeper is not None and self.keeper.poll() is None

    def stop_ai(self) -> None:
        self.solo = False
        if self.keeper is None:
            return
        try:
            if self.ai_alive():
                try:
                    (self.rundir / "keeper-stop").write_text("the scenario bench: the run is over\n", encoding="utf-8")
                    self.keeper.wait(STOP_S)
                except OSError as e:             # (0.118f: a full disk left keeper and overseer running into the next run)
                    self.info["keeper_stop_unwritten"] = str(e)[:200]
                    self.end_keeper()
                except subprocess.TimeoutExpired:
                    self.end_keeper()
        except Exception as e:
            self.info["keeper_left"] = f"{type(e).__name__}: {e}"[:200]
            raise
        finally:                                 # (0.118p: a keeper that could not be ended kept its overseer from being ended)
            self.console.close()
            self.end_overseer()

    def end_keeper(self) -> None:
        self.info["keeper_killed"] = True
        if os.name == "nt":            # with the overseer under it
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(self.keeper.pid)], capture_output=True, timeout=30)
        else:
            os.killpg(self.keeper.pid, 9)
        self.keeper.wait(30)

    def end_overseer(self) -> None:
        """(0.118f) A keeper that died by itself leaves its overseer: it would act on the next run's fort, through the same port.
        The one this run's own keeper wrote down (logs/overseer-child.json in the run's folder), and no other."""
        import night_guard
        pid = night_guard.marked("overseer-child.json", self.rundir)
        line = night_guard.command_line(pid) if pid else None
        if not pid or line and not re.search(r"scenario_bench\.py\W+_overseer\b", line):
            return
        self.info["overseer_left"] = pid
        if not night_guard.kill(pid, tree=True):
            raise RuntimeError(f"the overseer (process {pid}) outlived its keeper and could not be ended")

    def cycles(self) -> int:
        """Rows the overseer wrote, one a full cycle (perf.jsonl alone: the journal's
        rows counted before it exists made the difference negative, 23 Dec)."""
        for f in self.rundir.glob("forts/*/perf.jsonl"):
            self.count(f)
        return sum(n for f, n in self.counted.items() if f.name == "perf.jsonl")

    def count(self, path: Path, word: bytes = b"") -> int:
        """(0.118f) The lines (with `word`) of a log so far, its renamed older part too; only what is new is read."""
        t = self.tails.setdefault(path, scenario_tail.Tail(path))
        self.counted[path] = self.counted.get(path, 0) + sum(1 for x in t.lines() if word in x)
        return self.counted[path]

    def cycle_ticks(self) -> list[int]:
        """(0.109.1) The game's date at each full cycle of the overseer."""
        from perf import read_rows
        return [r["tick"] for f in self.rundir.glob("forts/*/perf.jsonl") for r in read_rows(f)
                if isinstance(r, dict) and type(r.get("tick")) is int]

    def errors(self) -> int | None:
        """Tracebacks in the run's overseer-errors.log, renamed or not (none: no such file)."""
        try:
            return self.count(self.rundir / "overseer-errors.log", b"Traceback")
        except OSError:
            return None

    def restarts(self) -> int:
        try:
            m = re.search(r"^restarts: (\d+)", (self.rundir / "unattended-status.txt").read_text(encoding="utf-8"), re.M)
            return int(m.group(1)) if m else 0
        except OSError:
            return 0

    def journal(self) -> list[dict]:
        import experiment
        return [r for d in self.rundir.glob("forts/*") if d.is_dir() for r in experiment.journal_rows(d)]

    def report(self) -> dict:
        """The full report now. Only with the overseer stopped: both would write the one file."""
        if self.ai_alive():
            raise RuntimeError("the overseer still runs")
        return self.bridge.state(include_units=False)

    def release(self) -> None:
        for lock in (self.lock, self.fort_lock):
            if lock is not None:
                lock.close()
        self.lock = self.fort_lock = None


# --- the run -----------------------------------------------------------------------

def by_cause(deaths: list[dict], rows: list[dict]) -> dict:
    """The citizens' deaths by class (brain/experiment.py's own), from the
    journal's death event; DF's bare cause for one the journal doesn't have."""
    import experiment
    beasts = experiment.beast_sightings(rows)
    told = {}
    for r in rows:
        ev = r.get("event") or {}
        if r.get("kind") == "event" and experiment._citizen_death(ev):
            told.setdefault(ev.get("unit_id"), (ev, experiment._time(r.get("time"))))
    out: dict[str, int] = {}
    for d in deaths:
        ev, at = told.get(d["id"], (None, None))
        d["class"] = experiment.death_class(ev, beasts, at) if ev else f"not in the journal: {d.get('cause') or 'unknown'}"
        out[d["class"]] = out.get(d["class"], 0) + 1
    return out


def no_place(f: dict, when: dict, gone: float) -> str:
    """(0.117) Why what the scene waits for can't be built in its days: the AI looked for a place in this wait, or in the week before,
    and found none, or looks again only after it. "" while it may be. (Forts C and F have had no cavern way since 251.)"""
    key = when.get("ready")
    for k in (key, *(("cavern_way",) if key in ("choke", "drop") else ())):
        d = f.get(k)
        if isinstance(d, dict) and d.get("state") == "spoilt":
            return f"the {k} is given up: {str(d.get('why'))[:300]}"
        left = d.get("retry_ticks") if isinstance(d, dict) and d.get("state") == "refused" else None
        if isinstance(left, (int, float)) and left > (min(when["days"], REFUSED_DAYS) - gone) * DAY:
            return f"the AI finds no place for the {k} on this save: {str(d.get('why'))[:300]}"
    return ""


class Play:
    """One scenario on one slot. `clock` and `sleep` are real seconds."""
    tick = None                       # (before the first look; the tests' bare plays too)

    def __init__(self, slot, name: str, days: float | None = None, args: dict | None = None,
                 clock=time.monotonic, sleep=time.sleep, log=say):
        self.slot, self.name, self.sc = slot, name, SCENARIOS[name]
        if days and self.sc["rule"].get("feature") == "found":      # (0.118f) --days: judged by those days, not by the one year it is made for
            self.sc = scenario_firsts.FO.for_days(self.sc, days)
        self.days = days or self.sc["days"]
        self.args = {**(self.sc["stage"][1] if self.sc["stage"] else {}), **(args or {})}
        if self.sc.get("probe_code"):
            self.args["trial"] = self.sc["stage"][1]["trial"]
        self.clock, self.sleep, self.log = clock, sleep, log
        self.track: Track | None = None
        self.second: Track | None = None          # (0.107.1) the entry's "then", once staged
        self.first_tick = None                    # the game's date at the first cycle
        self.good_at = self.moved_at = None
        self.tick = None
        self.last_error = None

    checks = False                               # (0.115) the staging check first (a run of its own; the gauntlet asks for all its parts itself)
    check_for: tuple = ()                        # the rest of the batch: asked in this one's game, all on the same save
    staging: dict | None = None
    places: dict = {}                            # (0.115) {"line": "x,y,z"}: built there, by the bench's own order (scenario_gauntlet check)
    loads: dict | None = None
    more_facts: dict = {}                        # (0.110) {"how": True}: how it was met is counted too (run --how)

    def facts(self, units=()) -> dict | None:
        """The facts now, or None (none this time); Void when they stay away,
        the AI is gone or the game stands still."""
        if not self.slot.ai_alive():
            raise Void("the keeper ended during the run")
        if (getattr(self.slot, "rundir", None) or Path("-")).joinpath(STOP_RUN).exists():
            raise KeyboardInterrupt                  # (0.110) the night queue: ends as by Ctrl+C, which can't reach it there
        now = self.clock()
        self.good_at = self.good_at if self.good_at is not None else now
        f = None
        try:
            f = self.slot.ask("watch", units=list(units), **self.sc.get("ask", {}), **self.more_facts)
            if f.get("ok") is not True or abs_tick(f) is None:
                self.last_error, f = f.get("error") or "no date", None
        except Exception as e:  # noqa: BLE001  (no answer: a save, a slow frame)
            self.last_error = f"{type(e).__name__}: {str(e)[:200]}"
        if f is None:
            proc = getattr(self.slot, "proc", None)
            most = BLIND_LIVE_S if proc is not None and proc.poll() is None else BLIND_S
            if now - self.good_at > most:
                raise Stuck(f"no facts from the game for {most} s ({self.last_error})")
            return None
        if self.moved_at is not None and now - self.good_at > BLIND_S:
            self.moved_at += now - self.good_at      # (0.118p) a long save is no standing still: void at the first answer after it
        self.good_at = now
        if (self.sc.get("when") or {}).get("ready") == "refuge" and isinstance(f.get("refuge"), dict) and isinstance(f["refuge"].get("loads"), dict):
            self.loads = f["refuge"]["loads"]        # (0.117) told beside the verdict, whichever it is
        if f.get("halted") is not False:
            raise Void("the AI was halted during the run")
        t = abs_tick(f)
        if self.tick is not None and t < self.tick:
            raise Void("the game's date went back: another save was loaded")
        if t != self.tick or self.moved_at is None:
            self.tick, self.moved_at = t, now
        elif now - self.moved_at > self.sc.get("stand_s", STAND_S):
            raise Stuck(f"the game stood still for {self.sc.get('stand_s', STAND_S)} s" + (": it was paused, and nothing set it going" if f.get("paused") is True else ""))
        return f

    worked = None                                # (0.118f) the overseer's last cycle: how many, the game's date, the clock

    def working(self) -> None:
        """Does the overseer still plan? A keeper that lives and a date that moves say nothing of it: one that failed at every
        cycle, or was started again and again, left the fort to itself for hours, and the run was judged as the AI's."""
        if self.sc.get("solo") or self.tick is None:
            return
        n, now = self.slot.cycles(), self.clock()
        if self.worked is None or n != self.worked[0]:
            self.worked = (n, self.tick, now)
        elif self.tick - self.worked[1] > IDLE_DAYS * DAY and now - self.worked[2] > IDLE_S:
            raise Void(f"the overseer made no cycle for {(self.tick - self.worked[1]) / DAY:.0f} game days and {now - self.worked[2]:.0f} s "
                       f"(its {n}th was the last; {self.slot.errors()} error(s), {self.slot.restarts()} restart(s)): nobody played the fort")

    def first_cycle(self) -> dict:
        start = self.clock()
        while True:
            f = self.facts()
            if f and (self.sc.get("solo") or self.slot.cycles() > 0):
                return f
            if self.clock() - start > FIRST_CYCLE_S:
                raise Void(f"the overseer made no cycle in {FIRST_CYCLE_S} s")
            self.sleep(POLL_S)

    def moment(self, f: dict) -> dict:
        """Waits for the staging's moment."""
        start, when = abs_tick(f), self.sc["when"]
        while True:
            if f:
                self.working()
                gone = (abs_tick(f) - start) / DAY
                if when.get("hurry") and gone >= getattr(self, "hurry_at", 0):
                    self.hurry(when["hurry"], gone)
                if "day" in when:
                    if gone >= when["day"]:
                        return f
                elif "ready" in when:                # (0.109) what the AI has to build first
                    d = f.get(when["ready"])
                    d = d if isinstance(d, dict) else {}
                    if d.get("state") == "ready":
                        return f
                    at = when["ready"] in self.places
                    by_hand = when.get("hurry") == "refuge_stores" and gone < 2 or at and (gone < 2 or getattr(self, "seeking", False))      # (0.113: what the haulers left is being carried in)
                    if d.get("state") == "stuck" and not by_hand:        # (0.112) it says itself that waiting is no use
                        # (0.117) filled by the bench's own hand: what it left empty is no fault of the haulers
                        raise (Failed if d.get("fail") is True and when.get("hurry") != "refuge_stores" else Void)(
                            f"the {when['ready']} was given up after {gone:.0f} days: {str(d.get('why') or d.get('stage'))[:400]}")
                    none = no_place(f, when, gone)
                    if none:
                        raise Void(f"{none}: nothing was tested")
                    lacks = scenario_caverns.waits_for(when["ready"], f)           # (0.118d) what is under it first
                    why = lacks or d.get("why")
                    if why and why != getattr(self, "why_told", None) and gone >= getattr(self, "why_at", 0):
                        self.why_told, self.why_at = why, gone + 1       # (0.113) what it still lacks, day by day
                        self.log(f"  day {gone:.1f}, {when['ready']} waits: {str(why)[:300]}")
                        if scenario_scenes.loads_words(d.get("loads")):
                            self.log(f"    {scenario_scenes.loads_words(d['loads'])}")
                    if gone > (min(when["days"], ELSEWHERE_DAYS) if at else when["days"]):
                        told = [lacks] if lacks else [str(d[k]) for k in ("state", "stage", "why", "wait") if d.get(k)] or ["not read"]
                        raise Void(f"the {when['ready']} was not ready in {when['days']} days ({', '.join(told)}): nothing was tested")
                else:
                    ph, (a, b) = f.get("phase"), when["phase"]
                    if isinstance(ph, int) and a <= ph <= b:
                        return f
                    if gone > PHASE_DAYS:
                        raise Void(f"the moon was never read in phase {a}-{b} (last: {ph})")
            self.sleep(POLL_S)
            f = self.facts()

    def hurry(self, what: str, day: float) -> None:
        """(0.111) What the AI has ordered for the scene finished at once (lua/ai-scenario-hurry.lua), looked at twice a
        game day while it is waited for. One that fails is only told: the dwarves build it, slower."""
        self.hurry_at = day + 0.5
        self.slot.ours()
        try:
            r = self.slot.ask("hurry", args={"what": what, "clear": True, **({"at": self.places[what]} if what in self.places else {})})
        except Exception as e:  # noqa: BLE001  (0.113: a slow frame is no verdict)
            r = {"error": f"{type(e).__name__}: {str(e)[:150]}"}
        self.seeking = r.get("seeking") is True          # (0.115: the place the bench asked for is still looked for)
        if r.get("more"):
            self.hurry_at = day + 0.1
        if r.get("ok") is not True:
            why = str(r.get("error") or "no answer")[:200]
        else:
            gone = [str(x) for x in as_list(r.get("removed"))]
            why = ", ".join([f"{r[k]} {w}" for k, w in (("dug", "tile(s) dug"), ("built", "building(s) built"), ("carried", "load(s) carried in by hand"), ("laid", "part(s) it waits for laid down")) if r.get(k)]
                            + ([f"off the map: {', '.join(gone)}"] if gone else []))
        if why and why != getattr(self, "hurried", None):
            self.log(f"  day {day:.1f}, hurried on: {why}")
        self.hurried = why

    def place(self, op: str, args: dict) -> tuple[dict | None, str, bool]:
        """One staging asked for: (reply when it is there, why not, may it be asked again)."""
        self.slot.ours()
        r = self.slot.ask(op, args=args, **self.more_facts)
        if r.get("ok") is True and (as_list(r.get("units")) or r.get("what")):
            self.log(f"Staged {op}: {r.get('name') or r.get('race') or r.get('what') or ''} {as_list(r.get('units')) or ''}")
            if r.get("equipped") is False:
                self.log(f"  without weapons or armour: {r.get('equip_error') or 'none was put on'}")
            return r, "", False
        # a danger half made is no scenario, and trying again would add to it
        self.wait_days = r.get("wait_days")      # (0.118y) refused for the season: over by then
        self.half = as_list(r.get("units"))      # (0.111: what stands of it, for a long game to take off)
        return None, r.get("error") or r.get("refused") or "no unit was named", bool(r.get("rejected") and not r.get("unmarked") and not r.get("never"))      # (0.119: never: the ground itself refuses)

    def then(self, f: dict) -> None:
        """(0.107.1) The entry's second staging, in its phase, while the first runs."""
        th, ph = self.sc.get("then"), f.get("phase")
        if not th or self.second is not None or not isinstance(ph, int):
            return
        a, b = th["when"]["phase"]
        if not a <= ph <= b:
            if getattr(self, "then_why", None):
                raise Void(f"the second danger was not placed: {self.then_why}")
            return
        op, args = th["stage"]
        r, why, again = self.place(op, args)
        if r is None:
            if not again:
                raise Void(f"the second danger was not placed: {why}")
            if why != getattr(self, "then_why", None):
                self.log(f"The second danger is not staged yet: {why}")
            self.then_why = why
            return
        tr = self.second = Track({**self.sc, "stage": th["stage"], "rule": th["rule"]}, r, f)
        tr.expected, self.track.expected = set(self.track.staged), set(tr.staged)
        self.track.note("the second danger", op=op, units=tr.staged)

    def stage(self, f: dict) -> tuple[dict | None, dict]:
        if not self.sc["stage"]:
            return None, f
        op, start, spring = self.sc["stage"][0], abs_tick(f), None
        most = self.sc.get("tries_days", STAGE_TRIES_DAYS)
        while True:
            self.cycles_then = self.slot.cycles()        # (0.118v) before this asking: one refused for days had the cycles of those days for its proof
            r, why, again = self.place(op, self.args)
            if r is not None:
                return r, f
            now, wait = abs_tick(f), self.wait_days
            if again and self.checks and spring is None and isinstance(wait, (int, float)) and 0 < wait <= SEASON_DAYS:
                # (0.118y) a run of its own waits the winter out (both moats would have been void for a save of the wrong
                # season); what else is in the way then, a siege say, gets longer. A gauntlet goes on with its other scenes
                spring = now + int(wait) * DAY
                most = max(most, SPRING_TRIES_DAYS)
                self.log(f"Not staged yet: {why}: waited for, {wait} day(s) at most")
            if spring is not None and again and now <= spring:
                start = now
                self.working()
            elif not again or (now - start) / DAY > most:
                raise Void(f"the probe could not be staged: {why}" if self.sc.get("probe_code") else f"the danger was not placed: {why}")
            else:
                self.log(f"Not staged yet: {why}")
            self.sleep(5)                        # (about half a game day)
            f = self.facts() or f

    def evidence(self, base: dict) -> dict:
        n = self.slot.errors()
        out = {"cycles": self.slot.cycles() - base["cycles"], "errors": n if n is None else n - base["errors"],
               "restarts": self.slot.restarts()}
        kind = self.sc["rule"]["kind"]
        if kind in scenario_rules.ASKS_JOURNAL:
            out.update(scenario_rules.from_journal(kind, self.slot.journal(), self.track.staged))
        if kind in scenario_ruler.KINDS and self.track.day() >= self.days:      # (whole logs: read once, at the end)
            out["ruler"] = self.slot.ruler()
        if kind in scenario_firsts.KINDS:
            out["first"] = self.slot.first()
        if kind == "birds":
            out["cycle_ticks"] = self.slot.cycle_ticks()
        return out

    def verdict(self):
        tr, late = self.track, self.track.day() >= self.days
        if self.sc.get("then"):
            return scenario_rules.both(tr, self.second, self.days, self.ai, judge)
        return judge(tr, self.ai, final=late)

    def staging_check(self) -> None:
        """(0.115) Can this scene, and those of the batch after it, be staged here? A scene that fits nowhere ends the run now."""
        if not self.checks:
            return
        # (a game without an overseer has no ways in mapped: it can say nothing of a scene that needs one, nor the other way round)
        names = [self.name] + [n for n in self.check_for if n != self.name and bool(SCENARIOS[n].get("solo")) == bool(self.sc.get("solo"))]
        names = [n for n in names if SCENARIOS[n]["stage"]]
        if not names:
            return
        most = scenario_staging.SITES_S if any(scenario_staging.sited(n) for n in names) else scenario_staging.QUICK_S
        c = scenario_staging.Check(self.slot, names, {self.name: self.args}, self.clock, self.sleep, self.log).run(self.facts, most)
        self.staging, self.places = c.staging, {**self.places, **c.elsewhere}
        if self.name in c.never:
            raise Void(f"cannot be staged on this save: {c.never[self.name]}")

    def watch(self) -> tuple[str, list[str]]:
        f = self.first_cycle()
        self.first_tick = abs_tick(f)
        self.staging_check()
        f = self.moment(f)
        # from before the staging: a death in its first second counts
        base_ai = {"cycles": self.slot.cycles(), "errors": 0}
        staged, f = self.stage(f)
        transition = getattr(self, "probe_transition", None)
        if transition is not None and isinstance(staged, dict):
            staged["checkpoint_transition"] = transition(f)
        if self.sc.get("reload_probe"):
            trial = self.sc["rule"]["trial"]
            label = "pending-kit" if trial == "kit" else "pending-cut"
            if trial == "kit":
                end = self.clock() + 180
                while self.clock() < end:
                    seen = self.slot.ask("watch", probe_ground=True).get("probe_ground") or {}
                    if seen.get("kit_checkpoint") and not seen.get("read_error"):
                        staged["kit_identity"] = seen["kit_identity"]
                        break
                    self.sleep(1)
                else:
                    raise Void("no pending-kit checkpoint: the named fitting did not start in the observation window")
            saved = self.slot.save_now(f"p5-{label}")
            if not saved:
                raise Void(f"no {label} checkpoint: {self.slot.info.get('not_saved') or 'save unavailable'}")
            load = Path(saved).name

            def confirm_probe():
                report = self.slot.ask("watch", probe_ground=True)
                why = scenario_probe_ground.checkpoint_error(report, staged, load)
                if why:
                    raise Void(f"no {label} checkpoint: {why}")
                staged["checkpoint_load"] = load
                self.slot.info.update(pending_checkpoint=str(saved), pending_checkpoint_facts=report["probe_ground"])

            self.slot.reload(saved, step=confirm_probe)
            self.tick = self.moved_at = self.good_at = None
            f = self.first_cycle()
        base_ai["cycles"] = base_ai["cycles"] if self.cycles_then is None else self.cycles_then
        tr = self.track = Track(self.sc, staged, f)
        # (0.119) a were's bite may ask for a moon more
        wall = self.clock() + 900 + (self.days + (BITTEN_DAYS if self.sc["rule"].get("bitten_moon") else 0)) * 90
        self.log(f"Watching for up to {self.days:g} game days")
        said = 0
        while True:
            f = self.facts(tr.staged + (self.second.staged if self.second else []))
            if f:
                self.working()
                tracks = [t for t in (tr, self.second) if t]
                for t in tracks:
                    t.update(f)
                gone = tr.missing(f)
                gone += [i for t in tracks[1:] for i in t.missing(f) if i not in gone]
                if gone:
                    try:
                        r = self.slot.ask("fate", ids=gone)
                    except Exception as e:  # noqa: BLE001  (0.111: a slow frame ended the whole gauntlet; asked again at the next look)
                        self.last_error, r = f"{type(e).__name__}: {str(e)[:200]}", {}
                    rows = as_list(r.get("rows")) if r.get("ok") is True else [{"id": i} for i in gone]
                    for t in tracks:
                        mine = t.missing(f)
                        t.unknown.update(mine)      # until the answer names each
                        t.fates([x for x in rows if x.get("id") in mine])
                self.then(f)
                for e in tr.timeline[said:]:
                    self.log(f"  day {e['day']}: " + ", ".join(f"{k} {v}" if k != "what" else str(v)
                                                                for k, v in e.items() if k != "day"))
                said = len(tr.timeline)
                self.ai = self.evidence(base_ai)
                got = self.verdict()
                if got:
                    return got
            if self.clock() > wall:
                raise Void(f"the run took too long: day {tr.day()} of {self.days:g} (game too slow?)")
            self.sleep(POLL_S)

    end_state = end_why = None
    half: list = []
    wait_days = cycles_then = None

    def end_report(self) -> None:
        """The fort at the end, for the numbers. No verdict hangs on it: never raises."""
        if self.track is None:
            return
        try:
            self.end_state = self.slot.report()
        except Exception as e:  # noqa: BLE001
            self.end_why = f"{type(e).__name__}: {str(e)[:200]}"

    after = None

    def after_verdict(self) -> None:
        """(0.109) The citizens dead between the verdict's look and the overseer's end: told beside
        the verdict (23 Dec, berserk: 2 told, a third dead by the end report). Never raises."""
        tr = self.track
        if tr is None:
            return
        try:
            f = self.slot.ask("watch", units=list(tr.staged), **self.sc.get("ask", {}))
            gone = tr.missing(f) if f.get("ok") is True and isinstance(f.get("citizens"), list) else []
            r = self.slot.ask("fate", ids=gone) if gone else {}
            self.after = [{k: x.get(k) for k in ("id", "name", "cause", "killer", "killer_id")} | {"staged": x.get("id") in tr.staged}
                          for x in as_list(r.get("rows")) if x.get("dead") is True]
        except Exception as e:  # noqa: BLE001
            self.log(f"The deaths after the verdict could not be read: {type(e).__name__}: {str(e)[:200]}")

    def run(self) -> dict:
        out = {"scenario": self.name, "about": self.sc["about"], "days": self.days, "args": self.args,
               "started": datetime.now().isoformat(timespec="seconds"), "outcome": "void", "reasons": []}
        s, began = self.slot, self.clock()
        try:
            for step in (s.prepare, s.launch, s.load, s.ready, s.start_ai):
                step()
            out["outcome"], out["reasons"] = self.watch()
        except Void as e:
            out["outcome"], out["reasons"] = getattr(e, "outcome", "void"), [str(e)]
        except KeyboardInterrupt:
            out["reasons"] = ["stopped by hand"]
        except Exception as e:  # noqa: BLE001  (a run that broke is no evidence)
            import traceback
            out["reasons"], out["traceback"] = [f"{type(e).__name__}: {e}"], traceback.format_exc()
        if out["outcome"] == "void" and self.track is not None and self.sc["rule"].get("feature") == "found":
            try:                                               # (0.118f) four years broken off in the third: what was seen of them
                out["reasons"] = list(out["reasons"]) + scenario_firsts.FO.so_far(s.first(), scenario_firsts.FO.is_long(self.sc["rule"]))
            except Exception:  # noqa: BLE001
                pass
        try:
            signal.signal(signal.SIGINT, signal.SIG_IGN)       # a second Ctrl-C must not leave the game behind
        except ValueError:
            pass
        # the overseer first: nothing acts on the fort while its game closes
        for name, step in (("stopping the overseer", s.stop_ai), ("the last look", self.after_verdict), ("the report at the end", self.end_report), ("closing the game", s.close),
                           ("the saves after the run", s.saves_after)):
            try:
                step()
            except Exception as e:  # noqa: BLE001
                # (a game or an overseer perhaps still there, a save changed: no verdict stands on that)
                why = f"{name}: {type(e).__name__}: {e}"
                out.setdefault("trouble", []).append(why)
                out["outcome"], out["reasons"] = "void", [why] + list(out["reasons"])
        tr = self.track
        if self.sc["rule"].get("feature") == "found":
            out["deaths_max"] = self.sc["rule"]["deaths_max"]
        out["minutes"] = round((self.clock() - began) / 60, 1)
        if self.staging:
            out["staging"] = self.staging
        scenario_scenes.tell_loads(out, self)
        if tr is not None and isinstance(tr.last.get("scene"), dict):
            out["scene_facts"] = tr.last["scene"]
        if self.first_tick is not None and self.tick is not None:
            out["game_days"] = round((self.tick - self.first_tick) / DAY, 2)        # (the wait for its moment too)
        if tr is not None:
            out.update(chain=tr.chain(), timeline=tr.timeline, deaths=tr.deaths, played_days=tr.day(),
                       staged=tr.staged_reply or None, stay=tr.stay or None,
                       about_days=round(tr.about / DAY, 2), shut_out_days=round(tr.shut_out / DAY, 2), ai=getattr(self, "ai", None),
                       other_dangers=[{"id": k, "name": v} for k, v in tr.others.items()],
                       new_cursed=sorted(tr.new_cursed), left=sorted(tr.gone), fate_unknown=sorted(tr.unknown))
            try:
                out["deaths_by_cause"] = by_cause(tr.deaths, s.journal())
            except Exception as e:  # noqa: BLE001
                out.setdefault("trouble", []).append(f"deaths by cause: {type(e).__name__}: {e}")
            if self.second is not None:
                t = self.second
                out["second"] = {"staged": t.staged_reply, "chain": t.chain(), "timeline": t.timeline}
            if self.sc["rule"]["kind"] in scenario_firsts.KINDS:      # (0.109) the rows once, and what a fail is read by
                (out.get("ai") or {}).pop("first", None)
                try:
                    out["first"] = {"feature": self.sc["rule"]["feature"], "bundle": s.first_bundle()}
                except Exception as e:  # noqa: BLE001
                    out.setdefault("trouble", []).append(f"the evidence bundle: {type(e).__name__}: {e}")
            scenario_orders.tell(out, tr)
            if isinstance(tr.last.get("how"), dict):
                out["how"] = tr.last["how"]
            if self.after:
                out["deaths_after"] = self.after
            if tr.more.hunt:
                out["hunt"] = tr.more.hunt
                words = scenario_rules.loose_words(tr.more)
                if words:
                    out["reasons"] = list(out["reasons"]) + [words]
            out.update(per_head=tr.more.now or None, per_head_low=tr.more.low or None)
            try:
                import scenario_health
                out["health"] = scenario_health.gather(s.start_report, self.end_state, getattr(s, "rundir", None), s.journal(), out, tr.more)
                if self.sc["rule"]["kind"] in scenario_ruler.KINDS:
                    out["ruler"] = s.ruler()
                    out["health"].update(scenario_ruler.numbers(out["ruler"]))
                    (out.get("ai") or {}).pop("ruler", None)       # (the same, once)
                if self.end_state is None:
                    out["health"]["no_end_report"] = self.end_why or True
            except Exception as e:  # noqa: BLE001  (the numbers are told beside the verdict: none hangs on them)
                out.setdefault("trouble", []).append(f"the health numbers: {type(e).__name__}: {e}")
        if s.info.get("source_untouched") is False:
            out["outcome"] = "void"
            out["reasons"] = ["THE SOURCE SAVE CHANGED DURING THE RUN"] + list(out["reasons"])
        try:
            s.release()
        except OSError:
            pass
        out.update(s.info, ended=datetime.now().isoformat(timespec="seconds"))
        if self.sc.get("probe_code"):
            out["probe_code"] = self.sc["probe_code"]
            if self.sc["rule"]["kind"] == "round3_probe":
                out["probe_line"] = scenario_probe.evidence_line(out, out["probe_code"])
            elif scenario_probe_trade.grouped(self.sc):
                scenario_probe_trade.tell(out, self.sc, tr)
            elif self.name in scenario_probe_ground.SCENARIOS:
                out["checkpoint"] = out.get("checkpoint") or out.get("copy")
                scenario_probe_ground.stamp(out, self.sc, tr.last.get("probe_ground") if tr is not None else None)
            else:
                from scenario_probe_services import stamp
                stamp(out, self.sc, tr.last.get("probe_services") if tr is not None else None)
        return out


# --- the commands ---------------------------------------------------------------------

def finish(res: dict, out: Path) -> int:
    if not res.get("probe_line"):
        scenario_probe_ground.stamp(res, SCENARIOS.get(res["scenario"], {}))
    slow = scenario_pace.tell(res, out)
    scenario_probe_trade.tell(res, SCENARIOS[res["scenario"]])
    write_json(out, res)
    say(res.get("probe_line") or f"{res['scenario']}: {res['outcome'].upper()}: {'; '.join(res['reasons'])}")
    for t in res.get("trouble") or []:
        say(f"Trouble: {t}")
    for t in slow:
        say(t)
    if res.get("left_running"):
        say(f"A game was left running (process {res['left_running']}): not known to be this run's.")
    if SCENARIOS[res["scenario"]]["rule"]["kind"] in ("grow", *scenario_ruler.KINDS) and isinstance(res.get("health"), dict):
        import scenario_health
        print("\n" + scenario_health.table(res["health"]) + "\n", flush=True)
    if res.get("minutes") is not None and not res.get("dry_run"):
        say(f"It took {res['minutes']:g} real minutes for {res.get('game_days') or 0:g} game days")
    say(f"Written to {out}")
    return EXIT[res["outcome"]]


def no_tokens(names, a) -> bool:
    """(0.109) True (and said) when a scenario that spends tokens was named without --spend-tokens."""
    bad = [n for n in names if scenario_ruler.spends(n)]
    if bad and not getattr(a, "spend_tokens", False):
        say(f"{', '.join(bad)} spends subscription tokens: not started. Add --spend-tokens if you want that")
        return True
    return False


def cmd_run(a) -> int:
    if no_tokens([a.scenario], a):
        return 3
    slot = Path(a.slot_dir).resolve()
    out = Path(a.out).resolve()
    why = bad_out(out, a.game_dir, a.save)
    if why:
        say(f"--out {out}: refused: {why}")
        return 3
    if slot != ROOT:
        # the code under test is the slot's own: its bench plays it
        theirs = slot / "brain" / THIS.name
        if not theirs.is_file():
            return finish({"scenario": a.scenario, "outcome": "void",
                           "reasons": [f"the slot's code has no {THIS.name} ({theirs})"]}, out)
        cmd = [sys.executable, "-u", str(theirs), "run", "--scenario", a.scenario, "--slot-dir", str(slot),
               "--game-dir", a.game_dir, "--save", a.save, "--out", str(out)]
        cmd += (["--days", str(a.days)] if a.days else []) + (["--args", a.args] if a.args else []) \
            + (["--spend-tokens"] if a.spend_tokens else []) + (["--how"] if a.how else []) \
            + (["--check-for", a.check_for] if getattr(a, "check_for", None) else []) + switch_args(a)
        env = {k: v for k, v in os.environ.items() if k != "DFAI_LOG_DIR"}
        # (subprocess.run would kill it a quarter second after Ctrl+C, its game left running)
        with Stop("Stopping: the overseer is stopped and the game closed first.") as stop:
            return stop.wait(subprocess.Popen(cmd, cwd=str(slot), env=env))
    slot_type = Slot
    if SCENARIOS[a.scenario].get("reload_probe"):
        import scenario_long
        slot_type = scenario_long.slot_class(sys.modules[__name__])
    game = slot_type(slot, a.game_dir, a.save, a.scenario, spend=a.spend_tokens, on=scenario_switches.names(a.switches_on),
                     off=scenario_switches.names(a.switches_off))
    if SCENARIOS[a.scenario].get("reload_probe"):
        game.parts_config = SCENARIOS[a.scenario]
    p = Play(game, a.scenario, a.days, parse_args(a.args))
    if a.how:
        p.more_facts = {"how": True}
    p.checks, p.check_for = True, tuple(n for n in (getattr(a, "check_for", None) or "").split(",") if n in SCENARIOS)
    res = p.run()
    try:
        scenario_times.record(slot, res)
    except OSError as e:
        say(f"The run's time was not kept: {e}")
    return finish(res, out)


def switch_args(a) -> list[str]:
    """(0.111) This run's own switches, as a command line hands them on."""
    on, off = (scenario_switches.names(getattr(a, k, None)) for k in ("switches_on", "switches_off"))
    return (["--switches-on", ",".join(on)] if on else []) + (["--switches-off", ",".join(off)] if off else [])


def cmd_compare(a) -> int:
    import scenario_health
    try:
        c = scenario_health.compare(scenario_health.load(a.a), scenario_health.load(a.b))
        why = bad_out(Path(a.out)) if a.out else None
        if why or (a.out and Path(a.out).resolve() in (Path(a.a).resolve(), Path(a.b).resolve())):
            raise ValueError(f"--out {a.out}: refused: {why or 'it is one of the two results'}")
    except ValueError as e:
        say(str(e))
        return 3
    print(scenario_health.compare_text(c))
    if a.out:
        write_json(Path(a.out).resolve(), c)
        say(f"Written to {a.out}")
    return 0


def cmd_dry(a) -> int:
    import scenario_fake
    res = scenario_fake.play(a.scenario, a.play, a.days, parse_args(a.args))
    if a.out:
        why = bad_out(Path(a.out))
        if why:
            say(f"--out {a.out}: refused: {why}")
            return 3
        return finish(res, Path(a.out))
    print(json.dumps(res, indent=1, ensure_ascii=False))
    return EXIT[res["outcome"]]


def cmd_list(a) -> int:
    past = scenario_times.past(ROOT, getattr(a, "results", None))
    for n, sc in SCENARIOS.items():
        w = sc["when"]
        when = f"day {w['day']}" if "day" in w else f"{w['ready']} ready" if "ready" in w \
            else f"moon phase {w['phase'][0]}-{w['phase'][1]}"
        est, by = scenario_times.estimate(n, sc, None, past)
        print(f"{n:14} {when:18} {sc['days']:>3} days  ~{est:.0f} real min ({by})\n{'':14} {sc['about']}")
    return 0


def cmd_firsts(a) -> int:
    """(0.109) The features never seen working, each on the save it needs (brain/scenario_firsts.py)."""
    rows = scenario_firsts.old_saves(a.game_dir)
    if a.saves:
        print(scenario_firsts.saves_text(rows))
        return 0
    if not (a.slot_dir and a.save and a.out_dir):
        say("firsts needs --slot-dir, --save and --out-dir (or --saves alone: which old saves there are)")
        return 3
    late = a.late_save or scenario_firsts.pick_late(rows)
    a.saves_of = scenario_firsts.saves_for(scenario_firsts.GROUP, a.save, late)
    if late:
        say(f"The late fort's save: {late}" + ("" if a.late_save else " (another: --late-save; the list: --saves)"))
    else:
        say("No late fort's save was found (--late-save PATH): only what the early one can show is played")
    return one_slot(a, list(scenario_firsts.GROUP), subprocess.Popen)


def run_cmd(scenario: str, s: dict, out: Path, days, args: dict, spend: bool = False) -> list[str]:
    """The command line of one run in slot `s` ({"slot_dir", "game_dir", "save"})."""
    cmd = [sys.executable, "-u", str(THIS), "run", "--scenario", scenario, "--slot-dir", s["slot_dir"],
           "--game-dir", s["game_dir"], "--save", s["save"], "--out", str(out)]
    return cmd + (["--days", str(days)] if days else []) + (["--args", json.dumps(args)] if args else []) \
        + (["--spend-tokens"] if spend and scenario_ruler.spends(scenario) else [])


def batch_end(rows: list[dict], out_dir: Path, more: dict, first: str) -> int:
    for row in rows:
        scenario_probe_trade.tell(row, SCENARIOS.get(row.get("scenario"), {}))
        sc = SCENARIOS.get(row.get("scenario"), {})
        if sc.get("probe_code") and not row.get("probe_line"):
            from scenario_probe_services import stamp
            stamp(row, sc)
            say(row["probe_line"])
    count = {k: sum(1 for r in rows if r["outcome"] == k) for k in EXIT}
    named = {f"{i + 1} {r[first]}": r for i, r in enumerate(rows)}
    slow = [f"{n}: {t}" for n, r in named.items() for t in scenario_pace.words(n, r, named)]        # (0.119) the first ones could not know
    write_json(out_dir / "batch.json", {**more, "counts": count, "runs": rows, **({"slow_process": slow} if slow else {})})
    print("\n" + table(rows, first) + "\n", flush=True)
    for t in slow:
        say(t)
    say(f"{count['pass']} pass, {count['fail']} fail, {count['void']} void"
        + (f", {n} not run or skipped" if (n := len(rows) - sum(count.values())) else "") + f" ({out_dir / 'batch.json'})")
    return 1 if count["fail"] else 0 if count["pass"] == len(rows) else 2


def _staging(out: Path) -> dict:
    """(0.115) What a run's staging check said of the batch's scenes; {} with none."""
    try:
        d = json.loads(out.read_text(encoding="utf-8")).get("staging")
    except (OSError, ValueError, AttributeError):
        return {}
    return {n: r for n, r in d.items() if isinstance(r, dict)} if isinstance(d, dict) else {}


def _says(said: dict, name: str):
    return (said.get(name) or {}).get("says")


def one_slot(a, names: list[str], popen, clock=time.monotonic, *, batch_dir: Path | None = None) -> int:
    """The scenarios one after another in one slot; a void or a fail stops nothing."""
    s = {"slot_dir": str(Path(a.slot_dir).resolve()), "game_dir": a.game_dir, "save": a.save}
    out_dir = batch_dir
    if out_dir is None:
        out_dir = Path(a.out_dir).resolve() / f"{datetime.now():%Y%m%d-%H%M%S}-batch"
        n = 2
        while out_dir.exists():                # (0.109) two batches in one second
            out_dir, n = out_dir.with_name(f"{out_dir.name.split('-batch')[0]}-batch-{n}"), n + 1
    saves_of = getattr(a, "saves_of", None) or {}                # (0.109) a scenario's own save
    why = next((w for x in {a.save, *saves_of.values()} if (w := bad_out(out_dir / "batch.json", a.game_dir, x))), None)
    if why:
        say(f"--out-dir {a.out_dir}: refused: {why}")
        return 3
    out_dir.mkdir(parents=True)
    args, rows, cap, began = parse_args(a.args), [], getattr(a, "minutes", None), clock()
    more = {"scenarios": names, **s}
    with Stop("Stopping: the run at work stops its overseer and closes its game first, then the rest is left out.") as stop:
        todo, i, said = list(names), -1, {}      # (0.115) said: what the first run's staging check found of the others
        while todo:
            name, i = todo.pop(0), i + 1
            if stop.asked or (Path(a.out_dir) / "stop").exists():        # (0.110: the night queue's word)
                rows.append({"scenario": name, "outcome": "not run", "reasons": ["stopped by hand"], "deaths": None})
                continue
            if saves_of and name not in saves_of:            # (told, so the batch never reads as a whole one)
                rows.append({"scenario": name, "outcome": "not run", "reasons": ["no late fort's save"], "deaths": None})
                continue
            if not SCENARIOS[name].get("probe_code") and _says(said, name) == "never":
                why = f"cannot be staged on this save: {said[name].get('why')}"
                say(f"--- {i + 1} of {len(names)}: {name}: void, not played: {why}")
                rows.append({"scenario": name, "outcome": "void", "reasons": [why], "deaths": None, "unstageable": True})
                if SCENARIOS[name].get("probe_code"):
                    from scenario_probe_services import stamp
                    stamp(rows[-1], SCENARIOS[name])
                    say(rows[-1]["probe_line"])
                continue
            if cap:
                left = cap - (clock() - began) / 60
                need, by = scenario_times.estimate(name, SCENARIOS[name], a.days, scenario_times.past(a.slot_dir, a.out_dir))
                if need > left:
                    why = f"needs about {need:.0f} real minutes ({by}), {max(0, left):.0f} of {cap:g} left"
                    say(f"--- {i + 1} of {len(names)}: {name}: skipped: {why}")
                    rows.append({"scenario": name, "outcome": "skipped", "reasons": [why], "deaths": None})
                    continue
            out = out_dir / f"{i + 1}-{name}.json"
            say(f"--- {i + 1} of {len(names)}: {name}")
            s = {**s, "save": saves_of.get(name, a.save)}
            try:
                rest = [] if saves_of or args or SCENARIOS[name].get("probe_code") else [
                    n for n in dict.fromkeys(todo) if n not in said and n != name and not SCENARIOS[n].get("probe_code")]
                stop.wait(popen(run_cmd(name, s, out, a.days, args, getattr(a, "spend_tokens", False))
                                + (["--check-for", ",".join(rest)] if rest else []) + switch_args(a)))
            except OSError as e:
                say(f"{name} could not be started: {e}")
            row = result_row(name, s, out)
            if SCENARIOS[name].get("probe_code") and not row.get("probe_line"):
                from scenario_probe_services import stamp
                if row["outcome"] != "void":
                    row.update(outcome="void", reasons=["no numbered trial verdict"])
                stamp(row, SCENARIOS[name])
                say(row["probe_line"])
            rows.append(row)
            for n, r in _staging(out).items():
                said.setdefault(n, r)
            todo.sort(key=lambda n: not SCENARIOS[n].get("probe_code") and _says(said, n) == "refused")
            write_json(out_dir / "batch.json", {**more, "runs": rows})      # (kept, whatever comes)
        code = batch_end(rows, out_dir, more, "scenario")
    if any(r.get("copy") for r in rows):
        say(f'Each run left its copy of the save. To see them (and --delete them): '
            f'python "{THIS}" clean --game-dir "{a.game_dir}"')
    return code


def cmd_batch(a, popen=None, sleep=time.sleep) -> int:
    """Several scenarios in one slot, one after another (--scenarios), or one
    scenario on several slots at once, one process each (--scenario, --slots)."""
    popen = popen or subprocess.Popen
    names = [n for part in getattr(a, "scenarios", None) or [] for n in re.split(r"[,;\s]+", part) if n]
    if names:
        if names == ["all"]:
            names = [n for n in SCENARIOS if not SCENARIOS[n].get("probe_code")
                     and (not scenario_ruler.spends(n) or getattr(a, "spend_tokens", False))
                     and not any(m.grouped(n) for m in (scenario_firsts, scenario_orders, scenario_thrower, scenario_lane, scenario_archers, scenario_waited, scenario_brook, scenario_dry, scenario_short, scenario_stair, scenario_fetch, scenario_hatch, scenario_dangers, scenario_scenes, scenario_works))]      # (they need saves of their own)
        bad = [n for n in names if n not in SCENARIOS]
        if bad:
            say(f"no scenario {', '.join(bad)}; there are: {', '.join(SCENARIOS)}, or all")
        elif a.scenario or a.slots or not (a.slot_dir and a.game_dir and a.save):
            say("--scenarios needs --slot-dir, --game-dir and --save (and neither --scenario nor --slots)")
        elif getattr(a, "minutes", None) is not None and not a.minutes > 0:
            say("--minutes needs a number over 0")
        elif a.args and len(set(names)) > 1:
            say("--args goes with one scenario only: they are not the same for each")
        elif no_tokens(names, a):
            pass
        else:
            return one_slot(a, names, popen)
        return 3
    if getattr(a, "minutes", None) is not None:
        say("--minutes goes with --scenarios (one slot), not with --slots")
        return 3
    if not (a.scenario and a.slots):
        say("batch needs --scenarios (one slot), or --scenario and --slots (several); see --help")
        return 3
    try:
        slots = json.loads(Path(a.slots).read_text(encoding="utf-8-sig"))      # (PowerShell writes a BOM)
    except (OSError, ValueError) as e:
        say(f"--slots {a.slots}: {e}")
        return 3
    if not isinstance(slots, list) or not slots or any(
            not isinstance(s, dict) or not all(s.get(k) for k in ("slot_dir", "game_dir", "save")) for s in slots):
        say('--slots needs a JSON list of {"slot_dir", "game_dir", "save"}')
        return 3
    if len({str(Path(s["slot_dir"]).resolve()) for s in slots}) != len(slots):
        say("a slot is named twice: one run at a time in a slot")
        return 3
    if no_tokens([a.scenario], a):
        return 3
    out_dir = Path(a.out_dir).resolve() / f"{datetime.now():%Y%m%d-%H%M%S}-{a.scenario}"
    for s in slots:
        why = bad_out(out_dir / "batch.json", s["game_dir"], s["save"])
        if why:
            say(f"--out-dir {a.out_dir}: refused: {why}")
            return 3
    out_dir.mkdir(parents=True)
    sc = SCENARIOS[a.scenario]
    runs, rows = [], []
    with Stop("Stopping: each run was asked too, and closes its own game first.") as stop:
        for i, s in enumerate(slots):
            if i:
                stop.pause(a.stagger, sleep)         # not every game starting at once
            if stop.asked:
                break
            out = out_dir / f"{i + 1}-{re.sub(r'[^A-Za-z0-9_-]+', '_', Path(s['slot_dir']).name)}.json"
            log = out.with_suffix(".log").open("w", encoding="utf-8")
            cmd = run_cmd(a.scenario, s, out, s.get("days") or a.days, s.get("args") or parse_args(a.args), getattr(a, "spend_tokens", False)) + switch_args(a)
            runs.append((s, out, popen(cmd, stdout=log, stderr=subprocess.STDOUT), log))
            say(f"{s['slot_dir']}: started ({out.with_suffix('.log').name})")
        for s, out, proc, log in runs:
            stop.wait(proc)
            log.close()
            row = result_row(a.scenario, s, out)
            if sc.get("probe_code"):
                if not row.get("probe_line") and row["outcome"] != "void":
                    row.update(outcome="void", reasons=["no numbered trial verdict"])
                scenario_probe_trade.tell(row, sc)
                if row.get("probe_line"):
                    say(row["probe_line"])
            rows.append(row)
        rows += [{"scenario": a.scenario, "slot_dir": s["slot_dir"], "outcome": "not run", "deaths": None,
                  "reasons": ["stopped by hand"]} for s in slots[len(runs):]]
        return batch_end(rows, out_dir, {"scenario": a.scenario}, "slot_dir")


def cmd_make_slot(a) -> int:
    why = scenario_slot.make(a.fort, ROOT)
    say(f"Refused: {why}" if why else f"{ROOT} is a test slot now, on the game of {a.fort}: only its config.json and logs were written")
    return 3 if why else 0


def cmd_make_game(argv: list[str]) -> int:
    """(0.110) A game folder of the bench's own for this checkout (brain/scenario_slot.py, make_game)."""
    ap = argparse.ArgumentParser(prog="scenario_bench.py make-game", description=scenario_slot.make_game.__doc__)
    ap.add_argument("--from", dest="fort", required=True, help="the DF-AI folder of the fort whose game is copied, without its saves")
    ap.add_argument("--to", required=True, help="the new game folder: must not exist")
    ap.add_argument("--port", type=int, required=True, help="a DFHack port no other game uses")
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 3 if e.code else 0
    why = scenario_slot.make_game(a.fort, ROOT, a.to, a.port)
    say(f"Refused: {why}" if why else f"{a.to} is this folder's own game now (port {a.port}, no saves): name a source save by its full path")
    return 3 if why else 0


def cmd_clean(a) -> int:
    import scenario_clean
    return scenario_clean.main(a.game_dir, a.delete, print)


def pid_note(who: str) -> None:
    """(0.110) This process' id beside the run's logs: a drill ends exactly this one (brain/scenario_long.py)."""
    folder = os.environ.get("DFAI_LOG_DIR")
    if folder and Path(folder).is_dir():
        (Path(folder) / f"{who}.pid").write_text(str(os.getpid()), encoding="utf-8")


def _keeper() -> int:
    """The real keeper (without --revive: a closed game ends the run), its
    overseer started through _overseer below."""
    pid_note("keeper")
    import keeper
    real = keeper.command
    keeper.command = lambda ai, preset=None: [sys.executable, "-u", str(THIS), "_overseer"] + real(ai, preset)[3:]
    kind = os.environ.get("DFAI_BENCH_PRESET", "").strip()       # (0.115) a scene played as this fort type; none: as the save has it
    return keeper.main(["--preset", kind] if kind else [])


def run_config(rundir, config: dict) -> dict:
    """(0.109) The entry's `config`, written by start_ai into the run's own log folder, put into the
    planner's settings in this process. A key the planner does not have is an error: the run would
    test nothing. No file: nothing is changed."""
    p = Path(rundir) / RUN_CONFIG if rundir else None
    if p is None or not p.is_file():
        return {}
    d = json.loads(p.read_text(encoding="utf-8"))
    import switches_off
    rules = {k[len(scenario_switches.RULES):]: d.pop(k) for k in list(d) if k.startswith(scenario_switches.RULES)}
    if rules:
        keep_rules(rules)
        say(f"This run's own Rules tab: {rules}")
    bad = [k for k in d if k not in config and k not in switches_off.ELSEWHERE]
    if bad:
        raise KeyError(f"no such planner setting: {', '.join(bad)}")
    config.update(d)
    if d:
        say(f"This run's own settings: {d}")
    return d


def keep_rules(rules: dict) -> None:
    """The plan reads these as the Rules tab's own; the save's are not touched. (0.117: a scene's `rules.<name>` in its config)"""
    import digest
    real = digest._normalize

    def normalized(s):
        out = real(s)
        if isinstance(out.get("settings"), dict):
            out["settings"].update(rules)
        return out
    digest._normalize = normalized


def keep_vampire() -> None:
    """(0.115) As if "send vampires away" were off on the Rules tab: a vampire sent away is gone on the second day, and what the
    AI does with one who stays (his walled cell) is never seen. The save's own setting is not touched."""
    keep_rules({"expel_vampires": False})
    say("This run keeps its vampires: none is sent away.")


def _overseer(argv: list[str]) -> int:
    """The real overseer, but the daily copy of the save is not made: the test
    copy has no place among the slot's backups. (0.109) First of all the run's own
    ruler settings, laid over config.json's in this process."""
    from dfhack import logs_dir
    pid_note("overseer")
    scenario_ruler.install(logs_dir(), THIS)
    scenario_firsts.install(logs_dir())
    import backup
    backup.maybe = lambda *a, **k: None
    import overseer
    run_config(os.environ.get("DFAI_LOG_DIR"), overseer.PLANNER_CONFIG)
    if os.environ.get("DFAI_BENCH_KEEP_VAMPIRE", "").strip():
        keep_vampire()
    sys.argv = ["overseer.py", *argv]
    return overseer.main()




def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if hasattr(sys.stdout, "reconfigure"):
        # a window shows every letter by itself; into a file or a pipe: UTF-8, not Windows' code page
        if sys.stdout.isatty():
            sys.stdout.reconfigure(errors="replace")
        else:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if argv[:1] == ["_keeper"]:
        return _keeper()
    if argv[:1] == ["_overseer"]:
        return _overseer(argv[1:])
    if argv[:1] == ["_hang"]:                  # (0.109) ruler_hang's model, started by brain/ruler_call.py
        return scenario_ruler.hang(os.environ.get("DFAI_LOG_DIR"))
    if argv[:1] in (["gauntlet"], ["ground"]):       # (0.110) one long game, one start
        import scenario_long
        return scenario_long.main(argv, sys.modules[__name__])
    if argv[:1] == ["make-game"]:
        return cmd_make_game(argv[1:])
    raw = argparse.RawDescriptionHelpFormatter
    ap = argparse.ArgumentParser(prog="scenario_bench.py", formatter_class=raw, description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    fi = sub.add_parser("firsts", help="the built features never seen working in a game, one after another in one slot",
                        formatter_class=raw, description=scenario_firsts.__doc__)
    fi.add_argument("--slot-dir")
    fi.add_argument("--game-dir", required=True)
    fi.add_argument("--save", help="the early fort: the slot's own save")
    fi.add_argument("--late-save", help="a full path: a fort with 90 dwarves or so (else the best found under old-saves)")
    fi.add_argument("--out-dir")
    fi.add_argument("--minutes", type=float, default=90, help="start none that would end after this many real minutes (90)")
    fi.add_argument("--saves", action="store_true", help="only list the old saves it could use")
    fi.set_defaults(args=None, days=0)
    li = sub.add_parser("list", help="the scenarios, each with the real minutes it takes")
    li.add_argument("--results", help="a folder of results whose times count too (else: this slot's own past runs)")
    cmp_ = sub.add_parser("compare", help="the numbers of two results side by side")
    cmp_.add_argument("a", metavar="A.json", help="the older result")
    cmp_.add_argument("b", metavar="B.json", help="the newer one")
    cmp_.add_argument("--out", help="the comparison as JSON too")
    r = sub.add_parser("run", help="one scenario on one slot")
    d = sub.add_parser("dry-run", help="the whole run against a made-up game")
    b = sub.add_parser("batch", help="several scenarios one after another in one slot, or one on several slots at once",
                       formatter_class=raw, description=BATCH_HELP)
    c = sub.add_parser("clean", help="list (or delete) the copies the runs left in a game's save folder",
                       formatter_class=raw, description=CLEAN_HELP)
    m = sub.add_parser("make-slot", help="this folder (a fresh checkout) made a test slot on a resting fort's game",
                       formatter_class=raw, description=scenario_slot.__doc__)
    m.add_argument("--from", dest="fort", required=True, help="the DF-AI folder of the fort whose game it borrows")
    for p in (r, d, b):
        p.add_argument("--scenario", required=p is not b, choices=list(SCENARIOS))
        p.add_argument("--days", type=float, default=0, help="the deadline in game days after the staging")
        if p is not d:
            p.add_argument("--spend-tokens", action="store_true", help="ruler_live may call the real model (subscription tokens)")
            p.add_argument("--switches-on", nargs="+", metavar="NAME", help="on for this run alone, whatever config.json says")
            p.add_argument("--switches-off", nargs="+", metavar="NAME", help="off for this run alone")
        p.add_argument("--args", help="the staging's arguments, e.g. count=3 or kind=fell,skill=mason (or JSON)")
    b.add_argument("--scenarios", nargs="+", metavar="NAME", help="these, in this order, in one slot; all: every one")
    b.add_argument("--minutes", type=float, help="with --scenarios: start none that would end after this many real minutes")
    b.add_argument("--slot-dir", help="with --scenarios: the DF-AI folder of the slot")
    b.add_argument("--game-dir", help="with --scenarios: its Dwarf Fortress folder")
    b.add_argument("--save", help="with --scenarios: the source save")
    c.add_argument("--game-dir", required=True, help="the Dwarf Fortress folder whose save folder is looked at")
    c.add_argument("--delete", action="store_true", help="delete them for good (without it: only the list)")
    r.add_argument("--slot-dir", required=True, help="the DF-AI folder of the slot")
    r.add_argument("--game-dir", required=True, help="its Dwarf Fortress folder")
    r.add_argument("--save", required=True, help="the source save: a folder name in the game's saves, or a full path")
    r.add_argument("--out", required=True, help="the result JSON")
    r.add_argument("--check-for", help="a batch's own: the names, with commas, of its other scenes, asked dry in this run's game")
    r.add_argument("--how", action="store_true", help="count in the game how it was met too (soldiers together at the first blow ...)")
    d.add_argument("--play", choices=["pass", "fail", "void"], default="pass")
    d.add_argument("--out")
    b.add_argument("--slots", help="with --scenario: a JSON list of slots")
    b.add_argument("--out-dir", required=True)
    b.add_argument("--stagger", type=float, default=30, help="seconds between two starts")
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 3 if e.code else 0
    try:
        parse_args(getattr(a, "args", None))
    except ValueError as e:
        say(f"--args: {e}")
        return 3
    return {"list": cmd_list, "run": cmd_run, "dry-run": cmd_dry, "batch": cmd_batch, "clean": cmd_clean,
            "compare": cmd_compare, "firsts": cmd_firsts, "make-slot": cmd_make_slot}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
