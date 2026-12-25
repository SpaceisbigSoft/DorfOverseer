"""(0.112, 10.3) tools/ruler_pairs.py: scripted, frozen and live from one save, judged unnamed. Nothing is started by any of it.

    python tests/test_112_ruler_pairs.py
"""

from __future__ import annotations

import contextlib
import copy
import io
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tools"), str(ROOT / "tests")]
from harness import finish, test  # noqa: E402

import ruler_fake as F  # noqa: E402
import ruler_loop as L  # noqa: E402
import ruler_pairs as RP  # noqa: E402
import scenario_fake as SF  # noqa: E402
import scenario_ruler as SRU  # noqa: E402


def call(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), patch.object(subprocess, "Popen", lambda *a, **k: 1 / 0), patch.object(subprocess, "run", lambda *a, **k: 1 / 0):
        return RP.main([str(a) for a in argv]), out.getvalue()


@contextlib.contextmanager
def ready(saves=4, seed=5):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        tmp = Path(tmp)
        names = [f"year {i}" for i in range(saves)]
        for n in names:
            (tmp / "DF" / "save" / n).mkdir(parents=True)
            (tmp / "DF" / "save" / n / "world.sav").write_text(n)
        (tmp / "slot" / "brain").mkdir(parents=True)
        (tmp / "slot" / "brain" / "scenario_bench.py").write_text("")
        out = tmp / "pairs"
        yield tmp, out, ["prepare", "--out", out, "--slot-dir", tmp / "slot", "--game-dir", tmp / "DF", "--seed", seed, "--saves", *names]


def fake(out, n, arm, **over):
    """A run's result as the bench writes it (the bench's own made-up game), with its log beside it."""
    d = SF.play(f"ruler_{arm}", "pass", log=lambda *_a: None)
    logs = out.parent / "logs" / f"{n}-{arm}"
    (logs / "forts" / "k").mkdir(parents=True, exist_ok=True)
    (logs / "forts" / "k" / "ruler-log.jsonl").write_text("\n".join(json.dumps(x) for x in (
        {"event": "founded", "by": "live", "charter": F.CHARTER}, {"event": "council", "by": "live", "agenda": ["hall:temple"], "line": "Told by the model."},
        {"event": "decree", "kind": "name_hall", "what": "Old Lantern", "result": "seen"})))
    d["ruler"] = {**d["ruler"], "modes": [arm], "founded": [{"live": "live", "frozen": "given", "scripted": "script"}[arm]], "answers": 4 if arm == "live" else 0,
                  "tokens": 40_000 if arm == "live" else 0}
    d.update(source_md5=f"m{n}", logs=str(logs), bridge_version="0.112.0", dry_run=None)
    d.update(over)
    RP.write(RP.result_of(out, n, arm), json.dumps(d))


@test("prepare: twelve pairs of four saves, each pair of arms once a save, the sides drawn; the live run before the frozen; nothing started")
def _():
    with ready() as (tmp, out, argv):
        code, said = call(*argv)
        assert code == 0 and "12 pairs from 4 save(s), 12 runs. Nothing was started" in said, said
        key = json.loads((out / RP.KEY).read_text())
        assert sorted((p["save"], *sorted(p["arms"])) for p in key["pairs"].values()) == sorted((n, *sorted(x)) for n in range(1, 5) for x in RP.PAIRS)
        assert len({tuple(p["arms"]) for p in key["pairs"].values()}) > 3, "the sides are mixed"
        text = (out / RP.RUNS).read_text()
        runs = [x for x in text.splitlines() if " run --scenario " in x]
        assert len(runs) == 12 and sum("--spend-tokens" in x for x in runs) == 4 and all(("ruler_live" in x) == ("--spend-tokens" in x) for x in runs)
        for n in range(1, 5):
            mine = [x.split("ruler_")[1].split()[0] for x in runs if f"save-{n}-" in x]
            assert sorted(mine) == sorted(RP.ARMS) and mine.index("live") < mine.index("frozen"), mine
        assert "at most 2 TOKENS runs in that time" in text, text[:600]
        assert call(*argv)[0] == 3, "a second prepare would break the key"
    with ready(3) as (tmp, out, argv):
        assert "Only 9 pairs" in call(*argv)[1]
        code, said = call(*argv[:-1], "nowhere", "year 1", "--days", 20)
        assert code == 3, said
    with ready(2) as (tmp, out, argv):
        code, said = call(*argv, "nowhere", "year 1", "--days", 20)
        assert code == 3 and "no save in" in said and "named twice" in said and "under 84 days" in said and not out.exists(), said


@test("the judge's folder names no arm and shows no reason, token or folder; runs that are no fair pair are left out")
def _():
    with ready() as (tmp, out, argv):
        call(*argv)
        assert "No pair can be judged yet" in call("pack", "--out", out)[1]
        for n in (1, 2, 3, 4):
            for arm in RP.ARMS:
                fake(out, n, arm)
        fake(out, 2, "live", ruler={**SF.play("ruler_live", "pass", log=lambda *_a: None)["ruler"], "modes": ["live"], "founded": ["script"], "answers": 0})
        fake(out, 3, "scripted", source_md5="another")
        fake(out, 4, "frozen", played_days=150)
        assert "save 2, live: the model never answered" in call("status", "--out", out)[1]
        code, said = call("pack", "--out", out)
        assert code == 0 and said.count("left out") == 2 + 2 + 2 and "6 pair(s) for the judge" in said, said
        files = sorted(p.name for p in (out / RP.JUDGE).iterdir())
        assert len([f for f in files if f.startswith("pair-")]) == 6 and "answers.json" in files, files
        text = "\n".join(p.read_text() for p in (out / RP.JUDGE).iterdir())
        for word in ("scripted", "frozen", "token", "council", "founding", "ruler_", "scn-", str(tmp), "Told by the model", "AI seconds"):
            assert word not in text, word
        assert "Bell Hall" in text and "Old Lantern" in text and "citizens at the end" in text, text[:1500]
        assert "Nobody is named before all are" in call("reveal", "--out", out)[1]


@test("reveal: the rule fixed beforehand: 8 of 8 earns its keep, 6 of 8 does not, nor with more dead; the guesses are counted")
def _():
    with ready() as (tmp, out, argv):
        call(*argv)
        for n in (1, 2, 3, 4):
            for arm in RP.ARMS:
                fake(out, n, arm)
        assert call("pack", "--out", out)[0] == 0
        key = json.loads((out / RP.KEY).read_text())

        def judge(lost=0, tied=0):
            got, n = {}, 0
            for i, p in sorted(key["pairs"].items()):
                side = 1
                if "live" in p["arms"]:
                    n += 1
                    side = 0 if n <= tied else p["arms"].index("live") + 1 if n > tied + lost else 2 - p["arms"].index("live")
                got[i] = {"better": side, "why": "finished more", "guess": "an AI"}
            (out / RP.JUDGE / "answers.json").write_text(json.dumps(got))
            return call("reveal", "--out", out)
        code, said = judge()
        assert code == 0 and "preferred in 8 of 8" in said and "BY THE RULE: it earns its keep." in said and "160,000 in 4 run(s)" in said, said
        assert "rightly 8" in said and "not so unnamed" in said, said
        assert "it earns its keep." in judge(lost=1)[1] and "BY THE RULE: not shown" in judge(lost=2)[1] and "7 of 7" in judge(tied=1)[1]
        fake(out, 1, "live", deaths=[{"id": 1, "name": "Urist", "cause": "THIRST", "day": 9}] * 3)
        assert "more citizens died" in judge()[1]
        assert "holds answers already" in call("pack", "--out", out)[1]
    assert RP.luck(7, 8) < 0.05 < RP.luck(6, 8) and RP.luck(0, 0) == 1.0


@test("the frozen arm: the live run's own charter, no call; without one the bench does not start it unasked, and with tokens allowed it is void")
def _():
    with ready() as (tmp, out, argv):
        call(*argv)
        assert "comes before the frozen one" in call("charter", "--out", out, "--save-no", 1)[1]
        fake(out, 1, "live")
        assert call("charter", "--out", out, "--save-no", 1)[0] == 0
        path = RP.charter_of(out, 1)
        with patch.dict(os.environ, {"DFAI_RULER_CHARTER": str(path)}):
            assert not SRU.spends("ruler_frozen")
            d = SRU.settings(SRU.SCENARIOS["ruler_frozen"], tmp, "s", {})
            assert d["config"]["ruler_charter_given"] == F.CHARTER and d["config"]["ruler_mode"] == "frozen" and not d["live"], d
        with patch.dict(os.environ, {"DFAI_RULER_CHARTER": ""}):
            assert SRU.spends("ruler_frozen")
            try:
                SRU.settings(SRU.SCENARIOS["ruler_frozen"], tmp, "s", {})
            except ValueError as e:
                assert "live run's charter" in str(e)
            else:
                raise AssertionError("a frozen run without a charter")
        w = F.World().install()
        model = F.Model(lambda *_a: 1 / 0)
        try:
            F.live(w, model, tmp / "purse", ruler_charter_given=copy.deepcopy(F.CHARTER))
            w.cfg["ruler_mode"] = "frozen"
            for _ in range(40):
                L.LIVE["again_at"] = 0.0
                w.day()
                F.settle()
            assert not model.asked and w.what("founded")[0]["by"] == "given" and w.what("opened"), w.log
            assert w.what("opened")[0]["row"] == "hall:library", w.what("opened")      # (the first of its plan)
        finally:
            F.unlive()


if __name__ == "__main__":
    finish()
