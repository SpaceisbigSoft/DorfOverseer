"""(13c lua-modules) Support for the Lua tests: lua/ai-util.lua for a module
loaded into a test's fake game.

The modules take ai-util with reqscript('ai-util') as they load. A test
that loads a module's source into a fake env reads it with `module_src(name)`
(or wraps text it already read with `with_util`): one line is put before the
module's first line (so its line numbers stay) that makes the env's
reqscript answer 'ai-util' (and a split module's other half) with the real
module, loaded over the env (so it sees the fake df and dfhack), and pass
every other name to the env's own reqscript (if any) as before.

Not a test file itself (run_all runs test_*.py only).
"""

from __future__ import annotations

from pathlib import Path

LUA_DIR = Path(__file__).resolve().parent.parent / "lua"


def _lua_string(s: str) -> str:
    out = []
    for ch in s:
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        else:
            out.append(ch)
    return '"' + "".join(out) + '"'


# (13c) a module split in two: the half the first loads on call, by name
COMPANIONS = {"ai-military.lua": ["ai-military-gear"], "ai-society.lua": ["ai-society-burrows"],
              "ai-nobles.lua": ["ai-nobles-swap"],   # (r11 n1) the swaps, looked up on call
              "ai-industry.lua": ["ai-industry-explore"],
              "ai-feat-arrivals.lua": ["ai-leash"]}   # (r34a) the exploratory tunnels, looked up on call

# (13e) a module split into a hub and parts (lua/ai-gates.lua): the hub loads
# its parts (PARTS) from the files beside it; loaded from text in a test, it
# takes their texts from PART_SOURCES, which the prelude sets
SPLIT = ("ai-gates.lua", "ai-society.lua", "ai-military.lua", "ai-threats.lua", "ai-waterworks.lua", "ai-thirst.lua", "ai-military-gear.lua", "ai-trade.lua", "ai-homes.lua", "ai-mission-send.lua", "ai-missions.lua")
SPLIT += ("ai-society-burrows.lua",)   # (r9 t1) a companion split too: its parts fed with its hub's
SPLIT += ("gui/ai-overseer.lua",)   # (r9 t5) the in-game window: a hub in lua/gui/
SPLIT += ("ai-blueprints.lua", "ai-layouts.lua")   # (r9 t8)
SPLIT += ("ai-util.lua",)   # (r9 t9) the shared helpers: UTIL_SRC carries its parts
SPLIT += ("ai-killers.lua",)   # (0.105.113) ai-killers-cell: the cell row's pile, keep_apart, cell, report
SPLIT += ("ai-fights.lua",)   # (0.105.119) ai-fights-scan: beatings, cursed chokes, scan_units, the holds
SPLIT += ("ai-lake-cistern.lua", "ai-berserk.lua", "ai-well-safety.lua", "ai-cavern-way.lua")   # (0.112)
SPLIT += ("ai-siege.lua",)   # (0.105.123) ai-siege-invite: the Rules' "Invite a siege (test)"


def split_parts(name: str) -> list[str]:
    """The parts' module names ('ai-gates-scan', ...) of a split hub, from its PARTS line."""
    import re
    hub = (LUA_DIR / name).read_text(encoding="utf-8")
    listed = re.search(r"^PARTS = (\{[^}]*\})", hub, re.M)
    stem = name[:-4]
    return [f"{stem}-{p}" for p in re.findall(r"'([\w-]+)'", listed.group(1))] if listed else []


# a feature's part, not named ai-feat-... (it is no feature)
FEAT_PARTS = {"ai-feat-scenario.lua": ["ai-scenario-people"], "ai-feat-weres.lua": ["ai-weres-vaults"],
              "ai-feat-gates.lua": ["ai-gatewatch-split"]}


def hub_src(name: str) -> str:
    """(0.112) lua/<name> read; a hub's parts' texts handed to it in a PART_SOURCES before its first line (its
    line numbers stay), so that a test may load the text as it did when the module was one file."""
    parts = split_parts(name) + FEAT_PARTS.get(name, [])
    src = (LUA_DIR / name).read_text(encoding="utf-8")
    return src if not parts else "local PART_SOURCES = {" + ", ".join(
        f"[{_lua_string(p)}] = {_lua_string((LUA_DIR / (p + '.lua')).read_text(encoding='utf-8'))}" for p in parts) + "}; " + src


# (0.113) the files with one part of another name (a feature's part is not named ai-feat-...)
WHOLE = ("ai-overseer-settings", "ai-feat-weres", "ai-camera", "ai-labor", "ai-feat-gates", "ai-cavern-junctions")


# (0.113) a part of a bigger module, itself cut in two: the second half's text after the first's
FOLLOWED = {"ai-bridge-actions-civic": "ai-bridge-actions-stores", "ai-builder-sites": "ai-builder-sites-stairwell",
            "ai-builder-floors": "ai-builder-floors-keep", "ai-waterworks-steps": "ai-waterworks-report"}


def whole_src(name: str) -> str:
    """(0.113) lua/<name> as when it was one file: each part's text stands where the hub loads it, in a function of
    its own. It both loads from text (no PART_SOURCES needed) and can be searched or cut. A file not in WHOLE:
    its text alone (and its second half's, FOLLOWED)."""
    import re
    src = (LUA_DIR / name).read_text(encoding="utf-8")
    if name[:-4] in FOLLOWED:
        return src + "\n" + (LUA_DIR / (FOLLOWED[name[:-4]] + ".lua")).read_text(encoding="utf-8")
    if name[:-4] not in WHOLE:
        return src

    def text(part: str) -> str:
        return ";(function()\n" + (LUA_DIR / (part + ".lua")).read_text(encoding="utf-8") + "end)()\n"
    src = re.sub(r"^for _, part in ipairs\(PARTS\) do\n.*?^end\n", lambda m: "".join(text(p) for p in split_parts(name)),
                 src, flags=re.M | re.S)
    return re.sub(r"^do\n    local name = '([\w-]+)'\n    local src = type\(PART_SOURCES\).*?^end\n", lambda m: text(m.group(1)),
                  src, flags=re.M | re.S)


def util_src() -> str:
    """(r9) lua/ai-util.lua, a hub and parts now (ai-util-dig, ...), as one text
    that loads whole from text: `local PART_SOURCES = {...}` (the parts' texts)
    put before its first line (its line numbers stay), so wherever a test loads
    it (the prelude, its own env) the hub takes its parts from these texts."""
    hub = (LUA_DIR / "ai-util.lua").read_text(encoding="utf-8")
    return "local PART_SOURCES = {" + ", ".join(
        f"[{_lua_string(p)}] = {_lua_string((LUA_DIR / (p + '.lua')).read_text(encoding='utf-8'))}"
        for p in split_parts("ai-util.lua")) + "}; " + hub


UTIL_SRC = util_src()


# (r6) the bridge parts split into themed files: the first file's name ->
# the later ones (loaded right after it, in this order, by ai-bridge.lua's
# BRIDGE_PARTS), read from the hub's list
def bridge_later_parts(stem: str) -> list[str]:
    import re
    hub = (LUA_DIR / "ai-bridge.lua").read_text(encoding="utf-8")
    listed = re.findall(r"'([\w-]+)'", re.search(r"^BRIDGE_PARTS = \{(.*?)\}", hub, re.M).group(1))
    return [n for n in listed if n.startswith(stem + "-") and n != stem]


BRIDGE_SPLIT = ("ai-bridge-report", "ai-bridge-actions", "ai-bridge-orders")   # (0.105.119) -orders-jobs


def bridge_part_src(name: str) -> str:
    """(r6) A bridge part's text as when it was one file: lua/<name>.lua and the
    files split off it (ai-bridge-report -> -supplies, -fort, -world;
    ai-bridge-actions -> -fort, -works, -civic) after it, in load order. Run in
    one env it does what the parts do loaded one after another."""
    stem = name[:-4] if name.endswith(".lua") else name
    if stem in FOLLOWED:
        return whole_src(stem + ".lua")
    out = (LUA_DIR / (stem + ".lua")).read_text(encoding="utf-8")
    for p in bridge_later_parts(stem) if stem in BRIDGE_SPLIT else []:
        out += "\n" + (LUA_DIR / (p + ".lua")).read_text(encoding="utf-8")
    return out


def split_src(name: str) -> str:
    """lua/<name> and, for a split hub, its parts' texts after it (for tests
    that read the source itself, not run it)."""
    if name == "ai-bridge.lua":
        return bridge_hub_src()   # (r8) the hub with its own two parts where they run
    if name[:-4] in BRIDGE_SPLIT:
        return bridge_part_src(name)
    out = (LUA_DIR / name).read_text(encoding="utf-8")
    for p in split_parts(name) if name in SPLIT else []:
        out += "\n" + (LUA_DIR / (p + ".lua")).read_text(encoding="utf-8")
    return out


def prelude(name: str = "") -> str:
    """The one line put before a module's first line. `name` (the module's
    file name) makes reqscript of the module itself answer with its env, and
    of its companions (COMPANIONS) with theirs, loaded over it."""
    srcs = {"ai-util": UTIL_SRC}
    for c in COMPANIONS.get(name, []):
        srcs[c] = (LUA_DIR / (c + ".lua")).read_text(encoding="utf-8")
    table = ", ".join(f"[{_lua_string(k)}] = {_lua_string(v)}" for k, v in srcs.items())
    me = _lua_string(name[:-4]) if name.endswith(".lua") else "nil"
    parts = ""
    hubs = [h for h in [name] + [c + ".lua" for c in COMPANIONS.get(name, [])] if h in SPLIT]   # (r9) a split companion's parts too
    if hubs:
        parts = "PART_SOURCES = {" + ", ".join(
            f"[{_lua_string(p)}] = {_lua_string((LUA_DIR / (p + '.lua')).read_text(encoding='utf-8'))}"
            for h in hubs for p in split_parts(h)) + "}; "
    return (
        parts +
        "do local real_req, loaded, srcs, me = reqscript, {}, {" + table + "}, " + me + "; "
        "reqscript = function(n, ...) "
        "if n == me then return _ENV end "
        "if srcs[n] then "
        "if not loaded[n] then local e = setmetatable({}, {__index = _ENV}); loaded[n] = e; "
        "assert(load(srcs[n], n, 't', e))() end "
        "return loaded[n] end "
        "if real_req then return real_req(n, ...) end "
        "error('reqscript ' .. tostring(n)) end end "
    )


PRELUDE = prelude()


def with_util(src: str, name: str = "") -> str:
    """A module's source with the one-line prelude in front of its first line."""
    return prelude(name) + src


def bridge_hub_src() -> str:
    """(r8) lua/ai-bridge.lua's text as when it was one file: each
    run_hub_part('<name>') line replaced by that file's text (ai-bridge-catalog:
    ACTIONS, DRY_OK...; ai-bridge-sections: SECTIONS, the section cache), where
    it runs. For a test that reads the hub's source; one that loads the hub
    into a Lua env loads ai-bridge.lua itself (it reads its parts from lua/)."""
    import re
    hub = (LUA_DIR / "ai-bridge.lua").read_text(encoding="utf-8")
    return re.sub(r"^run_hub_part\('([\w-]+)'\).*\n",
                  lambda m: (LUA_DIR / (m.group(1) + ".lua")).read_text(encoding="utf-8"), hub, flags=re.M)


def module_src(name: str) -> str:
    """lua/<name> read, with the prelude."""
    src = bridge_part_src(name) if name[:-4] in BRIDGE_SPLIT else whole_src(name) if name[:-4] in WHOLE \
        else (LUA_DIR / name).read_text(encoding="utf-8")
    return with_util(src, name)


def builder_part_src(name: str) -> str:
    """(r8) A builder part's text as when it was one file: lua/<name>.lua and the
    files split off it (ai-builder-projects -> ai-builder-projects-progress, ...)
    after it, in ai-builder.lua's PARTS order."""
    import re
    stem = name[:-4] if name.endswith(".lua") else name
    hub = (LUA_DIR / "ai-builder.lua").read_text(encoding="utf-8")
    listed = ["ai-builder-" + p for p in re.findall(r"'([\w-]+)'", re.search(r"^PARTS = \{(.*?)\}", hub, re.M | re.S).group(1))]
    return "\n".join((LUA_DIR / (n + ".lua")).read_text(encoding="utf-8")
                     for n in listed if n == stem or n.startswith(stem + "-"))


# The real ai-feat-donow on a fort of the test's: a table G {t, halted, workers, jobs = {job, ...},
# saved}, with jobs {id, flags, worker}. Jobs without an id (older fakes) are marked straight.
DONOW = r"""
local src, G = ...
G = G or {}
G.t, G.jobs = G.t or 1000, G.jobs or {}
local function copy(x) if type(x) ~= 'table' then return x end local o = {} for k, v in pairs(x) do o[k] = copy(v) end return o end
local U = {abs_tick = function() return G.t end, citizens = function() return {} end,
           site_get = function(_, d) return copy(G.saved or d) end,
           site_put = function(_, v) if G.unsaved then return false end G.saved = copy(v) return true end}
local e = setmetatable({reqscript = function(n) return n == 'ai-util' and U or error('no ' .. n) end}, {__index = _G})
e._G = e
assert(load(src, 'ai-feat-donow', 't', e))()
e.GAME.halted = function() return G.halted == true end
e.GAME.worker = function(j) return j.worker end
e.GAME.workers = function() return G.workers or 8 end
e.GAME.moody = function() return G.moody ~= false end
e.GAME.jobs = function() local by = {} for _, j in ipairs(G.jobs) do by[tostring(j.id)] = j end return by end
return e"""


def donow(lua, game=None):
    return lua.execute(DONOW, (LUA_DIR / "ai-feat-donow.lua").read_text(encoding="utf-8"), game)
