"""(0.118) Two caravans at the depot: DF asks which one. The line is found by the caravan's name on the screen and clicked,
every step checked against the caravans of now; whatever is not sure: closed and opened later, as before.

    python tests/test_118i_choose_line.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

from test_118h_crash_two_caravans import CFG, fort, screen  # noqa: E402

# the question on the screen: ROWS {[y] = text}; a click on row y picks LINES[y]; DF's lists come a few frames later
ASK = r"""
    t.choosing_merchant, t.merlist, t.scroll_position_merlist, t.buildlists = true, setmetatable({[0] = a, [1] = b}, {__len = function() return 2 end}), 0, 0
    a.haggle_fail_count, b.haggle_fail_count = 0, 0
    local E = {[296] = {race = 1, name = {'The Nation of Dignity', 'Mestthos'}}, [276] = {race = 2, name = {'The Saturnine Nation', 'Ngoso'}}}
    env.df.historical_entity.find = function(id) return E[id] end
    env.df.creature_raw = {find = function(id) return {name = ({{'dwarf', 'dwarves', 'dwarven'}, {'human', 'humans', 'human'}})[id]} end}
    env.dfhack.translation = {translateName = function(n, english) return n[english and 1 or 2] end}
    ENT, ROWS, LINES, FRAMES = E, {[10] = 'Trade with which merchant?', [14] = '   Merchants of The Nation of Dignity', [17] = '   Merchants of The Saturnine Nation'},
                               {[14] = a, [17] = b}, {}
    env.dfhack.screen.readTile = function(x, y)
        if BLIND then return nil end
        local r = ROWS[y] or ''
        return {ch = x < #r and r:byte(x + 1) or 0}
    end
    env.dfhack.timeout = function(n, _, f) table.insert(FRAMES, f) return #FRAMES end
    local gui = env.require('gui')
    env.require = function(name)
        if name ~= 'gui' then return require(name) end
        return {simulateInput = function(s, key)
            local y = env.df.global.gps.mouse_y
            if key == '_MOUSE_L' and t.open and t.choosing_merchant then
                CLICKED = {env.df.global.gps.mouse_x, y}
                if PICKS_NONE then t.choosing_merchant = false return end
                if LINES[y] then t.choosing_merchant, t.mer = false, LINES[y] end
                return
            end
            return gui.simulateInput(s, key)
        end}
    end
    env.trade_now = function() return 1000 end
"""


def ask(more=""):
    lua, env, ff, clicks = screen(ASK + more)
    assert env.opened_by_ai() is True, "the AI's own click opened it"
    return lua, env, clicks


@test("the line of the one that leaves first is clicked; its goods are read some frames later; the other one next time")
def _():
    need_lua()
    lua, env, clicks = ask("b.time_remaining = 5")
    c = env.close_screen(True)
    assert (c.ok, c.closed, c.picked, c.chooser.listed) == (True, False, "The Saturnine Nation", 2), dict(c)
    assert lua.eval("CLICKED[2]") == 17 and not list(clicks.values()), "one click, on its line"
    assert [(r.civ, r.y, r.how) for r in c.chooser.lines.values()] == [("The Nation of Dignity", 14, "name"), ("The Saturnine Nation", 17, "name")]
    assert c.chooser.text[2].startswith("14:"), list(c.chooser.text.values())
    s = env.survey().screen
    assert (s.ready, s.no_caravan, s.by_ai) == (False, "filling", True), dict(s)
    assert env.deal(lua.eval("{{key = 'CLOTH', count = 1}}"), 1.5, False).waiting
    assert lua.eval("touched") == 0, "freed goods read"
    lua.execute("for _, f in ipairs(FRAMES) do f() end")
    s = env.survey().screen
    assert (s.ready, s.no_caravan, s.civ, s.by_ai) == (True, None, 276, True), dict(s)
    env.close_screen(False)                       # its trade is over
    assert env.is_done(lua.eval("B")) and not env.is_done(lua.eval("A"))
    lua.execute("T.open, T.choosing_merchant, E.OPENED_FOR = true, true, 'choosing'")
    assert env.close_screen(True).picked == "The Nation of Dignity"


@test("names in the fort's own tongue, broken lines and kinds of people are lines too; what another one has too is none")
def _():
    need_lua()
    lua, env, _c = ask()
    line = lambda rows, i=1: env.line_of(lua.table_from(rows), lua.eval(  # noqa: E731
        "{{{'nation of dignity', 'mestthos'}, {'nation', 'dignity', 'mestthos'}, {'dwarf', 'dwarven'}},"
        " {{'saturnine nation', 'ngoso'}, {'saturnine', 'nation', 'ngoso'}, {'human', 'humans'}}}"), i)
    assert line(["", "caravan from Mestthos"])[1] == "name"
    assert line(["", "The Nation of", "Dignity here"])[1] == "word"
    assert line(["Dwarven caravan", "Human caravan"])[1] == "people" and line(["Dwarven caravan", "", "Human caravan"], 2)[0].y == 2
    for rows, why in ((["a Nation at peace"], "not on the screen"), (["Nation of Dignity", "", "", "Nation of Dignity"], "2 rows"),
                      (["Indignity"], "not on the screen")):
        at, got = line(rows)
        assert at is None and why in got, (rows, got)


@test("nothing sure, nothing clicked: closed, neither done with, opened again when one has left; the screen's words told")
def _():
    need_lua()
    cases = {
        "ROWS = {[3] = 'Someone else'}": "no line can be told",
        "BLIND = true": "no line can be told",
        "t.merlist[1] = freed()": "none of those here now",
        "a.trade_state, b.trade_state = 3, 3": "no line can be told",
        "env.df.historical_entity.find = function() return nil end": "no line can be told",
        "env.pick_merchant = function() error('a surprise') end": "a surprise",
    }
    for more, why in cases.items():
        lua, env, clicks = ask(more)
        c = env.close_screen(True)
        n = c.no_caravan
        assert (c.closed, c.picked, n.why) == (True, None, "choosing") and why in n.error, (more, dict(n))
        assert lua.eval("CLICKED") is None and [k[3] for k in clicks.values()] == ["LEAVESCREEN"], more
        assert lua.eval("touched") == 0, "freed memory read: " + more
        assert env.CHOOSER and not env.is_done(lua.eval("A")) and not env.is_done(lua.eval("B"))


@test("a click that did not pick one to trade with: closed as before")
def _():
    need_lua()
    for more, why in (("LINES = {}", "still asks"), ("PICKS_NONE = true", "no caravan of now"),
                      ("env.mark_done(a); LINES[17] = a", "already done with")):
        lua, env, clicks = ask(more)
        c = env.close_screen(True)
        assert c.closed and not c.picked and lua.eval("CLICKED") is not None, (more, dict(c))
        said = (c.no_caravan or {}).error if c.no_caravan else env.CHOOSER
        assert said is True or why in said, (more, said)
        assert env.CHOOSER and lua.eval("touched") == 0 and not env.is_done(lua.eval("B")), more
    # DF took the other caravan of the two: its trade is as good
    lua, env, clicks = ask("LINES[14], LINES[17] = b, a")
    c = env.close_screen(True)
    assert c.picked and c.chooser.other is True


@test("closed for good (the bench's end, a screen left standing): no click on a line")
def _():
    need_lua()
    lua, env, clicks = ask()
    c = env.close_screen(False)
    assert c.closed and lua.eval("CLICKED") is None and c.no_caravan.listed == 2 and len(c.no_caravan.text) == 3


@test("the brain: the question is answered with the pick, never closed for good")
def _():
    from planner import Memory
    from planner_trade import _trade_rules
    two = [{"civ": "The Nation of Dignity", "state": "AtDepot"}, {"civ": "The Kingdom of Cotton", "state": "AtDepot"}]
    for why in ("choosing", "filling"):
        s = fort(caravans=two, screen={"open": True, "ready": False, "unloading": False, "by_ai": True, "no_caravan": why})
        props = []
        _trade_rules(s, CFG, 100, props, [], None, Memory())
        got = [p.action for p in props if p.action["type"] in ("trade_deal", "close_trade")]
        assert got == [{"type": "close_trade", "unloading": True}] if why == "choosing" else got == [], (why, got)


if __name__ == "__main__":
    finish()
