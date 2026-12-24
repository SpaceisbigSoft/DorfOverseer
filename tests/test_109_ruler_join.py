"""The ruler joined to the cycle (0.109, brain/ruler_loop.py, ruler_ask.py, features/f_ruler.py): off
means off, a call never holds the fort up, an answer counts only for the fort and the time it was asked for.

    python tests/test_109_ruler_join.py
"""

from __future__ import annotations

import copy
import gzip
import json
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

from harness import test, finish
from ruler_fake import CHARTER, DAY, YEAR, Model, World, live, settle, unlive
from ruler_clock import LIMIT_S
import features
import planner
import ruler_ask
import ruler_loop as L
import ruler_purse
from planner_core import PLANNER_CONFIG, Memory

STATES = Path(__file__).resolve().parent / "fixtures" / "f106" / "states"


def answer(message):
    """A council's reply: the first two rows of the menu it was shown."""
    menu = [json.loads(x) for x in message.split("\nMENU\n")[1].split("\nNOT NOW")[0].splitlines() if x.startswith("{")]
    return "Here is my word.\n" + json.dumps({
        "agenda": [{"row": r["id"], "name": f"Hall of Åth {r['id'].split(':')[1]}", "why": "It answers the winter.",
                    "params": {"size": "large"}} for r in menu[:2]],
        "stance": "craft", "decrees": [], "close": [], "line": "Give the masons their hall.", "wish": "a tower"})


def reply(kind, message):
    return json.dumps(CHARTER) if kind == "founding" else answer(message)


def live_days(w, n):
    for _ in range(n):
        w.day()
        settle()
    return w


@test("off (the default): nothing called, no memory, the plan of real reports the very same")
def _():
    assert PLANNER_CONFIG["ruler_mode"] == "off" and "ruler" in features.FEATURES, features.ERRORS

    class Never:
        def __getattr__(self, name):
            raise AssertionError(f"the catalogue was asked for {name}")
    sys.modules["ruler_catalog"] = Never()
    L.reset()
    try:
        for f in sorted(STATES.glob("*.json.gz"))[:4]:
            raw = gzip.decompress(f.read_bytes())
            out = []
            for on in (True, False):
                m = Memory()
                s = planner.normalize(json.loads(raw)) if hasattr(planner, "normalize") else json.loads(raw)
                cfg = dict(PLANNER_CONFIG, ruler_on=on)
                notes = planner.note_cycle(s, m) + features.journal(s, m, cfg)
                ps, said = planner.plan(s, m, cfg)
                assert m.ext.get("ruler", {}) == {}
                assert not [n for n in said if "ruler" in str(n)], said
                out.append(json.dumps([[vars(p) for p in ps], said, [str(n) for n in notes]], sort_keys=True, default=str))
            assert out[0] == out[1], f.name
    finally:
        unlive()


@test("no catalogue in this version: said, and the fort goes on")
def _():
    sys.modules["ruler_catalog"] = None                      # import raises ImportError
    try:
        w = World()
        L.reset()
        s = w.state()
        notes = features.note_cycle(s, w.memory, w.cfg, w.now)
        assert notes == ["ruler: no catalogue in this version; nothing is chosen"], notes
        ps = []
        L.push(s, SimpleNamespace(memory=w.memory, cfg=w.cfg, now=w.now), ps, notes)
        assert not ps
    finally:
        unlive()


@test("a model that hangs ten minutes (a real child process): every cycle and rule under 50 ms; dropped after 20 days")
def _():
    import ruler_call
    with tempfile.TemporaryDirectory() as tmp:
        w = World().install()
        live(w, ruler_call, tmp, ruler_call_dir=str(Path(tmp) / "queue"))
        ruler_ask.COMMAND = [sys.executable, "-c", "import time; time.sleep(600)"]
        w.memory.ext["ruler"] = {"charter": CHARTER, "turns": {"founding": w.now}}
        try:
            w.day(0)
            for _ in range(400):
                if L.LIVE["lit"] is not None:
                    break
                time.sleep(0.01)
            w.slowest = 0.0
            w.day()
            assert w.book["pending"]["kind"] == "council"
            job = L.LIVE["job"]
            for _ in range(18):
                w.day()
                time.sleep(0.03)
            assert w.book["pending"] and job.result is None
            w.run(4)
            assert w.book["pending"] is None and "too late" in w.what("dropped")[0]["why"]
            assert w.slowest < LIMIT_S, w.slowest
            job.thread.join(20)
            assert job.result["error"] == "killed", job.result
            used = ruler_purse.today(tmp, time.time())
            assert used["calls"] == 1 and used["used"] > 1000, used       # what may have been spent is counted
        finally:
            unlive()


@test("the purse's lock held by another fort: the cycle does not wait for it")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        w = live(World().install(), Model(reply), tmp)
        w.memory.ext["ruler"] = {"charter": CHARTER, "turns": {"founding": w.now}}
        try:
            with ruler_purse._lock(Path(tmp) / "ruler-forts.lock"), \
                    ruler_purse._lock(Path(tmp) / "ruler-purse.json.lock"):
                w.day()
                L.LIVE["lit"] = True
                w.day()
                assert w.book["pending"] and L.LIVE["job"].result is None and w.slowest < LIMIT_S, w.slowest
            settle()
            w.day()
            assert w.book["pending"] is None and w.what("council"), w.log
        finally:
            unlive()


@test("three years live: founded once with the big model, a council a season in the spotlight, leases kept")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        model = Model(reply)
        w = live(World().install(), model, tmp)
        try:
            live_days(w, 3 * 336)
            kinds = [k for k, _m in model.asked]
            assert kinds[0] == "founding" and kinds.count("founding") == 1
            assert set(model.models) == {("founding", "opus"), ("council", "sonnet")}
            asked = [t for t, x in w.log if x["what"] == "council"]
            assert 12 <= len(asked) <= 17, len(asked)         # each season, or a lease closed; 60 days apart
            assert min(b - a for a, b in zip(asked, asked[1:])) >= 58 * DAY
            assert w.book["charter"]["obsession"] == "bells" and w.book["wish"] == "a tower"
            assert w.book["stance"]["name"] == "craft"
            assert sum(x["result"] == "met" for x in w.what("closed")) >= 6
            o = w.what("opened")[0]
            assert o["by"] == "live" and o["name"].startswith("Hall of Åth") and w.book["ledger"][-1]["row"]
            used = ruler_purse.today(tmp, time.time())
            assert used["used"] == 3500 * len(model.asked) and set(used["by_kind"]) == {"founding", "council"}
            import tokens
            from datetime import date
            assert tokens.pc_used_today(date.today()) == used["used"]     # the other AI callers' cap sees it too
            assert ruler_ask.purse_cfg({})["used_elsewhere"] == 0         # and the ruler doesn't count itself twice
        finally:
            unlive()


@test("another fort in the spotlight: a council only when the agenda is empty, two years apart")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        model = Model(reply)
        w = live(World().install(), model, tmp, ruler_spotlight="Q")
        try:
            live_days(w, 5 * 336)
            assert L.LIVE["lit"] is False
            asked = [t for t, x in w.log if x["what"] == "council"]
            assert 2 <= len(asked) <= 3 and min(b - a for a, b in zip(asked, asked[1:])) >= 671 * DAY, asked
        finally:
            unlive()


@test("due: the seasons, the closed lease, the stuck chain")
def _():
    now, cfg = 260 * YEAR + 10 * DAY, dict(PLANNER_CONFIG)
    b = {"leases": [], "agenda": [], "ledger": [], "turns": {}}
    due = lambda lit=False, mode="live": L.council_due(b, mode, now, cfg, lit)  # noqa: E731
    assert due() and due(True)
    b["turns"]["council"] = now - 59 * DAY
    assert not due(True) and not due()
    b["turns"]["council"] = now - 65 * DAY
    assert due(True) and not due() and due(mode="scripted")
    b["leases"] = [{}]
    b["turns"]["council"] = now - 700 * DAY
    assert not due()
    b.update(leases=[], agenda=[{}])
    assert due()
    b["ledger"] = [{"closed": now - 20 * DAY}]
    assert not due()                                       # its agenda still moves


@test("the answer of another run, of a lost process, of a time undone; three bad ones in a row")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        texts = {"council": "no JSON at all"}
        model = Model(lambda kind, m: json.dumps(CHARTER) if kind == "founding" else texts["council"])
        w = live(World().install(), model, tmp)
        w.memory.ext["ruler"] = {"charter": CHARTER, "turns": {"founding": w.now}}
        try:
            live_days(w, 3)
            assert "requires one object" in w.what("answer")[0]["problems"][0]
            n = len(model.asked)
            live_days(w, 3)
            assert len(model.asked) == n                    # real minutes between two tries
            for _ in range(2):
                L.LIVE["again_at"] = 0
                live_days(w, 2)
            assert len(model.asked) == 3 and "council" in w.book["turns"]
            L.LIVE["again_at"] = 0
            live_days(w, 40)
            assert len(model.asked) == 3                    # the turn counts as held

            texts["council"] = None                         # hangs; then the clock goes back in the same memory
            w.now += 5 * DAY
            for _ in range(60):
                if w.book["pending"]:
                    break
                w.day()
            old = L.LIVE["job"]
            assert w.book["pending"]["ticket"] == old.id
            L.LIVE["again_at"] = float("inf")
            w.now -= 200 * DAY
            w.day()
            assert w.what("dropped")[-1]["why"] == "an older save was loaded" and w.book["pending"] is None
            old.thread.join(5)
            assert old.result.get("error") == "killed" or "denied" in old.result
            for run in ("another", None):
                w.memory.ext["ruler"]["pending"] = {"ticket": "x", "kind": "council", "asked": w.now, "rows": [],
                                                    "run": run or w.memory.fort_run}
                w.day()
                assert w.what("dropped")[-1]["why"] == "the call was lost at a restart"
        finally:
            unlive()


@test("over the day's budget: no call, tried again later, the fort goes on with its agenda")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        model = Model(reply)
        w = live(World().install(), model, tmp, ruler_day_share=0.0)
        try:
            live_days(w, 40)
            assert not model.asked and w.what("no_answer")[0]["why"] == "daily budget"
            assert L.LIVE["again_at"] > time.monotonic() + 1000
            assert w.book["charter"] and "founding" not in w.book["turns"]      # a plain charter meanwhile
        finally:
            unlive()


@test("frozen: one founding call, then its plan without any")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        model = Model(reply)
        w = live(World().install(), model, tmp)
        w.cfg["ruler_mode"] = "frozen"
        try:
            live_days(w, 400)
            assert [k for k, _m in model.asked] == ["founding"]
            assert [x["row"] for x in w.what("opened")][:3] == ["hall:library", "hall:jail", "hall:temple"]
        finally:
            unlive()


@test("the answer is judged on the newest report: a row gone from the menu or never offered opens nothing")
def _():
    with tempfile.TemporaryDirectory() as tmp:
        w = live(World().install(), Model(reply), tmp)
        w.memory.ext["ruler"] = {"charter": CHARTER, "turns": {"founding": w.now}}
        try:
            w.day()
            settle()
            w.day()
            settle()
            assert w.book["pending"]["rows"][:2] == ["hall:temple", "hall:jail"]
            w.book["pending"]["rows"].remove("hall:temple")
            w.day()
            assert [x["row"] for x in w.what("opened")] == ["hall:jail"], w.log
            assert "agenda[0].row requires an offered value" in w.what("answer")[0]["problems"]
        finally:
            unlive()


@test("tokens only from the fort's own acting autopilot; the old strategist rests while the ruler is live")
def _():
    import review
    w = World().install()
    s = w.state()
    try:
        assert L.may_call(s) is False
        ov = SimpleNamespace(LAST_FORT={"key": "k#1", "date": s["date"], "acting": True}, fort_key=lambda _s: "k#1",
                             JOURNAL=Path(tempfile.gettempdir()) / "no" / "journal.jsonl", STOP_FILE=Path("/no/such"))
        import overseer_cycle
        was, overseer_cycle._ov = overseer_cycle._ov, ov
        try:
            assert L.may_call(s) is True
            ov.LAST_FORT["acting"] = False
            assert L.may_call(s) is False
            ov.LAST_FORT["acting"] = True
            assert L.may_call(dict(s, settings={"mode": "advisor"})) is False
            assert L.may_call(dict(s, date={"year": 1, "tick": 1})) is False
        finally:
            overseer_cycle._ov = was
        PLANNER_CONFIG["ruler_mode"] = "live"
        try:
            out = review.maybe_review(None, None, None, None, {}, [])        # nothing of it is even looked at
            assert out.proposals == [] and out.journal is None and out.say == []
        finally:
            PLANNER_CONFIG["ruler_mode"] = "off"
        assert L.live() is False
    finally:
        unlive()


@test("the catalogue can only add, and only so much; what it breaks is undone")
def _():
    from planner_core import Proposal
    w = World().install()
    try:
        w.run(2)
        cat = sys.modules["ruler_catalog"]
        mine = [Proposal("food", {"type": "work_order"}, "hungry", 5), Proposal("drink", {"type": "work_order"}, "dry", 6)]

        def greedy(lease, s, ctx, proposals, notes):
            del proposals[0]
            proposals.extend(Proposal("ruler", {"type": "polish", "n": i}, "more", 90) for i in range(5))
        cat.push = greedy
        ps = list(mine)
        L.push(w.state(), SimpleNamespace(memory=w.memory, cfg=w.cfg, now=w.now), ps, [])
        assert ps[:2] == mine and len(ps) == 2 + 4
        did = w.book["leases"][0]["did"]
        features.record({"type": "polish", "n": 0}, {"ok": True}, w.memory, w.now, w.cfg)
        features.record({"type": "polish", "n": 1}, {"ok": False}, w.memory, w.now, w.cfg)
        features.record({"type": "work_order"}, {"ok": True}, w.memory, w.now, w.cfg)
        assert w.book["leases"][0]["did"] == did + 1
        for part in ("menu", "value", "flags"):
            was = getattr(cat, part)
            setattr(cat, part, lambda *a: 1 / 0)
            L.LIVE["menu_at"] = None
            notes = features.note_cycle(w.state(), w.memory, w.cfg, w.now)
            assert any("ZeroDivisionError" in n for n in notes) and w.book["leases"], (part, notes)
            setattr(cat, part, was)
    finally:
        unlive()


@test("the catalogue as it is being built: other parameters in another order, steps returned, its own account")
def _():
    from planner_core import Proposal
    w = World().install()
    cat, took = sys.modules["ruler_catalog"], []
    menu, value, slow = cat.menu, cat.value, cat.push
    cat.menu = lambda s, memory, book, cfg: menu(s, memory, cfg, w.now)
    cat.value = lambda s, measure, memory=None: value(measure, s, memory)
    cat.flags = lambda s, memory, cfg, book, now: {"food_low": book["leases"][0]["id"] > 99}
    cat.decrees = lambda s, memory, cfg, actions=(): [{"id": "room:7", "kind": "room", "title": "R", "params": ["tomb"]}]
    cat.push = lambda s, memory, lease, cfg, proposals=(), stance=None: (
        [Proposal("ruler", {"type": "start_project", "kind": lease["kind"], "ruler": True}, "x", 9)] if lease else [])
    cat.decree_step = lambda decree, s, cfg: Proposal("ruler", {"type": "give_room", "kind": decree["param"], "ruler": True}, "x", 9)

    def dispatched(action, reply, memory, now, book):
        took.append(action["type"])
        if action["type"] == "start_project":
            book["leases"][0]["did"] += 1
    cat.dispatched = dispatched
    try:
        w.run(12)
        assert "give_room" in took and "start_project" in took, took
        assert w.book["decrees"][0]["seen"] is not None and took.count("give_room") == 1, w.book["decrees"]
        ended = w.what("closed")[0]
        assert ended["result"] == "met" and ended["did"] == took.count("start_project"), (ended, took)      # counted once, by the catalogue
    finally:
        unlive()


@test("a stance moves the sliders for the plan alone, never in danger; the owner's stay in the report")
def _():
    w = World().install()
    cat = sys.modules["ruler_catalog"]
    cat.stance_traits = lambda s, stance, cfg: {"militarism": 60} if stance["name"] == "arm" else None
    s, seen = dict(w.state(), settings={"mode": "autopilot", "traits": {"militarism": 0}}), []
    own = s["settings"]

    def plan(state, memory, cfg):
        seen.append(state["settings"]["traits"]["militarism"])
        if len(seen) == 2:
            raise ValueError("x")
        return "planned"
    try:
        w.memory.ext["ruler"] = {"stance": {"name": "arm", "until": 1}}
        assert L.planned(plan, s, w.memory, w.cfg) == "planned" and s["settings"] is own
        try:
            L.planned(plan, s, w.memory, w.cfg)
        except ValueError:
            pass
        assert s["settings"] is own and own["traits"] == {"militarism": 0}
        L.planned(plan, s, w.memory, dict(w.cfg, ruler_mode="off"))
        L.planned(plan, dict(s, civ_alert=True), w.memory, w.cfg)
        w.memory.ext["ruler"]["stance"] = {"name": "build", "until": 1}
        L.planned(plan, s, w.memory, w.cfg)
        assert seen == [60, 60, 0, 0, 0], seen
    finally:
        unlive()


@test("the spotlight goes round the forts a day each, and passes on at once from one that is gone")
def _():
    noon = 1766491200.0
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        look = lambda who, now, c=None: ruler_ask.spotlight(t, who, now, c)  # noqa: E731
        assert look("DF-AI", noon, {"obsession": "bells", "voice": "x"})[0] is True
        assert look("DF-AI-B", noon + 60, {"ambition": ["axes"], "plan": ["jail"]}) == (False, {"DF-AI": {"obsession": "bells"}})
        assert look("DF-AI-C", noon + 70)[0] is False
        look("DF-AI", noon + 86400)
        assert look("DF-AI", noon + 86400) == (True, {"DF-AI-B": {"ambition": ["axes"], "plan": ["jail"]}})   # the others were asleep
        assert ruler_ask.sister_lines({"DF-AI-B": {"ambition": ["axes"], "plan": ["jail"]}}) == ["DF-AI-B: axes; jail"]
        look("DF-AI-B", noon + 86410)
        look("DF-AI-C", noon + 86420)
        look("DF-AI", noon + 2 * 86400)
        for f in ("DF-AI-B", "DF-AI-C", "DF-AI"):
            look(f, noon + 2 * 86400 + 5)
        got = [f for f in ("DF-AI", "DF-AI-B", "DF-AI-C") if look(f, noon + 2 * 86400 + 9)[0]]
        assert got == ["DF-AI"]
        lit = []
        for hour in range(0, 97):                                                # all awake: one each day, in turn
            for f in ("DF-AI", "DF-AI-B", "DF-AI-C"):
                if look(f, noon + 2 * 86400 + hour * 3000)[0] and (not lit or lit[-1] != f):
                    lit.append(f)
        assert lit[:4] == ["DF-AI", "DF-AI-B", "DF-AI-C", "DF-AI"], lit
        (t / "ruler-forts.json").write_text("{torn")
        assert look("DF-AI-B", noon)[0] is True
        import tokens
        was, tokens.FORT_LABEL = tokens.FORT_LABEL, "DF-AI-C"
        try:
            assert ruler_ask.named("auto", "k") is None
            assert ruler_ask.named("c", "k") and ruler_ask.named("df-ai-c", "k") and ruler_ask.named("K", "k")
            assert ruler_ask.named("B", "k") is False
        finally:
            tokens.FORT_LABEL = was


@test("config.json's ruler keys are taken when they are of the right kind")
def _():
    import dfhack
    from features import f_ruler
    was = dfhack.CONFIG_PATH
    with tempfile.TemporaryDirectory() as tmp:
        dfhack.CONFIG_PATH = Path(tmp) / "config.json"
        try:
            dfhack.CONFIG_PATH.write_text(json.dumps({"ruler_mode": "scripted", "ruler_council_days": "often",
                                                      "ruler_day_share": 0.5, "ruler_new": 1, "ruler_on": 0}))
            c = f_ruler._config()
            assert (c["ruler_mode"], c["ruler_council_days"], c["ruler_day_share"], c["ruler_on"]) == ("scripted", 60, 0.5, True)
            assert "ruler_new" not in c
            dfhack.CONFIG_PATH.write_text(json.dumps({"ruler_mode": "LIVE"}))
            assert f_ruler._config()["ruler_mode"] == "off"
        finally:
            dfhack.CONFIG_PATH = was


@test("the saga: an undertaking its own steps finished is a work of the fort; one that failed is only noted")
def _():
    import saga
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        date = {"year": 252, "tick": 40000, "day": 6, "month": "Slate", "season": "spring"}
        lines = [{"what": "opened", "id": 1, "name": "Hall of Åth", "text": "The ruler begins Hall of Åth"},
                 {"what": "closed", "id": 1, "name": "Hall of Åth", "result": "met", "did": 2, "text": "kept"},
                 {"what": "closed", "id": 2, "name": "Cells", "result": "met", "did": 0, "text": "The ruler's Cells: the rules"},
                 {"what": "check", "id": 3}]
        (d / "journal.jsonl").write_text("".join(json.dumps({"kind": "ruler", "date": date, **x}) + "\n" for x in lines),
                                         encoding="utf-8")
        s = {"date": date, "fort": {"name": "T"}, "dwarves": {"total": 9}}
        saga.note(s, d, d / "journal.jsonl", "k")
        rows = saga.read(d)
        assert [(r["kind"], r["what"]) for r in rows] == [
            ("ruler", "The ruler begins Hall of Åth"), ("work", "The ruler's undertaking Hall of Åth was done"),
            ("ruler", "The ruler's Cells: the rules")], rows


if __name__ == "__main__":
    finish()
