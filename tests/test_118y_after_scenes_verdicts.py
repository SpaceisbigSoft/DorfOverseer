"""(0.118y after-scenes) The scenes of the night after, launcher to verdict: what would have made one void, or a false pass or fail.

    python tests/test_118y_after_scenes_verdicts.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
try:
    import lupa.lua53  # noqa: F401
except ImportError:
    print("SKIPPED: these tests need the lupa package (pip install lupa)")
    sys.exit(0)
import scenario_bench as SB  # noqa: E402
import scenario_defs as SD  # noqa: E402
import scenario_fake as SF  # noqa: E402
import scenario_ground as SGR  # noqa: E402
import test_111_brook_bench as BB  # noqa: E402
import test_112_siege_ground as TG  # noqa: E402
import test_118_scenes2_brook as KB  # noqa: E402

DAY = 1200
WINTER = "it is winter within 60 days: a pool outside would freeze"


@test("the moat in autumn: refused with the days till spring; a gate with no room is said at once, spring would change nothing")
def _():
    b = BB.Bench("moat")
    b.W.season = 403200 - 100 * DAY
    r = b.stage(kind="moat")
    assert r.rejected and "winter" in r.error and r.wait_days == 100, dict(r)
    b.g.lua.execute("""local env = ...; local old = env.T
        env.T = function(x, y, z) local t = old(x, y, z); if y == 54 and z == 100 and x == 50 then t.building = true end return t end""", b.g.env)
    r = b.stage(kind="moat")
    assert r.rejected and "no gate of this fort has room" in r.error and r.wait_days is None, dict(r)


def moat(checks, after=0, days=60):
    """A made-up run whose staging is refused for winter so long, then for a siege `after` days."""
    slot, said = SF.FakeSlot("works_moat", "pass"), []
    real, at = slot.ask, {}

    def ask(op, **q):
        if op == "works" and not q.get("dry"):
            t = slot.abs()
            gone = (t - at.setdefault("t", t)) / DAY
            if gone < days:
                return {"ok": False, "rejected": True, "error": WINTER, "wait_days": int(days - gone) + 1}
            if gone < days + after:
                return {"ok": False, "rejected": True, "error": "there is already a threat on the map (a goblin)"}
            at["staged"] = gone
        return real(op, **q)
    slot.ask = ask
    p = SB.Play(slot, "works_moat", clock=slot.clock, sleep=slot.sleep, log=said.append)
    p.checks = checks
    return p.run(), at.get("staged"), said


@test("a moat's run of its own waits for spring, and for what is in the way then; a gauntlet goes on without it")
def _():
    r, staged, said = moat(True, after=8)
    assert r["outcome"] == "pass" and 68 <= staged < 72, (r["reasons"], staged)
    assert sum("winter" in x for x in said) == 1, [x for x in said if "winter" in x]
    r, staged, _said = moat(True, after=40)
    assert r["outcome"] == "void" and "already a threat" in r["reasons"][0], r["reasons"]
    r, staged, _said = moat(False)
    assert r["outcome"] == "void" and "winter" in r["reasons"][0] and staged is None, r["reasons"]


@test("the brook's scene lays the floodgate and mechanisms down as the works' scenes do; what fails of it stops nothing")
def _():
    f = KB.Fort()
    try:
        n = []
        f.X.G.parts = lambda: n.append(1) or 26
        r = f.X.stage(False)
        assert r.ok and r.parts == 26 and len(n) == 1, dict(r)
    finally:
        f.end()


def choke(fight, by="archer"):
    b = {"year": 251, "tick": 3000, "citizens": [1, 2], "soldiers": [], "outside": [], "entrances": [], "staged": []}
    tr = SD.Track(SD.SCENARIOS["beast_choke"], {"units": [900]}, b)
    for i in range(1, 20):
        down, dead = i < 6, i > 8                 # (up again without bolts, the next squad on its way)
        ch = {"state": "ready", "target": {"id": 900}, "fight": {"id": 900, **fight}, **({"hatch": True, "hatch_for": "fight", "manned": 2} if down else {})}
        tr.update({**b, "tick": 3000 + i * 300, "choke": ch, "staged": [{"id": 900, "found": True, "dead": dead, "active": not dead, "reach": False,
                                                                       **({"ended_by": by, "ended_of": "BLEED"} if dead else {})}]})
        got = SD.judge(tr, {"cycles": 5, "errors": 0, "restarts": 0}, final=False)
        if got:
            return got


@test("beast_choke: shot from the openings, dead of it while one squad gives way to the next: a pass; never hit from there: void as before")
def _():
    hit = {"looks": 9, "manned": 5, "most": 2, "tunnel": 3, "front": 3, "both": 3, "wounds": 4, "ours": 4}
    assert choke(hit)[0] == "pass", choke(hit)
    for k in ("both", "ours"):
        assert choke({**hit, k: 0})[0] == "void", k
    assert choke(hit, by="citizen")[0] == "void"


@test("the armies: a siege sat out before the gates to the end of its days; the time over with five lines and no fail is a pass, with fewer void")
def _():
    def sits(f, _a, _n):
        TG.held(f)
        g = f["siege"]
        if g.get("arrived"):
            g.update(state="here", alive=140, last_seen=f["year"] * SD.YEAR + f["tick"])
    whole = TG.ground(TG.Slot(change=sits), armies=8)
    assert whole["outcome"] == "pass" and all(p["kind"] == "held" for p in whole["parts"]), whole["reasons"]
    each = whole["minutes"] / 8
    r = TG.ground(TG.Slot(change=sits), armies=8, minutes=each * 6.6)
    n = sum(p["kind"] in SGR.COUNTS for p in r["parts"])
    assert SGR.ENOUGH <= n < 8 and r["outcome"] == "pass" and "real minutes" in " ".join(r["reasons"]), (n, r["reasons"])
    r = TG.ground(TG.Slot(change=sits), armies=8, minutes=each * 3.5)
    assert r["outcome"] == "void", r["reasons"]


if __name__ == "__main__":
    finish()
