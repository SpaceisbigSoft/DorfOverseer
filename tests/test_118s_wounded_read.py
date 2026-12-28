"""(0.118s, 2.9) The wounded and the hospital read whole by two outside readers: what of it held.

    python tests/test_118s_wounded_read.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

need_lua()
import test_i5_bedrest as TI  # noqa: E402
from features import f_health as FH  # noqa: E402
from test_110_health_people import ask, real, world  # noqa: E402

NOW = 104_334_000
LOST = {"id": 1, "name": "Asmel", "at": NOW, "hours": 0, "cause": "BLEED", "need": "diagnosis"}


def _table(env, d):
    t = env.xyz2pos(None, None, None)
    for k, v in d.items():
        t[k] = _table(env, v) if isinstance(v, dict) else v
    return t


# --- the beds ---------------------------------------------------------------------------------

def _held(env, units, *stuck):
    """These keep their job: DFHack's removeWorker takes none off that has no building, and it is one never cancelled."""
    old = env.dfhack.job.removeWorker
    for i in stuck:
        units[i].job.current_job.stuck = True

    def remove(j, cd):
        if j.stuck:
            return False
        return old(j, cd)
    env.dfhack.job.removeWorker = remove


@test("(lua) one whose job can't be dropped doesn't hold the one place: the next who waits goes to bed, and no more than asked")
def _():
    rows = [{"id": 1, "x": 50, "busy": True, "rq": ["rq_surgery"], "load": 200}, {"id": 2, "x": 50, "busy": True, "rq": ["rq_suture"], "load": 9},
            {"id": 3, "x": 50, "rq": ["rq_suture"]}, TI.DOC]
    env, units, made, *_ = TI.health(rows)
    _held(env, units, 1)
    r = env.bed_rest(1, False, None, 3, 2, False)
    assert r.ok and TI.sent_ids(r) == [2] and len(made) == 1, dict(r)
    assert units[1].job.current_job.job_type == 1, "he keeps his"


@test("(lua) nobody else waits: the answer says why, not that no bed can be walked to; the last diagnoser and the one trial still hold")
def _():
    row = {"id": 1, "x": 50, "busy": True, "rq": ["rq_surgery"]}
    env, units, made, *_ = TI.health([row, TI.DOC])
    _held(env, units, 1)
    r = env.bed_rest(1, False, None, 3, 2, False)
    assert not r.ok and "not dropped" in r.error and len(made) == 0, dict(r)
    env, units, made, *_ = TI.health([row, {"id": 2, "x": 50, "rq": ["rq_suture"], "diagnose": True}])
    _held(env, units, 1)
    assert not env.bed_rest(1, False, None, 3, 2, False).ok and len(made) == 0, "the last who can diagnose stays up"
    old = {"infected": True, "chronic": True, "x": 50}
    env, units, made, *_ = TI.health([dict(old, id=1, load=105, busy=True), dict(old, id=2, load=91), dict(old, id=3, load=90), TI.DOC])
    _held(env, units, 1)
    assert TI.sent_ids(env.bed_rest(3, False, None, 3, 2, True)) == [2] and len(made) == 1


@test("(lua) a doctor whose labour DF took off a moment ago still counts as one who diagnoses; a soldier doesn't, nor anybody twice")
def _():
    def n(doc):
        env, *_ = TI.health([doc, {"id": 5, "x": 50}], posts=[{"id": 1, "unit_id": 9, "type": 3}])
        return env.survey().diagnosers
    assert n({"id": 9, "x": 50}) == 1 and n({"id": 9, "x": 50, "diagnose": True}) == 1 and n({"id": 9, "x": 50, "squad": 2}) == 0


@test("(lua) a traction patient got up lately and back in an ordinary bed isn't told as one to get up: the bridge refuses him for four weeks")
def _():
    env, units, *_ = TI.health([{"id": 1, "x": 1, "y": 1, "rest": True, "rq": ["rq_traction"]}])
    env.dfhack.buildings.findAtTile = lambda p: SimpleNamespace(getType=lambda *_: 1)
    assert env.survey().traction.in_bed == 1
    env.site_data["ai-overseer/traction-up"] = _table(env, {"up": {"1": 900}})
    t = env.survey().traction
    assert (t.waiting, t.in_bed, t.got_up) == (1, 0, 1), dict(t)


# --- the wounded -------------------------------------------------------------------------------

@test("(lua) the job to carry him is told and counted beside another taken for him")
def _():
    env, w, t = world("ai-wounded")
    a = w.unit(1, 5, t({"care": True}))
    w.job(12, 2, a, "Urist"), w.job(10, 1, a), w.job(13, 2, a, "Urist")
    r = env.report().list[1]
    assert (r.job, r.taken, r.carries) == ("RecoverWounded", None, 1), dict(r)
    w.job(14, 1, a, "Zon")
    r = env.report().list[1]
    assert (r.job, r.taken, r.carries, r.carrier) == ("RecoverWounded", True, 2, True), dict(r)


@test("(lua) the hours until a treatment was asked and until he lay, kept to his death")
def _():
    env, w, t = world("ai-wounded")
    a = w.unit(1, 5, t({"bleeds": True, "blood": 90}))
    a.flags1 = t({"on_ground": False})
    r = env.report().list[1]
    assert r.asked is None and r.fell is None
    w.now += 500
    a.flags1.on_ground = True
    assert env.report().list[1].fell == 10
    w.now += 450
    a.health.flags.rq_diagnosis = True
    r = env.report().list[1]
    assert (r.asked, r.fell) == (19, 10), dict(r)
    w.now += 50
    env.report()
    a.dead = True
    lost = env.report().lost[1]
    assert (lost.asked, lost.fell, lost.hours) == (19, 10, 20), dict(lost)
    assert "asked only 19 hours after" in FH.fate_words(dict(LOST, lived=19, asked=19)) and "asked only" not in FH.fate_words(dict(LOST, lived=19, asked=0))


@test("the last look days before his death: he waited till he died; one struck down or drowned weeks later didn't die for want of care")
def _():
    late = dict(LOST, lived=80)
    assert FH.fate(late) == "care" and FH.fate(dict(LOST, lived=9)) == "wound"
    s = real(wounded={"waiting": 0, "lost": [late, dict(LOST, cause="STRUCK_DOWN", hours=300, lived=301), dict(LOST, cause="DROWN", hours=300, lived=300)]})
    notes = ask(FH.wounded_rule, s, now=NOW + 1200)[1]
    care = [n for n in notes if "want of care: " in n]
    assert len(care) == 1 and care[0].count("Asmel") == 1 and "80 hours" in care[0], care
    line = [n for n in notes if "wounded lost" in n]
    assert "1 killed in the fight" in line[0] and "1 for want of care" in line[0] and "1 of something else" in line[0], line
    assert FH.fate({"hours": 90, "need": "suture"}) == "care", "an older bridge, as before"


@test("a drink wounded_first put before other work counts as asked for: still thirstier after two, it is said")
def _():
    m = SimpleNamespace(ext={"health": {"thirst": {"7": {"at": 1, "from": 26876, "top": 36706, "n": 0, "name": "Udil"}}}})
    for _i in range(2):
        FH.record({"type": "wounded_first"}, {"ok": True, "units": [{"id": 7, "what": "carry"}, {"id": 7, "what": "water"}, {"id": 8, "what": "water"}]}, m, NOW)
    FH.record({"type": "wounded_first"}, {"ok": True, "units": [{"id": 7, "what": "carry"}]}, m, NOW)
    said = ask(FH.patient_note, real(), memory=m)[1]
    assert len(said) == 1 and "asked for 2 times" in said[0], said


if __name__ == "__main__":
    finish()
