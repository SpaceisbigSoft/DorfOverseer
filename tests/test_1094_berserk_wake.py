"""(0.109.4) Soldiers asleep woken while a dwarf is berserk (lua/ai-berserk-wake.lua; the owner, 24 Dec). The bench
of 24 Dec 18:41, run 2: a drafted one fell asleep, two were too few, the squad went 325 ticks later.

    python tests/test_1094_berserk_wake.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, make_test, test  # noqa: E402

import berserk_replay as R  # noqa: E402
import test_109_berserk as TB  # noqa: E402
import test_1091_berserk_together as T  # noqa: E402

lua_test = make_test(before=TB.need)
AXE, NEAR, FAR, HE = 16786, 16785, 16782, 16787


def fort(asleep=(NEAR, FAR), timer=300):
    """He with his pick; a squad of three, one awake beside the way, two asleep on it. Nobody else fit to be drafted."""
    g = R.Replay("16:43", 1)
    src = (ROOT / "lua" / "ai-berserk-wake.lua").read_text(encoding="utf-8")
    g.lua.execute("""local W, src = ...
      W.K = setmetatable({}, {__index = W.env})
      assert(load(src, 'ai-berserk-wake', 't', W.K))()
      W.mods['ai-berserk-wake'] = W.K
      W.mods['ai-health'] = {is_patient = function(u) return u.sick == true end}
      W.env.df.job_type = {[1] = 'Sleep', [2] = 'Rest', Sleep = 1, Rest = 2}""", g.W, src)
    for uid in list(g.W.units.keys()):
        if uid not in (AXE, NEAR, FAR, HE):
            g.move(uid, 80, 149, 166)
            g.W.units[uid].sad = True
    g.squad(AXE, NEAR, FAR)
    g.move(HE, 130, 149, 169)
    g.move(AXE, 112, 149, 169)
    g.move(NEAR, 105, 149, 169)
    g.move(FAR, 90, 149, 169)
    for uid in asleep:
        sleep(g, uid, timer)
    g.mad(HE)
    return g


def sleep(g, uid, timer=300, out=40):
    u = g.W.units[uid]
    u.counters.unconscious = out
    u.job = g.lua.table_from({"current_job": g.lua.table_from({"job_type": 1, "completion_timer": timer})})


def df(g, mode):
    """What the game makes of it: 'wakes' (the job's end wakes him), 'counter' (the job ends, he stays out), 'ignores'."""
    for u in g.W.units.values():
        j = u.job and u.job.current_job
        if j and j.job_type == 1 and j.completion_timer == 0 and mode != "ignores":
            u.job.current_job = None
            if mode == "wakes":
                u.counters.unconscious = 0


def look(g, n=1, mode="wakes"):
    for _ in range(n):
        g.W.look(1)
        df(g, mode)
    assert not g.B.report().wake_error and not g.B.report().near_error, (g.B.report().wake_error, g.B.report().near_error)


def ids(g, what):
    return [int(x[1].split()[0].rstrip(":")) for x in g.log(what)]


@lua_test("too few awake: those asleep are woken, the nearest first, and they count and go; the counter is never written when the job's end is enough")
def _():
    g = fort()
    look(g, 2)
    assert ids(g, "wake") == [NEAR, FAR] and g.row().armed == 1, g.log()
    look(g, 3)
    assert NEAR in ids(g, "woke") and not g.log("wake again"), g.log()
    assert g.row().armed == 3 and g.row().state == "gathering", dict(g.row())
    for i, uid in enumerate((NEAR, FAR)):                      # (nobody walks in this fake: they come to the spot)
        g.move(uid, 111 - i, 149, 169)
    look(g)
    assert g.row().state == "hunted" and g.row().going == 3, (dict(g.row()), g.log())
    assert "16785 pick" in g.log("men")[-1][1] and " woken" in g.log("men")[-1][1], g.log("men")


@lua_test("only as many as needed: a strong one near is enough with him awake, the other sleeps on; enough awake: nobody is touched")
def _():
    g = fort()
    g.W.units[NEAR].mining = 40
    look(g, 6)
    assert ids(g, "wake") == [NEAR] and g.W.units[FAR].job.current_job.completion_timer == 300, g.log()
    g = fort(asleep=(FAR,))
    g.W.units[NEAR].mining = 40
    look(g, 6)
    assert not g.log("wake") and g.W.units[FAR].counters.unconscious == 40, g.log()


@lua_test("the job's end alone doesn't wake him: the counter once, then `woke`; DF ignores both: `sleeps on`, one try, nothing more")
def _():
    g = fort()
    look(g, 6, "counter")
    assert NEAR in ids(g, "wake again") and any("counter cleared" in x[1] for x in g.log("woke")), g.log()
    g = fort()
    for _ in range(12):
        look(g, 1, "ignores")
        for uid in (NEAR, FAR):                                # (put back by the game each time)
            g.W.units[uid].counters.unconscious = 40
    for what in ("wake", "wake again", "sleeps on"):
        assert sorted(ids(g, what)) == sorted((NEAR, FAR)), (what, g.log())
    assert not g.log("woke") and "sleeps on" in g.log("men")[-1][1], g.log()


@lua_test("never one hurt, ill, in pain, drunk, a patient, a child, one out without a Sleep job, one who can't walk to him, a civilian")
def _():
    def with_(f):
        g = fort()
        f(g)
        look(g, 6, "ignores")
        assert NEAR not in ids(g, "wake"), g.log()
        assert g.W.units[NEAR].counters.unconscious == 40, g.log()
        return g
    put = lambda **kw: (lambda g: [g.W.units[NEAR].__setitem__(k, v) for k, v in kw.items()])  # noqa: E731
    count = lambda name, two=False: (lambda g: g.lua.execute(  # noqa: E731
        "local u, k, two = ... u.counters2 = {}; (two and u.counters2 or u.counters)[k] = 5", g.W.units[NEAR], name, two))
    assert "a patient" in with_(put(sick=True)).log("left asleep")[0][1]
    with_(put(child=True))
    with_(lambda g: g.lua.execute("(...).body = {blood_max = 100, blood_count = 60}", g.W.units[NEAR]))
    for k in ("winded", "stunned", "webbed", "suffocation", "pain", "nausea", "dizziness"):
        assert k in with_(count(k)).log("left asleep")[0][1]
    for k in ("paralysis", "numbness", "fever"):
        with_(count(k, True))
    with_(lambda g: g.W.units[NEAR].job.__setitem__("current_job", None))
    with_(lambda g: g.W.units[NEAR].job.current_job.__setitem__("job_type", 2))
    with_(lambda g: g.move(NEAR, 500, 500, 100))
    g = fort()
    sleep(g, 16788)                                            # (a civilian)
    g.move(16788, 112, 149, 169)
    look(g, 6)
    assert 16788 not in ids(g, "wake") and g.W.units[16788].counters.unconscious == 40, g.log()


@lua_test("knocked out, or hurt, after the first step: the counter is left as it is")
def _():
    for change in ("u.counters.unconscious = 90", "u.sick = true"):
        g = fort()
        look(g, 2, "ignores")
        assert NEAR in ids(g, "wake")
        g.lua.execute("local u = ... " + change, g.W.units[NEAR])
        look(g, 5, "ignores")
        assert NEAR not in ids(g, "wake again") and NEAR in ids(g, "sleeps on") and g.W.units[NEAR].counters.unconscious >= 40, g.log()


@lua_test("switched off, halted, no berserk or another madness: nobody is woken; a second berserk later: each may be tried again")
def _():
    for how in ("off", "halted", "sane", "raving"):
        g = fort()
        if how == "off":
            g.W.K.set(False)
            assert g.B.report().wake is False
        if how in ("sane", "raving"):
            g.mad(HE, -1 if how == "sane" else 6)
        look(g, 6) if how != "halted" else g.W.look(6, True)
        assert not g.log("wake") and g.W.units[NEAR].counters.unconscious == 40, (how, g.log())
    g = fort()
    look(g, 4, "ignores")
    g.W.units[HE].dead = True
    look(g, 2, "ignores")
    assert g.B.state().woken is None
    n = len(g.log("wake"))
    sleep(g, NEAR)
    g.W.units[HE].dead = False
    look(g, 4, "ignores")
    assert len(g.log("wake")) > n, g.log()


@lua_test("a file that is missing or fails leaves the soldiers as before, and the report says it")
def _():
    g = fort()
    g.W.mods["ai-berserk-wake"] = None
    g.W.look(3)
    assert g.row().state == "gathering" and "ai-berserk-wake" in g.B.report().wake_error and not g.B.report().near_error, dict(g.row())


@test("the switch reaches the game: asked only where it differs, and never of an older game side")
def _():
    s = TB.fort({"state": "gathering"})
    ask = lambda cfg: [p.action for p in T._hold(s, cfg) if p.action["type"] == "berserk_kill"]  # noqa: E731
    assert ask({"safety_berserk_wake_on": False}) == []
    s["insane_spared"]["berserk"]["wake"] = True
    assert ask({}) == [] and ask({"safety_berserk_wake_on": False}) == [{"type": "berserk_kill", "on": True, "wake": False}]
    from features import f_safety
    assert f_safety.CONFIG["safety_berserk_wake_on"] is True


if __name__ == "__main__":
    finish()
