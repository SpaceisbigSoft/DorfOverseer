"""(0.118p) What two outside readers found in the evening's joined code, core and keeper: each checked against the code first.

    python tests/test_118p_core_readers.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

import dfhack  # noqa: E402
import keeper  # noqa: E402
import night_guard  # noqa: E402
import planner_bait_leave as BL  # noqa: E402
import switches_off as so  # noqa: E402
import test_110_caverns_choke as CH  # noqa: E402
import test_118d_bait_alone as T  # noqa: E402
import test_r47_welfare as TW  # noqa: E402
from bridge import Bridge  # noqa: E402

DAY = 1200
TMP = Path(tempfile.mkdtemp(prefix="p-core-"))
keeper.LOG_DIR, keeper.LOG, keeper.STATUS = TMP, TMP / "unattended.log", TMP / "status.txt"
keeper.STOP_FILE, keeper.HEARTBEAT = TMP / "keeper-stop", TMP / "heartbeat"


@test("config.json read whole at the second look is used, not taken for an empty one; no file: empty")
def _():
    want = {"switches_off": ["marks_on"]}
    real, path = dfhack.read_config, dfhack.CONFIG_PATH
    dfhack.CONFIG_PATH = TMP / "config.json"
    dfhack.CONFIG_PATH.write_text(json.dumps(want))
    first = [{}]
    dfhack.read_config = lambda *a: first.pop() if first else real(*a)
    try:
        assert so.config(sleep=lambda s: None) == want
        dfhack.CONFIG_PATH.unlink()
        assert so.config(sleep=lambda s: None) == {}
    finally:
        dfhack.read_config, dfhack.CONFIG_PATH = real, path


@test("the save's memory asked for twice: what the first answer had is not lost with the second")
def _():
    U, a = {"unread": True}, {"fort": "a#1", "text": "a"}

    def ask(*answers):
        b, left = Bridge.__new__(Bridge), list(answers)
        b._load_memory = lambda: left.pop(0)
        return b.load_memory()
    first = {"kinds": {"working": U, "atlas": a}}
    assert ask(first, None) == first
    for second in ({"kinds": {}}, {"kinds": []}, {"legacy": {"fort": "a#1"}}, {"kinds": {"atlas": U}}):
        assert ask(first, second)["kinds"] == first["kinds"], second
    assert ask(first, {"kinds": {"working": a, "atlas": a}})["kinds"] == {"working": a, "atlas": a}


@test("Lua: a save that can't be asked at all is no empty save; one that answers 'nothing' by either way is")
def _():
    lua = shutil.which("texlua") or shutil.which("lua")
    if not lua:
        return print("      (no Lua here)")
    src = (ROOT / "lua/ai-bridge.lua").read_text(encoding="utf-8")
    body = src[src.index("local function cmd_memory(args)"):]
    body = body[:body.index("\nend\n") + 5]
    f = TMP / "memory.lua"       # (texlua knows no -e: it printed the script, "fine" and all, as a file not found)
    f.write_text("""
        in_fort = function() return true end; MEMORY_KINDS = {'working'}; MEMORY_KIND_PREFIX = 'k/'; MEMORY_KEY = 'old'
        OUT_DIR, MEMORY_FROM_SAVE = '/nowhere', 'f'
        local said
        local bad, none = function() error('bad') end, function() end
        dfhack = {filesystem = {mkdir_recursive = none}, persistent = {}}
        json = {encode_file = function(o) said = o end}
        """ + body + """
        local P = dfhack.persistent
        P.getSiteDataString, P.getSiteData = none, none
        assert(cmd_memory({'raw'}).present == false)
        P.getSiteDataString = bad
        assert(cmd_memory({'raw'}).present == false)
        P.getSiteData = bad
        assert(cmd_memory({'raw'}).present and said.kinds.working.unread == true)
        print('fine')""", encoding="utf-8")
    out = subprocess.run([lua, str(f)], capture_output=True, text=True)
    assert out.returncode == 0 and out.stdout.strip() == "fine", out.stdout + out.stderr


@test("the hatch's watcher goes on while the way can't be read, and shuts it afterwards")
def _():
    f = CH.Way()
    f.build()
    f.beast()
    f.do("open")
    assert not f.W.hatch_closed
    way, f.W.way = f.W.way, None
    assert f.env.beat() is True
    f.W.way = way
    f.W.now += 5 * DAY
    assert f.env.beat() is False and f.W.hatch_closed


def bait(rows, m, now, bad=False, **more):
    return T.run(T.state(rows, **({"_errors": {"bait": "x"}} if bad else {}), **more), m, now=now)[0]


@test("bait: one report not read lets no squad at the beast; a longer gap, or its three days over, does")
def _():
    m, t = T.memory(), 100 * DAY
    assert bait([T.ROW], m, t) == [] and bait([], m, t + 100, bad=True) == [] and bait([T.ROW], m, t + 200) == []
    assert len(bait([], m, t + 200 + BL.AGAIN, bad=True)) == 1
    m = T.memory()
    bait([T.ROW], m, t), bait([T.ROW], m, t + 3 * DAY - 10)
    assert len(bait([], m, t + 3 * DAY, bad=True)) == 1
    m, s = T.memory(), T.state([], _errors={"bait": "x"}, others_on_map={"threats": [{"id": 900}]}, date={"year": 0, "tick": 150})
    bait([T.ROW], m, 100)
    m.citizen_killers = {"900": {"tick": 0}}
    assert len(T.run(s, m, now=150)[0]) == 1, "it has killed one of ours"


@test("bait: the report read and the beast not in it: the soldiers go, and are not called back the moment it is told of again")
def _():
    m, t = T.memory(), 100 * DAY
    assert bait([T.ROW], m, t) == [] and len(bait([], m, t + 100)) == 1
    assert len(bait([T.ROW], m, t + 150)) == 1
    assert bait([T.ROW], m, t + 100 + BL.AGAIN) == []


class Proc:
    """An overseer that hangs; `dies`: whether kill() ends it."""
    def __init__(self, dies=True, held=None):
        self.dies, self.killed, self.held = dies, False, held
        self.stdout = self

    def readline(self):
        if self.held:
            self.held.wait(20)
        return ""

    def poll(self):
        return 1 if self.killed and self.dies else None

    def kill(self):
        self.killed = True


@test("a planned save waits when the overseer, or whoever holds its output, was not seen to end; nothing is asked of the game")
def _():
    asked, off = [], []
    rv = type("R", (), {"_dfhack": lambda self: asked.append(1)})()
    fs = type("F", (), {"put_off": lambda self, now, why: off.append(why)})()
    real = keeper.chores, keeper.memory_due, keeper.fresh_due, night_guard.on
    held = threading.Event()
    keeper.chores, keeper.memory_due = lambda: None, lambda: None
    night_guard.on = lambda name: False
    keeper.EXTRAS.update(fresh=fs, reviver=rv)
    try:
        for proc, runs in ((Proc(), False), (Proc(dies=False), True), (Proc(held=held), True)):
            keeper.fresh_due = lambda: {"hours": 3.0, "how": "calm"}
            try:
                keeper.run_once(False, lambda *a, p=proc, **k: p)
                raise AssertionError("not due")
            except keeper.FreshStartDue as due:
                assert bool(due.info.get("still_runs")) is runs
                if runs:
                    assert keeper.do_fresh_start(due.info) is False and "seen to end" in off[-1]
        assert not asked and len(off) == 2
    finally:
        held.set()
        keeper.chores, keeper.memory_due, keeper.fresh_due, night_guard.on = real
        keeper.EXTRAS["reviver"] = None
        keeper.EXTRAS.pop("fresh")


@test("whatever goes wrong while it watches, the overseer is ended with what it started")
def _():
    real, seen = (keeper.chores, keeper.stop_overseer), []

    def bad():
        raise KeyboardInterrupt()
    keeper.chores, keeper.stop_overseer = bad, lambda proc, t: seen.append(proc)
    try:
        keeper.run_once(False, lambda *a, **k: Proc())
        raise AssertionError("not raised")
    except KeyboardInterrupt:
        assert len(seen) == 1
    finally:
        keeper.chores, keeper.stop_overseer = real


@test("a log half rotated is put away at the next line, not after the next 5 MB")
def _():
    d = TMP / "rot"
    d.mkdir()
    was, keeper.LOG = keeper.LOG, d / "unattended.log"
    left, old = d / "unattended.rotating.log", d / "unattended.old.log"
    try:
        left.write_text("five MB")
        keeper.log("a line")
        assert old.read_text() == "five MB" and not left.exists() and "a line" in keeper.LOG.read_text()
        keeper.log("another")
        assert old.read_text() == "five MB" and keeper.LOG.read_text().count("\n") == 2
    finally:
        keeper.LOG = was


@test("the window's first lines from many threads at once start one writer")
def _():
    started, real = [], threading.Thread.start

    def slow(self):
        if getattr(self, "_target", None) and self._target.__name__ == "_write":
            started.append(self)
            time.sleep(0.1)
        real(self)
    c, out, sys.stdout = keeper.Console(), sys.stdout, open(os.devnull, "w")
    threading.Thread.start = slow
    try:
        ts = [threading.Thread(target=c.say, args=("x",)) for _ in range(6)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
    finally:
        threading.Thread.start = real
        sys.stdout = out
    assert len(started) == 1, len(started)


@test("a slab ordered for one long unburied, who then rises: no second order")
def _():
    if not TW.need_lua():
        return
    lua, env, w = TW.lua_world()
    w.citizen(TW.T(lua, {"id": 1, "nm": "Alive"}))
    w.citizen(TW.T(lua, {"id": 4, "nm": "Gone", "dead": True, "hist_figure_id": 204}))
    assert env.engrave_memorials(5, False).ok and len(w.orders) == 1
    w.byid[4].ghost = True
    assert len(env.ghost_scan()) == 0
    for i in list(w.orders.keys()):
        w.orders[i] = None                                  # (cancelled: ordered again)
    assert len(env.ghost_scan()) == 1


@test("what stands in his tomb: remains, which name no unit, end no walk; of several coffins the one that says the most, whatever the order")
def _():
    if not TW.need_lua():
        return
    lua, env, w = TW.lua_world()
    state_of = lua.execute("""return function(env, W, kinds)
        env.df.global.world.buildings.other.ZONE_TOMB = {{assigned_unit_id = 4, contained_buildings = {}}}
        local list = env.df.global.world.buildings.other.ZONE_TOMB[1].contained_buildings
        local strict = {__index = function(_, k) error('Cannot read field ' .. k) end}
        for i, kind in ipairs(kinds) do
            local b = {centerx = i, centery = 1, z = 1, contained_items = {}, getType = function() return 'Coffin' end,
                       getBuildStage = function() return 1 end, getMaxBuildStage = function() return 1 end}
            for what in kind:gmatch('%a+') do
                if what ~= 'empty' then
                    local it = {getType = function() return what == 'remains' and 'REMAINS' or 'CORPSE' end}
                    if what ~= 'remains' then it.unit_id = what == 'own' and 4 or 9 end
                    table.insert(b.contained_items, {use_mode = 0, item = setmetatable(it, strict)})
                end
            end
            W.unreach[i .. ',1,1'] = kind ~= 'own' or nil
            list[i] = b
        end
        return env.tomb_state_of({unit_id = 4, pos = {x = 5, y = 5, z = 1}})
    end""")
    for kinds, want in ((["remains"], ("other", False)), (["own", "empty"], ("own", True)), (["empty", "own"], ("own", True)),
                        (["own", "other"], ("own", True)), (["other", "empty"], ("empty", False)), (["empty", "remains"], ("empty", False)),
                        (["own remains"], ("own", False)), ([], ("none", None))):
        got = state_of(env, w, lua.table_from(kinds))
        got = got if isinstance(got, tuple) else (got, None)
        assert got == want, (kinds, got)


if __name__ == "__main__":
    finish()
