"""(0.110, 2.6) Every citizen's death of a kept night, its danger staged again on a real report: something is sent against it.

    python tests/test_110_replay_deaths.py
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tools"))
from harness import finish, test  # noqa: E402

import death_cases as D  # noqa: E402

CASES = json.loads(D.CASES.read_text(encoding="utf-8"))


@test("the 25 dead of 24 Dec 2026: 16 to birds, 3 to weres, 3 after failed moods, 2 of thirst, 1 shut out: each kind has a case and a report; no name kept")
def _():
    assert len(CASES) == 25 and {c["by"] for c in CASES} == {"bird", "were", "berserk", "thirst", "stranded"}
    assert all(set(c) == {"fort", "year", "day", "class", "by", "did", "state"} for c in CASES)
    assert set(D.STAGE) == set(D.ANSWERS) and not [c for c in CASES if not (D.STATES / f"{c['state']}.json.gz").is_file()]


for _kind, _state in sorted({(c["by"], c["state"]) for c in CASES} | {("mood", "c-y254-winter"), ("beast", "f-y253-summer")}):
    @test(f"{_kind} on {_state}: the planner sends what answers it")
    def _(kind=_kind, state=_state):
        got = D.answered(kind, D.read(state))
        assert got, (kind, state)
        if kind in ("bird", "were", "berserk", "beast"):
            assert "civ_alert" in got or "squad_orders" in got, got


@test("a made-up journal gives its case: what killed, what was sent in the four weeks before")
def _():
    def row(day, **k):
        return {"date": {"year": 250, "tick": day * 1200}, "time": "2026-12-24T01:00:00", **k}
    with tempfile.TemporaryDirectory() as d:
        rows = [row(3, kind="decision", rule="squad_attack", action={"type": "squad_orders"}, result={"ok": True}),
                row(40, kind="decision", rule="threat_alert", action={"type": "civ_alert", "on": True}, result={"ok": True}),
                row(41, kind="decision", rule="hunt", action={"type": "hunt_send"}, result={"ok": False, "error": "x"}),
                row(50, kind="event", event={"kind": "death", "own_civ": True, "name": 'Urist "X", Miner', "killer": 'Zon "Y", Agitated Giant Wren', "tick": 50 * 1200, "year": 250})]
        (Path(d) / "journal.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        got = D.cases("A", d)
    assert [(c["by"], c["did"], c["day"], c["state"][0]) for c in got] == [("bird", ["civ_alert"], 50, "a")], got


if __name__ == "__main__":
    finish()
