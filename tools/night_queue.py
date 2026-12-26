r"""(0.110, 1.3) The night queue: one start in the evening, several games at work, everything closed in the morning.

    python tools\night_queue.py check  night-plan.json      what it would do and what is in the way; starts nothing
    python tools\night_queue.py run    night-plan.json      the night (Ctrl+C once: every game is saved and closed)
    python tools\night_queue.py resume                      go on with a night that broke off (the watchdog does it)
    python tools\night_queue.py stop                        ask the running night to end now
    python tools\night_queue.py status

The plan ("Start the night.bat" takes night-plan.json beside itself; an example: docs/night-queue.md):

    {"until": "07:30",                       or "hours": 8.  By then every game is closed
     "out": "D:\\DF-nights",                  a folder for each night's results
     "store": "D:\\DF-starting-points",       tools/starting_points.py
     "slots": [{"name": "C", "slot_dir": "C:\\...\\DFBench-C", "game_dir": "D:\\DF-C", "jobs": [
        {"kind": "batch", "save": "point:year1", "scenarios": ["goblins", "mood"]},
        {"kind": "long", "save": "point:year6", "years": 6, "preset": "War-hold", "config": {"switches_off": ["gear_afford_on"]}}]}]}

Jobs of a slot run one after another; slots start one after another (stagger_s, 120) and then side by side.
  long      a copy of a save played for "years", or until the night ends (brain/night_long.py)
  fort      the slot folder's own fort goes on (slot_dir: DF-AI, DF-AI-B ...): "years", or until the night ends
  batch     scenarios of the bench, those that still fit into the time
  gauntlet, ground   the bench's long games of the same names (scenario_bench.py gauntlet / ground)
  command   anything else that ends by itself: "command": ["{python}", "...", "{slot_dir}", "{out_dir}", "{minutes}"]
  drill     a long run with the crash drills of brain/night_drill.py
"days" (game days) may stand for "years". For the morning page: "name", a few words, and "look": {"what the journal
calls it": "what it would show"}, counted in that job's journal.
A save: a folder of the game's saves, a full path, or point:<name>. Sources are only read; copies are played.

It refuses to start while a game, a keeper, a bench, a test suite or another night runs, or when the free memory
or disk is short; a slot also waits for memory before each game. It watches each job (its process, its cycles),
ends one that hangs with everything it started, and goes on with the next. At the end: tools/morning.py if there
is one, and summary.md and summary.json in the night's folder. No tokens are ever spent.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
THIS = Path(__file__).resolve()
sys.path.insert(0, str(ROOT / "brain"))

import night_guard  # noqa: E402
import night_plan  # noqa: E402
import night_saves  # noqa: E402
from util import folder_lock, load_json  # noqa: E402

KINDS = ("long", "fort", "drill", "batch", "gauntlet", "ground", "command")
LONG = ("long", "fort", "drill")
GAMES = {"gauntlet": "gauntlet_on", "ground": "siege_ground_on"}          # sub-commands of the slot's own bench
POLL_S = 10.0
END_BEFORE_S = 900           # a long run is asked to end this long before the night does (a save, a close: some 5 minutes)
GRACE_S = 600                # asked to stop: after this it is ended by force
GRACE_LONG_S = 2700          # ... a long run: its keeper's stop, two tries of a save of 10 minutes, the check
JUMP_S = 300                 # so long between two looks: the PC slept or its clock was set: nobody hung
GAMES_AGAIN_S = 120
UNTOLD_MAX = 10              # looks a minute apart at whether a slot's game runs, before a job is given up for it
HANG_MIN = 75                # no sign of life from a job for so long: it hangs (a long run ends itself after 60)
COLLECT_TRIES = 6            # a job that can't be told or cleared up: so many looks, then its slot is given up
SHORT_S = 600                # with less time than this left, no job is started
MEMORY_AGAIN_S = 300
MEMORY_GB, RESERVE_GB = 5.0, 2.0       # a slot not measured yet (one look, 24 Dec: 4.8 GB); measured: brain/fort_memory.py
FREE_GB = 10.0
BUSY = re.compile(r"(keeper|overseer|scenario_bench|scenario|night_long|night_queue|run_all|study_save|measure_speed|gauntlet)\.py", re.I)


def say(msg: str) -> None:
    line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}"
    try:
        print(line, flush=True)
    except (OSError, ValueError):            # (0.117: a full disk under the watchdog's resume.txt; the night goes on unheard)
        pass
    if LOG[0]:
        try:
            with LOG[0].open("a", encoding="utf-8") as f:
                f.write(line + "\n")
        except OSError:
            pass


LOG: list = [None]


def state_file() -> Path:
    """One place for the whole PC, so the watchdog finds a night that broke off: DF-AI's logs folder."""
    if os.environ.get("DFAI_NIGHT_STATE"):
        return Path(os.environ["DFAI_NIGHT_STATE"])
    for base in (ROOT.parent, Path.home() / "Documents"):
        if (base / "DF-AI" / "logs").is_dir():
            return base / "DF-AI" / "logs" / "night" / "night.json"
    return ROOT / "logs" / "night" / "night.json"


def write_json(path: Path, data) -> None:
    from dfhack import write_atomic
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(path, json.dumps(data, indent=1, ensure_ascii=False), sure=True)


# --- the plan ---------------------------------------------------------------------------------

def end_time(plan: dict, now: float) -> float:
    """When the night ends. ValueError when the plan doesn't say it well."""
    u, h = plan.get("until"), plan.get("hours")
    if (u is None) == (h is None):
        raise ValueError('the plan needs "until" (07:30) or "hours" (8), one of them')
    if h is not None:
        if isinstance(h, bool) or not isinstance(h, (int, float)) or not 0 < h <= 96:
            raise ValueError("hours: a number up to 96")
        return now + h * 3600
    m = re.fullmatch(r"(\d{1,2}):(\d\d)", str(u))
    at = datetime.fromtimestamp(now)
    try:
        end = at.replace(hour=int(m[1]), minute=int(m[2]), second=0, microsecond=0) if m else datetime.fromisoformat(str(u))
    except ValueError:
        raise ValueError(f"until: {u!r} is no time") from None
    if m and end <= at:
        end += timedelta(days=1)
    if end.timestamp() <= now:
        raise ValueError(f"until: {u} is past")
    return end.timestamp()


def check_plan(plan: dict) -> list[str]:
    """What is wrong with a plan; [] when nothing is."""
    from util import same_path
    if not isinstance(plan, dict) or not isinstance(plan.get("slots"), list) or not plan["slots"]:
        return ['the plan needs "slots", a list']
    wrong, seen, cfgs = [], [], []
    try:
        end_time(plan, time.time())
    except ValueError as e:
        wrong.append(str(e))
    if not plan.get("out"):
        wrong.append('the plan needs "out", a folder for the results')
    for i, s in enumerate(plan["slots"]):
        name = str(s.get("name") or i + 1) if isinstance(s, dict) else str(i + 1)
        if not isinstance(s, dict) or not s.get("slot_dir") or not s.get("game_dir") or not isinstance(s.get("jobs"), list) or not s["jobs"]:
            wrong.append(f"slot {name}: it needs slot_dir, game_dir and jobs")
            continue
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,30}", name) or name.casefold() in [x[0].casefold() for x in seen]:      # (Windows: A-1-long is a-1-long)
            wrong.append(f"slot {name}: a name of its own, letters and figures only")
        for other, sd, gd in seen:
            if same_path(s["slot_dir"], sd) or same_path(s["game_dir"], gd):
                wrong.append(f"slot {name}: the same folder or game as slot {other}")
        seen.append((name, s["slot_dir"], s["game_dir"]))
        slot, game = Path(s["slot_dir"]), Path(s["game_dir"])
        cfg = load_json(slot / "config.json", None)
        if not isinstance(cfg, dict):
            wrong.append(f"slot {name}: no config.json in {slot} (scenario_bench.py make-slot)")
            continue
        exe = cfg.get("df_launch")
        if not isinstance(exe, str) or not same_path(Path(exe.replace("\\", "/")).parent if os.name != "nt" else Path(exe).parent, game):
            wrong.append(f"slot {name}: its df_launch ({exe}) is not in {game}")
        wrong += [f"slot {name}: {w}" for w in night_plan.slot_wrong(cfg, s)]
        cfgs.append((name, cfg))
        for k, j in enumerate(s["jobs"], 1):
            why = bad_job(plan, s, j)
            if why:
                wrong.append(f"slot {name}, job {k}: {why}")
    return wrong + night_plan.ports(cfgs)


def bad_job(plan: dict, s: dict, j) -> str | None:
    if not isinstance(j, dict) or j.get("kind") not in KINDS:
        return f"kind must be one of {', '.join(KINDS)}"
    kind, slot = j["kind"], Path(s["slot_dir"])
    why = night_plan.job_wrong(slot, j)
    if why:
        return why
    if kind in LONG:
        if not (slot / "brain" / "night_long.py").is_file():
            return f"the code in {slot} has no night_long.py: it is older than 0.110"
        import night_long
        why = night_long.bad_job(long_job(s, j, time.time() + 3600, "x"))
        if why:
            return why
    if kind == "batch":
        if not (slot / "brain" / "scenario_bench.py").is_file():
            return f"no bench in {slot}"
        names = j.get("scenarios")
        if not isinstance(names, list) or not names:
            return "a batch needs scenarios"
        from scenario_defs import SCENARIOS
        import scenario_ruler
        theirs = "" if slot.resolve() == ROOT else "".join(_text(p) for p in (slot / "brain").glob("scenario_*.py"))
        bad = [n for n in names if not isinstance(n, str) or n in SCENARIOS and scenario_ruler.spends(n)
               or n not in SCENARIOS and f'"{n}"' not in theirs]
        if bad:
            return f"no such scenario, or one that spends tokens: {', '.join(map(str, bad))}"
    if kind in GAMES:
        if f'"{kind}"' not in _text(slot / "brain" / "scenario_bench.py"):
            return f"the bench in {slot} knows no {kind}"
        name = GAMES[kind]
        off = load_json(slot / "config.json", {}).get("switches_off")
        if not re.search(rf'"{name}":\s*True', _text(slot / "brain" / "scenario_long.py")) or isinstance(off, list) and name in off:
            return f"{name} is off in {slot}: its bench would refuse"
    if kind == "command" and not (isinstance(j.get("command"), list) and j["command"]):
        return "a command needs a list of words"
    if "--spend-tokens" in json.dumps(j):
        return "a night spends no tokens"
    if kind != "fort" and kind != "command":
        try:
            save_of(plan, s, j, sure=False)
        except ValueError as e:
            return str(e)
    return None


def save_of(plan: dict, s: dict, j: dict, sure: bool = True) -> str:
    """The source save of a job as a path or a folder name. ValueError when it isn't there."""
    v = str(j.get("save") or s.get("save") or "")
    if not v:
        raise ValueError("no save named (in the job or its slot)")
    if v.startswith("point:"):
        if not plan.get("store"):
            raise ValueError('the plan names no "store" for its starting points')
        return str(night_saves.find(plan["store"], v[6:], sure=sure).resolve())
    p = Path(v) if Path(v).is_absolute() else Path(s["game_dir"]) / "save" / v
    if not (p / "world.sav").is_file():
        raise ValueError(f"no save at {p}")
    return v


def _text(p: Path) -> str:
    try:
        return Path(p).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def long_job(s: dict, j: dict, until: float, save: str) -> dict:
    d = {k: j[k] for k in ("years", "preset", "config", "drill") if j.get(k) is not None}
    if j.get("days") is not None:
        d["years"] = j["days"] / night_plan.YEAR_DAYS
    d.update(kind="fort" if j["kind"] == "fort" else "long", slot_dir=str(Path(s["slot_dir"]).resolve()), game_dir=s["game_dir"], until=until)
    if j["kind"] == "drill":
        d["drill"] = j.get("faults") or ["all"]
    if d["kind"] == "long":
        d["save"] = save
    return d


# --- the PC ---------------------------------------------------------------------------------------

def processes(run=subprocess.run) -> list[tuple[int, str, str]] | None:
    """(process id, name, command line) of every game and Python on this PC; None: it can't be told."""
    if os.name != "nt":
        out = []
        for p in Path("/proc").glob("[0-9]*"):
            line = night_guard.command_line(int(p.name))
            if line:
                out.append((int(p.name), Path(line.split(" ")[0]).name, line))
        return out
    try:
        r = run(["powershell", "-NoProfile", "-Command",
                 "[Console]::OutputEncoding = [Text.Encoding]::UTF8; "
                 "@(Get-CimInstance Win32_Process -ErrorAction Stop | Where-Object { $_.Name -match '^(python|pyw?\\.exe|Dwarf Fortress)' } | "
                 "ForEach-Object { [pscustomobject]@{ p = $_.ProcessId; n = $_.Name; c = [string]$_.CommandLine } }) | ConvertTo-Json -Compress"],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
        if r.returncode:
            return None
        rows = json.loads(r.stdout.strip() or "[]")
        return [(int(x["p"]), str(x["n"]), str(x["c"] or "")) for x in (rows if isinstance(rows, list) else [rows])]
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        return None


def family(rows, pid: int) -> set[int]:
    """This process, and the launcher above it (Windows' py.exe holds the same command line)."""
    line = next((c for p, _, c in rows if p == pid), None)
    tail = (line or "").split("night_queue.py")[-1]
    return {pid, os.getppid()} | {p for p, _, c in rows if line and "night_queue.py" in c and c.split("night_queue.py")[-1] == tail}


def busy(rows, mine=()) -> list[str]:
    """What is at work that a night must not disturb."""
    if rows is None:
        return ["which programs run on this PC can't be told"]
    own, out = family(rows, os.getpid()) | set(mine), []
    for pid, name, line in rows:
        if pid in own:
            continue
        if name.lower().startswith("dwarf fortress"):
            out.append(f"a game runs (process {pid})")
        elif name.lower().startswith("py"):
            m = BUSY.search(line)
            if m:
                out.append(f"{m[0]} runs (process {pid})")
    return out


def free_memory_gb() -> float | None:
    if os.name != "nt":
        try:
            m = re.search(r"MemAvailable:\s+(\d+)", Path("/proc/meminfo").read_text())
            return int(m[1]) * 1024 / 1e9 if m else None
        except OSError:
            return None
    import ctypes

    class M(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in "abcdefg"]
    m = M()
    m.length = ctypes.sizeof(M)
    return m.b / 1e9 if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)) else None


def game_need_gb(plan: dict, spec: dict) -> float:
    """(0.115) What this slot's game is given: the plan's own word, else what games were measured to take."""
    own = plan.get("memory_gb_per_game")
    if own:
        return float(own)
    try:
        import fort_memory
        if not fort_memory.check_on():
            return MEMORY_GB
        gb, sure = fort_memory.need(fort_memory.book(spec["slot_dir"]))
        # (a slot plays copies of any fort, young or old: never less than the largest measured on this PC)
        return max([gb, *(n for n, ok in map(fort_memory.need, fort_memory.books()) if ok)]) if sure else gb
    except Exception:  # noqa: BLE001
        return MEMORY_GB


def awake(yes: bool) -> None:
    """Windows doesn't go to sleep while the night runs."""
    if os.name == "nt":
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(ctypes.c_uint(0x80000001 if yes else 0x80000000))


# --- one slot's jobs --------------------------------------------------------------------------------

class SlotRun:
    """One slot: its jobs one after another. `d` is what the state file keeps of it."""

    def __init__(self, night: "Night", spec: dict, d: dict | None = None):
        self.n, self.spec, self.name = night, spec, spec["name"]
        self.d = d or {"next": 0, "job": None, "rows": []}
        self.proc = None
        self.not_before = 0.0
        self.said = None
        self.woke = self.games_at = 0.0
        self.untold = 0

    @property
    def finished(self) -> bool:
        return self.d["job"] is None and self.d["next"] >= len(self.spec["jobs"])

    # starting

    def command(self, j: dict, folder: Path, minutes: float, again: bool, ending: bool = False) -> list[str]:
        slot, py = Path(self.spec["slot_dir"]).resolve(), [sys.executable, "-u"]
        kind = j["kind"]
        if kind in LONG:
            if ending:
                return py + [str(slot / "brain" / "night_long.py"), "end", str(folder)]
            if not again:
                save = save_of(self.n.plan, self.spec, j) if kind != "fort" else ""
                write_json(folder / "job.json", long_job(self.spec, j, self.n.until - END_BEFORE_S, save))
            return py + [str(slot / "brain" / "night_long.py"), "run", str(folder)]
        if kind == "command":
            save = save_of(self.n.plan, self.spec, j) if j.get("save") or self.spec.get("save") else ""
            v = {"slot_dir": slot, "game_dir": self.spec["game_dir"], "save": save, "out_dir": folder, "minutes": int(minutes), "python": sys.executable}
            return [re.sub(r"\{(\w+)\}", lambda m: str(v.get(m[1], m[0])), str(w)) for w in j["command"]]
        save = save_of(self.n.plan, self.spec, j)
        common = ["--slot-dir", str(slot), "--game-dir", self.spec["game_dir"], "--save", save, "--minutes", str(int(minutes))]
        if kind in GAMES:
            return py + [str(slot / "brain" / "scenario_bench.py"), kind, *common, "--out", str(folder / "bench.json"), *map(str, j.get("args") or [])]
        common += ["--out-dir", str(folder)]
        left = [n for n in j["scenarios"]]
        for r in batch_rows(folder):                 # (taken up again: those told already are not played twice)
            if r.get("outcome") in ("pass", "fail", "void") and r.get("scenario") in left:
                left.remove(r["scenario"])
        more = (["--days", str(j["days"])] if j.get("days") else []) + (["--args", str(j["args"])] if j.get("args") else [])
        return py + [str(slot / "brain" / "scenario_bench.py"), "batch", "--scenarios", *left, *common, *more]

    def start(self, now: float, again: bool = False, ending: bool = False) -> None:
        """`again`: a job that broke off taken up where it was. `ending`: a fort whose runner died, saved and closed."""
        i = self.d["next"]
        j = self.spec["jobs"][i]
        folder = self.n.dir / f"{self.name}-{i + 1}-{j['kind']}"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "stop").unlink(missing_ok=True)
        job = {"i": i, "kind": j["kind"], "dir": str(folder), "started": now, "pid": None, "asked": None, "again": again,
               "ending": ending, "games": ((self.d.get("job") or {}).get("games") or []) if again or ending else []}
        try:
            if not (j["kind"] == "fort" and (again or ending)):
                there = self.n.games(self.spec)
                if there is None:
                    raise OSError("whether its game runs can't be told")
                if there:
                    raise OSError("its game already runs, and this night did not start it: left alone")
            self.mend(folder if again and j["kind"] in LONG else None)
            for old in ("result.json", "bench.json"):
                if (folder / old).is_file():
                    (folder / old).replace(folder / f"{Path(old).stem}-before.json")
            cmd = self.command(j, folder, (self.n.until - now) / 60 - 3, again, ending)
            if j["kind"] == "batch" and cmd[cmd.index("--scenarios") + 1] == "--slot-dir":
                self.d.update(job=None, next=i + 1)  # (every scenario was told before the night broke off)
                self.d["rows"].append(self.row({**job, "why": "all of it was played before the night broke off"}, 0))
                return self.n.keep()
            env = {k: v for k, v in os.environ.items() if k != "DFAI_LOG_DIR"}
            env["PYTHONIOENCODING"] = "utf-8"
            with (folder / "log.txt").open("a", encoding="utf-8") as out:
                self.proc = self.n.popen(cmd, cwd=self.spec["slot_dir"], env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=out,
                                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
                                         start_new_session=os.name != "nt")
        except (OSError, ValueError, KeyError) as e:
            self.d.update(job=None, next=i + 1)
            self.d["rows"].append(self.row({**job, "why": f"not started: {e}"}, None))
            self.not_before = now + 30
            say(f"{self.name}: job {i + 1} ({j['kind']}): not started: {e}")
            return self.n.keep()
        job["pid"], job["born"] = self.proc.pid, night_guard.born(self.proc.pid)
        self.d["job"] = job
        self.n.keep()                                # (at once: a night that breaks off here still knows whom it started)
        say(f"{self.name}: job {i + 1} of {len(self.spec['jobs'])} ({j['kind']}) "
            + ("taken up again" if again else "started") + f" (process {self.proc.pid}; {folder / 'log.txt'})")

    def mend(self, taken_up: Path | None = None) -> None:
        """Autosaves a run that died left aside, put back; never under a running game. `taken_up`: the job folder of
        the run that is gone on with: what lies aside for that very run stays there."""
        lies = night_saves.pending(self.spec["game_dir"])
        if taken_up and [b.name for b in lies] == [load_json(taken_up / "run.json", {}).get("run_id")]:
            return
        if lies:
            if self.n.games(self.spec) != []:
                raise OSError("its game runs, and a broken-off night's saves lie aside: close it first")
            got = night_saves.put_back(self.spec["game_dir"])
            say(f"{self.name}: a broken-off run's saves were cleared up: {got['back'] or 'nothing'} back in place")

    # watching

    def alive(self) -> bool:
        if self.proc is not None:
            return self.proc.poll() is None
        return self.n.alive(self.d["job"])

    def pulse(self) -> float:
        """The newest sign of life of the job: its log, the overseer's heartbeat and its cycles."""
        job = self.d["job"]
        best, folder = job["started"], Path(job["dir"])
        looks = [folder / "log.txt"]
        for d in self.rundirs():
            looks += [d / "heartbeat", *d.glob("forts/*/perf.jsonl")]
        for p in looks:
            try:
                best = max(best, p.stat().st_mtime)
            except OSError:
                pass
        return best

    def rundirs(self, every: bool = False) -> list[Path]:
        """The log folders the job's runs write (the two newest; `every` one of them)."""
        job = self.d["job"]
        if job is None:
            return []
        r = load_json(Path(job["dir"]) / "run.json", {})
        if r.get("logs"):
            return [Path(r["logs"])]
        out = []
        for d in (Path(self.spec["slot_dir"]) / "logs" / "scenario-runs").glob("*/"):
            try:
                if d.is_dir() and d.stat().st_ctime >= job["started"] - 5:
                    out.append(d)
            except OSError:
                pass
        out.sort(key=lambda d: d.stat().st_mtime)
        return out if every else out[-2:]

    def ask_stop(self, why: str, now: float) -> None:
        """A long run looks at `stop`; a bench run ends (void, its game closed) when its keeper is asked to."""
        job = self.d["job"]
        if job["asked"] is not None:
            return
        job["asked"], job["why"] = now, why
        say(f"{self.name}: job {job['i'] + 1} is asked to end: {why}")
        try:
            (Path(job["dir"]) / "stop").write_text(why, encoding="utf-8")
            if job["kind"] not in LONG:
                new = "stop-run" in _text(Path(self.spec["slot_dir"]) / "brain" / "scenario_bench.py")     # (else older than 0.110)
                for d in self.rundirs():
                    (d / ("stop-run" if new else "keeper-stop")).write_text(json.dumps({"by": "the night queue", "why": why}), encoding="utf-8")
        except OSError as e:
            say(f"{self.name}: it could not be asked ({e})")
        self.n.keep()

    def note_games(self, now: float) -> None:
        """Which game is this job's: there was none as it began, so what runs now was started by it. Kept with the
        time the process began: after a crash of the queue only that very one may be closed."""
        self.games_at, job = now, self.d["job"]
        for pid in self.n.games(self.spec) or []:
            one = [pid, night_guard.born(pid)]
            if one not in job["games"]:
                job["games"].append(one)
                self.n.keep()

    def its_games(self, sure: bool = False) -> list[int]:
        """The running games that are this job's (`sure`: only those seen while the queue was at work)."""
        known = [g for g in self.d["job"]["games"] if night_guard.same(*g)]
        return [g[0] for g in known] if sure or not self.watched else self.n.games(self.spec) or []

    @property
    def watched(self) -> bool:
        """This queue started the job's process itself (a queue taken up again knows only what the old one kept)."""
        return self.proc is not None

    def clear_up(self) -> str | None:
        """What a job that died, or was ended by force, left running: keeper, overseer, then its game. Why it is not
        all gone, or None. Never a real fort's: that is ended in order, or left (collect)."""
        left = []
        for d in self.rundirs():
            for f in ("keeper-wanted.json", "overseer-child.json"):
                pid = night_guard.marked(f, d)
                if pid and not self.n.kill(pid) and night_guard.marked(f, d):
                    left.append(f"process {pid} ({f}) could not be ended")
        for pid in self.its_games():
            if not self.n.kill(pid):
                left.append(f"its game (process {pid}) could not be closed")
        if not left:
            for d in self.rundirs():
                try:
                    (d / "keeper-wanted.json").unlink(missing_ok=True)
                except OSError as e:                 # (0.117: held open by another: told, or the slot came back here for ever)
                    left.append(f"{d / 'keeper-wanted.json'} could not be taken away ({type(e).__name__})")
        return "; ".join(left) or None

    def end_by_force(self) -> None:
        """The job and all it started. A real fort's: only the runner; its keeper and game go on."""
        job = self.d["job"]
        say(f"{self.name}: job {job['i'] + 1} is ended by force")
        job["forced"] = True
        if self.alive():
            (self.n.kill if job["kind"] != "fort" else self.n.kill_one)(job["pid"])
        if self.proc is not None:
            try:
                self.proc.wait(30)
            except subprocess.TimeoutExpired:
                pass

    def told(self) -> dict | None:
        """What the job itself said of its end; None: it died before it could."""
        job = self.d["job"]
        folder = Path(job["dir"])
        r = load_json(folder / "result.json", {})
        if r.get("outcome"):
            return r
        b = load_json(folder / "bench.json", {})
        if b.get("outcome") and b.get("ended"):       # (written after each part: whole only with its end)
            return b
        if self.proc is None or job.get("forced"):
            return None
        code = self.proc.poll()
        return {} if job["kind"] == "command" and code is not None and code >= 0 or job["kind"] in ("batch", *GAMES) and code in (0, 1, 2, 3) else None

    def drop_rest(self, why: str) -> None:
        for i in range(self.d["next"], len(self.spec["jobs"])):
            self.d["rows"].append({"slot": self.name, "job": i + 1, "kind": self.spec["jobs"][i]["kind"], "outcome": "not run", "why": why})
        self.d["next"] = len(self.spec["jobs"])
        self.n.keep()

    def step(self, now: float) -> None:
        job = self.d["job"]
        if job is not None:
            if not self.alive():
                return self.collect_or_drop(now)
            if now - self.games_at >= GAMES_AGAIN_S:
                self.note_games(now)
            if job["asked"] is None:
                quiet = now - max(self.pulse(), job["started"], self.woke)
                if self.n.stopping:
                    self.ask_stop(self.n.stopping, now)
                elif quiet > self.n.hang_s:
                    self.ask_stop(f"no sign of life for {quiet / 60:.0f} minutes", now)
                elif now >= self.n.until - (0 if job["kind"] in LONG else GRACE_S / 2):
                    self.ask_stop("the night is over", now)
            elif now - max(job["asked"], self.woke) >= (GRACE_LONG_S if job["kind"] in LONG else GRACE_S):
                self.end_by_force()
                self.collect_or_drop(now)
            return
        if self.finished or now < self.not_before:
            return
        left = self.n.until - now
        if self.n.stopping or left < SHORT_S + (END_BEFORE_S if self.spec["jobs"][self.d["next"]]["kind"] in LONG else 0):
            return self.drop_rest(self.n.stopping or "no time left")
        gb = self.n.memory()
        need = game_need_gb(self.n.plan, self.spec)
        if gb is not None and gb < need + self.n.reserve_gb:
            self.not_before = now + MEMORY_AGAIN_S
            if self.said != "memory":
                say(f"{self.name}: only {gb:.1f} GB of memory free: it waits for {need + self.n.reserve_gb:.3g}")
            self.said = "memory"
            return
        if self.n.games(self.spec) is None and self.untold < UNTOLD_MAX:
            self.untold += 1                         # (Windows can't read a process that just starts or ends)
            self.not_before = now + 60
            return
        self.said, self.untold = None, 0
        self.start(now)

    def row(self, job: dict, code, told: dict | None = None) -> dict:
        out = {"slot": self.name, "job": job["i"] + 1, "kind": job["kind"], "dir": job["dir"], "code": code,
               "started": f"{datetime.fromtimestamp(job['started']):%Y-%m-%d %H:%M}"}
        r = load_json(Path(job["dir"]) / "result.json", {})
        rows = batch_rows(Path(job["dir"]))
        one = load_json(Path(job["dir"]) / "bench.json", {})
        out["logs"] = [str(d) for d in self.rundirs(every=True)]
        if one.get("outcome") and not one.get("ended"):
            out.update(outcome="broke", why=f"it ended with {code} in the middle; parts played: {len(one.get('parts') or [])} (bench.json)")
        elif one.get("outcome"):
            out.update(outcome=one["outcome"], why="; ".join(map(str, one.get("reasons") or [])), deaths=len(one["deaths"]) if isinstance(one.get("deaths"), list) else None,
                       trouble=one.get("trouble"))
        elif r:
            out.update({k: r.get(k) for k in ("outcome", "why", "years", "hours", "ticks_s", "deaths", "trouble", "alerts", "flags", "drill",
                                             "run_saves", "source_untouched")})
        elif rows:
            n = {k: sum(x.get("outcome") == k for x in rows) for k in ("pass", "fail", "void")}
            told_of = {x.get("scenario") for x in rows}
            missing = [x for x in self.spec["jobs"][job["i"]].get("scenarios") or [] if x not in told_of]
            out.update(outcome="broke" if missing else "done", runs=rows, why=", ".join(f"{v} {k}" for k, v in n.items())
                       + (f"; it ended with {code}, never told of: {', '.join(missing)}" if missing else ""))
        elif job["kind"] == "command" and code is None and not job.get("why"):
            out.update(outcome="void", why="it ended while the queue was taken up again: with what code, nobody saw (its log.txt)")
        else:
            out.update(outcome="done" if code == 0 else "broke", why=job.get("why") or ("" if code == 0 else f"it ended with {code} and left no result: "
                                                                                                    + last_line(Path(job["dir"]) / "log.txt")))
        if job.get("forced"):
            out.update(outcome="broke", why=f"ended by force: {job.get('why')}")
        return out

    failed = 0

    def collect_or_drop(self, now: float) -> None:
        """(0.117) A job that can't be told or cleared up (a file held open, a torn result) costs its slot, never the
        night: without an end the other slots' summary would not be written and the watchdog kept off the forts."""
        try:
            self.collect(now)
            self.failed = 0
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
            self.failed += 1
            job = self.d["job"]
            if job is None or self.failed < COLLECT_TRIES:
                raise
            why = f"it could not be cleared up: {type(e).__name__}: {str(e)[:200]}"
            self.d["rows"].append({"slot": self.name, "job": job["i"] + 1, "kind": job["kind"], "dir": job["dir"], "outcome": "broke", "why": why,
                                   "trouble": ["what it left running, and saves lying aside, were not looked after"]})
            self.d.update(job=None, next=job["i"] + 1)
            self.proc, self.failed = None, 0
            say(f"{self.name}: nothing more is started here: {why}")
            self.drop_rest(why)

    def not_ours(self) -> bool:
        """(0.117) A game of this fort runs that no keeper plays and the night never saw as its own: the owner may have opened it."""
        there = self.n.games(self.spec)
        return bool(there) and not self.keepers() and not set(there) & set(self.its_games(sure=True))

    def collect(self, now: float) -> None:
        job, held = self.d["job"], None
        if job.get("forced") and self.alive():       # (0.117: nothing else is started beside it)
            held = f"its runner (process {job['pid']}) could not be ended"
        told = self.told()
        if told is None and job["kind"] == "fort" and not held and self.not_ours():
            held = "a game of this fort runs that the night can't tell for its own: left alone"
            job["why"] = job.get("why") or held
        if told is None and job["kind"] == "fort" and not held and (self.n.games(self.spec) != [] or self.keepers()):
            # a real fort plays on without its runner: ended in order by another, never by force
            if not job.get("ending") and now < self.n.until + 2 * GRACE_LONG_S:
                say(f"{self.name}: job {job['i'] + 1}: its runner is gone, the fort is not: it is saved and closed by another")
                return self.start(now, again=True, ending=True)
            held = "its fort still runs: left as it is. Needs you: save and close it by hand"
        row = self.row(job, self.proc.poll() if self.proc is not None else None, told)
        if job["kind"] != "fort" and (told is None or told.get("game_closed") is False or job["kind"] == "command"
                                      or job["kind"] == "batch" and batch_left(Path(job["dir"]))):
            had = self.its_games()
            why = self.clear_up()
            if why:
                held = (held + "; " if held else "") + f"what it left running could not be ended: {why}"
            elif had:
                row["trouble"] = (row.get("trouble") or []) + ["its game was still running and was closed"]
        if told and told.get("left_open"):
            held = "its fort still runs: " + str(told["left_open"])
        elif told and job["kind"] == "fort" and told.get("game_closed") is False:      # (0.117: a real fort's is never ended by force)
            held = "its fort's game could not be closed: left as it is. Needs you: close it by hand"
        self.d.update(job=None, next=job["i"] + 1)
        self.d["rows"].append(row)
        self.proc = None
        try:
            if not held:
                self.mend()
        except (OSError, ValueError, KeyError) as e:
            held = f"the fort's own autosaves are still aside: {e}"
        self.not_before = now + 30
        say(f"{self.name}: job {job['i'] + 1} ({job['kind']}): {row['outcome']}: {row.get('why')}")
        if held:
            row["trouble"] = (row.get("trouble") or []) + [held]
            say(f"{self.name}: nothing more is started here: {held}")
            self.drop_rest(held)
        self.n.keep()

    def keepers(self) -> list[int]:
        return [p for d in self.rundirs() if (p := night_guard.marked("keeper-wanted.json", d))]


def batch_left(folder: Path) -> bool:
    """Did a run of the batch start a game and not close it (or die without a word)?"""
    for f in Path(folder).glob("*-batch*/batch.json"):
        for i, r in enumerate(load_json(f, {}).get("runs") or [], 1):
            if r.get("outcome") in ("not run", "skipped"):
                continue
            one = load_json(f.parent / f"{i}-{r.get('scenario')}.json", {})
            if not one.get("outcome") or one.get("game_closed") is False:
                return True
    return False


def last_line(p: Path) -> str:
    rows = [x.strip() for x in _text(p).splitlines() if x.strip()]
    return rows[-1][:200] if rows else "its log is empty"


def batch_rows(folder: Path) -> list[dict]:
    out = []
    for f in sorted(Path(folder).glob("*-batch*/batch.json")):
        out += [r for r in load_json(f, {}).get("runs") or [] if isinstance(r, dict)]
    return out


# --- the night ------------------------------------------------------------------------------------------

class Night:
    def __init__(self, plan: dict, until: float, folder: Path, state: Path, slots: dict | None = None, started: float | None = None,
                 clock=time.time, sleep=time.sleep, popen=subprocess.Popen, memory=free_memory_gb, stopping: str | None = None):
        self.plan, self.until, self.dir, self.state = plan, until, Path(folder), Path(state)
        self.clock, self.sleep, self.popen, self.memory = clock, sleep, popen, memory
        self.started = started or clock()
        self.stopping = stopping
        self.hang_s = 60 * float(plan.get("hang_min") or HANG_MIN)
        self.reserve_gb = float(plan.get("memory_reserve_gb") or RESERVE_GB)
        specs = [{**s, "name": str(s.get("name") or i + 1)} for i, s in enumerate(plan["slots"])]
        self.slots = [SlotRun(self, s, (slots or {}).get(s["name"])) for s in specs]
        for i, s in enumerate(self.slots):
            s.not_before = clock() + i * float(plan.get("stagger_s", 120))
        self.phase = "running"

    kill = staticmethod(lambda pid: night_guard.kill(pid, tree=True))
    kill_one = staticmethod(lambda pid: night_guard.kill(pid))

    @staticmethod
    def alive(job: dict) -> bool:
        """A job taken over from a queue that died: that very process, by its number and its beginning."""
        return night_guard.same(job.get("pid"), job.get("born"))

    @staticmethod
    def games(spec: dict) -> list[int] | None:
        """The processes of this slot's own game."""
        import revive
        exe = load_json(Path(spec["slot_dir"]) / "config.json", {}).get("df_launch")
        return revive._exe_pids(exe, subprocess.run) if isinstance(exe, str) else None

    def keep(self) -> None:
        write_json(self.state, {"phase": self.phase, "pid": os.getpid(), "tool": str(THIS), "python": sys.executable, "dir": str(self.dir),
                                "started": self.started, "until": self.until, "stopping": self.stopping, "until_text": f"{datetime.fromtimestamp(self.until):%Y-%m-%d %H:%M}",
                                "plan": self.plan, "slots": {s.name: s.d for s in self.slots}})

    def take_up(self) -> None:
        for s in self.slots:
            try:
                self.take_up_one(s)
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
                s.d["job"] = None
                s.drop_rest(f"its job could not be taken up again: {type(e).__name__}: {str(e)[:200]}")

    def take_up_one(self, s: SlotRun) -> None:
        """After a crash: a job whose process still lives is watched on, another begun again where it was."""
        job = s.d.get("job")
        if not job or s.alive():
            return
        now, kind = self.clock(), job["kind"]
        if s.told() is not None or self.stopping or job.get("ending") or self.until - now < SHORT_S + END_BEFORE_S:
            s.collect(now)
            return
        if kind == "command" or kind == "fort" and s.not_ours():      # (0.117: a command that ended meanwhile is never run twice)
            s.collect(now)
            return
        if kind != "fort":
            why = s.clear_up()                       # (the queue and its runner killed, the game not)
            there = [] if why else self.games(s.spec)
            if why or there != []:
                # nobody knows whose it is: hours later it may be the owner's own
                job["why"] = why or "a game of this slot runs that the night can't tell for its own: left alone"
                s.collect(now)
                return
        s.start(now, again=(Path(job["dir"]) / "run.json").is_file() or kind == "batch")

    def run(self) -> int:
        ask = self.state.with_name("night-stop")
        self.keep()
        awake(True)
        last = self.clock()
        try:
            while not all(s.finished for s in self.slots):
                try:
                    if ask.exists():
                        self.stopping = "the night was asked to stop"
                        try:
                            ask.unlink(missing_ok=True)
                            self.keep()
                        except OSError:              # (still open in the one that wrote it: the next look)
                            pass
                    now = self.clock()
                    if not 0 <= now - last <= JUMP_S:
                        say(f"The clock went from {datetime.fromtimestamp(last):%H:%M} to {datetime.fromtimestamp(now):%H:%M} between two looks "
                            "(the PC slept?): nobody is taken for hanging because of it.")
                        for s in self.slots:
                            s.woke = now
                            if s.d["job"] and (s.d["job"]["asked"] or 0) > now:      # (set back: its grace goes on from now)
                                s.d["job"]["asked"] = now
                    last = now
                    for s in self.slots:
                        try:
                            s.step(self.clock())     # (0.117: another slot's start or end may have taken minutes)
                        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:      # one slot's trouble never ends the others' night
                            say(f"{s.name}: {type(e).__name__}: {str(e)[:300]}")
                    self.sleep(POLL_S)
                except KeyboardInterrupt:
                    if not self.stopping:
                        say("Stopping: every game is saved and closed first (some minutes). Please wait.")
                    self.stopping = "stopped by hand"
        finally:
            awake(False)
        for step in (self.summary, self.over, self.morning):
            try:
                step()
            except Exception as e:  # noqa: BLE001  (every game is closed: a night always ends, or the watchdog keeps off the forts)
                say(f"{step.__name__} failed: {type(e).__name__}: {str(e)[:300]}")
        return 0

    def over(self) -> None:
        self.phase = "done"
        for k in range(6):
            try:
                return self.keep()
            except OSError:
                if k == 5:
                    raise
                self.sleep(POLL_S)

    def morning(self) -> None:
        f = ROOT / "tools" / "morning.py"
        logs = [x for s in self.slots for r in s.d["rows"] for x in r.get("logs") or [] if Path(x).is_dir()]
        if not f.is_file():
            return
        last = sorted(p for p in self.dir.parent.glob("*-night/morning.json") if p.parent != self.dir)
        cmd = [sys.executable, str(f), *dict.fromkeys(logs), "--since", f"{datetime.fromtimestamp(self.started):%Y-%m-%dT%H:%M}",
               "--night", str(self.dir), "--out", str(self.dir), *(["--before", str(last[-1])] if last else [])]
        try:
            with (self.dir / "morning-log.txt").open("w", encoding="utf-8") as out:
                code = subprocess.run(cmd, stdout=out, stderr=out, timeout=1200,
                                      env={**os.environ, "PYTHONIOENCODING": "utf-8"}).returncode
            say(f"The morning report ended with {code} ({self.dir / 'morning-log.txt'})")
        except (OSError, subprocess.SubprocessError) as e:
            say(f"The morning report did not run: {e}")

    def summary(self) -> None:
        rows = [r for s in self.slots for r in s.d["rows"]]
        now = self.clock()
        data = {"started": f"{datetime.fromtimestamp(self.started):%Y-%m-%d %H:%M}", "ended": f"{datetime.fromtimestamp(now):%Y-%m-%d %H:%M}",
                "hours": round((now - self.started) / 3600, 1), "plan": self.plan, "rows": rows}
        write_json(self.dir / "summary.json", data)
        text = summary_text(data)
        (self.dir / "summary.md").write_text(text, encoding="utf-8")
        say("\n" + text)


def summary_text(d: dict) -> str:
    rows = d["rows"]
    names = {(str(s.get("name") or i + 1), k): j.get("name") for i, s in enumerate((d.get("plan") or {}).get("slots") or [])
             for k, j in enumerate(s.get("jobs") or [], 1) if isinstance(j, dict)}
    years = sum(r.get("years") or 0 for r in rows)
    out = [f"# The night of {d['started']} to {d['ended']} ({d['hours']} h)", "",
           f"{len(rows)} jobs, {years:.1f} game years, {sum(r.get('outcome') == 'broke' for r in rows)} broke, "
           f"{sum(r.get('outcome') == 'not run' for r in rows)} not run.", "",
           "| Slot | Job | Result | Years | Ticks/s | Dead | Why |", "|---|---|---|---|---|---|---|"]
    for r in rows:
        dead = r.get("deaths") if r.get("runs") is None else sum(x.get("deaths") or 0 for x in r["runs"])
        out.append(f"| {r['slot']} | {r['job']} {names.get((r['slot'], r['job'])) or r['kind']} | {r.get('outcome')} | {_n(r.get('years'))} | {_n(r.get('ticks_s'))} | {_n(dead)} | "
                   f"{str(r.get('why') or '').replace('|', '/')} |")
    notes = []
    for r in rows:
        head = f"{r['slot']} {r['job']}"
        if r.get("source_untouched") is False:
            notes.append(f"- **{head}: THE SOURCE SAVE CHANGED**")
        notes += [f"- {head}: trouble: {t}" for t in r.get("trouble") or []]
        notes += [f"- {head}: {t}" for t in r.get("alerts") or []]
        notes += [f"- {head}: drill {x['fault']}: {x['outcome']}: {x['why']}" for x in r.get("drill") or []]
        notes += [f"- {head}: {x['scenario']}: {x['outcome']}" + (f": {'; '.join(map(str, x.get('reasons') or []))}" if x['outcome'] != 'pass' else "")
                  for x in r.get("runs") or []]
        notes += [f"- {head}: check: {t}" for t in (r.get("flags") or [])[:6]]
    return "\n".join(out + ([""] + notes if notes else [])) + "\n"


def _n(v) -> str:
    return "-" if v is None else f"{v:g}"


# --- the commands -------------------------------------------------------------------------------------------

def in_the_way(plan: dict, rows, memory: float | None) -> list[str]:
    out = busy(rows)
    n = len(plan["slots"])
    need = sum(game_need_gb(plan, s) for s in plan["slots"]) + float(plan.get("memory_reserve_gb") or RESERVE_GB)
    if memory is None:
        out.append("the free memory can't be told")
    elif memory < need:
        out.append(f"{memory:.1f} GB of memory free; {n} games need {need:.3g} (close programs, or fewer slots)")
    disks = {}
    for p in [plan["out"], *(s["game_dir"] for s in plan["slots"]), *(s["slot_dir"] for s in plan["slots"])]:
        gb = night_guard.free_gb(Path(p))
        if gb is not None and gb < FREE_GB:
            disks[Path(p).anchor] = gb
    return out + [f"only {gb:.1f} GB free on {d}" for d, gb in disks.items()]


def read_plan(path) -> dict:
    d = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if not isinstance(d, dict):
        raise ValueError("no plan")
    return d


def cmd_check(plan: dict) -> int:
    wrong = check_plan(plan)
    for w in wrong:
        say(f"WRONG: {w}")
    if wrong:
        return 3
    until = end_time(plan, time.time())
    say(f"The night would end at {datetime.fromtimestamp(until):%a %H:%M}, results under {plan['out']}")
    for s in plan["slots"]:
        for i, j in enumerate(s["jobs"], 1):
            say(f"  {s.get('name')}: {i}. " + ", ".join(f"{k} {v}" for k, v in j.items() if k != "look"))
        said = night_plan.length(s["jobs"], (until - time.time()) / 60)
        if said:
            say(f"  {s.get('name')}: {said}")
    way = in_the_way(plan, processes(), free_memory_gb())
    for w in way:
        say(f"IN THE WAY: {w}")
    if not way:
        say("Nothing is in the way.")
    return 2 if way else 0


def cmd_run(plan: dict, state: Path) -> int:
    if not night_guard.on("night_queue_on"):
        say("The night queue is switched off (night_queue_on).")
        return 2
    lock = folder_lock(state.parent)
    if lock is None:
        say("Another night is at work.")
        return 2
    try:
        code = cmd_check(plan)
        if code:
            say("Not started.")
            return code
        old = load_json(state, {})
        if old.get("phase") == "running":
            say(f"(The last night, {old.get('dir')}, broke off and is not gone on with.)")
        now = time.time()
        folder = Path(plan["out"]).resolve() / f"{datetime.now():%Y%m%d-%H%M}-night"
        folder.mkdir(parents=True)
        LOG[0] = folder / "night.log"
        state.with_name("night-stop").unlink(missing_ok=True)        # (an old one)
        write_json(folder / "plan.json", plan)
        say(f"The night begins: {len(plan['slots'])} slots; results in {folder}")
        return Night(plan, end_time(plan, now), folder, state).run()
    finally:
        lock.close()


def cmd_resume(state: Path) -> int:
    lock = folder_lock(state.parent)
    if lock is None:
        say("The night is at work already.")
        return 0
    try:
        d = load_json(state, {})
        if d.get("phase") != "running":
            say("There is no night to go on with.")
            return 0
        LOG[0] = Path(str(d.get("dir"))) / "night.log"
        ask = state.with_name("night-stop")
        # a stop asked while no queue was at work holds; switched off meanwhile: only cleared up, so that the
        # watchdog gets a night that has ended and looks after the forts again
        why = d.get("stopping") or ("the night was asked to stop" if ask.exists() else None) or (
            None if night_guard.on("night_queue_on") else "the night queue was switched off")
        ask.unlink(missing_ok=True)
        try:
            n = Night(d["plan"], d["until"], d["dir"], state, d["slots"], d["started"], stopping=why)
        except Exception as e:  # noqa: BLE001  (never a state that keeps the watchdog off the forts for ever)
            write_json(state, {**d, "phase": "broken"})
            say(f"The night's state can't be read ({type(e).__name__}: {str(e)[:200]}): it is given up. Look at {d.get('dir')}")
            return 1
        say("The night broke off: " + (f"it is only cleared up ({why})." if why else "it is taken up again."))
        n.take_up()
        return n.run()
    finally:
        lock.close()


def cmd_status(state: Path) -> int:
    d = load_json(state, {})
    if not d:
        say("No night has been run.")
        return 0
    lock = folder_lock(state.parent)
    if lock is not None:
        lock.close()
    say(f"{d.get('phase')}{' (but no queue is at work)' if lock is not None and d.get('phase') == 'running' else ''}, "
        f"until {d.get('until_text')}, {d.get('dir')}")
    for name, s in (d.get("slots") or {}).items():
        j = s.get("job")
        say(f"  {name}: " + (f"job {j['i'] + 1} ({j['kind']})" if j else "between jobs or done") + f"; {len(s.get('rows') or [])} done")
    return 0


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(formatter_class=argparse.RawDescriptionHelpFormatter, description=__doc__)
    ap.add_argument("cmd", choices=["check", "run", "resume", "stop", "status"])
    ap.add_argument("plan", nargs="?")
    a = ap.parse_args(argv)
    state = state_file()
    if a.cmd in ("check", "run"):
        try:
            plan = read_plan(a.plan or "night-plan.json")
        except (OSError, ValueError) as e:
            say(f"The plan can't be read: {e}")
            return 3
        return cmd_check(plan) if a.cmd == "check" else cmd_run(plan, state)
    if a.cmd == "stop":
        state.parent.mkdir(parents=True, exist_ok=True)
        (state.parent / "night-stop").write_text(datetime.now().isoformat(), encoding="utf-8")
        say("Asked: every game is saved and closed (some minutes).")
        return 0
    return cmd_resume(state) if a.cmd == "resume" else cmd_status(state)


if __name__ == "__main__":
    sys.exit(main())
