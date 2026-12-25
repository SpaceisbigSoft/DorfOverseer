"""The prompts of the AI ruler played outside the game (tools/ruler_play.py): built from saved reports, scored.

    python tests/test_109_s8_play.py
"""

from __future__ import annotations

import gzip
import json
import os
import re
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
import ruler_facts  # noqa: E402
import ruler_stance  # noqa: E402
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
        assert c["front"] in ((ruler_turn.FOUNDING_FRONT, ruler_turn.founding_front(ruler_stance.names(ruler_facts.RULER_CONFIG))) if c["type"] == "founding" else (ruler_turn.FRONT, ruler_turn.front(ruler_stance.names(ruler_facts.RULER_CONFIG)), ruler_turn.front(ruler_stance.names(ruler_facts.RULER_CONFIG), ruler_lease.beside_on(ruler_facts.RULER_CONFIG))))
        if c["type"] == "founding":
            continue
        assert (c["lease"] or len(c["able"]) >= 2) and len(c["message"]) <= ruler_turn._MESSAGE_LIMIT
        assert [x["id"] for x in c["book"]["leases"]] == ([c["lease"]] if c["lease"] else [])
        assert c["message"].count('"result"') == len(c["book"]["ledger"])
        assert all('\n{"' + need + '":' in c["message"] for need in ("people", "stores_per_dwarf", "stress", "short_of"))
        assert set(c["shown"]) <= set(c["able"]) and str(c["now"])[:5] not in c["message"], "a row that can't begin, or a raw tick"
        titles = [d["title"] for d in c["decrees"]]
        assert len(titles) == len(set(titles)), titles
        n = json.loads(c["message"].split("\n{\"people\":")[1].split("\n")[0][:-1])["citizens"]
        for row in c["menu"]:
            missing = re.search(r"(\d+) miss", row["why_now"])
            assert not missing or int(missing.group(1)) <= n, row["why_now"]
        for x in c["book"]["leases"]:
            assert x["last"] == next(r["now_value"] for r in c["menu"] if r["id"] == x["row"]), x
            assert x["deadline"] > c["now"]
            if c["type"] == "stall":
                assert x["last"] == x["start"] and "has not moved since the opening" in c["message"]
            else:
                assert re.search(r"(?:last moved|last step forward) (?:today|[1-5] days? ago)|pieces in place, waits for \d+ \w+ \(", c["message"]), c["message"]
                assert not c["scripted"]["close"]


@test("the page tells a hall that goes on from one that stands still, and one never begun")
def _():
    import ruler_facts as F
    from planner_core import Memory
    row = {"id": 1, "kind": "library", "measure": "libraries", "start": 0, "opened": 0, "state": "open"}
    book, m = {"leases": [row]}, Memory()
    s = {"projects": {"open": []}, "locations": {"list": [], "count": {}}, "orders": [], "_errors": {}}
    F.flags(s, m, {}, book, 1200)
    assert F.lease_work(s, m, row, 1200) == {"number": "has not moved since the opening", "work": "not begun: no building site",
                                               "still_days": 1, "nearly": False}
    p = {"id": 7, "kind": "library", "ruler": True, "phase": "dig", "dig": {"dug": 10, "total": 90}}
    s["projects"]["open"] = [{"id": 6, "kind": "library", "phase": "dig"}, p]
    F.flags(s, m, {}, book, 10 * 1200)
    p["dig"]["dug"] = 12
    F.flags(s, m, {}, book, 20 * 1200)
    F.flags(s, m, {}, book, 60 * 1200)
    assert F.lease_work(s, m, row, 60 * 1200)["work"] == "being dug, 12 of 90 tiles; last step forward 40 days ago"
    p.update(phase="furnish", furnish={"done": 3, "placed": 9, "waiting": {"Bookcase": 6}}, parked=True)
    F.flags(s, m, {}, book, 61 * 1200)
    assert F.lease_work(s, m, row, 61 * 1200)["work"] == \
        "dug, being furnished, 3 of 9 pieces in place, waits for 6 bookcase (none on order), set aside for now; last step forward today"
    F.flags(s, m, {}, book, 30 * 1200)                      # an older save: no step from the future
    assert "today" in F.lease_work(s, m, row, 30 * 1200)["work"]
    del s["projects"]
    assert "work" not in F.lease_work(s, m, row, 31 * 1200), "not known: nothing said"


@test("the ruler's cycle crashing is said, never taken for a fort without a council")
def _():
    import ruler_loop as L
    stage, real = P.Stage(), L.council_due
    L.council_due = lambda *a: 1 / 0
    try:
        stage.run(MADE[0]["path"], {"charter": P.charter_of("DF-AI-A"), "turns": {"founding": 0}})
        raise AssertionError("the crash was swallowed")
    except RuntimeError as e:
        assert "ZeroDivisionError" in str(e), e
    finally:
        L.council_due = real


@test("news a ruler cares for: the dead, moods, elections; no cheese, no beasts of the pen, no cancelled jobs")
def _():
    import ruler_facts as F
    keep = ["Some migrants have arrived.", "Asmel Enshalendok, Miner has been found dead, drowned.",
            "Meng Zonber, Administrator is taken by a fey mood!", "Zutthan, Recruit has been elected mayor."]
    drop = ["Make cheese (1) has been completed.", "The Stray Yak Bull (Tame) has been found dead.", "Lokum has become a Siege Engineer.",
            "Fath has created a masterpiece dolomite ring!", "Udil cancels Drink: Horrified.", "You have struck citrine!"]
    got = F._news({"recent_announcements": [{"text": t} for pair in zip(drop, keep + keep) for t in pair]})
    assert got == keep, got


@test("a hall under way that blocks every other: a live council is still held on it once it may be closed")
def _():
    import ruler_loop as L
    r = next(c for c in MADE if c["type"] == "plain")
    stage = P.Stage()
    real = L.arms.feasible
    L.arms.feasible = lambda *a: []
    try:
        def held(days):
            now, row = r["now"], r["menu"][0]
            book = ruler_lease.book({"ruler": {"charter": P.charter_of(r["fort"]), "turns": {"founding": 0, "council": now - 90 * 1200}}})
            x = ruler_lease.open_lease(book, dict(row, blockers=[], deadline_days=600), {"name": "A Hall"}, now - days * 1200, "live", {})
            book["_tick"] = now - 1200
            return x and stage.run(r["path"], book)["call"]
        assert held(100) and not held(12)
        assert not stage.run(r["path"], {"charter": P.charter_of(r["fort"]), "turns": {"founding": 0}})["call"]
    finally:
        L.arms.feasible = real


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
    owner = (BOX / "scores" / "owner.md").read_text(encoding="utf-8")
    assert f"| Dead projects given up | {stalls}/{stalls} | 0/" in owner and "no usable answer: c01" in owner, owner
    sheets = "".join(p.read_text(encoding="utf-8") for p in (BOX / "scores" / "judge").rglob("prompt.md"))
    assert "THE CHOICES" in sheets and "modela" not in sheets and "modelb" not in sheets
    assert (BOX / "scores-judge-key.json").is_file()


finish()
