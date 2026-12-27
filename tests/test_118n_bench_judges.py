"""(0.118, the bench read once more by Codex and Gemini) One test for each finding mended.

    python tests/test_118n_bench_judges.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
from harness import finish, need_lua, test  # noqa: E402
from test_110_gauntlet_lua import borrow  # noqa: E402

import scenario_archers as SA  # noqa: E402
import scenario_defs as SD  # noqa: E402
import scenario_thrower as ST  # noqa: E402
import scenario_waited as SW  # noqa: E402

DAY = 1200


def judged(kinds, name, scene, day, final=False, start=10_000):
    tr = SD.Track(SD.SCENARIOS[name], {"units": [], "what": "x", "year": 0, "tick": 1}, {"year": 0, "tick": 1, "citizens": []})
    tr.start, tr.now, tr.last = start, start + int(day * DAY), {"scene": {"op": "x", "scene": scene}}
    return kinds[tr.rule["kind"]](tr, tr.rule, final)


def staged(rule="function() return false end", entries=None):
    need_lua()
    T = borrow("test_118o_thrower_chain")
    W = T["world"](rule)
    W.man()
    if entries:
        W.TH.GAME.squads = W.L.eval("function(l) return function() return {{ammo = {ammunition = l}}} end end")(W.L.table_from(entries))
    assert W.S.stage(W.L.table_from({}), False, W.T).ok
    return W


def n(W, v):
    return W.L.eval("function(t) return #t end")(v)            # (a drawn DF vector's own length)


def until(W, phase):
    while W.run.scene.phase != phase:
        W.play(0.25)


@test("(lua) thrower: ended while its stacks are claimed: none of them is left on the squad's list, and its wish is as it was")
def _():
    W = staged()
    until(W, "claimed")
    assert n(W, W.entry.assigned) == 4 and W.entry.amount == 600
    W.run.unmake()
    assert n(W, W.entry.assigned) == 0 and W.entry.amount == 500, (n(W, W.entry.assigned), W.entry.amount)
    assert n(W, W.lists.items_assigned.AMMO) == 0 and n(W, W.lists.items_unassigned.AMMO) == 4


@test("(lua) thrower: a claimed stack on a job that was dropped is none that was loaded; on the job that brought it, it is")
def _():
    for dropped in (True, False):
        W = staged("function(it, claimed) return GO and it.id == GO end")
        until(W, "claimed")
        it = W.S.GAME.item(W.run.ids[1])
        W.b.jobs[1]["items"] = W.L.table_from([W.L.table_from({"item": it})])
        W.fn(W.run, W.run.scene)
        assert not W.run.scene.took_claimed, "nothing is loaded yet"
        if dropped:
            W.b.jobs = W.L.table_from([])
            until(W, "freed")
        W.L.globals().GO = it.id
        W.play(0.1)
        s = W.run.scene
        assert s.loaded_at and bool(s.took_claimed) is not dropped, (dropped, s.by, s.took_claimed)


@test("(lua) thrower: the claim goes to an entry that takes iron bolts; with none left the scene plays on")
def _():
    from lupa.lua53 import LuaRuntime  # noqa: F401
    W = staged()
    wood, iron = (W.L.table_from({"assigned": W.vec(), "amount": 10}) for _ in range(2))
    one = W.L.table_from([W.L.table_from({"ammo": W.L.table_from({"ammunition": W.L.table_from([wood, iron])})})])
    W.TH.GAME.squads = W.L.eval("function(l) return function() return l end end")(one)
    W.S.GAME.fits = W.L.eval("function(e) return function(_, a) return rawequal(a, e) end end")(iron)
    until(W, "claimed")
    assert (n(W, wood.assigned), n(W, iron.assigned)) == (0, 4)
    W = staged()
    W.TH.GAME.squads = W.L.eval("function() return {} end")
    W.play(11)
    assert W.run.scene.over


@test("thrower: its job first is the cause only if a job was put first; bolts claimed again show nothing")
def _():
    W = staged("function(it, claimed, job) return job.flags.do_now == true end")
    until(W, "first")
    W.play(0.1)
    s = W.run.scene
    assert s.by == "first" and s.put_first and "hands are the cause" in ST.cause(dict(s.items())), dict(s.items())
    assert "not shown" in ST.cause({"by": "first", "phases": {}})
    ph = {"claimed": {"looks": 9, "lying": 9}, "freed": {}}
    assert "the claim is the cause" in ST.cause({"by": "freed", "phases": ph})
    assert "not shown" in ST.cause({"by": "freed", "phases": {**ph, "freed": {"claimed_again": True}}})
    out, why = judged(ST.KINDS, "thrower", {"over": 20_000, "phases": {}}, 11, True)
    assert out == "fail" and "no job of its" in why[0], why


@test("archers: few bolts gone but the points of many shot: the fort made some meanwhile, so nothing is known: void, no fail")
def _():
    s = {"men": 10, "men_now": 10, "list0": 830, "soft0": 900, "soft": 700, "xp0": 3000.0, "looks": 360, "shooting": 700, "shoot_most": 4}
    enough = SD.SCENARIOS["archers"]["rule"]["used_min"] * SA.POINTS_A_BOLT
    assert judged(SA.KINDS, "archers", dict(s, xp=3000.0 + enough), 30, True)[0] == "void"
    out, why = judged(SA.KINDS, "archers", dict(s, xp=3000.0 + enough / 4), 30, True)
    assert out == "fail" and "few shot" in why[0], why


@test("(lua) two stairs off the list at one look, one done and one given up: not known whose is whose: void")
def _():
    need_lua()
    import test_118_scenes2_waited as W
    o = W.orchard()
    assert o.X.stage("tree_up").ok
    d = {"done": 0, "given_up": 0, "list": [1, 7]}
    o.S.report = lambda: o.t({"done": d["done"], "given_up": d["given_up"], "list": o.t({i + 1: o.t({"unit_id": u, "begun": 1}) for i, u in enumerate(d["list"])})})
    s = o.X.run.scene
    for kw in ({}, {"list": [], "done": 1, "given_up": 1}):
        d.update(kw)
        o.G.advance(25)
        o.X.look()
    assert s.unsure and (s.stairs, s.given_up) == (0, 0), W.py(s)
    assert judged(SW.KINDS, "tree_stair", {"unsure": True, "stairs": 0, "given_up": 0, "down_at": 11_000}, 5)[0] == "void"


@test("(lua) an archer inside who strikes down one beside him over the fort's edge: no shot from a post")
def _():
    need_lua()
    GL = borrow("test_110_gauntlet_lua")
    g = GL["Game"](8)
    W = g.W
    g.men[5].military.squad_id = 1
    W.armed[6] = "bow"
    x = g.men[5].pos.x
    W.T.gates = g.lua.eval("""function() return {key = function(x) return x end,
        GATES = {scanned = true, inside = {[9]=1,[10]=1,[11]=1,[12]=1,[13]=1,[14]=1,[15]=1,[16]=1}, entrances = {}}} end""")
    inside = set(range(9, 17))
    beside = next(p for p in (x - 1, x + 1) if p not in inside) if {x - 1, x + 1} - inside else None
    if beside is None:                       # (he stands at the edge)
        g.men[5].pos.x, beside = 16, 17
    cause = {n: i for i, n in enumerate(GL["TYPES"]["death_type"]["v"])}
    for i, p in enumerate((beside, 60)):
        W.unit(950 + i, p).counters.death_id = i
        W.incidents[i] = g.to({"death_cause": cause["BLEED"], "criminal": 6})
        W.dead[950 + i] = True
    W.start(g.to([950, 951]))
    W.run(100)
    assert g.how()["credit"] == {"field": 1, "post": 1}, g.how()


@test("(lua) hurry: the parts are laid at the feet of somebody inside the fort's own walk, nowhere else")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    L = LuaRuntime(unpack_returned_tuples=True)
    src = (ROOT / "lua" / "ai-scenario-hurry.lua").read_text(encoding="utf-8")
    fn = src[src.index("function GAME.lay("):src.index("function supply(")]
    lay = L.execute("""GAME, AT = {}, {}
        df = {item_type = {CAGE = 1}}
        FOLK = {{pos = 2}, {pos = 1}}
        dfhack = {matinfo = {find = function() return {type = 0, index = 0} end},
                  units = {getCitizens = function() return FOLK end, isAdult = function() return true end},
                  items = {createItem = function(u) AT[#AT + 1] = u.pos return {{flags = {}}} end}}
        """ + fn + " return GAME.lay")
    T = L.eval("{interior_group = function() return IG end, group = function(p) return p end}")
    at = L.globals()
    at.IG = 1
    assert lay("CAGE", T) == 1 and list(at.AT.values()) == [1], list(at.AT.values())
    at.IG = 5
    assert lay("CAGE", T) == 0 and len(at.AT) == 1
    at.IG = None
    assert lay("CAGE", T) == 1, "not read: as before"


if __name__ == "__main__":
    sys.exit(finish())
