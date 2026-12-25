"""(0.112, 2.9) Who died for want of care, and why: the bridge's book of those lost, and the words made of it.

    python tests/test_112_open_wounded.py

The night of 24 Dec (24 fort-years): 14 of fort B's 16 dead patients bled or choked within hours of an agitated bird's blow; two died of
thirst in hospital beds, a GiveWater job standing beside each for weeks (patient_water, 0.110, answers that).
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

from effects import health_wounded as EW  # noqa: E402
from features import f_health as FH  # noqa: E402
from test_110_health_people import ask, real, world  # noqa: E402

NOW = 10**6
URVAD = {"id": 17577, "name": "Urvad", "at": NOW - 1200, "hours": 3900, "bed": True, "blood": 90, "thirst": 74287, "hunger": 100, "job": "GiveWater"}
BIRD = {"id": 2, "name": "Stinthäd", "at": NOW - 1200, "hours": 6, "blood": 100, "need": "diagnosis"}


@test("lua: one who dies while DF wants care for him is kept with what the last look saw, in a bed or out; one mended is not")
def _():
    env, w, t = world("ai-wounded")
    a, b, c = w.unit(1, 60, t({"care": True})), w.unit(2, 5, t({"care": True, "bleeds": True, "blood": 30})), w.unit(3, 5, t({"care": True}))
    a.counters2, a.health.flags.rq_suture = t({"thirst_timer": 51000, "hunger_timer": 5}), True
    w.job(10, 2, a)
    assert len(env.report().lost) == 0
    w.now += 3000
    env.report()
    a.dead, b.dead, c.health.flags.needs_healthcare = True, True, False
    w.now += 100
    r = env.report()
    lost = {x.id: x for x in r.lost.values()}
    assert set(lost) == {1, 2}, set(lost)
    assert (lost[1].hours, lost[1].bed, lost[1].thirst, lost[1].need, lost[1].job, lost[1].taken) == (60, True, 51000, "suture", "Suture", None)
    assert (lost[2].bed, lost[2].bled, lost[2].blood) == (None, True, 30) and r.died == 1
    assert len(env.report().lost) == 2, "each once"


@test("the words: thirst in a bed and a day's wait are want of care; dead within hours of the blow is not; a month later it is not said again")
def _():
    s = real(wounded={"waiting": 0, "lost": [URVAD, BIRD]})
    _a, notes = ask(FH.wounded_rule, s, now=NOW)
    said = [n for n in notes if "want of care" in n]
    assert len(said) == 1 and "thirst in a hospital bed" in said[0] and "Stinth" not in said[0], notes
    assert FH.lost_why(dict(BIRD, hours=30, job="DiagnosePatient")) == "never in a bed, still waiting for diagnosis, the job stood and nobody took it"
    assert EW._late(s) == 1 and EW._late(real(wounded={"waiting": 0})) == 0 and EW._late({}) is None
    assert not [n for n in ask(FH.wounded_rule, s, now=NOW + 40 * 1200)[1] if "want of care" in n]


if __name__ == "__main__":
    finish()
