"""The numbered probe queue, with every game process replaced by a fixture."""

import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from harness import finish, test

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import probe_game as P  # noqa: E402


@test("check reads paths and reports all jobs, and start writes one verdict per trial in order")
def check_and_run():
    scenarios = {f"probe_{i}": {"probe_code": f"P{i}.1"} for i in reversed(range(1, 8))}
    scenarios["p1_recovery"] = scenarios.pop("probe_1")
    calls = []

    class Done:
        def wait(self, timeout):
            return 0

    def fixture(cmd):
        if cmd[3] == "gauntlet":
            name = cmd[cmd.index("--dangers") + 1]
            assert name == "p1_recovery" and "--no-repeat" in cmd
        else:
            name = cmd[cmd.index("--scenario") + 1]
        if name == "probe_3":
            assert json.loads(cmd[cmd.index("--args") + 1]) == {"tile": "90.80.125"}
        else:
            assert "--args" not in cmd
        calls.append((name, cmd[cmd.index("--save") + 1]))
        i = len(calls)
        out = Path(cmd[cmd.index("--out") + 1])
        result = {"scenario": name, "outcome": "pass", "copy": f"copy-{i}",
                  "probe_line": f"P{i}.1 SHOWN: reads=2"}
        if i == 1:
            result["parts"] = [{"name": name, "outcome": "pass", "checkpoint": "copied checkpoint", "rewound": True,
                                "probe_line": result.pop("probe_line")}]
        if i == 2:
            raise OSError("the second trial cannot start")
        if i == 3:
            result["dry_run"] = True
        if i == 4:
            result.update(outcome="void", probe_line="P4.1 VOID: reads=0. No caravan on this checkpoint.")
        if i == 5:
            result.pop("copy")
        if i == 6:
            result["probe_line"] = "P7.1 SHOWN: reads=2"
        out.write_text(json.dumps(result), encoding="utf-8")
        return Done()

    with TemporaryDirectory(dir=ROOT / "tests") as folder, patch.dict(P.bench.SCENARIOS, scenarios, clear=True):
        home = Path(folder)
        slot, game, results = home / "slot", home / "game", home / "results"
        save = game / "save" / "fort-b"
        for path in (slot / "brain", game / "prefs", save):
            path.mkdir(parents=True)
        exe = game / "Dwarf Fortress.exe"
        for path in (slot / "brain" / "scenario_bench.py", game / "prefs" / "portable.txt", exe, save / "world.sav"):
            path.touch()
        (slot / "config.json").write_text(json.dumps({"df_launch": str(exe), "dfhack_port": 5000}), encoding="utf-8")
        setup = home / "trials.json"
        setup.write_text(json.dumps({"P3.1": {"tile": "90.80.125"}}), encoding="utf-8")
        argv = ["--slot-dir", str(slot), "--game-dir", str(game), "--save", save.name, "--out-dir", str(results),
                "--trial-args", str(setup)]
        assert P.main(argv, popen=fixture) == 0
        assert not calls and not results.exists()
        assert P.main([*argv, "--start"], popen=fixture) == 2
        assert calls == [(name, str(save)) for name in ["p1_recovery", *(f"probe_{i}" for i in range(2, 8))]]
        page, = results.glob("probes-*/runs/probes.txt")
        lines = page.read_text(encoding="utf-8").splitlines()
        assert lines == [
            "P1.1 SHOWN: reads=2",
            "P2.1 VOID: readings=0. no result was written (FileNotFoundError)",
            "P3.1 VOID: readings=0. offline fixture",
            "P4.1 VOID: reads=0. No caravan on this checkpoint.",
            "P5.1 VOID: readings=0. no native save-copy evidence",
            "P6.1 VOID: readings=0. missing numbered native verdict",
            "P7.1 SHOWN: reads=2",
        ], lines


finish()
