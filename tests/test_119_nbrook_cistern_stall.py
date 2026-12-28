"""(0.119) A cistern that takes no water. 28 Dec 2026 (scn-20261228060512-9ba6): plug at x64, its brook at x63, in the next map
block; dig-now wakes the plug's block alone, so the still water never moved: gate open, 7/7 beside an empty plug, 0/7 for 68 days.
Now the water by the plug is woken when the plug is dug and at each step while it fills, and one that took none for
CISTERN_STALL_DAYS is retired.

    python tests/test_119_nbrook_cistern_stall.py
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, make_test, need_lua, test  # noqa: E402

from planner import PLANNER_CONFIG, Memory  # noqa: E402
import planner_wells as PW  # noqa: E402

lua_test = make_test(before=need_lua)
DAY = 1200


def lua_const(name: str) -> str:
    for node in ast.parse((ROOT / "tests" / "test_builder.py").read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise KeyError(name)


class Fort:
    """test_builder's lake fort, its cistern planned, dug and linked; the wakings of still water are kept in WOKEN."""

    def __init__(self, stage: str, closed: bool, water: int = 7):
        from lupa.lua53 import LuaRuntime
        L = self.L = LuaRuntime(unpack_returned_tuples=True)
        L.globals().LUA_DIR = str(ROOT / "lua")
        self.B, self.W = L.execute(lua_const("HARNESS"), (ROOT / "lua" / "ai-layouts.lua").read_text(encoding="utf-8"),
                                   (ROOT / "lua" / "ai-builder.lua").read_text(encoding="utf-8"))
        L.execute("""local W = ...
          W.reset(); W.citizens = {}
          for i = 1, 20 do table.insert(W.citizens, {x = 50 + i % 10, y = 60, z = 80}) end
          for x = 30, 90 do for y = 45, 75 do
            if not (x == 60 and y == 60) then W.set(x, y, 79, {shape = 'WALL', material = 'STONE'}) end
          end end
          for x = 74, 78 do for y = 55, 65 do W.set(x, y, 79, {shape = 'EMPTY', liquid = true, depth = 7}) end end
        """, self.W)
        L.execute(lua_const("CISTERN_GAME"), self.W)
        self.B.CISTERN_HOLD = False
        self.B.cistern_prefs(L.table())
        r = self.B.cistern_step(False)
        for _ in range(40):
            if not r.searching:
                break
            r = self.B.cistern_step(False)
        assert r.ok and r.stage == "digging", dict(r)
        self.plan = p = self.B.cistern_data().plan
        self.z = p.intake_z or p.cistern.z
        for x in range(p.cistern.x1, p.cistern.x2 + 1):
            for y in range(p.cistern.y1, p.cistern.y2 + 1):
                self.set(x, y, p.cistern.z, shape="FLOOR")
        n = len(p.tunnel_path)
        for i in range(1, n if stage == "opening" else n + 1):
            self.set(p.tunnel_path[i].x, p.tunnel_path[i].y, self.z, shape="FLOOR")
        self.set(p.water.x, p.water.y, self.z, shape="EMPTY", liquid=True, depth=water)
        self.gate = L.globals().MKB(p.floodgate.x, p.floodgate.y, self.z, 1, L.table_from({"gate_flags": L.table_from({"closed": closed})}))
        self.gate.built = True
        L.execute("local g = ... ; LINKS[g] = {5}", self.gate.id)
        self.W.persist["ai-overseer/cistern"] = L.table_from({"stage": stage, "plan": p, "lever_id": 5, "gate_id": self.gate.id})
        L.execute("""WOKEN = {}
          df.global = {cur_year = 10, cur_year_tick = 0}
          local req = reqscript
          reqscript = function(name)
            if name ~= 'ai-waterworks' then return req(name) end
            local ok, m = pcall(req, name)
            return setmetatable({wake_flow = function(x, y, z) WOKEN[#WOKEN + 1] = x .. ',' .. y .. ',' .. z end},
                                {__index = ok and type(m) == 'table' and m or nil})
          end""")

    def set(self, x, y, z, **t):
        self.W.set(x, y, z, self.L.table_from(t))

    def day(self, n):
        self.L.globals().df["global"].cur_year_tick = n * DAY

    def woken(self):
        out = list(self.L.globals().WOKEN.values())
        self.L.execute("WOKEN = {}")
        return out

    def plug(self):
        return f"{self.plan.plug.x},{self.plan.plug.y},{self.z}"


@lua_test("the plug dug by dig-now: the still water beside it is woken, before the gate opens")
def _():
    f = Fort("opening", closed=True)
    f.L.execute("""local W, x, y, z = ...
      local run = dfhack.run_command_silent
      dfhack.run_command_silent = function(cmd, ...)
        if cmd == 'dig-now' then W.set(x, y, z, {shape = 'FLOOR'}) return '', CR_OK end
        return run(cmd, ...)
      end""", f.W, f.plan.plug.x, f.plan.plug.y, f.z)
    r = f.B.cistern_step(False)
    assert r.stage == "filling" and r.plug == "dug at once", dict(r)
    assert f.plug() in f.woken()


@lua_test("filling and still at 0/7: woken at every step, told by its days, given up after CISTERN_STALL_DAYS")
def _():
    f = Fort("filling", closed=False)
    r = f.B.cistern_step(False)
    assert r.waiting and "0/7" in r.error and f.plug() in f.woken(), dict(r)
    f.day(10)
    f.B.cistern_step(False)
    st = f.B.cistern_status()
    assert f.plug() in f.woken() and st.stalled == 10 and st.stall_dead is None, st.stalled
    f.day(28)
    assert f.B.cistern_status().stall_dead is True
    f.B.cistern_step(True)
    assert f.woken() == []                                  # a dry run touches nothing


@lua_test("water that rises, ice, a gate shut or a source gone are no days without water; an old save is woken first")
def _():
    f = Fort("filling", closed=False)
    d = f.B.cistern_data()
    d.depth_seen, d.depth_tick = 0, -100 * DAY              # as saved by 0.118: still for 100 days, never woken
    f.W.persist["ai-overseer/cistern"] = d
    assert f.B.cistern_status().stalled is None
    f.B.cistern_step(False)
    assert f.B.cistern_status().stalled == 0
    p = f.plan
    f.day(40)
    f.set(p.well.x, p.well.y, p.cistern.z, shape="FLOOR", liquid=True, depth=2)
    assert f.B.cistern_status().stalled is None             # it rose
    f.B.cistern_step(False)
    assert f.B.cistern_status().stalled == 0
    f.set(p.water.x, p.water.y, f.z, shape="WALL", material="FROZEN_LIQUID")
    f.day(80)
    assert f.B.cistern_status().stalled is None
    f.B.cistern_step(False)
    f.set(p.water.x, p.water.y, f.z, shape="EMPTY", material="POOL", liquid=True, depth=7)
    f.B.cistern_step(False)
    assert f.B.cistern_status().stalled == 0                # the winter is not counted
    f.gate.gate_flags.closed = True
    f.day(120)
    assert f.B.cistern_status().stalled is None
    f.B.cistern_step(False)
    assert f.B.cistern_data().woken_at is None


def rule(**st):
    cs = dict({"stage": "filling", "v": 2, "depth": 0, "source": "brook", "gate": "open", "lever_linked": True, "sealed_now": True}, **st)
    props, notes = [], []
    PW._cistern_rule({"date": {"year": 300, "tick": 100 * DAY}, "water": {"cistern_status": cs}, "orders": []},
                     Memory(), dict(PLANNER_CONFIG), props, notes, {})
    return [p.action for p in props if p.rule == "cistern"], notes


@test("the brain: told after a week, its step still asked; retired once dead; not without a lever, nor past the cap")
def _():
    acts, notes = rule(stalled=3)
    assert len(acts) == 1 and not acts[0].get("retire") and not any("takes no water" in n for n in notes)
    acts, notes = rule(stalled=10)
    assert len(acts) == 1 and not acts[0].get("retire") and any("takes no water: 0/7 for 10 days" in n for n in notes)
    acts, _ = rule(stalled=28, stall_dead=True)
    assert len(acts) == 1 and acts[0]["retire"] is True and "28 days" in acts[0]["why"], acts
    acts, _ = rule(stalled=28, stall_dead=True, lever_linked=False)
    assert not any(a.get("retire") for a in acts)
    acts, notes = rule(stalled=28, stall_dead=True, retired_by_ai=3, retire_max=3)
    assert acts == [] and any("the AI has retired 3" in n for n in notes)


if __name__ == "__main__":
    sys.exit(finish())
