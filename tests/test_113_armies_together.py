"""(0.113 armies) The squads go out as one, the other gates are kept, the dangerous stand first on the lists.
The odds, squads and ways of the staged fights of 25 Dec 2026 (ev/game1, game3: goblins, 2 squads at 5.1x).

    python3 tests/test_113_armies_together.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402
import test_111_muster_fight as F  # noqa: E402  (puts brain/ on the path)

import planner_muster as MU  # noqa: E402
import planner_muster_march as MA  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import Proposal  # noqa: E402
from planner_matchup import losses_turned  # noqa: E402

CFG, IDS = F.CFG, F.IDS


def scene(foes=None, **kw):
    s = F.scene(foes or F.goblins(), **kw)
    s["muster"]["march"] = {"given": 0}
    return s


def orders(s, ids, m=None, cfg=CFG):
    m = m or Memory()
    MU._book(m).update(last=s["wall_time"] - 8.0, last_t=F.T.abs_tick(s) - 700)
    MU.note_cycle(s, m, cfg)
    by = {q["id"]: q for q in s["military"]["squads"]}
    props, notes = F.T.attack([by[i] for i in ids], IDS), []
    MU.muster_filter(s, m, cfg, props, notes)
    MA.guard_rule(s, m, cfg, props, notes)
    return props, m, notes


def of(props, typ):
    return [p.action for p in props if p.action["type"] == typ]


@test("two squads sent at once at 5x: one order gathers both at the gate they come to, after their kill orders")
def _():
    p, _m, _n = orders(scene(), (214, 215))
    assert [a["squad_id"] for a in of(p, "squad_orders")] == [214, 215]
    assert of(p, "muster_march") == [{"type": "muster_march", "squads": [214, 215], "x": 131, "y": 133, "z": 164}], p
    kinds = [x.action["type"] for x in sorted(p, key=lambda x: x.priority)]
    assert kinds.index("muster_march") > max(i for i, k in enumerate(kinds) if k == "squad_orders")
    assert not of(orders(scene(), (214, 215), cfg=dict(CFG, muster_march_on=False))[0], "muster_march")
    old = scene()
    del old["muster"]["march"]
    assert not of(orders(old, (214, 215))[0], "muster_march"), "an older bridge"


@test("the losses: a third of those who went, not of the squad with the unarmed who stayed inside")
def _():
    qs = [F.squad(*r) for r in F.SQUADS]
    qs[3]["power"].update(in_hand=6, weapons={"iron": 6})
    p, m, _n = orders(scene(squads=qs), (203,))
    assert m.ext["muster"]["went"] == {"203": [10, 6]}, m.ext["muster"]
    q = dict(qs[3], members=8, ai_orders=1, orders=1, kill_ids=IDS)
    s = scene(squads=[q])
    assert not losses_turned([q], {"203": 10}, CFG), "2 of 10"
    MA.note_stayed(s, m, CFG)
    q = s["military"]["squads"][0]
    assert "2 of the 6" in losses_turned([q], {"203": 10}, CFG)
    q.update(kill_ids=[], members=8)
    MA.note_stayed(s, m, CFG)
    assert m.ext["muster"]["went"] == {}


@test("engineers and rams first; of two squads the second gets those alone, when the first beats them all")
def _():
    s = scene()
    s["defence"] = {"army": {"ok": True, "kinds": {}, "digs": [], "units": [{"id": IDS[3], "kind": "ram"}, {"id": IDS[4], "kind": "engineer"}]}}
    a = of(orders(s, (203, 206))[0], "squad_orders")
    assert a[0]["kill"][:2] == [IDS[4], IDS[3]] and len(a[0]["kill"]) == 5 and a[1]["kill"] == [IDS[4], IDS[3]], a
    a = of(orders(s, (192, 201))[0], "squad_orders")          # recruits: neither beats them alone
    assert all(len(x["kill"]) == 5 for x in a), a
    a = of(orders(s, (203, 206), cfg=dict(CFG, muster_danger_on=False))[0], "squad_orders")
    assert all(x["kill"] == IDS for x in a), a


@test("the crossbows at the gate they come at, a squad at the other open gate; both stay a day after the last, then leave")
def _():
    p, m, _n = orders(scene(), (214, 215))
    got = of(p, "squad_station")
    assert [(a["squad_id"], a["x"]) for a in got] == [(200, 131), (203, 106)], got
    s = scene()
    s["entrances"]["entrances"][1]["closed"] = True
    assert [a["squad_id"] for a in of(orders(s, (214, 215))[0], "squad_station")] == [200], "a shut gate needs nobody"
    s = scene()
    s["siege"] = {"entrances": [{"id": 1, "posts": 3}]}
    assert of(orders(s, (214, 215))[0], "archer_post") == [{"type": "archer_post", "entrance_id": 1, "squads": [200]}]
    assert not of(orders(scene(F.goblins()[:3]), (214,))[0], "squad_station"), "three: nobody at the gates"
    assert not [a for a in of(orders(scene(F.goblins(great_danger=True)), (214, 215))[0], "squad_station") if a["what"] == "the gate"]

    def later(ticks, foes, dead=False):
        s = scene(foes)
        s["date"]["tick"] = int(s["date"].get("tick") or 0) + ticks
        for q in s["military"]["squads"]:
            r = m.ext["muster"].get("guard", {}).get(str(q["id"]))
            if r:
                q.update(ai_orders=1, orders=1, stationed=dict(r["at"]))
        props, notes = [], []
        MA.guard_rule(s, m, CFG, props, notes)
        return props, notes, s
    gone = [dict(F.goblins()[0], id=1, name="Elk", invader=False)]
    props, notes, s = later(700, gone)
    assert not props and "in case more come" in notes[0], (props, notes)
    from planner_squad_owner import owner_holds
    q = next(q for q in s["military"]["squads"] if q["id"] == 203)
    m.claims = {"squads": {"203": {"rule": "muster", "what": "post", "at": dict(q["stationed"]), "t": 0}}}
    assert "keeps a gate" in owner_holds(s, m, CFG, q)
    from planner_holdfast import _free
    assert 203 in [x["id"] for x in _free(s, {q["id"]: q}, set(), CFG, m)], "free for a fight all the same"
    props, _n, _s = later(1300, gone)
    assert sorted(p.action["squad_id"] for p in props) == [200, 203] and all(p.action["clear"] for p in props), props
    assert MA.guarding(m) == {200, 203}, "on record till they are seen gone"
    props, _n, _s = later(1900, gone)
    assert sorted(p.action["squad_id"] for p in props) == [200, 203], "a recall that never went: asked again"
    s["military"]["squads"] = [F.squad(*r) for r in F.SQUADS]
    s["date"]["tick"] = int(s["date"].get("tick") or 0) + 1900
    MA.note_stayed(s, m, CFG)
    props = []
    MA.guard_rule(s, m, CFG, props, [])
    assert not props and not MA.guarding(m), (props, m.ext["muster"])


@test("a guard the game never posted, or sent to the fight, is a guard no more")
def _():
    p, m, _n = orders(scene(), (214, 215))
    s = scene()
    s["date"]["tick"] = int(s["date"].get("tick") or 0) + 600
    props = F.T.attack([q for q in s["military"]["squads"] if q["id"] == 203], IDS)
    MA.guard_rule(s, m, CFG, props, [])
    assert 203 not in [int(k) for k in m.ext["muster"]["guard"]] and "200" in m.ext["muster"]["guard"], m.ext["muster"]


@test("the whole planner at the first look: the march goes with the orders and is picked in the same cycle, after them")
def _():
    import copy
    import planner
    import test_110_first_game as G
    s = G.night()
    foes = F.goblins()
    s["others_on_map"].update(threats=foes, threats_that_can_reach_dwarves=5)
    s["military"].update(squads=[F.squad(*r) for r in F.SQUADS], soldiers=66)
    s["civ_alert"] = False
    s["entrances"].update(armed=False, stranded=[], stranded_total=0, entrances=copy.deepcopy(F.GATES))
    s["muster"] = scene(foes)["muster"]
    m = Memory()
    planner.note_cycle(s, m, CFG)
    done = [p.action for p in planner.select(planner.plan(s, m, CFG)[0], s, m)[0]]
    kinds = [a["type"] for a in done]
    assert kinds.count("muster_march") == 1 and kinds.index("muster_march") > max(i for i, k in enumerate(kinds) if k == "squad_orders"), kinds
    assert [a["squad_id"] for a in done if a["type"] == "squad_station"] == [203], done
    assert any(a["type"] == "archer_post" and a["squads"] == [200] for a in done), kinds


# --- the game's side: the fort's soldiers walk, 9 ticks a tile, the goblins too ------------------------

EXTRA = r"""
local src = ...
MODS['ai-wounded'] = {bleeds = function(u) return u.bleeds == true end, blood = function() return 1 end}
MODS['ai-gates'].visible_dangers = nil
E = MODS['ai-muster-call']                       -- (its environment: the same world)
local env = setmetatable({}, {__index = E})
env.df = setmetatable({unit = {find = function(id) return UNITS[id] or GOBS[id] end}}, {__index = E.df})
env.dfhack = setmetatable({units = {isActive = function() return true end, isDead = function(u) return u.dead == true end,
    isHidden = function() return false end, getPosition = function(u) return u.x, u.y, u.z end,
    getCitizens = function() return FOLK end}}, {__index = E.dfhack})
env._ENV = env
GOBS, FOLK = {}, {}
env.WATCH = false
assert(load(src, 'ai-muster-march', 't', env))()
MODS['ai-muster-march'] = env
function gob(id, x, y) GOBS[id] = {id = id, x = x, y = y, z = 5, flags1 = {}} end
function send(sid) local l = {} for id in pairs(GOBS) do l[#l + 1] = id end SQ[sid].orders:insert('#', {kill = true, ai = true, units = l}) end
local function toward(a, b) local n = 0
    if a.x ~= b.x then a.x = a.x + (b.x > a.x and 1 or -1) end
    if a.y ~= b.y then a.y = a.y + (b.y > a.y and 1 or -1) end end
local function far(a, b) return math.max(math.abs(a.x - b.x), math.abs(a.y - b.y)) end
-- ticks of the game: everybody walks (his own order first, then the squad's); returns the first blow {after, together}
function play(ticks, goblins_come, stop)
    for t = 1, ticks do
        NOW = NOW + 1
        if t % 25 == 0 then local f = table.remove(TIMERS) if f then f() end end
        if t % 9 == 0 then
            for sid, sq in pairs(SQ) do for _, p in ipairs(sq.positions) do
                local u, own = UNITS[p.who], #p.orders > 0 and p.orders[0] or nil
                local best
                for _, g in pairs(GOBS) do if not g.dead and (not best or far(g, u) < far(best, u)) then best = g end end
                if own then toward(u, own.pos) elseif #sq.orders > 0 and best and far(best, u) > 1 then toward(u, best) end
            end end
            for _, g in pairs(GOBS) do if goblins_come then toward(g, goblins_come) end end
        end
        for _, g in pairs(GOBS) do for _, a in pairs(UNITS) do
            if stop and not g.dead and far(a, g) <= 1 then
                local n = 0
                for _, b in pairs(UNITS) do if far(b, a) <= 5 then n = n + 1 end end
                return t, n
            end end end
    end
end
return env
"""

# two squads of eight, strung out through the fort: from 5 to 110 tiles behind the gate (x 0)
MEN = "for i = 0, 7 do man(1, 10 + i, 5 + i * 15, 4) man(2, 20 + i, 12 + i * 14, 4) end\n"


def world(setup):
    need_lua()
    L, _C, g = F.world("")
    # (a longer hall: F's is 20 tiles)
    L.execute("local G = MODS['ai-gates'] for x = 21, 130 do for y = 0, 8 do G.GATES.inside[x .. ',' .. y .. ',5'] = true end end")
    A = L.eval("function(s, a) return assert(load(s))(a) end")(EXTRA, (ROOT / "lua" / "ai-muster-march.lua").read_text(encoding="utf-8"))
    L.execute(setup)
    return L, A, g


def first_blow(march, foes, come="{x = 0, y = 4}"):
    L, A, g = world(MEN + foes + "send(1) send(2)")
    if march:
        r = A.set(L.table(1, 2), L.table(x=6, y=4, z=5))
        assert r.ok and r.gather == 16, dict(r)
    return g.play(4000, L.eval(come) if come else None, True), A, g


GOBLINS = "for i = 0, 4 do gob(900 + i, -90 - i, 4) end\n"


@test("lua: five goblins 90 tiles off, 16 soldiers strung out over 110: 1 or 2 at the first blow before, now most of them")
def _():
    (t0, before), _A, _g = first_blow(False, GOBLINS)
    (t1, after), A, _g = first_blow(True, GOBLINS)
    print(f"      coming: {before} together after {t0} ticks; as one: {after} after {t1}")
    assert before <= 2 and after >= 8, (before, after)
    p = A.report().parties[1]
    assert p.stage == "out" and p.near >= 11 and p.of == 16, dict(p)
    (t0, before), _A, _g = first_blow(False, GOBLINS, None)
    (t1, after), A, _g = first_blow(True, GOBLINS, None)
    print(f"      standing off: {before} after {t0} ticks; as one: {after} after {t1}")
    assert before <= 2 and after >= 8 and A.report().parties[1].why == "together, and the enemy does not come"
    # already close: no more than FRIENDS are waited for, and the gate is not shut on them
    (t0, before), _A, _g = first_blow(False, "gob(900, -40, 4)\n")
    (t1, after), A, _g = first_blow(True, "gob(900, -40, 4)\n")
    print(f"      40 tiles off: {before} after {t0} ticks; as one: {after} after {t1}")
    assert before == 1 and after >= 3 and t1 < 600, (before, after, t1)


@test("lua: an enemy inside, or one of ours at grips: nobody is held; the kill order gone, a halt or the last enemy: every order off")
def _():
    L, A, g = world(MEN + GOBLINS + "send(1) send(2) GOBS[900].x = 60")
    A.set(L.table(1, 2), L.table(x=6, y=4, z=5))
    assert A.report().parties[1].why == "an enemy is inside" and not L.eval("#SQ[1].positions[1].orders > 0")
    L, A, g = world(MEN + GOBLINS + "send(1) send(2) FOLK = {{x = -84, y = 4, z = 5, military = {squad_id = -1}}}")
    A.set(L.table(1, 2), L.table(x=6, y=4, z=5))
    g.play(230, None, False)
    assert A.report().parties[1].why == "one of ours is at grips" and A.report().parties[1].waited <= 225
    for end in ("SQ[1].orders:erase(0) SQ[2].orders:erase(0)", "HALT = true", "for _, u in pairs(GOBS) do u.dead = true end"):
        L, A, g = world(MEN + GOBLINS + "send(1) send(2)")
        A.set(L.table(1, 2), L.table(x=6, y=4, z=5))
        L.execute(end)
        g.play(30, None, False)
        assert A.report().parties is None and A.report().given == A.report().ended == 16, (end, dict(A.report()))
        assert L.eval("(function() local n = 0 for _, q in pairs(SQ) do for _, p in ipairs(q.positions) do n = n + #p.orders end end return n end)()") == 0


@test("lua: left alone: a soldier on the player's order, one without a weapon, a thirsty or mad one, one who is outside")
def _():
    L, A, g = world(MEN + GOBLINS + """send(1) send(2)
        SQ[1].positions[1].orders:insert('#', {player = true, move = true, pos = {x = 9, y = 9, z = 5}})
        UNITS[11].ready = false UNITS[12].thirsty = true UNITS[13].mad = true UNITS[14].x = -20""")
    r = A.set(L.table(1, 2), L.table(x=6, y=4, z=5))
    assert r.gather == 11, dict(r)
    assert not A.set(L.table(7), L.table(x=6, y=4, z=5)).ok, "no such squad"


@test("lua: who runs is not followed past 40 tiles from the gate; one who stands there is; the bleeding goes back behind three others")
def _():
    near = "for i = 0, 3 do man(1, 10 + i, 3 + i, 4) end gob(900, -30, 4) send(1)\n"
    L, A, g = world(near)
    A.set(L.table(1), L.table(x=6, y=4, z=5))
    g.play(30, None, False)
    assert A.report().parties[1].stage == "out"
    # he runs as fast as they do, 30 tiles ahead
    g.play(900, L.eval("{x = -400, y = 4}"), False)
    x = [L.eval(f"UNITS[{i}].x") for i in range(10, 14)]
    assert A.report().back == 4 and min(x) > -60, (dict(A.report()), x)
    L, A, g = world(near.replace("-30", "-80"))
    A.set(L.table(1), L.table(x=6, y=4, z=5))
    t, n = g.play(3000, None, True)
    assert n == 4 and A.report().back == 0, (t, n)
    L, A, g = world(near)
    A.set(L.table(1), L.table(x=6, y=4, z=5))
    g.play(120, None, False)
    L.execute("UNITS[10].bleeds = true")
    g.play(60, None, False)
    assert A.report().hurt == 1 and L.eval("UNITS[10].x") > L.eval("UNITS[11].x"), dict(A.report())
    L.execute("UNITS[11].bleeds = true")
    g.play(30, None, False)
    assert A.report().hurt == 1, "two left with him: he stays"


@test("lua: a fault takes every order off, and the squads go as the kill order says")
def _():
    L, A, g = world(MEN + GOBLINS + "send(1) send(2)")
    A.set(L.table(1, 2), L.table(x=6, y=4, z=5))
    L.execute("MODS['ai-feat-muster'].needy = function() error('x') end")
    g.play(60, None, False)
    r = A.report()
    assert r.errors == 1 and r.parties is None and r.given == r.ended, dict(r)


# the five fights with goblins or zombies outside in the journals of 25 Dec (ev/game3): ticks from the enemy to the
# gate as the order says, and the squads sent; each soldier within 25 tiles of where his squad was read that day
FOUGHT = ((864, (206, 215)), (621, (203, 206)), (945, (203, 206)), (1062, (206, 214)), (1107, (203, 206)))


@test("lua: the fights in the journals of 25 Dec again: 4 at most at the first blow as they went, a troop now, none much later")
def _():
    way = {203: 64, 206: 64, 214: 37, 215: 37}
    rows = []
    for foe, sent in FOUGHT:
        men = "".join(f"man({q}, {q * 100 + i}, {max(1, way[q] - 25 + i * 5)}, 4) " for q in sent for i in range(7 if q == 215 else 10))
        go = men + f"for i = 0, 4 do gob(900 + i, -{foe // 9} - i, 4) end " + "".join(f"send({q}) " for q in sent)
        res = []
        for together in (False, True):
            L, A, g = world(go)
            if together:
                A.set(L.table(*sent), L.table(x=6, y=4, z=5))
            t, n = g.play(4000, L.eval("{x = 0, y = 4}"), True)
            res += [n, t]
        rows.append(res)
        print(f"      enemy {foe} ticks off, squads {sent}: {res[0]} together after {res[1]} ticks; as one {res[2]} after {res[3]}")
    assert all(r[0] <= 4 and r[2] >= 8 and r[3] - r[1] < 600 for r in rows), rows


@test("(review) lua: one who thirsts leaves the gathering: his order goes, the squad's own stay; at the end none is left")
def _():
    L, A, g = world(MEN + GOBLINS + "send(1) send(2)")
    A.set(L.table(1, 2), L.table(x=6, y=4, z=5))
    L.execute("UNITS[10].thirsty = true")
    g.play(50, None, False)
    count = "(function(s) local n = 0 for _, p in ipairs(SQ[s].positions) do n = n + #p.orders end return n end)"
    assert A.report().parties[1].stage == "gather"
    assert (L.eval(count + "(1)"), L.eval(count + "(2)")) == (7, 8), (L.eval(count + "(1)"), L.eval(count + "(2)"))
    A.stop(True)
    assert (L.eval(count + "(1)"), L.eval(count + "(2)")) == (0, 0)


@test("(review) nothing on the book yet: a guard posted is on record; muster_on off: nobody is posted")
def _():
    s = scene()
    for on, want in ((True, [200, 203]), (False, [])):
        m = Memory()
        m.ext = {}
        props = []
        MA.guard_rule(s, m, dict(CFG, muster_on=on), props, [])
        assert sorted(p.action["squad_id"] for p in props) == want, (on, props)
        assert sorted(MA.guarding(m)) == want, (on, m.ext)


@test("(round 2) a guard named by an order that may be held stays on record; its gate gets no second squad")
def _():
    p, m, _n = orders(scene(), (214, 215))
    s = scene()
    s["date"]["tick"] = int(s["date"].get("tick") or 0) + 600
    for q in s["military"]["squads"]:
        r = m.ext["muster"]["guard"].get(str(q["id"]))
        if r:
            q.update(ai_orders=1, orders=1, stationed=dict(r["at"]))
    props = F.T.attack([q for q in s["military"]["squads"] if q["id"] == 203], IDS)
    MA.guard_rule(s, m, CFG, props, [])
    assert MA.guarding(m) == {200, 203} and len(props) == 1, (m.ext["muster"], props)
    q = next(q for q in s["military"]["squads"] if q["id"] == 203)
    q.update(kill_ids=IDS, stationed=None)
    MA.note_stayed(s, m, CFG)
    assert MA.guarding(m) == {200}, "seen on the kill order, before the planning"


@test("(round 2) a squad picked for a mission in this cycle keeps no gate")
def _():
    s, m = scene(), Memory()
    props = [Proposal("mission", {"type": "send_mission", "goal": "raid", "site_id": 1, "squad_ids": [200, 203]}, "x", 7)]
    MA.guard_rule(s, m, CFG, props, [])
    got = [a["squad_id"] for a in of(props, "squad_station")]
    assert got and not {200, 203} & set(got), got


@test("(round 2) half of those out wounded: judged without the ones inside, and without the wounded who stayed there")
def _():
    def turned(members, sent, before, now):
        qs = [F.squad(*r) for r in F.SQUADS]
        qs[3]["power"].update(in_hand=sent, weapons={"iron": sent}, wounded=before)
        _p, m, _n = orders(scene(squads=qs), (203,))
        q = dict(qs[3], members=members, ai_orders=1, orders=1, kill_ids=IDS, power=dict(qs[3]["power"], wounded=now))
        s = scene(squads=[q])
        MA.note_stayed(s, m, CFG)
        return losses_turned(s["military"]["squads"], {"203": 10}, CFG)
    assert turned(10, 4, 0, 2) == "2 of the 4 soldiers out are wounded"
    assert not turned(10, 4, 0, 1)
    assert not turned(10, 4, 3, 3), "three lay wounded at home before"
    assert turned(10, 4, 3, 5) == "2 of the 4 soldiers out are wounded"


@test("(round 2) lua: sent back from the chase he stays inside while the enemy is far; out again when it is back or one of ours is at grips")
def _():
    men = "for i = 0, 3 do man(1, 10 + i, 3 + i, 4) end gob(900, -30, 4) send(1)\n"
    inside = "(function() local n = 0 for i = 10, 13 do if UNITS[i].x >= 0 then n = n + 1 end end return n end)()"
    for then, out in (("", 4), ("GOBS[900].x = -20", 0), ("FOLK = {{x = GOBS[900].x, y = 4, z = 5, military = {squad_id = -1}}}", 0)):
        L, A, g = world(men)
        A.set(L.table(1), L.table(x=6, y=4, z=5))
        g.play(900, L.eval("{x = -400, y = 4}"), False)
        g.play(900, None, False)
        assert L.eval(inside) == 4 and A.report().back == 4, (dict(A.report()), L.eval(inside))
        L.execute(then)
        g.play(400, None, False)
        assert L.eval(inside) == out and A.report().back == 4, (then, dict(A.report()), L.eval(inside))


@test("(round 2) lua: a squad given another kill order is out of the old march; the other squad's goes on")
def _():
    L, A, g = world(MEN + GOBLINS + "send(1) send(2)")
    A.set(L.table(1, 2), L.table(x=6, y=4, z=5))
    assert A.let_go(1) == 8
    L.execute("SQ[1].orders:erase(0) send(1)")
    g.play(60, None, False)
    count = "(function(s) local n = 0 for _, p in ipairs(SQ[s].positions) do n = n + #p.orders end return n end)"
    assert (L.eval(count + "(1)"), L.eval(count + "(2)")) == (0, 8)
    assert list(A.report().parties[1].squads.values()) == [2]


if __name__ == "__main__":
    finish()
