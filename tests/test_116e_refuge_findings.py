"""(0.116e refuge) What the third reading found: the larger hall lost its link in a fort with drink for the smaller one; the second line's
bridge cleared without the other movers' care; one who stands still with his way over an inner bridge kept it down for good; who was in the
refuge as the beast got in, set against how many hid at the end.

    python tests/test_116e_refuge_findings.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import test_115_refloads_hands as TR  # noqa: E402
import test_116_refuge_alarm as TA  # noqa: E402
import test_116b_hatch_scenes as TH  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402

DAY = 1200


def rig(name, stop):
    p = ROOT / "tests" / name
    s = p.read_text(encoding="utf-8")
    ns = {"__file__": str(p), "__name__": "rig"}
    exec(compile(s[:s.index(stop)], name, "exec"), ns)
    return ns


def in_vain(f):
    f.W.drop = True
    for _ in range(3):
        f.fill(meals=0)
        f.W.haul(99)
        f.W.tick += DAY
    return f.fill(meals=0)


@test("drink enough for some of the pile's tiles, not for all: linked all the same, and the pile takes no more barrels than the fort can spare")
def _():
    f = TR.crew(folk=45)                                      # 250 drink, 90 stay: six barrels of 25, not eight
    r = in_vain(f)
    assert f.W.links == 1 and "linked to" in r["why"] and f.d.storage.max_barrels == 6, (r, f.d.storage.max_barrels)
    it = f.W["items"][1]
    it.inside, it.pos = None, f.lua.table_from({"x": 1, "y": 9, "z": 90})        # one came: 225 in the fort's own piles, five may follow
    f.fill(meals=0)
    assert f.d.storage.max_barrels == 6, f.d.storage.max_barrels
    f.W["items"][4].n = 5                                     # the fort drinks: 205, four more
    f.fill(meals=0)
    assert f.W.links == 1 and f.d.storage.max_barrels == 5, f.d.storage.max_barrels
    f = TR.crew(folk=20)
    in_vain(f)
    assert f.d.storage.max_barrels == 8, "plenty: every tile"
    f = TR.crew(folk=60)
    in_vain(f)
    assert not f.W.links and f.d.storage.max_barrels == 0, "five barrels to spare: by hand, not by link"


@test("an alarm keeps the linked pile's barrels at none; meals lie loose, so theirs is linked only where all its tiles may fill")
def _():
    f = TR.crew(folk=20)
    in_vain(f)
    TA.with_alarm(f)
    f.d.links = f.lua.table_from({"take_from_pile": f.lua.table_from([1])})
    f.d.storage.max_barrels = 0
    f.lua.execute("local W = ...; local was = W.A.reqscript; W.A.reqscript = function(n) if n == 'ai-refuge-alarm' then "
                  "return {alarm = function() return true end, may_link = function() return false end, called_off = function() return 0 end} end return was(n) end", f.W)
    f.fill(meals=0)
    assert f.d.storage.max_barrels == 0
    room = f.W.A.FILL.leaves
    tops = f.lua.table_from([10, 10, 10])
    assert room(60, tops, 3, 2, 0, "FOOD") is False and room(60, tops, 3, 2, 0, "DRINK") == 2
    assert room(70, tops, 3, 2, 0, "FOOD") == 3 and room(39, tops, 0, 2, 0, "DRINK") is False


I = rig("test_116b_gates_lying.py", '\n@test("the refuge\'s bridge: out cold')


@test("the second line's bridge: nobody is set down beside an enemy, nor while another holds it, nor two on one tile; dangers unread: nobody")
def _():
    lua, t = I["LUA"], I["t"]

    def run(how=None, n=1):
        N = I["inner"]()
        N.floor(1, 19, 10, 10, 5, 3)
        lua.eval("""function(N) local G = N.S.reqscript('ai-gates')
            G.key = function(x, y, z) return x end
            G.GATES = {inside = {}} for x = 1, 19 do G.GATES.inside[x] = true end end""")(N)
        us = [N.unit(10, 10, 5, 50) for _ in range(n)]
        if how == "foe":
            N.foes = lua.eval("{{pos = {x = 9, y = 10, z = 5}}}")
        elif how == "held":
            N.hold = lua.eval("function(b, close, but) return true end")
        elif how == "blind":
            N.blind = True
        N.S.line(t(I["BR"]), t({f"{x},10,5": True for x in range(1, 10)}), 3)
        return sorted(u.pos.x for u in us)
    assert run() == [12] and run("foe") == [15] and run("held") == [10] and run("blind") == [10]
    assert run(n=2) == [12, 13]


@test("one who stands still with his way over an inner bridge holds it for 300 ticks, one out cold not at all; one who gets on, as before")
def _():
    from defence_world import World
    w = World()
    go = w.lua.eval("""function(W, u, tick, cold)
        local env = W.WK
        local units = {u}
        u.id, u.civ_id, u.flags1, u.counters = 7, 1, {}, {unconscious = cold and 50 or 0}
        local function vec(l) return setmetatable({}, {__len = function() return #l end, __index = function(_, i) return l[i + 1] end}) end
        local xs, ys, zs = {}, {}, {}
        for x = u.pos.x + 1, 36 do table.insert(xs, x) table.insert(ys, 50) table.insert(zs, 90) end
        u.path = {path = {x = vec(xs), y = vec(ys), z = vec(zs)}}
        local function no() return false end
        env.df.global.world.units.active, env.df.global.plotinfo.civ_id = units, 1
        for _, k in ipairs({'isDead', 'isDanger', 'isInvader', 'isAnimal'}) do env.dfhack.units[k] = no end
        env.dfhack.units.isCitizen = function() return true end
        W.G.bridge_hold, W.G.bridge_watch = no, function() return {} end
        W.G.now_tick_abs = function() return tick end
        env.GAME.lying = function() return {beside = function(o) return o.counters.unconscious > 0 end} end
        return HOLD({b = {id = 5, x1 = 36, x2 = 36, y1 = 50, y2 = 50, z = 90}}, true)
    end""".replace("HOLD", "W.HOLD"))
    # (the drawn fort's own hold is its fake: the real one is read from the file)
    src = (ROOT / "lua/ai-defence-works.lua").read_text(encoding="utf-8")
    a = src.index("function GAME.hold(")
    w.lua.eval("function(W, s) local e = setmetatable({}, {__index = W.WK}) "
               "assert(load('local HOLD_GAME = GAME local function G() return reqscript(\"ai-gates\") end "
               "local function try(f, ...) local ok, v = pcall(f, ...) if ok then return v end end ' .. s, 'hold', 't', e))() W.HOLD = e.REAL end")(
        w.W, src[a:src.index("\nend\n", a) + 5].replace("function GAME.hold(", "function REAL("))
    u = w.lua.table_from({"pos": w.lua.table_from({"x": 30, "y": 50, "z": 90})})
    assert go(w.W, u, 1000, False) is True and go(w.W, u, 1200, False) is True
    assert go(w.W, u, 1301, False) is False, "he does not come"
    u.pos.x = 32
    assert go(w.W, u, 1350, False) is True, "he does"
    assert go(w.W, u, 1351, True) is False


@test("the verdict: who was in as the beast got in, of those who hid then")
def _():
    s = {"kind": "refuge", "sent_at": 100, "inside_at": 1900, "up_at": 2000, "gone_at": 6700, "down_at": 6800, "taken_off": True, "hid": 20, "asked": 20,
         "hiders": 20, "inside": 20, "cut": 0, "cut_long": 0}
    assert TH.judged({**s, "hid_of": 45}, 7200)[0] == "fail"
    assert "20 of 45" in TH.judged({**s, "hid_of": 45}, 7200)[1][0]
    assert TH.judged({**s, "hid": None, "hid_of": None}, 7200)[0] == "void"
    got = TH.judged({**s, "hid": 40, "hid_of": 45, "hiders": 90}, 7200)
    assert not (got and got[0] == "fail" and "only" in got[1][0]), got


@test("(lua) the scene writes both down at that look")
def _():
    need_lua()
    s, _r, _beast = TH.borrow("test_113_refscene_refuge")["staged"]()
    s.X.works[1].inside, s.X.works[1].hiders = 7, 8
    for _i in range(60):
        s.W.run(100)
        if "hid" in s.told()["scene"]:
            break
    s.X.works[1].hiders = 5
    s.W.run(100)
    t = s.told()["scene"]
    assert (t["hid"], t["hid_of"], t["hiders"]) == (7, 8, 5), t


if __name__ == "__main__":
    sys.exit(finish())
