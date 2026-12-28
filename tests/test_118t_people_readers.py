"""(0.118) What two outside readers of the citizens' lives found and that held, and one fault met beside it (the thread).

    python tests/test_118t_people_readers.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

import planner_mood_help as MH  # noqa: E402
import planner_mood_kit as MK  # noqa: E402
import planner_moods as PM  # noqa: E402
from planner import PLANNER_CONFIG as CFG, Memory  # noqa: E402
from test_118_moods_round2 import fort, helpers  # noqa: E402


@test("fort B, 257: 3 whole plant threads beside 3 part-used, already taken out of the count: they are thread, woven, "
      "and the hospital keeps its own")
def _():
    s = fort()
    s["buildings"]["workshops"]["Loom"] = 1
    s["supplies"].update(thread_kinds={"plant": 3, "silk": 0, "yarn": 0}, thread_short={"plant": 3, "silk": 0, "yarn": 0},
                         counted_thread={"plant": 6, "silk": 0, "yarn": 0}, thread_plants=6,
                         hospital={"thread_kinds": {"plant": 5}})
    x = {"item": "CLOTH", "quantity": 1, "flags": ["plant"], "avail": {}}
    assert PM._plant_thread(s) == 3 and PM._plant_cloth_route(s) == "thread"
    assert PM._hospital_share(s, x, "cloth", CFG) is None
    del s["supplies"]["counted_thread"]                 # the count as the bridge gave it: the short ones among the 3
    assert PM._plant_thread(s) == 0 and PM._hospital_share(s, x, "cloth", CFG) == {"thread": 1}


@test("the bridge found nothing to free for these counts: a hide is tanned instead of waiting on the forbidden one")
def _():
    s, m = fort(), Memory()
    s["buildings"]["workshops"]["Tanners"] = 1
    s["provisions"] = {"butchery": {"butchers": 1, "corpses": 0, "hides": 2}}
    x = {"item": "SKIN_TANNED", "quantity": 1, "flags": [], "avail": {"forbidden": 1, "forbidden_reach": 1}}
    s["moods"]["list"] = [{"unit_id": 7, "craft": True, "missing": [x], "workshop": "Leatherworks"}]

    def asked():
        out = []
        PM._mood_materials(s, "Urist", "Fey", [x], 5, out, [], CFG, memory=m, unit_id=7, stalled=5)
        return [p.action.get("recipe") or p.action["type"] for p in out]
    assert "mood_free_items" in asked() and "tan_hide" not in asked()
    m.mood_help = {"free_none": {"7": MH.free_items_sig([x])}}
    assert "tan_hide" in asked() and "mood_free_items" not in asked()


@test("an animal marked where it can't walk to the butcher holds back neither reserve")
def _():
    s, m = fort(), Memory()
    s["herd"].update(kinds=[{"name": "BIRD_PEAFOWL", "marked": 1}], marked=1, marked_waiting=0)
    assert not PM._reserve_slaughter_recent(s, m, CFG)
    s["herd"]["marked_waiting"] = 1
    assert PM._reserve_slaughter_recent(s, m, CFG)
    del s["herd"]["marked_waiting"]                     # an older bridge
    assert PM._reserve_slaughter_recent(s, m, CFG)


@test("lua: two moods want a hide each, one free and one forbidden: the second's is freed, as his report says")
def _():
    need_lua()
    T = helpers("test_106_moods")
    L, W, M = T.moods_world()
    t = lambda x: T.table(L, x)      # noqa: E731
    W.item(5, "leather", 2)
    shut = W.item(5, "leather", 3, t({"forbid": True}))
    j = [W.job(t([{"t": 5, "q": 1}]), t([])) for _ in (1, 2)]
    u = [W.unit(7 + i, j[i]) for i in (0, 1)]
    assert M.mood_report(j[0], u[0])[1].avail.enough
    a = M.mood_report(j[1], u[1])[1].avail
    assert a.reach == 0 and a.forbidden_reach == 1, dict(a)
    r = M.free_items(8, False, 10)
    assert r.ok and r.freed == 1 and not shut.flags.forbid, dict(r)


LABORS = """local env, W, id = ...
  env.df.unit_labor = {[0] = 'MINE', [1] = 'LEATHER', MINE = 0, LEATHER = 1, _last_item = 1}
  W.units[id].status = {labors = {[0] = false, [1] = false}}
  local rec = W.persist['ai-overseer/recreation']
  rec.labors, rec.pals, rec.alone = {[tostring(id)] = {'LEATHER'}}, {[tostring(id)] = 5}, {[tostring(id)] = true}
"""


def out_whole(w, i):
    rec = w.persist["ai-overseer/recreation"]
    k = str(i)
    assert w.units[i].status.labors[1] is True and w.units[i].status.labors[0] is False, "his labours are back, no others"
    assert not any(rec[f] and rec[f][k] for f in ("members", "labors", "pals", "alone")) and rec.out[k]


@test("lua: taken from the recreation burrow into the hospital's, a patient has his labours back")
def _():
    need_lua()
    lua, env, w = helpers("test_society").hosp_fresh()
    lua.execute("""local env, W = ...
      local rec = {name = 'AI recreation', id = 40, units_ = {}}
      table.insert(W.burrows, rec); W.rec = rec
      env.dfhack.burrows.setAssignedUnit(rec, W.units[1], true)
      W.persist['ai-overseer/recreation'] = {members = {['1'] = 1000}, out = {}}""", env, w)
    lua.execute(LABORS, env, w, 1)
    r = env.hospital_burrow_tick(30, 10, False)
    assert "dwarf 1 (from the recreation burrow)" in [r.added[i] for i in range(1, len(r.added) + 1)]
    out_whole(w, 1)


@test("lua: taken from it into a calm room, a raging dwarf too")
def _():
    need_lua()
    lua, env, w = helpers("test_society").calm_fresh(rec=True)
    lua.execute(LABORS, env, w, 9)
    env.calm_burrow_tick(6, 3, False)
    out_whole(w, 9)


if __name__ == "__main__":
    finish()
