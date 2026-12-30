"""(0.120) The short siege's larder, fetches and gaps in orders."""
from __future__ import annotations

import contextlib
import io
import sys
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402

need_lua()
_test, harness.test = harness.test, (lambda name, *_a, **_k: (lambda f: f))
with contextlib.redirect_stdout(io.StringIO()):
    import test_119_short_siege as SH  # noqa: E402
harness.test = _test
import scenario_short as SS  # noqa: E402


@test("a stack the game keeps is forbidden after the alarm and counted in neither larder nor store")
def _():
    f = SH.Fort()
    f.lua(r"""
        local game = w.mods['ai-scenario-short'].GAME
        local remove = game.remove
        w.df.item_type = {DRINK = 1, PLANT = 2}
        w.df.global.world.items = {other = {PLANT = w.items}}
        w.env.dfhack.items = {
            getPosition = function(it) return it.pos.x, it.pos.y, it.pos.z end,
            getHolderUnit = function() return nil end,
        }
        for _, it in ipairs(w.items) do
            it.flags = {rotten = not it.counted}
            it.getType = function() return 2 end
            it.getStackSize = function(self) return self.n end
        end
        w.fixed, w.refused = w.items[#w.items], 0
        w.fixed.flags.rotten, w.fixed.n = false, 1
        game.food = w.REAL.food
        game.remove = function(it)
            if it == w.fixed then
                w.refused = w.refused + 1
                return false
            end
            return remove(it)
        end
    """)
    assert f.stage()["ok"]
    f.w.run(300)
    s = f.scene
    assert s["phase"] == "coming" and s["inside"] == s["store"] == 301, s
    assert f.w.refused > 0 and not f.w.fixed.flags.forbid and not s.get("hidden"), s

    f.alarm()
    f.w.run(25)
    s = f.scene
    assert f.w.fixed.flags.forbid is True
    assert s["phase"] == "short" and s["inside"] == 0 and s["store"] == 200 and s["hidden"] == 1, s
    f.lua(r"""
        for _, r in ipairs(w.REAL.food()) do
            if r.it == w.fixed then w.fixed_row = r end
        end
    """)
    assert f.w.fixed_row.forbid is True and not f.w.fixed_row.counted
    f.w.run(50)
    s = f.scene
    assert s["hidden"] == 1 and s["inside"] == 0 and s["store"] == 200, s


@test("one fetch at the alarm and one at the shut gates, both before the soldiers are read")
def _():
    f = SH.Fort()
    f.lua(r"""
        local game = w.mods['ai-scenario-short'].GAME
        local soldiers = game.soldiers
        w.fetches = 0
        w.mods['ai-scenario-prey'] = {fetch_in = function(T)
            assert(type(T.outside) == 'function')
            w.fetches = w.fetches + 1
            return w.fetches + 1
        end}
        game.soldiers = function()
            w.fetches_seen = w.fetches
            return soldiers()
        end
    """)
    assert f.stage()["ok"]
    f.w.run(300)
    assert f.w.fetches == 0
    f.alarm()
    f.w.run(25)
    s = f.scene
    assert s["gates"] == "open" and s["fetched"] == 2 and f.w.fetches == f.w.fetches_seen == 1, s
    f.w.run(50)
    assert f.w.fetches == 1

    f.w.bld.gate_flags.raised = True
    f.w.run(25)
    s = f.scene
    assert s["gates"] == "shut" and s["fetched"] == 5 and f.w.fetches == f.w.fetches_seen == 2, s
    f.w.bld.gate_flags.raised = False
    f.w.run(25)
    f.w.bld.gate_flags.raised = True
    f.w.run(25)
    assert f.w.fetches == 2 and f.scene["fetched"] == 5


@test("a failed fetch is reported and the look goes on; an army order bars the gate fetch even after recall")
def _():
    f = SH.Fort()
    f.lua(r"""
        w.fetches = 0
        w.mods['ai-scenario-prey'] = {fetch_in = function()
            w.fetches = w.fetches + 1
            return nil, 'no free tiles inside'
        end}
    """)
    assert f.stage()["ok"]
    f.w.run(300)
    f.alarm()
    f.w.run(25)
    s = f.scene
    assert f.w.fetches == 1 and s["fetch_error"] == "no free tiles inside" and not s.get("fetched"), s
    assert s["phase"] == "short" and s["squads"][0]["ready"], s

    f.order(1)
    f.w.bld.gate_flags.raised = True
    f.w.run(25)
    s = f.scene
    assert s["gates"] == "shut" and s["squads"][0]["spells"] and f.w.fetches == 1, s
    f.order(1, n=None)
    f.w.run(50)
    assert f.w.fetches == 1 and f.scene["fetch_error"] == "no free tiles inside"


@test("all six squads pass with orders at 1150 and 1400 and a departure at 1725 after the reading at 929")
def _():
    f = SH.Fort()
    f.lua(r"""
        w.men = {}
        w.mods['ai-scenario-short'].GAME.trainees = function() return {} end
        for sq = 1, 6 do
            for k = 1, 3 do
                w.men[#w.men + 1] = {id = 100 + #w.men, squad = sq, x = 20, y = 100, z = 10, fit = true}
            end
        end
    """)
    f.w.each = 1
    squads = tuple(range(1, 7))
    assert f.stage()["ok"]
    f.w.run(300)
    f.alarm()
    f.w.bld.gate_flags.raised = True
    f.w.run(629)
    f.told()
    f.w.run(196)
    f.order(*squads)
    f.w.run(100)
    f.order(*squads, n=None)
    f.w.run(150)
    f.order(*squads)
    f.w.run(325)
    f.out(*squads)
    f.w.run(1225)

    s = f.scene
    at = s["placed_at"]
    assert len(s["squads"]) == 6, s
    for q in s["squads"]:
        assert q["spells"] == [{"from": at + 1150, "to": at + 1250}, {"from": at + 1400, "out": at + 1725}], q
        assert SS._spells(q) == [{"from": at + 1150, "to": None, "out": at + 1725}], q
    got = f.judge()
    assert got[0] == "pass" and "6 of 6 squads sent" in got[1][0] and "6 out" in got[1][0], got


@test("the army is taught to fight: the skills in id order, one it has raised, none lowered")
def _():
    f = SH.Fort()
    got = f.lua(r"""
        local D, sk = w.mods['ai-scenario-short'], {[0] = {id = 2, rating = 1}, [1] = {id = 9, rating = 12}}
        local n = 2
        local skills = setmetatable({insert = function(_, at, x)
            for i = n, at + 1, -1 do sk[i] = sk[i - 1] end
            sk[at], n = x, n + 1
        end}, {__index = sk, __len = function() return n end})
        w.env.df.job_skill = {SWORD = 2, MELEE_COMBAT = 5, DODGING = 9, ARMOR = 11}
        w.env.df.unit_skill = {}
        w.env.df.unit.find = function() return {status = {current_soul = {skills = skills}}} end
        local out = {tostring(D.GAME.train(1))}
        for i = 0, n - 1 do out[#out + 1] = sk[i].id .. '=' .. sk[i].rating end
        return table.concat(out, ' ')""")
    assert got == "true 2=8 5=8 9=12 11=8", got


@test("gaps of 900 ticks or more leave two spells")
def _():
    for gap in (900, 901):
        first = {"from": 100, "to": 200}
        second = {"from": 200 + gap, "out": 250 + gap}
        assert SS._spells({"spells": [first, second]}) == [first, dict(second, to=None)]


@test("a lost spell ends its group, the first departure is kept and the input is untouched")
def _():
    q = {"spells": [
        {"from": 100, "to": 200, "out": 125},
        {"from": 1099, "to": 1200, "out": 1125, "lost": True},
        {"from": 1225},
    ]}
    old = deepcopy(q)
    assert SS._spells(q) == [
        {"from": 100, "to": 1200, "out": 125, "lost": True},
        {"from": 1225, "to": None},
    ]
    assert q == old


@test("an old record still passes; fetches and forbidden stacks are told when present")
def _():
    f = SH.short()
    f.order(1, 2)
    f.w.run(50)
    f.out(1, 2)
    f.w.run(1250)
    got = f.judge()
    assert got[0] == "pass", got
    old = f.scene
    for key in ("fetched", "fetch_error", "hidden"):
        old.pop(key, None)
    verdict, reasons = SS._short(f.tr, f.tr.rule, False, old)
    assert verdict == "pass" and "2 of 2 squads sent" in reasons[0] and "2 out" in reasons[0], reasons
    assert "fetched in" not in reasons[0] and "forbidden" not in reasons[0], reasons
    verdict, reported = SS._short(f.tr, f.tr.rule, False, dict(old, fetched=6, hidden=1))
    assert verdict == "pass"
    assert reported[0] == (
        reasons[0] + "; 6 of ours fetched in as the alarm came; 1 stack(s) inside that could not be taken away were forbidden"
    )


if __name__ == "__main__":
    sys.exit(finish())
