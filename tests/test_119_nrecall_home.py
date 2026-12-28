"""(0.119 night, recall) A squad called back comes home, and rests; a squad strung out is not a whole one. From the armies
game of 28 Dec 2026 (scn-20261228010011-0797): squad 192 refused its recall four times for one thirsty soldier (four dead);
squad 215 sent out four seconds after its recall at 0.1x, and as seven while they walked home over 100 tiles (three dead).

    python tests/test_119_nrecall_home.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
import test_111_muster_fight as F  # noqa: E402
import test_118p_brain as P  # noqa: E402
import planner_holdfast as H  # noqa: E402
from planner import Memory  # noqa: E402
from planner_core import Proposal, abs_tick  # noqa: E402

CFG = F.CFG
POST = {"x": 124, "y": 164, "z": 168}


def bridge(parched=1):
    """ai-military as it is, and act_shelter_squads over it; squad 7 has the AI's kill order."""
    need_lua()
    import test_k48_squad_orders as K
    lua, n, env, sq7 = K.station_env()
    src = (ROOT / "lua" / "ai-bridge-actions-fort.lua").read_text(encoding="utf-8")
    src = src[src.index("function let_go_of_kill") if "function let_go_of_kill" in src else src.index("function act_shelter_squads"):
              src.index("function act_cut_entrance")]
    act = lua.eval(r"""function(env, src, parched)
      HOME = {}
      env.members_state = function() return {n = 9, parched = parched} end
      env.df.squad_order_kill_listst = {is_instance = function(_, o) return type(o) == 'table' and rawget(o, 'kill') == true end}
      KILL = function(title) return {kill = true, title = title, units = {}, delete = function() end} end
      local e = setmetatable({reject = function(w) return {ok = false, rejected = true, error = w} end,
        int_in = function(v, a, b) return v and v >= a and v <= b and v or nil end, whole_number = function(v) return v end,
        reqscript = function(name) if name == 'ai-military' then return env end
          return {send_home = function(ids) for _, i in ipairs(ids) do HOME[#HOME + 1] = i end return #ids end} end},
        {__index = env})
      assert(load(src, 'fort', 't', e))()
      return e.act_shelter_squads end""")(env, src, parched)
    lua.execute("local env = ... env.df.squad.find(7).orders:insert('#', KILL(env.AI_ORDER_TITLE))", env)
    assert env.ai_order(sq7.orders[0], 7), "the rig's order is the AI's"

    def call(**kw):
        a = lua.table_from(dict({"squads": lua.table_from([7])}, **kw))
        return act(a), n(sq7.orders), list(lua.globals().HOME.values())
    return lua, env, call


@test("one soldier thirsty: the recall is no order to fight on: the kill order comes off and they go home")
def _():
    lua, env, call = bridge()
    st = lua.table_from({"x": 10, "y": 20, "z": 100})
    r, left, home = call(station=st, dry_run=True)
    assert r.ok and r.called_off == 1 and left == 1 and home == [], (dict(r), left)
    r, left, home = call(station=st)
    assert r.ok and r.sheltered == 0 and r.called_off == 1 and left == 0 and home == [7], (dict(r), left, home)
    assert "called off the enemy" in r.squads["7"] and "thirsty" in r.squads["7"]
    r, left, home = call(station=st)              # nothing to come off any more: refused as before
    assert not r.ok and r.rejected


@test("nobody thirsty: the post as before; the player's own kill order is never touched")
def _():
    lua, env, call = bridge(parched=0)
    st = lua.table_from({"x": 10, "y": 20, "z": 100})
    r, left, _h = call(station=st)
    assert r.ok and r.sheltered == 1 and r.called_off is None and left == 1, dict(r)
    lua, env, call = bridge()
    lua.execute("local env = ... local o = env.df.squad.find(7).orders o:erase(0) o:insert('#', KILL('mine'))", env)
    r, left, _h = call(station=lua.table_from({"x": 10, "y": 20, "z": 100}))
    assert not r.ok and left == 1, (dict(r), left)


@test("a recall refused is asked again the next cycle, not in 2 and 4 days")
def _():
    from planner_core import note_refusal, _refused_wait
    m, p = Memory(), Proposal("squad_recall", {"type": "shelter_squads", "squads": [192], "station": POST}, "0.2x", 0)
    for t in (1000, 1240, 1480):
        note_refusal(m, p, {"ok": False, "rejected": True, "error": "no squad could be sent"}, t)
        assert _refused_wait(m, p, t + 240) is None, t


# battle 4, 4 Malachite y258: 43 left, a War Jabberer apart from them, squad 215 (5 soldiers) called back 240 ticks before
ARMY = P.foes(42, 1200, (60, 40, 165))
LONE = P.foes(1, 1400, (150, 40, 165))


def sent(m, foes=ARMY + LONE, squads=(215,), power=None, where=None, out=None, after=0, inside=()):
    s = F.scene(foes, squads=[F.squad(*r) for r in F.SQUADS if r[0] in squads])
    s["entrances"]["intruders_inside"] = list(inside)
    for q in s["military"]["squads"]:
        s["muster"]["where"][str(q["id"])].update(where or {})
        if out:
            q.update(ai_orders=1, orders=1, kill_ids=list(out))
    if after:
        now = abs_tick(s)
        H.note_holdfast(m, {"ok": True}, s, MEM, now - after)
    ids = [t["id"] for t in foes]
    notes = []
    props = [Proposal("squad_attack", {"type": "squad_orders", "squad_id": i, "kill": ids[:50]}, "x", 0) for i in squads]
    got = H._squad_matchup_filter(s, MEM, CFG, props, notes)
    return ({p.action["squad_id"]: set(p.action["kill"]) for p in got if p.action.get("kill")},
            {i for p in got if p.rule == "squad_recall" for i in p.action.get("squads") or [p.action.get("squad_id")]}, notes)


MEM = Memory()


def fresh():
    global MEM
    MEM = Memory()


def recall(words=None):
    return Proposal("squad_recall", {"type": "shelter_squads", "squads": [215], "station": POST},
                    words or "49 enemies: the squads out on them fall back: they can't win now (0.1x, 1x needed); they go again "
                             "when the odds return: back to the post at x124 y164 z168", 0)


@test("called back at 0.1x, no new kill order 240 ticks later at one apart; after half a day the odds decide again")
def _():
    fresh()
    kills, _b, notes = sent(None)
    assert kills == {215: {1400}}, ("without a recall it goes", kills, notes)
    for foes in (ARMY + LONE, LONE):                  # among an army, and a lone one on the map
        fresh()
        kills, _b, notes = sent(recall(), foes, after=240)
        assert kills == {}, (kills, notes)
    fresh()
    assert sent(recall(), after=700)[0] == {215: {1400}}
    fresh()                                           # inside the fort among the civilians: at once
    assert sent(recall(), LONE, after=240, inside=[1400])[0] == {215: {1400}}
    fresh()                                           # let out of the shelter to drink is no lost fight
    assert sent(recall("they eat and drink"), after=240)[0] == {215: {1400}}


# 3 Malachite: a group of 20 apart, squad 215 of seven; two of them together, the others 40 to 100 tiles behind
BAND = P.foes(4, 1400, (150, 40, 165))


@test("strung out over 100 tiles a squad is no squad: not sent at what seven beat; together, or the bridge silent: sent")
def _():
    fresh()
    assert sent(None, ARMY + BAND)[0].get(215), "seven together"
    for where, go in (({"n": 7, "out": 7, "together": 1}, False), ({"n": 7, "out": 7, "together": 7}, True)):
        fresh()
        kills, back, notes = sent(None, ARMY + BAND, where=where)
        assert bool(kills) is go and not back, (where, kills, notes)


@test("a fight begun: more than half of them together is the whole squad, and the recall is judged by all of them")
def _():
    s = {"muster": {"where": {"215": {"n": 7, "out": 7, "together": 4}}}}
    from planner_recall_hold import together_view, whole
    q = F.squad(*F.SQUADS[6])
    assert together_view(s, q)["power"]["power"] == round(71.7 * 4 / 7, 1)
    assert together_view(s, dict(q, kill_ids=[1])) == dict(q, kill_ids=[1])
    s["muster"]["where"]["215"]["together"] = 2
    v = together_view(s, dict(q, kill_ids=[1]))
    assert v["power"]["power"] == 20.5 and whole(v)["power"] == q["power"] and v["members"] == 7


@test("lua: where() says how many of a squad stand together; those inside are one party")
def _():
    _L, C, _G = F.world("for i, x in ipairs({-10, -14, -40, -70, -100}) do man(7, i, x, 4) end "
                        "for i = 1, 5 do man(8, 10 + i, 15, i) end man(8, 16, -60, 4) man(9, 20, 9, 4)")
    w = C.where().squads
    assert (w["7"].n, w["7"].out, w["7"].together) == (5, 5, 2), dict(w["7"])
    assert w["8"].together == 5 and w["9"].together is None, (dict(w["8"]), dict(w["9"]))


if __name__ == "__main__":
    finish()
