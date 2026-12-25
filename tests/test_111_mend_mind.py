"""(0.111) What the outside reader found in the merged "mind" part, mended.

    python tests/test_111_mend_mind.py
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import test_110_ruler_honest as T  # noqa: E402
import test_111_setup_new_version as V  # noqa: E402
from harness import finish, test  # noqa: E402
import bridge as B  # noqa: E402
import new_version as N  # noqa: E402
import ruler_night  # noqa: E402
import ruler_push as P  # noqa: E402


@test("another fort is loaded: the old one's kept events go, those that came with its first report stay")
def _():
    was = dict(B.EVENTS_KEPT)
    with tempfile.TemporaryDirectory() as tmp:
        rep, ev = Path(tmp) / "state.json", Path(tmp) / "events.json"
        b = B.Bridge.__new__(B.Bridge)
        b.join_events, b.version = True, {"state_events": True}
        b._call = lambda *a, **k: {"ok": True, "file": str(rep), "events_file": str(ev), "events_count": 1}

        def report(world, what):
            rep.write_text(json.dumps({"fort": {"world": world, "site_id": 1}}))
            ev.write_text(json.dumps({"events": [{"kind": what}]}))
            b.state(tier="pulse")
            return [e["kind"] for e in B.EVENTS_KEPT["list"]]
        try:
            B.EVENTS_KEPT.update(list=None, fort=None)
            assert report("one", "a") == ["a"] and report("one", "b") == ["a", "b"]
            assert report("two", "c") == ["c"]
            assert [e["kind"] for e in b.events()] == ["c"]
        finally:
            B.EVENTS_KEPT.update(was)


@test("a closed hall's last pieces are ordered though another level waits for as many as are on order")
def _():
    s, m, b, now, cfg = T.library(waiting={"Table": 2})
    s["projects"]["open"] = [{"id": 5, "kind": "dining", "phase": "furnish", "furnish": {"waiting": {"Table": 1}}}]
    s["stocks"].update(boulders=200, wood=100)
    s["orders"] = []
    from planner_core import queued
    from planner_build_time import family
    real = P._last_pieces

    def got(on_order):
        s["orders"] = [{"recipe": "stone_table", "amount_left": on_order}] if on_order else []
        assert queued(s, family("Table")) == on_order
        return sum(p.action["amount"] for p in real(s, m, b["leases"][0], cfg, P._closed_hall(s, m, b["leases"][0], cfg)))
    assert got(0) == 2 and got(1) == 2 and got(2) == 1 and got(3) == 0, [got(i) for i in range(4)]


@test("the morning page holds this night's calls against its cap, not an older night's with a higher one")
def _():
    H = 3600
    book = {"recent": [[0, 200], [H, 40], [40 * H, 90], [45 * H, 30]]}
    assert ruler_night.most_in(book, 20) == 240 and ruler_night.most_in(book, 20, 30 * H) == 120
    assert ruler_night.most_in(book, 20, H) == 240            # (a call before the night counts in the window it ends in)
    assert "start.timestamp()) >" in (ROOT / "brain" / "ruler_night.py").read_text(encoding="utf-8")


@test("own reads the DFHack's versions as look does: a name without v0. is known, a LOCAL table is no yes")
def _():
    with V.Pc() as pc:
        V.no(lambda: N.own(pc.brain, N.Pack(pc.zip("l.zip", symbols=V.table("v0.53.17 win64 LOCAL"))), lambda exe: False), "not made for it")
        assert N.own(pc.brain, N.Pack(pc.zip("n.zip", symbols=V.table("v53.17 win64 STEAM"))), lambda exe: False)


@test("the dry runs' first failure is told in words, not in the nulls of the self-test's length")
def _():
    import selftest
    real = selftest.main

    def main(args):
        if args:
            print("[FAIL] the lever")
            return 1
        print("x" * 500)
        selftest.RESULTS.append(("PASS", "a", ""))
        return 0
    g = N.Game.__new__(N.Game) if hasattr(N, "Game") else None
    g = g or next(c for c in vars(N).values() if isinstance(c, type) and hasattr(c, "selftests")).__new__(
        next(c for c in vars(N).values() if isinstance(c, type) and hasattr(c, "selftests")))
    g.bridge, kept = None, list(selftest.RESULTS)
    selftest.main = main
    try:
        assert g.selftests() == ["dry runs: 1 failed: [FAIL] the lever"], g.selftests()
    finally:
        selftest.main = real
        selftest.RESULTS[:] = kept


if __name__ == "__main__":
    sys.exit(finish())
