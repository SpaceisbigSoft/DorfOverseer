"""(0.109.4) An army that came to talk: told, never answered; at poor odds left alone, at good ones attacked as before; a
squad at its post goes to drink; the siege summary counts the last cycle's dead. python3 tests/test_1094_parley.py"""
from __future__ import annotations

import copy
import sys

from harness import ROOT, finish, need_lua, test

sys.path.insert(0, str(ROOT / "brain"))
import features  # noqa: E402
import planner_parley as PP  # noqa: E402
import scenario_siege as SC  # noqa: E402
from planner import PLANNER_CONFIG as CFG, Memory, plan  # noqa: E402
from planner_siege_watch import siege_journal  # noqa: E402

DAY, YEAR = 1200, 403200
CIV = "The Aqua Doom"


def ask(s, n=30, **kw):
    s["parley"] = {"ok": True, "armies": [dict({"id": 5, "civ": 294, "name": CIV, "n": n,
                                                "ids": [7000 + i for i in range(n)]}, **kw)]}
    s["artifacts"] = {"artifacts": [{"name": "The Tactics of Flaying", "claimed_by": [CIV]}, {"name": "Handleidol"}]}
    return s


def fort(day, dist=150, n=30, power=30.0, talk=True, **kw):
    s = SC.at(SC.base_state(power=power), day, SC.army(n, dist), **kw)
    return ask(s, n) if talk else s


def orders(ps):
    """The kill orders at the army."""
    return [p for p in ps if p.action.get("type") == "squad_orders" and set(p.action.get("kill") or []) & set(range(7000, 7100))]


def sent(ps):
    return orders(ps) + [p for p in ps if p.action.get("type") == "squad_station"]


def rec(m):
    return m.ext["parley"]["a"]["5"]


def off(**kw):
    """The config changed for one plan()."""
    class C:
        def __enter__(self): self.old = {k: CFG[k] for k in kw}; CFG.update(kw)
        def __exit__(self, *a): CFG.update(self.old)
    return C()


@test("a weak fort, the real planner: from day 4 the all-out attack goes at them; not while they ask for a parley")
def _():
    went = {}
    for name, talk, on in (("no parley", False, True), ("switched off", True, False), ("parley", True, True)):
        m, went[name] = Memory(), []
        with off(parley_on=on, siege_hold_on=False):      # (0.109.5: the days alone, as in 0.109.4)
            for i in range(14):
                props, _c, notes = SC.cycle(fort(i * 0.5, talk=talk), m)
                if sent(props):
                    went[name].append(i * 0.5)
        if name == "parley":
            notes = PP.note_cycle(fort(7), m, CFG)
            assert any(n.startswith("[you] an army of The Aqua Doom (30 invaders) asks for a parley: most likely for "
                                    "The Tactics of Flaying") and "never does" in n and "stay in" in n for n in notes), notes
            assert 0 < PP.odds(fort(0), m, CFG, SC.army(30, 150)) < 1, "poor odds"
    assert went["no parley"] and went["no parley"][-1] >= 4 and went["switched off"] == went["no parley"], went
    assert went["parley"] == [], went


@test("a strong fort goes at once, as before; and so would the fort of 24 Dec at all three sieges' odds")
def _():
    m = Memory()
    a = [p.action for p in sent(SC.cycle(fort(0, power=500.0), m)[0])]
    b = [p.action for p in sent(SC.cycle(fort(0, power=500.0, talk=False), Memory())[0])]
    assert a and a == b and not PP.held(m, CFG), (a, b)
    # its squads by the report of that day; the odds the rules said were of the parties named here
    pw = {192: 17.2, 200: 46.1, 201: 25.5, 203: 133.4, 206: 122.4, 214: 76.4, 215: 71.7}
    rows = SC.army(49, 150)
    s = fort(0)

    def x(ids):
        s["military"]["squads"] = [{"id": i, "members": 10, "power": {"power": pw[i], "armed": 10}} for i in ids]
        return PP.odds(s, m, CFG, rows)
    for party, said in (((203, 206, 214, 215), 1.2), ((203, 206, 214), 1.0), ((203, 206, 214), 1.0)):
        whole = x(pw) / x(party) * (said - 0.05)                  # (the log rounds: at its lowest)
        assert whole >= CFG["parley_go_ratio"] + 0.1, (party, whole)


@test("it ends at once: the flag drops, one comes near, a caravan or a citizen struck, a squad out, no drink; far again and a day on it holds")
def _():
    def after(change):
        m = Memory()
        SC.cycle(fort(0), m)
        assert PP.held(m, CFG) == {"5"}, m.ext
        s = fort(0.2)
        change(s, m)
        PP.note_cycle(s, m, CFG)
        return m

    def one_near(s, m): s["others_on_map"]["threats"][3]["distance_to_nearest_dwarf"] = 35
    def unread(s, m): s["others_on_map"]["threats"][3].pop("distance_to_nearest_dwarf")
    def other(s, m): s["others_on_map"]["threats"].append(dict(SC.army(1, 20)[0], id=9))      # another band's
    def dropped(s, m): s["parley"] = {"ok": True, "armies": []}
    def failed(s, m): s["_errors"] = {"parley": "x"}
    def absent(s, m): s.pop("parley")
    def caravan(s, m): s["field_watch"]["caravan"] = [{"id": 7001, "distance": 3}]
    def killed(s, m): m.citizen_killers = {"7001": {"tick": 148 * YEAR + s["date"]["tick"], "name": "x"}}
    def out(s, m): s["military"]["squads"][0].update(kill_ids=[7001], ai_orders=1, orders=1)
    def dry(s, m): s["civ_alert"], m.shelter_supply, m.holdfast["siege"] = True, {"no_water": "no drink"}, {"since": 1}
    for f in (one_near, unread, other, dropped, failed, absent, caravan, killed, out, dry):
        m = after(f)
        assert not PP.held(m, CFG) and not PP.standing(fort(0.2), m, CFG), f.__name__
    m = after(one_near)
    PP.note_cycle(fort(0.6, 40), m, CFG)                           # not far enough again
    PP.note_cycle(fort(1.0), m, CFG)
    assert not PP.held(m, CFG), "a day first"
    PP.note_cycle(fort(1.7), m, CFG)
    assert PP.held(m, CFG) == {"5"}, m.ext


@test("no chattering: let go at 1.25x, in again only under 1.0x, a day between two turns; the lines are told once")
def _():
    m, seen, lines = Memory(), [], []
    base = PP.odds(fort(0, power=100.0), m, CFG, SC.army(30, 150))
    for i, want in enumerate((0.9, 1.2, 1.3, 1.1, 0.9, 1.3, 1.1, 1.05, 0.9, 0.9, 0.9, 0.9)):
        s = fort(i * 0.4, power=100.0 * want / base)
        features.note_cycle(s, m, CFG, i)
        lines += [e for e in features.journal(s, m, CFG) if e["kind"] == "parley"]
        seen.append(bool(PP.held(m, CFG)))
    #      0.9   1.2   1.3 (too soon) 1.1   0.9   1.3    1.1    1.05   0.9 (day 3.2: a day on)
    assert seen == [True, True, True, True, True, False, False, False, True, True, True, True], seen
    assert [e["what"] for e in lines] == ["asks", "waits", "as usual", "waits"], lines
    s = fort(9)
    s["parley"]["armies"] = []
    features.note_cycle(s, m, CFG, 99)
    end = [e for e in features.journal(s, m, CFG) if e["kind"] == "parley"]
    assert [e["what"] for e in end] == ["over"] and "after 9.0 days" in end[0]["text"] and not m.ext["parley"], (end, m.ext)


@test("the words: the artifact DF wrote down, the petition's end, nothing known")
def _():
    def text(**kw):
        m = Memory()
        s = ask(fort(0), **kw)
        if kw.get("name", 1) is None:
            s["artifacts"] = {}
        return PP.note_cycle(s, m, CFG)[0]
    t = text(demand={"id": 4, "name": "Handleidol"}, until_=149 * YEAR + 30 * DAY)
    assert "they want Handleidol; the petition runs until 3 Slate 149" in t, t
    t = text(name=None)
    assert "an army of an unknown people" in t and "can't be read" in t and "isn't known" in t, t


@test("another enemy beside them is fought as ever: only the army's own ids leave the order")
def _():
    from planner_core import Proposal
    m, s = Memory(), fort(0)
    PP.note_cycle(s, m, CFG)
    ps = [Proposal("squad_attack", {"type": "squad_orders", "squad_id": 11, "kill": [7001, 9]}, "x", 0),
          Proposal("squad_attack", {"type": "squad_orders", "squad_id": 12, "kill": [7001]}, "x", 0),
          Proposal("squad_recall", {"type": "squad_orders", "squad_id": 12, "clear": True}, "x", 0),
          Proposal("guard_gate", {"type": "guard_gate", "squads": [12]}, "x", 0)]
    PP.parley_filter(s, m, CFG, ps, [])
    assert [p.action.get("kill") for p in ps] == [[9], None, None] and ps[2].rule == "guard_gate", ps


@test("the kitchen work under the alarm: at once for an army that waits, after three days for any other")
def _():
    from features import f_alarm
    from types import SimpleNamespace
    for talk, want in ((True, 1), (False, 0)):
        m, s = Memory(), fort(0.5, talk=talk)
        PP.note_cycle(s, m, CFG)
        s.update(civ_alert=True, civ_alert_shelter="ai", alarm_foes={"n": 0, "lurk": 0})
        m.ext["alarm"] = {"up": {"t": 148 * YEAR + 100 * DAY, "foes": {}}}
        ps = []
        f_alarm.work_rule(s, SimpleNamespace(memory=m, cfg=CFG), ps, [])
        assert len(ps) == want, (talk, ps)


@test("a thirsty squad on the gathering spot, enemies in reach but far: it goes to drink, one squad at a time; not with one near")
def _():
    from planner_squad_owner import note_order

    def play(dist=150, talk=False, parched=4, **kw):
        m, s = Memory(), fort(0, dist, talk=talk)
        m.claims = {}
        for q in s["military"]["squads"]:
            q.update(stationed={"x": 1, "y": 2, "z": 3}, ai_orders=1, orders=1, parched=parched, kill_ids=None)
            note_order(m.claims, "squad_attack", {"type": "squad_station", "what": "gather", "x": 1, "y": 2, "z": 3}, 1, [q["id"]])
            m.claims["squads"][str(q["id"])]["what"] = "muster"
        with off(**kw):
            ps, notes = plan(s, m)
        return s, m, [p for p in ps if p.rule == "squad_recall" and "thirsty" in p.reason]
    s, m, back = play()
    assert len(back) == 1 and "one squad at a time" in back[0].reason, back
    sid = back[0].action["squad_id"]
    s["military"]["squads"][0 if sid == 11 else 1].update(stationed=None, ai_orders=0, orders=0)
    ps = []
    PP.drink_rule(s, m, CFG, ps, [])
    assert ps == [], "the other waits"
    s["military"]["squads"][0 if sid == 11 else 1]["parched"] = None
    PP.drink_rule(s, m, CFG, ps, [])
    assert [p.action["squad_id"] for p in ps] == [23 - sid], ps
    assert not play(20)[2] and not play(parched=None)[2] and not play(parley_drink_on=False)[2]


@test("the siege summary counts the deaths of the cycle that ends it: ours, theirs, at the gate")
def _():
    def death(i, own=False):
        return dict({"kind": "death", "unit_id": i, "name": f"G{i}", "own_civ": own, "hostile": not own}, **SC.GATE)
    m, base = Memory(), SC.base_state()
    SC.cycle(SC.at(base, 0, SC.army(9, 60)), m)
    SC.cycle(SC.at(base, 0.1, SC.army(7, 60)), m, [death(7000), death(7001)])
    s = SC.at(base, 1.2, [])
    last = [death(i) for i in range(7002, 7009)] + [death(1, own=True)]
    from planner import note_cycle
    note_cycle(s, m)                                              # the overseer's order: this, the journal, then the atlas
    n = len(m.atlas["events"])
    [e] = [e for e in siege_journal(m, s, last) if e["what"] == "siege_summary"]
    assert (e["kills"], e["deaths"], e["gates"][0]["kills"]) == (9, 1, 9) and "9 enemies killed" in e["text"], e
    assert len(m.atlas["events"]) == n and "siege_ended" not in m.holdfast, "the atlas notes them itself, later"


@test("(review) the flag still stands and they wait no longer: the end passed (its petition gone too), refused, no more marked as waiting")
def _():
    m, end = Memory(), 148 * YEAR + int(103 * DAY)
    PP.note_cycle(ask(fort(0), until_=end, waits=30), m, CFG)
    assert PP.held(m, CFG) == {"5"}
    PP.note_cycle(ask(fort(2.9), waits=1), m, CFG)
    assert PP.held(m, CFG) == {"5"}, m.ext
    for s, why in ((ask(fort(3.1), waits=30), "run out"), (ask(fort(2.9), refused=True), "refused"), (ask(fort(2.9), waits=0), "no longer wait")):
        m2 = copy.deepcopy(m)
        PP.note_cycle(s, m2, CFG)
        assert not PP.held(m2, CFG) and not PP.standing(s, m2, CFG) and why in rec(m2)["why"], (why, m2.ext)
    m = Memory()
    PP.note_cycle(ask(fort(0), waits=0), m, CFG)                  # DF never marked one: that says nothing
    assert PP.held(m, CFG) == {"5"}


@test("(review) 16 of 49 stand there at the announcement (24 Dec): the whole army is weighed; after three days those who are here")
def _():
    m = Memory()
    with_size = lambda day: ask(fort(day, n=16, power=65.0), 16, size=49)
    assert PP.odds(fort(0, n=16, power=65.0), m, CFG, SC.army(16, 150)) >= CFG["parley_go_ratio"]
    assert not sent(SC.cycle(with_size(0), m)[0]) and PP.held(m, CFG) == {"5"}, m.ext
    PP.note_cycle(with_size(3.1), m, CFG)
    assert not PP.held(m, CFG), m.ext


@test("(review) two armies ask at once: the squads that would beat each alone are weighed against both")
def _():
    m, s = Memory(), fort(0, power=90.0)
    more = [dict(t, id=t["id"] + 50) for t in SC.army(30, 150)]
    assert PP.odds(s, m, CFG, SC.army(30, 150)) >= CFG["parley_go_ratio"]
    s["others_on_map"].update(threats=s["others_on_map"]["threats"] + more, threats_that_can_reach_dwarves=60)
    s["parley"]["armies"].append({"id": 6, "civ": 7, "name": "B", "n": 30, "ids": [t["id"] for t in more]})
    PP.note_cycle(s, m, CFG)
    assert PP.held(m, CFG) == {"5", "6"}, m.ext


@test("(review) a citizen killed by one of them ends it in the same cycle, by the overseer's own order; cycles over a day apart")
def _():
    from planner import note_cycle
    from planner_fliers import note_kills
    from planner_killer_hold import note_citizen_killers
    m, held = Memory(), []
    for day in (0, 1.1, 2.2):
        s = fort(day)
        ev = [{"kind": "death", "own_civ": True, "unit_id": 1, "killer_id": 7003, "killer_kind": "outsider"}] if day == 1.1 else []
        note_kills(s, m, ev)
        note_cycle(s, m)
        note_citizen_killers(s, m, ev)                            # (overseer_cycle: only after note_cycle)
        held.append(bool(PP.held(m, CFG)))
    assert held == [True, False, True], held


@test("(review) nobody leaves a post to drink with invaders at the shut gate; one who drank goes back to the gate with an enemy near")
def _():
    from planner_core import Proposal
    from planner_squad_owner import _wall, rest_filter
    s = fort(0, talk=False)
    s["others_on_map"]["threats"].append(dict(SC.army(1, 6)[0], id=9, can_reach_dwarves=False))
    for q in s["military"]["squads"]:
        q.update(guarding=True, ai_orders=1, orders=1, parched=4, kill_ids=None)
    m = Memory()
    m.claims = {"squads": {str(q["id"]): {"what": "gate", "rule": "guard_gate"} for q in s["military"]["squads"]}}
    ps = []
    PP.drink_rule(s, m, CFG, ps, [])
    assert ps == [], ps
    s["others_on_map"]["threats"].pop()
    PP.drink_rule(s, m, CFG, ps, [])
    assert len(ps) == 1, "the same without him"

    def back(dist, parched):
        s = fort(0, dist, talk=False)
        s["military"]["squads"][0]["parched"] = parched
        ps = [Proposal("guard_gate", {"type": "guard_gate", "squads": [11]}, "x", 0)]
        rest_filter(s, {"rest": {"11": _wall(s) - 1}}, CFG, ps, [])
        return bool(ps)
    assert [back(150, None), back(20, None), back(20, 4)] == [False, True, False]


@test("Lua: the flag, its units alive on the map, the artifact written down, the petition's end; nothing read is nothing said")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    run = lua.eval(r"""function(src, how)
      local function vec(t) return setmetatable({}, {__len = function() return #t end, __index = function(_, i) return t[i + 1] end,
        __ipairs = function() local i = -1 return function() i = i + 1 if t[i + 1] ~= nil then return i, t[i + 1] end end end}) end
      local function each(v)
        if v == nil then error('not read') end
        local m = getmetatable(v)
        if m then return m.__ipairs() end
        return ipairs(v)
      end
      local function u(id, inv, dead, art) return {id = id, flags4 = {invader_waits_for_parley = id == 2}, invasion_id = inv, dead = dead,
        status = {parleys = vec(art and {{invasion = inv, artifact = art}} or {})}} end
      local inv = {{id = 3, civ_id = 294, flags = {want_parley = false}}, {id = 5, civ_id = 294, size = 49, refused_demand_start_year = how == 'nopet' and 257 or -1, flags = {want_parley = true}},
                   {id = 6, civ_id = 7, flags = {want_parley = true}}}      -- 6: long gone, DF keeps the record
      local units = {u(1, 3), u(2, 5), u(3, 5, false, how == 'demand' and 77 or nil), u(4, 5, true), u(9, -1)}
      if how == 'noflag' then inv[2].flags = setmetatable({}, {__index = function() error('no field') end}) end
      local ag = {details = vec{{type = 4, year = 257, year_tick = 100, data = {Parley = {asker = 8, end_year = 257, end_season_tick = 9000}}}},
                  parties = vec{{id = 7, entity_ids = vec{1}}, {id = 8, entity_ids = vec{294}}}}
      local names = {[294] = 'The Aqua Doom', [77] = 'The Tactics of Flaying'}
      local function find(_, id) end
      local env = setmetatable({ipairs = each,
        df = {global = {plotinfo = {invasions = {list = vec(inv)}, petitions = how == 'nopet' and vec{} or vec{11}},
                        world = {units = {active = how ~= 'nounits' and vec(units) or nil}}},
              agreement = {find = function() return ag end}, agreement_details_type = {[4] = 'Parley'},
              historical_entity = {find = function(i) return {name = names[i]} end}, artifact_record = {find = function(i) return {name = names[i]} end}},
        dfhack = {df2utf = function(s) return s end, translation = {translateName = function(n) return n end},
                  units = {isDead = function(x) return x.dead == true end, isActive = function() return true end}}}, {__index = _G})
      assert(load(src, 'ai-feat-parley', 't', env))()
      return env.FEATURE.sections.parley({})
    end""")
    src = (ROOT / "lua" / "ai-feat-parley.lua").read_text(encoding="utf-8")

    def py(t):
        if not hasattr(t, "items"):
            return t
        d = {k: py(v) for k, v in t.items()}
        return [d[k] for k in sorted(d)] if d and all(isinstance(k, int) for k in d) else d
    assert py(run(src, "demand")) == {"ok": True, "armies": [{
        "id": 5, "civ": 294, "name": CIV, "n": 2, "ids": [2, 3], "size": 49, "waits": 1, "demand": {"id": 77, "name": "The Tactics of Flaying"},
        "petition": 11, "asked": 257 * YEAR + 100, "until_": 257 * YEAR + 9000}]}
    a = py(run(src, "nopet"))["armies"][0]
    assert "demand" not in a and "until_" not in a and a["n"] == 2 and a["refused"] is True, a
    assert py(run(src, "noflag")) == {"ok": True, "armies": {}} and py(run(src, "nounits"))["ok"] is False


if __name__ == "__main__":
    finish()
