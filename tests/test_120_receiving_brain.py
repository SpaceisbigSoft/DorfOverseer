from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

from unittest.mock import patch  # noqa: E402

import features  # noqa: E402
import planner_receiving as P  # noqa: E402
import planner_siege_lane as L  # noqa: E402
import planner_taverns as T  # noqa: E402
from planner_core import PLANNER_CONFIG, TICKS_PER_DAY, Memory, Proposal  # noqa: E402
from planner_record import record  # noqa: E402
from planner_select import select  # noqa: E402

features.load()


class Ctx:
    def __init__(self, traits=None, **cfg):
        self.cfg = {**PLANNER_CONFIG, **P.CONFIG, **cfg}
        self.memory = Memory()
        self.traits = {} if traits is None else traits
        self.rules, self.citizens, self.now = {}, 60, 0


def fort(day=20, year=250, **sections):
    return {
        "date": {"year": year, "tick": day * TICKS_PER_DAY},
        "wagons_way": {"on": True},
        "receiving": {"on": {"court": True, "guest": True}, "stage": "plan"},
        **sections,
    }


def ask(rule, s, ctx=None):
    proposals, notes = [], []
    rule(s, Ctx() if ctx is None else ctx, proposals, notes)
    return proposals, notes


def actions(proposals):
    return [p.action for p in proposals]


@test('F08 opts a joined plain Deep Mine into bays without opting it into annexes or guest rooms')
def _():
    from design_rules import PRESET_SLIDERS

    deep = {k.casefold(): v for k, v in PRESET_SLIDERS['Deep mine'].items()}
    s = fort(inner_depot={'joined': True})
    ctx = Ctx(deep)
    with patch.object(P, 'young_fort', return_value=False), patch.object(L, 'lane_quiet', return_value=True):
        assert P.plain(deep, ctx.cfg)
        assert actions(ask(P.court_rule, s, ctx)[0]) == [
            {'type': 'receiving', 'want': False, 'guests': False, 'street': False, 'bays': True},
        ]
        assert actions(ask(P.court_rule, s, Ctx(deep, deep_depot_bays_on=False))[0]) == []
        s['inner_depot']['joined'] = False
        assert actions(ask(P.court_rule, s, Ctx(deep))[0]) == []

        s['inner_depot']['joined'] = True
        s['receiving'].update(stage='none', options={'want': False, 'guests': False, 'street': False},
                              store={'state': 'ready', 'bay': True})
        assert actions(ask(P.court_rule, s, Ctx(deep, deep_depot_bays_on=False))[0]) == [
            {'type': 'receiving', 'want': False, 'guests': False, 'street': False, 'bays': False},
        ]


@test('F08 a plain Deep Mine reconciles a lost finished bay after reload')
def _():
    from design_rules import PRESET_SLIDERS

    deep = {k.casefold(): v for k, v in PRESET_SLIDERS['Deep mine'].items()}
    receiving = {'stage': 'store_lost', 'store': {'bay': True, 'state': 'done'},
                 'options': {'want': False, 'guests': False, 'street': False}}
    s = fort(receiving=receiving)
    release = [{'type': 'receiving', 'want': False, 'guests': False, 'street': False, 'bays': False}]
    with patch.object(P, 'young_fort', return_value=False), patch.object(L, 'lane_quiet', return_value=True):
        assert actions(ask(P.court_rule, s, Ctx(deep))[0]) == release
        s['inner_depot'] = {'joined': True}
        for switch in ('deep_depot_bays_on', 'wagon_way_on'):
            assert actions(ask(P.court_rule, s, Ctx(deep, **{switch: False}))[0]) == release
        receiving['stage'] = 'done'
        assert actions(ask(P.court_rule, s, Ctx(deep, deep_depot_bays_on=False))[0]) == []


@test('F08 Merchant bays require the wagon switch and bay-only bridges do not reserve guest space')
def _():
    from design_rules import PRESET_SLIDERS

    merchant = {k.casefold(): v for k, v in PRESET_SLIDERS['Merchant city'].items()}
    s = fort(inner_depot={'joined': True})
    with patch.object(P, 'young_fort', return_value=False), patch.object(L, 'lane_quiet', return_value=True):
        on, = actions(ask(P.court_rule, s, Ctx(merchant))[0])
        assert on['want'] and on['bays']
        off, = actions(ask(P.court_rule, s, Ctx(merchant, wagon_way_on=False))[0])
        assert off['want'] and 'bays' not in off

    s['receiving'].update(bridge={'state': 'ready', 'bay_only': True}, options={'want': False})
    assert not P.guest_coming(s, Ctx().cfg)
    s['receiving']['options']['want'] = True
    assert P.guest_coming(s, Ctx().cfg)


@test("each of the three low sliders can give the fort a plain entry")
def _():
    cfg = Ctx().cfg
    for key in ("outsiders", "surface", "trade"):
        assert P.plain({key: -40}, cfg) == f"a plain low entry ({key.capitalize()} -40)"
    assert P.plain({"trade": -90, "surface": -80, "outsiders": -60}, cfg) == "a plain low entry (Outsiders -60)"
    assert P.plain({"outsiders": "-90", "surface": float("-inf"), "trade": []}, cfg) is None
    assert P.plain({"trade": -39}, cfg) is None


@test("a street needs Trade and Growth, and a ward needs Fortification and Growth")
def _():
    cfg = Ctx().cfg
    assert P.street({"trade": 25, "growth": 25}, cfg)
    assert not P.street({"trade": 24, "growth": 60}, cfg)
    assert not P.street({"trade": 60, "growth": 24}, cfg)
    assert P.ward({"fortification": 40, "growth": 40}, cfg)
    assert not P.ward({"fortification": 39, "growth": 60}, cfg)
    assert not P.ward({"fortification": 60, "growth": 39}, cfg)
    assert not P.street({"trade": "50", "growth": 50}, cfg)


@test("a young fort can claim its first wagon way even when the lane is unrestful")
def _():
    s = fort()
    with patch.object(P, "young_fort", return_value=True), patch.object(L, "lane_quiet", return_value=False):
        assert ask(P.way_rule, s) == (
            [Proposal("wagon_way", {"type": "wagon_way"}, "claim a way for the wagons", 5)], [],
        )
        assert ask(P.court_rule, s) == ([], [])
        s["wagons_way"].update(state="ready", looked=P.abs_tick(s) - 100800)
        assert ask(P.way_rule, s) == ([], [])


@test("the wagon way is checked next season or after a day if unsettled, and a blockage gives its reason")
def _():
    s = fort()
    way = s["wagons_way"]
    now = P.abs_tick(s)
    with patch.object(L, "lane_quiet", return_value=True):
        way.update(state="ready", looked=now)
        assert ask(P.way_rule, s) == ([], [])
        way["looked"] = now - 100800
        assert actions(ask(P.way_rule, s)[0]) == [{"type": "wagon_way"}]
        for state in ("clearing", "blocked", "none"):
            way.update(state=state, looked=now - TICKS_PER_DAY + 1, why="a tree in the road")
            expected = ["the wagon way is blocked (a tree in the road)"] if state == "blocked" else []
            assert ask(P.way_rule, s) == ([], expected)
            way["looked"] -= 1
            proposals, notes = ask(P.way_rule, s)
            assert actions(proposals) == [{"type": "wagon_way"}] and notes == expected
    with patch.object(L, "lane_quiet", return_value=False):
        way["state"] = "blocked"
        assert ask(P.way_rule, s) == ([], ["the wagon way is blocked (a tree in the road)"])


@test("legacy reports and replies keep the original once-a-year caravan offer")
def _():
    ctx = Ctx()
    early = {"type": "wagon_way", "look": True}
    with patch.object(L, "lane_quiet", return_value=True):
        for year, day, expected in (
            (250, 139, []), (250, 140, [early]), (250, 168, []),
            (251, 139, []), (251, 168, [early]), (252, 169, []),
        ):
            s = fort(day=day, year=year)
            s["wagons_way"].update(state="ready", looked=P.abs_tick(s))
            proposals, _ = ask(P.way_rule, s, ctx)
            assert actions(proposals) == expected
            if proposals:
                record([(proposals[0], {"ok": True, "clear": True})], s, ctx.memory, ctx.cfg)
            assert ask(P.way_rule, s, ctx) == ([], [])
        ctx.memory.ext["receiving"] = {"autumn": 253}
        s = fort(day=140, year=253)
        s["wagons_way"].update(state="clear", looked=P.abs_tick(s))
        assert ask(P.way_rule, s, ctx) == ([], [])


@test("survival gets the only slot and only a matched completed inspection spends the annual look")
def _():
    ctx = Ctx(max_actions_per_cycle=1, years_on=False, upkeep_first_on=True)
    ctx.memory.ext["receiving"] = {"autumn": 250}
    s = fort(day=140)
    s["wagons_way"].update(state="clear", eligible=False, look_eligible=True)
    thirst = Proposal("well", {"type": "place_well", "inside_only": True}, "water for thirsty dwarves", 5)
    with patch.object(L, "lane_quiet", return_value=True):
        wagon, = ask(P.way_rule, s, ctx)[0]
        assert wagon.action == {"type": "wagon_way", "look": True}
        assert select([wagon, thirst], s, ctx.memory, ctx.cfg)[0] == [thirst]
        s["date"]["tick"] += TICKS_PER_DAY
        assert select(ask(P.way_rule, s, ctx)[0], s, ctx.memory, ctx.cfg)[0] == [wagon]
        for reply in ({"ok": None}, {"ok": False, "searching": True},
                      {"ok": False, "search_outcome": "inconclusive"},
                      {"ok": True, "inspection_completed": True, "dry_run": True}):
            record([(wagon, reply)], s, ctx.memory, ctx.cfg)
            assert ask(P.way_rule, s, ctx)[0] == [wagon]
        assert any(row["action"] == wagon.action and row["ok"] is None for row in ctx.memory.recent_actions)
        plain_wagon = Proposal("wagon_way", {"type": "wagon_way"}, "check the wagon way", 5)
        record([(plain_wagon, {"ok": True, "inspection_completed": True})], s, ctx.memory, ctx.cfg)
        assert ask(P.way_rule, s, ctx)[0] == [wagon]
        record([(wagon, {"ok": False, "waiting": True, "inspection_completed": True})], s, ctx.memory, ctx.cfg)
        assert ask(P.way_rule, s, ctx) == ([], [])


@test("same-tick carried readiness waits for a fresh wagon report")
def _():
    ctx = Ctx()
    s = fort(day=140)
    with patch.object(L, "lane_quiet", return_value=True):
        s["wagons_way"].update(state="clear", eligible=False, look_eligible=True, check_id="inspect:saved")
        wagon, = ask(P.way_rule, s, ctx)[0]
        assert wagon.action["id"] == "inspect:saved:look"
        record([(wagon, {"ok": None})], s, ctx.memory, ctx.cfg)
        s["perf"] = {"kept_age": {"wagons_way": {"days": 0, "real_s": 0}}}
        assert ask(P.way_rule, s, ctx) == ([], [])
        s.pop("perf")
        s["wagons_way"] = {"on": True, "state": "none", "eligible": True, "look_eligible": False, "check_id": "lead:fresh"}
        assert actions(ask(P.way_rule, s, ctx)[0]) == [{"type": "wagon_way", "id": "lead:fresh"}]
        s["wagons_way"].update(state="clear", eligible=False, look_eligible=True, check_id="inspect:fresh")
        assert actions(ask(P.way_rule, s, ctx)[0]) == [{"type": "wagon_way", "look": True, "id": "inspect:fresh:look"}]
        assert ctx.memory.recent_actions[-1]["ok"] is None


@test("a plain court gives one note, and other courts require a mature fort and a quiet lane")
def _():
    s = fort()
    low = Ctx(traits={"outsiders": -60})
    with patch.object(P, "young_fort", return_value=False), patch.object(L, "lane_quiet", return_value=True):
        assert ask(P.court_rule, s, low) == ([], ["a plain low entry (Outsiders -60)"])
        assert ask(P.court_rule, s, low) == ([], [])
    for young, quiet in ((True, True), (False, False)):
        with patch.object(P, "young_fort", return_value=young), patch.object(L, "lane_quiet", return_value=quiet):
            assert ask(P.court_rule, s) == ([], [])


@test("court work sends public guest access and uses the same strip for a street or ward")
def _():
    s = fort()
    with patch.object(P, "young_fort", return_value=False), patch.object(L, "lane_quiet", return_value=True):
        for traits, tavern, guest_on, guest, strip in (
            ({}, "public", True, True, False),
            ({"trade": 25, "growth": 25}, "private", True, False, True),
            ({"fortification": 40, "growth": 40}, "public", True, True, True),
            ({}, "public", False, False, False),
        ):
            ctx = Ctx(traits=traits, guest_way_on=guest_on)
            with patch.object(T, "how", return_value=tavern):
                action = {"type": "receiving", "want": True, "guests": guest, "street": strip}
                assert ask(P.court_rule, s, ctx) == (
                    [Proposal("receiving", action, "lay out the receiving court by the inner depot", 7)], [],
                )
                assert ctx.memory.ext["receiving"]["sent"] == {key: action[key] for key in ("want", "guests", "street")}
        with patch.object(T, "how", side_effect=RuntimeError("unread tavern")):
            assert P.guests(s, Ctx().memory) is False


@test("changed opts refresh an idle court once the depot is joined, and a waiting court gives its reason")
def _():
    old = {"want": True, "guests": False, "street": False}
    wanted = {"type": "receiving", **old, "guests": True}
    with (patch.object(P, "young_fort", return_value=False), patch.object(L, "lane_quiet", return_value=True),
          patch.object(T, "how", return_value="public")):
        for stage, joined in (("none", True), ("wait", 0), ("done", {"state": "up"})):
            s = fort(inner_depot={"joined": False})
            s["receiving"].update(stage=stage, why="waiting for the lever")
            ctx = Ctx()
            ctx.memory.ext["receiving"] = {"sent": old.copy()}
            expected = ["the receiving court waits (waiting for the lever)"] if stage == "wait" else []
            assert ask(P.court_rule, s, ctx) == ([], expected)
            if isinstance(joined, dict):
                s["receiving"]["bridge"] = joined
            else:
                s["inner_depot"]["joined"] = joined
            proposals, notes = ask(P.court_rule, s, ctx)
            assert actions(proposals) == [wanted] and notes == expected
            assert ask(P.court_rule, s, ctx) == ([], expected)


@test("a held court offer retries until the bridge applies its options and after the bridge reloads")
def _():
    from planner import select

    ctx = Ctx(max_actions_per_cycle=1, years_on=False, upkeep_first_on=True)
    s = fort(inner_depot={"joined": True})
    reset = {"want": False, "guests": False, "street": False}
    s["receiving"].update(stage="none", why="the receiving court is switched off", options=reset)
    wanted = {"want": True, "guests": False, "street": False}
    thirst = Proposal("well", {"type": "place_well", "inside_only": True}, "water for thirsty dwarves", 5)
    with (patch.object(P, "young_fort", return_value=False),
          patch.object(L, "lane_quiet", return_value=True),
          patch.object(T, "how", return_value="private")):
        offer, = ask(P.court_rule, s, ctx)[0]
        assert offer.action == {"type": "receiving", **wanted}
        assert select([offer, thirst], s, ctx.memory, ctx.cfg)[0] == [thirst]
        s["date"]["tick"] += TICKS_PER_DAY
        assert select(ask(P.court_rule, s, ctx)[0], s, ctx.memory, ctx.cfg)[0] == [offer]
        s["receiving"]["options"] = wanted
        assert ask(P.court_rule, s, ctx) == ([], [])
        ctx.memory = Memory.from_dict(ctx.memory.to_dict())
        s["receiving"]["options"] = reset
        assert ask(P.court_rule, s, ctx)[0] == [offer]


@test("switches send only changed settings, and the off hook clears all four")
def _():
    s = fort()
    assert ask(P.switch_rule, s) == ([], [])
    for setting, key in (("wagon_way_on", "way"), ("receiving_court_on", "court"), ("guest_way_on", "guest")):
        ctx = Ctx(**{setting: False})
        action = {"type": "receiving_switch", key: False}
        assert ask(P.switch_rule, s, ctx) == (
            [Proposal("receiving_switch", action, "set the wagon way, court and guest switches as configured", 5)], [],
        )
        if key == "way":
            assert ask(P.way_rule, s, ctx) == ([], [])
        elif key == "court":
            assert ask(P.court_rule, s, ctx) == ([], [])
        else:
            with patch.object(P, "young_fort", return_value=False), patch.object(L, "lane_quiet", return_value=True):
                with patch.object(T, "how", return_value="public"):
                    assert actions(ask(P.court_rule, s, ctx)[0]) == [
                        {"type": "receiving", "want": True, "guests": False, "street": False},
                    ]

    off = {"type": "receiving_switch", "way": False, "court": False, "guest": False}
    ctx = Ctx(wagon_way_on=False, receiving_court_on=False, guest_way_on=False)
    assert actions(ask(P.switch_rule, s, ctx)[0]) == [off]
    shutdown = Proposal(
        "receiving_switch", {**off, "winter": False},
        "switch off the wagon way, winter roads, receiving court and guest ways", 1,
    )
    assert ask(P.off, s) == ([shutdown], [])
    s["wagons_way"]["on"] = False
    s["receiving"]["on"] = {"court": False, "guest": False}
    assert ask(P.off, s) == ([], [])
    assert ask(P.switch_rule, s, ctx) == ([], [])
    assert actions(ask(P.switch_rule, s)[0]) == [{"type": "receiving_switch", "way": True, "court": True, "guest": True}]


@test("winter roads alone trigger shutdown exactly until the switch is reported off")
def _():
    s = fort(wagons_way={"on": False, "winter_on": True},
             receiving={"on": {"court": False, "guest": False}})
    expected = {"type": "receiving_switch", "way": False, "court": False, "guest": False, "winter": False}
    assert ask(P.off, s) == ([Proposal(
        "receiving_switch", expected, "switch off the wagon way, winter roads, receiving court and guest ways", 1,
    )], [])
    ctx = Ctx(wagon_way_on=False, receiving_court_on=False, guest_way_on=False, winter_wells_roads_on=False)
    assert actions(ask(P.switch_rule, s, ctx)[0]) == [{"type": "receiving_switch", "winter": False}]
    s["wagons_way"]["winter_on"] = False
    assert ask(P.off, s) == ([], [])
    assert ask(P.switch_rule, s, ctx) == ([], [])


@test("guest access is coming only with a usable bridge and unfinished, unrefused guest work")
def _():
    s = fort()
    cfg = Ctx().cfg
    sec = s["receiving"]
    assert not P.guest_coming(s, cfg)
    for state in ("building", "ready", "up"):
        sec["bridge"] = {"state": state}
        assert P.guest_coming(s, cfg) == (state in ("ready", "up"))
    for setting in ("guest_way_on", "receiving_court_on"):
        assert not P.guest_coming(s, {**cfg, setting: False})
    sec["guest"] = {"state": "done", "ways": 2}
    assert not P.guest_coming(s, cfg)
    with patch.object(P, "young_fort", return_value=True):
        assert ask(P.court_rule, s) == ([], ["the guests' rooms have 2 ways into the fort past the inner bridge"])
    sec["guest"]["state"] = "building"
    assert P.guest_coming(s, cfg)
    for refused in (["guest"], {"guest": {"why": "no passage"}}):
        sec["refused"] = refused
        assert not P.guest_coming(s, cfg)


@test("junk reports are ignored and the journal records each new stage once")
def _():
    ctx = Ctx()
    ctx.memory.ext["receiving"] = ["junk"]
    cases = [fort(wagons_way=value, receiving=value) for value in (None, [], 7, {"error": "unread"})]
    cases += [fort(_errors=errors) for errors in (
        ["wagons_way", "receiving"], {"wagons_way": "unread", "receiving": "unread"},
    )]
    cases.append(fort(wagons_way={"on": 1, "state": []}, receiving={"on": [], "stage": {}, "guest": {"ways": "2"}}))
    for s in cases:
        for rule in (P.switch_rule, P.way_rule, P.court_rule, P.off):
            assert ask(rule, s, ctx) == ([], [])
        assert not P.guest_coming(s, ctx.cfg)
        assert P.note(s, ctx.memory, ctx.cfg) == []
        assert P.journal(s, ctx.memory) == []
    assert ctx.memory.ext["receiving"] == ["junk"]

    s = fort()
    s["wagons_way"]["state"] = "clearing"
    assert P.note(s, ctx.memory, ctx.cfg) == []
    assert P.journal(s, ctx.memory) == []
    s["wagons_way"]["state"] = "ready"
    s["receiving"]["stage"] = "done"
    for _ in range(2):
        assert P.note(s, ctx.memory, ctx.cfg) == []
    assert P.journal(s, ctx.memory) == [
        {"kind": "expansion", "text": "the wagon way (ready)"},
        {"kind": "expansion", "text": "the receiving court (done)"},
    ]
    assert P.journal(s, ctx.memory) == []


@test("Lua dispatches all three actions, reports real opts, and forgets both scripts on load")
def _():
    from lupa.lua53 import LuaRuntime, lua_type

    lua = LuaRuntime()
    load_feature = lua.eval("""
        function(src)
            local calls, fail = {}, {}
            local function script(tag)
                local methods = {}
                for _, name in ipairs({'step', 'set_on', 'report', 'forget'}) do
                    local key = tag .. '.' .. name
                    methods[name] = function(...)
                        calls[#calls + 1] = table.pack(key, ...)
                        if fail[key] then error('failed ' .. key) end
                        if name == 'set_on' then
                            local opts = ...
                            return {ok = true, changed = tag == 'way' or next(opts) ~= nil}
                        end
                        return {ok = true, tag = tag}
                    end
                end
                return methods
            end
            local scripts = {['ai-wagon-way'] = script('way'), ['ai-receiving'] = script('court')}
            local env = setmetatable({
                reqscript = function(name)
                    if fail[name] then error('failed ' .. name) end
                    return assert(scripts[name])
                end,
                df = {}, dfhack = {}, xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end,
            }, {__index = _G})
            assert(load(src, '@lua/ai-feat-receiving.lua', 't', env))()
            return env.FEATURE, calls, fail
        end
    """)
    feature, calls, fail = load_feature((ROOT / "lua" / "ai-feat-receiving.lua").read_text(encoding="utf-8"))

    def to_py(value):
        if lua_type(value) == "table":
            return {key: to_py(item) for key, item in value.items()}
        return value

    def args(index):
        call = calls[index]
        return tuple(to_py(call[i]) for i in range(1, call["n"] + 1))

    assert feature["name"] == "receiving"
    assert sorted(feature["dry_ok"].values()) == ["receiving", "receiving_switch", "wagon_way"]
    work, sections = feature["actions"], feature["sections"]

    assert work["wagon_way"](lua.table(look=True, dry_run=True))["ok"] is True
    assert work["wagon_way"](lua.table(look=1))["ok"] is True
    assert args(1) == ("way.step", {"look": True}, True)
    assert args(2) == ("way.step", {"look": False}, False)
    assert sections["wagons_way"]()["tag"] == "way"
    assert args(3) == ("way.report",)

    real = {"want": True, "guests": True, "street": False}
    dry = {"want": False, "guests": False, "street": True}
    assert work["receiving"](lua.table_from(real))["ok"] is True
    assert work["receiving"](lua.table_from({**dry, "guests": 1, "dry_run": True}))["ok"] is True
    report = sections["receiving"]()
    assert report["tag"] == "court" and to_py(report["options"]) == real
    assert args(4) == ("court.step", real, False)
    assert args(5) == ("court.step", dry, True)
    assert args(6) == ("court.report", real)

    switch = work["receiving_switch"]
    assert to_py(switch(lua.table(way=False, court=True, guest=False, dry_run=True))) == {"ok": True, "changed": True}
    assert args(7) == ("way.set_on", False, True)
    assert args(8) == ("court.set_on", {"court": True, "guest": False}, True)
    assert to_py(switch(lua.table(way=1, court="yes", guest=True))) == {"ok": True, "changed": True}
    assert args(9) == ("court.set_on", {"guest": True}, False)
    assert to_py(switch(lua.table(way=True))) == {"ok": True, "changed": True}
    assert args(10) == ("way.set_on", True, False)
    assert args(11) == ("court.set_on", {}, False)

    fail["way.set_on"] = True
    assert to_py(switch(lua.table(way=False, guest=False))) == {"ok": False, "changed": True}
    assert args(13) == ("court.set_on", {"guest": False}, False)
    fail["way.forget"] = True
    feature["on_load"]()
    assert args(14) == ("way.forget",)
    assert args(15) == ("court.forget",)
    assert to_py(sections["receiving"]()["options"]) == {"want": False, "guests": False, "street": False}
    assert args(16) == ("court.report", {})

    fail["ai-wagon-way"] = True
    assert sections["wagons_way"]()["error"]
    fail["court.step"] = True
    assert work["receiving"](lua.table(dry_run=True))["ok"] is False


if __name__ == "__main__":
    sys.exit(finish())
