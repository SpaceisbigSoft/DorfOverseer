"""(0.113 mend people, second round) Friends over the workers' share go back to work; stays judged where they were spent;
seats only counted for who can come; the week's free time by what one was then; two repairs; unread bolts; a piece refused.

    python tests/test_113_mend_people2.py
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
from planner_core import PLANNER_CONFIG as CFG, Memory, Proposal, refusal_key  # noqa: E402
import features  # noqa: E402

features.load()
from features import f_friends as FF, f_repairs as R  # noqa: E402


def head(name):
    path = ROOT / "tests" / name
    names = {"__file__": str(path), "__name__": "o"}
    exec(path.read_text(encoding="utf-8").split("\n@test(")[0], names)
    return names


def table(army, rec, low=0, cfg=CFG, **kw):
    s = {"date": {"year": 250, "tick": 1000}, "dwarves": {"total": 99, "adults": 95, "stress": {"miserable": low}},
         "military": {"soldiers": army, "soldiers_all": army}, "society": {"recreation": rec},
         "needs": {"needs": {"BeWithFriends": {"badly": 60, "badly_soldiers": 20}}, "stressed": []}}
    p = [Proposal("recreation", {"type": "recreation", "max": 8, "days": 28, **kw}, "r", 4)]
    FF._table(s, SimpleNamespace(cfg=cfg, memory=SimpleNamespace(ext={})), p, [])
    return p[0].action if p else None


@test("more are in for friends than the work can spare: the burrow is told how many may stay, also when none is asked for")
def _():
    six = {"members": 6, "for_friends": 6}
    # (0.114: the workers' share goes by the fort's type: 50% with the sliders in the middle, 47 of the 95 may be soldiers or
    # with friends; 45%, so 52 of them, with that switched off)
    flat = dict(CFG, gear_floor_by_type_on=False)
    for army, cfg in ((45, CFG), (50, flat)):
        a = table(army, six, cfg=cfg, friends=6, friend_days=7)
        assert a["friends"] == a["friends_most"] == 2, (army, a)
    a = table(66, six, friends=6, friend_days=7, circle=True)
    assert a["friends_most"] == 0 and "friends" not in a and a["near"] is True and "circle" not in a, a      # judged as they go
    assert table(45, six)["friends_most"] == table(50, six, cfg=flat)["friends_most"] == 2 and "friends_most" not in table(30, six, friends=6)
    a = table(66, {"members": 0}, low=1, friends=6, friend_days=7, circle=True)                              # none in: no table laid
    assert "near" not in a and "circle" not in a and "friends" not in a, a
    assert table(66, {"members": 0}, low=1, friends=6, soldiers=3, circle=True)["near"] is True
    from planner_upkeep import request_key
    x = {"type": "recreation", "max": 8}
    assert request_key(x) != request_key({**x, "friends_most": 0}), "an answer 'nothing changed' does not hold it back"


@test("the burrow lets out those over the number, the longest in first, at once; the rest stay")
def _():
    need_lua()
    O = head("test_111_openfort_friends.py")
    _rt, env, _units, inside, g = O["world"](friends=[(6, 1), (1, 6)])
    O["tick"](env, 4, True)
    was = O["who"](inside)
    assert len(was) == 4, was

    def go(most, dry=False):
        return env.recreation_tick(8, 28, dry, None, 0, 7, False, False, 0, 5, False, False, most)
    g.cur_year_tick = g.cur_year_tick + 100
    assert go(None).unchanged and O["who"](inside) == was
    assert len(go(1).released) == 3 and len(O["who"](inside)) == 1 and O["who"](inside) < was
    go(0)
    assert not O["who"](inside) and env.recreation_status(None).members == 0


@test("a stay counts for the place it was spent in: the burrow drawn anew, a full term is judged there, a part of one not")
def _():
    rt, _env = head("test_113_friends_table.py")["world"]()
    out = rt.execute(r"""
      for i = 1, 4 do DWARF(i) end
      LONELY(1) LONELY(2) LIKE(1, 3, 60, 5) LIKE(2, 3, 60, 5)
      local d = {days = 28, friend_days = 7, place = 'hall', members = {['1'] = 1, ['2'] = 1}, stays = {
        ['1'] = {at = NOW - 3 * 1200, met = 1, talks = 1, friends = 1, place = 'close'},
        ['2'] = {at = NOW - 7 * 1200, met = 1, talks = 1, friends = 1, place = 'close'},
        ['4'] = {at = NOW - 7 * 1200, met = 0, talks = 0, friends = 0, place = 'close'}}}
      ENV.moved(d, NOW)
      local n, met = d.tally.close.n, d.tally.close.met
      NOW = NOW + 3 * 1200
      ENV.left(d, '1', UNITS[1], NOW, 'time')
      return n, met, d.stays['4'] == nil, d.stays['2'].place, d.tally.close.n, d.tally.hall.n, d.tally.hall.met
    """)
    assert out == (1, 1, True, "hall", 1, 1, 0), out


def burrow():
    names = {"__file__": str(ROOT / "tests" / "test_113_mend_people.py"), "__name__": "o"}
    src = (ROOT / "tests" / "test_113_mend_people.py").read_text(encoding="utf-8")
    exec(src.split("\n@test(")[0] + "\ndef burrow():" + src.split("\ndef burrow():")[1].split("\ndef go(")[0], names)
    rt, env, units, g = names["burrow"]()
    rt.execute(r"""
      local old, d = ENV.reqscript, nil
      local U = old('ai-util')
      local get = U.site_get
      U.site_get = function(k, def) local v = get(k, def) if tostring(k):find('recreation') then d = v end return v end
      SITE_D = function() return d end
      ENV.reqscript = function(n)
        local m = old(n)
        if n == 'ai-feat-friends' then m.moved = function(x) MOVED = x.place end end
        return m
      end
    """)
    return rt, env, units, g


@test("the burrow asks for it when the corner becomes the whole hall")
def _():
    need_lua()
    rt, env, units, g = burrow()
    for u in units.values():
        u.cat = 4
    env.recreation_tick(8, 28, False, None, 2, 7, False, False, 2, 5, True, True)
    rt.execute("SITE_D().stays = {['9'] = {}}")
    units[2].cat = 0
    g.cur_year_tick = g.cur_year_tick + 1200
    env.recreation_tick(8, 28, False, None, 2, 7, False, False, 2, 5, True, True)
    assert rt.eval("MOVED") == "hall", rt.eval("MOVED")


@test("the first seat: friends there is no place for count for nothing, so the pair that can come does")
def _():
    rt, _env = head("test_113_friends_table.py")["world"]()
    out = rt.execute(r"""
      local function p(id, f, love, sol) return {id = id, lonely = f, love = love or {}, soldier = sol} end
      local people = {p(1, -90000, {[7] = 60, [8] = 60}), p(2, -20000, {[3] = 60}), p(3, nil), p(7, nil, {}, true), p(8, nil, {}, true)}
      local function ids(c, s) local l = {} for i, x in ipairs(ENV.choose(people, {}, c, s)) do l[i] = x.id end return table.concat(l, ' ') end
      return ids(2, 0), ids(1, 2)
    """)
    assert out == ("2 3", "1 7 8"), out


@test("the week's free time counts for what one was at each look, not at the week's end")
def _():
    rt, _env = head("test_113_friends_table.py")["world"]()
    out = rt.execute(r"""
      DWARF(1) DWARF(3, 4, 1)
      ENV.friends_section()
      for _ = 1, 3 do NOW = NOW + 1200 ENV.friends_section() end
      SQ.cur_routine_idx = 1
      NOW = NOW + 4 * 1200
      local g = ENV.friends_section().groups
      return g.resting.free, g.soldier == nil, g.worker.free
    """)
    assert out == (100, True, 100), out


@test("a lost squad is brought home though a bucket fix is asked for, or refused")
def _():
    m, p = SimpleNamespace(ext={"repairs": {}}), []
    s = {"repairs": {"known": True, "home": "returning", "lost": [{"id": 7}], "water": {"left": 2}},
         "thirst": {"list": [{"id": 1, "timer": 26000, "reason": "injured"}]}}
    R.repairs_rule(s, SimpleNamespace(cfg=CFG, memory=m, now=10 ** 6), p, [])
    assert [x.action["fix"] for x in p] == ["dry-buckets", "stuck-squad"], p
    assert refusal_key(p[0]) != refusal_key(p[1])


@test("bolts unread: a month's grace, then a barracks again; read once more: the range alone")
def _():
    B = head("test_113_forums_bow_range.py")
    m, back = Memory(), {"type": "squad_barracks", "squad_id": 200, "zone_id": 249, "walk": True}

    def rooms(day, **kw):
        return B["rooms"](B["fort_b"](day, barracks=False, **kw), m)
    assert rooms(0, ammo=None) == [] == rooms(20, ammo=None)
    assert rooms(29, ammo=None) == [back]
    assert rooms(30) == []


@test("a piece the game refuses at two tiles gives way to the next one")
def _():
    need_lua()
    rt, W, E, _put = head("test_111_court_suite.py")["world"]()
    rt.globals().W, rt.globals().E = W, E
    out = rt.execute(r"""
      W.unit(5) W.room('Bedroom', 1, 3, 5)
      local a, b = W.item('CABINET', 90), W.item('CABINET', 10)
      local build, tries = E.GAME.build, 0
      E.GAME.build = function(what, it, ...) if it == a then tries = tries + 1 return nil, 'no' end return build(what, it, ...) end
      local r = W.furnish{unit_id = 5, what = 'Cabinet'}
      return r.ok, r.item_id == b.id, tries
    """)
    assert out == (True, True, 2), out


if __name__ == "__main__":
    finish()
