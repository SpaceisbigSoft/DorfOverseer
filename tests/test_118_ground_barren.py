"""(0.118 4.9) A land where nothing grows (brain/planner_barren.py), a winter cistern nobody can fill, and the way to the
cavern lake looked for over the frames.

    python tests/test_118_ground_barren.py
"""
from __future__ import annotations

import copy
import gzip
import json
import sys
from types import SimpleNamespace

from harness import ROOT, finish, need_lua, test

sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tools")]
import planner_barren as PB  # noqa: E402
import planner_trade_terms as TT  # noqa: E402
import planner_wells_winter as WW  # noqa: E402
from planner import Memory, PLANNER_CONFIG, plan  # noqa: E402

FIRST = json.loads(gzip.decompress((ROOT / "tests/fixtures/f106/states/e-y250-spring.json.gz").read_bytes()))
ICE = ("no free soil or muddy floor near the dwarves; no soil on any level the staircases reach (elevation 41 to 60)")
CFG = dict(PLANNER_CONFIG)
DAY = 1200


def fort(day=130, food=0, drink=5, shrubs=0, fields=0):
    s = copy.deepcopy(FIRST)
    s["date"].update(tick=day * DAY)
    s["founding"]["stairs"] = True
    s["labor"]["shrubs"] = shrubs
    s["farms"]["tiles"] = fields
    s["stocks"].update(drink=drink, meat=food, fish=0, plants=0, prepared_meals=0, boulders=40)
    s["stone_use"]["usable"] = 40
    s["buildings"]["workshops"] = {"Still": 1, "Kitchen": 1, "Carpenters": 1, "Craftsdwarfs": 1, "Masons": 1, "Butchers": 1, "Mechanics": 1}
    s["water"] = {"ok": True, "done": True, "bodies": [{"kind": "cavern", "tiles": 996, "nearest": {"x": 1, "y": 1, "z": 39, "d": 46}, "salt_share": 0}]}
    return s


def remembers(s, words=ICE):
    m = Memory()
    m.farm_failure = words
    PB.known(s, m, CFG)
    return m


def asked(s, m, cfg=CFG):
    ps, notes = plan(s, m, cfg)
    return {p.rule: p for p in ps}, notes


@test("nothing grows: no soil and no shrubs; shrubs, a field or soil somewhere end it; nobody knows before the farms looked")
def _():
    s = fort()
    assert PB.barren(remembers(s), CFG) and not PB.barren(remembers(s), dict(CFG, barren_on=False))
    assert not PB.barren(remembers(s, ""), CFG) and not PB.barren(Memory(), CFG)
    assert not PB.barren(remembers(fort(shrubs=60)), CFG)
    assert not PB.barren(remembers(s, "no free soil or muddy floor near the dwarves; there is soil at elevation 38 to 41, but no safe spot"), CFG)
    m = remembers(s)
    m.farm_failure = "no free soil or muddy floor near the dwarves; and no new level may be dug now"
    PB.known(s, m, CFG)
    assert PB.barren(m, CFG), "a later refusal that says nothing of the soil takes nothing back"
    PB.known(fort(fields=24), m, CFG)
    assert not PB.barren(m, CFG)


@test("its depot and its goods for the caravan don't wait for food in store: the caravan is the food")
def _():
    s = fort()
    now, _n = asked(s, remembers(s))
    old, _n = asked(s, remembers(s), dict(CFG, barren_on=False))
    assert "depot" in now and "first_goods" in now, sorted(now)
    assert "depot" not in old and "first_goods" not in old, sorted(old)


@test("no stone anywhere, logs to spare: wooden crafts for the first caravan, counted like the mugs; with stone the mugs")
def _():
    def first(boulders, wood, cfg=CFG):
        s = fort(food=80, drink=80, fields=24)
        s["stocks"].update(boulders=boulders, wood=wood)
        s["stone_use"].update(usable=boulders)
        got, _n = asked(s, Memory(), cfg)
        return got.get("first_goods") and got["first_goods"].action
    assert first(0, 60)["recipe"] == "wood_crafts" and first(40, 60)["recipe"] == "stone_mugs"
    assert first(0, 10) is None and first(0, 60, dict(CFG, trade_first_wood=False)) is None
    m = Memory()
    TT.record_first_goods(first(0, 60), {"ok": True}, m, 5)
    assert TT.ext(m)["first_goods"] == [5]


@test("it buys food and drink until the next caravan, before everything else; a fort with fields buys as before")
def _():
    s = fort(food=20, drink=20)
    m = remembers(s)
    got = TT.lacks(s, CFG, 7, {}, m)
    assert {w["key"] for w in got[:2]} == {"FOOD", "DRINK"}, got[:4]
    n = {w["key"]: w["count"] for w in got[:2]}
    assert n == {"FOOD": 7 * 30 - 20, "DRINK": 7 * 20 - 20}, n
    old = {w["key"]: w["count"] for w in TT.lacks(s, dict(CFG, barren_on=False), 7, {}, m)}
    assert old["FOOD"] == 50 and old["DRINK"] == 36, old


@test("the next levels don't wait for a farm that can't come, and the note no longer promises one")
def _():
    s = fort()
    _p, notes = asked(s, remembers(s))
    assert not any("no farm yet" in n for n in notes), [n for n in notes if "farm" in n]
    assert not any("muddies a farm room" in n for n in notes) and any("nothing grows here" in n for n in notes), notes[:9]
    _p, notes = asked(s, remembers(s), dict(CFG, barren_on=False))
    assert any("muddies a farm room" in n for n in notes)


@test("grazers no grass can feed go to the butcher after two weeks, one after another; a shop first; never where nobody is slaughtered")
def _():
    s = fort(food=80)
    m = remembers(s)
    m.pasture_failure = "no living grass the dwarves can walk to near the fort's surface entrances"
    PB.known(s, m, CFG)
    ctx = SimpleNamespace(cfg=CFG, memory=m)

    def ask(at):
        out = []
        at["_errors"] = {}
        PB.known(at, m, CFG)
        PB.herd_rule(at, ctx, out, [])
        return out
    assert not ask(s), "the first day"
    later = fort(day=145, food=80)
    p = ask(later)
    assert [x.rule for x in p] == ["barren_herd"] and p[0].action == {"type": "slaughter_one", "starving": True}, p
    PB.record(p[0].action, {"ok": True}, m, 250 * 403200 + 145 * DAY)
    assert not ask(fort(day=147, food=80)) and ask(fort(day=152, food=80))
    bare = fort(day=160, food=80)
    bare["buildings"]["workshops"].pop("Butchers")
    assert [x.action.get("shops") for x in ask(bare)] == [["Butchers"]]
    m.pasture_failure = ""
    s = fort(day=170, food=40)
    s["others_on_map"]["tame_animals"] = 5
    assert not ask(s), "grass was found, and there is food"
    s["stocks"]["meat"] = 7
    assert [x.action.get("any") for x in ask(s)] == [True], "the last food: any tame animal"
    s["labor"]["shrubs"] = 60
    assert not ask(s), "a land that feeds its fort"


@test("no winter cistern where no open water can fill it; by a pond as before")
def _():
    s, m = fort(day=20, drink=60), Memory()
    s["env_hazards"]["frost"].update(freezing=False, surface_temp=10025)
    m.climate_freezes = True

    def filled(at):
        out = []
        WW._winter_water_rule(at, m, CFG, out, notes := [], {"water_works": True})
        return [p for p in out if p.action.get("filled")], notes
    assert WW.winter_water_need(s, m, CFG)
    assert not filled(s)[0], filled(s)
    pond = copy.deepcopy(s)
    pond["water"]["bodies"].append({"kind": "surface", "tiles": 60, "nearest": {"x": 9, "y": 9, "z": 60, "d": 30}, "salt_share": 0})
    assert filled(pond)[0]


@test("the bridge: `starving` takes a grazer without a pasture, the last pair too, never another animal")
def _():
    need_lua()
    import embark_world as EW
    E = EW.Embark("glacier")
    B = E.mod("ai-bridge")
    E.lua.execute(r"""
local W, S = ...
local U, D, race = {}, dfhack.units, {[5] = {creature_id = 'YAK'}, [6] = {creature_id = 'DOG'}}
for i, k in ipairs{{5, true}, {5, true}, {6, false}} do
  U[i] = {id = 100 + i, race = k[1], grazer = k[2], birth_year = 90 - i, birth_time = 0, name = {nickname = ''}, flags1 = {caged = false}, flags2 = {slaughter = false}, pos = {x = 1, y = 1, z = 60}}
end
df.global.world.units.active = W.vec(U)
local yes, no = function() return true end, function() return false end
D.isAnimal, D.isTame, D.isFortControlled, D.isPet, D.isWar, D.isHunter, D.isAdult = yes, yes, yes, no, no, no, yes
D.isGrazer = function(u) return u.grazer == true end
D.isMale = function(u) return u.id == 101 end
df.creature_raw = {find = function(i) return race[i] end}
S.unpastured_grazers = function() local o = {} for _, u in ipairs(U) do if u.grazer then o[#o + 1] = u end end return o end
reqscript('ai-herd').butcher_shops = function() return {1} end
reqscript('ai-herd').reaches_butcher = yes
BEASTS = U""", E.W, E.mod("ai-society"))
    r = E.act("slaughter_one")
    assert r["ok"] is False and "spare" in r["error"], r                     # (three of a kind are wanted)
    r = E.act("slaughter_one", starving=True)
    assert r["ok"] and r["race"] == "YAK", r
    assert "wait for the butcher" in E.act("slaughter_one", starving=True)["error"]
    E.lua.execute("for _, u in ipairs(BEASTS) do if u.flags2.slaughter then u.flags2.slaughter = false; u.grazer = false end end")
    assert E.act("slaughter_one", starving=True)["ok"]
    E.lua.execute("for _, u in ipairs(BEASTS) do u.flags2.slaughter = false; u.grazer = false end")
    r = E.act("slaughter_one", starving=True)
    assert r["ok"] is False and "no grazing animal" in r["error"], r
    assert E.act("slaughter_one", starving=True, any=True)["ok"], "the dwarves starve: another tame one"


@test("a glacier's only water: the gallery to the cavern lake is found over the frames, and nothing wet is marked")
def _():
    need_lua()
    import embark_world as EW
    import stairsite

    def go(hunt):
        E = EW.Embark("glacier")
        B = E.mod("ai-builder")

        def ask(kind, /, **a):
            for _ in range(400):
                r = E.act(kind, **a)
                if not any(r.get(k) for k in ("searching", "looking", "scanning", "planning", "again")):
                    break
                E.W.tick(30)
            E.work()
            return r
        assert ask("found_fort", site={"seed": 1, "want": stairsite.want(), "shallow": True})["ok"]
        assert ask("start_project", kind="workshops", shops=["Still", "Kitchen", "Carpenters"])["ok"]
        E.inside(4)
        E.finish()
        ask("survey_water")
        B.GALLERY_HUNT_ON = hunt
        first = E.act("place_well", cavern=True, urgent=True, gallery=80, open_caverns=True)
        r = ask("place_well", cavern=True, urgent=True, gallery=80, open_caverns=True)
        assert not E.danger() and not E.errors, (E.danger()[:3], E.errors)
        return first, r
    first, r = go(True)
    assert first.get("searching") is True and first["ok"] is False, first
    assert r["ok"] and r["cavern"] and r["gallery"] > 20, r
    _first, r = go(False)
    assert r["ok"] is False and "ran out of time" in r["error"], r


if __name__ == "__main__":
    finish()
