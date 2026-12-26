"""(0.118, 8.6 and 10.3) The ruler's menu holds what is his to choose, what the code has finished and what one sees in the fort:
no order of the fort's own defence, no trip that is the fort's own war, no work whose switch waits for its proof, a landmark by
the hands it takes; and the pairs of the scripted and frozen arms played without a token.

    python tests/test_118_rulermenu_choice.py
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

import planner_design as PD  # noqa: E402
import planner_missions as PM  # noqa: E402
import ruler_arms as A  # noqa: E402
import ruler_catalog as C  # noqa: E402
import ruler_charter as CH  # noqa: E402
import ruler_lease as L  # noqa: E402
import ruler_offers as O  # noqa: E402
import ruler_pairs as RP  # noqa: E402
import ruler_works as W  # noqa: E402
import scenario_ruler as SRU  # noqa: E402
from planner_core import Memory, abs_tick  # noqa: E402
from test_112_ruler_menu import CFG, fort  # noqa: E402

FORTS = ("a-y254-winter", "b-y253-winter", "f-y253-summer")


@test("bolts and suits, the fort's own defence, are on no menu and in no plan; their key brings them back")
def _():
    seen = set()
    for name in FORTS:
        rows, old = fort(name)[3], fort(name, {**CFG, "ruler_arms_on": True})[3]
        assert not {"bolts", "suits"} & set(rows), name
        assert set(rows) == set(old) - {"bolts", "suits"}, (name, set(rows) ^ set(old))
        seen |= set(old)
    assert {"bolts", "suits"} <= seen, seen
    assert not {"bolts", "suits", "stores"} & set(C.offered_kinds(CFG)) and "bolts" in C.offered_kinds({**CFG, "ruler_arms_on": True})


@test("a lease switches on nothing that waits for its proof: magma, the drawn plan, the slab and the bait room; what is begun is finished")
def _():
    import test_109_ruler_works as TW
    s, m = TW.fort(), Memory()
    shipped = {**TW.CFG, "ruler_trial_works_on": False, "ruler_mist_if_on": True}
    for kind in W.TRIALS:
        assert W.row(kind, s, m, TW.CFG) and W.row(kind, s, m, shipped) is None, kind
    assert not {*W.TRIALS, "mist"} & set(C.offered_kinds(shipped)) and {"landmark", "nature", "depot"} <= set(C.offered_kinds(shipped))
    assert "mist" in C.offered_kinds({**shipped, "mist_on": True})
    assert W.CONFIG["ruler_trial_works_on"] is False
    m = TW.leased(s, "ambush")               # (open since before this version)
    assert W.apply(s, m, shipped).get("ambush_on") is True


def abroad(home=17, **by):
    import test_109_ruler_works as TW
    s, m = TW.fort(), Memory()
    m.missions_seen = {"missions_back": home, "home_by": by}
    s["settings"].update(missions="all", send_missions=True)
    s["missions"] = {"targets": [{"goal": "raid", "site_id": 674, "at_war": True}, {"goal": "pillage", "site_id": 674, "at_war": True}],
                     "raid_sites": {"rows": []}}
    return s, m, {**TW.CFG, "ruler_menu_on": True}


@test("missions: a fort that knows only raids has no row (17 trips home were its own war); a place of his sort brings it, and only such a trip counts")
def _():
    s, m, cfg = abroad(17, raid=5, pillage=12)
    assert O.missions(s, m, cfg, 99) is None and O.missions_home(s, m) == 0
    s["missions"]["targets"].append({"goal": "explore", "site_id": 5, "dist": 9})
    r = O.missions(s, m, cfg, 99)
    assert (r["now"], r["target"], r["params"]) == (0, 1, {"first": ["far places"]}), r
    m.missions_seen["turns"] = {"explored": {"5": abs_tick(s) - 1200}, "hits": {}}
    assert O.missions(s, m, {**cfg, "missions_errands_on": True}, 99) is None, "explored already"
    s, m, cfg = abroad(0)
    s["missions"]["targets"].append({"goal": "explore", "site_id": 5, "dist": 9})
    assert O.missions(s, m, cfg, 99) is None, "none ever came home"


@test("the trips home are counted by their sort as they come in")
def _():
    s, m, _cfg = abroad(0)
    m.missions_seen = {"missions_back": 2, "out": {str(i): {"goal": g, "since": 0, "site_id": 5, "seen_away": True} for i, g in enumerate(("explore", "raid"))}}
    s["missions"].update(controllers=[], unknown=[], reports={"n": 0}, spoils={"n": 0})
    PM.note_missions(s, m, {})
    assert m.missions_seen["missions_back"] == 4 and m.missions_seen["home_by"] == {"explore": 1, "raid": 1}, m.missions_seen
    assert O.missions_home(s, m) == 1


@test("a landmark asks for workers and miners, not for two idle ones that day (two of three built were begun with 0 or 1)")
def _():
    import test_109_ruler_works as TW
    cfg = {**TW.CFG, "showpieces_on": True}
    s, m = TW.fort(), Memory()
    s["dwarves"]["idle_free"] = 0
    s["labor"] = {**(s.get("labor") or {}), "adults": 60, "miners": 5, "dig": 10}
    r = W.row("landmark", s, m, cfg)
    assert r and r["block"] == [], r
    assert "no hands to spare" in W.row("nature", s, m, cfg)["block"]
    for k, v in (("miners", 1), ("dig", 900), ("adults", 9)):
        t = copy.deepcopy(s)
        t["labor"][k] = v
        assert any("too few workers" in b for b in W.row("landmark", t, m, cfg)["block"]), k
    with patch.object(PD, "landmark_times", lambda *_a: "food is short"):
        assert "food is short" in W.row("landmark", s, m, cfg)["block"], "what its own rule would wait for once the lease is open"


@test("drawings of two levels: the tombs, finished three times on 26 Dec, are offered; the others still not; a hall by the land the same")
def _():
    m = Memory()
    assert set(O.halls(m)) == {"gate_hall", "god_hall", "great_hall", "necropolis"}
    import test_109_ruler_works as TW
    assert not {"chronicle_hall", "descent"} & set(W.row("nature", TW.fort(), m, TW.CFG)["params"]["hall"])


def call(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), patch.object(subprocess, "Popen", lambda *a, **k: 1 / 0), patch.object(subprocess, "run", lambda *a, **k: 1 / 0):
        return RP.main([str(a) for a in argv]), out.getvalue()


@test("pairs --free: scripted against frozen, no live run, no word of tokens to spend; the charter is there and the frozen run takes it")
def _():
    import test_112_ruler_pairs as TP
    with TP.ready(5) as (tmp, out, argv):
        code, said = call(*argv, "--free")
        assert code == 0 and "5 pairs from 5 save(s), 10 runs. Nothing was started" in said and "No run spends a token." in said, said
        text = (out / RP.RUNS).read_text()
        assert "--spend-tokens" not in text and "ruler_live" not in text and " charter --out" not in text, text
        assert text.count("ruler_scripted") == 5 and text.count("ruler_frozen") == 5 and text.count("$env:DFAI_RULER_CHARTER") == 5
        path = RP.charter_of(out, 3)
        with patch.dict(os.environ, {"DFAI_RULER_CHARTER": str(path)}):
            assert not SRU.spends("ruler_frozen") and not SRU.spends("ruler_scripted")
            d = SRU.settings(SRU.SCENARIOS["ruler_frozen"], tmp, "s", {})
        assert d["live"] is False and CH.order(d["config"]["ruler_charter_given"]) == RP.FREE_PLAN, d
        assert "written by prepare" in call("charter", "--out", out, "--save-no", 1)[1]
        for n in range(1, 6):
            for arm in ("scripted", "frozen"):
                TP.fake(out, n, arm)
        said = call("status", "--out", out)[1]
        assert "live" not in said and "5 of 5 pairs can be judged" in said, said
        assert call("pack", "--out", out)[0] == 0
        key = json.loads((out / RP.KEY).read_text())
        (out / RP.JUDGE / "answers.json").write_text(json.dumps({i: {"better": p["arms"].index("frozen") + 1, "why": "x", "guess": ""} for i, p in key["pairs"].items()}))
        code, said = call("reveal", "--out", out)
        assert code == 0 and "preferred in 5 of 5" in said and "3% of the time" in said and "says nothing" in said and "BY THE RULE" not in said, said
    with TP.ready(2) as (tmp, out, argv):
        assert "--charter goes with --free" in call(*argv, "--charter", "x.json")[1]
        assert "no charter with a plan" in call(*argv, "--free", "--charter", tmp / "none.json")[1]


@test("the frozen arm on the free plan begins with a kind never yet finished by a lease, and every kind of that plan is one the menu may hold")
def _():
    assert set(RP.FREE_PLAN) - {"mist"} <= set(C.offered_kinds({**CFG, "ruler_trial_works_on": False}))
    s, m, book, rows = fort("b-y253-winter")
    book["charter"] = RP.free_charter()
    may = {k for k, r in rows.items() if L.can_open(book, r, abs_tick(s), CFG)[0]}
    got = [x["row"] for x in A.frozen(book, list(rows.values()), [], abs_tick(s), CFG)["agenda"]]
    want = [k for k in RP.FREE_PLAN if k in may][:3]
    assert [next(k for k, r in rows.items() if r["id"] == g) if not g.startswith("craft") else "craft" for g in got] == want and got, (got, want, may)


if __name__ == "__main__":
    finish()
