"""(0.120) Workshop and storage placement on the made-up lands and the bridge's own Lua.

    python tests/test_120_work_join.py
"""
from __future__ import annotations

import sys
from functools import cache
from types import SimpleNamespace

from harness import finish, need_lua, test

need_lua()
import embark_world as EW  # noqa: E402


def fort(land="flat", **how):
    E = EW.Embark(land)
    r = E.act("found_fort", wide=True, **how)
    r = r[0] if isinstance(r, tuple) else r
    assert r["ok"], r
    return E, r


def start(E, kind, **a):
    for _ in range(300):
        r = E.act("start_project", kind=kind, **a)
        r = r[0] if isinstance(r, tuple) else r
        if not any(r.get(k) for k in ("searching", "looking", "again")):
            return r
        E.W.tick(30)
    return r


def plain(r):
    return EW.plain(r[0] if isinstance(r, tuple) else r)


def settle(E):
    E.finish()
    E.work()
    E.inside(4)
    E.finish()


def ready_fort():
    E, _ = fort()
    E.work()
    E.inside(4)
    return E


def work(E, *, loads=None, **options):
    settings = {"on": True, "level": 4, "limit": 60, "pull": 1, "serve": 200, **options}
    if loads is not None:
        settings["loads"] = E.lua.table_from(loads)
    return E.lua.table_from(settings)


def floor(E, *elevs):
    return E.lua.table_from({"elevs": E.lua.table_from(list(elevs))})


def place(E, kind, **a):
    r = plain(start(E, kind, **a))
    assert isinstance(r, dict) and r.get("ok"), r
    return r


def placement(r):
    f = r.get("floor") or {}
    assert isinstance(f, dict), r
    return r.get("z"), f.get("arm"), f.get("u")


def work_result(r):
    result = r.get("work")
    assert isinstance(result, dict) and result, r
    return result


def workshop_fort(*, score_first=False):
    E = ready_fort()
    options = {"work": work(E)} if score_first else {}
    r = place(E, "workshops", shops=["Masons", "Still", "Kitchen"], floor=floor(E, 59), **options)
    assert r.get("z") == 59, r
    settle(E)
    return E, r


def second_level(E, **options):
    return place(E, "storage", piles=["food", "stone", "wood"], room_size=7, floor=floor(E, 57, 59), **options)


@cache
def scored_storage():
    # Settled stockpiles can also serve the work_steps test.
    E, first = workshop_fort(score_first=True)
    storage = second_level(E, work=work(E, level=20))
    settle(E)
    return E, first, storage


def probe_orders(E, **options):
    orders = (
        ("workshops", {"shops": ["Masons", "Still", "Kitchen"]}),
        ("storage", {"piles": ["food", "stone", "wood"], "room_size": 7}),
        ("dining", {"tables": 10}),
        ("workshops", {"shops": ["Carpenters", "Craftsdwarfs", "Smelter"]}),
        ("storage", {"piles": ["bars_blocks", "finished_goods"], "room_size": 7}),
        ("workshops", {"shops": ["Kitchen"]}),
    )
    answers = []
    for kind, args in orders:
        answers.append(place(E, kind, **args, **options))
        settle(E)
    return answers


@test("switching work off preserves all six placements")
def _():
    before_fort = ready_fort()
    before = probe_orders(before_fort)
    off_fort = ready_fort()
    off = probe_orders(off_fort, work=off_fort.lua.table_from({"on": False}))

    for a, b in zip(before, off):
        assert "work" not in a and "work" not in b, (a, b)
        assert placement(a) == placement(b), (a, b)
    for E in (before_fort, off_fort):
        assert not E.errors, E.errors


@test("the first workshop has no trip and the next storage has steps within the limit")
def _():
    E, first, storage = scored_storage()
    assert "work" not in first, first
    result = work_result(storage)
    steps = result.get("steps")
    assert type(steps) in (int, float) and steps > 0 and not result.get("over"), storage
    assert not E.errors, E.errors


@test("a level cost of 20 moves storage to the standing shops' elevation")
def _():
    before_fort, _ = workshop_fort()
    before = second_level(before_fort)
    scored_fort, _, scored = scored_storage()

    assert before.get("z") == 57 and scored.get("z") == 59, (before, scored)
    work_result(scored)
    for E in (before_fort, scored_fort):
        assert not E.errors, E.errors


def storage_with_pull(pull):
    E, _ = workshop_fort()
    # Guess the load key from the shop name reported by work_steps.
    r = second_level(E, work=work(E, level=20, pull=pull, loads={"Masons": 2}))
    return E, r


@test("with a Masons load factor, higher pull gives at least as much weighed work")
def _():
    low_fort, low = storage_with_pull(0.5)
    high_fort, high = storage_with_pull(2)
    low_weighed = work_result(low).get("weighed")
    high_weighed = work_result(high).get("weighed")

    assert type(low_weighed) in (int, float) and type(high_weighed) in (int, float), (low, high)
    assert high_weighed >= low_weighed, (low, high)
    for E in (low_fort, high_fort):
        assert not E.errors, E.errors


@test("urgent storage ignores work and preserves its placement")
def _():
    before_fort, _ = workshop_fort()
    before = second_level(before_fort, urgent=True)
    scored_fort, _ = workshop_fort()
    urgent = second_level(scored_fort, urgent=True, work=work(scored_fort, level=20))

    assert "work" not in urgent, urgent
    assert placement(urgent) == placement(before), (before, urgent)
    for E in (before_fort, scored_fort):
        assert not E.errors, E.errors


@test("work_steps reports whole stone hauling steps and leaves looked alone on a dry run")
def _():
    E, _, _ = scored_storage()
    builder = E.mod("ai-builder")
    before = plain(builder.work_places_report()) or {}
    dry = plain(E.act("work_steps", level=4, limit=60, dry_run=True))
    after_dry = plain(builder.work_places_report()) or {}
    assert before.get("looked") == after_dry.get("looked"), (before, dry, after_dry)

    r = plain(E.act("work_steps", level=4, limit=60))
    assert isinstance(r, dict) and r.get("ok"), r
    rows = r.get("pairs") or []
    assert isinstance(rows, (list, dict)), r
    pairs = list(rows.values() if isinstance(rows, dict) else rows)
    assert all(isinstance(pair, dict) for pair in pairs), r
    masons = [pair for pair in pairs if pair.get("shop") == "Masons"]
    assert masons, r
    for pair in masons:
        steps = pair.get("steps")
        assert pair.get("flag") == "stone", r
        assert type(steps) in (int, float) and 1 <= steps <= 120 and steps == int(steps), r

    report = plain(builder.work_places_report())
    assert isinstance(report, dict) and report.get("n") == len(pairs), (r, report)
    assert not E.errors, E.errors


@test("a workplace survey that cannot save keeps the prior report and asks for a retry")
def _():
    E, _, _ = scored_storage()
    builder = E.mod("ai-builder")
    args = {"level": 4, "limit": 60}
    assert plain(E.act("work_steps", **args))["ok"]
    before = plain(builder.work_places_report())
    unpatch, tries = E.lua.execute("""
        local persistent = dfhack.persistent
        local old, tries = persistent.saveSiteData, 0
        persistent.saveSiteData = function(key, value)
            if key == 'ai-overseer/work-places' then tries = tries + 1; error('cannot save the survey') end
            return old(key, value)
        end
        return function() persistent.saveSiteData = old end, function() return tries end
        """)
    try:
        E.W.tick(1200)
        assert plain(E.act("work_steps", **args, dry_run=True))["ok"]
        assert tries() == 0
        for _ in range(2):
            result = plain(E.act("work_steps", **args))
            assert not result["ok"] and "cannot save the survey" in result.get("error", ""), result
            assert plain(builder.work_places_report()) == before
        assert tries() == 2
    finally:
        unpatch()
    assert plain(E.act("work_steps", **args))["ok"]
    assert plain(builder.work_places_report())["looked"] > before["looked"]


@test("only ordinary food and finished goods piles count as workshop partners")
def _():
    E = ready_fort()
    builder = E.mod("ai-builder")
    z = 59
    for flag, x, name in (
        ("food", 10, "AI refuge core meals"),
        ("food", 14, "AI refuge core drink"),
        ("food", 50, ""),
        ("finished_goods", 18, ""),
        ("finished_goods", 54, ""),
    ):
        pile = E.W.building("Stockpile", x, 30, x + 1, 31, z)
        pile.name = name
        pile.settings.flags[flag] = True
    store = {"x1": 18, "y1": 30, "x2": 19, "y2": 31, "z": z,
             "state": "done", "neck": [{"x": 20, "y": 30, "z": z}]}
    builder.site_put("ai-overseer/receiving", E.table({"store": store}))
    assert len(E.mod("ai-receiving").ground()) == 1
    stores = builder.work_things(E.table({"list": []})).stores
    assert [pile.x1 for pile in stores.food.values()] == [50]
    assert [pile.x1 for pile in stores.finished_goods.values()] == [54]


@test("eight seasons of twenty percent demand swings change the preferred store once")
def _():
    from planner_core_base import TICKS_PER_DAY
    from planner_work_places import CONFIG, SEASON, loads, note, work_action

    E = EW.Embark("flat")
    W = E.mod("ai-worksteps")
    memory = SimpleNamespace(ext={})
    choose = E.lua.eval("""function(W, q)
        local shops = {
            {shop = 'Kitchen', box = {x1 = 20, y1 = 30, x2 = 20, y2 = 30, z = 1}},
            {shop = 'Still', box = {x1 = 70, y1 = 30, x2 = 70, y2 = 30, z = 1}},
        }
        local function score(x)
            local function steps(to) return math.abs(to - x) end
            local total, load = W.store_cost('food', steps, shops, nil, nil, q)
            return W.mean(total, load, q)
        end
        return W.better(score(20), score(70)) and 'Still' or 'Kitchen'
    end""")
    names = []
    for season in range(8):
        kitchen = 24 if season % 2 == 0 else 16
        for day in range(0, SEASON, 7):
            s = {
                "date": {"year": 103 + season // 4, "tick": ((season % 4) * SEASON + day) * TICKS_PER_DAY},
                "dwarves": {"total": 60},
                "settings": {"traits": {}},
                "orders": [{"recipe": "prepare_easy_meal", "amount_left": kitchen},
                           {"recipe": "brew_drink", "amount_left": 40 - kitchen}],
                "buildings": {"workshops": {"Kitchen": 1, "Still": 1}},
            }
            note(s, memory, CONFIG)
        action = work_action({"type": "start_project", "kind": "storage"}, s, memory, CONFIG)
        names.append(choose(W, W.ask(E.table(action["work"]))))
    assert names == ["Kitchen"] + ["Still"] * 7, names
    assert loads(memory) == {"Kitchen": 2, "Still": 2}


@test("checking existing workshop floors and weighing a new floor share the work budget")
def _():
    E = ready_fort()
    B, W = E.mod("ai-builder"), E.mod("ai-worksteps")
    pile = E.W.building("Stockpile", 20, 30, 20, 30, 59)
    pile.settings.flags.food = True
    E.lua.execute("""
        local B, W, layout = ...
        local params = {kind = 'workshops', shops = {'Kitchen'}, work = {on = true}}
        local floor = {z = 59, anchor = {x = 10, y = 30}, stair = {x = 10, y = 30, z_bottom = 59},
                       area = {x1 = 10, y1 = 30, x2 = 10, y2 = 30}}
        local time = 0
        local old_os, old_flood, old_nearest, old_cost = B.os, W.flood, W.nearest, W.shop_cost
        B.os = {clock = function() return time end}
        W.flood = function() time = time + 0.65; return function() return 12 end, 1, true end
        W.nearest = function() return 70 end
        W.shop_cost = function() return 24, 1 end
        local ok, why = pcall(function()
            if B.work_begin then B.work_begin(params) end
            assert(B.work_near_first({floor}, params) == 1)
            local fallback = {kind = params.kind, work = params.work}
            local ctx = B.work_context(fallback, {list = {}})
            local cand = {}
            B.work_weigh(ctx, cand, floor, {build = {{x = 0, y = 0, text = layout.WORKSHOPS.Kitchen}}})
            assert(cand.walk == nil and B.work_done(ctx), 'the second decision exceeded the shared budget')
        end)
        B.os, W.flood, W.nearest, W.shop_cost = old_os, old_flood, old_nearest, old_cost
        assert(ok, why)
    """, B, W, E.mod("ai-layouts"))


@test("a kitchen near a standing food store and dining hall has fewer than 60 work steps")
def _():
    E = ready_fort()
    place(E, "storage", piles=["food"], room_size=7)
    settle(E)
    place(E, "dining", tables=10)
    settle(E)
    kitchen = place(E, "workshops", shops=["Kitchen"], work=work(E))

    steps = work_result(kitchen).get("steps")
    assert type(steps) in (int, float) and steps < 60, kitchen
    assert not E.errors, E.errors


@test("forts of different types still place their shops and stores differently with the walks weighed")
def _():
    orders = (
        ("workshops", {"shops": ["Masons", "Still", "Kitchen"]}),
        ("storage", {"piles": ["food", "stone"], "room_size": 7}),
        ("workshops", {"shops": ["Carpenters", "Craftsdwarfs"]}),
        ("storage", {"piles": ["wood", "furniture"], "room_size": 7}),
    )
    placements = []
    for elevs, dirs, run_max, arms_max, pull in (
        ([58, 57, 59], ["north"], 20, 2, 1.4),
        ([59, 58, 57], ["east", "west"], 48, 4, 2),
    ):
        E = ready_fort()
        hint = E.lua.table_from({
            "elevs": E.lua.table_from(elevs),
            "dirs": E.lua.table_from(dirs),
            "run_max": run_max,
            "arms_max": arms_max,
        })
        settings = work(E, pull=pull)
        answers = []
        for kind, args in orders:
            r = place(E, kind, **args, floor=hint, work=settings)
            answers.append(placement(r))
            settle(E)
        assert not E.errors, E.errors
        placements.append(answers)

    war_hold, merchant_city = placements
    assert sum(a != b for a, b in zip(war_hold, merchant_city)) >= 2, (war_hold, merchant_city)


if __name__ == "__main__":
    sys.exit(finish())
