"""(0.118, scenes2) reserve_beasts: the room was full before its beast was at the lake (rep117/waterscenes.md, "doubtful").

    python tests/test_118_scenes2_reserve.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
from test_110_gauntlet_lua import borrow  # noqa: E402

import scenario_defs as SD  # noqa: E402
import scenario_scenes as SC  # noqa: E402


def game():
    """The lake that fills its room by one a tick and tile; the AI's gate shuts to a beast within 30 tiles, or when it is full."""
    B = borrow("test_111_bench_scenes")
    s = B["lake"]({"stage": "well", "gate": "shut", "depth": 0})
    s.g.lua.execute("""local W, X = ...; local real = W.env.reqscript
        W.env.reqscript = function(n)
            local m = real(n)
            if n == 'ai-lake-cistern' and not X.told then
                X.told = true
                local old = m.load_state
                m.load_state = function() local d = old(); d.stage = X.row.stage return d end
            end
            return m
        end""", s.W, s.X)
    room = [f"{x},{y},9" for x in range(18, 23) for y in range(3, 8)]
    far: set = set()

    def day(ticks, walks=0.1, near=30):
        for _ in range(ticks // 25):
            row, ids = s.X.row, [b["id"] for b in s.told()["scene"]["beasts"] if "gone_at" not in b]
            u = s.W.units[ids[-1]] if ids else None
            if u is not None and ids[-1] not in far:            # (set down where the scene chose, 60 off: along the lake's line here)
                far.add(ids[-1])
                u.pos.x, u.pos.y = 92, 5
            if u is not None and u.pos.x > 33:
                u.pos.x = max(33, u.pos.x - walks * 25)
            if row.stage == "filling" and row.gate == "open":
                for k in room:
                    s.X.flow[k] = min(7, (s.X.flow[k] or 0) + 1)
                row.depth = min(s.X.flow[k] for k in room)
                if u is not None and u.pos.x - 32 <= near:
                    row.gate, row.held = "shut", "FB_SWIMS, near its lake"
                elif row.depth >= 6:
                    row.gate = "shut"
            s.W.run(25)
        return s.told()["scene"]
    return s, day


def judged(scene):
    tr = SD.Track(SD.SCENARIOS["reserve_beasts"], {"units": [], "what": "reserve", "year": 1, "tick": 0}, {"year": 1, "tick": 0, "citizens": []})
    tr.start, tr.now, tr.last = 0, 60 * SD.DAY, {"scene": {"op": "reserve", "scene": scene}}
    return SC.KINDS["reserve"](tr, tr.rule, False)


@test("(lua) the beast is still 45 tiles off when the room would be full: kept at 2/7 till the gate is shut to it by name; then it fills")
def _():
    need_lua()
    s, day = game()
    assert s.ask("reserve", beasts=["filling", "wall"])["ok"]
    day(200)
    s.X.row.stage, s.X.row.gate = "filling", "open"
    t = day(400)
    b = t["beasts"][0]
    assert b["let_down"] and b["held"].startswith("FB_SWIMS") and b["shut_at"] and "open_near" not in b and t["most"] <= 3, (b, t["most"])
    n = b["let_down"]
    t = day(4000)                                    # it is taken off: from then on the lake may run in as it will
    assert t["beasts"][0]["taken_off"] and t["beasts"][0]["let_down"] == n
    s.X.row.gate, s.X.row.held = "open", None
    t = day(400)
    assert t["most"] >= 6, t["most"]


@test("(lua) one that never comes: the room is held low for two days, no longer")
def _():
    need_lua()
    s, day = game()
    s.ask("reserve", beasts=["filling"])
    s.X.row.stage, s.X.row.gate = "filling", "open"
    t = day(2300, walks=0)
    assert t["most"] <= 3 and "shut_at" not in t["beasts"][0]
    t = day(900, walks=0)
    assert t["most"] >= 6 and t["beasts"][0]["shut_at"]


@test("the judge: a gate shut to the filling's beast by name is a test of it, however far it was; shut for being full, or a wall's beast far off: none")
def _():
    base = {"stage": "done", "done_at": 1000, "most": 6, "sealed": True, "well": True, "stages": [{"stage": "done", "at": 1000}]}
    fill = {"id": 1, "stage": "filling", "race": "FB", "near": 34, "at": 10, "shut_at": 90, "held": "FB, 34 tiles off"}
    wall = {"id": 2, "stage": "wall", "race": "FB", "near": 50, "at": 500, "shut_at": 500}
    assert judged({**base, "beasts": [fill, wall]})[0] == "pass"
    full = {k: v for k, v in fill.items() if k != "held"}
    assert judged({**base, "beasts": [full, wall]})[0] == "void"
    assert judged({**base, "beasts": [full, {**wall, "held": "FB"}]})[0] == "void"


if __name__ == "__main__":
    finish()
