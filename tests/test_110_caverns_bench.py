"""(0.110 5.8, 5.9) The bench's cavern_open and beast_drop (brain/scenario_caverns.py), the facts they read from
lua/ai-feat-drop.lua, and the Drop's effects file. Only a game says whether a beast comes in.

    python tests/test_110_caverns_bench.py
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
import harness  # noqa: E402
from harness import finish, test  # noqa: E402
import scenario_defs as SD  # noqa: E402
import scenario_fake as SF  # noqa: E402
from planner import PLANNER_CONFIG  # noqa: E402


def quiet(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tests" / f"{name}.py")
    mod, real = importlib.util.module_from_spec(spec), harness.test
    harness.test = lambda *_a, **_k: (lambda fn: fn)
    try:
        spec.loader.exec_module(mod)
    finally:
        harness.test = real
    return mod


@test("both scenarios can pass, fail and be void; the Drop's switch is on for its own copy only, the ambush stays off (the bait room is on since 28 Dec)")
def _():
    for name in ("cavern_open", "beast_drop"):
        for how in ("pass", "fail", "void"):
            r = SF.play(name, how, log=lambda *_a: None)
            assert r["outcome"] == how, (name, how, r["reasons"])
    assert SD.SCENARIOS["beast_drop"]["config"]["drop_on"] is True
    assert not any(PLANNER_CONFIG[k] for k in ("drop_on", "ambush_on"))


def judged(name, facts, row=lambda d: {}, dead=None):
    b = {"year": 251, "tick": 3000, "citizens": [1, 2, 3], "soldiers": [], "outside": [], "entrances": [], "staged": []}
    sc = SD.SCENARIOS[name]
    tr = SD.Track(sc, {"units": [900]}, b)
    for i in range(1, sc["days"] * 10 + 1):
        d = i / 10
        tr.update({**b, "tick": 3000 + i * 120, **facts(d),
                   "staged": [{"id": 900, "found": True, "dead": False, "active": True, "reach": False, **row(d)}]})
        got = SD.judge(tr, {"cycles": 5, "errors": 0, "restarts": 0}, final=i == sc["days"] * 10)
        if got:
            return got
    return None


@test("the way's judge: shut late, somebody shut in beyond, unread at the end are no pass")
def _():
    way = lambda **kw: {"cavern_way": {"state": "ready", "shut": True, "beyond": 0, **kw}}      # noqa: E731
    assert judged("cavern_open", lambda d: way(shut=d > 0.5))[0] == "pass"
    assert judged("cavern_open", lambda d: way(shut=d > 1.5))[0] == "fail"
    assert judged("cavern_open", lambda d: way(beyond=2)) == ("fail", ["2 citizen(s) shut in beyond the way with the beast"])
    assert judged("cavern_open", lambda d: way(beyond=None))[0] == "void"
    assert judged("cavern_open", lambda d: {})[0] == "void"
    # (r2) the review's: another way in, a look too late, the last looks unread, the beast gone and the way open again
    assert judged("cavern_open", lambda d: way(), lambda d: {"reach": True})[0] == "fail"
    assert judged("cavern_open", lambda d: way(), lambda d: {"reach": None})[0] == "void"
    assert judged("cavern_open", lambda d: {} if 1 < d < 1.5 else way(shut=d >= 1.5))[0] == "void"
    assert judged("cavern_open", lambda d: way() if d < 5 else {})[0] == "void"
    assert judged("cavern_open", lambda d: way(shut=d < 3), lambda d: {"dead": d > 2})[0] == "pass"


@test("the Drop's judge: only the fall's kill passes; dead of something else or gone is void; never armed, missed or not "
      "come in is a fail, and the reason is told")
def _():
    drop = lambda state="armed", **kw: {"drop": {"state": state, **kw}}      # noqa: E731
    kill = lambda c="CAVEIN": {"beast": 900, "result": "killed", "cause": c}      # noqa: E731
    assert judged("beast_drop", lambda d: drop(fired=kill() if d > 3 else None), lambda d: {"dead": d > 3})[0] == "pass"
    assert judged("beast_drop", lambda d: drop(fired=kill("STRUCK_DOWN") if d > 3 else None), lambda d: {"dead": d > 3})[0] == "void"
    assert judged("beast_drop", lambda d: drop(), lambda d: {"dead": d > 3})[0] == "void"
    assert judged("beast_drop", lambda d: drop(fired=kill(None) if d > 3 else None), lambda d: {"dead": d > 3})[0] == "void"
    got = judged("beast_drop", lambda d: drop("ready", arm_why="2 citizen(s) are in the caverns"))
    assert got[0] == "fail" and "never armed" in got[1][0] and "2 citizen(s)" in got[1][0], got
    assert "never came in" in judged("beast_drop", lambda d: drop())[1][0]
    assert "missed" in judged("beast_drop", lambda d: drop(fired={"beast": 900, "result": "missed"}))[1][0]


@test("the bench's facts of the Drop: 'ready' only with a bait and its hatch shut; who is in the tunnel; the fall's cause")
def _():
    D = quiet("test_106_drop")
    W, lua, beast = D.ready()
    run = lua.eval("""function(W, src, ids)
        local env = setmetatable({reqscript = function() return W.env end,
            df = {unit = {find = function(id) for _, u in ipairs(W.units) do if u.id == id then return {pos = u} end end end}}}, {__index = _G})
        assert(load(src, 'ai-feat-drop', 't', env))()
        return env.bench(ids)
    end""")
    src = (ROOT / "lua" / "ai-feat-drop.lua").read_text(encoding="utf-8")
    bench = lambda: run(W, src, lua.table_from([50]))      # noqa: E731
    r = bench()
    assert r.state == "ready" and list(r.inside.values()) == [], dict(r)
    W["animals"] = False
    assert bench().state == "building" and bench().stage == "bait"
    W["animals"] = True
    W["env"]["GAME"]["death_cause"] = lambda i: "CAVE_IN"
    assert D.do(W, lua, "arm")["ok"]
    assert bench().state == "armed"
    k = W["env"]["parts"](W["store"]["site"])["tunnel"][8]
    beast["x"], beast["y"], beast["z"] = k["x"], k["y"], k["z"]
    assert list(bench().inside.values()) == [50]
    k = W["env"]["parts"](W["store"]["site"])["kill"][1]
    beast["x"], beast["y"], beast["z"] = k["x"], k["y"], k["z"]
    W["pass"](60)
    f = bench().fired
    assert f.result == "killed" and f.cause == "CAVE_IN", dict(f)


@test("effects: the Drop a step further, armed; its kills and misses; nothing read, nothing said")
def _():
    import effects.caverns_drop as E
    b, n = {"drop": {"state": "building", "stage": "dig"}}, {"drop": {"state": "armed", "kills": 1, "misses": 0}}
    assert E.built_on(b, n, {"type": "drop", "step": "build"}, {}) is True
    assert E.built_on(b, b, {"type": "drop", "step": "build"}, {}) is False
    assert E.armed(b, n, {"type": "drop", "step": "arm"}, {}) is True and E.armed(b, {}, {"type": "drop", "step": "arm"}, {}) is None
    assert [m["read"](n) for m in E.MEASURES] == [1, 0] and all(m["read"]({}) is None for m in E.MEASURES)


if __name__ == "__main__":
    finish()
