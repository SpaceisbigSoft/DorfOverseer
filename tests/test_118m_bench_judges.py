"""(0.118, the bench read whole by Codex and Gemini) One test for each finding mended.

    python tests/test_118m_bench_judges.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, need_lua, test  # noqa: E402
from test_110_gauntlet_lua import borrow  # noqa: E402

import night_drill  # noqa: E402
import ruler_stance as S  # noqa: E402
import scenario_brook as SK  # noqa: E402
import scenario_defs as SD  # noqa: E402
import scenario_waited as SW  # noqa: E402

DAY = 1200


def judged(kinds, name, scene, day, final=False, start=10_000):
    tr = SD.Track(SD.SCENARIOS[name], {"units": [], "what": "x", "year": 0, "tick": 1}, {"year": 0, "tick": 1, "citizens": []})
    tr.start, tr.now, tr.last = start, start + int(day * DAY), {"scene": {"op": "x", "scene": scene}}
    return kinds[tr.rule["kind"]](tr, tr.rule, final)


@test("a season of arms: no copper into bolts while soldiers lack a weapon or armour; the ore is smelted all the same")
def _():
    def arm(gaps):
        full = {"given": 5, "entries": 5}
        s = {"military": {"squads": [], "gear": {}}, "stocks": {}, "supplies": {}, "buildings": {"furnaces": {"Smelter": 1}}}
        g = {"weapon_gaps": gaps, "kit": {"body": full, "helms": full}, "bolts": 0, "forges": 1, "bars": {"COPPER": 4}}
        s["military"] = {"gear": g, "squads": [{"id": 1, "members": 5, "weapon": "crossbow", "ranged": True, "uniform": "archers"}]}
        s["supplies"] = {"fuel": 30}
        s["industry"] = {"ore_stock_by": {"TETRAHEDRITE": {"metals": ["COPPER"], "n": 50}}}
        was, planner_core.is_ranged = planner_core.is_ranged, lambda q: True
        try:
            return {r[0] for r in S._arm(s, 50, dict(S.CONFIG, ruler_stance_poor_on=True))}
        finally:
            planner_core.is_ranged = was
    import planner_core
    assert {"metal_bolts", "smelt_ore"} <= arm(0), arm(0)
    assert "metal_bolts" not in arm(2) and "smelt_ore" in arm(2), arm(2)


@test("a drill whose files are held just as it strikes strikes at the next look: no fault is lost")
def _():
    class Slot:
        rundir, root, held = ".", ".", 0

        def ticks(self): return (1, 1.0)
        def overseer_pid(self): return 2
        def pids(self): return None if self.held > 1 else [3]

        def keeper_pid(self):
            self.held += self.armed
            if self.held == 2:
                raise PermissionError("held")
            return 1
        armed = 0
    t, s = [1000.0], Slot()
    d = night_drill.Drill(s, ["game"], lambda _s: None, clock=lambda: t[0])
    d.tick()
    t[0] += night_drill.GAP_S + 1
    s.armed = 1                                      # (whole() reads him, strike()'s own reading is refused)
    d.tick()
    assert d.todo == ["game"] and d.now is None and not d.rows and d.unread == 1, (d.todo, d.now, d.rows)
    s.held, s.armed, s.pids = 0, 0, lambda: [3]
    struck = []
    was, night_drill.night_guard.kill = night_drill.night_guard.kill, lambda pid, tree=False: struck.append(pid) or True
    s.proc = None
    try:
        d.tick()
    finally:
        night_drill.night_guard.kill = was
    assert struck == [3] and d.todo == [] and d.now["fault"] == "game"


@test("(lua) a raid before the siege starts no clock of the siege's, nor does its alarm answer for it")
def _():
    need_lua()
    GL = borrow("test_110_gauntlet_lua")
    lua, W, stage = GL["siege"]()
    lua.execute("local W = ... W.env.dfhack.units.isHidden = function() return false end; W.tools.alarm_on = function() return W.alarm == true end", W)
    assert stage()["ok"]
    W.invade(False)
    raider = W.unit(1, 2, 1)
    W.alarm = True
    W.run(100)
    f = GL["py"](W.env.facts())
    assert f["raids"] == 1 and f["sieges"] == 0 and f["alarm_at"] and "shown_at" not in f, f
    raider.dead = True
    W.alarm = False
    W.run(100)
    lua.execute("local W = ... for _, v in W.env.ipairs(W.g.plotinfo.invasions.list) do v.flags.siege = true end", W)      # (the siege, in the raid's place)
    W.unit(2, 2, 1)
    W.run(100)
    f = GL["py"](W.env.facts())
    assert f["shown_at"] and "alarm_at" not in f, f
    t = f["shown_at"]
    W.alarm = True
    W.run(100)
    assert GL["py"](W.env.facts())["alarm_at"] > t


@test("(lua) another cistern in the brook's place, its well in the same column of the map: the brook's was given up")
def _():
    import test_118_scenes2_brook as B
    for change in ("p.well.y = p.well.y + 1", "p.well.z = p.well.z + 1", "p.source = 'river'"):
        f = B.Fort()
        try:
            assert f.X.stage().ok
            while not f.X.run.scene.begun_at:
                f.day(1)
            f.X.look()
            assert not f.X.run.scene.gone_at
            B.BL.execute(f"local d = ...; local p = d.plan; {change}", B.B.cistern_data())
            f.X.G.data = lambda d=B.B.cistern_data(): d
            f.X.look()
            assert f.X.run.scene.gone_at, change
        finally:
            f.end()


@test("a cistern that was full once and stands empty as it is called done: waited for, a fail at the end")
def _():
    s = {"phase": "build", "done_at": 10_500, "most": 6, "depth": 0, "gate": "shut", "stages": {}}
    assert judged(SK.KINDS, "cistern_brook", s, 30) is None and judged(SK.KINDS, "cistern_brook", s, 80, True)[0] == "fail"
    assert judged(SK.KINDS, "cistern_brook", dict(s, depth=5), 30)[0] == "pass"


@test("(lua) another dwarf's stair, done or given up while he sits in his tree, is not his")
def _():
    import test_118_scenes2_waited as W
    o = W.orchard()
    assert o.X.stage("tree_up").ok
    d = {"done": 0, "given_up": 0, "list": []}
    o.S.report = lambda: o.t({"done": d["done"], "given_up": d["given_up"], "list": o.t({i + 1: o.t({"unit_id": u, "begun": 1}) for i, u in enumerate(d["list"])})})
    s = o.X.run.scene

    def look(**kw):
        d.update(kw)
        o.G.advance(25)
        o.X.look()
    look(list=[1, 7, 8])
    look(list=[1, 8], done=1)
    look(list=[1], given_up=1)
    assert (s.stairs, s.given_up) == (0, 0), W.py(s)
    look(list=[], done=2)
    assert (s.stairs, s.given_up) == (1, 0), W.py(s)


@test("seal_round: let go on the fourth day is too late; let go in time and shut all the same: a fail, not void")
def _():
    s = {"let_at": 10_000 + int(3.8 * DAY), "open_ticks": 2 * DAY, "relocked": 0}
    assert judged(SW.KINDS, "seal_round", s, 5.8)[0] == "fail"
    s["let_at"] = 10_000 + int(1.3 * DAY)
    assert judged(SW.KINDS, "seal_round", s, 3.4)[0] == "pass"
    s["open_ticks"] = 0
    assert judged(SW.KINDS, "seal_round", s, 3) is None
    assert judged(SW.KINDS, "seal_round", s, 6, True)[0] == "fail"


@test("(lua) an archer inside who strikes one down beside him: inside, no post; a bolt's wound outside that bleeds is the post's")
def _():
    need_lua()
    GL = borrow("test_110_gauntlet_lua")
    g = GL["Game"](8)
    W = g.W
    g.men[5].military.squad_id = 1
    W.armed[6] = "bow"
    W.T.gates = g.lua.eval("""function() return {key = function(x) return x end,
        GATES = {scanned = true, inside = {[9]=1,[10]=1,[11]=1,[12]=1,[13]=1,[14]=1,[15]=1,[16]=1,[40]=1}, entrances = {}}} end""")
    cause = {n: i for i, n in enumerate(GL["TYPES"]["death_type"]["v"])}
    for i, (c, x) in enumerate((("STRUCK_DOWN", 40), ("BLEED", 60), ("SHOT", 40))):
        W.unit(950 + i, x).counters.death_id = i
        W.incidents[i] = g.to({"death_cause": cause[c], "criminal": 6})
        W.dead[950 + i] = True
    W.start(g.to([950, 951, 952]))
    W.run(100)
    assert g.how()["credit"] == {"inside": 1, "post": 2}, g.how()


@test("beast_choke: the squad reached the openings between two looks and shot it before the second: a pass, not void")
def _():
    CV = borrow("test_117_cavernscenes_whole")

    def looks(there, dies):
        ch = lambda on: {"choke": {"state": "ready", "hatch": True, "hatch_for": "fight" if on else None, "manned": 3, "target": {"id": 900}}}      # noqa: E731
        return lambda d: ({"dead": d >= dies, "ended_by": "archer", "ended_of": "SHOT"}, ch(there(d)))
    assert CV["track"]("beast_choke", looks(lambda d: d >= 2, 2))[0] == "pass"
    assert CV["track"]("beast_choke", looks(lambda d: d < 1.5, 2))[0] == "void", "gone before: as ever"


@test("the rehearsal's page: a long run that was void, or left its game or its save open, went wrong in its own row too")
def _():
    import night_rehearsal as NR
    st = {"told": {}, "dangers": [], "long": {"outcome": "done", "game_closed": True, "save_ok": True}, "ended_in_order": True, "minutes": 60, "used": 50,
          "begun": "2026-12-26T01:00", "starts": 1, "nights": []}
    assert "went well</td>" in NR.page(st)
    for change in ({"outcome": "void"}, {"game_closed": False}, {"save_ok": False}):
        text = NR.page({**st, "long": {**st["long"], **change}})
        assert "went wrong</td>" in text and "went well</td>" not in text, change


if __name__ == "__main__":
    finish()
