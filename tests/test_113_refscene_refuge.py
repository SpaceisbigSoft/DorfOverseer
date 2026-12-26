"""(0.113 refscene) The refuge's scenes gave no verdict in four games: soldiers killed the staged beast in 0.2 to 1.1 days. Now it is
kept out of reach and the refuge decides; its hall is dug at once; its drink pile takes no empty barrels. And two scenes that
could still end void by their own staging: stranded (let in before the first look), hatch (a beast that stays in its chamber).

    python tests/test_113_refscene_refuge.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402
from test_110_gauntlet_lua import borrow  # noqa: E402

import scenario_defs as SD  # noqa: E402
import scenario_fake as SF  # noqa: E402
import scenario_gauntlet as SG  # noqa: E402
import scenario_scenes as SC  # noqa: E402

DAY = 1200
RULE = SD.SCENARIOS["refuge"]["rule"]
ROW = {"kind": "refuge", "state": "ready", "linked": True, "up": False, "drink": 99, "want_drink": 120, "meals": 60, "want_meals": 60, "hiders": 8,
       "inside": 0, "in_use": True, "box": {"x1": 1, "x2": 14, "y1": 1, "y2": 9, "z": 10}, "mouth": {"x": 15, "y": 5, "z": 10}}


def staged():
    """A refuge at x 1-14 (men 1-6 stand there, 7 to 9 behind it), the fort to x 99, the open from x 100."""
    s = borrow("test_111_bench_scenes")["Scene"]()
    lua = s.g.lua
    s.W.outside_from = 100
    s.W.g.world.raws.creatures = lua.eval("{all = {{creature_id = 'MINOTAUR'}}}")
    s.W.T.put_beast = lua.eval("function(W) return function(race, p) W.next = W.next + 1; W.unit(W.next, p.x, {race = 2}); return {ok = true, race = race, units = {W.next}} end end")(s.W)
    s.W.T.near_spot = lua.eval("function() return {x = 120, y = 5, z = 10} end")
    for x in range(1, 100):
        s.W.gt.GATES.inside[x] = True
    for m in s.g.men:
        m.counters2.hunger_timer = 100
    s.X.works = s.g.to([ROW])
    r = s.ask("refuge")
    return s, r, s.W.units[r["units"][0]]


@test("the beast: a soldier within twelve tiles, outside or inside, and it stands elsewhere; it is not beside the refuge's bridge before that is up")
def _():
    need_lua()
    s, r, beast = staged()
    s.X.works[1].in_use = False
    man = s.g.men[8]
    man.military.squad_id = 5
    man.pos.x = beast.pos.x - 8
    s.W.run(50)
    assert max(abs(beast.pos.x - man.pos.x), abs(beast.pos.y - man.pos.y)) >= 12 and beast.pos.x >= 100 and s.told()["scene"]["moved"] == 1, (beast.pos.x, man.pos.x, s.told())
    s.X.works[1].in_use, s.X.works[1].inside = True, 7
    s.W.run(50)
    t = s.told()["scene"]
    assert t["inside_at"] and beast.pos.x < 100, t
    man.pos.x = beast.pos.x + 5
    s.W.run(50)
    assert max(abs(beast.pos.x - man.pos.x), abs(beast.pos.y - man.pos.y)) >= 12 and beast.pos.x < 100
    beast.pos.x = 20
    s.W.run(50)
    assert beast.pos.x >= 15 + 27, beast.pos.x
    assert not s.told().get("error"), s.told()


@test("four days: those inside made thirsty and hungry, who drinks and eats in the hall is counted, the piles written down each day; then the beast goes")
def _():
    need_lua()
    s, r, beast = staged()
    w = s.X.works[1]
    w.inside = 7
    s.W.run(100)
    t = s.told()["scene"]
    men = [m for m in s.g.men if m.pos.x <= 14]
    assert t["asked"] == len(men) == 5 and all(m.counters2.thirst_timer >= 24000 and m.counters2.hunger_timer >= 50000 for m in men), t
    assert max(m.counters2.thirst_timer for m in men) < 40000 and max(m.counters2.hunger_timer for m in men) + 6000 < 65000, "never let out for it, nor dying"
    assert t["late"] == {"no job": 4}, t
    w.up = True
    s.W.run(DAY)
    for m in men[:4]:
        m.counters2.thirst_timer = m.counters2.hunger_timer = 0
    w.drink, w.meals = 94, 55
    s.W.run(3 * DAY)
    assert "gone_at" not in s.told()["scene"]
    s.W.run(DAY)
    t = s.told()["scene"]
    assert t["gone_at"] and t["drank"] == t["ate"] == 4 and (t["drink"], t["drink_end"], t["meals_end"]) == (99, 94, 55), t
    assert t["up_ticks"] >= 4700 and len(t["days"]) >= 4 and t["days"][0]["drink"] == 99 and t["days"][-1]["drink"] == 94, t
    w.up = False
    s.W.run(400)
    t = s.told()["scene"]
    tr = SD.Track(SD.SCENARIOS["refuge"], {"units": [900], "year": 1, "tick": 5000}, {"year": 1, "tick": 5000, "citizens": []})
    tr.start, tr.now = 5000, 5000 + 7 * DAY
    tr.last = {"scene": {"op": "refuge", "scene": {**t, "cut": 0, "cut_long": 0}}}
    got = SC.KINDS["bridge"](tr, RULE, False)
    assert got[0] == "pass" and "4 drank and 4 ate of 5" in got[1][0] and "99 to 94 drink" in got[1][0], got
    assert [e for e in tr.timeline if e["what"] == "the refuge"][0]["drink"] == "99 of 120"
    n = len(tr.timeline)
    SC.KINDS["bridge"](tr, RULE, False)
    assert len(tr.timeline) == n, "each day told once"


@test("the verdict: nobody drinks in it, its bridge mostly down, one dead of thirst: a fail each, never void")
def _():
    def one(deaths=(), **kw):
        tr = SD.Track(SD.SCENARIOS["refuge"], {"units": [900], "year": 1, "tick": 0}, {"year": 1, "tick": 0, "citizens": []})
        tr.start, tr.now, tr.deaths = 0, 8 * DAY, list(deaths)
        tr.last = {"scene": {"scene": {"kind": "refuge", "sent_at": 100, "inside_at": DAY, "up_at": DAY + 100, "gone_at": 5 * DAY, "down_at": 5 * DAY + 200, "hid": 30, "hiders": 30,
                                       "cut": 0, "cut_long": 0, "asked": 30, "drank": 29, "ate": 28, "up_ticks": 4600, **kw}}}
        return SC.KINDS["bridge"](tr, RULE, False)
    assert one()[0] == "pass"
    assert one(drank=3)[0] == "fail" and "could not live in it" in one(ate=3)[1][0]
    assert one(up_ticks=900)[0] == "fail" and one(deaths=[{"id": 1, "name": "Urist", "cause": "THIRST"}])[0] == "fail"
    got = one(hid=5, late={"Eat": 20, "Sleep": 5})
    assert got[0] == "fail" and "Eat 20, Sleep 5" in got[1][0], got


@test("the pile: 208 drink have room though every other tile is taken; filled while its beds are waited for; that is ready enough for the scene")
def _():
    need_lua()
    from defence_world import World
    w = World()
    size = w.W.PL.refuge_size(52, 11)
    assert size.drows == 2 and size.len <= 26 and w.W.PL.refuge_size(150, 11).len > 0
    asked = w.lua.eval("function(W) W.fills = 0; W.WK.GAME.fill = function() W.fills = W.fills + 1 return {made = 2, heading = 0, taken = 0, why = 'drink 0 of 56: 2 load(s) on their way, 0 in hand'} end end")
    asked(w.W)
    for _i in range(40):
        r = w.step("refuge", n=14)
        if w.W.fills:
            break
        w.W.work()
        w.W.scan()
    row = w.row("refuge")
    assert row["state"] == "building" and row["phase"] == 4 and row["linked"] is True, row
    r = w.step("refuge", n=14)
    assert r["ok"] is True and r["stage"] == "feed" and r["made"] == 2 and "being built" in r["wait"], r
    s = borrow("test_111_bench_scenes")["Scene"]()
    s.X.works = s.g.to([{**ROW, "state": "building", "stage": "build", "phase": 4}])
    assert s.py(s.X.ops.bench())["refuge"]["state"] == "ready"
    s.X.works = s.g.to([{**ROW, "state": "building", "stage": "build", "phase": 2}])
    s.W.run(200)
    assert s.py(s.X.ops.bench())["refuge"]["state"] == "building"


@test("hurry: the refuge's own tiles and buildings and no others, the caverns' beast left alone; by hand onto taken tiles too")
def _():
    need_lua()
    H = borrow("test_111_cavern_hurry")
    s = H["Scene"]()
    s.lua.execute("""local E, W = ...
        local p = function(x) return {x = x, y = 1, z = 5} end
        E.reqscript = function(n)
            if n == 'ai-defence-works' then return {GAME = {load = function() return {works = {refuge = {kind = 'refuge', site = {}, lever = p(9)}, ['line:1'] = {kind = 'line', site = {}}}} end},
                report = function() return {works = {}} end} end
            if n == 'ai-defence-plans' then return {LAYOUTS = {refuge = function() return {digs = {p(1)}, pieces = {{mode = 'build', spot = true}, {mode = 'place', x = 2, y = 1, z = 5}}} end,
                line = function() return {digs = {p(3)}, pieces = {}} end}} end
            if n == 'ai-util' then return {dig_forbidden = function() end} end
            error('no ' .. n) end""", s.E, s.W)
    got = {k for k in s.E.tiles("refuge")}
    assert got == {"1,1,5", "9,1,5"} and set(s.E.tiles("line")) == {"3,1,5"}, got
    r = s.do('refuge_stores', clear=True)
    assert r.dug == 1 and r.built == 1 and s.W.greats[1].gone is None and "does not stand" in r.wait, dict(r)
    F = borrow("test_112_fill_refuge")["Fort"]()
    for x in range(1, 9):
        F.W.item("BARREL", 1, x, 9, 90)
    F.W.hurry = (ROOT / "lua/ai-scenario-hurry.lua").read_text(encoding="utf-8")
    h = F.lua.eval("""function(W)
        local e = setmetatable({}, {__index = _G})
        e.xyz2pos, e.df = W.A.xyz2pos, W.A.df
        e.dfhack = {items = {moveToGround = function(it, p) it.inside, it.pos = nil, p return true end}}
        e.reqscript = function(n) if n == 'ai-defence-audit' then return W.A end
            return {report = function() return {works = {{kind = 'refuge', state = 'building', stage = 'build', phase = 4, linked = true, want_drink = 80, want_meals = 40, drink = 0, meals = 0}}} end} end
        assert(load(W.hurry, 'hurry', 't', e))()
        return e end""")(F.W)
    r = h.stage(F.lua.table_from({"what": "refuge_stores"}), False, None)
    assert r.left == 0 and F.stock()[0] >= 80, (dict(r), F.stock())


@test("the bench: refuge before refuge_stocked; both hurried while waited for, nothing carried in before the haulers' own; stuck is no end while loads come by hand")
def _():
    import scenario_bench as SB
    assert SG.checked(["refuge_stocked", "way_back", "goblins", "refuge"]) == ["goblins", "refuge", "refuge_stocked", "way_back"]
    gauntlet = borrow("test_111_bench_scenes")["gauntlet"]
    for names, want in ((["refuge_stocked", "refuge"], {"refuge"}), (["refuge_stocked", "line"], {"refuge_stores", "line"})):
        slot = SF.LongFake("pass")
        asked, real, watch = [], slot.ask, slot.watch
        ready = {"refuge": 40, "line": 40}

        def look(real_watch=watch, slot=slot, ready=ready):
            f = real_watch()
            for k in ready:
                f[k] = {"state": "ready" if slot.gone_wait() >= 3 else "building"}
            return f
        t0 = []
        slot.gone_wait = lambda slot=slot, t0=t0: (t0 or t0.append(slot.abs()) or t0) and (slot.abs() - t0[0]) / DAY
        slot.watch = look

        def ask(op, real=real, asked=asked, **q):
            if op == "hurry":
                asked.append(q["args"]["what"])
                return {"ok": True}
            return real(op, **q)
        slot.ask = ask
        _g, r = gauntlet(slot, names=names, repeat=False)
        first = r["parts"][0]["name"]
        before = asked[:asked.index("refuge_stores")] if "refuge_stores" in asked and "refuge" in names else asked
        assert want <= set(asked) and set(before) <= want, (asked, first)
        if "refuge" in names:
            assert first == "refuge", r["parts"]
    run = SB.Play.__new__(SB.Play)
    run.sc = {"when": {"ready": "refuge", "days": 168, "hurry": "refuge_stores"}}
    run.log, run.sleep, said = (lambda m: said.append(m)), (lambda _s: None), []
    run.slot = type("S", (), {"ours": lambda self: None, "ask": lambda self, op, **q: (_ for _ in ()).throw(TimeoutError("slow"))})()
    seen = iter([{"year": 0, "tick": 1300, "refuge": {"state": "building", "why": "94 drink"}}, {"year": 0, "tick": 1400, "refuge": {"state": "ready"}}])
    run.facts = lambda: next(seen)
    f = run.moment({"year": 0, "tick": 0, "refuge": {"state": "stuck", "fail": True, "why": "not filled"}})
    assert f["tick"] == 1400 and any("TimeoutError" in m for m in said) and any("94 drink" in m for m in said), said


@test("stranded: every gate read shut and all outside at the staging: let in before the first look is a pass; without that word void as before")
def _():
    for word, want in ((True, "pass"), (None, "void")):
        base = {"year": 1, "tick": 0, "citizens": [1, 2, 3], "soldiers": [], "entrances": [{"id": 1, "shut": False}]}
        tr = SD.Track(SD.SCENARIOS["stranded"], {"units": [1, 2, 3], "entrances": [1], "shut_out": word}, base)
        tr.update({**base, "tick": 300, "staged": [{"id": i, "found": True, "dead": False, "active": True, "citizen": True, "outside": False, "reach": True} for i in (1, 2, 3)]})
        assert SD._strand(tr, tr.rule, True)[0] == want, word


@test("hatch: a beast that stays in its chamber is set below the cover until it had its time there; one that goes there itself is not touched")
def _():
    need_lua()
    HA = borrow("test_113_hatch_lids")
    w, r = HA["scene"]()
    from lupa.lua53 import LuaRuntime  # noqa: F401
    p = r.cover_at
    put = []

    def place(_id, q):
        put.append((q.x, q.y, q.z))
        w.where(q.x, q.y, q.z)
        return True
    w.game.put = place
    w.where(p.x + 2, p.y + 2, 14)
    s = w.look(1000)
    assert not put
    s = w.look(300)
    assert put == [(p.x, p.y, 19)] and s.put == 1
    for _i in range(30):
        s = w.look(50)
    assert s.under >= 1200 and len(put) == 1
    w.where(p.x + 2, p.y + 2, 14)
    w.look(100)
    assert len(put) == 1
    w.look(2500)
    assert s.control_at and len(put) == 2, "once more as it is unlocked"
    w.where(p.x, p.y, 20)
    w.look(5)
    got = HA["judged"](w, day=5)
    assert got[0] == "pass" and "set there 1 time(s) by the scene" in got[1][0], got


if __name__ == "__main__":
    finish()
