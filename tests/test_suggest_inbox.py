"""brain/suggest_inbox.py: the suggestion inbox's free detector (repeat, flip,
same warning, refusal streak, quiet, deaths), the store's merge rules, mark
and list, and an empty or missing journal.

    python tests/test_suggest_inbox.py
"""

from __future__ import annotations

import io
import json
import sys
import tempfile
from contextlib import redirect_stdout
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import finish, test  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import suggest_inbox as SI  # noqa: E402

T0 = datetime(2026, 11, 29, 22, 0, 0)
DAY = (datetime(2026, 11, 29, 0, 0), datetime(2026, 11, 30, 0, 0))


def _dec(t, rule, action, result=None, reason=""):
    return {"time": t.isoformat(timespec="seconds"), "kind": "decision", "date": {"tick": 1000}, "rule": rule,
            "reason": reason, "action": action, "result": result if result is not None else {"ok": True}}


def _write(folder: Path, rows, name="journal.jsonl"):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return folder


def _artifact_rows(start, n=44, item=24186, building=493):
    step = timedelta(seconds=3600 // n)
    return [_dec(start + i * step, "artifact_display", {"type": "display_artifact", "item_id": item,
                                                         "building_id": building},
                 {"ok": True, "job_id": 90000 + i}, "an artifact to show") for i in range(n)]


def _beast_rows():
    a = {"x": 113, "y": 173, "z": 125}
    b = {"x": 130, "y": 126, "z": 164}
    times = ["22:52:29", "22:53:10", "22:57:54", "22:59:03", "22:59:55", "23:00:29", "23:01:43"]
    out = []
    for i, hm in enumerate(times):
        t = datetime.fromisoformat("2026-11-29T" + hm)
        out.append(_dec(t, "beast_hunt", {"type": "squad_station", "squad_id": 182, **(a if i % 2 == 0 else b),
                                          "what": "the beast's way"}, {"ok": True}, "post the squad"))
    return out


def _well_rows():
    return [_dec(datetime(2026, 11, 29, 23, 0, 0), "well_shaft", {"type": "well_shaft", "close": False},
                 {"ok": True, "msg": "wells stage opened"}, "water short"),
            _dec(datetime(2026, 11, 29, 23, 8, 58), "well_shaft", {"type": "well_shaft", "close": True},
                 {"ok": True, "msg": "wells stage closed"}, "a danger near the shaft"),
            _dec(datetime(2026, 11, 29, 23, 9, 40), "well_shaft", {"type": "well_shaft", "close": False},
                 {"ok": True, "msg": "wells stage opened"}, "water short")]


def _seal_rows(start, n=12, every_min=8):
    return [_dec(start + timedelta(minutes=every_min * i), "seal_cavern", {"type": "seal_cavern"}, {"ok": True},
                 f"cavern 1 seal: STILL OPEN: 2 way(s) down with nothing on them to lock (x119 y123 z{40 + i}, "
                 f"x118 y134 z{40 + i})") for i in range(n)]


def X(row):
    return datetime.fromisoformat(row["time"])


def _hits_by(hits, det):
    return [h for h in hits if h["detector"] == det]


@test("repeat: C's artifact_display ok 44x an hour, new job ids each time, is one repeat_no_effect hit")
def _():
    hits = SI.detect_fort("C", [(X(r), r) for r in _artifact_rows(T0)])
    rep = _hits_by(hits, "repeat_no_effect")
    assert len(rep) == 1, hits
    h = rep[0]
    assert h["rule"] == "artifact_display" and h["extra"]["max_per_hour"] == 44
    assert h["key"] == "repeat_no_effect|artifact_display|display_artifact[building_id,item_id]", h["key"]
    assert len(h["evidence"]) == 5 and "display_artifact" in h["evidence"][0] and " | C | " in h["evidence"][0]
    # under the bar: 5 in an hour is no hit
    few = SI.detect_fort("C", [(X(r), r) for r in _artifact_rows(T0, n=SI.REPEAT_MIN - 1)])
    assert not _hits_by(few, "repeat_no_effect")


@test("flip: beast_hunt's squad 182 alternating two posts (7 picks in 9 min), and well_shaft closed then opened in 42 s")
def _():
    hits = SI.detect_fort("C", [(X(r), r) for r in _beast_rows() + _well_rows()])
    fl = {h["rule"]: h for h in _hits_by(hits, "flip")}
    assert set(fl) == {"beast_hunt", "well_shaft"}, hits
    assert fl["beast_hunt"]["extra"]["changes"] >= SI.FLIP_CHANGES
    assert fl["beast_hunt"]["key"] == "flip|beast_hunt|squad_station[squad_id]"
    assert "squad_id" in fl["beast_hunt"]["title"] and "x113" not in fl["beast_hunt"]["key"]
    assert "42 s" in fl["well_shaft"]["title"], fl["well_shaft"]["title"]
    # a post kept, or one change after a long hold, is no flip
    calm = [_dec(T0 + timedelta(minutes=10 * i), "beast_hunt",
                 {"type": "squad_station", "squad_id": 182, "x": 1, "y": 2, "z": 3 if i < 3 else 4}) for i in range(6)]
    assert not _hits_by(SI.detect_fort("C", [(X(r), r) for r in calm]), "flip")


@test("same_warning: seal_cavern's STILL OPEN line, numbers and coordinate lists out, 12 cycles over 88 min")
def _():
    hits = SI.detect_fort("C", [(X(r), r) for r in _seal_rows(T0)])
    w = _hits_by(hits, "same_warning")
    assert len(w) == 1, hits
    assert "STILL OPEN: # way down with nothing on them to lock" in w[0]["key"], w[0]["key"]
    assert "x119" not in w[0]["key"] and "12 cycles" in w[0]["title"]
    # fewer than an hour: nothing
    short = SI.detect_fort("C", [(X(r), r) for r in _seal_rows(T0, n=12, every_min=4)])
    assert not _hits_by(short, "same_warning")


@test("refusal_streak: the same refusal (numbers out) 5 times is a hit; 4 is not")
def _():
    rows = [_dec(T0 + timedelta(minutes=i), "traps", {"type": "place_traps"},
                 {"ok": False, "error": f"no free floor {i + 3} tiles"}) for i in range(5)]
    h = _hits_by(SI.detect_fort("A", [(X(r), r) for r in rows]), "refusal_streak")
    assert len(h) == 1 and h[0]["key"] == "refusal_streak|traps|no free floor # tiles", h
    assert not _hits_by(SI.detect_fort("A", [(X(r), r) for r in rows[:4]]), "refusal_streak")


@test("quiet and deaths through scan(): the keeper's quiet line, and 3 great-beast deaths naming the killer")
def _():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        ev = lambda t, uid, killer: {"time": t.isoformat(), "kind": "event",  # noqa: E731
                                     "event": {"kind": "death", "own_civ": True, "unit_id": uid, "killer": killer,
                                               "name": f"Urist {uid}"}}
        rows = [ev(T0 + timedelta(minutes=i), i, "Ubur, Forgotten Beast") for i in range(3)]
        rows.append(ev(T0, 1, "Ubur, Forgotten Beast"))            # the same unit again: once
        f = _write(d / "forts" / "site1", rows)
        log = d / "unattended.log"
        log.write_text("[2026-11-29 22:10:00]   [22:10:00]   note: quiet rule: 0 bolts for 5 crossbow soldiers "
                       "(250 wanted), and arms has not acted for 20 game days (x)\n"
                       "[2026-11-29 22:40:00]   [22:40:00]   note: quiet rule: 0 bolts for 5 crossbow soldiers "
                       "(250 wanted), and arms has not acted for 21 game days (x)\n", encoding="utf-8")
        hits = SI.scan({"A": f}, {"A": log}, *DAY)
        q = _hits_by(hits, "quiet")
        assert len(q) == 1 and q[0]["rule"] == "arms" and len(q[0]["times"]) == 1, q   # one per real hour
        dh = _hits_by(hits, "deaths")
        assert len(dh) == 1 and dh[0]["rule"] == "great_beast" and len(dh[0]["times"]) == 3, dh
        assert "Ubur, Forgotten Beast x3" in dh[0]["title"]
        # rising on the window before: 2 this window, 0 before
        cur = {"A": SI.deaths_of("A", [(X(r), r) for r in rows[:2]])}
        assert len(SI.detect_deaths(cur, {"A": []})) == 1
        assert not SI.detect_deaths(cur, {"A": SI.deaths_of("A", [(X(r), r) for r in rows[:2]])})


@test("two forts with the same problem merge into ONE entry listing both (other ids, other site folders)")
def _():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        a = _write(d / "A" / "logs" / "forts" / "region1", _artifact_rows(T0, item=11, building=7))
        c = _write(d / "C" / "logs" / "forts" / "region9", _artifact_rows(T0, item=24186, building=493)
                   + _beast_rows() + _seal_rows(T0))
        store = {"version": 1, "entries": {}}
        st = SI.merge(store, SI.scan({"A": a, "C": c}, {}, *DAY), datetime(2026, 11, 30, 0, 5))
        rep = [e for e in store["entries"].values() if e["detector"] == "repeat_no_effect"
               and e["rule"] == "artifact_display"]
        assert len(rep) == 1 and rep[0]["forts"] == ["A", "C"] and rep[0]["count"] == 88, rep
        assert {e["detector"] for e in store["entries"].values()} >= {"repeat_no_effect", "flip", "same_warning"}
        assert st["new"] == len(store["entries"])
        for e in store["entries"].values():
            assert e["state"] == "open" and e["look"] and e["first_seen"] <= e["last_seen"] and e["id"]


@test("merge: a rescan counts only the new occurrences; rejected stays shut until 3x the threshold; built reopens")
def _():
    store = {"version": 1, "entries": {}}
    rows1 = _artifact_rows(T0, n=12)
    hits = SI.detect_fort("C", [(X(r), r) for r in rows1])
    SI.merge(store, hits, T0 + timedelta(hours=1))
    e = next(iter(store["entries"].values()))
    assert e["count"] == 12
    SI.merge(store, hits, T0 + timedelta(hours=2))                    # the same window again: no double count
    assert e["count"] == 12
    rows2 = rows1 + _artifact_rows(T0 + timedelta(hours=1), n=12)
    SI.merge(store, SI.detect_fort("C", [(X(r), r) for r in rows2]), T0 + timedelta(hours=2))
    assert e["count"] == 24 and e["last_seen"].startswith("2026-11-29T23:")
    # rejected: 12 more (< 3 x 6 = 18) leave it shut, 6 more after that reopen it
    SI.mark(store, e["id"], "rejected", "a display job is cheap", T0 + timedelta(hours=2))
    rows3 = _artifact_rows(T0 + timedelta(hours=2, minutes=1), n=12)
    SI.merge(store, SI.detect_fort("C", [(X(r), r) for r in rows3]), T0 + timedelta(hours=3))
    assert e["state"] == "rejected" and e["count"] == 36 and e["since_state"] == 12
    rows4 = _artifact_rows(T0 + timedelta(hours=3, minutes=1), n=6)
    SI.merge(store, SI.detect_fort("C", [(X(r), r) for r in rows4]), T0 + timedelta(hours=4))
    assert e["state"] == "open" and "came back after rejection" in e["why"], e
    # built: one more burst after the build time reopens it
    SI.mark(store, e["key"], "built", "0.105.148 backs off", T0 + timedelta(hours=4))
    old = _artifact_rows(T0 + timedelta(hours=3, minutes=1), n=6)     # before the build: no reopen
    SI.merge(store, SI.detect_fort("C", [(X(r), r) for r in old]), T0 + timedelta(hours=5))
    assert e["state"] == "built"
    rows5 = _artifact_rows(T0 + timedelta(hours=4, minutes=10), n=6)
    SI.merge(store, SI.detect_fort("C", [(X(r), r) for r in rows5]), T0 + timedelta(hours=5))
    assert e["state"] == "open" and "recurs after build" in e["why"]
    assert [h["what"].split(":")[0] for h in e["history"]][:2] == ["found", "marked rejected"]


@test("CLI: scan (fort-root picks the newest site folder) writes only the inbox; mark and list; rendered order")
def _():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        root = d / "DF-AI-C"
        _write(root / "logs" / "forts" / "old-site", [])
        import os
        import time
        os.utime(root / "logs" / "forts" / "old-site" / "journal.jsonl", (time.time() - 999, time.time() - 999))
        new = _write(root / "logs" / "forts" / "region9", _artifact_rows(T0) + _beast_rows() + _well_rows())
        assert SI.newest_fort(root) == new
        inbox = d / "inbox"
        before = sorted(p for p in d.rglob("*") if p.is_file())
        with redirect_stdout(io.StringIO()) as out:
            assert SI.main(["scan", "--fort-root", f"C={root}", "--inbox", str(inbox),
                            "--since", "2026-11-29T21:00", "--hours", "6"]) == 0
        assert "new 3" in out.getvalue(), out.getvalue()
        after = sorted(p for p in d.rglob("*") if p.is_file())
        assert set(after) - set(before) == {inbox / "Suggestions.md", inbox / "suggestions.json"}
        md = (inbox / "Suggestions.md").read_text(encoding="utf-8")
        assert "\r" not in md and md.index("artifact_display") < md.index("## Built or rejected")
        store = SI.load(inbox)
        first = SI._sorted_open(store)[0]
        assert first["detector"] == "repeat_no_effect"           # the biggest count first
        with redirect_stdout(io.StringIO()):
            assert SI.main(["mark", first["id"], "rejected", "--why", "cheap", "--inbox", str(inbox)]) == 0
            assert SI.main(["mark", "nope", "built", "--inbox", str(inbox)]) == 1
        with redirect_stdout(io.StringIO()) as out:
            SI.main(["list", "--inbox", str(inbox), "--state", "open"])
        assert "artifact_display" not in out.getvalue() and "beast_hunt" in out.getvalue()
        md = (inbox / "Suggestions.md").read_text(encoding="utf-8")
        assert "rejected" in md.split("## Built or rejected")[1] and "cheap" in md
        assert not list(inbox.glob("*.tmp"))


@test("an empty journal, a missing folder and a missing keeper log: no hits, an empty inbox written")
def _():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        empty = _write(d / "forts" / "e", [])
        (empty / "journal.jsonl").write_text("", encoding="utf-8")
        assert SI.scan({"A": empty, "B": d / "nowhere"}, {"A": d / "no.log"}, *DAY) == []
        assert SI.newest_fort(d / "no-df-ai") is None
        with redirect_stdout(io.StringIO()):
            assert SI.main(["scan", "--fort", f"A={d / 'nowhere'}", "--fort-root", f"B={d / 'nope'}",
                            "--inbox", str(d / "inbox")]) == 0
            assert SI.main(["list", "--inbox", str(d / "inbox")]) == 0
        assert "- none" in (d / "inbox" / "Suggestions.md").read_text(encoding="utf-8")
        # a broken line and a rotated file are read
        _write(empty, _artifact_rows(T0, n=6), "journal.1.jsonl")
        (empty / "journal.jsonl").write_text("{broken\n", encoding="utf-8")
        assert _hits_by(SI.scan({"A": empty}, {}, *DAY), "repeat_no_effect")


FIX = ROOT / "tests" / "fixtures" / "suggest_inbox_c.jsonl"     # real rows from fort C, 29 Nov 21:00-01:00


def _real():
    rows = [json.loads(x) for x in FIX.read_text(encoding="utf-8").splitlines() if x.strip()]
    return [(X(r), r) for r in rows]


@test("real C rows: display_artifact and weave_silk_cloth (a new job/order id each time) fire; survey_water, "
      "refresh_shelter (the same answer every cycle) don't")
def _():
    hits = SI.detect_fort("C", _real())
    rep = {h["rule"]: h for h in _hits_by(hits, "repeat_no_effect")}
    assert set(rep) == {"artifact_display", "mood_reserve"}, sorted(rep)
    assert rep["artifact_display"]["extra"]["fresh"] == "job_id" and rep["mood_reserve"]["extra"]["fresh"] == "order_id"
    assert not _hits_by(hits, "never_settles")
    # the same idempotent sweep every cycle for hours: never_settles, ranked after the rest
    # (0.117: but for the looks that are asked each cycle by design, survey_water among them)
    sweep = [r for _, r in _real() if r["action"]["type"] == "survey_water"][0]
    many = [dict(sweep, time=(T0 + timedelta(seconds=80 * i)).isoformat()) for i in range(SI.SETTLE_MIN)]
    assert not _hits_by(SI.detect_fort("C", [(X(r), r) for r in many]), "never_settles")
    sweep = [r for _, r in _real() if r["action"]["type"] == "refresh_shelter"][0]
    many = [dict(sweep, time=(T0 + timedelta(seconds=80 * i)).isoformat()) for i in range(SI.SETTLE_MIN)]
    ns = _hits_by(SI.detect_fort("C", [(X(r), r) for r in many]), "never_settles")
    assert len(ns) == 1 and ns[0]["rule"] == sweep["rule"]
    store = {"version": 1, "entries": {}}
    SI.merge(store, ns + hits, T0)
    assert SI._sorted_open(store)[-1]["detector"] == "never_settles"


@test("real C rows: well_shaft's per-well stage closed at 23:08:58, opened at 23:09:40 is ONE flip over the 5 wells; "
      "civ_alert's on/off flips")
def _():
    hits = SI.detect_fort("C", _real())
    fl = {h["rule"]: h for h in _hits_by(hits, "flip")}
    assert {"well_shaft", "threat_alert"} <= set(fl), sorted(fl)
    w = fl["well_shaft"]
    assert "42 s" in w["title"] and "5 subjects" in w["title"], w["title"]
    assert w["key"] == "flip|well_shaft|well_shaft:stage[list,project_id]", w["key"]
    # only the two real rows, no earlier open: the result's "was" gives the state before
    two = [(t, r) for t, r in _real() if r["rule"] == "well_shaft" and r["time"] >= "2026-11-29T23:08"]
    assert len(two) == 2 and _hits_by(SI.detect_fort("C", two), "flip")
    assert "civ_alert" in fl["threat_alert"]["title"] and fl["threat_alert"]["extra"]["changes"] >= SI.FLIP_CHANGES


@test("real C rows: seal_cavern's lines for two beasts give one phrase set (asides, quoted names out); a warning said "
      "mostly on refused rows is left to the refusal streak")
def _():
    seal = [r for _, r in _real() if r["rule"] == "seal_cavern"]
    assert len(seal) == 2 and seal[0]["reason"].split('"')[1] != seal[1]["reason"].split('"')[1]
    p0, p1 = (SI._warn_phrases(r["reason"]) for r in seal)
    assert p0 == p1 and "STILL OPEN: # way down with nothing on them to lock" in p0, (p0, p1)
    assert SI._warn_phrases('Urist "Ax", Forgotten Beast is still about') == \
        SI._warn_phrases('Ubur Olon "Cave Fire", Forgotten Beast is still about') == ["<name>, Forgotten Beast is still about"]
    rows = [_dec(T0 + timedelta(minutes=8 * i), "traps", {"type": "place_traps"},
                 {"ok": False, "error": "no free floor"}, "STILL BLOCKED: the gate") for i in range(12)]
    hits = SI.detect_fort("C", [(X(r), r) for r in rows])
    assert _hits_by(hits, "refusal_streak") and not _hits_by(hits, "same_warning")


@test("bridge versions: each occurrence tagged by the keeper log's last Connected line at its time (rotated logs "
      "included, '?' before the first); an entry counts per version and keeps its last_version; render shows them")
def _():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        logs = d / "logs"
        logs.mkdir()
        (logs / "unattended.old.log").write_text(
            "[2026-11-29 21:30:00]   [21:30:00] Connected: bridge 0.105.140, DFHack 53.17-r1\n", encoding="utf-8")
        (logs / "unattended.log").write_text(
            "[2026-11-29 22:20:00] something else\n"
            "[2026-11-29 22:30:00]   [22:30:00] Connected: bridge 0.105.146, DFHack 53.17-r1\n", encoding="utf-8")
        (logs / "unattended-status.txt").write_text("[2026-11-29 23:00:00] Connected: bridge 9.9.9\n", encoding="utf-8")
        tl = SI.bridge_timeline(logs / "unattended.log")
        assert [v for _, v in tl] == ["0.105.140", "0.105.146"], tl
        assert SI.version_at(tl, datetime(2026, 11, 29, 21, 0)) == "?"
        assert SI.version_at(tl, datetime(2026, 11, 29, 22, 30)) == "0.105.146"
        assert SI.version_at(tl, datetime(2026, 11, 29, 22, 29)) == "0.105.140"
        assert SI.bridge_timeline(None) == [] and SI.bridge_timeline(d / "nope.log") == []
        rows = _artifact_rows(T0 - timedelta(minutes=10), n=20)       # 21:50 .. 22:47: both versions
        fort = _write(d / "logs" / "forts" / "site", rows)
        hits = SI.scan({"C": fort}, {"C": logs / "unattended.log"}, DAY[0], DAY[1])
        h = _hits_by(hits, "repeat_no_effect")[0]
        assert set(h["tv"].values()) == {"0.105.140", "0.105.146"}, h["tv"]
        store = {"version": 1, "entries": {}}
        SI.merge(store, hits, T0 + timedelta(hours=2))
        e = list(store["entries"].values())[0]
        assert sum(e["versions"].values()) == e["count"] and e["last_version"] == "0.105.146", e
        n = e["count"]
        SI.merge(store, hits, T0 + timedelta(hours=3))                # nothing new: counts unchanged
        assert sum(e["versions"].values()) == n
        md = SI.render(store)
        assert "- bridge: 0.105.146 x" in md and "last on 0.105.146" in md, md


@test("tuning (30 Nov triage): refusals need a peak hourly rate, waits go to stalled_wait only when the same "
      "message holds 30+ min, nothing_to_do is a done state")
def _():
    slow = [_dec(T0 + timedelta(minutes=40 * i), "farms", {"type": "farm_plots"}, {"ok": False, "error": "no soil"})
            for i in range(8)]                                          # 8 refusals, 1-2 an hour: backed off
    assert not _hits_by(SI.detect_fort("A", [(X(r), r) for r in slow]), "refusal_streak")
    fast = [_dec(T0 + timedelta(minutes=5 * i), "farms", {"type": "farm_plots"}, {"ok": False, "error": "no soil"})
            for i in range(8)]
    h = _hits_by(SI.detect_fort("A", [(X(r), r) for r in fast]), "refusal_streak")
    assert h and h[0]["extra"]["peak_per_hour"] == 8, h
    moving = [_dec(T0 + timedelta(minutes=3 * i), "cistern", {"type": "cistern_step"},
                   {"ok": False, "waiting": True, "error": f"the cistern is being dug: {60 - i} tiles left"})
              for i in range(20)]
    hs = SI.detect_fort("C", [(X(r), r) for r in moving])
    assert not _hits_by(hs, "refusal_streak") and not _hits_by(hs, "stalled_wait"), hs
    stuck = [_dec(T0 + timedelta(minutes=3 * i), "cistern", {"type": "cistern_step"},
                  {"ok": False, "waiting": True, "error": "the cistern is being dug: 69 tiles left"}) for i in range(20)]
    st = _hits_by(SI.detect_fort("F", [(X(r), r) for r in stuck]), "stalled_wait")
    assert st and "69 tiles left" in st[0]["title"], st
    done = [_dec(T0 + timedelta(minutes=2 * i), "water_traffic", {"type": "restrict"},
                 {"ok": False, "nothing_to_do": True, "error": "all 9 tiles already restricted"}) for i in range(20)]
    assert not SI.detect_fort("A", [(X(r), r) for r in done])


@test("tuning: build stages that only move forward are not flips; one that goes back is; never_settles skips rows "
      "that changed something; repeats are keyed by recipe")
def _():
    st = ["dig", "digging", "building", "linking", "opening", "done"]
    fwd = [_dec(T0 + timedelta(minutes=i), "cistern", {"type": "cistern_step"}, {"ok": True, "stage": x})
           for i, x in enumerate(st)]
    assert not _hits_by(SI.detect_fort("F", [(X(r), r) for r in fwd]), "flip")
    back = [_dec(T0 + timedelta(minutes=i), "cistern", {"type": "cistern_step"}, {"ok": True, "stage": x})
            for i, x in enumerate(["building", "linking", "building", "linking", "building"])]
    assert _hits_by(SI.detect_fort("F", [(X(r), r) for r in back]), "flip")
    give = [_dec(T0 + timedelta(seconds=80 * i), "needs_trinkets", {"type": "give_trinkets", "max": 25},
                 {"ok": True, "given": 2}) for i in range(SI.SETTLE_MIN)]
    assert not _hits_by(SI.detect_fort("A", [(X(r), r) for r in give]), "never_settles")
    two = [_dec(T0 + timedelta(minutes=4 * i), "arms", {"type": "work_order", "recipe": rc, "amount": 1},
                {"ok": True, "order_id": 500 + i}, "10 bolts; should keep 500")
           for i in range(14) for rc in (("wooden_bolts",) if i % 2 else ("leather_quiver",))]
    keys = {h["key"] for h in _hits_by(SI.detect_fort("A", [(X(r), r) for r in two]), "repeat_no_effect")}
    assert any("wooden_bolts" in k for k in keys) and any("leather_quiver" in k for k in keys), keys
    moved = [_dec(T0 + timedelta(minutes=5 * i), "dairy", {"type": "work_order", "recipe": "make_cheese", "amount": 1},
                  {"ok": True, "order_id": 900 + i}, f"{18 + i % 4} cheese; should keep 30") for i in range(12)]
    assert not _hits_by(SI.detect_fort("A", [(X(r), r) for r in moved]), "repeat_no_effect")


@test("tuning: deaths are counted per fort; without journals over the window before, 'rising' is not judged")
def _():
    def death(t, uid, cause="THIRST"):
        return {"time": t.isoformat(), "kind": "event", "event": {"kind": "death", "unit_id": uid, "own_civ": True,
                                                                  "cause": cause, "name": f"u{uid}"}}
    a = [(X(r), r) for r in (death(T0 + timedelta(minutes=i), i) for i in range(4))]
    b = [(X(r), r) for r in (death(T0 + timedelta(minutes=i), 100 + i) for i in range(1))]
    cur = {"A": SI.deaths_of("A", [x for x in a]), "B": SI.deaths_of("B", [x for x in b])}
    assert len(cur["A"]) == 4 and cur["A"][0][1] == "thirst_inside", cur
    hs = SI.detect_deaths(cur, {"A": [], "B": []}, {"A": False, "B": False})
    by = {h["fort"]: h for h in hs}
    assert "A" in by and "B" not in by and by["A"]["extra"]["window"] == 4, hs
    assert by["A"]["extra"]["before"] is None and "no window before" in by["A"]["title"]
    hs2 = SI.detect_deaths({"B": cur["A"][:2]}, {"B": []}, {"B": True})   # 2 > 0 with cover: rising
    assert hs2 and hs2[0]["extra"]["before"] == 0


def _entry(store, **kw):
    e = {"key": kw.get("key", "flip|x|a"), "id": SI.short_id(kw.get("key", "flip|x|a")), "detector": "flip", "rule": "x", "forts": ["A"],
         "count": 900, "first_seen": "2026-11-29T00:00:00", "last_seen": "2026-12-05T00:00:00", "evidence": [], "state": "open",
         "why": "", "history": [], "seen_upto": {}, "since_state": 0, "state_time": "2026-12-05T00:00:00", "title": "t",
         "versions": {"0.105.150": 900}, "last_version": "0.105.150", **kw}
    store["entries"][e["key"]] = e
    return e


NOW = datetime(2026, 12, 25, 9, 0, 0)


@test("(0.109.2) stale: after 3 fort-years on newer versions without it an open entry closes by itself, is kept, and opens when seen")
def _():
    store = {"entries": {}, "watched": {"A": {"upto": None, "years": {"0.105.150": 40, "0.109.0": 1.5, "0.109.1": 1.4}}}}
    e = _entry(store)
    dead = _entry(store, key="deaths|were|were", detector="deaths")
    new = _entry(store, key="flip|y|a", last_version="0.109.0")
    gone = _entry(store, key="flip|z|a", forts=["D"])                       # a fort that no longer runs
    dark = _entry(store, key="flip|q|a", last_version="?", last_seen=SI._iso(NOW))      # yesterday's, its version unread
    assert SI.close_stale(store, NOW) == 0                                  # 2.9: not yet
    store["watched"]["B"] = {"years": {"0.109.1": 3}}
    assert SI.close_stale(store, NOW) == 0                                  # another fort's years don't count for it
    store["watched"]["A"]["years"]["0.109.1"] = 2
    assert SI.close_stale(store, NOW) == 1 and e["state"] == "stale" and "3.5 fort-years" in e["why"], e
    assert e["count"] == 900 and e["key"] in store["entries"] and "## Stale (1)" in SI.render(store)
    assert dead["state"] == new["state"] == gone["state"] == "open"
    store["watched"]["B"]["years"]["0.109.1"] = 9
    SI.close_stale(store, NOW)
    assert gone["state"] == "stale" and "no longer run" in gone["why"] and dead["state"] == dark["state"] == "open"
    t = datetime(2026, 12, 25, 8, 0, 0)
    hit = {"key": e["key"], "detector": "flip", "rule": "x", "title": "t", "fort": "A", "times": [t], "evidence": [], "extra": {},
           "tv": {SI._iso(t): "0.109.1"}}
    old = dict(hit, times=[datetime(2026, 12, 4)], tv={"2026-12-04T00:00:00": "0.105.149"})
    SI.merge(store, [old], NOW)
    assert e["state"] == "stale"                                            # an old journal read again proves nothing
    assert SI.merge(store, [hit], NOW)["reopened"] == 1 and e["state"] == "open" and "went stale" in e["why"]


@test("(0.109.2) a flip is judged by the game's days too: the same changes a fortnight apart in a quick game are none")
def _():
    def rows(step):
        out = []
        for i in range(8):
            d = _dec(T0 + timedelta(seconds=100 * i), "wood_focus", {"type": "wood_focus", "on": i % 2 == 0})
            d["date"] = {"year": 250, "tick": 1200 * step * i}
            out.append((X(d), d))
        return out
    flips = lambda step: [h for h in SI.detect_fort("A", rows(step)) if h["detector"] == "flip"]  # noqa: E731
    assert flips(1) and flips(5) and not flips(15)


@test("(0.109.2) game time watched: each stretch once however the scans overlap, per version, no jump to another save")
def _():
    t0, line = datetime(2026, 12, 24, 3, 0, 0), [(datetime(2026, 12, 24, 0, 0), "0.109.0"), (datetime(2026, 12, 24, 5, 0), "0.109.1")]
    row = lambda h, y, k, f="Us#1": (t0 + timedelta(hours=h), {"date": {"year": y, "tick": k}, "fort": f})  # noqa: E731
    rows = [row(0, 251, 0), row(1, 251, 100800), row(2, 251, 201600), row(3, 251, 252000), row(4, 251, 100), row(5, 255, 0),
            row(6, 255, 50400, "Other#2"), row(7, 255, 100800, "Other#2")]
    store = {"entries": {}}
    SI.watch(store, "A", rows[:3], line)
    SI.watch(store, "A", rows, line)
    SI.watch(store, "A", rows, line)
    assert store["watched"]["A"]["years"] == {"0.109.0": 0.25, "0.109.1": 0.5}, store


@test("(0.109.2) the list goes by what recurs on the newest version, not by the all-time count; a build counts from its version on")
def _():
    store = {"entries": {}}
    _entry(store)
    b = _entry(store, key="flip|b|a", count=9, versions={"0.109.0": 9}, last_version="0.109.0")
    c = _entry(store, key="flip|c|a", count=8, versions={"0.109.0": 1, "0.109.1": 1}, last_version="0.109.1")
    assert [e["key"] for e in SI._sorted_open(store)] == ["flip|c|a", "flip|b|a", "flip|x|a"]
    with tempfile.TemporaryDirectory() as d:
        SI.save(d, store)
        assert SI.load(d)["top"][:2] == [c["id"], b["id"]]
        f = Path(d) / "m.json"
        f.write_text(json.dumps([{"id": b["id"], "state": "built", "why": "w", "in": "0.109.2"}, {"id": "nope", "state": "open"}]))
        assert SI.main(["marks", str(f), "--inbox", d]) == 0
        store = SI.load(d)
    b = store["entries"]["flip|b|a"]
    b["state_time"] = "2026-12-24T00:00:00"
    times = [datetime(2026, 12, 25, 1, i) for i in range(4)]
    hit = {"key": b["key"], "detector": "flip", "rule": "b", "title": "t", "fort": "A", "evidence": [], "extra": {}}
    SI.merge(store, [dict(hit, times=times, tv={SI._iso(t): "0.109.1" for t in times})], NOW)
    assert b["state"] == "built" and b["count"] == 13                       # still the old code
    times = [t + timedelta(hours=2) for t in times]
    SI.merge(store, [dict(hit, times=times, tv={SI._iso(t): "0.109.2" for t in times})], NOW)
    assert b["state"] == "open" and "recurs after build" in b["why"]


if __name__ == "__main__":
    finish()
