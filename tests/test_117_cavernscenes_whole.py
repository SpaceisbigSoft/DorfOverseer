"""(0.117) The scenes hardly a game has played, traced from start to verdict: cavern_open, beast_choke, beast_drop, beast_bait,
beast_ambush. What would have voided them, or judged them wrongly, on fort B as the seventh game left it.

    python tests/test_117_cavernscenes_whole.py
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
import harness  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402
import scenario_bench as SB  # noqa: E402
import scenario_defs as SD  # noqa: E402
import scenario_fake as SF  # noqa: E402
import scenario_gauntlet as SG  # noqa: E402
import scenario_switches as SW  # noqa: E402

DAY = 1200


def names_of(name):
    """A test file's names, its tests not run."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, ROOT / "tests" / f"{name}.py")
    mod, real = importlib.util.module_from_spec(spec), harness.test
    harness.test = lambda *_a, **_k: (lambda fn: fn)
    try:
        spec.loader.exec_module(mod)
    finally:
        harness.test = real
    return mod


HURRY = r"""
local src, mods = ...
local env = setmetatable({dfhack = {}}, {__index = _G})
env.reqscript = function(n) return mods[n] or error('no ' .. n) end
assert(load(src, 'ai-scenario-hurry', 't', env))()
return env
"""


def hurry(lua, **mods):
    src = (ROOT / "lua" / "ai-scenario-hurry.lua").read_text(encoding="utf-8")
    return lua.execute(HURRY, src, lua.table_from({k.replace("_", "-"): v for k, v in mods.items()}))


def covered(env, what, orders):
    got = set(env.tiles(what).keys())
    want = {f"{o.x},{o.y},{o.z}" for o in orders}
    assert want and want <= got, (what, sorted(want - got))


@test("hurry: every tile the AI orders at the ambush and the bait room, step by step to the end, is one the scene hurries on, the lever too")
def _():
    need_lua()
    T = names_of("test_109_ambush")
    lua, W = T.world()
    env = hurry(lua, ai_ambush=W.env, ai_drop=W.drop)
    assert not list(env.tiles("ambush").keys())
    stages = []
    for _i in range(60):
        r = T.act(lua, W)
        if r["stage"] == "ready":
            break
        stages.append(r["stage"])
        if len(W.orders):
            covered(env, "ambush", W.orders.values())
        W.work()
        W.tick += 100
    assert {"pit", "lever", "bait", "lid"} <= set(stages), stages
    T = names_of("test_109_beast_bait")
    lua, W = T.world()
    env = hurry(lua, ai_bait=W.env)
    assert T.act(lua, W)["ok"]
    covered(env, "bait", W.orders.values())
    W.work()
    T.act(lua, W)
    assert {k for k in W.bld.keys()} <= set(env.tiles("bait").keys()) and len(list(W.bld.keys())) == 4


@test("a cavern beast that walked into the dark is put back: DFHack moves no unit from or to a tile nobody has seen; the tile stays unseen")
def _():
    T = names_of("test_1071_beast")
    L, W, u = T.world()
    L.execute(r"""
        local W, env = ...
        W.dark = {hidden = true}
        env.dfhack.maps = {getTileFlags = function(x) return x == 4 and W.dark or {hidden = false} end}
        local go = env.dfhack.units.teleport
        env.dfhack.units.teleport = function(unit, p)          -- (library/modules/Units.cpp, 53.17-r1)
            if env.dfhack.maps.getTileFlags(unit.pos.x).hidden or env.dfhack.maps.getTileFlags(p.x).hidden then return false end
            return go(unit, p)
        end""", W, W.S)
    T.stay(L, W)
    u.pos.x = 4
    W.go(10)
    r = W.S.facts(900)
    assert u.pos.x == 40 and r.tries == 1 and W.dark.hidden is True, (u.pos.x, r.tries)


@test("the way counts as shut while its hatch alone is open and its drawbridge up (the gallery, the Drop's builders); no place: refused, and for how long")
def _():
    T = names_of("test_110_caverns_open")
    f = T.Fort(lag=0)
    assert f.play(200, T.READY) is not None, f.log[-5:]
    f.report()
    bench = f.W.mods["ai-cavern-open"].bench
    d = f.W.site[T.SITE]
    assert T.py(bench())["shut"] is True
    f.W.env.reqscript("ai-gates").pull_instant(d.lever_id)         # the hatch alone
    f.groups = None
    got = T.py(bench())
    assert got == {"state": "ready", "shut": True, "beyond": 0}, got
    f.W.env.reqscript("ai-gates").pull_instant(d.bridge_lever_id)
    f.groups = None
    assert T.py(bench())["shut"] is False
    f.W.site[T.SITE] = f.lua.table_from({"refused": f.lua.table_from({"why": "all rock is wet", "tick": f.W.now - 2 * DAY})})
    assert T.py(bench()) == {"state": "refused", "why": "all rock is wet", "retry_ticks": 26 * DAY}


def told(name, facts, **slot):
    """One run on made-up facts: (result, slot)."""
    s = SF.FakeSlot(name, "pass", slot)
    real = s.watch
    s.watch = lambda: {**real(), **facts(s)}
    r = SB.Play(s, name, None, None, clock=s.clock, sleep=s.sleep, log=lambda *_a: None).run()
    return r, s


@test("no place for it: void in the first day, not after the whole wait; one refused before the scene is looked for again if its days allow")
def _():
    no = lambda s: {"cavern_way": {"state": "refused", "why": "all rock is wet", "retry_ticks": 28 * DAY - (s.abs() - s.zero)}}      # noqa: E731
    for name in ("cavern_open", "beast_choke", "beast_drop"):
        r, s = told(name, no, room=None)
        assert r["outcome"] == "void" and "no place for the cavern_way" in r["reasons"][0] and (s.abs() - s.zero) / DAY < 2, (name, r["reasons"])
    for name, key in (("beast_bait", "bait"), ("beast_ambush", "ambush"), ("beast_drop", "drop")):
        r, s = told(name, lambda s, k=key: {k: {"state": "refused", "why": "wet", "retry_ticks": 28 * DAY - (s.abs() - s.zero)}})
        assert r["outcome"] == "void" and f"no place for the {key}" in r["reasons"][0], (name, r["reasons"])
    when = SD.SCENARIOS["beast_ambush"]["when"]
    assert not SB.no_place({"ambush": {"state": "refused", "retry_ticks": 5 * DAY}}, when, 0)
    assert not SB.no_place({"ambush": {"state": "building"}}, when, 0) and not SB.no_place({}, when, 0)


@test("the gallery and the Drop never share a game, nor the bait room and the ambush; the caverns' and the pits' may")
def _():
    for bad in (["beast_choke", "beast_drop"], ["beast_bait", "beast_ambush"]):
        try:
            SG.checked(bad)
            raise AssertionError(bad)
        except ValueError as e:
            assert "can't share a game" in str(e)
    assert SG.checked(["cavern_open", "beast_choke", "beast_bait"]) and SG.checked(["beast_drop", "beast_ambush"])


@test("a gauntlet hurries on the caverns' works and the pits too while it waits for the first of them")
def _():
    slot = SF.LongFake()
    asked = []
    real = slot.ask

    def ask(op, **q):
        if op == "hurry":
            asked.append((q["args"]["what"], len(slot.begun)))
        r = real(op, **q)
        if op == "watch":
            up = (slot.abs() - slot.zero) / DAY > 4
            for k in ("cavern_way", "choke", "bait"):
                r[k] = {**(r.get(k) or {}), "state": "ready" if up else "building"}
        return r
    slot.ask = ask
    g = SG.Gauntlet(SB, slot, names=["cavern_open", "beast_choke", "beast_bait"], repeat=False, clock=slot.clock, sleep=slot.sleep, log=lambda *_a: None)
    g.run()
    assert {w for w, begun in asked if begun == 0} == {"way", "choke", "bait"}, asked[:8]


@test("the squads stay in while a beast is to go for the bait: the scene's word on the Rules tab, in its own overseer alone; an unknown one is refused")
def _():
    import digest
    from planner_core import PLANNER_CONFIG, player_rules
    for name in ("beast_bait", "beast_ambush"):
        assert not SW.unknown([], [], SD.SCENARIOS[name]["config"]), name
        cfg, real = dict(PLANNER_CONFIG), digest._normalize
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / SB.RUN_CONFIG).write_text(json.dumps(SD.SCENARIOS[name]["config"]))
            try:
                SB.run_config(tmp, cfg)
                s = digest.normalize({"settings": {"attack_policy": "all"}})
                assert player_rules(s)["attack_policy"] == "never" and not any(k.startswith("rules.") for k in cfg)
            finally:
                digest._normalize = real
        assert player_rules(digest.normalize({"settings": {"attack_policy": "all"}}))["attack_policy"] == "all"
    assert SW.unknown([], [], {"rules.atack": "never"}) == ["rules.atack"]


@test("brain: a uniform asked for the crossbows keeps them not from the gallery, nor a squad from its post at the Drop; an order does")
def _():
    from planner_core import Proposal
    T = names_of("test_110_caverns_choke")
    uniform = Proposal("uniform", {"type": "set_uniform", "squad_id": 4, "kind": "metal"}, "", 3)
    order = Proposal("squad_attack", {"type": "squad_orders", "squad_id": 4, "kill": [1]}, "", 1)
    s = T.fort({**T.BEAST, "hatch": True, "hatch_for": "fight", "asked_ticks": 0})
    assert [r for r, _a in T.ask(s, before=[uniform])] == ["uniform", "caverns_choke_post"]
    assert "caverns_choke_post" not in [r for r, _a in T.ask(s, before=[order])]
    D = names_of("test_106_drop")
    import planner_drop as PD
    squad = {"id": 4, "name": "Axes", "members": 6, "power": {"armed": 6, "in_hand": 6, "power": 50}}
    s = D.st({"state": "armed", "watch": {"near": 9}, "post": {"x": 1, "y": 2, "z": 3}}, military={"squads": [squad]})
    assert [p.rule for p in D.run(PD.ambush, s, [uniform])[0]] == ["uniform", "drop_ambush"]
    assert [p.rule for p in D.run(PD.ambush, s, [order])[0]] == ["squad_attack"]


@test("the Drop built, its builders' hatch still open: let down now (the scene waited three days for it); with a beast below: not asked")
def _():
    import planner_drop as PD
    D = names_of("test_106_drop")
    d = {"state": "ready", "stage": "ready", "bait": "animal", "hatch_open": True}
    assert [p.action["step"] for p in D.run(PD.build, D.st(d))[0]] == ["build"]
    assert not D.run(PD.build, D.st({**d, "hatch_open": False}))[0] and not D.run(PD.build, D.st({**d, "beast": {"id": 9}}))[0]


if __name__ == "__main__":
    finish()
