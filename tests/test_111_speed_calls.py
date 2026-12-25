"""(0.111, 2.7) A cycle's steps in few calls (brain/cycle_calls.py), the events with the report.

    python tests/test_111_speed_calls.py
"""

from __future__ import annotations

import json
import sys
from types import SimpleNamespace as NS

import test_r40_batch as R
from harness import ROOT, finish, make_test

sys.path.insert(0, str(ROOT / "brain"))
import bridge as B  # noqa: E402
import cycle_calls as C  # noqa: E402
import overseer  # noqa: E402
from bridge import Bridge, BridgeError  # noqa: E402
from dfhack import DFHackError  # noqa: E402
from planner_core import PLANNER_CONFIG  # noqa: E402


def _before():
    R._before()
    B.EVENTS_KEPT.update(list=None, fort=None)
    PLANNER_CONFIG["call_batch_on"] = True


test = make_test(before=_before)


def step(ty, **a):
    return NS(rule=ty, action={"type": ty, **a}, reason="", priority=5)


def cycles(on, **kw):
    PLANNER_CONFIG["call_batch_on"] = on
    try:
        return R.cycle_run(True, **kw)
    finally:
        PLANNER_CONFIG["call_batch_on"] = True


@test("the same steps, order and answers in fewer calls; off: exactly the calls of before")
def _():
    calls_n, ran_n, dec_n, _b = cycles(True)
    B.EVENTS_KEPT["list"] = None
    calls_o, ran_o, dec_o, _b = cycles(False)
    assert dec_n == dec_o and len(dec_n) > 5, (dec_n, dec_o)
    assert [a["type"] for a in ran_n] == [a["type"] for a in ran_o]
    n, o = (sum(c in ("act", "batch") for c in x) for x in (calls_n, calls_o))
    assert n + 3 <= o, (n, o, calls_n)


@test("a run stops at a level, a screen, a long search, a deletion; in copilot at a big step; a short survey joins")
def _():
    a, z = step("tool"), step("work_order")
    for x in (step("start_project", kind="well"), step("send_mission"), step("scan_entrances"), step("survey_water"),
              step("survey_water", seconds=2), step("cleanup_items"), step("save_game")):
        assert C.run([a, x, z], 0) == [a] and C.run([a, x, z], 1) == [] and C.run([a, x, z], 2) == [z], x
    s = step("survey_water", tunnel=70, seconds=0.3)
    assert C.run([a, s, z], 0) == [a, s, z]
    assert C.run([a, step("cleanup_items", dry_run=True)], 0)[1:]
    from overseer_words import is_big
    big = next(x for x in (step("start_project"), step("smooth_level"), step("squad_orders", kill=[1]), step("make_squad"),
                           step("civ_alert", on=True), step("dig_out"), step("explore_dig")) if is_big(x.action))
    assert not C.may_join(big, copilot=True)


@test("no answer to the call: each of its steps says so, none is sent again, the rest wait")
def _():
    b, g = R.game()
    ps = [step("tool", name=str(i)) for i in range(4)]
    g.fail_batch = "timeout"
    got = C.send(b, ps)
    assert len(got) == 4 and all(isinstance(r, DFHackError) for r in got.values()) and g.calls == ["batch"] and not g.ran


@test("one refused, one failing: the others go on, each its own answer")
def _():
    b, g = R.game(refuse={"work_order"})
    ps = [step("tool"), step("work_order"), step("boom"), step("tool", name="z")]
    got = C.send(b, ps)
    r = [got[id(p)] for p in ps]
    assert r[0]["ok"] and r[1]["rejected"] and isinstance(r[2], BridgeError) and r[3]["name"] == "z", r
    assert g.calls == ["batch"] and len(g.ran) == 4


@test("an older bridge, a fake without defer, a single step: a call each")
def _():
    b, g = R.game(batch=False)
    ps = [step("tool"), step("tool")]
    assert C.send(b, ps) == {} == C.send(object(), ps) == C.send(R.game()[0], ps[:1]) and not g.ran


class Game(R.FakeGame):
    events = [{"kind": "death", "id": 1}]

    def run_json(self, script, cmd, *rest, timeout=None):
        r = super().run_json(script, cmd, *rest, timeout=timeout)
        if cmd == "version":
            r["state_events"] = True
        if cmd == "state" and "--events" in rest or cmd == "events":
            p = self.out / "events.json"
            p.write_text(json.dumps({"events": self.events}), encoding="utf-8")
            r.update({"events_file": str(p), "events_count": len(self.events)} if cmd == "state" else {"file": str(p)})
            self.events = []
        return r


def link():
    g = Game()
    b = Bridge(g)
    b.handshake()
    g.calls.clear()
    return b, g


@test("the events come with the report: no call of their own; two reports in a cycle lose none; a new Bridge has them too")
def _():
    b, g = link()
    b.join_events = True
    b.state()
    g.events = [{"kind": "arrival", "id": 2}]
    b.state()
    b2, _g = link()
    assert [e["id"] for e in b2.events()] == [1, 2] and _g.calls == []
    assert g.calls == ["state", "state"]
    b.state()
    assert b.events() == [] and b.events() == [] and g.calls[-1] == "events", "asked again: the game is"


@test("a tool that only reads a report takes no events away; another fort's are not told here")
def _():
    b, g = link()
    b.state()
    assert g.events and B.EVENTS_KEPT["list"] is None
    b.join_events = True
    g.state["fort"] = {"world": "A", "site_id": 1}
    b.state()
    g.state["fort"] = {"world": "B", "site_id": 1}
    b.state()
    assert b.events() == []


if R.LuaRuntime is not None:
    @test("lua: the same short survey may go in a batch, a longer one not; both ends know the same number")
    def _():
        src = (ROOT / "lua/ai-bridge-features.lua").read_text(encoding="utf-8")
        at = src.index("function short_survey(a)")
        L = R.LuaRuntime()
        f = L.execute(src[at:src.index("\nend\n", at) + 5] + "return short_survey")
        for a in ({"type": "survey_water", "seconds": 0.3}, {"type": "survey_water", "seconds": 0.5}, {"type": "survey_water"},
                  {"type": "survey_water", "seconds": 2}, {"type": "scan_entrances", "seconds": 0.1}):
            assert bool(f(L.table_from(a))) is (not B.never_batched(a)), a

    @test("lua: the shelter drawn: of rock only its tile type is read (four reads a tile before, of two million)")
    def _():
        import test_society as S
        lua = R.LuaRuntime(unpack_returned_tuples=True)
        env, got, df = lua.execute(S.SHELTER_FAKE, S.module_src("ai-society.lua"))
        n = lua.execute(r"""local df = ...
            N = {des = 0, tt = 0}
            df.tiletype.attrs[2], df.tiletype_shape[2] = {shape = 2}, 'WALL'
            for _, b in ipairs(df.global.world.map.map_blocks) do
              for x = 0, 15 do for y = 1, 15 do b.tiletype[x][y] = 2; b.designation[x][y].hidden = true end end
              for x = 0, 15 do
                local d, t = b.designation[x], b.tiletype[x]
                b.designation[x] = setmetatable({}, {__index = function(_, y) N.des = N.des + 1; return d[y] end})
                b.tiletype[x] = setmetatable({}, {__index = function(_, y) N.tt = N.tt + 1; return t[y] end})
              end
            end
            return N""", df)
        r = env.refresh_shelter()
        assert r.tiles == 28 * 16, dict(r)
        assert n["des"] == 28 * 16 and n["tt"] == 28 * 256, dict(n)

    @test("lua: one command looks each script up once; a failed look-up is asked again; after it the real one is back")
    def _():
        src = (ROOT / "lua/ai-bridge-features.lua").read_text(encoding="utf-8")
        L = R.LuaRuntime(unpack_returned_tuples=True)
        f = L.execute(src[src.index("SCRIPTS_KEPT = nil"):] + r"""
            ASKED, ON, HELD = {}, true, nil
            local mods = {['ai-util'] = {SPEED_ON = true}, a = {}}
            local function real(n) ASKED[n] = (ASKED[n] or 0) + 1; mods['ai-util'].SPEED_ON = ON; return mods[n] or error('no ' .. n) end
            dfhack = {reqscript = real, BASE_G = _G}
            reqscript = real
            return function(how)
              ASKED = {}
              local ok, r = with_kept_scripts(function(args)
                HELD = reqscript
                for i = 1, 50 do assert(reqscript('a') == mods.a and dfhack.reqscript('a') == mods.a); pcall(reqscript, 'gone') end
                if how == 'throw' then error('it broke') end
                return {n = SCRIPTS_KEPT and SCRIPTS_KEPT.asked, x = args[1]}
              end, {7})
              assert(reqscript == real and dfhack.reqscript == real and SCRIPTS_KEPT == nil)
              local a = ASKED.a
              HELD('a'); HELD('a')
              return ok, r, a, ASKED.gone, ASKED.a - a
            end""")
        ok, r, a, gone, after = f("ok")
        assert ok and r["n"] == 150 and r["x"] == 7 and (a, gone, after) == (1, 50, 2), (ok, a, gone, after)
        ok, r, a, _g, _a = f("throw")
        assert not ok and "it broke" in r and a == 1
        L.execute("ON = false")
        assert f("ok")[2] == 100, "the speed switch off: the disk each time, as before"

    @test("lua: the bridge's parts and features are looked at once in 30 s, not at each command; a changed file, another "
          "map, `version`, the speed switch off: whole")
    def _():
        L = R.LuaRuntime(unpack_returned_tuples=True)
        H = L.execute(R.HARNESS, R.HUB, str(R.LUA_DIR))
        run = L.execute(r"""local H, src, dir = ...
            H.speed, H.now, OPENS = true, 1000, 0
            local env = H.module()
            local plain = env.reqscript
            env.reqscript = function(n)
              local f = n:match('^ai%-feat%-(.+)$')
              if f then return {FEATURE = {name = f}, PART_VERSION = env.BRIDGE_VERSION} end
              if n == 'ai-util' then return setmetatable({SPEED_ON = H.speed}, {__index = function() return function() end end}) end
              return plain(n)
            end
            env.os = setmetatable({time = function() return H.now end}, {__index = os})
            env.io = setmetatable({open = function(...) OPENS = OPENS + 1; return io.open(...) end}, {__index = io})
            env.dfhack_flags, env.FEATURE_ERRORS = {}, nil
            H.env = env
            local chunk
            function H.fresh() chunk = assert(load(src, '@' .. dir .. '/ai-bridge.lua', 't', env)) end
            H.fresh()
            return function(cmd)
              OPENS, H.printed = 0, nil
              chunk(cmd, '{}')
              return OPENS, H.printed
            end""", H, R.HUB, str(R.LUA_DIR))
        H.action = L.table_from({"type": "nope"})
        first, a = run("act")
        assert first > 60 and a.rejected, (first, dict(a))
        n, c = run("act")
        assert n == 0 and c.rejected and "unknown action type" in c.error
        for name in ("version", "fresh", "map", "late", "off"):
            assert run("act")[0] == 0 or name == "off", name
            if name == "fresh":
                H.fresh()
            if name == "map":
                H.dfhack.onStateChange = H.dfhack.onStateChange or L.table()
                H.env.HUB = None
            if name == "late":
                H.now = H.now + 31
            if name == "off":
                H.speed = False
                H.now = H.now + 31
                run("act")
            assert run("version" if name == "version" else "act")[0] == first, name
        src = (ROOT / "lua/ai-bridge-features.lua").read_text(encoding="utf-8")
        assert "sc == SC_MAP_LOADED then HUB = nil" in src


@test("a run longer than one call: the first part too is not sent again when it gave no answer and carries no numbers")
def _():
    b, g = R.game()
    g.fail_batch = "timeout"
    ps = [step("tool", name=str(i)) for i in range(25)]
    got = C.send(b, ps)
    assert not g.ran and g.calls == ["batch"], g.calls
    assert all(isinstance(r, DFHackError) for r in got.values())


if __name__ == "__main__":
    finish()
