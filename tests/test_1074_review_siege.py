"""(0.107.4) The outside review of the siege work and the messenger written in DF's data:
a lane's wall never shuts a pocket in, a flooded tile takes no trap, cages before the first
trap, a siege that comes into reach after the alarm's cap, no unarmed guard off the gate, no
squad after one outside; the messenger's pair whole or not at all, off unless asked for.

    python tests/test_1074_review_siege.py
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

need_lua()
import test_1071_outside as TO  # noqa: E402  (the fake World screen with DF's two lists)
import test_1072_siege as TS  # noqa: E402  (the fort, the flat map)
import planner_alarm as AL  # noqa: E402
import planner_messenger as ME  # noqa: E402
import planner_military_few as FEW  # noqa: E402
import planner_siege_lane as SL  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_core import Proposal  # noqa: E402
from planner_switch import wall_now  # noqa: E402

CFG = dict(PLANNER_CONFIG)
OPEN = ["o" * 40] * 8 + ["o" * 10 + "t" + "o" * 29] + ["o" * 40] * 10


def tiles(rows, *edits):
    m = [list(r) for r in rows]
    for x, y, c in edits:
        m[y][x] = c
    return ["".join(r) for r in m]


# a walled yard (x15-17, y4-6) whose one gap is x16 y7, where the lane's own wall goes
POCKET = tiles(OPEN, *[(x, 3, "#") for x in range(14, 19)], *[(x, y, "#") for x in (14, 18) for y in range(3, 8)],
               (15, 7, "#"), (17, 7, "#"))


def act(lua, env, **a):
    return env.FEATURE.actions.siege_lane(lua.table_from(dict(a, entrance_id=1)))


# --- the lane -------------------------------------------------------------------------------

@test("lua: no lane whose wall fills the one gap of a yard beside it; one closed already is no reason")
def _():
    lua, _, _, env = TS.rig(POCKET)
    r = TS.row_of(env)
    assert r.state == "none" and "close the way out of x" in r.why, dict(r)
    assert not act(lua, env, step="walls").ok and len(env.placed) == 0
    _, _, _, env = TS.rig(tiles(POCKET, (16, 7, "#")))
    assert (TS.row_of(env).state, TS.row_of(env).length) == ("possible", 6)


@test("lua: a wall is not put back where the ground has changed so that it would shut a yard in")
def _():
    lua, _, world, env = TS.rig()
    assert act(lua, env, step="walls").walls == 12
    lua.execute("local B = ...; for k in pairs(B) do B[k] = nil end", env.blds)
    built = tiles(POCKET, *[(x, y, "#") for x in range(15, 21) for y in (7, 9)], (16, 7, "o"))
    world.map[2] = lua.table_from(dict(enumerate(built)))
    assert TS.row_of(env).state == "broken"
    n = len(env.placed)
    r = act(lua, env, step="walls")
    assert r.rejected and "close the way" in r.error and len(env.placed) == n, dict(r)
    world.map[2] = lua.table_from(dict(enumerate(tiles(built, (16, 3, "o")))))     # the yard has another way out
    assert act(lua, env, step="walls").walls == 1


@test("lua: a flooded tile of the corridor is no free one: the survey counts what the traps can be put on")
def _():
    lua, _, world, env = TS.rig()
    assert TS.row_of(env).free == 3
    world.map[2] = lua.table_from(dict(enumerate(tiles(OPEN, *[(x, 8, "w") for x in (11, 12, 13)]))))
    assert TS.row_of(env).free == 0
    assert not act(lua, env, step="traps", n=4).ok


@test("the first cage is ordered with the first traps, not once one of them is built")
def _():
    got = TS.ask(SL.cage_rule, state="standing", traps={"planned": 4, "built": 0}, cages={"traps": 0, "empty": 0, "free": 0})
    assert got == [{"type": "work_order", "recipe": "wooden_cage", "amount": 4}], got
    assert TS.ask(SL.cage_rule, state="standing", traps={"planned": 4, "built": 0},
                  cages={"traps": 0, "empty": 0, "free": 4}) == []


# --- the alarm ------------------------------------------------------------------------------

def capped(n_then, drink=None, days=10):
    """The alarm lowered at its cap with n_then of 20 known goblins in reach."""
    s = TS.fort(0, "edge")
    s["civ_alert"] = True
    ids = [t["id"] for t in s["others_on_map"]["threats"]]
    for t in s["others_on_map"]["threats"][n_then:]:
        t["can_reach_dwarves"] = False
    if drink is not None:
        s["stocks"]["drink"] = drink
    m = Memory()
    m.ai_alert_raised, now = True, AL.abs_tick(s)
    AL._gov(m)["on"] = {"tick": now - days * 1200, "cause": "reach"}
    m.atlas = {"lockdown": {"new": now - 20 * 1200, "seen": ids}}
    why = AL.reach_alarm_over(s, m, CFG, ids[:n_then])
    assert why.startswith(AL.REACH_CAP_WHY), why
    AL.note_alarm_change(m, now, False, why, wall_now(s))
    s2 = TS.fort(0, "edge")
    s2["civ_alert"] = False
    return s2, m, ids


@test("twenty known goblins come into reach after the cap lowered the alarm for four: it sounds at once")
def _():
    s, m, ids = capped(4)
    assert AL.reach_raise_held(s, m, CFG, ids) == ""
    assert AL.reach_raise_held(s, m, CFG, ids[:5]), "a few far ones: as before"
    ons = [Proposal("threat_alert", {"type": "civ_alert", "on": True}, "20 threat(s) can reach the dwarves: Goblin", 0)]
    sw = type("S", (), {"record": lambda self: {"on": False, "at": wall_now(s)}})()
    assert AL.alarm_cause(ons[0].reason)[0] == "reach"
    assert AL._rehold(s, m, CFG, sw, ons) == ""
    few = copy.deepcopy(s)
    few["others_on_map"]["threats"] = few["others_on_map"]["threats"][:5]
    assert AL._rehold(few, m, CFG, sw, ons), "a few far ones wait out the hold"


@test("a siege the cap itself gave up on (its 56 days, or no drink) doesn't raise the alarm the next cycle")
def _():
    for kw in ({"days": 60}, {"drink": 0}):
        s, m, ids = capped(20, **kw)
        assert AL.reach_raise_held(s, m, CFG, ids), kw
    AL.note_alarm_change(m, AL.abs_tick(s), True, "x can reach the dwarves")
    assert "reach_capped_siege" not in AL._gov(m)


# --- the few and the guards -----------------------------------------------------------------

def squad(i, held, kill=None, **k):
    return dict({"id": i, "name": f"S{i}", "members": 3, "power": {"armed": 3, "weapons": {"axe": held}, "power": 3.0, "melee_power": 3.0,
                                                                  "best_skill": 5}, "ai_orders": 1 if kill else 0,
                 "orders": 1 if kill else 0, "kill_ids": kill}, **k)


def gob(i, **k):
    return dict({"id": i, "name": "Goblin", "race": "GOBLIN", "size": 60000, "can_reach_dwarves": True, "invader": True,
                 "distance_to_nearest_dwarf": 3}, **k)


@test("no guard without a weapon in hand leaves the gate, for a goblin or for a beast; the armed one does")
def _():
    from planner_muster import ready_n
    bare, armed = squad(1, 0, guarding=True), squad(2, 3, guarding=True)
    assert (ready_n(bare), ready_n(armed)) == (0, 3)
    t = {9: gob(9, size=6000)}          # (a goblin as the bridge writes it: the 60,000 of gob() is ten of them)
    for squads, want in (([bare], []), ([bare, armed], [2])):
        p: list = []
        FEW.guards_in({}, CFG, squads, [9], t, set(), p)
        assert [x.action["squad_id"] for x in p] == want
        assert [q["id"] for q in FEW.guards_at_beast(CFG, squads)] == want
    dry = squad(3, 3, guarding=True, parched=2)
    assert [q["id"] for q in FEW.guards_at_beast(CFG, [dry, armed])] == [2], "the parched last"
    assert [q["id"] for q in FEW.guards_at_beast(CFG, [dry])] == [3], "but he goes when he is the only one"


@test("the few on one inside and one outside: the one outside comes off the order; a right order isn't sent again")
def _():
    def go(kill, ins, others=()):
        rows = [gob(i) for i in (*ins, *others)]
        s, p = {"others_on_map": {"threats": rows}}, []
        old, FEW.in_hand = FEW.in_hand, lambda q: 2
        import planner_matchup
        om, planner_matchup.matchup = planner_matchup.matchup, lambda *a, **k: (2.0, "")
        try:
            assert FEW.few_rule(s, CFG, [squad(1, 2, kill)], list(ins), {t["id"]: t for t in rows}, set(ins), p, [])
        finally:
            FEW.in_hand, planner_matchup.matchup = old, om
        return [x.action["kill"] for x in p]
    assert go([1, 2], [1], [2]) == [[1]]
    assert go([1], [1], [2]) == [] and go([1, 77], [1]) == [], "a dead one on the list is nobody outside"
    many = list(range(1, 13))
    assert go(None, many) == [many[:10]] and go(many[:10], many) == [], "more than ten: sent once"
    assert go([1], [1, 2]) == [[1, 2]]


# --- the messenger --------------------------------------------------------------------------

def world(setup="", on=True):
    env, G = TO.world(setup)
    if on:
        env.DATA_TICK = True
    return env, G


def pair(G):
    ac = G.controllers[G.controllers._n - 1]
    return TO.ids(ac.assigned_epp_epp_id), TO.ids(ac.assigned_epp_entity_id)


@test("written only when asked for: off in the config, off in a bridge just loaded, and the brain turns it off")
def _():
    env, G = TO.TM.world(TO.DATA)
    assert env.DATA_TICK is False and CFG["missions_data"] is False
    r, last = TO.send(env, G)
    assert last.result == "sent" and TO.lst(last.tick_by)[0].by == "Led Glidedgorges" and last.data_why is None
    s = TO.TM.fort([])
    s["missions"]["send"].update(row_ticks=True, other_goals=False, data_tick=True)
    p: list = []
    ME.opts_rule(s, CFG, p, Memory())
    assert p and p[0].action["data_tick"] is False


# the entity goes on, the assignment doesn't; G.stuck: and nothing comes off again
HALF = r"""
local na2 = G.new_ac
G.new_ac = function(goal)
  na2(goal)
  local ac = G.controllers[#G.controllers - 1]
  rawset(ac.assigned_epp_epp_id, 'insert', function() error('no') end)
  if G.stuck then rawset(ac.assigned_epp_entity_id, 'erase', function() error('no') end) end
end
"""


@test("half a pair written: taken off, then the box; not to be taken off: stopped, no click, the brain writes none again")
def _():
    env, G = world(HALF)
    r, last = TO.send(env, G)
    assert last.result == "sent" and "error" in last.data_why and pair(G) == ([77], []), (dict(last), pair(G))
    env, G = world(HALF + "G.stuck = true")
    r, last = TO.send(env, G)
    assert last.result == "stopped" and last.reason == "data_left" and last.data_lost is True, dict(last)
    assert G.screen is None and not [c for c in TO.clicks(G) if c[1] < 5 and c[0] < 90], TO.clicks(G)
    assert last.tick_by is None


@test("a pair that can't be read while it settles: stopped with it taken off, never the box clicked on top of it")
def _():
    env, G = world(r"""
local f = G.env.df.army_controller.find
G.env.df.army_controller.find = function(id)
  local ac = f(id)
  if ac and not G.failed and ac.assigned_epp_epp_id._n == 1 and G.written then G.failed = true; error('unread') end
  if ac and ac.assigned_epp_epp_id._n == 1 then G.written = true end
  return ac
end""")
    r, last = TO.send(env, G)
    assert last.result == "stopped" and last.reason == "data_left" and pair(G) == ([], []), (dict(last), pair(G))
    assert not [c for c in TO.clicks(G) if c[1] < 5 and c[0] < 90], TO.clicks(G)


@test("only on a mission certainly the run's: an old one the screen shows, two new ones, another picked: nothing written")
def _():
    twin = ("local na3 = G.new_ac; G.new_ac = function(g) na3(g); local s = G.screen; "
            "G.push(G.controllers, {id = 5000, goal = g, site_id = s.focus_site, entity_id = 200, "
            "assigned_squads = G.vec(), assigned_epp_epp_id = G.vec(), assigned_epp_entity_id = G.vec(), data = {}}) end")
    env, G = world(twin)
    r, last = TO.send(env, G)
    assert "not certain which" in (last.data_why or ""), dict(last)
    # DF's screen shows an old empty one for the same site, older than the last 64: known to be there before
    env, G = world(r"""
for i = 1, 100 do G.push(G.controllers, {id = i, entity_id = 200, goal = G.GOALS.DIPLOMACY, site_id = 59, assigned_squads = G.vec(),
  assigned_epp_epp_id = methods(G.vec()), assigned_epp_entity_id = methods(G.vec()), data = {goal_diplomacy = {topic = G.vec({1})}}}) end
G.new_ac = function() local s = G.screen; G.push(s.army_controller, G.controllers[2]); s.selected_ac = 0; s.view_mode = 3 end""")
    r, last = TO.send(env, G)
    # (0.118: its topic, Request peace, stands beside the contact's: the run stops there already, before it looks whose mission it is)
    assert "not this run's" in (last.data_why or "") or last.result == "stopped" and "RequestPeace" in (last.why or ""), dict(last)
    assert TO.ids(G.controllers[2].assigned_epp_entity_id) == []
    env, G = world()
    TO.TM.MS.LUA.execute("local G = ...; for i = 1, 100 do G.push(G.controllers, {id = i, entity_id = 200}) end", G)
    seen = env.controller_ids_now()
    assert seen.complete is True and seen.ids[1] is True and seen.ids[100] is True
    TO.TM.MS.LUA.execute("local G = ...; G.push(G.controllers, {entity_id = 200})", G)
    assert env.controller_ids_now().complete is False


@test("a union member is read only for DF's own goal (another's is a pointer to something else)")
def _():
    trap = ("local na4 = G.new_ac; G.new_ac = function(g) na4(g); local ac = G.controllers[#G.controllers - 1]; "
            "local own = ac.goal == G.GOALS.DIPLOMACY and 'goal_diplomacy' or 'goal_site_invasion'; local d = ac.data; "
            "ac.data = setmetatable({}, {__index = function(_, k) if k ~= own then G.wrong = k end return d[k] end, "
            "__pairs = function() G.wrong = 'pairs'; return next, d end}) end; ")
    for kw in ({"goal": "raid", "site_id": 73, "squad_ids": [4]}, {}):
        env, G = world(trap + "G.dead = true; G.locked = true")
        r, last = TO.send(env, G, **kw)
        run = G.files[TO.LOG].runs[1]
        assert last.result == "stopped" and run.details.ac_data and G.wrong is None, (kw, G.wrong, dict(last))
    # the run's goal says Diplomacy, DF's controller says something else
    env, G = world(trap)
    run = TO.TM.MS.LUA.eval("{goal = 'make_contact', ac_id = 901}")
    G.open_world()
    G.screen.focus_site = 59
    G.new_ac(G.GOALS.SITE_INVASION)
    run.ac_id = G.controllers[0].id
    env.mission_values(run)
    assert G.wrong is None, G.wrong


@test("after the World screen is shut: half the pair gone, another's site, or nothing readable is no messenger sent")
def _():
    env, G = world()
    TO.send(env, G)
    ac = G.controllers[0]
    run = TO.TM.MS.LUA.eval("function(id) return {goal = 'make_contact', df_goal = 25, site_id = 59, ac_id = id, "
                            "data = {epp = 77, ent = 200}} end")(ac.id)
    run.df_goal = ac.goal
    assert env.envoy_lost(run) is None
    ac.site_id = 60
    assert "another site" in env.envoy_lost(run)
    ac.site_id = 59
    ac.assigned_epp_entity_id.erase(ac.assigned_epp_entity_id, 0)
    assert "not as written" in env.envoy_lost(run)
    run.data = None
    assert env.envoy_lost(run) is None, "the box's own: DF's lists as DF left them"
    ac.assigned_epp_epp_id = None
    assert "could not be read" in env.envoy_lost(run)


if __name__ == "__main__":
    finish()
