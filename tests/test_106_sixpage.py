"""The six-fort page (0.106): brain/thinking.py, brain/features/f_sixpage.py, the reading side in
brain/dashboard_data.py and brain/watch_page.py. The journal, timeline and perf rows are fort C's
own from the 5 December run (tests/fixtures/f106/sixpage).

    python tests/test_106_sixpage.py
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
from harness import test, finish  # noqa: E402
sys.path.insert(0, str(ROOT / "brain"))
import dashboard_data as D  # noqa: E402
import planner  # noqa: E402
import thinking as T  # noqa: E402
import watch_page as W  # noqa: E402
from planner_core import PLANNER_CONFIG, Memory, Proposal  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "f106" / "sixpage"
END = max(json.loads(x)["time"] for x in (FIX / "journal.jsonl").read_text(encoding="utf-8").splitlines())
NOW = D._time(END) + 10


def fort(tmp, name="DF-AI-C", calm=None, thinking=None, logs="logs") -> Path:
    p = Path(tmp) / name
    f = p / logs / "forts" / "region4-1430"
    shutil.copytree(FIX, f)
    if calm is not None:
        (p / logs / "calm.json").write_text(json.dumps({"status_at": NOW - 5, "cycle_at": NOW - 5, "in_fort": True,
                                                        "why": [], **calm}))
    if thinking is not None:
        (p / logs / "thinking.json").write_text(json.dumps(thinking))
    return p


def state(**kw) -> dict:
    return {"fort": {"name": "Test", "world": "W", "fort_run": "r1"}, "date": {"day": 3, "month": "Slate", "season": "spring", "year": 252, "tick": 36000},
            "dwarves": {"total": 50, "adults": 45, "children": 5, "stress": {"content": 48, "unhappy": 2}},
            "stocks": {"drink": 200, "prepared_meals": 100}, "military": {"gear": {"soldiers": 12, "armed": 9, "on_duty": 8}},
            "others_on_map": {"threats": [], "threats_that_can_reach_dwarves": 0}, "hazards": {}, "tantrums": {}, "moods": {"list": []}, **kw}


@test("real data: fort C's dead each named once, the ghost laid to rest not one of them; the cyclops' slayer first")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        f = D.FortReader("C", fort(tmp, calm={})).read(NOW)
        assert f["died"] == 9, f["died"]
        assert sum("Divefenced" in d["text"] for d in f["deaths"]) == 1                 # died of thirst, laid to rest later
        assert "died of thirst" in f["deaths"][0]["text"], f["deaths"][0]
        assert "Staticlabor" in f["heroes"][0]["name"] and "Carminewandered" in f["heroes"][0]["deeds"][0], f["heroes"][0]
        tobul = next(h for h in f["heroes"] if "Scribetrade" in h["name"])
        assert tobul["fell"] == "13 Timber 252", tobul                                   # the cyclops killed him days later
        assert f["state"] == "running" and f["did"] and f["vitals"]["people"] == 100 and f["speed"]["fps"], f["speed"]


@test("every state: missing, not started, starting, running, paused, quiet, stopped, fallen; each on the page")
def _():
    def st(p, now=NOW):
        f = D.FortReader("C", p).read(now)
        page = W.render([f], None, now)
        assert W.STATES[f["state"]] in page
        return f["state"]
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        assert st(t / "none") == "missing"
        (t / "bare" / "logs").mkdir(parents=True)
        assert st(t / "bare") == "waiting"
        (t / "new" / "logs").mkdir(parents=True)
        (t / "new" / "logs" / "calm.json").write_text(json.dumps({"status_at": time.time(), "in_fort": False}))
        assert st(t / "new", time.time()) == "starting"
        assert st(fort(tmp, "run", {})) == "running"
        assert st(fort(tmp, "load", {"in_fort": False})) == "starting"
        assert st(fort(tmp, "pau", {"paused": True})) == "paused" and st(fort(tmp, "halt", {"halted": True})) == "paused"
        p = fort(tmp, "q", {})
        assert st(p, NOW + 300) == "stale" and st(p, NOW + 3600) == "stopped"
        p = fort(tmp, "fell", {})
        (p / "logs" / "fallen.json").write_text(json.dumps({"fort": "x#1", "why": "no citizens left"}))
        assert st(p) == "fallen" and st(p, NOW + 90000) == "fallen"
        assert st(fort(tmp, "old", {}, logs="logs/old-runs/2026-12-05-2"), NOW + 9000) == "stopped"


@test("torn, empty and strange files: the page still comes, and one unreadable fort doesn't take the others")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        p = fort(tmp, "torn", {})
        (p / "logs" / "thinking.json").write_text('{"v": 1, "goals": [')
        (p / "logs" / "calm.json").write_text("")
        with (p / "logs/forts/region4-1430/journal.jsonl").open("a") as fh:
            fh.write('{"kind": "event", "event": {"kind": "dea')
        w = W.Watch([p, fort(tmp, "ok", {})])
        w.readers[0].letter, w.readers[1].letter = "A", "B"
        assert [f["state"] for f in w.forts(NOW)] == ["running", "running"]
        w.readers[0].read = lambda now: 1 / 0
        w.said.add("A: ZeroDivisionError: division by zero")
        page = w.page(NOW)
        assert "Unreadable" in page and "Staticlabor" in page


@test("the journal rolled at 2 MB is followed on, and an older save loaded takes back what never happened")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        p = fort(tmp, calm={})
        j = p / "logs/forts/region4-1430/journal.jsonl"
        r = D.FortReader("C", p)
        n = r.read(NOW)["died"]
        dead = {"kind": "event", "time": END, "event": {"kind": "death", "own_civ": True, "animal": False, "cause": "DROWN",
                                                         "unit_id": 1, "year": 255, "tick": 30000, "name": 'Urist Bim "Wet", Miner'}}
        with j.open("a") as fh:
            fh.write(json.dumps(dead) + "\n")
        j.replace(j.with_name("journal.1.jsonl"))
        dead["event"].update(name='Olin Bom "Dry", Miner', cause="THIRST", unit_id=2)
        j.write_text(json.dumps(dead) + "\n")
        f = r.read(NOW)
        assert f["died"] == n + 2 and r.read(NOW)["died"] == n + 2, f["died"]
        with j.open("a") as fh:
            fh.write(json.dumps({"kind": "decision", "time": END, "rule": "drink", "reason": "x", "action": {"type": "work_order"},
                                 "date": {"year": 254, "tick": 390000, "day": 1, "month": "Opal"}}) + "\n")
        assert r.read(NOW)["died"] == n


@test("saga.jsonl, when there is one, tells the story; written again whole, nothing is told twice")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        p = fort(tmp, calm={})
        s = p / "logs/forts/region4-1430/saga.jsonl"
        rows = [{"v": 1, "id": f"d:{i}", "t": 102000000 + i, "date": f"{i} Slate 253", "kind": "death", "score": 60,
                 "what": f"Saga line {i}"} for i in range(3)]
        s.write_text("".join(json.dumps(x) + "\n" for x in rows))
        r = D.FortReader("C", p)
        assert [x["text"] for x in r.read(NOW)["story"]] == ["Saga line 2", "Saga line 1", "Saga line 0"]
        s.write_text("".join(json.dumps(x) + "\n" for x in rows[:2]))
        assert [x["text"] for x in r.read(NOW)["story"]] == ["Saga line 1", "Saga line 0"]


@test("unknown is never safe: a report without its threats is 'danger unknown', numbers not read are '?'")
def _():
    for s in (state(others_on_map={"error": "x"}), state(others_on_map=None), dict(state(), _errors=["others_on_map"])):
        d = T.danger(s)
        assert not d["known"] and d["level"] == 0 and d["why"], d
    v = T.vitals(state(stocks={"error": "x"}, military={"error": "x"}))
    assert v["drink_each"] is None and v["armed"] is None and v["people"] == 50
    d = T.danger(state(others_on_map={"threats": [{"name": "Goblin", "can_reach_dwarves": True}], "threats_that_can_reach_dwarves": 3}))
    assert d["level"] == 3 and "can reach the dwarves" in d["why"][0]
    with tempfile.TemporaryDirectory() as tmp:
        th = T.build(state(others_on_map={"error": "x"}, stocks={"error": "x"}), Memory(), NOW - 3)
        page = W.Watch([fort(tmp, calm={}, thinking=th)]).page(NOW)
        assert "Danger unknown" in page and "No danger" not in page and "not known" in page


@test("the feature: loaded, the plan left as it is, what was done, held and wanted said in plain words; off, no file")
def _():
    import features
    features.load()
    assert "sixpage" in features.FEATURES, features.ERRORS
    T.reset()
    m = Memory()
    ps = [Proposal("drink", {"type": "work_order", "recipe": "brew_drink", "amount": 5}, "drink 20 is below the target of 100 (x)", 1),
          Proposal("arms", {"type": "work_order", "recipe": "leather_quiver", "amount": 1}, "3 quiver(s) short", 2),
          Proposal("fortify", {"type": "fortify_entrance"}, "1 way(s) in stand open", 3),
          Proposal("build", {"type": "start_project", "kind": "archery"}, "another range", 4),
          Proposal("alerts", {"type": "dismiss_alerts"}, "old icons", 5)]
    before, s = list(ps), state()
    ctx = SimpleNamespace(memory=m, now=101000000, cfg=PLANNER_CONFIG)
    features.FEATURES["sixpage"]["rules"][0][1](s, ctx, ps, [])
    assert ps == before
    T.note_held(["arms: no leather_quiver order: it would use up the 1 leather kept for strange moods (a reserve of 2)",
                 "fortify: the game refused it 2 time(s) in a row; tries again in 4 day(s)", "build: action limit for this cycle reached"])
    features.record(ps[0].action, {"ok": True}, m, ctx.now, PLANNER_CONFIG)
    logs = Path(os.environ["DFAI_LOG_DIR"])
    (logs / "thinking.json").unlink(missing_ok=True)
    features.journal(s, m, dict(PLANNER_CONFIG, sixpage_on=False))
    assert not (logs / "thinking.json").exists()
    assert features.journal(s, m, PLANNER_CONFIG) == []
    d = json.loads((logs / "thinking.json").read_text(encoding="utf-8"))
    assert [g["state"] for g in d["goals"]] == ["did", "holding", "holding", "next"], d["goals"]
    assert d["did"][0]["why"] == "drink 20 is below the target of 100"
    assert [h["why"] for h in d["holds"]] == ["the 1 leather kept for strange moods must stay in store",
                                              "the game said no 2 times; next try in 4 days"], d["holds"]
    assert d["holds"][0]["want"] == "3 quivers short" and "sixpage" not in m.ext or m.ext["sixpage"] == {}
    assert "(s)" not in json.dumps(d) and len(json.dumps(d)) < 20000


@test("without select()'s own list only what the memory proves is said to be held")
def _():
    from planner_core import refusal_key
    T.reset()
    p = Proposal("fortify", {"type": "fortify_entrance", "id": 3}, "open", 3)
    q = Proposal("build", {"type": "start_project", "kind": "archery"}, "range", 4)
    m = Memory()
    m.refusals[refusal_key(p)] = {"n": 1, "until": 1000 + 3 * 1200, "at": 1000, "why": "stairs can't hold a wall"}
    T.note_plan(state(), m, [p, q], 1000)
    goals, holds, _n = T._views()
    assert [h["why"] for h in holds] == ["the game said no (stairs can't hold a wall); next try in 3 days"], holds
    assert goals[1]["state"] == "next"


@test("the pointer: danger first, with its reason; it doesn't flicker, and nothing running points nowhere")
def _():
    def f(letter, level=0, st="running"):
        return {**W._BLANK, "letter": letter, "state": st, "danger": {"known": True, "level": level, "why": ["trolls can reach the dwarves"] if level else []}}
    p = W.Pointer()
    got = p.pick([f("A"), f("B", 3)], 1000)
    assert got["letter"] == "B" and got["why"][0].startswith("trolls"), got
    two = [f("A"), f("B")]
    two[0]["moods"] = [{"name": "Urist", "mood": "fey"}]
    assert p.pick(two, 1010)["letter"] == "B" and p.pick(two, 1060)["letter"] == "A"      # held 45 real seconds, then let go
    assert p.pick([f("A"), f("B", 3)], 1061)["letter"] == "B"                              # danger doesn't wait
    assert p.pick([f("A", 3, "stopped"), f("B", 0, "fallen")], 2000) is None
    assert "No fort is running" in W.render([f("A", 3, "stopped")], None, 2000)


@test("the page: game text escaped, nothing loaded from outside, the forts' logs untouched")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        bad = '<img src=x onerror=alert(1)>'
        th = T.build(state(), Memory(), NOW - 3)
        th["danger"] = {"known": True, "level": 3, "why": [bad]}
        th["goals"] = [{"goal": bad, "why": bad, "state": "next"}]
        p = fort(tmp, calm={}, thinking=th)
        before = {str(x): (x.stat().st_size, x.stat().st_mtime_ns) for x in p.rglob("*")}
        out = Path(tmp) / "page.html"
        assert W.main(["--forts", str(p), "--out", str(out), "--as-of", D.datetime.fromtimestamp(NOW).isoformat()]) == 0
        page = out.read_text(encoding="utf-8")
        assert "<img" not in page and "&lt;img" in page
        assert not any(x in page for x in ("http://", "https://", "src=\"", "@import", "url("))
        assert before == {str(x): (x.stat().st_size, x.stat().st_mtime_ns) for x in p.rglob("*")}


@test("served on 127.0.0.1 only, the one page only, and only to that name")
def _():
    srv = W.serve({"html": "<p>hello</p>"}, 0)
    try:
        host, port = srv.server_address
        assert host == "127.0.0.1"
        op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        assert op.open(f"http://127.0.0.1:{port}/").read() == b"<p>hello</p>"
        for path, h in (("/config.json", "127.0.0.1"), ("/", "evil.example")):
            try:
                op.open(urllib.request.Request(f"http://127.0.0.1:{port}{path}", headers={"Host": h}))
                raise AssertionError(path)
            except urllib.error.HTTPError as e:
                assert e.code == 404
    finally:
        srv.shutdown()
        srv.server_close()


@test("the default folders: the project's own and its neighbours, from any of them")
def _():
    want = ["DF-AI", "DF-AI-B", "DF-AI-C", "DF-AI-D", "DF-AI-E", "DF-AI-F"]
    for here in ("DF-AI", "DF-AI-D"):
        got = W.default_forts(Path("/x") / here)
        assert [p.name for p in got] == want and [W.letter_of(p, i) for i, p in enumerate(got)] == list("ABCDEF")


@test("review: an empty or half threat section, and a feeder that is off, are unknown; a berserk dwarf shows all the same")
def _():
    assert not T.danger(state(others_on_map={}))["known"]
    assert not T.danger(state(others_on_map={"threats": [{"name": "Troll"}]}))["known"]
    assert T.danger(state(others_on_map={"threats": {}, "threats_that_can_reach_dwarves": 0}))["known"]
    d = T.danger(state(others_on_map={"threats": [{"name": "Troll"}], "threats_that_can_reach_dwarves": 0}))
    assert d["level"] == 2 and "isn't known" in d["why"][0], d
    d = T.danger(state(others_on_map={"error": "x"}, hazards={"berserk": [{"id": 1}]}))
    f = {**W._BLANK, "letter": "A", "state": "running", "danger": d}
    assert d["level"] == 3 and "berserk" in W.danger_html(f) and W.drama(f, 0)[0] >= 80
    with tempfile.TemporaryDirectory() as tmp:
        p = fort(tmp, calm={})
        t = p / "logs/forts/region4-1430/timeline.csv"
        rows = t.read_text().splitlines()
        i = rows[0].split(",").index("threats")
        last = rows[-1].split(",")
        last[i] = ""
        t.write_text("\n".join(rows[:-1] + [",".join(last)]) + "\n")
        w = W.Watch([p])
        page = w.page(NOW + 60)
        assert "No danger" not in page and "All is quiet" not in page and "Danger unknown" in page
    assert T.vitals(state(military=[]))["soldiers"] is None


@test("review: a snapshot of an odd shape costs that fort its thoughts or its card, never the whole page")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        base = T.build(state(), Memory(), NOW - 3)
        a = fort(tmp, "a", {}, {**base, "danger": {"known": True}})
        b = fort(tmp, "b", {}, {**base, "moods": ["x"]})
        w = W.Watch([a, b, fort(tmp, "c", {})])
        w.said.add("B: AttributeError: 'str' object has no attribute 'get'")
        page = w.page(NOW)
        assert page.count("<article") == 3 and page.count("fort error") == 1


@test("review: a new run's first file holds nothing of the old run's plan")
def _():
    T.reset()
    T.note_plan(state(), Memory(), [Proposal("build", {"type": "start_project"}, "old", 1)], 1000)
    assert T.build(state(), Memory())["goals"]
    assert T.build(state(fort={"name": "T", "world": "W", "fort_run": "r2"}), Memory())["goals"] == []


@test("review: an older save after events without a decision, and a journal cut back in place, take the events back")
def _():
    def death(n, year):
        return json.dumps({"kind": "event", "time": END, "event": {"kind": "death", "own_civ": True, "cause": "DROWN", "unit_id": n,
                                                                    "year": year, "tick": 1000, "name": f"Urist{n} Bim, Miner"}})

    def decision(year):
        return json.dumps({"kind": "decision", "time": END, "rule": "food", "reason": "x", "action": {"type": "work_order"},
                           "date": {"year": year, "tick": 2000, "day": 1, "month": "Granite"}})
    with tempfile.TemporaryDirectory() as tmp:
        p = fort(tmp, calm={})
        j = p / "logs/forts/region4-1430/journal.jsonl"
        j.write_text("\n".join([decision(252), death(1, 253), death(2, 255)]) + "\n")
        r = D.FortReader("C", p)
        assert r.read(NOW)["died"] == 2
        with j.open("a") as fh:
            fh.write(decision(254) + "\n")
        assert r.read(NOW)["died"] == 1
        j.write_text("\n".join([decision(252), death(1, 253)]) + "\n")
        assert r.read(NOW)["died"] == 1 and len(r.did) == 1, r.did
        j.write_text(decision(252) + "\n")
        assert r.read(NOW)["died"] == 0


@test("review: --as-of is refused when a fort went on after that time")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        p = fort(tmp, calm={})
        when = D.datetime.fromtimestamp(NOW - 3600).isoformat()
        try:
            W.main(["--forts", str(p), "--out", str(Path(tmp) / "x.html"), "--as-of", when])
            raise AssertionError("shown")
        except SystemExit as e:
            assert e.code == 2


@test("review: the overseer's cycle passes select()'s real holds on, after the last line before dispatch, by the switch")
def _():
    from planner_select import select
    T.reset()
    s, m = state(), Memory()
    from planner_core import abs_tick, cooldown_key
    p = Proposal("build", {"type": "start_project", "kind": "archery"}, "another range", 4)
    m.last_fired[cooldown_key(p)] = abs_tick(s) - 1
    T.note_plan(s, m, [p], abs_tick(s))
    _allowed, held = select([p], s, m, PLANNER_CONFIG)
    assert held
    T.note_held(held)
    assert "build" in T.LIVE["held"], held
    src = (ROOT / "brain" / "overseer_cycle.py").read_text(encoding="utf-8")
    at = src.index("never_step(allowed, held, state")
    assert at < src.index('if cfg.get("sixpage_on", True):') < src.index(".note_held(held)") < src.index("for i, p in enumerate(allowed):", at)


if __name__ == "__main__":
    finish()
