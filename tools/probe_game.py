r"""Play the seven Round 3 probe batches in order on fresh copies of one save.

    python tools\probe_game.py --slot-dir SLOT --game-dir GAME --save SAVE --out-dir RESULTS

The default check reads the paths and lists the jobs. Add --start to play. Each
run writes its bench result and one numbered verdict in probes.txt. Ctrl+C lets
the bench close the active game, then the remaining trials are listed as void.
Use --trial-args for surveyed coordinates and native IDs specific to the save.
"""

from __future__ import annotations

import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import mkdtemp

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "brain"))

from dfhack import write_atomic  # noqa: E402
import scenario_bench as bench  # noqa: E402


CODE = re.compile(r"P([1-7])\.([1-9][0-9]*)")
LABEL = {"pass": "SHOWN", "fail": "NOT SHOWN", "void": "VOID"}


def job_list(scenarios):
    groups = {group: {} for group in range(1, 8)}
    for name, scene in scenarios.items():
        code = scene.get("probe_code")
        if code is None:
            continue
        match = CODE.fullmatch(code)
        if not match:
            raise ValueError(f"invalid trial ID {code!r} for {name}")
        group, trial = map(int, match.groups())
        if trial in groups[group]:
            raise ValueError(f"two scenarios use {code}")
        groups[group][trial] = name
    for group, trials in groups.items():
        if not trials or sorted(trials) != list(range(1, len(trials) + 1)):
            raise ValueError(f"P{group} needs a complete numbered list of scenarios")
    return [(f"P{group}.{trial}", trials[trial]) for group, trials in groups.items() for trial in sorted(trials)]


def read_result(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, TypeError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def line_for(code, name, row):
    result = read_result(row.get("result"))
    outcome, line = row.get("outcome"), result.get("probe_line")
    checkpoint = None
    if name == "p1_recovery" and result:
        checkpoint = next((part for part in result.get("parts", []) if part.get("name") == name), {})
        line = checkpoint.get("probe_line")
    missing_checkpoint = checkpoint is not None and not (checkpoint.get("checkpoint") and checkpoint.get("rewound"))
    if result.get("dry_run"):
        reason = "offline fixture"
    elif result and checkpoint is None and result.get("scenario") != name:
        reason = "result names a different scenario"
    elif outcome in ("pass", "fail") and not result.get("copy"):
        reason = "no native save-copy evidence"
    elif outcome in ("pass", "fail") and missing_checkpoint:
        reason = "missing verified checkpoint or rewind"
    elif outcome in LABEL and isinstance(line, str) and line.startswith(f"{code} {LABEL[outcome]}:"):
        return outcome, " ".join(line.split())
    elif outcome in ("pass", "fail"):
        reason = "missing numbered native verdict"
    else:
        reason = ". ".join(map(str, row.get("reasons") or ["no verdict was recorded"]))
    return "void", f"{code} VOID: readings=0. {' '.join(reason.split())}"


def write_page(out, jobs):
    batch = read_result(out / "batch.json")
    rows = {row["scenario"]: row for row in batch.get("runs", [])}
    judged = [line_for(code, name, rows.get(name, {})) for code, name in jobs]
    write_atomic(out / "probes.txt", "\n".join(line for _, line in judged) + "\n")
    outcomes = {outcome for outcome, _ in judged}
    return 1 if "fail" in outcomes else 2 if "void" in outcomes else 0


def check_paths(a):
    game = Path(a.game_dir).resolve()
    slot = Path(a.slot_dir).resolve()
    cfg = read_result(slot / "config.json")
    exe = Path(cfg.get("df_launch") or "")
    if exe.resolve().parent != game or not exe.is_file() or not cfg.get("dfhack_port"):
        raise ValueError(f"{slot / 'config.json'} must name this game's executable and DFHack port")
    if not (slot / "brain" / "scenario_bench.py").is_file():
        raise ValueError(f"no scenario bench in {slot}")
    if not (game / "prefs" / "portable.txt").is_file():
        raise ValueError(f"{game} must be portable")
    source = (game / "save" / a.save).resolve()
    if not (source / "world.sav").is_file():
        raise ValueError(f"no world.sav in {source}")
    a.save = str(source)
    why = bench.bad_out(Path(a.out_dir) / "batch.json", game, source)
    if why:
        raise ValueError(f"--out-dir {a.out_dir}: {why}")


def launch_trial(cmd, popen, arguments):
    if cmd[3:6] == ["run", "--scenario", "p1_recovery"]:
        cmd = [*cmd[:3], "gauntlet", "--dangers", "p1_recovery", "--no-repeat", *cmd[6:]]
    elif values := arguments.get(cmd[5]):
        cmd = [*cmd, "--args", json.dumps(values)]
    return popen(cmd)


def main(argv=None, *, popen=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="check paths and list the trials (default)")
    mode.add_argument("--start", action="store_true", help="play one trial at a time on a fresh copy")
    ap.add_argument("--slot-dir", default=str(ROOT), help="test checkout with the bench slot's config.json")
    ap.add_argument("--game-dir", required=True)
    ap.add_argument("--save", required=True, help="source save folder name or full path")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--trial-args", type=Path, help="JSON object of staging arguments by numbered trial ID")
    a = ap.parse_args(argv)
    try:
        jobs = job_list(bench.SCENARIOS)
        arguments = {}
        if a.trial_args:
            setup = json.loads(a.trial_args.read_text(encoding="utf-8-sig"))
            by_code = dict(jobs)
            if not isinstance(setup, dict) or any(code not in by_code or not isinstance(v, dict) for code, v in setup.items()):
                raise ValueError("--trial-args needs an object of argument objects keyed by numbered trial ID")
            arguments = {by_code[code]: values for code, values in setup.items()}
            if arguments.get("p1_recovery"):
                raise ValueError("P1.5 uses the checkpoint driver's own staging arguments")
        check_paths(a)
        for code, name in jobs:
            print(f"{code}  {name}")
        if not a.start:
            print("Paths checked. Add --start to play the trials.")
            return 0
        a.out_dir = Path(a.out_dir).resolve()
        a.out_dir.mkdir(parents=True, exist_ok=True)
        run_dir = Path(mkdtemp(prefix=f"probes-{datetime.now():%Y%m%d-%H%M%S}-", dir=a.out_dir))
        names = [name for _, name in jobs]
        a.args, a.days = None, 0
        a.saves_of = dict.fromkeys(names, a.save)
        runner = popen or subprocess.Popen
        code = bench.one_slot(a, names, lambda cmd: launch_trial(cmd, runner, arguments), batch_dir=run_dir / "runs")
        if code == 3:
            return code
        result = write_page(run_dir / "runs", jobs)
        print(f"Verdicts in {run_dir / 'runs' / 'probes.txt'}")
        return result
    except (OSError, ValueError) as e:
        print(e, file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
