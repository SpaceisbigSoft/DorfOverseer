"""(0.116 saves) A change the game holds already, whose record could not be written, is in the next save by anybody.

    python tests/test_116_saves_keep.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
from lua_modules_util import module_src  # noqa: E402

# the save: no write goes through while FAIL; its text changes with every write, as DFHack's JSON does
SAVE = r"""
  local env = setmetatable({}, {__index = _G})
  STORE, FAIL, TEXT, BADJSON = {}, false, 0, false
  local U0 = {}
  local function copy(v) if type(v) ~= 'table' then return v end local o = {} for k, x in pairs(v) do o[k] = copy(x) end return o end
  SC_MAP_UNLOADED = 3
  env.dfhack = {onStateChange = {}, persistent = {
    getSiteData = function(k, d) if STORE[k] == nil then return d end return copy(STORE[k]) end,
    getSiteDataString = function(k) return STORE[k] and 'rev ' .. TEXT or nil end,
    saveSiteData = function(k, v) if FAIL then error('unable to save data in key') end STORE[k] = copy(v) TEXT = TEXT + 1 end}}
  env.df = setmetatable({}, {__index = function() return {} end})
  env.reqscript = function() return {} end
  env.require = function(n) if n == 'json' then return {encode = function() if BADJSON then error('no JSON') end return '' end} end return require(n) end
  assert(load(UTIL, 'ai-util', 't', env))()
  U = env
"""

# ai-util, and the builder's projects and well watchers over it, all three as shipped
BUILDER = r"""
  local b = setmetatable({}, {__index = _G})
  b.dfhack, b.PROJECTS_KEY, b.KEEP_CLOSED_PROJECTS, b.NOW = U.dfhack, 'ai-overseer/projects', 20, 0
  b.util_module = function() return U end
  b.site_get = function(k) return U.site_get(k, {}) end
  b.site_put = function(...) return U.site_put(...) end
  b.abs_now = function() return b.NOW end
  assert(load(PROJECTS, 'projects', 't', b))()
  assert(load(WATCH, 'watch', 't', b))()
  B = b
"""


def world(speed=False):
    need_lua()
    from lupa.lua53 import LuaRuntime
    rt = LuaRuntime(unpack_returned_tuples=True)
    g = rt.globals()

    def lua(n):
        return (ROOT / "lua" / n).read_text(encoding="utf-8")
    g.UTIL, src = module_src("ai-util.lua"), lua("ai-builder-projects.lua")
    g.PROJECTS = src[:src.index("-- (0.105.33, L4) The boxes a project keeps others out of")]
    src = lua("ai-builder-wells-watch.lua")
    g.WATCH = src[src.index("WATCH_RELOAD = 1200"):src.index("local function shaft_watch_tick()")]
    rt.execute(SAVE)
    rt.execute(BUILDER)
    rt.execute(f"U.SPEED_ON = {'true' if speed else 'false'}  B.save_projects({{next_id = 2, list = {{{{id = 1, kind = 'well', phase = 'dig'}}}}}})")
    return rt


@test("a well watcher's failed save, then somebody else saves the projects: the well's change is written with theirs")
def _():
    for speed in (False, True):
        out = world(speed).execute(r"""
          local a, b = {}, {}
          B.watch_projects(b)
          local d = B.watch_projects(a)
          d.list[1].shut = true
          FAIL = true
          assert(B.watch_projects_save(a, d) == false and a.unsaved)
          FAIL = false
          local other = B.load_projects()                      -- another action, between two looks of the watchers
          other.next_id = 3
          assert(B.save_projects(other))
          local s = STORE['ai-overseer/projects']
          local seen = B.watch_projects(a)
          return s.list[1].shut, s.next_id, seen.list[1].shut, seen.next_id, a.unsaved, B.watch_projects(b).list[1].shut
        """)
        assert out == (True, 3, True, 3, None, True), (speed, out)


@test("either watcher writes what the other could not; the kept copy outlasts the day's reload")
def _():
    out = world().execute(r"""
      local a, b = {}, {}
      local d = B.watch_projects(a)
      d.list[1].shut = true
      FAIL = true
      B.watch_projects_save(a, d)
      B.NOW = 5000
      local e = B.watch_projects(b)
      local due, shut = b.unsaved, e.list[1].shut
      FAIL = false
      return due, shut, B.watch_projects_save(b, e), STORE['ai-overseer/projects'].list[1].shut, B.watch_projects(a) ~= nil, a.unsaved, U.site_held('ai-overseer/projects')
    """)
    assert out == (True, True, True, True, True, None, False), out


@test("a caller who takes back what he did leaves nothing behind; one kept before him stays")
def _():
    out = world().execute(r"""
      FAIL = true
      local d = B.load_projects()
      d.list[2] = {id = 2, phase = 'dig'}
      local ok = B.save_projects(d)
      local n = #B.load_projects().list
      d = B.load_projects() d.list[1].shut = true
      B.save_projects(d, true)
      d = B.load_projects() d.list[2] = {id = 3, phase = 'dig'}
      B.save_projects(d)
      local l = B.load_projects().list
      l[1].shut = 'a reader changed his copy'
      return ok, n, #B.load_projects().list, B.load_projects().list[1].shut
    """)
    assert out == (False, 1, 1, True), out


@test("what is no JSON is never kept; another fort loaded gets nothing of it")
def _():
    out = world().execute(r"""
      FAIL, BADJSON = true, true
      local r1 = U.site_put('k', {a = 1}, true)
      local held = U.site_held('k')
      BADJSON = false
      U.site_put('k', {a = 2}, true)
      local kept = U.site_get('k', {}).a
      U.dfhack.onStateChange['ai-util-site-held'](SC_MAP_UNLOADED)
      return r1, held, kept, U.site_get('k', {}).a, U.site_held('k')
    """)
    assert out == (False, False, 2, None, False), out


@test("no save of the projects after a work done in the game drops a failed write: undone, answered or kept")
def _():
    import re
    bare = []
    for f in sorted((ROOT / "lua").glob("*.lua")):
        for i, line in enumerate(f.read_text(encoding="utf-8").split("\n"), 1):
            if re.search(r"^\s*(?:if .*then )?(?:\w+\(?\)?\.)?save_projects\(\w+\)(?: end)?\s*(?:--.*)?$", line) \
                    or re.search(r"pcall\((?:\w+\.)?save_projects, \w+\)", line):
                bare.append(f"{f.name}:{i}: {line.strip()}")
    # the reused rooms' save is answered on its next line, before anything is done in the game; (0.120) the wide and the second
    # staircase take their marks off again and say so
    assert sorted(b.split(":")[0] for b in bare) == ["ai-builder-stairs-second.lua", "ai-builder-stairs-wide.lua", "ai-feat-reuse.lua"], bare


if __name__ == "__main__":
    finish()
