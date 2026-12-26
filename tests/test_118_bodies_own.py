"""(0.118, 2.4 and 2.9) The fort's own dead indoors and their burial jobs; the wounded who fell but do not bleed, judged.

    python tests/test_118_bodies_own.py

Fort B, night of 24 Dec, 1 Granite 256 (states/256-spring.json): Sigun and Urvad, dead of thirst in their hospital beds 44 and
27 days before, still lay there; 10 unburied, 7 with a job, 3 tombs free, 114 tiles of miasma, and `bodies` counted none of it.
Eleven `wounded_first` of the seventh and eighth game were for dwarves who didn't bleed: every one judged "unknown".
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

from effects import health_bodies as EB, health_wounded as EW  # noqa: E402
from features import f_health as FH  # noqa: E402
import test_110_health_bodies as TB  # noqa: E402
import test_110_health_people as TP  # noqa: E402


def world():
    env, w, _s, add, clear, lua = TB.world()
    env.df.job_type[3] = "PlaceItemInTomb"
    own = lua.execute("local src, env = ... local e = setmetatable({}, {__index = env}) assert(load(src, 'own', 't', e))() return e",
                      (ROOT / "lua" / "ai-bodies-own.lua").read_text(encoding="utf-8"), env)
    old = env.reqscript
    env.reqscript = lua.eval("function(old, own) return function(n) if n == 'ai-bodies-own' then return own end "
                             "if n == 'ai-welfare' then return {tomb_owners = function() return {[77] = true} end} end return old(n) end end")(old, own)

    def bury(i, item, worker=None):
        j = w.job(i, item, worker)
        j.job_type = 3
        return j
    return env, w, add, clear, bury


def TB_table(env, d):
    t = env.report()                    # (any table of this Lua: emptied)
    for k in list(t.keys()):
        t[k] = None
    for k, v in d.items():
        t[k] = v
    return t


@test("lua: our own dead indoors: counted by days, the untaken burials put first, the longest dead first; a coffin's, a bone, one outside: not")
def _():
    env, w, add, clear, bury = world()
    urvad = add(2, "CORPSE", 6, own=True)
    bury(12, urvad)
    env.report()
    w.now += 1200
    sigun, taken, out = add(1, "CORPSE", 5, own=True), add(3, "CORPSE", 7, own=True), add(4, "CORPSE", 150, own=True)
    add(5, "CORPSE", 5, own=True, in_building=True, on_ground=False), add(6, "CORPSEPIECE", 5, own=True, part="hair_wool")
    out.unit_id = 77
    bury(11, sigun), bury(13, taken, "Urist")
    env.report()
    w.now += 3 * 1200
    o = env.report().own
    assert (o.n, o.indoors, o.indoors3, o.oldest_days, o.on_job, o.taken, o.first, o.tomb_no_job) == (4, 3, 3, 4, 3, 1, 2, 1), dict(o)
    r = clear(own=True)
    assert r.ok and list(w.first.values()) == [12, 11] and r.own == 2, list(w.first.values())
    assert not any(x.flags.dump or x.flags.removed for x in (urvad, sigun, taken, out))
    clear(own=True, haul=False)
    assert list(w.first.values()) == [], "nobody is sent in an alert"
    env.report()
    clear()
    assert list(w.first.values()) == [], "not asked for: as before"


@test("lua: beside a danger or out of reach nobody is sent; one asked for already isn't asked again")
def _():
    env, w, add, clear, bury = world()
    a, b, c = add(1, "CORPSE", 5, own=True), add(2, "CORPSE", 7, own=True), add(3, "CORPSE", 8, own=True)
    bury(11, a), bury(12, b), bury(13, c)
    w.danger = 5
    w.held = TB_table(env, {"13": True})
    assert env.report().own.first == 1
    clear(own=True)
    assert list(w.first.values()) == [12, 13]


@test("lua: a body indoors nobody marks (kept for the butcher) is counted after 3 days, by its reason")
def _():
    env, w, add, _clear, _bury = world()
    add(1, "CORPSE", 5, fresh=True)
    assert env.report().left3 is None
    w.now += 3 * 1200
    r = env.report()
    assert r.left3.for_butcher == 1 and r.indoors3 == 0


B256 = {"n": 10, "indoors": 3, "indoors3": 2, "oldest_days": 44, "on_job": 7, "taken": 0, "first": 2, "tomb_no_job": 2, "list": []}


@test("brain: B's own dead in the hospital lead to bodies_clear with own; in an alert, switched off or from an older bridge: as before")
def _():
    quiet = dict(TB.BODIES, mark=0, unmark=0, first=0, rot=0)
    acts, notes = TB.rules(TB.real(bodies=dict(quiet, own=B256)))
    assert [a["type"] for a in acts] == ["bodies_clear"] and acts[0]["own"] is True, acts
    assert any("2 of the fort's own dead" in n and "44 days" in n for n in notes), notes
    assert TB.rules(TB.real(bodies=dict(quiet, own=B256), civ_alert=True))[0] == []
    assert TB.rules(TB.real(bodies=dict(quiet, own=B256)), health_bodies_own_on=False)[0] == []
    assert "own" not in TB.rules(TB.real(bodies=TB.BODIES))[0][0]
    # another reason to ask: our own keep their place in the class's list
    assert TB.rules(TB.real(bodies=dict(quiet, rot=1, own=dict(B256, first=0))))[0][0]["own"] is True


@test("the measures: our own dead and what is left unmarked are counted; unknown from an older bridge")
def _():
    read = {m["name"]: m["read"] for m in EB.MEASURES}
    own, left = read["the fort's own dead indoors over 3 days"], read["bodies left unmarked indoors over 3 days"]
    new = {"bodies": {"own": B256, "left3": {"in_pile": 2, "unreachable": 1}}}
    assert (own(new), left(new)) == (2, 3) and (own({"bodies": {}}), left({"bodies": {}})) == (None, None)
    assert left({"bodies": {"own": B256}}) == 0


@test("lua wounded: the answer names whom the jobs are for; the jobs to carry him are counted, each new one once")
def _():
    env, w, t = TP.world("ai-wounded")
    u = w.unit(1, 5, t({"care": True}))
    j = w.job(10, 1, u)
    r = env.first(t({}))
    assert [(x.id, x.what) for x in r.units.values()] == [(1, "carry")]
    env.report()
    assert env.report().list[1].carries == 1
    for n in (11, 12):
        j.id, j.worker = n, "Urist" if n == 11 else None
        w.now += 100
        row = env.report().list[1]
    assert (row.carries, row.carrier, row.job, row.taken) == (3, True, "RecoverWounded", None), dict(row)


@test("the words: three jobs to carry him and no bed: let go again, or never taken")
def _():
    assert FH.carry_words({"carries": 2}) == "" and "none seen taken" in FH.carry_words({"carries": 7})
    s = TP.real(wounded={"waiting": 1, "list": [{"name": "Stâkud", "hours": 192, "carries": 7, "carrier": True}]})
    assert "7 jobs to carry him so far, each let go again" in TP.ask(FH.wounded_rule, s)[1][0]


@test("wounded_first judged: the fallen by the hospital's bed, the parched by his thirst; the AI's own reset is no drink")
def _():
    def rep(ids=(), beds=(), died=0, thirst=(), dead=0, **more):
        return {"wounded": {"waiting": len(ids), "died": died, "list": [{"id": i} for i in ids], "waits": [{"id": i, "at": a} for i, a in beds]},
                "thirst": {"list": [{"id": i, "timer": n} for i, n in thirst]}, "dead": {"deaths": {"n": dead, "since_year": 256}}, **more}
    carry, water = {"units": [{"id": 1, "what": "carry"}]}, {"units": [{"id": 2, "what": "water", "thirst": 42000}]}
    f = EW._fetched
    assert f(rep([1]), rep([], [(1, 90)]), {}, carry) is True
    assert f(rep([1]), rep([1]), {}, carry) is False and f(rep([1]), rep([]), {}, carry) is None
    assert f(rep([1]), rep([], died=1), {}, carry) is False
    assert f(rep(), rep(thirst=[(2, 43200)]), {}, water) is False and f(rep(), rep(thirst=[(2, 900)]), {}, water) is True
    assert f(rep(), rep(), {}, water) is True and f(rep(), rep(dead=1), {}, water) is None
    assert f(rep(), rep(_since={"reset": {2}}), {}, water) is False


if __name__ == "__main__":
    finish()
