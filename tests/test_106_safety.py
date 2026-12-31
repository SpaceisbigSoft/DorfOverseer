"""(0.106 safety) Insane dwarves are never a target; expel names one or nobody;
a stale report sends nothing; preset, rules, batch, status, window, versions.

    python tests/test_106_safety.py
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
from harness import test, finish  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import ai_window  # noqa: E402
import bridge as B  # noqa: E402
import keeper  # noqa: E402
import overseer  # noqa: E402
import test_overseer as TO  # noqa: E402
import bridge_safety as BS  # noqa: E402
from features import f_safety as F  # noqa: E402
from planner_core import PLANNER_CONFIG, Proposal  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None


def say_to(out):
    return lambda line: out.append(line)


class Off:
    """A switch of the feature's off for a while."""

    def __init__(self, name):
        self.name = name

    def __enter__(self):
        PLANNER_CONFIG[self.name] = False

    def __exit__(self, *a):
        PLANNER_CONFIG.pop(self.name, None)


def spared(fn):
    """The berserk spared like the other insane, as before 0.109 (the switch off)."""
    def run_():
        PLANNER_CONFIG["safety_berserk_kill"] = False
        try:
            fn()
        finally:
            PLANNER_CONFIG["safety_berserk_kill"] = True
    return run_


# --- (1) the insane, the game's side ---------------------------------------------

FAKE = r"""
local duty, feat = ...
local W = {units = {}, sq = {}, orders_given = {}, timers = {}}
local env = setmetatable({}, {__index = _G})
W.env = env
env._G = env
local kill_cls = {is_instance = function(_, o) return o.units ~= nil end}
env.df = {mood_type = {Melancholy = 5, Raving = 6, Berserk = 7, Traumatized = 9},
  squad_order_kill_listst = kill_cls,
  unit = {find = function(id) return W.units[id] end},
  global = {cur_year = 1, cur_year_tick = 2, plotinfo = {civ_id = 3}, world = {units = {active = {}}}}}
function kill_cls:new()
  local o = {units = {}}
  o.units.insert = function(t, _, v) table.insert(t, v) end
  o.delete = function() end
  return o
end
local function has(k) return function(u) return u[k] == true end end
env.dfhack = {units = {isMerchant = has('merchant'), isDiplomat = has('diplomat'), isTame = has('tame'),
    isCitizen = function(u, mad) return u.citizen == true and (mad or not u.insane) end,
    isOwnGroup = has('group'), isDanger = has('danger'), isInvader = has('invader'), isDead = has('dead')},
  isMapLoaded = function() return true end, printerr = function() end,
  timeout = function(n, unit, fn) table.insert(W.timers, fn); return #W.timers end,
  timeout_active = function(id) W.timers[id] = false end}
env.qerror = error
env.MILITARY_PART_LOCALS = {U = {}, is_ai_order = function(o) return o.ai == true end, order_tick = function() end}
env.AI_ORDER_TITLE = 'AI overseer'
W.squad = {orders = {}, id = 1}
W.squad.orders.insert = function(t, _, v) v.ai = true; table.insert(t, v) end
env.fort_squad = function(id) return id == 1 and W.squad or nil end
env.ai_order = function(o) return o.ai == true end
env.drop_orders = function(sq, pick)
  local n = 0
  for i = #sq.orders, 1, -1 do if pick(sq.orders[i]) then table.remove(sq.orders, i); n = n + 1 end end
  return n, 0
end
assert(load(duty, 'duty', 't', env))()
env.reqscript = function(n)
  if n == 'ai-military' then return env end
  if n == 'ai-util' then return {fort_entity = function() return {squads = {1}} end} end
  if n == 'ai-threats' then return {is_turned = function() return false end, were_cursed = function() return false end,
      interrupting = function(u) return u.blocks == true end} end
  error('no ' .. n)
end
if feat then
  local fenv = setmetatable({}, {__index = env})
  assert(load(feat, 'feat', 't', fenv))()
  W.feat = fenv
end
return W
"""


def game():
    lua = LuaRuntime(unpack_returned_tuples=True)
    src = [(ROOT / "lua" / f).read_text(encoding="utf-8") for f in ("ai-military-duty.lua", "ai-feat-safety.lua")]
    return lua, lua.execute(FAKE, *src)


def lua_test(name):
    return test(name) if LuaRuntime else (lambda fn: fn)


@lua_test("lua: no insane dwarf of the fort's is a kill target, whatever else they are; an outsider gone berserk is")
def _():
    lua, w = game()
    ok = w.env.kill_target_ok
    t = lambda **kw: lua.table_from(kw)
    for mood in (5, 6, 7, 9):
        for own in ({"citizen": True, "insane": True}, {"group": True}, {"civ_id": 3}):
            for more in ({}, {"danger": True}, {"invader": True}, {"blocks": True}):
                assert not ok(t(mood=mood, **own, **more)), (mood, own, more)
        beast = t(mood=mood, civ_id=3, race=5, enemy=t(normal_race=1))
        assert not ok(beast), "mad and changed into a beast"
    assert ok(t(mood=7, civ_id=9)) and ok(t(mood=-1, danger=True))
    assert ok(t(mood=-1, civ_id=3, race=5, enemy=t(normal_race=1)))          # a sane were changed, as before


@lua_test("lua: a mood that can't be read counts as insane for one of the fort's own")
def _():
    lua, w = game()
    u = lua.execute("return setmetatable({civ_id = 3, danger = true}, "
                    "{__index = function(_, k) if k == 'mood' then error('no field') end end})")
    assert not w.env.kill_target_ok(u)


@lua_test("lua: orders(): the berserk dwarf left off a mixed kill list, a list of only them refused; no post beside one")
def _():
    lua, w = game()
    w.units[7] = lua.table_from({"id": 7, "mood": 7, "civ_id": 3})
    w.units[8] = lua.table_from({"id": 8, "mood": -1, "danger": True})
    r = w.env.orders(1, lua.table_from([7]), False)
    assert not r.ok and r.rejected and "insane" in r.error, dict(r)
    r = w.env.orders(1, lua.table_from([7, 8]), False)
    assert r.ok and r.targets == 1 and list(w.squad.orders[1].units[i] for i in (1,)) == [8]
    assert list(r.skipped.values()) == [7]                         # (0.110) said: the odds don't learn from him
    w.units[7].pos = lua.table_from({"x": 10, "y": 10, "z": 5})
    lua.eval("function(W) W.env.df.global.world.units.active[1] = W.units[7] end")(w)
    lua.eval("function(W) local a = W.env.df.global.world.units.active; a[2] = a[1]; "
             "a[1] = setmetatable({}, {__index = function() error('unreadable') end}) end")(w)
    assert w.env.berserk_at(12, 11, 5) and not w.env.berserk_at(20, 11, 5) and not w.env.berserk_at(10, 10, 6)


@lua_test("lua: the sweep takes standing AI orders off a dwarf gone mad, keeps the other targets and the player's orders")
def _():
    lua, w = game()
    w.units[7] = lua.table_from({"id": 7, "mood": 7, "civ_id": 3})
    w.units[8] = lua.table_from({"id": 8, "mood": -1, "danger": True})
    lua.execute("""local W = ...
      table.insert(W.squad.orders, {ai = true, units = {7, 8}})
      table.insert(W.squad.orders, {ai = false, units = {7}})
      table.insert(W.squad.orders, {ai = true, post = true})""", w)
    r = w.feat.sweep(True)
    assert r.orders == 1 and len(w.squad.orders) == 3, "a dry run changes nothing"
    r = w.feat.sweep(False)
    got = [w.squad.orders[i] for i in range(1, len(w.squad.orders) + 1)]
    left = [(o.ai, [o.units[i] for i in range(1, len(o.units) + 1)]) for o in got if o.units]
    assert r.orders == 1 and left == [(False, [7]), (True, [8])], left
    assert [bool(o.post) for o in got] == [False, True, False], "the AI's post stays"
    assert w.feat.sweep(False).orders == 0 and w.feat.report().orders == 1
    w.feat.stop()
    assert w.feat.report().orders == 0 and w.feat.report().tick is None, "the next fort starts afresh"


@lua_test("lua: the watcher: one timer however often it starts; stopped, an old one does nothing")
def _():
    lua, w = game()
    w.feat.start(); w.feat.start()
    assert [bool(w.timers[i]) for i in (1, 2)] == [False, True]
    old = w.timers[2]
    w.feat.stop()
    old()
    assert len(w.timers) == 2 and w.feat.report().watching is False


# --- (1) the insane, the brain's side -----------------------------------------------

def mad_fort(**kw):
    s = {"hazards": {"berserk": [{"id": 7, "name": "Urist"}]}, "civ_alert": True,
         "insane": {"list": [{"id": 7, "name": "Urist", "kind": "berserk"}, {"id": 9, "kind": "melancholy"}]},
         "killers": {"cells": [{"unit_id": 30, "locked": True}]}}
    s.update(kw)
    return s


def run(s, props, notes=None, memory=None):
    ctx = NS(cfg=dict(PLANNER_CONFIG), memory=memory or NS(ext={}))
    notes = notes if notes is not None else []
    F.spare_rule(s, ctx, props, notes)
    return props, notes


@test("(safety_berserk_kill off) filter: the insane off every kill order and hunt; the others stay targets; a changed were too")
@spared
def _():
    k = lambda ids, **kw: Proposal("squad_attack", {"type": "squad_orders", "squad_id": 1, "kill": ids, **kw}, "x", 0)
    s = mad_fort()
    s["hazards"]["berserk"].append({"id": 12, "name": "Weremole", "changed": True})
    props, _n = run(s, [k([7]), k([9, 50]), k([12]), Proposal("hunt", {"type": "hunt_send", "target_id": 9}, "x", 1)])
    kills = [p.action["kill"] for p in props if p.action["type"] == "squad_orders"]
    assert kills == [[50], [12]] and not any(p.action["type"] == "hunt_send" for p in props), props


@test("(safety_berserk_kill off) filter, on the real rules: a berserk dwarf gets no squad, the alarm sounds, a cell is asked for, and it is said")
@spared
def _():
    import planner_military_threats as T
    s = mad_fort(civ_alert=False, civ_alert_ready=True, date={"year": 256, "tick": 5000})
    s["military"] = {"squads": [{"id": 1, "name": "The Axes", "members": 8,
                                 "power": {"armed": 8, "soldiers": 8, "power": 80}, "routine": "Staggered training"}]}
    props, notes = [], []
    T._hazard_rules(s, NS(kill_sent={}, kill_sent_at={}), dict(PLANNER_CONFIG), props, notes, {})
    assert not any(p.action.get("kill") for p in props), "(106 gear) the hazard rule itself sends nobody now"
    props.append(Proposal("squad_attack", {"type": "squad_orders", "squad_id": 1, "kill": [7]}, "another rule's", 0))
    run(s, props, notes)
    assert not any(p.action.get("kill") for p in props), props
    assert any(p.action == {"type": "civ_alert", "on": True} for p in props)
    cell = [p for p in props if p.action["type"] == "killer_cell"]
    assert len(cell) == 1 and cell[0].action["units"] == [30, 7] and cell[0].action["urgent"] == [7], cell
    assert any("never a target" in n and "alarm sounds now" in n for n in notes), notes


@test("real report (B, 5 Dec, y251): the raving miner is off any kill order; no berserk dwarf: no cell, no note")
def _():
    s = json.loads((ROOT / "tests" / "fixtures" / "f106" / "safety_raving.json").read_text(encoding="utf-8"))
    kill = Proposal("squad_attack", {"type": "squad_orders", "squad_id": 182, "kill": [17009]}, "blocks the drink", 0)
    assert F.insane_ids(s) == {17009} and run(s, [kill]) == ([], [])


@test("(safety_berserk_kill off) cell: joined to the killers' own list; unread cells: nothing asked; locked: not asked again nor let out")
@spared
def _():
    p = Proposal("killer", {"type": "killer_cell", "units": [30, 31]}, "lock", 1)
    props, _n = run(mad_fort(), [p])
    assert [q.action["units"] for q in props] == [[30, 31, 7]], props
    for bad in ({"error": "x"}, None, {}):
        assert run(mad_fort(killers=bad), [])[0] == []
    s = mad_fort(killers={"cells": [{"unit_id": 30, "locked": True}, {"unit_id": 7, "locked": True}]})
    out = Proposal("killer", {"type": "killer_cell", "units": [30]}, "1 cell(s) no longer needed: let them out", 1)
    props, notes = run(s, [out])
    assert props == [] and any("locked in a cell" in n for n in notes), (props, notes)
    m = NS(ext={})
    assert len(run(mad_fort(), [], memory=m)[0]) == 1 and run(mad_fort(), [], memory=m)[0] == []


# --- (2) expel --------------------------------------------------------------------

@test("expel: an unreadable unit_id sends nobody away (Python and Lua); none named: the usual pick")
def _():
    br, sent = B.Bridge.__new__(B.Bridge), []
    br.pending = []
    br.log = NS(log=lambda *a: None, isEnabledFor=lambda level: True)
    br.df = NS(run_json=lambda *a, **k: sent.append(a) or {"ok": True})
    for bad in (None, "x", 1.5, True, []):
        assert br.act({"type": "expel_dwarf", "unit_id": bad})["rejected"], bad
    # with a held action and batching on: only the held one may go
    br.version, br.pending = {"commands": ["batch"]}, [({"type": "report_status", "status": {}}, None)]
    assert br.act({"type": "expel_dwarf", "unit_id": None})["rejected"]
    br.defer({"type": "expel_dwarf", "unit_id": None}, None)
    assert not any("expel" in str(c) for c in sent), sent
    br.version, br.pending = None, []
    assert br.act({"type": "expel_dwarf"})["ok"] and br.act({"type": "expel_dwarf", "unit_id": 4})["ok"]
    src = (ROOT / "lua" / "ai-bridge-actions-fort.lua").read_text(encoding="utf-8")
    fn = re.search(r"\nfunction act_expel_dwarf\(a\).*?\nend\n", src, re.S).group(0)
    if LuaRuntime:
        lua = LuaRuntime(unpack_returned_tuples=True)
        act, calls = lua.execute("local src = ...; local calls = {}\n"
                                 "local env = setmetatable({whole_number = function(v) return math.tointeger(tonumber(v)) end,"
                                 "abs_tick = function() return 1 end, EXPEL_KEY = 'k', EXPEL_GAP_TICKS = 9,"
                                 "reject = function(e) return {ok = false, rejected = true, error = e} end,"
                                 "dfhack = {persistent = {getSiteData = function() return {} end, saveSiteData = function() end}},"
                                 "reqscript = function() return {expel_one = function(_, id) table.insert(calls, id or 'any');"
                                 " return {ok = true} end} end}, {__index = _G})\n"
                                 "assert(load(src, 'x', 't', env))(); return env.act_expel_dwarf, calls", fn)
        assert not act(lua.table_from({"unit_id": "Urist"})).ok and len(calls) == 0
        assert act(lua.table_from({"unit_id": 4})).ok and act(lua.table_from({})).ok
        assert list(calls.values()) == [4, "any"]


# --- (3) a stale report -------------------------------------------------------------

class Deaf:
    """A bridge that must not be spoken to."""
    version = {}

    def __getattr__(self, k):
        raise AssertionError(f"the bridge was used: {k}")


@test("a stale report: the cycle ends at once, nothing at all sent, said once in ten minutes; a pulse is checked too")
def _():
    F.STALE_SAID.clear()
    was, wsay, said = overseer.get_state, overseer.say, []
    overseer.get_state = lambda *a, **k: {"_bridge_stale": "the game runs ai-bridge 9"}
    overseer.say = said.append
    try:
        for _i in range(2):
            overseer.one_cycle(Deaf(), True, None, {"halted": False, "decisions": {}})
    finally:
        overseer.get_state, overseer.say = was, wsay
    assert len(said) == 1 and "NOTHING IS SENT" in said[0], said
    d = Path(tempfile.mkdtemp()) / "s.json"
    d.write_text(json.dumps({"bridge_version": "0.0.1", "tier": "pulse"}), encoding="utf-8")
    br = B.Bridge.__new__(B.Bridge)
    br.log = NS(warning=lambda *a: None)
    br._call = lambda *a, **k: {"ok": True, "file": str(d)}
    assert "0.0.1" in br.state(tier="pulse")["_bridge_stale"]
    with Off("safety_stale_on"):
        assert "_bridge_stale" not in br.state(tier="pulse")


@test("a stale daily or pulse is never kept or merged: the next good pulse is acted on; the pin isn't let go by one")
def _():
    good = {"tier": "pulse", "fort": {"world": "W", "site_id": 1}, "date": {"year": 1, "tick": 5}}
    answers = []
    br = NS(state=lambda **k: dict(answers.pop(0)), version={})
    overseer.LAST_FULL.clear()
    answers += [dict(good, tier="daily", _bridge_stale="old"), dict(good, tier="daily"), dict(good),
                dict(good, _bridge_stale="old")]
    got = [bool(overseer.get_state(br, "pulse").get("_bridge_stale")) for _i in range(4)]
    assert got == [True, False, False, True] and not overseer.LAST_FULL, got
    was = dict(overseer.PIN_SEEN)
    try:
        overseer.PIN_SEEN.clear()
        overseer.PIN_SEEN["checked"] = False
        answers.append(dict(good, _bridge_stale="old"))
        overseer.check_pin(br)
        assert overseer.PIN_SEEN["checked"] is False and "failed_at" in overseer.PIN_SEEN
    finally:
        overseer.PIN_SEEN.clear()
        overseer.PIN_SEEN.update(was)


# --- (4) the preset and the rules -----------------------------------------------------

@test("preset: refused: not marked done, said loudly, tried again after the back-off, done once the game takes it")
def _():
    said, sent = [], []
    ans = [{"ok": False, "rejected": True, "error": "no such preset"}]
    br = NS(act=lambda a: sent.append(a) or ans[0])
    s = {"settings": {}, "fort": {"world": "W"}}
    keep = overseer.PRESET, overseer.say, F.PRESET_TRIES
    overseer.PRESET, overseer.say = "War-hold", said.append
    overseer.PRESET_DONE.clear()
    F.PRESET_TRIES.clear()
    try:
        overseer.apply_preset(br, s, "W#77", True)
        overseer.apply_preset(br, s, "W#77", True)
        assert len(sent) == 1 and "W#77" not in overseer.PRESET_DONE and "PRESET REFUSED (1x)" in said[0], said
        F.PRESET_TRIES["W#77"][1] = 0
        overseer.apply_preset(br, s, "W#77", True)
        assert len(sent) == 2 and "120 s" in said[-1], said
        F.PRESET_TRIES["W#77"][1] = 0
        ans[0] = {"ok": True, "traits": {}, "rules": {}, "settings": {"preset": "War-hold"}}
        overseer.apply_preset(br, s, "W#77", True)
        assert "W#77" in overseer.PRESET_DONE and len(sent) == 3
    finally:
        overseer.PRESET, overseer.say = keep[:2]
        overseer.PRESET_DONE.clear()
        F.PRESET_TRIES.clear()


@test("rules request: refused while halted: kept and tried again; refused otherwise: used up as before")
def _():
    path = overseer.LOG_DIR / overseer.RULES_REQUEST
    path.write_text(json.dumps({"rules": {"open_caverns": True}}), encoding="utf-8")
    said, was = [], overseer.say
    overseer.say = said.append
    try:
        halted = NS(act=lambda a: {"ok": False, "rejected": True, "halted": True, "error": "halted"})
        overseer.rules_request(halted, True)
        overseer.rules_request(halted, True)
        assert path.exists() and len(said) == 1 and "waits" in said[0], said
        overseer.rules_request(NS(act=lambda a: {"ok": False, "rejected": True, "error": "no"}), True)
        assert not path.exists()
    finally:
        overseer.say = was
        path.unlink(missing_ok=True)


# --- (5) batch --------------------------------------------------------------------

@test("batch: a malformed answer with a real action in it is not sent again; bookkeeping or a refusal is")
def _():
    def go(answer, host):
        calls = []

        def run_json(*a, **k):
            calls.append(a[1])
            return answer if a[1] == "batch" else {"ok": True}
        br = B.Bridge.__new__(B.Bridge)
        br.log = NS(log=lambda *a: None, error=lambda *a: None, warning=lambda *a: None,
                    info=lambda *a: None, isEnabledFor=lambda level: True)
        br.df, br.version = NS(run_json=run_json, timeout_s=1.0), {"commands": ["batch"]}
        br.pending = [({"type": "report_status", "status": {}}, None), ({"type": "ledger_set", "values": {}}, None)]
        try:
            br.act({"type": "work_order"}) if host else br.flush()
        except B.DFHackError as e:
            return calls, str(e)
        return calls, None
    for bad in ({"ok": True, "results": []}, {"ok": True}, {"ok": False, "error": "lua broke"}, [],
                {"ok": True, "results": [1, 2, 3]}):
        calls, err = go(bad, True)
        assert calls == ["batch"] and "malformed" in err, (bad, calls, err)
        assert go(bad, False)[0] == ["batch", "act", "act"], bad
    for refused in ({"ok": False, "rejected": True, "error": "too big"}, {"ok": False, "error": "unknown command: batch"}):
        assert go(refused, True)[0] == ["batch", "act", "act", "act"]


# --- (6) keeper status, (9) versions ----------------------------------------------------

@test("write_status: whole or not at all: a write that fails half-way leaves the old text")
def _():
    keeper.write_status("then", 1, "running")
    old, was = keeper.STATUS.read_text(encoding="utf-8"), Path.replace
    assert "restarts: 1" in old and "running" in old

    def no(self, *a):
        raise OSError("disk")
    Path.replace = no
    try:
        keeper.write_status("then", 2, "x")
    finally:
        Path.replace = was
    assert keeper.STATUS.read_text(encoding="utf-8") == old
    assert not list(keeper.STATUS.parent.glob(keeper.STATUS.name + ".*tmp"))


@test("versions: DF's release notes against DFHack's symbol tables: a match, a mismatch said loudly, unknown said so")
def _():
    d = Path(tempfile.mkdtemp())
    (d / "release notes.txt").write_text("Release notes for 53.17 (December 1, 2026)\n\nRelease notes for 53.16\n",
                                         encoding="utf-8")
    xml = "<symbol-table name='v0.%s win64 STEAM' os-type='windows'>\n<symbol-table name='v0.53.17 linux64 CLASSIC'>"
    (d / "symbols.xml").write_text(xml % "53.17", encoding="utf-8")
    assert F.versions_line(d, d)[0] is True
    (d / "symbols.xml").write_text(xml % "53.18", encoding="utf-8")
    ok, line = F.versions_line(d, d)
    assert ok is False and "53.17" in line and "53.18" in line and "DON'T MATCH" in line, line
    assert F.versions_line(d / "none", d)[0] is None
    said, was = [], BS.versions_line
    BS.versions_line = lambda *a: (ok, line)
    try:
        assert F.keeper_versions(said.append) is False and len(said) == 3 and said[0].startswith("!!!")
    finally:
        BS.versions_line = was


# --- (7) Lua 5.5 loops ------------------------------------------------------------------

@test("lua: the two loops no longer assign to their loop variables")
def _():
    a = (ROOT / "lua" / "ai-bridge-actions-fort.lua").read_text(encoding="utf-8")
    b = (ROOT / "lua" / "ai-provisions.lua").read_text(encoding="utf-8")
    assert "\n        id = tostring(id)\n" not in a
    assert "\n        name = tostring(name)" not in b and "\n        v = math.tointeger(tonumber(v))\n" not in b


# --- (8) the AI window ---------------------------------------------------------------------

def window():
    d = Path(tempfile.mkdtemp())
    (d / ai_window.REQUEST_FILE).write_text(json.dumps({"on": True, "max_tokens": 100}), encoding="utf-8")
    return ai_window.Window(d), d


class Fake:
    calls = 0

    def ask(self, *a, **k):
        Fake.calls += 1
        return NS(budget_tokens=60)


def cycle(w, said):
    s = {"date": {"year": 256, "tick": 1000, "season": "spring"}}
    return w.backend(None, s, "A#1", Fake, said.append)


@test("AI window: a ledger garbled or lost closes it (no second allowance), said once; a new request may open one")
def _():
    for spoil in (lambda p: p.write_text("{garbled", encoding="utf-8"), lambda p: p.unlink()):
        w, d = window()
        said = []
        b = cycle(w, said)
        b.ask()
        spoil(d / ai_window.STATE_FILE)
        n = Fake.calls
        try:
            b.ask()
            raise AssertionError("a call was made")
        except ai_window.WindowClosed:
            pass
        said.clear()
        assert cycle(w, said) is None and cycle(w, said) is None and Fake.calls == n
        assert len(said) == 1 and "AI WINDOW CLOSED" in said[0], said
        assert cycle(ai_window.Window(d), []) is None, "nor after a restart"
        (d / ai_window.STATE_FILE).unlink(missing_ok=True)
        (d / ai_window.REQUEST_FILE).write_text(json.dumps({"on": True, "max_tokens": 101}), encoding="utf-8")
        assert cycle(w, []) is not None


@test("AI window: a ledger that can't be written: never opened, or closed until it can; the spend is kept")
def _():
    was = ai_window._write
    try:
        w, _dd = window()
        ai_window._write = lambda p, data: False
        assert cycle(w, []) is None
        ai_window._write = was
        w, _dd = window()
        b = cycle(w, [])
        real = b.inner.ask

        def ask(*a, **k):              # the disk fills while the answer is on its way
            ai_window._write = lambda p, data: False
            return real(*a, **k)
        b.inner.ask = ask
        b.ask()
        assert cycle(w, []) is None
        ai_window._write = was
        said = []
        assert cycle(ai_window.Window(_dd), said) is None and "never counted" in said[0], "a restart: shut"
        assert cycle(w, []) is not None and w.state()["spent"]["total"] == 60
    finally:
        ai_window._write = was


@test("AI window: a call that raises leaves no mark; the window goes on")
def _():
    w, _dd = window()
    b = cycle(w, [])

    def bad(*a, **k):
        raise OSError("no net")
    b.inner.ask = bad
    try:
        b.ask()
        raise AssertionError("no error")
    except OSError:
        pass
    assert not w.state().get("in_flight") and cycle(w, []) is b


# --- (cross round) no feature file, or only broken ones -----------------------------------

BARE = r"""
import copy, json, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import overseer, keeper, bridge, ai_window, planner, planner_alarm as PA, planner_near_gates as NG, planner_weather as PW
import features
from planner import Memory, PLANNER_CONFIG as CFG, note_cycle, plan
from planner_core import Proposal
assert not features.FEATURES
fort = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
fort["near_gates"] = {"on": False, "far": []}
for alarm in (False, True):
    s, m = copy.deepcopy(fort), Memory()
    s["civ_alert"] = alarm
    m.ai_alert_raised = alarm
    notes = list(note_cycle(s, m) or []) + plan(s, m, dict(CFG))[1]
    bad = [n for n in notes if "failed" in n and "rule feature_" not in n]
    assert not bad, bad
m = Memory()
PA.note_alarm_change(m, 1000, True, "1 threat(s) can reach the dwarves")
assert m.alarm_gov["on"]["tick"] == 1000
assert PA._facts_off(s, m, CFG, [Proposal("threat_alert", dict(PA.OFF), "x", 0)], [], True) == ""
assert PA._facts_hold(CFG) == CFG["alarm_off_hold_s"]
assert PW._hold(CFG, "alarm_weather_hold_s", "weather_burrow_hold_s") == CFG["weather_burrow_hold_s"]
# the danger's own burrow, and the game's full moon curfew, without f_arrivals.py
NG.unbeatable = lambda *a: (True, "too strong")
props = []
NG._near_gates_rule(s, Memory(), CFG, props, [])
assert [p.action["on"] for p in props if p.action["type"] == "near_gates"] == [True], props
NG.unbeatable = lambda *a: (False, "")
s["near_gates"]["on"], s["arrivals"], props, notes = True, {"moon": {"on": True}}, [], []
NG._near_gates_rule(s, Memory(), CFG, props, notes)
assert not props and "curfew" in notes[-1], (props, notes)
# the cycle's guard, the preset, the keeper
said = []
overseer.say = said.append
overseer.get_state = lambda *a, **k: {"_bridge_stale": "old"}
overseer.one_cycle(None, True, None, {"halted": False, "decisions": {}})
overseer.PRESET = "War-hold"
class Game:
    def act(self, a):
        return {"ok": False, "rejected": True, "error": "no"}
overseer.apply_preset(Game(), {"settings": {}}, "W#1", True)
assert "NOTHING IS SENT" in said[0] and "PRESET REFUSED" in said[1], said
keeper.main  # imported
from bridge_safety import keeper_versions
keeper_versions(said.append)
assert "Versions" in said[-1], said
print("BARE OK")
"""


@test("no feature file at all, or every one broken: the brain imports, plans, guards; the base rules do as before")
def _():
    for text in (None, "def (", "raise RuntimeError('boom')"):
        d = Path(tempfile.mkdtemp())
        shutil.copytree(ROOT / "brain", d / "brain", ignore=shutil.ignore_patterns("__pycache__"))
        for f in (d / "brain" / "features").glob("f_*.py"):
            f.unlink() if text is None else f.write_text(text, encoding="utf-8")
        for extra in ("config.example.json", "lua", "docs"):
            if (ROOT / extra).exists():
                (shutil.copytree if (ROOT / extra).is_dir() else shutil.copy)(ROOT / extra, d / extra)   # (Windows: no links)
        (d / "t.py").write_text(BARE, encoding="utf-8")
        r = subprocess.run([sys.executable, "-B", str(d / "t.py"), str(d / "brain"),
                            str(ROOT / "tests" / "fixtures" / "test_fort.json")], capture_output=True, text=True, timeout=120)
        shutil.rmtree(d, True)
        assert "BARE OK" in r.stdout, (text, r.stdout[-300:], r.stderr[-1500:])


@test("a feature's function that raises: said once, the base rule's default")
def _():
    import contextlib
    import io
    import feature_part
    feature_part.SAID.clear()
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        for _i in range(2):
            assert feature_part.call("alarm", "_c", 7, None, "no such key") == 7
    assert err.getvalue().count("alarm: _c failed") == 1, err.getvalue()


if __name__ == "__main__":
    finish()
