"""The prompts of the AI ruler played outside the game (tools/ruler_play.py): built from saved reports, scored.

    python tests/test_109_s8_play.py
"""

from __future__ import annotations

import gzip
import json
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

from harness import test, finish
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tools")]
TMP = tempfile.TemporaryDirectory()
os.environ.update(DFAI_LOG_DIR=str(Path(TMP.name) / "logs"), DFAI_STRATEGIST_SHADOW="0")
import ruler_lease  # noqa: E402
import ruler_play as P  # noqa: E402
import ruler_turn  # noqa: E402

STATES = ROOT / "tests" / "fixtures" / "f106" / "states"
BOX = Path(TMP.name)
for f in STATES.glob("*.json.gz"):                 # a-y250-autumn.json.gz -> DF-AI-A/states/250-autumn.json
    fort, _, when = f.name[:-8].partition("-y")
    to = BOX / "reports" / f"DF-AI-{fort.upper()}" / "states"
    to.mkdir(parents=True, exist_ok=True)
    (to / f"{when}.json").write_bytes(gzip.decompress(f.read_bytes()))
MADE = P.cases(BOX / "reports", 5, stalls=2, well=1, foundings=2)


@test("the ledger reaches the council: the book's own list too")
def _():
    book = ruler_lease.book({"ruler": {}})
    row = {"id": "hall:jail", "kind": "jail", "title": "A jail", "measure": "jail_cells", "now_value": 0, "target": 2,
           "deadline_days": 100, "stop_if": [], "levers": ["x"], "repeat": True}
    x = ruler_lease.open_lease(book, row, {"name": "Three Locks"}, 1200, "live", {})
    ruler_lease.close(book, x["id"], "missed", "deadline", 200000, {})
    assert "Three Locks" in ruler_turn.council_message({}, book, {}, [], [], {})


@test("real reports give councils and foundings as the live call sends them; a planted lease is really in the book")
def _():
    kinds = [c["type"] for c in MADE]
    assert kinds.count("plain") == 5 and kinds.count("founding") == 2 and kinds.count("stall") >= 1, kinds
    for c in MADE:
        assert c["front"] == (ruler_turn.FOUNDING_FRONT if c["type"] == "founding" else ruler_turn.FRONT)
        if c["type"] == "founding":
            continue
        assert len(c["able"]) >= 2 and len(c["message"]) <= ruler_turn._MESSAGE_LIMIT
        assert [x["id"] for x in c["book"]["leases"]] == ([c["lease"]] if c["lease"] else [])
        assert c["message"].count('"result"') == len(c["book"]["ledger"])
        for x in c["book"]["leases"]:
            assert x["last"] == next(r["now_value"] for r in c["menu"] if r["id"] == x["row"]), x
            assert (x["last"] == x["start"]) == (c["type"] == "stall") and x["deadline"] > c["now"]


@test("a scripted ruler that closes every lease: packs and single files read, stalls found, the judge's sheet blind")
def _():
    key, box = BOX / "key.json", BOX / "answers"
    councils = [c for c in MADE if c["type"] != "founding"]
    key.write_text(json.dumps({"cases": MADE, "packs": {"p1": [c["id"] for c in councils]}}, ensure_ascii=False), encoding="utf-8")
    lines = [json.dumps({"case": i, "answer": dict(c["scripted"], close=[c["lease"]] if c["lease"] else [], decrees=[])})
             for i, c in enumerate(councils, 1)]
    (box / "modela" / "packs" / "p1").mkdir(parents=True)
    (box / "modela" / "packs" / "p1" / "answer.md").write_text("Here:\n```\n" + "\n".join(lines) + "\n```", encoding="utf-8")
    for c in councils:
        (box / "modelb" / c["id"]).mkdir(parents=True)
        (box / "modelb" / c["id"] / "answer.md").write_text(
            '{"agenda":[],"stance":null,"decrees":[],"close":[],"line":"","wish":""}', encoding="utf-8")
    (box / "modelb" / councils[0]["id"] / "answer.md").write_text('{"agenda":[{"row":', encoding="utf-8")
    P.score(SimpleNamespace(answers=str(box), key=str(key), out=str(BOX / "scores")))
    table = (BOX / "scores" / "table.md").read_text(encoding="utf-8")
    n, stalls = len(councils), sum(c["type"] == "stall" for c in councils)
    assert f"(a usable answer) | {n}/{n} | {n - 1}/{n} |" in table, table
    assert f"| planted stalls closed | {stalls}/{stalls} | 0/" in table, table
    assert "scripted chooser | 5/5 | 0/" in table, table
    sheets = "".join(p.read_text(encoding="utf-8") for p in (BOX / "scores" / "judge").rglob("prompt.md"))
    assert "THE CHOICES" in sheets and "modela" not in sheets and "modelb" not in sheets
    assert (BOX / "scores-judge-key.json").is_file()


finish()
