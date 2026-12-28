"""(0.119 night timer) Did DF's own process run slow? A fixed piece of Lua timed in the game once a day (lua_yard), in perf.jsonl beside yard_ms, read by
tools/read_game.py and told in the bench's results. The night of 28 Dec: one fort at 53 ticks a second, and at 99 once its game was closed and
opened again (03:19), while yard_ms went the other way.

    python tests/test_119_ntimer_pace.py
"""

from __future__ import annotations

import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, need_lua, test  # noqa: E402

import perf  # noqa: E402
import read_game as R  # noqa: E402
import scenario_bench as SB  # noqa: E402
import scenario_pace as SP  # noqa: E402

PART = (ROOT / "lua" / "ai-bridge-features.lua").read_text(encoding="utf-8")


def yard_lua():
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(re.search(r"^LUA_YARD_MS, LUA_YARD_MOST.*?^function yard_today.*?^end$", PART, re.M | re.S).group(0))
    # Windows' clock: whole milliseconds; a look at it comes after `took` ms of work
    lua.execute("""function clock_of(took, start) local t, n = start or 0.3, 0
      return function() n = n + 1; t = t + took; LOOKS = n; SPENT = t - (start or 0.3); return math.floor(t) / 1000 end end""")
    return lua


@test("lua: the figure is the time of 100 pieces to a few in a hundred on a clock of whole ms, twice as much on a process at half pace, 4 ms spent at most")
def _():
    need_lua()
    lua = yard_lua()
    g = lua.globals()
    for took in (0.003, 0.005, 0.0094, 0.02):
        for start in (0.0, 0.3, 0.77, 0.99):
            ms = g.lua_yard(g.clock_of(took, start))
            assert abs(ms - took * 100) <= took * 100 * 0.04, (took, start, ms)
            assert g.SPENT <= 3.1, (took, start, g.SPENT)
    assert g.lua_yard(lua.eval("function() return 5 end")) is None and g.LUA_YARD_MOST <= 3000      # (a clock that stands: given up)
    assert g.lua_yard() > 0                                    # (the real one)


@test("lua: measured once a game day and sent till the next; a day it could not be measured is tried again; an older save: anew")
def _():
    need_lua()
    lua = yard_lua()
    g = lua.globals()
    lua.execute("N = 0; lua_yard = function() N = N + 1; if N == 3 then return nil end return N end")
    assert [g.yard_today(t) for t in (2400, 2500, 3599)] == [1, 1, 1] and g.yard_today(3600) == 2 and g.N == 2
    assert g.yard_today(2400) is None and g.yard_today(4800) == 4 and g.yard_today(None) == 4 and g.N == 4
    state = (ROOT / "lua" / "ai-bridge-state.lua").read_text(encoding="utf-8")
    assert "pcall(yard_today, now)" in state and "state.perf.lua_yard_ms =" in state


@test("perf.jsonl: the game's figure beside yard_ms; none from an older bridge: no field")
def _():
    for p, want in (({"total_ms": 5, "sections": {}, "lua_yard_ms": 0.31}, 0.31), ({"total_ms": 5, "sections": {}}, None)):
        m = perf.Meter(write=False, clock=iter(range(0, 100, 10)).__next__)
        m.note("k", 0, 0.0, 0, p)
        row = m.note("k", 1200, 900.0, 2, p)
        assert row.get("lua_yard_ms") == want and "yard_ms" in row and ("lua_yard_ms" in row) is (want is not None), row


def rows(*parts):
    """(ms, how many, the first hour) -> perf rows a minute apart."""
    return [{"time": f"2026-12-28T{h:02d}:{i:02d}:00", "days": 1.0, "ai_ms": 1500.0, "pop": 90, "lua_yard_ms": ms * (1 + 0.01 * (i % 3))}
            for ms, n, h in parts for i in range(n)]


@test("read_game: the process that ran slow is named with its hours, whatever the fort's size; a run before 0.119 has no word")
def _():
    a, w = rows((0.60, 40, 2), (0.31, 40, 4)), rows((0.55, 50, 1))
    q = R.processes({"a": a, "w": w, "short": rows((0.30, 10, 5)), "old": [{"time": "2026-12-28T01:00:00", "days": 1.0, "ai_ms": 5}]})
    assert q["old"] == {} and R.process_words(q["old"]) == ""
    assert [x[:2] for x in q["a"]["slow"]] == [["02:00", "02:39"]] and q["w"]["times"] > 1.7 and not q["short"]["slow"], q
    assert "THE PROCESS RAN SLOW 01:00-01:49" in R.process_words(q["w"]) and "SLOW" not in R.process_words(q["short"])
    assert R.processes({"alone": rows((0.6, 9, 1))})["alone"]["slow"] == []           # (nothing quicker to set it beside)


def res(ms, since="2026-12-28T00:57:00", until="2026-12-28T06:28:00", **more):
    return {"scenario": "found", "outcome": "pass", "reasons": [], "processes": [{"from": since, "to": until, "rows": 50, "lua_yard_ms": ms}], **more}


@test("bench: each process of a run by its own rows; a game reopened at half its time is told against itself")
def _():
    d = Path(tempfile.mkdtemp())
    (d / "forts" / "x").mkdir(parents=True)
    (d / "forts" / "x" / "perf.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows((0.60, 40, 2), (0.31, 40, 4))), encoding="utf-8")
    one = SP.of_process(d, "2026-12-28T01:00:11", "2026-12-28T03:19:00")
    two = SP.of_process(d, "2026-12-28T03:19:26", "2026-12-28T05:14:00")
    assert one["rows"] == 40 and two["rows"] == 40 and one["lua_yard_ms"] > 1.8 * two["lua_yard_ms"], (one, two)
    assert SP.of_process(d, "2026-12-28T05:15:00", "2026-12-28T06:00:00") is None
    said = SP.words("armies", {"processes": [one, two]}, {})
    assert len(said) == 1 and "from 01:00 to 03:19" in said[0] and "1.9 times" in said[0], said


@test("bench: the slot keeps a figure for each process it closes; a run whose rows can't be read is closed all the same")
def _():
    class Proc:
        pid = 1

        def __init__(self):
            self.code = None

        def poll(self):
            return self.code

        def kill(self):
            self.code = 1

        def wait(self, _s):
            return 1

    d = Path(tempfile.mkdtemp())
    s = SB.Slot.__new__(SB.Slot)
    s.info, s.rundir, s.pids, s.exe = {}, d, lambda: [], str(d / "df")
    seen, was = [], SP.of_process
    try:
        SP.of_process = lambda rd, a, b: seen.append(a) or {"from": a, "to": b, "rows": 9, "lua_yard_ms": 0.3}
        for at in (1000, 9000):
            s.proc, s.launched_at = Proc(), at
            s.close()
            s.close()                                        # (closed twice: one figure)
        assert len(s.info["processes"]) == 2 and s.info["game_closed"] is True, s.info

        def broken(*_a):
            raise OSError("gone")
        SP.of_process = broken
        s.proc, s.launched_at = Proc(), 20000
        s.close()
        assert s.info["game_closed"] is True and len(s.info["processes"]) == 2 and "gone" in s.info["processes_unread"]
    finally:
        SP.of_process = was


@test("bench: a run's result tells it was slow beside the night's other games (a folder a game); alike, alone or unknown: no word; the verdict stays")
def _():
    d = Path(tempfile.mkdtemp())
    for name, r in (("choke", res(0.31)), ("odd", {"processes": "?"}), ("many", [1, 2])):
        (d / name).mkdir()
        (d / name / f"{name}.json").write_text(json.dumps(r), encoding="utf-8")
    (d / "choke" / "broken.json").write_text("{", encoding="utf-8")
    (d / "4years").mkdir()
    out = d / "4years" / "4years.json"
    r = res(0.58)
    assert SB.finish(r, out) == SB.EXIT["pass"]
    kept = json.loads(out.read_text(encoding="utf-8"))
    assert kept["outcome"] == "pass" and kept["reasons"] == [] and len(kept["slow_process"]) == 1, kept
    assert "1.9 times" in kept["slow_process"][0] and "in choke" in kept["slow_process"][0], kept
    for other in (res(0.33), {"scenario": "found", "outcome": "pass", "reasons": []}):
        assert SP.tell(other, out) == [] and "slow_process" not in other
    lone = Path(tempfile.mkdtemp()) / "a" / "a.json"
    lone.parent.mkdir()
    assert SP.tell(res(0.9), lone) == []


@test("bench: a batch says at its end which of its games was slow, the first ones too")
def _():
    d = Path(tempfile.mkdtemp())
    rows_ = []
    for i, ms in enumerate((0.60, 0.31, None)):
        f = d / f"{i}.json"
        f.write_text(json.dumps(res(ms) if ms else {"scenario": "found", "outcome": "void", "reasons": ["x"]}), encoding="utf-8")
        rows_.append(SB.result_row("found", {"slot_dir": "s", "save": "v"}, f))
    SB.batch_end(rows_, d, {}, "scenario")
    b = json.loads((d / "batch.json").read_text(encoding="utf-8"))
    assert len(b["slow_process"]) == 1 and b["slow_process"][0].startswith("1 found: THE GAME'S PROCESS ran slow"), b.get("slow_process")


if __name__ == "__main__":
    sys.exit(finish())
