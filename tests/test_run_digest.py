"""brain/run_digest.py: the finished run read for the offline rule-writer
(deaths by class, refusals, loops, quiet rules, outcomes, the knobs).

    python tests/test_run_digest.py
"""

from __future__ import annotations

import json
import sys
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import finish, test  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import run_digest as RD  # noqa: E402


def _fort(tmp: Path) -> tuple[Path, Path]:
    f = tmp / "forts" / "region4-1"
    f.mkdir(parents=True)
    rows = []
    death = {"kind": "death", "own_civ": True, "unit_id": 7, "cause": "THIRST", "name": "Urist"}
    rows.append({"time": "2026-11-29T21:00:00", "kind": "event", "event": death})
    rows.append({"time": "2026-11-29T21:00:05", "kind": "event", "event": dict(death, again=True)})
    rows.append({"time": "2026-11-29T21:10:00", "kind": "event",
                 "event": {"kind": "death", "own_civ": True, "unit_id": 8, "killer": "Ubur, Forgotten Beast"}})
    rows.append({"time": "2026-11-29T21:10:00", "kind": "event",
                 "event": {"kind": "death", "own_civ": False, "unit_id": 9}})
    for i in range(12):
        rows.append({"time": f"2026-11-29T21:{10 + i:02d}:00", "kind": "decision", "rule": "artifact_display",
                     "action": {"type": "display_artifact", "item_id": 5}, "result": {"ok": True}})
    for i in range(3):
        rows.append({"time": f"2026-11-29T21:{30 + i:02d}:00", "kind": "decision", "rule": "traps",
                     "action": {"type": "place_traps"}, "result": {"ok": False, "error": f"no free floor {i + 3} tiles"}})
    rows.append({"time": "2026-11-29T21:40:00", "kind": "outcome", "of": "drink_order", "verdict": "none"})
    rows.append({"time": "2026-11-29T20:00:00", "kind": "decision", "rule": "early", "action": {}, "result": {"ok": False}})
    (f / "journal.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    log = tmp / "unattended.log"
    log.write_text("[2026-11-29 21:45:00]   [21:45:00]   note: quiet rule: 0 bolts for 5 crossbow soldiers (250 "
                   "wanted), and arms has not acted for 20 game days (x)\n"
                   "[2026-11-29 19:00:00]   [19:00:00]   note: quiet rule: old, before the window\n", encoding="utf-8")
    return f, log


@test("deaths by class each unit once (citizens only), refusals with numbers taken out, a loop, the quiet line, outcomes")
def _():
    with tempfile.TemporaryDirectory() as d:
        f, log = _fort(Path(d))
        dg = RD.digest(f, log, since=datetime(2026, 11, 29, 21, 0))
        assert dg["deaths"]["thirst_inside"] == 1 and dg["deaths"]["great_beast"] == 1 and sum(dg["deaths"].values()) == 2
        assert dg["refused"] == [{"rule": "traps", "why": "no free floor # tiles", "n": 3}], dg["refused"]
        assert dg["loops"][0]["rule"] == "artifact_display" and dg["loops"][0]["max_per_hour"] == 12
        assert len(dg["quiet"]) == 1 and dg["quiet"][0].startswith("quiet rule: 0 bolts")
        assert dg["outcomes"] == {"drink_order": {"none": 1}}
        assert "drink_per_dwarf" in dg["knobs"]
        md = RD.markdown(dg, "region4-1")
        for part in ("## Citizen deaths by class", "- great beast: 1", "## Quiet rules", "traps x3",
                     "artifact_display x12/h", "drink_order: none 1", "drink_per_dwarf"):
            assert part in md, part


@test("item4: Kulet suffocated in The Acrid Beaches' gas is a great-beast death, put to the beast by name")
def _():
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "forts" / "C"
        f.mkdir(parents=True)
        beast = {"kind": "death", "name": "The Acrid Beaches", "great": True, "hostile": True, "own_civ": False,
                 "breath": ["poison_gas", "deadly"], "breath_fx": "kill", "cause": "STRUCK_DOWN",
                 "killer_id": 412, "unit_id": 3071, "x": 135, "y": 161, "z": 165, "year": 262, "tick": 300000}
        kulet = {"kind": "death", "name": "Kulet Ustuthrigoth, Axe Lord", "cause": "SUFFOCATE", "conflict": "None",
                 "great": False, "hostile": False, "own_civ": True, "unit_id": 412,
                 "x": 134, "y": 160, "z": 165, "year": 262, "tick": 300040}
        rows = [{"time": "2026-11-29T23:11:17", "kind": "event", "event": beast},
                {"time": "2026-11-29T23:11:51", "kind": "event", "event": kulet}]
        (f / "journal.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        dg = RD.digest(f, since=datetime(2026, 11, 29, 23, 11, 30))     # the beast's death before the window
        assert dg["deaths"]["great_beast"] == 1 and dg["deaths"]["unknown"] == 0, dg["deaths"]
        assert dg["killers"] == [{"class": "great_beast", "killer": "SUFFOCATE by The Acrid Beaches", "n": 1}]
        assert dg["death_class_version"] == 3 and "(death_class v3)" in RD.markdown(dg)
        old = RD.digest(f, version=1)
        assert old["deaths"]["other"] == 1 and old["deaths"]["great_beast"] == 0


if __name__ == "__main__":
    finish()
