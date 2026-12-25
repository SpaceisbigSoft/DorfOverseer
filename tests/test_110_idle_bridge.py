"""(0.110 4.8) The honest bridge: every write numbered and marked with its version (bridge.py, lua/ai-action-book.lua).

    python tests/test_110_idle_bridge.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

import bridge as BR  # noqa: E402
from bridge import Bridge, BridgeError  # noqa: E402
from dfhack import GameNotRunning, NoAnswer  # noqa: E402
from expected_bridge import EXPECTED_BRIDGE_VERSION as VERSION  # noqa: E402
from planner_core import PLANNER_CONFIG  # noqa: E402
import features  # noqa: E402

features.load()


class Game:
    """The game behind dfhack-run, with the book of the Lua side; `lose`: what goes wrong per call."""
    timeout_s = 10.0

    def __init__(self, numbers=200, lose=()):
        self.numbers, self.lose = numbers, list(lose)
        self.sent, self.ran, self.book = [], [], {}

    def run_json(self, script, cmd, *rest, timeout=None):
        if cmd == "version":
            v = {"ok": True, "protocol": 1, "commands": ["act", "batch"]}
            return dict(v, numbers=self.numbers) if self.numbers else v
        self.sent.append((cmd, rest[0]))
        bad = self.lose.pop(0) if self.lose else None
        if bad == "down":
            raise GameNotRunning("closed")
        if bad == "never":
            raise NoAnswer("no answer")
        a = json.loads(rest[0])
        got = [self.run(x) for x in a] if cmd == "batch" else self.run(a)
        if bad == "late":                   # it ran, its answer was lost
            raise NoAnswer("no answer")
        if bad == "garbled":
            return {"ok": True, "results": []}
        if bad == "unreadable":
            raise ValueError("half a line")
        return {"ok": True, "results": got, "times": [], "ms": 1} if cmd == "batch" else got

    def run(self, a):
        n = a.get("_n")
        if n is not None and n in self.book:
            return self.book[n]
        self.ran.append(a["type"])
        r = {"ok": True, "action": a["type"], "id": len(self.ran)}
        if n is not None:
            self.book[n] = r
        return r


def bridge(**kw):
    g = Game(**kw)
    b = Bridge(g)
    b.handshake()
    return b, g


@test("each write has a number of its own and the version; the caller's action is left as it was")
def _():
    b, g = bridge()
    a = {"type": "work_order", "amount": 3}
    b.act(a)
    b.act(a)
    one, two = (json.loads(t) for _, t in g.sent)
    assert a == {"type": "work_order", "amount": 3}
    assert one["_v"] == two["_v"] == VERSION and one["_n"] != two["_n"] and one["amount"] == 3


@test("an answer lost: asked once more, run once, and the answer comes back (before: an error, and nobody knew)")
def _():
    for how in ("late", "never", "unreadable"):
        b, g = bridge(lose=[how])
        assert b.act({"type": "work_order"})["id"] == 1 and g.ran == ["work_order"], how
        assert len(g.sent) == 2 and g.sent[0] == g.sent[1]


@test("no answer twice: the error, as before, and no second try for a minute; a closed game is not asked twice")
def _():
    b, g = bridge(lose=["never"] * 3)
    for want in (2, 3):
        try:
            b.act({"type": "work_order"})
            raise AssertionError("no error")
        except NoAnswer:
            assert len(g.sent) == want, (want, g.sent)
    b, g = bridge(lose=["down"])
    try:
        b.act({"type": "x"})
        raise AssertionError("no error")
    except GameNotRunning:
        assert len(g.sent) == 1


@test("a batch whose answer is lost or garbled, with a real action in it: every one runs once, every caller hears")
def _():
    for how in ("late", "never", "garbled", "unreadable"):
        b, g = bridge(lose=[how])
        heard = []
        b.defer({"type": "report_status"}, lambda r, e: heard.append((r, e)))
        r = b.act({"type": "work_order"})
        assert g.ran == ["report_status", "work_order"] and r["id"] == 2, (how, g.ran)
        assert heard and heard[0][1] is None and heard[0][0]["id"] == 1, how


@test("an older bridge, or the switch off: sent as before, bare, and never twice")
def _():
    b, g = bridge(numbers=None, lose=["late"])
    try:
        b.act({"type": "work_order"})
        raise AssertionError("no error")
    except NoAnswer:
        assert g.sent == [("act", '{"type":"work_order"}')]
    PLANNER_CONFIG["safety_honest_bridge_on"] = False
    try:
        b, g = bridge()
        b.act({"type": "work_order"})
        assert g.sent == [("act", '{"type":"work_order"}')]
    finally:
        PLANNER_CONFIG["safety_honest_bridge_on"] = True


@test("the cut into calls counts the numbers in: no batch over the command line's length")
def _():
    b, g = bridge()
    for i in range(20):
        b.defer({"type": "note", "text": "x" * 1150, "i": i}, None)
    b.flush()
    assert len(g.sent) > 1 and all(len(t) <= BR.BATCH_MAX_CHARS and BR.cmdline_len(t) <= BR.BATCH_MAX_CMDLINE for _, t in g.sent)
    assert len(g.ran) == 20


@test("the log's act lines stay as they were (the readers of the night's logs)")
def _():
    b, g = bridge()
    lines = []
    b._log_act = lambda p, r, ms: lines.append(p)
    b.defer({"type": "report_status"}, None)
    b.act({"type": "work_order"})
    b.act({"type": "tool"})
    assert lines == ['{"type":"report_status"}', '{"type":"work_order"}', '{"type":"tool"}'], lines


def book():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    env = lua.execute("local src = ... local env = setmetatable({}, {__index = _G}) assert(load(src, 'book', 't', env))() return env",
                      (ROOT / "lua" / "ai-action-book.lua").read_text(encoding="utf-8"))
    ran = []

    def run(a):
        ran.append((a["type"], a["_n"], a["_v"]))
        if a["type"] == "boom":
            raise RuntimeError("kaboom")
        return lua.table_from({"ok": a["type"] not in ("no", "wait"), "rejected": a["type"] in ("no", "wait"),
                               "waiting": a["type"] == "wait", "id": len(ran)})
    return lua, env, ran, lambda **a: env.once(lua.table_from(a), run, "2")


@test("Lua: a number runs once, its answer is kept; the handler sees neither mark; one that broke off is not run again")
def _():
    lua, env, ran, once = book()
    a, b, c = once(type="x", _n="r-1", _v="2"), once(type="x", _n="r-1", _v="2"), once(type="x", _n="r-2", _v="2")
    assert (a.id, b.id, c.id) == (1, 1, 2) and b.again and not c.again and ran[0] == ("x", None, None)
    once(type="boom", _n="r-3", _v="2")
    r = once(type="boom", _n="r-3", _v="2")
    assert r.ok is False and "kaboom" in r.error and len(ran) == 3


@test("Lua: another version's write is not run, but for what restarts the game; a bare one runs as ever")
def _():
    lua, env, ran, once = book()
    r = once(type="work_order", _n="r-1", _v="1")
    assert r.ok is False and r.rejected and r.other_version and "restarted" in r.error and not ran
    for t in ("unpause", "save_game", "quiet_announcements", "close_world"):
        assert once(type=t, _n="k-" + t, _v="1").ok, t
    assert once(type="work_order").ok and len(ran) == 5


@test("Lua: the book stays short; the counts tell a refusal from a wait")
def _():
    lua, env, ran, once = book()
    for i in range(500):
        once(type="x", _n=f"r-{i}", _v="2")
    assert len(list(env.BOOK.keys())) == env.KEPT == len(list(env.ORDER.keys()))
    for i, t in enumerate(("no", "no", "wait", "boom")):
        once(type=t, _n=f"q-{i}", _v="2")
    r = env.report()
    assert (r.asked, r.refused, r.waits, r.failed) == (504, 2, 1, 1) and r.top[1].type == "no"


@test("Lua: the hub: act and batch go through the book, `version` says so")
def _():
    hub = (ROOT / "lua" / "ai-bridge.lua").read_text(encoding="utf-8")
    assert "xpcall(run_numbered, debug.traceback, action)" in hub and "return run_numbered(action)" in hub
    assert "numbers = tonumber(" in hub and "'ai-action-book'" in hub


if __name__ == "__main__":
    finish()
