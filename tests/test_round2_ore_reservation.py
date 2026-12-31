"""The site reservation and exact reader before a live caller is eligible to use them."""

import ast
from pathlib import Path

from harness import finish, need_lua, test

ROOT = Path(__file__).resolve().parents[1]


def world():
    need_lua()
    from lupa.lua53 import LuaRuntime

    # Reuse the existing deep guard fake map without running that suite's finish().
    tree = ast.parse((ROOT / "tests" / "test_r41_dig_guard.py").read_text(encoding="utf-8"))
    deep = next(ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.Assign)
                and any(getattr(name, "id", "") == "DEEP" for name in node.targets))
    lua = LuaRuntime(unpack_returned_tuples=True)
    d = lua.execute(deep)
    src = (ROOT / "lua" / "ai-ore-monument.lua").read_text(encoding="utf-8")
    return lua.execute(r"""
local src, D = ...
local W = {D=D, key='ai-overseer/ore-monument', reads=0, writes=0, live=0,
           site=1, records={}, on=true, supplied=true, critical=false}
D.df.tiletype_shape = {[1]='WALL'}
D.df.tiletype.attrs[4].shape = 1
W.record = {inorganic=D.HEMATITE, tiles={}}
for x = 43, 46 do
    D.set(x, 25, 27, {vein=D.HEMATITE, mat='MINERAL'})
    table.insert(W.record.tiles, {x=x, y=25, z=27})
end
D.dfhack.persistent.getSiteData = function(key, default)
    assert(key == W.key)
    W.reads = W.reads + 1
    if W.unreadable then error('cannot read') end
    return W.records[W.site] or default
end
D.dfhack.persistent.saveSiteData = function(key, value)
    assert(key == W.key)
    W.writes = W.writes + 1
    if W.throw then error('cannot write') end
    if W.fail then return false end
    W.records[W.site] = value
    if not W.no_reply then return true end
end
function W.authorize(inorganic)
    assert(inorganic == D.HEMATITE)
    W.live = W.live + 1
    if W.unknown then error('unknown stock') end
    return W.on and W.supplied and not W.critical
end
function W.module()
    local env = setmetatable({df=D.df, dfhack=D.dfhack}, {__index=_G})
    assert(load(src, 'ai-ore-monument', 't', env))()
    return env
end
return W
""", src, d)


@test("one ordered site record, independently reloadable and detached from caller data")
def _():
    w = world()
    m = w.module()
    w.no_reply = True
    assert m.reserve(w.record, w.authorize) is True
    assert w.writes == 1
    w.record.tiles[1].x = 0
    m = w.module()
    saved = m.load()
    assert [p.x for p in saved.tiles.values()] == [43, 44, 45, 46]
    saved.tiles[1].x = 0
    saved = m.load()
    assert m.reserve(saved, w.authorize) is True
    saved.tiles[1], saved.tiles[2] = saved.tiles[2], saved.tiles[1]
    assert m.reserve(saved, w.authorize)[0] is False and w.writes == 1
    w.site = 2
    assert m.load() is None and m.lookup(w.authorize)(43, 25, 27) is None
    assert w.writes == 1


@test("preloaded lookup checks stock and walls only at exact 3D coordinates, without save writes")
def _():
    w = world()
    m = w.module()
    assert m.reserve(w.record, w.authorize) is True
    n = w.reads
    lookup = m.lookup(w.authorize)
    w.live, w.D.calls = 0, 0
    assert lookup(43, 25, 28) is None and lookup(47, 25, 27) is None
    assert (w.live, w.D.calls) == (0, 0)
    assert lookup(43, 25, 27) == m.REFUSAL and (w.live, w.D.calls) == (1, 4)
    for field, inactive in (("on", False), ("supplied", False), ("critical", True), ("unknown", True)):
        w[field] = inactive
        assert lookup(43, 25, 27) is None
        w[field] = not inactive
    w.D.tile(46, 25, 27).vein = w.D.ADAM
    assert lookup(43, 25, 27) is None
    w.D.tile(46, 25, 27).vein = w.D.HEMATITE
    assert lookup(43, 25, 27) == m.REFUSAL
    assert w.reads == n + 1 and w.writes == 1
    assert m.lookup()(43, 25, 27) is None


@test("incomplete, changed, unreadable and failed records cannot replace the site reservation")
def _():
    w = world()
    m = w.module()
    assert m.reserve(w.record)[0] is False
    w.record.tiles[4].z = 28
    assert m.reserve(w.record, w.authorize)[0] is False
    w.record.tiles[4].z = 27
    p = w.record.tiles[4]
    w.record.tiles[4] = w.record.tiles[3]
    assert m.reserve(w.record, w.authorize)[0] is False
    w.record.tiles[4] = p
    w.unreadable = True
    assert m.reserve(w.record, w.authorize)[0] is False and w.writes == 0
    w.unreadable, w.fail = False, True
    assert m.reserve(w.record, w.authorize)[0] is False and w.writes == 1 and m.load() is None
    w.fail, w.throw = False, True
    assert m.reserve(w.record, w.authorize)[0] is False and w.writes == 2 and m.load() is None
    w.records[1] = w.record.tiles
    assert m.reserve(w.record, w.authorize)[0] is False and w.writes == 2


if __name__ == "__main__":
    finish()
