"""(0.119, the evening of 28 Dec) Four short jobs without a verdict, each from its own numbers:
  reserve_beasts  search 0 > dig 46; the well placed on day 96 stood on day 123, 250 of its hours with nobody at it
  beast_choke     the gallery's place asked for only while the way was shut; the store's silk held the way open 8 days and 4
  brook_edge      a water survey begun before the brook was laid (16:16:24, the bed at 16:16:38) found none
  beast_prey      void after 60 days at `prey`, no word whether an animal was to spare

    python tests/test_119_etests2_short_jobs.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
import harness  # noqa: E402

_test, harness.test = harness.test, (lambda name: (lambda f: f))
import test_109_donow as DN  # noqa: E402
import test_109_slices as SL  # noqa: E402
import test_110_caverns_choke as CH  # noqa: E402
import test_110_water_reserve as T  # noqa: E402
import test_111_reserve_seal as S  # noqa: E402
import test_118_scenes2_brook as BR  # noqa: E402
import test_item3_cavern_way as IW  # noqa: E402
harness.test = _test
harness.RESULTS.clear()
from harness import finish, test  # noqa: E402
import scenario_caverns as SC  # noqa: E402

DAY = 1200


@test("reserve: the search goes on in the frames between two calls; the place is the one a search in one go names")
def _():
    R, G, bed, _U, _ = T.rig(plan=False)
    want = S.step(R, bed)
    assert want.ok and want.stage == "dig"
    R, G, bed, _U, _ = T.rig(plan=False)
    R.SLICE = 0.0001
    Z = SL.slices(bed.lua, 0.004)
    bed.lua.execute(SL.GIVE, R, Z)
    r = S.step(R, bed)
    assert r.searching and r.waiting, dict(r)
    frames = 0
    while Z.frame():
        frames += 1
    G.now += DAY
    r = S.step(R, bed)
    assert r.ok and r.stage == "dig" and frames > 3, (dict(r), frames)
    assert (r.x, r.y, r.tunnel, r.gallery) == (want.x, want.y, want.tunnel, want.gallery)


@test("reserve: its well, its stair, wall and floors are asked for before other work while they wait; not in a dry run")
def _():
    R, G, bed, _U, _p = S.rig()
    asked = []
    bed.lua.execute("""local R, f = ...; local old = R.reqscript
        R.reqscript = function(n) if n == 'ai-feat-donow' then return {work_piece = f, lever_work = function() end} end return old(n) end""", R, asked.append)

    def waits(stage, text):
        S.on(R, G, bed, stage)
        for _ in range(4):
            b = next((b for b in G.blds.values() if b.text == text and not b.built), None)
            if b:
                break
            G.work()                             # (the floor over the stair taken up first)
            S.step(R, bed)
        assert b, (stage, text)
        asked.clear()
        T.step(R, bed, seal=True, dry_run=True)
        assert asked == [], (stage, asked)
        r = S.step(R, bed)
        assert r.waiting and asked == [b.id], (stage, dict(r), asked)
        G.work()
    waits("floor", "Cf")
    waits("well", "l")
    S.on(R, G, bed, "filling")
    p = T.stat(R).plan
    S.fill(R, G, bed, p)
    G.water(p)                                   # (the gate shut: the landing runs dry)
    waits("down", "Cd")
    waits("wall", "Cw")


@test("do now: work_piece asks for the building job alone, in the works' class")
def _():
    f = DN.Fort(workers=20)
    build, other = f.job(job_type=1), f.job(job_type=2)
    b = f.L.table_from({"jobs": f.L.table_from([build, other])})
    f.L.globals()["DFX"] = f.L.table_from({"job_type": f.L.table_from({"ConstructBuilding": 1}),
                                           "building": f.L.table_from({"find": lambda i: b if i == 7 else None})})
    f.L.execute("local D = ...; D.df = DFX", f.D)
    assert f.D.work_piece(7).first == 1
    assert build.flags.do_now and not other.flags.do_now
    assert f.D.report().classes["levers"].on == 1
    assert f.D.work_piece(8).first == 0


@test("choke: the place is asked for whatever is about; its digging waits, and says for what")
def _():
    new, dig = {"state": "none"}, {"state": "building", "stage": "dig"}
    way = CH.fort(new)["cavern_way"]
    busy = {**way, "gate": "open", "open_for": "silk", "beyond": 3}
    for s in (CH.fort(new, cavern_way=busy), CH.fort(new, civ_alert=True), CH.fort(new, cavern_way={**way, "dangers": [{"id": 1, "d": 21, "name": "Cave Crocodile"}]})):
        assert CH.ask(s) == [("caverns_choke_build", {"step": "build"})], s
    for kw, words in (({"cavern_way": busy}, "open (silk, 3 beyond"), ({"civ_alert": True}, "alarm"),
                      ({"cavern_way": {**way, "dangers": [{"id": 1, "d": 21, "name": "Cave Crocodile"}]}}, "Cave Crocodile is 21")):
        s, notes = CH.fort(dig, **kw), []
        ctx = CH.SimpleNamespace(cfg=dict(CH.PLANNER_CONFIG, caverns_choke_on=True, young_fort_citizens=0), memory=CH.Memory(), now=CH.abs_tick(s), citizens=60)
        out = []
        CH.K.choke(s, ctx, out, notes)
        assert out == [] and words in " ".join(notes), notes


def way_rule(s, mem, **cfg):
    props, notes = [], []
    IW.CW._cavern_way_rule(s, {**IW.CFG, "caverns_choke_on": True, "young_fort_citizens": 0, **cfg}, props, notes, mem)
    return [(p.action.get("type"), p.action.get("step"), p.action.get("why")) for p in props if p.action.get("type") == "cavern_way"], notes


@test("the way is not opened for the store's silk while the gallery is unbuilt, three weeks at most; a mood's silk opens it; with the "
      "gallery built, or switched off, it opens as before")
def _():
    w = IW.way(webs=857, guard="bridge", bridge_linked=True, bridge_up=True, breached=True)
    opened = [("cavern_way", "open", "silk")]

    def fort(ch="building", day=0, **kw):
        s = IW.silky(w, caverns={"choke": {"state": ch, "stage": "dig"}}, military={"squads": [CH.BOWS]}, **kw)
        s["supplies"] = {"cloth_kinds": {"silk": 2}}
        s["date"] = {**s["date"], "tick": s["date"]["tick"] + int(day * DAY)}
        return s
    mem = IW.Memory()
    got, notes = way_rule(fort(), mem, reserve_silk_cloth=5)
    assert got == [] and "gallery" in " ".join(notes), (got, notes)
    assert way_rule(fort(day=20), mem, reserve_silk_cloth=5)[0] == []
    assert way_rule(fort(day=22), mem, reserve_silk_cloth=5)[0] == opened
    assert way_rule(fort("ready"), IW.Memory(), reserve_silk_cloth=5)[0] == opened
    assert way_rule(fort(), IW.Memory(), reserve_silk_cloth=5, caverns_choke_on=False)[0] == opened
    mood = {"list": [{"name": "Urist", "craft": True, "missing": [{"type": "CLOTH", "want": "silk cloth", "kind": "silk"}]}]}
    real = __import__("planner_mood_help").silk_wanted
    __import__("planner_mood_help").silk_wanted = lambda s, cfg=None: "Urist's mood waits on silk"
    try:
        assert way_rule(fort(moods=mood), IW.Memory())[0] == opened
    finally:
        __import__("planner_mood_help").silk_wanted = real


@test("brook: the scene's first asking begins the survey anew, the later ones go on with it")
def _():
    f = BR.Fort()
    try:
        BR.BL.execute("local X = ...; X.anew = {}; local old = X.G.survey; X.G.survey = function(a) table.insert(X.anew, a.anew == true) return old(a) end", f.X)
        assert f.X.stage().ok
        f.day(1)
        got = list(f.X.anew.values())
        assert got[0] is True and len(got) > 2 and not any(got[1:]), got
    finally:
        f.end()


@test("water survey: `anew` throws away the scan, the plan and the hunt under way, read before the brook was laid")
def _():
    src = (ROOT / "lua/ai-bridge-actions-trade.lua").read_text(encoding="utf-8")
    fn = src[src.index("function act_survey_water(a)"):src.index("function act_survey_water(a)") + 1700]
    from lupa.lua53 import LuaRuntime
    L = LuaRuntime(unpack_returned_tuples=True)
    head = fn[:fn.index("if not WATER_PLAN then")]
    env = L.execute("""local head = ...
        local e = setmetatable({WATER_PLAN = {i = 3}, abs_tick = function() return 9 end}, {__index = _G})
        e.W = {job = true, scanning = function() return e.W.job end, last = function() end, rescan = function() e.W.job = nil end}
        e.Z = {HUNTS = {cistern_survey = {}, lake_cistern = {}}}
        e.reqscript = function(n) return n == 'ai-water' and e.W or e.Z end
        assert(load(head .. ' end', 'x', 't', e))()
        return e""", head)
    env.act_survey_water(L.table_from({"brook": True}))
    assert env.WATER_PLAN and env.W.job and env.Z.HUNTS.cistern_survey
    env.act_survey_water(L.table_from({"brook": True, "anew": True}))
    assert env.WATER_PLAN is None and env.W.job is None and env.Z.HUNTS.cistern_survey is None and env.Z.HUNTS.lake_cistern
    assert "function rescan() JOB = nil end" in (ROOT / "lua/ai-water.lua").read_text(encoding="utf-8")


@test("bench: the void says how the way's gate stood, and whether the bait room's animal was to be had")
def _():
    f = {"choke": {"state": "none"}, "cavern_way": {"state": "ready", "gate": "open", "open_for": "silk", "beyond": 4}}
    assert "its gate open for silk, 4 beyond it" in SC.waits_for("choke", f)
    assert "not asked for it" in SC.waits_for("choke", {**f, "cavern_way": {"state": "ready"}})
    b = {"state": "building", "stage": "prey"}
    assert "none to spare" in SC.waits_for("bait", {"bait": {**b, "no_animal": True}})
    assert "has not given it" in SC.waits_for("bait", {"bait": b})
    assert SC.waits_for("bait", {"bait": {**b, "wait": "its animal is being led there"}}) == ""
    assert SC.waits_for("bait", {"bait": {"state": "building", "stage": "walls"}}) == "" and SC.waits_for("bait", {}) == ""


if __name__ == "__main__":
    finish()
