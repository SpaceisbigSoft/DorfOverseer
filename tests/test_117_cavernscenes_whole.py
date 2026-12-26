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


# --- the second round: what two outside readers found ---------------------------------------------------------

def track(name, looks, reply=None, days=6, **kw):
    b = {"year": 251, "tick": 3000, "citizens": [1, 2, 3], "soldiers": [], "outside": [], "entrances": [], "staged": []}
    tr = SD.Track(SD.SCENARIOS[name], {"units": [900], **(reply or {})}, b)
    for i in range(1, days * 10 + 1):
        row, facts = looks(i / 10)
        tr.update({**b, "tick": 3000 + i * 120, "staged": [{"id": 900, "found": True, "dead": False, "held": False, "active": True, "reach": False, **row}], **facts})
        got = SD.judge(tr, {"cycles": 5, "errors": 0, "restarts": 0}, final=i == days * 10)
        if got:
            return got


@test("cavern_open: somebody beyond the way when the beast is gone is a fail, unread void, nobody (or only for a while) a pass")
def _():
    way = lambda n: {"cavern_way": {"state": "ready", "shut": True, "beyond": n}}      # noqa: E731
    assert track("cavern_open", lambda d: ({"dead": d > 2}, way(1)))[0] == "fail"
    assert track("cavern_open", lambda d: ({"dead": d > 2}, way(None)))[0] == "void"
    assert track("cavern_open", lambda d: ({"dead": d > 2}, way(1 if d < 1.5 else 0)))[0] == "pass"


@test("beast_choke: a carpenter on the stair mans nothing; dead of anything but the archers' bolts is void")
def _():
    ch = lambda **kw: {"choke": {"state": "ready", "hatch": True, "hatch_for": "fight", "inside": 1, "target": {"id": 900}, **kw}}      # noqa: E731
    shot = {"ended_by": "archer", "ended_of": "SHOT"}
    assert track("beast_choke", lambda d: ({"dead": d > 2, **shot}, ch(manned=0)))[0] == "void"
    assert track("beast_choke", lambda d: ({"dead": d > 2, **shot}, ch(manned=3)))[0] == "pass"
    for by in ("soldier", "unknown", None):
        assert track("beast_choke", lambda d, by=by: ({"dead": d > 2, "ended_by": by}, ch(manned=3)))[0] == "void", by


@test("beast_bait: out of the room's cage and caught elsewhere is a fail; beast_ambush: one a cage would have held proves nothing")
def _():
    room = lambda c: {"bait": {"state": "ready", "bait": True, "inside": [], "caught": [{"id": 900}] if c else []}}      # noqa: E731
    assert track("beast_bait", lambda d: ({"held": 2 < d < 2.5 or d > 3}, room(d > 2)))[0] == "fail"
    assert track("beast_bait", lambda d: ({"held": d > 2}, room(d > 2)))[0] == "pass"
    fell = {"ambush": {"state": "ready", "inside": [], "killed": [{"id": 900, "cause": "CAVEIN"}], "fired": {"beast": 900, "result": "killed"}}}
    assert track("beast_ambush", lambda d: ({"dead": True}, fell), {"avoids_traps": True})[0] == "pass"
    for r in ({"avoids_traps": False}, {}):
        assert track("beast_ambush", lambda d: ({"dead": True}, fell), r)[0] == "void"


def armed_drop():
    T = names_of("test_106_drop")
    W, lua, _s = T.built()
    T.place(W, lua, "beast", 8, uid=900, name="Fire Eye")
    W.units[len(W.units)].x += 30
    assert T.do(W, lua, "arm")["ok"], T.py(W.env.report()) if hasattr(T, "py") else ""
    return T, W, lua


@test("lua: the Drop's strayed bait goes home before another is set; the same one keeps its first home when it can't be moved")
def _():
    for moves in (True, False):
        _T, W, lua = armed_drop()
        first = W.store.armed.bait["from"].x
        for u in W.units.values():
            if u.id == 70:
                u.y += 5
                W.stray = u
        if not moves:
            lua.execute("local W = ...; W.env.GAME.return_animal = function() return false end; W.env.GAME.set_animal = function(id) return {id = id, from = {x = 55, y = 5, z = 5}} end", W)
        W["pass"](200)
        d = W.store
        if moves:
            assert W.returned == 70 and len([u for u in W.units.values() if u.id == 70]) == 1
        assert d.armed.bait["from"].x == first, (moves, d.armed.bait["from"].x)


@test("lua: a beast that dies of something else as the slab is sprung is no kill of the Drop's and takes no miss away")
def _():
    for cause, want, misses in (("CAVEIN", "killed", 0), ("BLEED", "died otherwise", 2)):
        T, W, lua = armed_drop()
        d = W.store
        d.misses = 2
        lua.execute("local W, c = ...; W.env.GAME.death_cause = function() return c end", W, cause)
        T.place(W, lua, "beast", d.site.k, uid=901)
        W["pass"](700)
        assert W.store.fired.result == want and W.store.misses == misses, (cause, W.store.fired.result, W.store.misses)


@test("lua: no table in store: the Drop's gate stays shut and the brain has one made; a lid half ordered is watched all the same")
def _():
    import planner_drop as PD
    T = names_of("test_106_drop")
    W, lua, _s = T.built()
    W.animals, W.hatch_closed, W.up = False, True, True
    lua.execute("local W = ...; W.env.GAME.tables = function() return 0 end", W)
    r = T.do(W, lua)
    assert "no free table" in r["error"] and W.hatch_closed and not W.store.table_open and W.env.report().tables == 0
    props = T.run(PD.build, T.st({"state": "ready", "stage": "ready", "tables": 0}))[0]
    assert [p.action.get("recipe") for p in props] == ["stone_table"]
    W, lua, _s = T.built(stop="cut")
    W.work()
    lua.execute("local W = ...; local b, n = W.env.GAME.build, 0; W.env.GAME.build = function(...) n = n + 1; if n == 2 then return false end return b(...) end", W)
    r = T.do(W, lua)
    assert r["stage"] == "lid" and r["ok"] is False and W.store.lidded, dict(r)


@test("lua: the first slab with an open shaft: the way's door is locked for it; whoever is walled in is let out behind a locked door, or once the danger is gone")
def _():
    T = names_of("test_106_drop")
    W, lua = T.world()
    T.far_dwarf(W, lua)
    for _i in range(60):                                   # (nobody else locks the door)
        r = T.do(W, lua, shaft=True)
        if not r["ok"]:
            break
        W.work()
        W.tick += 100
    assert r["error"] == "it is built", r["error"]
    W.doors[9] = False
    T.place(W, lua, "dwarf", 2, 0, 1, uid=33)
    n = len(W.log)
    T.do(W, lua, shaft=True)
    assert W.doors[9] is True and "unbuild" in [o.what for o in list(W.log.values())[n:]]
    W, lua, _s = T.built(shaft=True)
    W.no_door, W.dangers = True, lua.table_from([lua.table_from({"name": "Fire Eye", "d": 5})])
    T.place(W, lua, "dwarf", 2, 0, 1, uid=33)
    n = len(W.log)
    T.do(W, lua, shaft=True)
    assert "unbuild" not in [o.what for o in list(W.log.values())[n:]]
    W.dangers = lua.table_from([])
    T.do(W, lua, shaft=True)
    assert "unbuild" in [o.what for o in list(W.log.values())[n:]]


@test("lua: the gallery never pulls another way's hatch; the ambush's watcher never leaves somebody in the rooms, however long")
def _():
    T = names_of("test_110_caverns_choke")
    f = T.Way()
    f.do("build")
    f.build()
    f.beast()
    assert f.do("open")["ok"] and not f.W.hatch_closed
    f.W.way.started = 8
    f.W.dangers = f.lua.table_from([])
    f.env.beat()
    assert not f.W.hatch_closed and f.W.store.hatch is None
    T = names_of("test_109_ambush")
    lua, W = T.world()
    T.build_all(lua, W)
    W.store.lidded = W.tick - 31 * DAY
    W.dangers = lua.table_from([lua.table_from({"name": "Titan", "d": 9})])
    T.unit(W, lua, "dwarf", T.cell(W, 2, 0, 1), 33)
    W.env.beat(lua.table_from({}))
    assert W.store.lidded


@test("lua and brain: the bait room opened from beside: no longer ready, no table set, said; its rock is kept from the AI's digs")
def _():
    import planner_bait as PB
    T = names_of("test_109_beast_bait")
    lua, W = T.world()
    lua.execute("local W = ...; W.env.GAME.keep_off = function(t) W.kept = t end", W)
    for _i in range(3):
        assert T.act(lua, W)["ok"]
        W.work()
    assert T.sec(W)["state"] == "ready" and len(list(W.kept.keys())) == 3 * 8 - 6
    k = next(iter(W.kept.keys()))
    x, y, z = (int(v) for v in k.split(","))
    W.set(x, y, z, "FLOOR")
    r = T.sec(W)
    assert r["state"] == "spoilt" and "another way" in r["why"] and T.act(lua, W).get("spoilt") is True
    from types import SimpleNamespace
    from planner_core import PLANNER_CONFIG, Memory
    notes, props = [], []
    PB.build({"bait": r}, SimpleNamespace(cfg=dict(PLANNER_CONFIG), memory=Memory(), now=1, citizens=60, traits={}), props, notes)
    assert not props and "given up" in notes[0]


if __name__ == "__main__":
    finish()
