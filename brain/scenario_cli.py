"""The scenario bench's command line, its parts that play nothing (0.109, out of brain/scenario_bench.py,
which imports them all): the staging's arguments read, Ctrl+C, where a result may be written, a finished
run's row, the table, the long help texts. Imports nothing of the bench's."""

from __future__ import annotations

import json
import re
import signal
import subprocess
import time
from datetime import datetime
from pathlib import Path

EXIT = {"pass": 0, "fail": 1, "void": 2}


def say(msg: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {msg}", flush=True)


def parse_args(text: str | None) -> dict:
    """The staging's arguments: name=value,name=value, or JSON (also as Windows
    PowerShell hands it on, its quotes dropped: {count:3})."""
    if not text:
        return {}
    try:
        d = json.loads(text)
    except ValueError:
        d = {}
        for part in re.sub(r"^\s*\{|\}\s*$", "", text).split(","):
            m = re.fullmatch(r"\s*(\w+)\s*[=:]\s*([\w.-]+)\s*", part)
            if not m:
                raise ValueError(f"not name=value: {part.strip() or text!r}") from None
            try:
                d[m[1]] = json.loads(m[2])
            except ValueError:
                d[m[1]] = m[2]
    if not isinstance(d, dict):
        raise ValueError("needs name=value, or a JSON object")
    return d


class Stop:
    """Ctrl+C inside this block only sets `asked` (and says so): the run at work got
    it from the same console, and stops its overseer and closes its game itself."""

    def __init__(self, msg: str):
        self.msg, self.asked, self.old = msg, False, None

    def _hit(self, *_a) -> None:
        if not self.asked:
            say(self.msg)
        self.asked = True

    def __enter__(self):
        try:
            self.old = signal.signal(signal.SIGINT, self._hit)
        except ValueError:                   # (not the main thread: nothing to catch)
            pass
        return self

    def __exit__(self, *_a) -> None:
        if self.old is not None:
            signal.signal(signal.SIGINT, self.old)

    def wait(self, proc) -> int:
        while True:
            try:                             # (short waits: Windows tells of Ctrl+C only between them)
                return proc.wait(0.5)
            except subprocess.TimeoutExpired:
                continue

    def pause(self, seconds: float, sleep=time.sleep) -> None:
        end = time.monotonic() + seconds
        while not self.asked and (left := end - time.monotonic()) > 0:
            sleep(min(left, 0.5))


def bad_out(out: Path, game=None, save=None) -> str | None:
    """Why a result may not be written at `out`, or None. Never inside a save, a
    folder of saves or the game: a result written over a world.sav is a lost fort."""
    out = Path(out).resolve()
    if out.suffix.lower() != ".json":
        return "it must end in .json"
    near = [Path(game)] if game else []
    if save and Path(save).is_absolute():
        near.append(Path(save))
    for p in near:
        if out.is_relative_to(p.resolve()):
            return f"it lies inside {p}"
    for d in out.parents:
        try:
            if (d / "world.sav").exists() or any(True for _ in d.glob("*/world.sav")):
                return f"{d} is a save or holds saves"
        except OSError:
            continue
    return None


def result_row(scenario: str, s: dict, out: Path) -> dict:
    """What a finished run wrote; nothing written counts as void."""
    try:
        r = json.loads(out.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        r = {"reasons": [f"no result was written ({type(e).__name__})"]}
    if not isinstance(r, dict):
        r = {"reasons": ["the result file did not contain a result object"]}
    if r.get("outcome") not in EXIT:
        r["outcome"] = "void"
    probe_line = r.get("probe_line")
    if scenario == "p1_recovery" and r.get("parts"):
        part = next((piece for piece in r["parts"] if piece.get("name") == scenario), {})
        if part.get("outcome") == r["outcome"] and (r["outcome"] == "void" or part.get("rewound") and part.get("checkpoint")):
            probe_line = part.get("probe_line")
    return {"scenario": scenario, "slot_dir": s["slot_dir"], "save": s["save"], "result": str(out),
            "outcome": r["outcome"], "reasons": r.get("reasons") or [], "chain": r.get("chain"),
            "played_days": r.get("played_days"), "minutes": r.get("minutes"), "deaths": len(r.get("deaths") or []),
            "deaths_by_cause": r.get("deaths_by_cause"), "copy": r.get("copy"),
            **({"probe_code": probe_line.split()[0], "probe_line": probe_line} if isinstance(probe_line, str) and probe_line.strip() else {}),
            **({"dry_run": True} if r.get("dry_run") is True else {}),
            **({"checkpoint": r["checkpoint"]} if r.get("checkpoint") else {}),
            **({"processes": r["processes"]} if r.get("processes") else {})}


def table(rows: list[dict], first: str = "scenario") -> str:
    """One line a run: the name, the verdict, the game days played, the dead, why."""
    w = max([len(first)] + [len(str(r[first])) for r in rows])
    lines = [f"{first:{w}}  result   days  dead    min  reason", "-" * (w + 45)]
    for r in rows:
        days = r.get("played_days")
        lines.append(f"{str(r[first]):{w}}  {r['outcome'].upper():7} {'-' if days is None else format(days, '.1f'):>5} "
                     f"{'-' if r.get('deaths') is None else r['deaths']:>5} "
                     f"{'-' if r.get('minutes') is None else format(r['minutes'], '.1f'):>6}  {'; '.join(str(x) for x in r.get('reasons') or [])}")
    return "\n".join(lines)


BATCH_HELP = r"""Several scenarios one after another in one slot (a void or a fail does not stop the rest):

    python brain\scenario_bench.py batch --scenarios smoke goblins stranded mood --slot-dir "D:\DF-AI-B" --game-dir "D:\DF-B" --save region4 --out-dir "D:\results"

or one scenario on several slots at once:

    python brain\scenario_bench.py batch --scenario goblins --slots slots.json --out-dir "D:\results"

A table with pass, fail or void and the reason ends it. Ctrl+C once: the run at work
stops its overseer and closes its game (a minute or two), and no other is started."""
CLEAN_HELP = r"""The copies ("AI Run ...") the runs left in a game's save folder, with their sizes:

    python brain\scenario_bench.py clean --game-dir "D:\DF-B"
    python brain\scenario_bench.py clean --game-dir "D:\DF-B" --delete

--delete deletes them for good, and only folders that carry the bench's own mark
(ai-scenario.json, naming that very folder); none while that game or a run is on."""
