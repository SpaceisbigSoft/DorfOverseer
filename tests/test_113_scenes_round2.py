"""(0.113, second reading) Verdicts that were good on nothing: a hatch whose lock failed or that had its time unlocked, a grate
the beast was only set beside, a refuge nobody lived in, repairs and bridges that came late between two looks, a fort's year
nobody saw; and the gates a scene holds shut let go as a danger comes.

    python tests/test_113_scenes_round2.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
import effects  # noqa: E402
import scenario_defs as SD  # noqa: E402
import scenario_found as FO  # noqa: E402
import scenario_scenes as SC  # noqa: E402
import test_113_armies_together as AT  # noqa: E402
import test_113_hatch_lids as HL  # noqa: E402
import test_113_hole_scenes as HO  # noqa: E402
from test_110_gauntlet_lua import borrow  # noqa: E402

DAY = 1200
PACKS = effects.load()


def check(file, action):
    return next(e["check"] for q in PACKS if q["file"] == file for e in q["effects"] if e["action"] == action)


@test("(lua) hatch: an unlock that did not take is no control: tried again, and broken still locked is a fail")
def _():
    need_lua()
    w, r = HL.scene()
    p = r.cover_at
    w.game.lock = lambda _id, _c, on=None: True
    w.where(p.x, p.y, 19)
    w.look(2000)
    assert w.look(2900).control_at is None and w.look(5).control_at is None
    w.there = False
    w.look(5)
    assert HL.judged(w, day=4.2)[0] == "fail"


@test("(lua) hatch: the time below it counts while it is locked only; found open for long: void, not a pass")
def _():
    need_lua()
    w, r = HL.scene()
    p = r.cover_at
    w.where(p.x + 2, p.y + 2, 14)
    w.look(4600)
    w.where(p.x, p.y, 19)
    w.look(100)
    w.look(100)
    assert w.run.scene.control_at
    for _i in range(110):
        s = w.look(5)
    w.where(p.x, p.y, 20)
    w.look(5)
    assert s.under == 200 and HL.judged(w, day=5)[0] == "void", s.under
    w, r = HL.scene()
    w.where(p.x, p.y, 19)
    w.look(2000)
    w.locked = False
    w.look(1000)
    w.look(1900)
    w.where(p.x, p.y, 20)
    w.look(5)
    got = HL.judged(w, day=5)
    assert w.run.scene.loose == 1000 and got[0] == "void" and "not locked for 1000" in got[1][0], got


@test("(lua) grate: held while the beast was only set beside it by the scene: void; once DF names it as its target: a pass")
def _():
    need_lua()
    w, r = HL.scene("grate")
    p = r.cover_at
    w.where(p.x, p.y, 19)
    w.look(5000)
    w.look(3400)
    assert HL.judged(w, "hatch_grate", True, 7)[0] == "void"      # (0.118: standing under it is no wish to come up)
    w.run.scene.put = 1
    assert HL.judged(w, "hatch_grate", True, 7)[0] == "void"
    w.run.scene.aimed_at = 3000
    assert HL.judged(w, "hatch_grate", True, 7)[0] == "pass"


def bridge(**kw):
    tr = SD.Track(SD.SCENARIOS["refuge"], {"units": [900], "year": 1, "tick": 0}, {"year": 1, "tick": 0, "citizens": []})
    tr.start, tr.now = 0, 9 * DAY
    s = {"kind": "refuge", "sent_at": 100, "inside_at": DAY, "up_at": DAY + 100, "gone_at": 6 * DAY, "down_at": 6 * DAY + 200, "hid": 30, "hiders": 30,
         "cut": 0, "cut_long": 0, "asked": 30, "drank": 28, "ate": 28, "fed": 27, "up_ticks": 5600, **kw}
    tr.last = {"scene": {"scene": s}}
    return SC.KINDS["bridge"](tr, tr.rule, False)


@test("refuge: eight drank and eight others ate is not lived in; nobody inside: void; its bridge up late, seen when it was up: a fail")
def _():
    assert bridge()[0] == "pass", bridge()
    assert bridge(fed=18)[0] == "fail"
    assert bridge(hid=0, hiders=0, asked=0)[0] == "void" and bridge(asked=0, drank=0, ate=0, fed=0)[0] == "void"
    got = bridge(up_at=3 * DAY)
    assert got[0] == "fail" and "2.0 days after" in got[1][0], got


@test("(lua) refuge: who drank and who ate, and how many did both")
def _():
    need_lua()
    s, _r, _beast = borrow("test_113_refscene_refuge")["staged"]()
    s.X.works[1].inside = 7
    s.W.run(100)
    s.X.works[1].up = True
    men = [m for m in s.g.men if m.pos.x <= 14]
    for m in men[:4]:
        m.counters2.thirst_timer = 0
    s.W.run(100)
    for m in men[1:]:
        m.counters2.hunger_timer = 0
    s.W.run(100)
    t = s.told()["scene"]
    assert (t["asked"], t["drank"], t["ate"], t["fed"]) == (5, 4, 4, 3), t


@test("breach: closed after its days, though seen only then: a fail; in time: a pass; never named and long open: a fail")
def _():
    rule = SD.SCENARIOS["breach"]["rule"]

    def one(**kw):
        tr = SD.Track(SD.SCENARIOS["breach"], {"units": [900], "year": 1, "tick": 0}, {"year": 1, "tick": 0, "citizens": []})
        tr.start, tr.now = 0, 9 * DAY
        return SC._hole(tr, rule, False, {"opened_at": DAY, "found_at": DAY + 300, "over_at": 3 * DAY, "closed_at": 4 * DAY, **kw})[0]
    assert one() == "pass" and one(closed_at=5 * DAY + 50) == "fail"
    assert one(closed_at=2 * DAY) == "pass" and one(closed_at=4 * DAY, over_at=None) == "pass"
    assert one(found_at=None, closed_at=DAY + 600) == "pass" and one(found_at=None) == "fail"


@test("beast_cavern beside another: one that could walk in is judged by the ordinary rule")
def _():
    from test_106_scenario import track
    rule = {**SD.SCENARIOS["beast_cavern"]["rule"], "about_days": 6}
    for reach, want in ((False, "pass"), (True, "fail")):
        tr, b = track("beast_cavern")
        tr.staged_reply["beside"] = ["Alu"]
        tr.last = {**b, "beyond": [], "staged": [{"id": tr.staged[0], "reach": False, "found": True, "dead": False}]}
        tr.now, tr.about, tr.shut_out, tr.beyond_ever = tr.start + 12 * DAY, 11 * DAY, (4 if reach else 7) * DAY, False
        for k in ("in_reach", "alarm"):
            tr.steps.pop(k, None)
        if reach:
            tr.steps["in_reach"] = tr.start
        got = SD._threat(tr, rule, True)
        assert got[0] == want, got


@test("vampire: a wall shut at the last look only is no pass; three days behind it is")
def _():
    from test_106_scenario import track
    for days, want in ((0.2, "fail"), (3.5, "pass")):
        tr, b = track("vampire")
        tr.last = {**b, "staged": [{"id": i, "reach": False, "found": True, "dead": False, "citizen": True, "walled": True} for i in tr.staged]}
        tr.now, tr.walled = tr.start + 20 * DAY, days * DAY
        got = SD.KINDS["vampire"](tr, tr.rule, True)
        assert got[0] == want, got


def year(*days, **late):
    def row(d):
        f = {k: d >= late.get(k, 5) for k in ("stairs", "shops", "beds", "depot", "goods")}
        return {"tick": int(d * DAY), "pop": 12, "f": {**f, "bed_n": 9, "goods_n": 9, "drink": 8.0, "food": 5.0, "away": [], "well": 0, "soldiers": 0, "levels": []}}
    return [row(d) for d in days]


@test("found: a year nobody saw is no pass and no 'never'; what was seen to be wrong still fails; 14.4 days are more than 14")
def _():
    whole = [0, *range(5, 341, 5)]
    assert FO.verdict(year(*whole), True)[0] == "pass"
    assert FO.verdict(year(0, 7), True)[0] == "void"
    assert FO.verdict(year(*whole[:20], *whole[40:]), True)[0] == "void"
    assert FO.verdict(year(*whole[:20], depot=200), True)[0] == "void"
    assert FO.verdict(year(*whole, depot=999), True)[0] == "fail"
    dry = year(*whole[:20])
    dry[15]["f"]["drink"] = 0.4
    assert FO.verdict(dry, True)[0] == "fail"
    got = FO.verdict(year(0, 13, 14.4, *whole[4:], stairs=14.4), True)
    assert got[0] == "fail" and "after 14.4 days" in got[1][0], got


@test("found: 23 drinks for 24 dwarves are not one each")
def _():
    r = {"buildings": {}, "stocks": {**dict.fromkeys(FO.EATEN, 0), "drink": 23, "meat": 24}, "dwarves": {"total": 24}}
    got = FO.read(r)
    assert got["drink"] == 0.9 and got["food"] == 1.0, got


@test("(lua) the gates a scene holds shut: a danger comes, and they are neither pulled again nor opened")
def _():
    need_lua()
    ask, w, _env, _back = HO.lua_world()
    w.on_bridge = True
    ask("strand", args={"count": 2})
    HO.ticks(w, 80)
    n = len(w.calls)
    w.danger[700] = True
    w.active[len(w.active) + 1] = w.unit(700, 55)
    HO.ticks(w, 4000)
    assert len(w.calls) == n and "open 1" not in list(w.calls.values()), list(w.calls.values())


@test("effects: a squad on a hunt is at no post; a seal none of whose doors is told is no success")
def _():
    c = check("report_base.py", "shelter_squads")
    a = {"squads": [1, 2], "station": {"x": 1, "y": 2, "z": 3}}
    post, hunt = {"id": 1, "members": 5, "stationed": {"x": 1}, "sheltering": True}, {"id": 2, "members": 5, "orders": 1, "ai_orders": 1}
    sq = lambda *q: {"military": {"squads": list(q)}}  # noqa: E731
    assert c({}, sq(post, hunt), a, {}) is False and c({}, sq(post), a, {}) is None
    assert c({}, sq(post, {**post, "id": 2}), a, {}) is True
    c = check("beasts_seal_proof.py", "seal_keep")
    r = {"doors": [{"door": 4, "state": "lock"}, {"door": 7, "state": "lock"}]}
    now = lambda *d: {"seal_walls": {"sealed": True, "rows": [{"door": i, "state": "walled"} for i in d]}}  # noqa: E731
    assert c({}, now(), {}, r) is None and c({}, now(9), {}, r) is None and c({}, now(4, 7), {}, r) is True


@test("effects: one squad gone out is not the two that were sent; another party's last fight is no word; (lua) the record names who was sent")
def _():
    c = check("armies_113.py", "muster_march")
    a, r = {"squads": [1, 2]}, {"squads": 2}
    m = lambda **k: {"muster": {"march": k}}  # noqa: E731
    out = lambda *ids: {"squads": list(ids), "stage": "out", "near": 6}  # noqa: E731
    assert c(m(), m(parties=[out(1, 2)]), a, r) is True and c(m(), m(parties=[out(1)]), a, r) is False
    assert c(m(), m(parties=[out(1)]), a, {"squads": 1}) is True
    assert c(m(), m(last={"tick": 9, "near": 6, "sent": [3]}), a, r) is None and c(m(), m(last={"tick": 9, "near": 6, "sent": [1, 2]}), a, r) is True
    need_lua()
    L, A, g = AT.world(AT.MEN + AT.GOBLINS + "send(1) send(2)")
    A.set(L.table(1, 2), L.table(x=6, y=4, z=5))
    L.execute("SQ[1].orders:erase(0) SQ[2].orders:erase(0)")
    g.play(30, None, False)
    assert list(A.report().last.sent.values()) == [1, 2]


if __name__ == "__main__":
    finish()
