"""(0.105.152) The AI stopping (way_out_leave) and the danger about.

The outside audits of 7-9 Dec: `leave` on a fort with no map of its entrances
opened the saved gates before it looked for an enemy; a look at the dangers
that failed was taken for "none"; and the gates' restore from the save (which
may open them) ran before the look. Also the action's `expect`: the leave
only in the fort the keeper means.

    python tests/test_0105152_stop_gates.py
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish, skip  # noqa: E402
from lua_modules_util import module_src  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None

LUA = ROOT / "lua"


def lst(t):
    return [t[i] for i in range(1, len(t) + 1)] if t is not None else []


def _fake(file: str, name: str) -> str:
    tree = ast.parse((ROOT / "tests" / file).read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == name for t in node.targets):
            return node.value.value
    raise KeyError(name)


def need_lua():
    if LuaRuntime is None:
        skip("needs the lupa package (pip install lupa)")


THROW = "function() error('units not readable') end"


def world(saved=None, scanned=True, dangers="{}", dist=100):
    """The real ai-gates and the real ai-way-out on test_k48_gates' fake game.
    Hatch 7 (the AI's lid, at 10,8,0) locked. saved: the save's lockdown."""
    need_lua()
    L = LuaRuntime(unpack_returned_tuples=True)
    M = L.execute(r"""
      local src = ...
      local env = setmetatable({}, {__index = _G})
      assert(load(src, 'ai-gates', 't', env))()
      return env""", module_src("ai-gates.lua"))
    L.execute(_fake("test_k48_gates.py", "FAKE"), M)
    M.DIST = dist
    L.globals().M = M
    L.execute(f"""
      B[7].name = 'AI gate 1 (surface)'
      B[7].x1, B[7].y1, B[7].x2, B[7].y2, B[7].z = 10, 8, 10, 8, 0
      B[7].door_flags.forbidden = true
      B[8].x1, B[8].y1, B[8].z = 11, 8, 0
      SITE['ai-overseer/gates'] = {saved or 'nil'}
      DANGERS = {dangers}
      M.GATES.armed, M.GATES.scanned = false, {'true' if scanned else 'false'}
      M.lever_links = function() return {{}} end
      M.open_lever_hatches = function() end
      STOOD = nil
      df.global.plotinfo = {{site_id = 1}}
      reqscript = function(n)
        if n == 'ai-gates' then return M end
        if n == 'ai-society' then return {{stand_down = function(o) STOOD = o; return {{}} end}} end
        error('reqscript ' .. tostring(n))
      end""")
    if not scanned:
        L.execute("M.GATES.entrances = nil")
    W = L.execute("""
      local src = ...
      local env = setmetatable({}, {__index = _G})
      assert(load(src, 'ai-way-out', 't', env))()
      return env""", module_src("ai-way-out.lua"))
    return L, M, W


def locked(L):
    return L.eval("B[7].door_flags.forbidden")


ARMED = "{armed = true, gates = {{id = 7, kind = 'hatch'}}}"
UNARMED = "{armed = false, gates = {{id = 7, kind = 'hatch'}}}"
INVADER = "{{id = 1, pos = {x = 500, y = 500, z = 0}, invader = true}}"
GREAT = "{{id = 1, pos = {x = 500, y = 500, z = 0}, great = true}}"
NEAR = "{{id = 1, pos = {x = 40, y = 8, z = 0}}}"
FAR = "{{id = 1, pos = {x = 100, y = 8, z = 0}}}"


# --- no map of the entrances ------------------------------------------------------------

@test("leave, unmapped: an invader, a great danger, or a danger within WIDE of a saved gate: nothing opened, "
      "`enemy` said; the save's lockdown still there")
def _():
    for d in (INVADER, GREAT, NEAR):
        for saved in (ARMED, UNARMED):
            L, M, W = world(saved, scanned=False, dangers=d)
            r = W.leave(False)
            assert locked(L) is True, (d, saved)
            assert r.ok is False and r.enemy is True and r.rejected and r.unmapped is True, dict(r)
            assert L.eval("SITE['ai-overseer/gates'].gates[1].id") == 7
            assert "nearest" in r.error


@test("leave, unmapped: the dangers unread (the look throws, a danger with no place, a gate that can't be "
      "looked up): unsafe, nothing opened, unknown_danger")
def _():
    for how in (f"M.visible_dangers = {THROW}", "M.visible_dangers = function() return nil end",
                "DANGERS = {{id = 1}}", f"df.building.find = {THROW}"):
        L, M, W = world(ARMED, scanned=False, dangers=FAR)
        L.execute(how)
        r = W.leave(False)
        assert locked(L) is True, how
        assert r.ok is False and r.unknown_danger is True and not r.enemy, (how, dict(r))


@test("leave, unmapped, clear (none, or one beyond WIDE of the gates): the saved gates opened by their ids")
def _():
    for d in ("{}", FAR):
        L, M, W = world(ARMED, scanned=False, dangers=d)
        r = W.leave(True)
        assert r.ok and r.dry_run and locked(L) is True
        r = W.leave(False)
        assert r.ok and r.unmapped and r.opened == 1 and locked(L) is False, dict(r)


@test("a map load with no map of the entrances: the dangers unread are not taken as none (the same judge)")
def _():
    L, M, W = world(ARMED, scanned=False)
    L.execute(f"M.scan = function() error('no map') end; M.visible_dangers = {THROW}")
    r = M.on_map_loaded()
    assert r.kept is True and r.unknown_danger is True and locked(L) is True
    L, M, W = world(ARMED, scanned=False)
    L.execute("M.scan = function() error('no map') end")
    r = M.on_map_loaded()
    assert not r.kept and r.opened == 1 and locked(L) is False


# --- mapped -----------------------------------------------------------------------------

@test("leave, mapped: the dangers unread, or how far one is: nothing opened, unknown_danger")
def _():
    for how in (f"M.visible_dangers = {THROW}", f"M.distance_to = {THROW}"):
        L, M, W = world(dangers=FAR)
        L.execute(how + "; M.GATES.closed = {true}; M.GATES.armed = true; M.GATES.mine = {[7] = true}")
        r = W.leave(False)
        assert locked(L) is True and M.GATES.armed is True and M.GATES.closed[1] is True, how
        assert r.ok is False and r.unknown_danger is True, (how, dict(r))


@test("leave, mapped, a danger: a saved state that is not armed is not brought back (that opens its gates)")
def _():
    for d, how in ((INVADER, ""), (GREAT, ""), ("{}", f"M.visible_dangers = {THROW}")):
        L, M, W = world(UNARMED, dangers=d)
        L.execute(how)
        r = W.leave(False)
        assert r.ok is False and locked(L) is True, (d, how, dict(r))
        assert L.eval("SITE['ai-overseer/gates'].gates[1].id") == 7


@test("leave, mapped, a danger: a saved lockdown in force is armed again and goes on watching, and the restore "
      "opens nothing (an entrance far from the danger, one being opened when saved)")
def _():
    opening = "{armed = true, gates = {{id = 7, kind = 'hatch', opening = true}}}"
    for saved in (ARMED, opening):
        for d, dist, how in ((INVADER, 100, ""), ("{}", 100, f"M.visible_dangers = {THROW}")):
            L, M, W = world(saved, dangers=d, dist=dist)
            L.execute(how)
            r = W.leave(False)
            assert r.ok is False and locked(L) is True, (saved, d, how)
            assert M.GATES.armed is True and M.GATES.closed[1] is True, (saved, d, how)
    # two entrances: a beast near the first; the second's gate, far from it, isn't lifted by the restore
    L, M, W = world("{armed = true, gates = {{id = 7, kind = 'hatch'}, {id = 17, kind = 'hatch'}}}",
                    dangers="{{id = 1, pos = {x = 40, y = 8, z = 0}}}")
    L.execute("""
      B[17] = {id = 17, name = 'AI gate 2 (surface)', jobs = {}, door_flags = {closed = true, forbidden = true},
               x1 = 300, y1 = 8, x2 = 300, y2 = 8, z = 0}
      M.distance_to = function(e, p) return math.abs(p.x - e.x) end
      M.GATES.entrances[2] = {id = 2, kind = 'surface', x = 300, y = 8, z = 0, inside_list = {}, outs = {},
                              equipment = {{id = 17, kind = 'hatch'}}}""")
    r = W.leave(False)
    assert r.enemy and locked(L) is True and L.eval("B[17].door_flags.forbidden") is True
    assert M.GATES.armed is True and M.GATES.closed[1] and M.GATES.closed[2]


@test("leave, mapped, clear: the saved gates brought back and opened, the watcher stood down; the player's "
      "door left")
def _():
    for saved in (ARMED, UNARMED):
        L, M, W = world(saved, dangers=FAR)
        L.execute("""
          B[9] = {id = 9, name = '', jobs = {}, door_flags = {closed = false, forbidden = true}, x1 = 9, y1 = 8,
                  x2 = 9, y2 = 8, z = 0}
          table.insert(M.GATES.entrances[1].equipment, {id = 9, kind = 'door'})""")
        r = W.leave(False)
        assert r.ok is True and locked(L) is False and not M.GATES.armed, dict(r)
        assert L.eval("B[9].door_flags.forbidden") is True


@test("a dry run changes nothing with a danger about, and says so")
def _():
    for scanned in (True, False):
        L, M, W = world(ARMED, scanned=scanned, dangers=INVADER)
        r = W.leave(True)
        assert r.enemy and locked(L) is True and M.GATES.armed is False


# --- the alarm and the burrows ------------------------------------------------------------

@test("the dangers unread: the stand-down is told to keep the alarm up; a known enemy or a clear fort: as before")
def _():
    for how, keep in ((f"M.visible_dangers = {THROW}", True), (f"DANGERS = {INVADER}", None), ("", None)):
        L, M, W = world()
        L.execute(how)
        W.leave(False)
        assert L.eval("STOOD.stopping") is True and L.eval("STOOD.keep_alarm") is keep, how


@test("ai-society stand_down keep_alarm: the AI's alarm kept, its burrows let out; without it, lowered")
def _():
    need_lua()
    for keep, want in ((True, "kept"), (None, "lowered")):
        L = LuaRuntime(unpack_returned_tuples=True)
        env = L.execute("""
          local src = ...
          package.preload['utils'] = function() return {} end
          df = {global = {plotinfo = {alerts = {civ_alert_idx = 1}}, world = {}, cur_year = 1, cur_year_tick = 1}}
          dfhack = {gui = {showAnnouncement = function() end}}
          SITE = {['ai-overseer/ai-alarm'] = {mine = true}}
          dfhack.persistent = {getSiteData = function(k, d) return SITE[k] or d end,
                               saveSiteData = function(k, v) SITE[k] = v end}
          local real = reqscript
          reqscript = function(n)
            if n == 'ai-gates' then return {visible_dangers = function() return {} end} end
            if n == 'gui/civ-alert' then
              return {clear_alarm = function() df.global.plotinfo.alerts.civ_alert_idx = 0 end} end
            return real and real(n) or error(n)
          end
          local env = setmetatable({}, {__index = _G})
          assert(load(src, 'ai-society', 't', env))()
          env.release_ai_burrows = function() return {['AI test'] = 2} end
          return env""", module_src("ai-society.lua"))
        L.globals().KEEP = keep
        out = env.stand_down(L.eval("{stopping = true, keep_alarm = KEEP}"))
        assert out.alarm == want and out.burrows["AI test"] == 2, (keep, dict(out))


# --- expect: the fort the keeper means ------------------------------------------------------

def bridge():
    need_lua()
    L = LuaRuntime(unpack_returned_tuples=True)
    H = L.execute(_fake("test_hygiene_bridge.py", "HARNESS"), (LUA / "ai-bridge.lua").read_text(encoding="utf-8"),
                  str(LUA))
    L.globals().H = H
    BM = H.module()
    L.execute("""
      CALLS = 0
      H.scripts['ai-way-out'] = {leave = function() CALLS = CALLS + 1; return {ok = true} end}
      H.scripts['ai-society'] = {stand_down = function() CALLS = CALLS + 100 end}
      H.df.global.world.world_data = {name = 'The Realm'}
      H.df.world_site = {find = function() return nil end}
      H.dfhack.df2utf = function(s) return s end
      H.dfhack.translation = {translateName = function(n) return n end}
      H.dfhack.getDFPath = function() return 'D:\\\\DF-B' end""")
    return L, BM


def leave(L, BM, expect, dry=False):
    L.execute("CALLS = 0")
    a = {"type": "way_out_leave"}
    if expect is not None:
        a["expect"] = L.table_from(expect) if isinstance(expect, dict) else expect
    if dry:
        a["dry_run"] = True
    r = BM.run_action(L.table_from(a))
    return r, L.eval("CALLS")


GOOD = {"world": "The Realm", "site_id": 7, "df_path": "D:\\DF-B"}


@test("way_out_leave expect: the same world, site and game folder (any case, slashes, a trailing slash; the "
      "site as text; no folder given): the leave runs; no expect: as before; halted: it passes the halt too")
def _():
    L, BM = bridge()
    for e in (None, GOOD, {**GOOD, "df_path": "d:/df-b/"}, {**GOOD, "site_id": "7"},
              {k: v for k, v in GOOD.items() if k != "df_path"}):
        r, n = leave(L, BM, e)
        assert r.ok and n == 1, (e, dict(r))
    L.execute("H.halted = true")
    r, n = leave(L, BM, GOOD)
    assert r.ok and n == 1, dict(r)


@test("way_out_leave expect: another world, site or game folder, or a value missing: wrong_fort, and neither "
      "the leave nor the stand-down runs (a dry run too)")
def _():
    L, BM = bridge()
    bad = [{**GOOD, "world": "Another"}, {**GOOD, "site_id": 8}, {**GOOD, "df_path": "D:\\DF-C"},
           {**GOOD, "df_path": ""}, {"site_id": 7}, {"world": "The Realm"}, {}, "yes"]
    for e in bad:
        for dry in (False, True):
            r, n = leave(L, BM, e, dry)
            assert not r.ok and r.rejected and r.wrong_fort is True and r.error and n == 0, (e, n, dict(r))


@test("way_out_leave expect: the loaded fort's world, site or folder unreadable: wrong_fort, nothing run")
def _():
    for how in ("H.df.global.world.world_data = nil", "H.df.global.plotinfo.site_id = nil",
                "H.dfhack.getDFPath = function() error('no path') end"):
        L, BM = bridge()
        L.execute(how)
        r, n = leave(L, BM, GOOD)
        assert not r.ok and r.wrong_fort is True and n == 0, (how, n, dict(r))


@test("the parts stay under 60 KB")
def _():
    for f in ("ai-bridge-catalog", "ai-bridge-sections", "ai-gates-save", "ai-gates-stuck", "ai-gates-watch-look",
              "ai-way-out", "ai-society-posts"):
        assert len((LUA / f"{f}.lua").read_bytes().replace(b"\r", b"")) < 60_000, f


finish()
