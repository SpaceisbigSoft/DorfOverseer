"""The Overseer card on the six-fort page and the ruler's own files (0.109, brain/ruler_card.py).

    python tests/test_109_ruler_card.py
"""

from __future__ import annotations

import json
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

from harness import test, finish
from ruler_fake import DAY, KINDS, World, settle, unlive
import dashboard_data as D
import ruler_card as C
import ruler_loop as L
import watch_page as W


def row(result, **kw):
    return {"id": 1, "row": "hall:jail", "name": "Cells", "opened": 0, "closed": 10 * DAY, "from": 0, "to": 8, "got": 2,
            "result": result, "why": "", "did": 3, **kw}


def card_written():
    """The card goes to the disk beside the cycle."""
    t = L._CARD["thread"]
    if t is not None:
        t.join(10)


def book(**kw):
    return {"leases": [{"id": 4, "row": "hall:temple", "name": "Bell Hall", "title": "A temple", "why": "Three asked for it.",
                        "start": 0, "last": 0, "target": 1, "opened": 0, "deadline": 60 * DAY, "stop_if": ["food_low"],
                        "state": "open", "did": 0}],
            "agenda": [{"row": "x", "name": "Long Table"}], "ledger": [row("missed"), row("met")],
            "decrees": [{"id": "r", "kind": "give_room", "what": "Urist", "at": 0, "seen": None}],
            "stance": {"name": "craft", "until": 9}, "wish": "a tower", "charter": None, **kw}


@test("a promise's end in words: kept, not kept, given up and why, the rules' own work never claimed")
def _():
    w = lambda *a, **kw: C.result_words(row(*a, **kw))  # noqa: E731
    assert w("met") == "kept: 2 prison cells (0 at the start)" and w("missed") == "not kept in time: 2 prison cells, 8 promised (0 at the start)"
    assert w("part", got=5) == "kept in part: 5 prison cells, 8 promised (0 at the start)"
    assert w("missed", got=0) == "not kept in time: still 0 prison cells, 8 promised"          # nothing came of it: said so
    assert w("missed", **{"row": "hall:bedrooms", "from": 12, "to": 0}, got=5) == \
        "not kept in time: 5 adults without a bedroom, 0 promised (12 at the start)"          # a number that should fall
    assert w("part", why="the ruler let it go").startswith("the ruler let it go: 2 prison cells") and "off" in w("owner", why="the ruler was away")
    from ruler_turn import ROW_KINDS
    assert set(C.UNITS) == set(ROW_KINDS) and set(C.WORK) == set(ROW_KINDS) - {"craft"}
    assert w("met", did=0) == "reached, but the everyday rules did it"
    assert w("stopped", why="drink_low") == "given up: drink runs low" and "danger" in w("danger")
    assert w("missed", got=None) == "not kept in time: 8 prison cells promised; today's number could not be read"
    import ruler_lease
    assert set(C.STOPS) == set(ruler_lease.STOP_CODES) and set(C.RESULTS) == set(ruler_lease._RESULTS)
    assert C.said({"event": "check"}) is None


@test("the card: now, why, I'll stop if, the last promises with the failures, decrees, stance, wish; all text escaped")
def _():
    d = C.build(book(), "live", 20 * DAY, line="Ring <b>them</b>", lit=True)
    d = json.loads(json.dumps(d))
    page = C.section(d)
    for x in ("Bell Hall", "(A temple)", "Three asked for it.", "still 0 temples, 1 promised", "40 days left", "stops if:</b> food runs low",
              "not kept in time: 2 prison cells, 8 promised", "kept: 2 prison cells", "Long Table", "give room Urist (not done yet)", "crafts and trade goods", "a tower",
              "with a council each season", "Ring &lt;b&gt;them"):
        assert x in page, (x, page)
    d["now"]["waits"] = True
    assert "waits until the danger is over" in C.section(d)
    empty = C.section(C.build(book(leases=[], agenda=[], ledger=[], decrees=[], stance=None, wish=""), "scripted", 0,
                              waiting="waits for its council"))
    assert "nothing of its own: waits for its council" in empty and "None" not in empty
    for bad in (None, {}, [], {"v": 9}, {"v": 1, "now": 5}, {"v": 1, "last": [3]}):
        assert "<li>3" not in C.section(bad)


@test("the page: as before without a ruler; with one, its card in the third row and an empty row for the others")
def _():
    now = time.time()
    f = {**W._BLANK, "letter": "A", "state": "running", "tick": 5, "vitals": {"people": 9}, "word": now, "fort": "T"}
    plain = W.render([f, {**f, "letter": "B"}], None, now)
    assert "The ruler" not in plain and "span 8" not in plain and "ruler" not in plain
    page = W.render([{**f, "ruler": C.build(book(), "live", 0)}, {**f, "letter": "B"}, {**W._BLANK, "letter": "C"}], None, now)
    assert page.count('<section class="ruler">') == 2 and "Bell Hall" in page and "span 8" in page and "span 7" not in page


@test("from the overseer's own cycle to the page: the card's file, the log beside the journal; stale: gone")
def _():
    import overseer_cycle
    w = World().install()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        fort = Path(tmp) / "DF-AI-C" / "logs" / "forts" / "k-1"
        fort.mkdir(parents=True)
        said = []
        ov = SimpleNamespace(LAST_FORT={"key": "k#1", "acting": True}, fort_key=lambda _s: "k#1", say=said.append,
                             JOURNAL=fort / "journal.jsonl", STOP_FILE=Path(tmp) / "STOP")
        was, path = overseer_cycle._ov, L._card_path
        overseer_cycle._ov, L._card_path = ov, lambda: fort.parent.parent / C.FILE
        try:
            w.cfg["ruler_dir"] = tmp
            ov.LAST_FORT["date"] = w.state()["date"]
            w.day(0)                                          # (it looks for its sister forts before it takes a charter)
            settle()
            for _ in range(150):
                ov.LAST_FORT["date"] = w.state()["date"]
                w.day()
            assert any(x.startswith("The ruler begins ") and any(f"(A {k})" in x for k in KINDS) for x in said) and any(": kept" in x for x in said), said
            log = [json.loads(x) for x in (fort / "ruler-log.jsonl").read_text(encoding="utf-8").splitlines()]
            assert {"founded", "council", "opened", "check", "closed"} <= {x["event"] for x in log}
            needs = dict(L.LIVE["needs"])
            assert min(needs.values()) <= w.now - 100 * DAY
            card_written()
            L.reset()                                         # a restart: how long the needs stood is not forgotten
            ov.LAST_FORT["date"] = w.state()["date"]
            w.day()
            assert L.LIVE["needs"]["hall:tavern"] == needs["hall:tavern"] or w.book["leases"][0]["row"] == "hall:tavern"
            card_written()
            (fort / "journal.jsonl").write_text("")
            (fort / "timeline.csv").write_text("day,pop\n84000,60\n")
            now = time.time()
            (fort.parent.parent / "calm.json").write_text(json.dumps({"cycle_at": now, "status_at": now, "in_fort": True}))
            r = D.FortReader("C", fort.parents[2])
            page = W.render([r.read(now)], None, now)
            assert "the free chooser rules" in page and "last promise" in page, page[-3000:]
            (fort.parent.parent / "calm.json").write_text(json.dumps({"cycle_at": now + 5000, "in_fort": True}))
            assert r.read(now + 5000)["ruler"] is None        # switched off since: no card
        finally:
            overseer_cycle._ov, L._card_path = was, path
            unlive()


@test("archived promises go to the log, not lost")
def _():
    w = World().install()
    try:
        seen = []
        was, L._tell = L._tell, lambda s, m, ev: (seen.extend(ev), was(s, m, ev))
        try:
            w.run(3 * 336)
        finally:
            L._tell = was
        closed = [e["row"]["id"] for e in seen if e["event"] == "closed"]
        archived = [e["row"]["id"] for e in seen if e["event"] == "archived"]
        assert len(closed) > 6 and sorted(archived + [r["id"] for r in w.book["ledger"]]) == sorted(closed), (closed, archived)
    finally:
        unlive()


if __name__ == "__main__":
    finish()
