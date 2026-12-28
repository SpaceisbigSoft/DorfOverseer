"""(0.119) The gate opened to one beast over its loaded cage traps (lua/ai-lure-gate.lua; off as shipped: beastgate_lure_on): what it
wants before it opens, what shuts it again, and that the watcher leaves the entrance alone meanwhile.

    python tests/test_119_ebeast_lure.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402

LuaRuntime = need_lua()
if LuaRuntime is None or LuaRuntime is True:
    from lupa.lua53 import LuaRuntime  # noqa: E402

RIG = r"""
local src, feat = ...
local W = {timers = {}, now = 1000, calls = {}, rows = {{id = 7}}, unread = 0, out = 0, halted = false, sealed = false,
           traps = {['1,1,1'] = true, ['2,1,1'] = true}, checks = 0}
local e = {id = 1, kind = 'surface', x = 0, y = 1, z = 1}
W.G = {GATES = {scanned = true, armed = true, entrances = {e, {id = 2, kind = 'cavern'}}, closed = {[1] = true}}}
W.e = e
local G = W.G
function G.ai_halted() return W.halted end
function G.sealed_entrance() return W.sealed end
function G.visible_dangers() return W.rows, W.unread end
function G.citizens_outside() return W.out end
function G.entrance_gate_ids() return {[500] = true, [501] = true} end
function G.set_entrance(x, close) W.calls[#W.calls + 1] = (close and 'shut' or 'open') .. (G.GATES.out_now and ' now' or '')
    G.GATES.closed[x.id] = close and true or W.stuck or nil end
function G.check() W.checks = W.checks + 1 end
local env = setmetatable({reqscript = function(n) return n == 'ai-gates' and G or error(n) end, COLOR_YELLOW = 1,
                          dfhack = {gui = {showAnnouncement = function() end}}}, {__index = _G})
assert(load(src, 'ai-lure-gate', 't', env))()
env.GAME.now = function() return W.now end
env.GAME.after = function(n, f) W.timers[#W.timers + 1] = {at = W.now + n, f = f} end
env.GAME.beast = function() if W.why then return W.why, W.over end end
env.GAME.tiles = function() return {{1, 1, 1}, {2, 1, 1}, {2, 1, 1}, {3, 1, 1}} end
env.GAME.loaded = function(x, y, z) return W.traps[('%d,%d,%d'):format(x, y, z)] == true end
W.run = function(n) for _ = 1, n do W.now = W.now + 1
    local due = {} for i = #W.timers, 1, -1 do if W.timers[i].at <= W.now then due[#due + 1] = table.remove(W.timers, i) end end
    for _, t in ipairs(due) do t.f() end end end
W.ask = function(on, dry) return env.act({on = on, id = 1, beast = 7, traps = 2, ticks = 1200, dry_run = dry}) end
return env, W
"""


def rig():
    lua = LuaRuntime(unpack_returned_tuples=True)
    return lua.execute(RIG, (ROOT / "lua/ai-lure-gate.lua").read_text(encoding="utf-8"))


@test("two loaded traps, the beast alone in sight, nobody outside: opened at once by its lever, the entrance held from the watcher")
def _():
    L, W = rig()
    assert W.ask(True, True)["dry_run"] and list(W.calls.values()) == [] and dict(L.held_ids()) == {}
    r = W.ask(True)
    assert r["ok"] and r["loaded"] == 2 and list(W.calls.values()) == ["open now"] and set(L.held_ids()) == {500, 501}, r["error"]
    assert L.report()["open"] is True and W.G.GATES.out_now is None and not W.ask(True)["ok"]
    W.run(600)
    assert L.report()["open"] is True and list(W.calls.values()) == ["open now"]


@test("refused, and nothing touched: one trap loaded, another danger, one unread, somebody outside, halted, sealed, not the AI's shut gate, a beast no trap takes")
def _():
    for change in ("W.traps['2,1,1'] = nil", "W.rows[2] = {id = 8}", "W.unread = 1", "W.out = 1", "W.halted = true", "W.sealed = true",
                   "W.G.GATES.closed[1] = nil", "W.G.GATES.armed = false", "W.why = 'it springs no trap'"):
        L, W = rig()
        LuaRuntime  # noqa: B018
        L.load("local W = ...; " + change)(W)
        r = W.ask(True)
        assert r["rejected"] and r["error"] and list(W.calls.values()) == [] and L.report()["open"] is False, change


@test("shut again within a beat: another enemy, a trap sprung on something else, the time over; caught or past the traps: the watcher decides")
def _():
    for change, shut, why in (("W.rows[2] = {id = 8}", True, "another danger"), ("W.traps['1,1,1'] = nil", True, "1 loaded"),
                              ("W.now = W.now + 1200", True, "did not come"), ("W.why, W.over = 'it is caught', true", False, "caught"),
                              ("W.why = 'it is past the traps'", False, "past"), ("error_ = 1; W.rows = nil", True, "can't be read")):
        L, W = rig()
        assert W.ask(True)["ok"]
        L.load("local W = ...; " + change)(W)
        W.run(30)
        r = L.report()
        assert r["open"] is False and why in r["why"] and dict(L.held_ids()) == {} and W.checks == 1, (change, r["why"])
        assert ("shut now" in list(W.calls.values())) is shut, (change, list(W.calls.values()))
    L, W = rig()
    assert W.ask(True)["ok"] and W.ask(False)["ok"] and "shut now" in list(W.calls.values()) and not L.report()["open"]
    W.run(60)
    assert W.checks == 1, "no beat goes on after it"


@test("a bridge somebody stood on is asked down again each beat; mapped anew: forgotten; the watcher asks held_ids")
def _():
    L, W = rig()
    W.stuck = True
    assert W.ask(True)["ok"]
    W.run(55)
    assert list(W.calls.values()).count("open now") == 3, list(W.calls.values())
    L.load("local W = ...; W.G.GATES.entrances[1] = {id = 1, kind = 'surface'}")(W)
    W.run(30)
    assert L.report()["open"] is False and "mapped anew" in L.report()["why"]
    assert "reqscript('ai-lure-gate').held_ids()" in (ROOT / "lua/ai-gates-watch.lua").read_text(encoding="utf-8")


finish()
