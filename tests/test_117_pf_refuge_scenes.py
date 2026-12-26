"""(0.117, preflight) The refuge's two scenes before the eighth game: what the seventh game's logs show would have spoilt their verdict again.

    python tests/test_117_pf_refuge_scenes.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
from test_110_gauntlet_lua import borrow  # noqa: E402

import scenario_defs as SD  # noqa: E402
import scenario_fake as SF  # noqa: E402
import scenario_scenes as SC  # noqa: E402

DAY = 1200
LOADS = {"ways": {"fetch": {"n": 12, "came": 1}, "store": {"n": 11, "came": 0}},
         "piles": [{"pile": "AI refuge drink", "have": 33, "asked": 21, "arrived": 1, "given": 19, "came": {"ordered": 20, "own": 13}, "lost": {"dropped": 18}},
                   {"pile": "AI refuge meals", "have": 0, "asked": 12, "given": 4, "lost": {"dropped": 4}}]}


def staged(**row):
    s, _r, beast = borrow("test_113_refscene_refuge")["staged"]()
    w = s.X.works[1]
    for k, v in row.items():
        w[k] = v
    return s, w, beast


def judged(scene, now, final=False):
    tr = SD.Track(SD.SCENARIOS["refuge_stocked"], {"units": [900], "year": 1, "tick": 0}, {"year": 1, "tick": 0, "citizens": []})
    tr.start, tr.now = 0, now
    tr.last = {"scene": {"op": "refuge", "scene": scene}}
    return SC.KINDS["bridge"](tr, tr.rule, final)


@test("game 7: five of eight in after a day and a half, seven after two: the beast waits for them, and the rule waits as long")
def _():
    need_lua()
    s, w, _b = staged(inside=5)
    s.W.run(2000)
    t = s.told()["scene"]
    assert "inside_at" not in t, "the beast came in before the time the walk took in the game"
    w.inside = 7
    s.W.run(100)
    t = s.told()["scene"]
    assert t["inside_at"] and t["hid"] == 7, t
    s, w, _b = staged(inside=5)
    s.W.run(3200)
    assert s.told()["scene"]["hid"] == 5, "not for ever"
    late = {"kind": "refuge", "sent_at": 2 * DAY - 100, "inside": 30, "hiders": 46}
    assert judged(late, int(4.4 * DAY)) is None and judged(late, 6 * DAY)[0] == "void"
    sc = SD.SCENARIOS["refuge_stocked"]
    # sent late, walked long, the bridge at its latest, four days in, a day to come down
    assert sc["days"] >= 2 + 2.5 + 1.6 + 2 + 4 + 1 + 0.25 and sc["days"] == SD.SCENARIOS["refuge"]["days"]


@test("up, let down for one who came late, others still out: the beast comes near again, so the bridge has its reason to go up once more")
def _():
    need_lua()
    s, w, beast = staged(inside=7)
    for m in list(s.g.men):
        m.pos.x = 5
    s.W.run(800)
    t = s.told()["scene"]
    assert t["pressed_at"] and abs(beast.pos.x - 15) <= 12, t
    w.up = True
    s.W.run(100)
    beast.pos.x = 60
    w.up = False
    s.W.run(900)
    t = s.told()["scene"]
    assert t["up_at"] and abs(beast.pos.x - 15) <= 12 and not s.told().get("error"), (beast.pos.x, t)
    assert not t.get("waited"), "what is waited for then is no excuse for the bridge's first time up"


@test("one behind a gate shut for the beast is not cut off by the refuge; one before its hall is")
def _():
    need_lua()
    s, w, _b = staged(inside=7)
    s.g.lua.execute("local W = ...; W.away = 60; local real = W.T.group; W.T.group = function(p) if p.x >= W.away and p.x < 100 then return 77 end return real(p) end", s.W)
    s.g.men[8].pos.x = 65
    s.W.run(900)
    t = s.told()["scene"]
    assert not s.told().get("error") and t["cut"] == 0 and t["cut_long"] == 0, t
    s.W.away = 90
    s.g.men[7].pos.x = 16
    s.g.lua.execute("local W = ...; local real = W.T.group; W.T.group = function(p) if p.x == 16 then return 78 end return real(p) end", s.W)
    s.W.run(100)
    assert s.told()["scene"]["cut"] == 1, s.told()["scene"]


@test("the beast gone and another danger still inside: the bridge up for that one is no fail of the refuge's")
def _():
    need_lua()
    base = {"kind": "refuge", "sent_at": 100, "inside_at": DAY, "up_at": DAY + 100, "gone_at": 5 * DAY, "hid": 30, "hid_of": 30, "hiders": 30, "cut": 0, "cut_long": 0}
    assert judged(base, int(6.5 * DAY))[0] == "fail"
    got = judged({**base, "other_at": int(6.4 * DAY)}, int(6.5 * DAY))
    assert got[0] == "void" and "another danger" in got[1][0], got
    assert judged({**base, "other_at": 6 * DAY, "down_at": int(6.4 * DAY)}, 7 * DAY)[0] == "void"
    s, w, _b = staged(inside=7)
    s.W.run(100)
    w.up = True
    s.g.lua.execute("""local W = ...; W.foes = {}; local real = W.env.reqscript
        W.env.reqscript = function(n) local m = real(n); if n ~= 'ai-defence-works' then return m end
            return setmetatable({GAME = {dangers = function() return W.foes end}}, {__index = m}) end""", s.W)
    s.W.run(4 * DAY + 200)
    t = s.told()["scene"]
    assert t["gone_at"] and "other_at" not in t, t
    s.W.foes = s.g.to([{"inside": True}])
    s.W.run(100)
    assert s.told()["scene"]["other_at"] > t["gone_at"]


@test("(lua) what came of the loads is in the bench's own look at the refuge")
def _():
    need_lua()
    s, w, _b = staged(inside=0)
    assert "loads" not in s.py(s.X.ops.bench())["refuge"]
    s.W.g.K = s.g.to({"ways": LOADS["ways"], "rows": [{"pile": "AI refuge drink", "have": 33, "total": {"asked": 21, "arrived": 1, "given": 19}},
                                                      {"pile": "AI cell 4", "have": 3, "total": {"asked": 2}}]})
    s.g.lua.execute("""local W = ...; local real = W.env.reqscript
        W.env.reqscript = function(n) if n == 'ai-store-watch' then return {report = function() return W.g.K end} end return real(n) end""", s.W)
    s.W.run(200)
    got = s.py(s.X.ops.bench())["refuge"]["loads"]
    assert got["ways"]["fetch"] == {"n": 12, "came": 1} and [p["pile"] for p in got["piles"]] == ["AI refuge drink"] and got["piles"][0]["asked"] == 21, got


@test("the counts stand beside the verdict whichever it is, and beside a refuge given up before anything was staged; the scene's own record too")
def _():
    words = SC.loads_words(LOADS)
    assert "'fetch' 1 of 12 came, 'store' 0 of 11 came" in words and "33 ordered, 1 came, 23 given" in words, words
    assert "drink 20 by them, 13 by DF's own hauling; meals none" in words, words
    assert SC.loads_words(None) == SC.loads_words({"piles": []}) == "" and "'fetch' 0 of 0 came" in SC.loads_words({"ways": [], "piles": [{"pile": "AI refuge drink", "asked": 3}]})
    G = borrow("test_111_bench_scenes")
    for how in ("pass", "fail", "void", "stuck"):
        slot = SF.LongFake("pass" if how == "stuck" else how)
        real = slot.watch

        def look(real=real, how=how):
            f = real()
            f["refuge"] = {**({"state": "stuck", "fail": True, "why": "not filled in 14 days"} if how == "stuck" else f.get("refuge") or {}), "loads": LOADS}
            return f
        slot.watch = look
        _g, r = G["gauntlet"](slot, names=["refuge"], repeat=False, together=True)
        row = r["parts"][0]
        assert row["outcome"] == ("fail" if how == "stuck" else how) and words in row["reasons"] and row["loads"] == LOADS and words in r["table"], (how, row)
        json.dumps(r)
        assert how in ("stuck", "void") or row["scene_facts"]["scene"]["kind"] == "refuge", row


@test("the bridge two tiles behind the mouth, as it is built: the beast is set down within twelve of the bridge, not of the mouth")
def _():
    need_lua()
    s, w, _b = staged(inside=7)
    w.mouth = s.g.to({"x": 17, "y": 5, "z": 10})
    s.W.g.world.raws.creatures = s.g.lua.eval("{all = {{creature_id = 'MINOTAUR'}}}")
    s.W.T.danger_about = s.g.lua.eval("function() end")
    s.g.lua.execute("local W = ...; local real = W.T.group; W.T.group = function(p) if p.x < 18 or p.x < 100 and p.y ~= 5 then return 77 end return real(p) end", s.W)
    r = s.ask("refuge")
    assert r["ok"], r
    for m in list(s.g.men):
        m.pos.x = 5
    beast = s.W.units[s.W.next]
    w.up = False
    s.W.run(900)
    t = s.told()["scene"]
    assert t.get("pressed_at") and max(abs(beast.pos.x - 15), abs(beast.pos.y - 5)) <= 12, (beast.pos.x, beast.pos.y, t)


@test("one who hides stands before the bridge, nearer than the beast: it waits for him rightly, and that is no reason it had")
def _():
    need_lua()
    s, w, beast = staged(inside=7)
    for m in list(s.g.men):
        m.pos.x = 5
    s.W.run(800)
    man = s.g.men[8]
    before = s.told()["scene"]
    assert before["near_ticks"] > 0
    beast.pos.x, beast.pos.y = 27, 5
    man.pos.x, man.pos.y = 15, 5
    s.W.run(300)
    t = s.told()["scene"]
    assert t["near_ticks"] <= before["near_ticks"] + 25 and t["waited"] >= 250, (before, t)


@test("the army outside is no measure of who is cut off")
def _():
    need_lua()
    s, w, _b = staged(inside=2)
    s.g.lua.execute("local W = ...; W.T.group = function(p) return p.x >= 100 and 2 or 1 end", s.W)
    for i, m in enumerate(s.g.men, 1):
        m.pos.x = 120 if i > 3 else 5 if i > 1 else 16
    s.W.run(100)
    assert s.told()["scene"]["cut"] == 0, s.told()["scene"]


@test("the works can't be read after the beast is gone: no word that the bridge came down; taken down it is down")
def _():
    need_lua()
    s, w, _b = staged(inside=7)
    s.W.run(100)
    w.up = True
    s.W.run(4 * DAY + 200)
    assert s.told()["scene"]["gone_at"]
    w.up = None
    s.W.run(100)
    t = s.told()["scene"]
    assert t["up"] is True and "down_at" not in t, t
    w.taken_down = 1
    s.W.run(100)
    assert s.told()["scene"]["down_at"]


@test("the end within the bridge's own day is void; every beast killed before the four days were over: no pass")
def _():
    s = {"kind": "refuge", "sent_at": 100, "inside_at": DAY, "up_at": DAY + 100, "gone_at": 5 * DAY + 100, "hid": 30, "hid_of": 30, "hiders": 30, "cut": 0, "cut_long": 0}
    assert judged(s, int(5.5 * DAY), True)[0] == "void" and judged(s, 7 * DAY, True)[0] == "fail"
    assert judged({**s, "down_at": 5 * DAY + 300}, 6 * DAY)[0] == "pass"
    got = judged({**s, "gone_at": 3 * DAY, "down_at": 3 * DAY + 200, "killed": True}, 6 * DAY)
    assert got[0] == "void" and "killed" in got[1][0], got


@test("a void refuge has its second go before the piles are filled by hand; what the bench's own hand left empty is void, not fail; a search cut short is no 'never'")
def _():
    import scenario_bench as SB
    import scenario_staging as ST
    G = borrow("test_111_bench_scenes")
    slot = SF.LongFake("void")
    G["gauntlet"](slot, names=["refuge", "refuge_stocked"], repeat=False, together=True)
    assert slot.begun == ["refuge", "refuge", "refuge_stocked", "refuge_stocked"], slot.begun
    for hurry, want in (("refuge_stores", "void"), ("refuge", "fail")):
        run = SB.Play.__new__(SB.Play)
        run.sc, run.log, run.sleep = {"when": {"ready": "refuge", "days": 168, "hurry": hurry}}, (lambda _m: None), (lambda _s: None)
        run.hurry = lambda *_a: None
        run.facts = lambda: {"year": 0, "tick": 3 * DAY, "refuge": {"state": "stuck", "fail": True, "why": "x"}}
        try:
            run.moment({"year": 0, "tick": 0, "refuge": {"state": "building"}})
        except SB.Void as e:
            assert getattr(e, "outcome", "void") == want, hurry
        else:
            raise AssertionError(hurry)
    c = ST.Check(None, ["refuge"], {}, None, None, None)
    assert c.row_says("refuge", None, [{"why": "the search took too long"}])[0] == "looking" and c.row_says("refuge", None, [{"why": "no rock"}])[0] == "never"


if __name__ == "__main__":
    finish()
