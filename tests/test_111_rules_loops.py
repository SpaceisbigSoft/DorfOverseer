"""(0.111 rules) The same ask with nothing come of it rests, twice as long each time, and wakes when its facts change.

    python tests/test_111_rules_loops.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as N

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

import planner_loop_rests as R  # noqa: E402
from planner_core import Memory, Proposal  # noqa: E402


def play(action, state, days=180, step=2, rule="r", cfg=None, memory=None, answer=None, start=100):
    """The days on which the action went, asked every `step` days; state(day) -> the report."""
    m, went, notes = memory or Memory(), [], []
    if not hasattr(m, "ext") or m.ext is None:
        m.ext = {}
    for d in range(start, start + days, step):
        s, ps = state(d), [Proposal(rule, dict(action), "", 4)]
        R.hold_rule(s, N(memory=m, cfg=cfg or {}, now=d * R.DAY), ps, notes)
        for p in ps:
            went.append(d - start)
            R.record(p.action, answer or {"ok": True}, m, d * R.DAY + 10)
    return went, notes, m


def wood(trees=128, logs=163):
    return {"wood": {"trees_removed": trees}, "stocks": {"wood": logs}}


@test("fell_near, 45 times in half a year and no tree down: three asks, then a week, two, four; a tree down frees it at once")
def _():
    went, notes, m = play({"type": "fell_near", "count": 1}, lambda d: wood())
    assert went[:3] == [0, 2, 4] and [b - a for a, b in zip(went[2:], went[3:])][:3] == [8, 14, 28] and len(went) <= 10, went
    assert "asked 3 times and nothing came of it" in notes[0] and notes[0].startswith("r: ")
    went, _, _ = play({"type": "fell_near", "count": 1}, lambda d: wood(128 + (d >= 113)))
    assert 14 in went, went                                             # asked again the first time after the tree fell
    went, notes, _ = play({"type": "fell_near", "count": 1}, lambda d: wood(100 + d))
    assert len(went) == 90 and not notes                                # it works: never held


@test("review: a report without the section, or with a failed one, ends no rest and counts for nothing")
def _():
    def gaps(d):
        return {} if d % 6 == 4 else {**wood(), "_errors": {"wood": "x"}} if d % 6 == 0 else wood()
    went, _, _ = play({"type": "fell_near", "count": 1}, gaps, start=101)
    assert len(went) <= 14, went
    ps = [Proposal("r", {"type": "fell_near"}, "", 4)]
    R.hold_rule(wood(), N(memory=Memory(), cfg={}, now=None), ps, [])
    assert len(ps) == 1


@test("the switch off, a crisis, an ask that somebody waits for, a refusal: as before")
def _():
    a = {"type": "fell_near", "count": 1}
    assert len(play(a, lambda d: wood(), cfg={"idle_loops_on": False})[0]) == 90
    m = Memory()
    m.crisis = {"why": "food"}
    assert len(play(a, lambda d: wood(), memory=m)[0]) == 90
    assert len(play({"type": "mood_fell", "limit": 2, "unit_id": 7}, lambda d: wood())[0]) == 90
    assert len(play({"type": "slaughter_one", "mood": True}, lambda d: wood())[0]) == 90
    assert len(play(a, lambda d: wood(), answer={"ok": False, "error": "no"})[0]) == 90


@test("the brews named after another plant (13 times in 32 days, one drink at 99% all along): rests; another drink in store wakes it")
def _():
    def store(tail):
        return {"supplies": {"drink_by_kind": {"PLUMP": 977, "TAIL": tail}}}
    went, notes, _ = play({"type": "farms_brew_kinds"}, lambda d: store(4), days=32)
    assert len(went) <= 5 and notes, went
    went, _, _ = play({"type": "farms_brew_kinds"}, lambda d: store(4 if d < 110 else 40), days=32)
    assert 10 in went, went


@test("the finishing crew, bound for a week, is asked again on the fifth day; short of a man at once; sent home at any time")
def _():
    def crew(n):
        return {"show_halls": {"crew": [{}] * n}}
    a = {"type": "hall_crew", "want": 2, "days": 7}
    went, notes, _ = play(a, lambda d: crew(2), days=30, step=1)
    assert went == [0, 5, 10, 15, 20, 25] and not notes, went
    went, _, m = play(a, lambda d: crew(2 if d < 107 else 1), days=9, step=1)
    assert went == [0, 5, 7], went
    assert len(play({"type": "hall_crew", "want": 0}, lambda d: crew(2), days=9, step=1)[0]) == 9


@test("bolts handed out and none held: a rest of a week at most, and none in danger")
def _():
    s = {"military": {"gear": {"bolts_free": 226}, "squads": [{"ammo": {"units": 56}}]}}
    quiet = Memory()
    quiet.quiet_cycles = 99
    went, _, _ = play({"type": "assign_bolts", "limit": 9}, lambda d: s, days=60, memory=quiet)
    assert len(went) <= 12 and max(b - a for a, b in zip(went, went[1:])) <= 8, went
    assert len(play({"type": "assign_bolts", "limit": 9}, lambda d: s, days=60)[0]) == 30       # (a new memory: not known to be quiet)


@test("the dump beside the zone and the strangers' bodies rest apart")
def _():
    near, dead = {"type": "mark_dump", "near": True}, {"type": "mark_dump", "bodies": True, "reasons": ["free", "other_dead"]}
    assert R.key_of(near) != R.key_of(dead)
    went, _, _ = play(near, lambda d: {"disposal": {"marked_dump": 40, "dump_zones": [{"near_unmarked": 20}]}}, days=100)
    assert len(went) <= 8, went


@test("an older save: asks from the future are no asks; the memory stays small and plain")
def _():
    import json
    _, _, m = play({"type": "fell_near"}, lambda d: wood(), start=500)
    went, _, m = play({"type": "fell_near"}, lambda d: wood(), start=100, days=8, memory=m)
    assert went == [0, 2, 4], went
    assert len(json.dumps(m.ext["idle"])) < 2000


@test("through the planner: the feature carries the filter and the record")
def _():
    from features import f_idle
    assert f_idle._loops in [f for _, f in f_idle.FEATURE["rules"]] and f_idle.FEATURE["record"] and f_idle.CONFIG["idle_loops_on"] is True


@test("one version's count is not another fault's: the leash, 27 times \"command failed\" in 0.109, waits a day for the gate scan, not 84")
def _():
    import planner_core as C
    p = Proposal("arrivals_leash", {"type": "arrivals_leash", "on": True}, "", 3)
    m, no = Memory(), {"ok": False, "error": "the burrow command failed: burrow.lua:146 (burrow not found)"}
    for i in range(27):
        C.note_refusal(m, p, no, i * 300 * R.DAY // 10, "0.109.0")
    now = 900 * R.DAY
    C.note_refusal(m, p, {"ok": False, "error": "no surface way in known yet (the gate scan)"}, now, "0.110.0")
    assert C._refused_wait(m, p, now + 10, "0.110.0") == 1, m.refusals
    C.note_refusal(m, p, no, now, "0.111.0")
    C.note_refusal(m, p, no, now, "0.112.0")                          # the same fault in a new version: counted on
    assert C._refused_wait(m, p, now + 10, "0.112.0") == 2, m.refusals


@test("just loaded, the bridge has mapped no gates: the leash is not asked for, said; mapped, it is")
def _():
    import test_106_arrivals as A
    import planner_near_gates as NG
    asked = []
    for scanned in (False, True):
        s = {"entrances": {"scanned": scanned, "entrances": []}, "arrivals": {"leash": {}}, "date": {"year": 257, "tick": 5}}
        ps, notes = [], []
        sw = N(expect=lambda *a: None, state=False)
        NG._leash_step(s, Memory(), A.CFG, {}, sw, "99 citizens", ps, notes)
        asked.append([p.rule for p in ps])
    assert asked == [[], ["arrivals_leash"]], asked


@test("a daily renewal is no loop in the reports: the seal's plan, a few things a call carried home")
def _():
    import morning_report
    import run_summary
    assert "seal_keep" in morning_report.ROUTINE and {"seal_keep", "carry_first"} <= run_summary.EXPECTED


if __name__ == "__main__":
    finish()
