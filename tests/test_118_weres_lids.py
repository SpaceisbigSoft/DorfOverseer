"""(0.118 weres) What a locked hatch over a stair that held four days (game 8, scn 160347) changes, and what it does not; the
bench's next question; the seal's hatch that gets no wall; a vampire behind his wall is not "out in phase 2".

    python tests/test_118_weres_lids.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
from test_110_gauntlet_lua import borrow  # noqa: E402

import scenario_hatch as SH  # noqa: E402
import test_106_caverns as C6  # noqa: E402

T, ll = C6.T, C6.ll


def world(**switches):
    L, w = C6.e_world()
    w.env_t = T(L, {"material": "CONSTRUCTION"})
    w.C.set_switches(T(L, switches), False)
    return L, w


@test("(lua) caverns_lids_stair_on: a hatch known locked, right over a stair, holds; not over air, not unlocked, not beside a cavern, not unread; never told: off")
def _():
    need_lua()
    for on in (None, False, True):
        L, w = world(**({} if on is None else {"lidstair": on}))
        lids = L.eval("function(C) return getmetatable(C).__index.reqscript('ai-cavern-lids') end")(w.C)
        read, at = w.WS.builder().tile_info, T(L, {"x": 60, "y": 60, "z": 100})
        for under, stair in (("STAIR_UPDOWN", True), ("STAIR_UP", True), ("STAIR_DOWN", False), ("EMPTY", False), ("RAMP", False), ("FLOOR", False)):
            w.set(60, 60, 99, under)
            assert lids.holds(at, read, True) is (on is True and stair), (on, under)
            assert lids.holds(at, read) is False and lids.may_break(at, read) == (True, "below"), (on, under)
        w.set(60, 60, 99, "STAIR_UPDOWN")
        w.set(61, 61, 100, "FLOOR", True)
        assert lids.holds(at, read, True) is False
        assert lids.holds(at, L.eval("function() return nil end"), True) is False


@test("(lua) on trial it shuts a rescue stair walled at its foot under a locked hatch, not under an unlocked one; the well's shaft still keeps the way's last tile")
def _():
    need_lua()
    for on in (True, False):
        L, w = world(lidstair=on)
        C6.wall_all(w)
        assert ll(w.F.report())[0].closed is on and w.F.capped(134, 131, 140) is on
        w.bld["134,131,143"].locked = False
        assert ll(w.F.report())[0].closed is False and w.F.capped(134, 131, 140) is False
        L, w = world(lidstair=on)
        w.list[1].rescue = None
        w.list[1].gate_state = "closed"
        for z in range(137, 143):
            w.tiles[w.k(134, 131, z)] = None
            w.groups[w.k(134, 131, z)] = None
        r = C6.gate(L, w, C6.way_rec(L, w), T(L, {"state": "breach", "bridge": {"built": True}, "bridge_linked": True, "bridge_up": True}))
        assert "a shaft at x135" in r.error, r.error


@test("the brain: off as shipped, on trial, sent to the game; caverns_lids_on stays on")
def _():
    from features.f_caverns import FEATURE
    import planner_cavern_ways as W
    from switches_off import TRIAL
    c = FEATURE["config"]
    assert c["caverns_lids_stair_on"] is False and "caverns_lids_stair_on" in TRIAL and c["caverns_lids_on"] is True
    assert W.LUA_SWITCHES["lidstair"] == "caverns_lids_stair_on" and W.switched({}, "caverns_lids_stair_on") is False
    assert "'lidstair'" in (ROOT / "lua/ai-feat-caverns.lua").read_text(encoding="utf-8")


H = borrow("test_113_hatch_lids")


@test("(lua) game 8's flier: below a shaft it stays under the unlocked hatch; opened wide a day later it comes: a pass, and said so; not even then: void")
def _():
    need_lua()
    for comes in (True, False):
        w, r = H["scene"]()
        p, opened = r.cover_at, []
        w.game.open = lambda *_a, opened=opened: opened.append(1) or True
        w.where(p.x, p.y, 19)
        w.look(4800)
        assert w.run.scene.control_at == 4800
        w.look(1195)
        assert not opened
        assert w.look(5).opened_at == 6000 and len(opened) == 1
        w.look(5)
        assert len(opened) == 2 and w.run.scene.opened_at == 6000        # (kept open: DF shuts a door behind who passed)
        if comes:
            w.where(p.x, p.y, 20)
            w.look(5)
        got = H["judged"](w, final=not comes, day=7)
        assert got[0] == ("pass" if comes else "void") and "opened wide" in got[1][0], got


@test("(lua) a flier under a stair when asked for; the table in the chamber: broken by the beast beside it, or it stands and the words say less; none to be had: the scene goes on")
def _():
    need_lua()
    for table, breaks, words in ((55, True, "it broke on day"), (55, False, "nothing shows that this beast breaks anything"), (None, False, None)):
        from lupa.lua53 import LuaRuntime
        L = LuaRuntime(unpack_returned_tuples=True)
        w = L.execute(H["SIM"], (ROOT / "lua/ai-scenario-hatch.lua").read_text(encoding="utf-8"))
        spots = []
        w.game.witness = lambda q, spots=spots, table=table: spots.append((q.x, q.y, q.z)) or table
        r = w.stage("hatch", "stair")
        p, gone = r.cover_at, []
        assert r.ok and spots == [(p.x - 2, p.y - 2, 14)] and w.cover == "hatch"
        w.game.standing = lambda i, q, gone=gone: i == 77 or not gone
        w.where(p.x - 1, p.y - 1, 14)
        w.look(5)
        if breaks:
            gone.append(1)
        w.look(5)
        assert w.run.scene.witness == (None if table is None else "broken" if breaks else "stands"), dict(w.run.scene)
        w.where(p.x, p.y, 19)
        w.look(4800)
        w.where(p.x, p.y, 20)
        w.look(40)
        got = H["judged"](w, "hatch_stair", day=4.1)
        assert got[0] == "pass" and (words in got[1][0] if words else "table" not in got[1][0]), got
    src = (ROOT / "lua/ai-scenario-hatch.lua").read_text(encoding="utf-8")
    e = L.execute("local src = ... local e = setmetatable({}, {__index = _G}) assert(load(src, 'h', 't', e))() "
                  "e.GAME.races = function() return {{id = 'WALK'}, {id = 'FLY', flier = true}} end e.GAME.breaks = function() return 2 end "
                  "e.GAME.quiet = function() return true end return e", src)
    assert e.pick_race("stair", None, True).id == "FLY" and e.pick_race("stair").id == "WALK" and e.pick_race("air").id == "FLY"
    assert SH.SCENARIOS["hatch_stair_flier"]["stage"] == ("hatch", {"cover": "hatch", "foot": "stair", "flies": True})


@test("(lua) the seal's hatch beside a building: the report names the building, and says that the hatch lies over a stair")
def _():
    need_lua()
    S = borrow("test_110_beasts_seal")
    w = S["World"]()
    w.G.door(848, 12, 24, "Hatch")
    w.G.tiles["12,24,5"], w.G.tiles["12,24,4"] = "STAIR_DOWN", "STAIR_UPDOWN"
    for x in range(10, 21):
        w.G.tiles[f"{x},24,5"] = "WALL" if x != 12 else "STAIR_DOWN"
    w.G.tiles["12,24,4"] = "STAIR_UPDOWN"
    w.G.by["13,23,5"] = w.lua.eval("{kind = 'Trap', id = 5}")
    w.seal([848], destroyer="Paddlecrevice")
    row = next(r for r in w.look() if r["door"] == 848)
    assert row["state"] == "built" and row["why"].startswith("a building (Trap) stands at x13 y23"), row
    assert row["stair"] is True and row["locked"] is True
    from effects import beasts_seal_proof as E
    rep = {"seal_walls": {"sealed": True, "rows": [dict(row), {"door": 1, "state": "walled"}, {"door": 2, "state": "wide", "stair": False, "locked": True}]}}
    assert E.lock_only(rep) == 2 and E.lock_and_stair(rep) == 1 and E.lock_and_stair({}) is None


@test("game 7, 3 Galena: a vampire walled in for good is not told as one cursed, out in phase 2; the were beside him is")
def _():
    from planner import Memory, PLANNER_CONFIG
    import planner_threats as PT
    ww = {"armed": True, "on": True, "beat_age": 50, "fails": 0, "free": 5,
          "inside": [{"id": 16964, "mad": "vampire", "shut": True}, {"id": 3, "mad": True, "shut": True}]}
    s = {"date": {"year": 257, "tick": 171305}, "settings": {"moon_cells": True}, "werewatch": ww,
         "threats": {"were": {"moon_phase": 14, "list": [{"id": 18308, "name": "Ducim"}]}}}

    def told():
        notes = []
        PT._were(s, dict(PLANNER_CONFIG), s["threats"], {"moon_cells": True}, [], notes, Memory())
        return [n for n in notes if "walled in over the full moon" in n]
    assert told() == []
    ww["inside"].append({"id": 18308, "shut": True})
    assert len(told()) == 1 and told()[0].startswith("1 cursed walled in")


@test("were_visitor: comes with the full moon; the fort's own walled-in were turning beside him (B's Ducim, every game) is no second wave, one bitten is")
def _():
    import scenario_defs as SD
    sc = SD.SCENARIOS["were_visitor"]
    assert sc["when"] == {"phase": [27, 27]} and SD.SCENARIOS["were_inside"]["when"] == {"phase": [21, 24]}
    base = {"year": 257, "tick": 185000, "citizens": [1, 2, 18308], "soldiers": [2], "outside": [], "beyond": [], "entrances": [],
            "staged": [], "cursed": [18308], "phase": 27}

    def played(who):
        tr = SD.Track(sc, {"units": [900]}, base)
        for i, (ph, on) in enumerate(((27, True), (0, True), (1, False), (3, False))):
            tr.update({**base, "tick": 185000 + 1200 * (i + 1), "phase": ph, "changed": who if on else [], "cursed": who or [18308],
                       "staged": [{"id": 900, "found": True, "dead": False, "active": True, "changed": on, "hidden": False}]})
        return SD._were(tr, tr.rule, True)
    assert played([18308])[0] == "pass", played([18308])
    assert played([])[0] == "pass"
    assert played([18308, 1])[0] == "fail" and "1 more turned" in played([18308, 1])[1][0]


if __name__ == "__main__":
    finish()
