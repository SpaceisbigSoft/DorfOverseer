"""(0.116b beast) `beast_cavern` failed twice in the seventh game (26 Dec 2026): "1 civilian(s) still beyond with it", then 2.
The way was shut from the staging on, nobody had been beyond on day 2.5, the AI's own count beyond the way was 0. The bench
called everybody "beyond" who was not outside and not on the gates' map: under a tree, in a tunnel dug since that map too.

    python tests/test_116b_beast_beyond.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
from test_106_scenario import lua_world, track  # noqa: E402

import scenario_defs as SD  # noqa: E402

DAY = 1200


def world(group=1, **des):
    """Citizen 3 (x 13) off the gates' map, not outside, on ground with these flags and this walk area."""
    ask, w, env, _back = lua_world()
    env["load"]("""local env, src = ...
        local m = setmetatable({}, {__index = env})
        assert(load(src, 'ai-scenario-beyond', 't', m))()
        local real = env.reqscript
        env.reqscript = function(n) if n == 'ai-scenario-beyond' then return m end return real(n) end
        """, "t", "t", env)(env, (ROOT / "lua/ai-scenario-beyond.lua").read_text(encoding="utf-8"))
    w.G.GATES.inside[13] = None
    env.dfhack.maps.getTileFlags = lambda x, *a: _table(env, outside=x >= 50, **(des if x == 13 else {}))
    env.dfhack.maps.getWalkableGroup = lambda p: group if p.x == 13 else 2 if p.x >= 50 else 1
    return ask("watch")


def _table(env, **kw):
    t = env["load"]("return {}", "t", "t", env)()
    for k, v in kw.items():
        t[k] = v
    return t


def ids(f):
    b = f["beyond"]
    return sorted(b) if isinstance(b, list) else []


@test("under a tree's crown (DF: not outside, not subterranean): the surface, nobody beyond")
def _():
    need_lua()
    f = world(subterranean=False)
    assert ids(f) == [] and f["beyond_who"][0]["kind"] == "surface", f


@test("in a tunnel dug since the gates' last look, on the fort's own walk area (or on the very tile being dug): nobody beyond")
def _():
    need_lua()
    for group in (1, 0):
        f = world(group=group, subterranean=True)
        assert ids(f) == [] and f["beyond_who"][0]["kind"] == "dug", (group, f)


@test("on a cavern's ground, whatever its walk area, and below on another area than the fort's: beyond, and told who and where")
def _():
    need_lua()
    for group, des, kind in ((1, {"feature_global": True}, "cavern"), (7, {"feature_global": True}, "cavern"), (7, {}, "cut_off")):
        f = world(group=group, subterranean=True, **des)
        r = f["beyond_who"][0]
        assert ids(f) == [3] and (r["id"], r["kind"], r["x"]) == (3, kind, 13) and "3" in r["name"], (group, des, f)


@test("the walk area unread: counted, never taken for safe")
def _():
    need_lua()
    f = world(group=None, subterranean=True)
    assert ids(f) == [3] and f["beyond_who"][0]["kind"] == "unread", f


def judged(beyond, who):
    tr, b = track("beast_cavern")
    tr.staged_reply["beside"] = ["Alu, Forgotten Beast"]
    now = {**b, "beyond": beyond, "beyond_who": who, "staged": [{"id": tr.staged[0], "found": True, "dead": False, "reach": False}]}
    tr._gates(now, tr.start + DAY)
    tr.last, tr.now = now, tr.start + 12 * DAY
    tr.about = tr.shut_out = 12 * DAY
    for k in ("in_reach", "alarm"):
        tr.steps.pop(k, None)
    return SD._threat(tr, tr.rule, True), tr


@test("the verdict: the seventh game's fort with one under a tree passes; one on the cavern's floor fails, named, with place and job")
def _():
    row = {"id": 2, "name": "Urist, Miner", "x": 120, "y": 149, "z": 137, "job": "Dig"}
    (out, why), tr = judged([], [{**row, "kind": "surface"}])
    assert out == "pass" and "Alu" in why[0], (out, why)
    assert any("surface" in e["what"] for e in tr.timeline), tr.timeline
    (out, why), tr = judged([2], [{**row, "kind": "cavern"}])
    assert out == "fail" and why == ["1 civilian(s) still beyond with it: Urist, Miner at x120 y149 z137 (cavern), job Dig"], why
    (out, why), _t = judged([2], None)
    assert out == "fail" and why == ["1 civilian(s) still beyond with it"], why


if __name__ == "__main__":
    finish()
