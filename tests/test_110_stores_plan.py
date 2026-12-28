"""(0.110 stores) Fields, table, clothes, bins, grass, crafts and zoo: the brain's side,
on run200's summer report (tests/fixtures/f110/stores-run200.json, cut to the sections read).

    python tests/test_110_stores_plan.py
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
from harness import test, finish  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import planner  # noqa: E402,F401
import features  # noqa: E402
import planner_crafts as C  # noqa: E402
import planner_farms as PF  # noqa: E402
import planner_stores as S  # noqa: E402
import planner_zoo as Z  # noqa: E402
from planner_core import PLANNER_CONFIG, Memory, Proposal  # noqa: E402

features.load()
FIX = json.loads((ROOT / "tests/fixtures/f110/stores-run200.json").read_text(encoding="utf-8"))
DAY = 1200


def rep(**kw):
    s = copy.deepcopy(FIX)
    s["stores_watch"] = {"fields": True, "dress": {}, "bins": {}}
    s.update(kw)
    return s


def mem(**ext):
    m = Memory()
    m.farm_steer = "crops"
    m.ext = {k: dict(v) for k, v in ext.items()}
    for k in ("stores", "crafts", "zoo"):
        m.ext.setdefault(k, {})
    return m


def cfg(**kw):
    return {**PLANNER_CONFIG, **kw}


def ctx(m=None, c=None, citizens=105):
    return NS(memory=m or mem(), cfg=c or cfg(), citizens=citizens, traits={}, rules={}, now=0)


def just_sown(s):
    """The fort the day after the sowing: no seed left in store."""
    for c in s["farms"]["crops"].values():
        c["seeds"] = 0
    for p in s["farms"]["plot_list"]:
        p.update(options=0, options_any=0, dead=True, sown=any(p["crops"]) or None)
    return s


@test("the features load whole")
def _():
    assert not features.ERRORS, features.ERRORS
    assert {"stores", "crafts", "zoo"} <= set(features.FEATURES)


@test("1.13: a sown field is a field; the bare ground stays none; switched off as before")
def _():
    s = just_sown(rep())
    live = [p for p in PF.farm_plots_live(s, cfg()) if not p.get("dead")]
    assert len(live) == 36, len(live)
    assert not [p for p in PF.farm_plots_live(s, cfg(stores_sown_on=False)) if not p.get("dead")]
    got = []
    PF._farm_rule(s, mem(), {}, 105, cfg(stores_fields_on=False), got, [])
    assert not got, got
    s["farms"]["crops"]["MUSHROOM_HELMET_PLUMP"]["seeds"] = 200      # (0.119) no more plots than seeds for them
    PF._farm_rule(s, mem(), {}, 105, cfg(stores_fields_on=False, stores_sown_on=False), got, [])
    assert got and got[0].rule == "farms", "0.109.5 laid more here"


@test("3.7: plump helmets rest, the others share the season's tiles, within 125% of the target")
def _():
    s, m = rep(), mem()
    S.note_cycle(s, m, cfg())
    assert "MUSHROOM_HELMET_PLUMP" in m.ext["stores"]["rest"]
    plots, target = PF.farm_plots_live(s, cfg()), S.fields_target(s, m, cfg(), 105)
    plan = S.fields_plan(s, m, cfg(), 105, plots, target)
    here = dict(plan["summer"])
    assert "MUSHROOM_HELMET_PLUMP" not in here and here.get("GRASS_TAIL_PIG", 0) >= 10, here
    for rows in plan.values():
        assert sum(n for _, n in rows) <= target * 1.25 + 1, (target, rows)


@test("3.7: a young fort with nothing in store sows all it can brew, plump helmets most")
def _():
    s = rep()
    for c in s["farms"]["crops"].values():
        c["stock"] = 0
    s["farms"]["crops"]["MUSHROOM_HELMET_PLUMP"]["seeds"] = 200
    m = mem()
    S.note_cycle(s, m, cfg())
    assert m.ext["stores"]["rest"] == []
    plan = S.fields_plan(s, m, cfg(), 20, PF.farm_plots_live(s, cfg()), 40)
    winter = dict(plan["winter"])
    assert winter["MUSHROOM_HELMET_PLUMP"] >= 25, winter


@test("3.7: a crop at rest wakes at half its line, not before")
def _():
    s = rep()
    line = S.rest_line(cfg(), 105)
    s["farms"]["crops"] = {"A": {"stock": line - 1}}
    assert S.resting(s, [], cfg(), 105) == [] and S.resting(s, ["A"], cfg(), 105) == ["A"]
    s["farms"]["crops"]["A"]["stock"] = line // 2 - 1
    assert S.resting(s, ["A"], cfg(), 105) == []


@test("3.7: the plan is sent once, the old crop rule stands back; it returns when the bridge can't or is old")
def _():
    s, m = rep(), mem()
    S.note_cycle(s, m, cfg())
    got = []
    PF._farm_crops_rule(s, m, cfg(), got, [])
    assert [p.rule for p in got] == ["stores_fields"], got
    now = S.abs_tick(s)
    S.record(got[0].action, {"ok": True, "fallow": 30}, m, now)
    again = []
    PF._farm_crops_rule(s, m, cfg(), again, [])
    assert again == [], again
    S.record(got[0].action, {"ok": False}, m, now)
    PF._farm_crops_rule(s, m, cfg(), again, [])
    assert "stores_fields" not in [p.rule for p in again]
    s["stores_watch"] = {}
    old = []
    PF._farm_crops_rule(s, mem(), cfg(), old, [])
    assert "stores_fields" not in [p.rule for p in old]


def order(recipe, n=5, rule="x"):
    return Proposal(rule, {"type": "work_order", "recipe": recipe, "amount": n}, "", 5, True)


@test("3.7 table: over the target no plain meal, a good one only with food worth it; under it all")
def _():
    s = rep()
    s["stocks"].update(cheese=0, meat=2)
    ps = [order("prepare_fine_meal"), order("prepare_lavish_meal"), order("brew_drink")]
    S.table_filter(s, ctx(), ps, [])
    assert [p.action["recipe"] for p in ps][:1] == ["brew_drink"], ps
    s["stocks"].update(cheese=9)
    ps = [order("prepare_fine_meal"), order("prepare_lavish_meal")]
    S.table_filter(s, ctx(), ps, [])
    assert [p.action["recipe"] for p in ps][0] == "prepare_lavish_meal", ps
    s["stocks"]["prepared_meals"] = 100
    ps = [order("prepare_fine_meal")]
    S.table_filter(s, ctx(), ps, [])
    assert ps[0].action["recipe"] == "prepare_fine_meal"
    ps = [order("prepare_fine_meal")]
    s["stocks"]["prepared_meals"] = 5000
    S.table_filter(s, ctx(c=cfg(stores_table_on=False)), ps, [])
    assert len(ps) == 1


@test("3.7 table: cheese by the milk in store, no milking on top of it")
def _():
    s = rep(orders=[])
    ps = [order("milk_creature"), order("make_cheese", 5, "dairy")]
    S.table_filter(s, ctx(), ps, [])
    assert [(p.action["recipe"], p.action["amount"]) for p in ps] == [("make_cheese", 20)], ps
    ps = []
    S.table_filter(s, ctx(), ps, [])
    assert ps[0].rule == "stores_cheese"


@test("3.6 clothes: the run's bare were its soldiers without the piece; asked while any is due")
def _():
    g, w = FIX["military"]["gear"], FIX["needs"]["clothing"]["without"]
    assert g["soldiers"] - g["legged"] == w["legs"] == 17 and g["soldiers"] - g["booted"] == w["shoes"] == 3
    s, ps = rep(), []
    S.dress_rule(s, ctx(), ps, [])
    assert ps == []
    s["stores_watch"]["dress"] = {"due": 17, "back": 0, "over": 0}
    S.dress_rule(s, ctx(), ps, [])
    assert ps[0].action == {"type": "stores_dress"}
    ps, s["stores_watch"]["dress"] = [], {"due": 0, "back": 0, "over": 4}
    S.dress_rule(s, ctx(c=cfg(stores_dress_on=False)), ps, [])
    assert ps[0].action["off"] is True


@test("3.6 clothes: a few pieces ahead of the migrants, none in a full fort or one whose cap is unread")
def _():
    s = rep()
    s["dwarves"]["total"], s["society"]["pop_cap"] = 60, 100
    assert S.spare_wanted(s, cfg()) == 6 and S.spare_wanted(s, cfg(stores_spare_on=False)) == 0
    s["dwarves"]["total"] = 100
    assert S.spare_wanted(s, cfg()) == 0
    s["society"].pop("pop_cap")
    assert S.spare_wanted(s, cfg()) == 0


@test("3.6 bins: none made while empty ones lie about; the pile for them; not again after a refusal")
def _():
    s, ps, m = rep(), [order("wooden_bin", 6, "bins")], mem()
    s["stores_watch"]["bins"] = {"full": 7, "empty": 40, "made": 0}
    S.bins_filter(s, ctx(), ps, [])
    assert ps == []
    S.bins_rule(s, ctx(m), ps, [])
    assert ps[0].action["type"] == "stores_bin_pile"
    S.record(ps[0].action, {"ok": False}, m, S.abs_tick(s))
    ps = []
    S.bins_rule(s, ctx(m), ps, [])
    assert ps == []


@test("3.6 herd: the butcher only after two weeks without grass, never where no beast is killed")
def _():
    s, m = rep(), mem()
    s["society"]["grazers_unpastured"] = 2
    S.note_cycle(s, m, cfg())
    ps = []
    S.herd_rule(s, ctx(m), ps, [])
    assert ps == []
    s["stores_watch"]["herd"] = {"days": [13, 2]}
    S.herd_rule(s, ctx(m), ps, [])
    assert ps == [], "none of them has gone two weeks itself"
    s["stores_watch"]["herd"] = {"days": [15, 2]}
    S.herd_rule(s, ctx(m), ps, [])
    assert [p.action for p in ps] == [{"type": "stores_cull", "days": 14}], ps
    s["stores_watch"]["herd"], ps = {"days": []}, []          # (only pets and breeders wait: never asked)
    S.herd_rule(s, ctx(m), ps, [])
    assert ps == []


@test("9.3: porcelain from the kaolinite at hand with fuel to spare, a month apart")
def _():
    s, m = rep(orders=[]), mem()
    s["crafts_watch"] = {"porcelain": 0, "toys": 9, "dye": 0, "undyed": 0, "kiln": {"statue": True}}
    ps = []
    C.rule(s, ctx(m), ps, [])
    assert [p.action.get("recipe") for p in ps] == ["clay_statue"], ps
    C.record(ps[0].action, {"ok": True}, m, S.abs_tick(s))
    ps = []
    C.rule(s, ctx(m), ps, [])
    assert ps == []
    s["supplies"]["fuel"] = 5
    C.rule(s, ctx(), ps, [])
    assert ps == []


@test("9.3: dye in store: a dyer's shop once, then the cloth, every week while its bags are wanted")
def _():
    s, m = rep(orders=[]), mem()
    s["crafts_watch"] = {"porcelain": 99, "toys": 99, "dye": 12, "undyed": 40, "dyed": 0, "kiln": {}}
    s["stocks"]["wood"] = 5000
    s["buildings"]["workshops"].pop("Dyers", None)
    def asked(t=0):
        ps, r = [], copy.deepcopy(s)
        r["date"]["year"] += t // 336
        r["date"]["tick"] += t % 336 * DAY
        C.rule(r, ctx(m), ps, [])
        return ps
    ps = asked()
    assert [p.action for p in ps] == [{"type": "place_mood_shop", "kind": "Dyers"}], ps
    C.record(ps[0].action, {"ok": False}, m, S.abs_tick(s))
    assert asked(10) == [], "refused: not again within a season"
    s["buildings"]["workshops"]["Dyers"] = 1
    ps = asked()
    assert [p.action for p in ps] == [{"type": "work_order", "recipe": "dye_cloth", "amount": 5}], ps
    C.record(ps[0].action, {"ok": True}, m, S.abs_tick(s))
    s["supplies"]["empty_bags"] = 0
    assert asked(6) == [] and len(asked(8)) == 1
    s["supplies"]["empty_bags"] = 9
    assert asked(8) == [] and len(asked(29)) == 1


@test("9.4: a tidying that failed doesn't hold back the training ground")
def _():
    s, m = rep(), mem()
    s["zoo_watch"] = {"grounds": 0, "stale": 0, "orders": 2, "beasts": 0, "asked": 0, "shown": 0}
    Z.record({"type": "zoo_training", "zone": False, "tidy": True}, {"ok": False}, m, S.abs_tick(s))
    ps = []
    Z.rule(s, ctx(m), ps, [])
    assert ps and ps[0].action["zone"] is True, ps


@test("9.4: one caged beast on show, a third at most; quiet for a season after a refusal and while one is being tamed")
def _():
    s, m = rep(), mem()
    s["zoo_watch"] = {"grounds": 1, "stale": 0, "orders": 0, "beasts": 2, "asked": 2, "shown": 2}
    def asked(c=None, before=()):
        ps = list(before)
        Z.rule(s, ctx(m, c or cfg()), ps, [])
        return [p.rule for p in ps]
    assert asked() == ["zoo_show"] and asked(cfg(zoo_show_on=False)) == []
    assert asked(before=[Proposal("tame_wild", {"type": "x"}, "", 5)]) == ["tame_wild"]
    s["zoo_watch"]["asked"] = 3
    assert asked() == []
    s["zoo_watch"]["asked"] = 0
    Z.record({"type": "zoo_show"}, {"ok": False}, m, S.abs_tick(s))
    assert asked() == []


@test("9.4: a training ground when an animal waits for one, the dead orders off; quiet after a refusal")
def _():
    s, m = rep(), mem()
    s["zoo_watch"] = {"grounds": 0, "stale": 2, "orders": 2, "beasts": 0, "asked": 0, "shown": 0}
    ps = []
    Z.rule(s, ctx(m), ps, [])
    assert ps[0].action == {"type": "zoo_training", "zone": True, "tidy": True}, ps
    Z.record(ps[0].action, {"ok": False}, m, S.abs_tick(s))          # (the dead orders still stand there)
    ps = []
    Z.rule(s, ctx(m), ps, [])
    assert ps == []


@test("3.7: a thirsty fort whose crops the AI sets still gets its field under the sky")
def _():
    s = rep()
    s["farms"]["plots_surface"] = 0
    s["farms"]["plot_list"] = [p for p in s["farms"]["plot_list"] if p["underground"]]
    s["stocks"]["drink"] = 10
    s["supplies"].update(brewable_plants=0, brewable_growths=0)
    for c in s["farms"]["crops"].values():
        c["seeds"] = 3 if c.get("underground") else c["seeds"]
    got = {}
    for on in (True, False):
        ps = []
        PF._crop_rules(s, mem(), cfg(stores_fields_on=on), ps, [])
        got[on] = [p.rule for p in ps]
    assert got == {True: ["surface_farm"], False: []}, got


@test("the whole planner on the report: the fields' plan is among its steps, no rule failed")
def _():
    s = rep()
    s["stores_watch"]["dress"] = {"due": 17, "back": 0, "over": 0}
    m = mem()
    S.note_cycle(s, m, cfg())
    out = planner.plan(s, m)
    text = json.dumps([str(x) for x in (out if isinstance(out, (list, tuple)) else [out])])
    assert "feature_stores" not in text and "feature_zoo" not in text and "feature_crafts" not in text, text[-900:]


@test("review: a crop set but never sown is no field and no seed; a feature switched off switches its packages off")
def _():
    s = rep()
    for p in s["farms"]["plot_list"]:
        p.update(dead=True, crops=["X"] * 4)
    assert not [p for p in PF.farm_plots_live(s, cfg()) if not p.get("dead")]
    plots = [{"tiles": 20, "underground": True, "crops": ["A"] * 4}]
    s["farms"].update(season="summer", crops={k: {"seeds": n, "stock": 0, "brews": "plant", "underground": True, "seasons": ["summer"]}
                                              for k, n in (("A", 0), ("B", 60))})
    assert S.fields_plan(s, mem(), cfg(), 20, plots, 20)["summer"] == [["B", 20]]
    plots[0]["lately"] = True
    assert S.fields_plan(s, mem(), cfg(), 20, plots, 20)["summer"] == [["B", 20]], "harvested: its seeds are in the store's count"
    assert not S.sown_fields([dict(plots[0], dead=True)], cfg())[0]["dead"]
    plots[0]["sown"] = True
    assert "A" in dict(S.fields_plan(s, mem(), cfg(), 20, plots, 20)["summer"])
    assert not S.conf(cfg(stores_on=False), "stores_fields_on") and S.conf(cfg(stores_on=False), "stores_spare") == 6
    s["stores_watch"]["dress"] = {"over": 3}
    ps = []
    S.off_rule(s, ctx(c=cfg(stores_on=False)), ps, [])
    assert ps[0].action == {"type": "stores_dress", "off": True} and features.FEATURES["stores"]["off"]


@test("review: no field under the sky while an agitated flier or the alarm is about, thirsty or not")
def _():
    s = rep(others_on_map={"threats": [{"name": "raven", "agitated": True, "flier": True}]})
    s["farms"]["plots_surface"] = 0
    s["farms"]["plot_list"] = [p for p in s["farms"]["plot_list"] if p["underground"]]
    s["stocks"]["drink"] = 10
    s["supplies"].update(brewable_plants=0, brewable_growths=0)
    for c in s["farms"]["crops"].values():
        c["seeds"] = 3 if c.get("underground") else c["seeds"]
    for change, want in (({}, 0), ({"others_on_map": {"threats": []}}, 1), ({"others_on_map": {}, "civ_alert": True}, 0)):
        ps = []
        PF._crop_rules(dict(s, **change), mem(), cfg(), ps, [])
        assert len(ps) == want, (change, ps)


@test("3.7 table: one plan: two thresholds, the winter's store counts, no ban on cheap food without worthy food")
def _():
    s, m = rep(), mem()
    s["date"]["season"] = "summer"
    target = S.table_target(s, m, cfg())
    s["stocks"].update(prepared_meals=int(target) + 1, cheese=0, meat=0)
    s["supplies"].update(meal_servings=99999, flour=0)
    S.note_cycle(s, m, cfg())
    assert m.ext["stores"]["table"] == "good"
    s["stocks"]["prepared_meals"] = int(target * 0.9)
    S.note_cycle(s, m, cfg())
    assert m.ext["stores"]["table"] == "good" and S.table_mode(s, mem(), cfg()) == "feed"
    s["stocks"]["prepared_meals"] = int(target * 0.8)
    S.note_cycle(s, m, cfg())
    assert m.ext["stores"]["table"] == "feed"
    s["date"]["season"] = "winter"
    s["supplies"]["brewable_plants"] = 100                 # (0.112: beside plenty of plants no larger store is cooked)
    assert S.table_target(s, m, cfg()) > target
    s["stocks"]["prepared_meals"] = 9999
    ban = lambda: [Proposal(r, {"type": t, "ban": b}, "", 8) for r, t, b in
                   (("meal_drink", "kitchen_drinks", True), ("meal_cheap", "kitchen_cheap", True), ("meal_cheap", "kitchen_cheap", False))]
    ps = ban()
    S.table_filter(s, ctx(mem()), ps, [])
    assert [p.action["ban"] for p in ps if "ban" in p.action] == [False], ps
    s["stocks"]["meat"], ps = 40, ban()
    S.table_filter(s, ctx(mem()), ps, [])
    assert len([p for p in ps if "ban" in p.action]) == 3


@test("3.7 flour: run200's bags: the 19 bare are soldiers no cloth helps, so bags are sewn again; a bare civilian still holds them")
def _():
    from planner_comfort import bags_wait
    s = rep()
    s["needs"]["clothing"]["without"] = {"shoes": 5, "legs": 19, "body": 1}
    bags = lambda: [order("yarn_bag", 5, "bags")]
    for bare, on, left in ((19, True, 1), (0, True, 0), (19, False, 0)):
        s["stores_watch"]["dress"], ps = {"bare": bare}, bags()
        bags_wait(s, cfg(stores_dress_on=on), ps, [])
        assert len(ps) == left, (bare, on, ps)


@test("review: the cloth goes to the bare first, a few pieces ahead only when nobody lacks any")
def _():
    from planner_clothes import sew
    s = rep(orders=[])
    s["dwarves"]["total"], s["society"]["pop_cap"], s["tools"]["tailor"] = 40, 100, False
    s["needs"]["clothing"].update(without={"shoes": 0, "legs": 0, "body": 3}, free_clothes={"legs": {}, "body": []}, wearable={})
    s["supplies"]["cloth_kinds"] = {"plant": 0, "silk": 0, "yarn": 30}
    ps = []
    sew(s, cfg(), 40, ps, Memory())
    assert [(p.action["recipe"], p.action["amount"]) for p in ps] == [("yarn_shirt", 3)], ps
    s["needs"]["clothing"]["without"]["body"], ps = 0, []
    sew(s, cfg(), 40, ps, Memory())
    assert len(ps) == 1 and "ahead" in ps[0].reason, ps


if __name__ == "__main__":
    finish()
