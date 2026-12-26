"""(0.115, game 6) What was asked for again and again: the same dwarf given the same work each day, a rack of brass ordered as a
stone one, "the fort has no doctor left" for a doctor out of practice.

    python tests/test_115_sixrest_repeats.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402

DAY = 1200


def labour():
    need_lua()
    import test_labor as L
    g = L.game([{"id": 1, "labors": ["FISH"]}, {"id": 2, "skills": [("FISH", 4)]}, {"id": 3}, {"id": 4, "skills": [("FISH", 2)]}],
               [], [dict(L.DETAILS[3], members=[1])])
    g["lua"].execute("""local env = ...
      STORE = {}
      env.dfhack.persistent = {getSiteData = function(k, d) return STORE[k] or d end, saveSiteData = function(k, v) STORE[k] = v end}
      env.df.global.cur_year, env.df.global.cur_year_tick = 257, 1000""", g["env"])
    return g


def fish(g, **kw):
    r = g["env"].assign("fishing", 1, False, None, kw.get("skill"))
    return list(r.assigned.values()) if r.ok else r.error


def off(g, i):
    g["by_id"][i].status.labors[g["lab"].FISH] = False           # (what takes it off him is another rule's)


@test("lua: a dwarf given work that he does not hold the next day: another one, then nobody; he again after a fortnight")
def _():
    g = labour()
    assert fish(g) == ["dwarf 2"]
    off(g, 2)
    assert fish(g) == ["dwarf 4"]
    off(g, 4)
    assert fish(g) == ["dwarf 3"]
    off(g, 3)
    assert "did not keep it" in fish(g)
    # nobody at all does it: better he than none
    off(g, 1)
    assert fish(g) == ["dwarf 1"]                   # (0.115, round 2: the one who has not had it yet)
    g = labour()
    fish(g)
    off(g, 2)
    g["env"].df["global"].cur_year_tick = 1000 + 14 * DAY
    assert fish(g) == ["dwarf 2"]


@test("lua: the survey asks for no skilled dwarf the assignment would leave out")
def _():
    g = labour()
    assert g["env"].skilled_off(5)[1].skilled == 1
    fish(g, skill=3)
    off(g, 2)
    v = g["details"][0].assigned_units
    g["lua"].execute("local v = ...; for i = #v - 1, 0, -1 do if v[i] == 2 then v:erase(i) end end", v)
    assert g["env"].skilled_off(5)[1] is None


@test("lua: the two who finish the halls are given no other work")
def _():
    g = labour()
    g["lua"].execute("STORE['ai-overseer/show-halls'] = {at = 1, crew = {ids = {2}}}")
    assert fish(g) == ["dwarf 4"]


@test("planner: a noble's rack of a metal the fort has no bar of is not ordered as a stone one; with bars it is forged")
def _():
    from features import f_court as C
    from planner_core import PLANNER_CONFIG
    s = {"orders": [], "stone_use": {"usable": 300}, "supplies": {"fuel": 20},
         "buildings": {"workshops": {"Masons": 1, "MetalsmithsForge": 1, "Carpenters": 1}, "furnaces": {}},
         "military": {"gear": {"all_bars": {"IRON": 40}, "bar_values": {"BRASS": 7, "IRON": 10}}}}
    cfg = dict(PLANNER_CONFIG)
    a = C._order(s, cfg, "Weaponrack", token="INORGANIC:BRASS")
    assert a is None, a
    s["military"]["gear"]["all_bars"]["BRASS"] = 9
    a = C._order(s, cfg, "Weaponrack", token="INORGANIC:BRASS")
    assert a and a["recipe"] == "metal_weapon_rack", a
    a = C._order(s, cfg, "Weaponrack", token="INORGANIC:GRANITE")
    assert a and a["recipe"] == "stone_weapon_rack", a


@test("planner: the last doctor gone: a pupil at once, not after the year; one only out of practice is no loss")
def _():
    from types import SimpleNamespace as NS
    import test_111_world_heirs as W
    from planner_core import abs_tick
    HE, m = W.HE, W.Memory()

    def day(n, *levels):
        s = W.fort(days=n, trades={"doctor": [(lv, None) for lv in levels]})
        said = HE.note_cycle(s, m, W.CFG)
        ps = []
        HE.heirs_rule(s, NS(memory=m, cfg=W.CFG, now=abs_tick(s)), ps, [])
        for p in ps:
            HE.record(p.action, {"ok": True}, m, abs_tick(s))
        return said, len(ps), [e["step"] for e in HE.journal(s, m)]

    assert day(0, 3, 1)[1:] == (1, ["wanted"])
    # game 6: 3, a week of 2, 3 again: "no doctor left", then "no heir" anew
    assert day(14, 2, 1) == ([], 0, []) and day(22, 3, 1) == ([], 0, [])
    assert day(30, 1)[1:] == (1, ["lost"])
    assert day(31, 1)[1:] == (0, []) and day(32)[1:] == (0, [])
    assert day(90, 5, 4)[2] == ["taught"]
    # a fort that never had one
    m = W.Memory()
    assert day(0)[1:] == (1, ["wanted"])


@test("planner: no floor in an officer's rooms for one piece: neither piece is asked for again before 28, 56, then 112 days; one that goes in ends it")
def _():
    from features import f_court as C
    from planner_core import Memory, PLANNER_CONFIG
    cfg, m, act = dict(PLANNER_CONFIG), Memory(), {"type": "court_furnish", "unit_id": 7, "what": "Weaponrack"}
    m.ext["court"] = {}
    no, now, waits = {"ok": False, "error": "no free floor in the noble's rooms, or nobody can carry it there"}, 1000, []
    for _n in range(4):
        C.record(act, no, m, now)
        d = next(d for d in range(1, 400) if not C._full(m.ext["court"], 7, now + d * DAY, cfg))
        waits.append(d)
        now += d * DAY
    assert waits == [28, 56, 112, 112], waits
    C.record(act, no, m, now)
    assert C._full(m.ext["court"], 7, now, cfg) and not C._full(m.ext["court"], 8, now, cfg)
    C.record(act, {"ok": True}, m, now)
    assert not C._full(m.ext["court"], 7, now, cfg)
    C.record(act, {"ok": False, "error": "that dwarf holds no office"}, m, now)
    assert not C._full(m.ext["court"], 7, now, cfg)


if __name__ == "__main__":
    raise SystemExit(finish())
