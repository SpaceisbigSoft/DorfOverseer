"""(0.118) The nobles' lane: the whole trace of mandates and missions, and what was found on the way.

  * a run that times out between its last click and the look at it takes that tick off too (no part of a party goes);
  * a mission whose orders read as other ones than were asked is not confirmed; one that changes after is told as it is;
  * Make contact goes with OpenTrade alone; the World key is tried again after a wait;
  * the empty mission of a stopped run (every fort of 24 Dec kept one for seven years) keeps no dead messenger's post;
  * the broker who doubles as messenger stays while a caravan is here;
  * a people met is asked for more trade, not to begin it;
  * a mandate keeps the metal its order names and the fibre its recipe takes, and a fort without one bar still asks the caravans.

    python tests/test_118_nobles_whole.py
"""

from __future__ import annotations

import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import test, finish  # noqa: E402

try:
    import lupa  # noqa: F401
except ImportError:
    print("SKIPPED: these tests need the lupa package (pip install lupa)")
    sys.exit(0)

import test_r12_world_key as K  # noqa: E402
import test_r14_m1 as N  # noqa: E402
import test_r47_mission_send as R  # noqa: E402

import planner_mandates as MD  # noqa: E402
import planner_peoples as PP  # noqa: E402
from planner_core import Proposal, PLANNER_CONFIG as CFG  # noqa: E402
from planner_missions_follow import _goal_of  # noqa: E402


# --- the sender ----------------------------------------------------------------------------------------------

@test("timed out right after the second squad's click, before any look at it: both squads are taken off again")
def _():
    # each box is a toggle here, as DF's is; the clock runs out in the frame of the second click
    env, G = R.world("""
      local react = G.react
      G.react = function(x, y)
        local s = G.screen
        if s and G.MODES[s.view_mode] == 'MISSION_DETAILS' and x == 85 and (y - 2) % 3 == 0 then
          local v, id = G.ac().assigned_squads, s.squad[(y - 2) // 3].id
          for j = 0, #v - 1 do if v[j] == id then
            for k = j, #v - 2 do v[k] = v[k + 1] end
            v[#v - 1] = nil; v._n = v._n - 1
            return
          end end
          G.boxes = (G.boxes or 0) + 1
          G.push(v, id)
          if G.boxes == 2 then G.env.RUN.frames = 10 ^ 6 end
          return
        end
        return react(x, y)
      end""")
    r, last = R.send(env, G, goal="raid", site_id=73, squad_ids=[3, 5])
    assert r.ok and last.result == "stopped" and last.reason == "timeout", dict(last)
    assert G.boxes == 2 and G.controllers[0].assigned_squads._n == 0, (G.boxes, G.controllers[0].assigned_squads._n)
    run = G.files["/df/dfhack-config/ai-overseer/mission-send.json"].runs[1]
    assert sorted(R.lst(run.unticked)) == [3, 5] and run.untick_failed is None, dict(run)


@test("the mission's orders read PILLAGE before Done assigning, a raid was asked: not confirmed; NONE (DF's default) is")
def _():
    change = """
      local react = G.react
      G.react = function(x, y)
        local d = G.screen and G.MODES[G.screen.view_mode] == 'MISSION_DETAILS'
        react(x, y)
        if d and x == 85 then G.ac().data.goal_site_invasion.invasion_intent = G.INTENT.%s end
      end"""
    env, G = R.world(change % "PILLAGE")
    # (the tick's own look calls such a click a stray one: here it is right at confirm)
    M = env.STEP_DEFS.squads
    R.LUA.execute("local M = ...; local c = M.check; M.check = function(st, run) run.tick.intent = st.intent; return c(st, run) end", M)
    r, last = R.send(env, G, goal="raid", site_id=73, squad_ids=[4])
    assert last.result == "stopped" and last.reason == "wrong_intent" and "PILLAGE" in last.why, dict(last)
    assert (61, 39) not in R.clicks(G), R.clicks(G)                       # Done assigning never pressed
    env, G = R.world("G.intent0 = G.INTENT.NONE")
    r, last = R.send(env, G, goal="raid", site_id=73, squad_ids=[4])
    assert last.result == "sent", dict(last)


@test("sent, and DF's intent reads another than was asked: the mission is told as what it is")
def _():
    c = {"id": 9, "goal": "SITE_INVASION", "intent": "EXPLORE", "site_id": 73}
    o = {"goal": "raid", "result": "sent", "sent_ac": 9, "site_id": 73}
    assert _goal_of(c, {"last_by_goal": {"raid": o}}) == "raid"
    assert _goal_of(c, {"last_by_goal": {"raid": dict(o, intent_mismatch="reads EXPLORE")}}) == "explore"


@test("Make contact: DF chose to declare war: its own row pressed, and never sent while the war stands")
def _():
    env, G = R.world("""
      local new = G.new_ac
      G.new_ac = function(goal) new(goal); G.ac().data.goal_diplomacy.topic = G.vec({13}) end""")     # DeclareWar
    r, last = R.send(env, G)
    assert last.result == "stopped" and last.step == "make_contact" and "DeclareWar" in last.why, dict(last)
    assert (61, 39) not in R.clicks(G)


@test("the World key failed: not at once again, but after a quarter of an hour, twice as long after the next miss; "
      "once it opens the screen all is forgotten")
def _():
    env, G = K.world("G.key_opens = false")
    K.M.LUA.execute("local G = ...; G.ms = 1000; G.env.dfhack.getTickCount = function() return G.ms end", G)

    def world_known():
        return "World" in K.M.lst(env.status().buttons)
    assert K.M.start(env).ok
    G.pump()
    assert env.WORLD_KEY_FAILED is True and not world_known()
    G.ms += 14 * 60000
    assert not world_known()
    G.ms += 2 * 60000
    assert world_known() and K.M.start(env).ok
    G.pump()
    G.ms += 16 * 60000
    assert not world_known(), "twice as long after the second miss"
    G.ms += 16 * 60000
    G.key_opens = True
    assert K.M.start(env).ok
    G.pump()
    assert env.WORLD_KEY_FAILED is False and env.status().last.step != "open", dict(env.status().last)


# --- the messenger's post -----------------------------------------------------------------------------------------

LEFTOVER = """
; local V = W.ivec
df.global.world.armies = {all = V({})}
W.CTLS[25862] = {id = 25862, entity_id = 50, goal = 25, assigned_epp_epp_id = V({}), assigned_squads = V({})}
"""


@test("a dead messenger is replaced though a stopped run's empty mission lies in the world; not while one is out")
def _():
    dead = "W.unit(18, 6); W.hold(18, 7); W.unit(19, 4); W.gone(18); W.HFS[908].died_year = 255"
    env = N.world(dead + LEFTOVER)
    r = N.free_stale(env)
    assert r.ok is True and r.unit_id == 19, dict(r)
    # he died on his way: the mission still lists him, but no army of its is left
    r = N.free_stale(N.world(dead + LEFTOVER + "W.CTLS[25862].assigned_epp_epp_id = V({7})"))
    assert r.ok is True, dict(r)
    army = "df.global.world.armies = {all = V({{id = 1, controller_id = 25862}})}"
    for who, out in ((dead, army), (N.GONE_CAMP, army), (N.GONE_CAMP, "W.CTLS[25862].assigned_epp_epp_id = V({7})"),
                     (N.GONE_CAMP, "W.CTLS[25862].assigned_epp_epp_id = nil")):
        r = N.free_stale(N.world(who + LEFTOVER + out))
        assert r.ok is False and "Diplomacy mission" in r.error, (out, dict(r))


@test("the messenger who is the broker too stays home while a caravan is here, and goes once it has left")
def _():
    env = N.world()
    held = N.holders(env)
    broker = held["BROKER"][0]
    other = next(v[0] for k, v in held.items() if k != "BROKER" and v[0] != broker)
    N._run(env, """df.caravan_state = {T_trade_state = {Approaching = 1, AtDepot = 2, Stuck = 4}}
        df.global.plotinfo.caravans = W.ivec({{trade_state = 2}})""")
    S = env.reqscript("ai-nobles-swap")
    assert S.broker_wanted(env.W.UNITS[broker]) is True and S.broker_wanted(env.W.UNITS[other]) is False
    N._run(env, "df.global.plotinfo.caravans = W.ivec({{trade_state = 0}})")
    assert S.broker_wanted(env.W.UNITS[broker]) is False
    N._run(env, N.messenger_home_src())
    N._run(env, "W.unit(18, 6); W.hold(18, 7)")
    assert env.messenger_home()[0] == 18
    N._run(env, "reqscript('ai-nobles-swap').broker_wanted = function(u) return u.id == 18 end")
    uid, why = env.messenger_home()
    assert uid is None and "broker" in why, (uid, why)


# --- the mandates ----------------------------------------------------------------------------------------------------

def fort(orders, bars, **m):
    return {"date": {"year": 252, "tick": 0}, "orders": orders, "stocks": {"leather": 5}, "supplies": {"fuel": 9},
            "buildings": {"workshops": {"MetalsmithsForge": 1}, "furnaces": {}}, "military": {"gear": bars},
            "mandates": [{"kind": "Make", "item": "COIN", "remaining": 3, "days_left": 80, "by": "Urist", **m}]}


@test("coins ordered in iron, then lead comes in: the iron is kept for them, and bought if it runs short")
def _():
    o = [{"recipe": "metal_coins", "material": "INORGANIC:IRON", "amount_left": 3, "by_ai": True}]
    s = fort(o, {"all_bars": {"IRON": 3, "LEAD": 9}})
    assert MD.needed(s, CFG)["bars"] == {"IRON": 3}, MD.needed(s, CFG)
    s = fort(o, {"all_bars": {"IRON": 1, "LEAD": 9}})
    assert MD.wants(s, CFG) == [{"key": "BAR:IRON", "count": 2}], MD.wants(s, CFG)
    assert MD.needed(fort([], {"all_bars": {"IRON": 3, "LEAD": 9}}), CFG)["bars"] == {"LEAD": 3}      # none ordered: as before


@test("no bar at all in the fort (an empty Lua table reaches Python as []): the caravans are asked; not when unread")
def _():
    assert MD.wants(fort([], {"bars": []}, item="ANVIL"), CFG) == [{"key": "BAR:IRON", "count": 3}]
    assert MD.wants(fort([], {}, item="ANVIL"), CFG) == []
    assert MD.wants(fort([], {"bars": [], "error": "x"}, item="ANVIL"), CFG) == []


@test("ten silks and no plant cloth: a hood can't be sewn, so plant cloth is asked for; the last two plant cloths are kept")
def _():
    m = {"item": "HELM", "subtype": "ITEM_HELM_HOOD", "remaining": 2}
    s = fort([], {}, **m)
    s["buildings"]["workshops"]["Clothiers"] = 1
    s["stocks"]["cloth"], s["supplies"]["cloth_kinds"] = 10, {"plant": 0, "silk": 10, "yarn": 0}
    assert MD.wants(s, CFG) == [{"key": "CLOTH:PLANT", "count": 2}], MD.wants(s, CFG)
    s["supplies"]["cloth_kinds"]["plant"] = 2
    assert MD.wants(s, CFG) == []
    ctx = types.SimpleNamespace(cfg=CFG, memory=None, traits={})
    ps = [Proposal("clothing", {"type": "work_order", "recipe": r, "amount": 1}, "", 5) for r in ("cloth_shirt", "silk_shirt")]
    MD.keep(s, ctx, ps, [])
    assert [p.action["recipe"] for p in ps] == ["silk_shirt"], ps


@test("mechanisms of a stone the noble names are ordered in it")
def _():
    m = {"item": "TRAPPARTS", "material_token": "INORGANIC:GRANITE", "material": "granite", "material_is_stone": True}
    assert MD.recipes_for(m) == [("mechanisms", "INORGANIC:GRANITE")]


@test("a people the messenger has met trades already (open_trade: four of four refused): it is asked for more, not for that")
def _():
    s = {"date": {"year": 251, "tick": 0}, "missions": {}, "world": {}}
    rows = [{"id": 909, "owner_civ": 276, "relation": "Peace", "type": "Town", "dist": 20}]
    book = types.SimpleNamespace(ext={}, world_seen={"contacts": {"sites": {"909": {"c": 276, "st": "made", "t": 250 * 403200}}}})
    ask = lambda m: PP.errand(s, m, dict(CFG, **PP.CONFIG), rows, lambda g: set(), False, {})["goal"]      # noqa: E731
    assert ask(book) == "improve_trade"
    assert ask(types.SimpleNamespace(ext={}, world_seen={})) == "open_trade"


@test("pewter by DF's own names (fort B, 254: PEWTER_TRIFLE)")
def _():
    assert MD._metal_for("metal_coins", 1, fort([], {"all_bars": {"PEWTER_TRIFLE": 1}})) == ("PEWTER_TRIFLE", 1)


if __name__ == "__main__":
    finish()
