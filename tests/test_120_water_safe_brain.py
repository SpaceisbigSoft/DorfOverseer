from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

from types import SimpleNamespace  # noqa: E402

from lupa.lua53 import LuaRuntime  # noqa: E402

from features import f_water_safe  # noqa: E402


def make_bridge():
    lua = LuaRuntime()
    path = ROOT / "lua" / "ai-feat-water_safe.lua"
    feature, stub = lua.execute("""
        local src, name = ...
        local stub = {on = true, begins = 0, standings = 0}
        local works = {
            set = function(opts, dry_run)
                if not dry_run then stub.on = opts.on end
                return {ok = true, on = opts.on, dry_run = dry_run}
            end,
            report = function()
                return {on = stub.on, works = {well = {ok = false, why = 'no water'}}}
            end,
            begin = function()
                stub.begins = stub.begins + 1
                if stub.fail then error('begin failed') end
            end,
            standing = function()
                stub.standings = stub.standings + 1
                if stub.fail then error('standing failed') end
            end,
        }
        local modules = {['ai-water-safe-works'] = works}
        local env = setmetatable({
            reqscript = function(script) return assert(modules[script], script) end,
        }, {__index = _G})
        assert(load(src, name, "t", env))()
        return env.FEATURE, stub
    """, path.read_text(encoding="utf-8"), "@" + str(path))
    return lua, feature, stub


def make_context(**cfg):
    return SimpleNamespace(cfg=cfg, memory=SimpleNamespace(ext={}))


@test("planner sends on when the bridge differs from the default")
def _():
    proposals = []
    f_water_safe.mode_rule({"water_safe": {"on": False, "works": {}}}, make_context(), proposals, [])
    assert len(proposals) == 1
    proposal = proposals[0]
    assert proposal.rule == "water_safe_mode" and proposal.priority == 5
    assert proposal.action == {"type": "water_safe_mode", "on": True}


@test("planner sends nothing when the bridge agrees")
def _():
    proposals = []
    for on in (True, False):
        f_water_safe.mode_rule({"water_safe": {"on": on}}, make_context(water_safe_on=on), proposals, [])
    assert proposals == []


@test("planner sends nothing for an old bridge or a non-boolean report")
def _():
    proposals = []
    ctx = make_context()
    for snapshot in ({}, {"water_safe": {}}, {"water_safe": {"on": 1}}):
        f_water_safe.mode_rule(snapshot, ctx, proposals, [])
    assert proposals == []


@test("planner sends off as false and only literal true counts as on")
def _():
    for value in (False, 1):
        proposals = []
        f_water_safe.mode_rule({"water_safe": {"on": True}}, make_context(water_safe_on=value), proposals, [])
        assert len(proposals) == 1
        assert proposals[0].action == {"type": "water_safe_mode", "on": False}


@test("bridge forwards off, dry runs, and the works report")
def _():
    lua, feature, stub = make_bridge()
    assert feature.name == "water_safe" and feature.dry_ok[1] == "water_safe_mode"
    mode = feature.actions.water_safe_mode

    preview = mode(lua.execute("return {on = false, dry_run = true}"))
    assert preview.ok is True and preview.on is False and preview.dry_run is True
    assert stub.on is True

    result = mode(lua.execute("return {on = false, dry_run = 1}"))
    assert result.ok is True and result.on is False and result.dry_run is False
    report = feature.sections.water_safe()
    assert report.on is False
    assert report.works.well.ok is False and report.works.well.why == "no water"

    assert mode(lua.execute("return {}")).on is True
    assert stub.on is True


@test("bridge begins on load and calls standing once per ensure")
def _():
    _, feature, stub = make_bridge()
    feature.on_load()
    assert stub.begins == 1 and stub.standings == 0
    feature.ensure()
    assert stub.standings == 1

    stub.fail = True
    feature.on_load()
    feature.ensure()
    assert stub.begins == 2 and stub.standings == 2

    feature.on_unload()
    assert stub.begins == 2 and stub.standings == 2


if __name__ == "__main__":
    sys.exit(finish())
