"""(0.112 split) The Lua files that stood at the size limit, taken apart: room in each (6,000 bytes; the hub and the
catalog against 58,000), and each new hub loads the same from its file (as the game does) and from its text (as the
tests do), with every handed local there and no name of the hub's locals read as a global by a part.

    python tests/test_112_split.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402
from lua_modules_util import hub_src  # noqa: E402

LUA_DIR = ROOT / "lua"
ROOM = {n: 60_000 for n in ("ai-lake-cistern", "ai-lake-cistern-step", "ai-threats-actions", "ai-threats-cells", "ai-society",
        "ai-society-fill", "ai-builder-projects", "ai-builder-projects-start", "ai-builder-farms", "ai-builder-farms-crops",
        "ai-feat-scenario", "ai-scenario-people", "ai-bridge-actions", "ai-bridge-actions-lore", "ai-bridge-dry", "ai-bridge-state",
        "ai-berserk", "ai-berserk-party", "ai-well-safety", "ai-well-safety-rescue", "ai-well-safety-seal", "ai-cavern-way", "ai-cavern-way-build")}
ROOM |= {"ai-bridge": 58_000, "ai-bridge-catalog": 58_000}
HUBS = {"ai-lake-cistern": ("ai-lake-cistern-step", "LAKE_PART_LOCALS", ["step", "report", "find_place"]),
        "ai-berserk": ("ai-berserk-party", "BERSERK_PART_LOCALS", ["look", "report", "squads_for"]),
        "ai-well-safety": ("ai-well-safety-rescue", "WELL_SAFETY_LOCALS", ["rescue", "rescue_plan", "step", "door_seal_skip", "door_let_go"]),
        "ai-cavern-way": ("ai-cavern-way-build", "CAVERN_WAY_LOCALS", ["build_step", "status", "report"]),
        "ai-feat-scenario": ("ai-scenario-people", "SCENARIO_LOCALS", ["handle", "watch", "surface_spot"])}
MORE = {"ai-well-safety": ["ai-well-safety-seal"]}      # (0.119) a hub's further parts, the same demands


def text(n):
    return (LUA_DIR / f"{n}.lua").read_text(encoding="utf-8")


@test("room: each file taken apart, and each part, has 6,000 bytes free")
def _():
    for n, limit in ROOM.items():
        assert (LUA_DIR / f"{n}.lua").stat().st_size <= limit - 6_000, n


LOAD = r"""
local path, src, name = ...
-- a stand-in for whatever the file asks of the game as it loads
local any
any = setmetatable({}, {__index = function() return any end, __call = function() return any end,
                        __newindex = function() end, __len = function() return 0 end, __pairs = function() return next, {} end})
local function fresh()
    local e = setmetatable({dfhack = any, df = any, SC_MAP_UNLOADED = 1, dfhack_flags = {module = true}, qerror = error,
                            reqscript = function() return any end, require = function() return any end}, {__index = _G})
    e._ENV = e
    return e
end
local filed, texted = fresh(), fresh()
assert(loadfile(path, 't', filed))()
assert(load(src, name, 't', texted))()
local function keys(e) local o = {}; for k, v in pairs(e) do o[#o + 1] = k .. ':' .. type(v) end; table.sort(o); return table.concat(o, ' ') end
return keys(filed), keys(texted), filed
"""


@test("load: from the file and from the text the same names; the part's functions are the module's; the marks agree")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    version = re.search(r"^BRIDGE_VERSION = '([^']+)'", text("ai-bridge"), re.M).group(1)
    for hub, (part, tab, fns) in HUBS.items():
        L = LuaRuntime(unpack_returned_tuples=True)
        a, b, env = L.execute(LOAD, str(LUA_DIR / f"{hub}.lua"), hub_src(f"{hub}.lua"), hub)
        assert a == b, (hub, set(a.split()) ^ set(b.split()))
        for f in fns:
            assert f"{f}:function" in a.split(), (hub, f)
        given = re.search(rf"^{tab} = \{{(.*)\}}$", text(hub), re.M).group(1)
        for pair in given.split(", "):
            assert env[tab][pair.split(" = ")[0]] is not None, (hub, pair)
        if hub == "ai-feat-scenario":
            assert env.PART_VERSION == env.PART_VERSIONS[part] == version
        else:
            assert dict(env.PART_VERSIONS.items()) == {n: version for n in [hub, part, *MORE.get(hub, [])]}, hub


def _top_locals(src):
    out = set()
    for m in re.finditer(r"^local (?:function (\w+)|(\w+(?:\s*,\s*\w+)*))", src, re.M):
        out |= {m.group(1)} if m.group(1) else set(re.split(r"\s*,\s*", m.group(2)))
    return out


def _code(src):
    src = re.sub(r"'(?:[^'\\\n]|\\.)*'|\"(?:[^\"\\\n]|\\.)*\"", "''", src)
    return re.sub(r"--[^\n]*", "", src)


@test("locals: neither half reads a file-scope local only the other has")
def _():
    pairs = [(hub, part, tab) for hub, (part, tab, _f) in HUBS.items()]
    pairs += [(hub, part, HUBS[hub][1]) for hub, parts in MORE.items() for part in parts]
    for hub, part, tab in pairs:
        h, p = text(hub), text(part)
        for mine, other in ((h, p), (p, h)):
            code = "\n".join(l for l in _code(mine).split("\n") if tab not in l)
            for name in _top_locals(other) - _top_locals(mine) - {"part_path"}:
                hits = [l.strip() for l in code.split("\n") if re.search(rf"(?<![\w.:]){name}\b(?!\s*=[^=])", l)]
                assert not hits, (hub, name, hits[:2])


if __name__ == "__main__":
    finish()
