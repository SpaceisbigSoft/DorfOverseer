"""(0.118) What the player reads: the on-screen panel's rows, the captions' last letters, the way back to an old shot,
and the end of a trouble in the chronicle.

    python tests/test_118v_camera_panel.py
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
from lupa.lua53 import LuaRuntime  # noqa: E402
import test_camera as C  # noqa: E402  (its fake game)
from harness import RESULTS  # noqa: E402
RESULTS.clear()

PANEL = r"""
local src, status, cam = ...
local function class(parent)
  local c = {}; c.__index = c; c.super = parent
  return setmetatable(c, {__index = parent, __call = function(k, a)
    local o = setmetatable({subviews = {}}, k)
    for n, v in pairs(a or {}) do o[n] = v end
    if k.init then o:init() end
    return o end})
end
local View = class(nil)
function View:addviews(l) for _, v in ipairs(l) do
  table.insert(self.subviews, v)
  if v.view_id then self.subviews[v.view_id] = v end
  for k, s in pairs(v.subviews or {}) do if type(k) == 'string' then self.subviews[k] = s end end end end
function View:setText(t) self.text = t end
function View:setLabel(t) self.label = t end
local env = setmetatable({}, {__index = _G})
env.defclass = function(_, p) local c = class(p); c.ATTRS = function() end; return c end
env.NEWLINE, env.dfhack = '\n', {utf2df = function(s) return (s:gsub('[\192-\247][\128-\191]+', '?')) end}
env.require = function(n) return n == 'gui' and {} or n == 'gui.widgets' and {Panel = class(View), Label = class(View), HotkeyLabel = class(View)}
  or {OverlayWidget = View} end
env.reqscript = function(n) return n == 'ai-status' and {STATUS = status, DECISIONS = {}, LAST_SEEN = os.time(), is_halted = function() return false end}
  or {status = function() return cam end} end
assert(load(src, 'ai-overlay', 't', env))()
local w = env.AIStatusOverlay{}
local out, body = {}, w.subviews.body
for _, t in ipairs(body.text) do if type(t) == 'table' then table.insert(out, t.text) end end
return out, body.frame.h
"""


def panel(cam=True, **status):
    lua = LuaRuntime(unpack_returned_tuples=True)
    st = {"mode": "Autopilot", "acting": "acting", "last": [f"act {i}" for i in range(5)], "notes": [], "todo": [], "building": [], "pending": []}
    st.update(status)
    st = lua.table_from({k: lua.table_from(v) if isinstance(v, list) else v for k, v in st.items()})
    c = lua.table_from({"mode": "on", "showing": "A meeting hall", "keys": lua.table_from({"skip": "N", "stay": "L"})}) if cam else None
    out, h = lua.execute(PANEL, (ROOT / "lua/ai-overlay.lua").read_text(encoding="utf-8"), st, c)
    return list(out.values()), h


@test("the panel at its fullest: every line within its rows, the camera's two among them; a quiet one keeps five actions")
def _():
    full = {"ai": "AI strategist: 1 token", "todo": ["a"], "building": ["b", "c"], "notes": ["d", "e"]}
    out, h = panel(**full)
    assert len(out) <= h and any(x.startswith("Camera: ") for x in out) and sum(x.startswith(" act") for x in out) == 2, out
    out, h = panel(cam=False, **full)
    assert len(out) <= h and sum(x.startswith(" act") for x in out) == 4, out
    out, h = panel()
    assert len(out) <= h and sum(x.startswith(" act") for x in out) == 5, out


@test("a line cut short ends with three points, not with a question mark")
def _():
    out, _h = panel(notes=["no bed for\u2026"])
    assert "Note: no bed for..." in out, out
    import overseer_words as O
    m = SimpleNamespace(ext={}, culture={}, masterplan={}, recent_actions=[
        {"action": {"type": "start_project", "kind": "workshops"}, "reason": "the fort has no workshop for the leather " * 4}])
    old, O.masterplan.camera_districts = O.masterplan.camera_districts, lambda memory: []
    O._CAMERA_LEVELS.clear()
    try:
        news = O.camera_feed(m)["news"]
    finally:
        O.masterplan.camera_districts = old
        O._CAMERA_LEVELS.clear()
    assert news[0].endswith("...") and len(news[0].encode()) <= 100, news


@test("back to an entry of the list: that is what it says it shows, and let go it does not run back to the shot before")
def _():
    lua, env, W = C.fresh()
    C.citizens(lua, W, [(12, 12, 5)])
    C.buildings(lua, W)
    env.ensure()
    for i, x in enumerate((3, 90)):
        W.T += 200
        env.add_event(lua.table_from({"x": x, "y": 4, "z": 2, "prio": 65, "kind": "event", "key": f"k{i}", "label": f"Event {i}", "unit": 100 if i else None}))
        env.step()
    assert env.status().showing == "Event 1"
    assert env.go(2) and env.status().showing == "Event 0", env.status().showing
    n = len(W.moves)
    env.stay(False)
    W.T += 3
    assert env.step() == "dwell" and len(W.moves) == n


@test("a new archery level is announced in good English")
def _():
    lua, env, W = C.fresh()
    env.ensure()
    W.projects = lua.table_from([])
    env.find_levels()
    W.projects = lua.table_from([lua.table_from({"id": 1, "kind": "archery", "phase": "dig", "area": lua.table_from({"x1": 1, "x2": 5, "y1": 1, "y2": 5, "z": 3})})])
    env.find_levels()
    assert env.CAM.queue[1].label == "The AI starts an archery level", env.CAM.queue[1].label


@test("a long trouble's end closes it, however much was written since; an end without a beginning is no trouble")
def _():
    import chronicle
    from planner import PLANNER_CONFIG
    old = PLANNER_CONFIG.get("saga_on")
    PLANNER_CONFIG["saga_on"] = True
    try:
        def day(d):
            return {"date": {"year": 300, "month": "Granite", "month_number": 1 + d // 28, "day": 1 + d % 28}}
        m = SimpleNamespace(chronicle={})
        chronicle.add(m, day(0), "trouble", "out of trouble")
        assert not m.chronicle["entries"], m.chronicle
        chronicle.add(m, day(0), "trouble", "3 deaths in the last 28 days")
        for i in range(45):
            chronicle.add(m, day(i), "built", f"level {i}")
        chronicle.add(m, day(60), "trouble", "out of trouble")
        t = [e["t"] for e in m.chronicle["entries"] if e["k"] == "trouble"]
        assert len(t) == 1 and "over in" in t[0], t
    finally:
        PLANNER_CONFIG["saga_on"] = old


if __name__ == "__main__":
    finish()
