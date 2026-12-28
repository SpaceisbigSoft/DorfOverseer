"""(0.118w stores) What the third reading found true: an army's clothes let go for the haulers between two batches of their
removal, a soldier put back in place of clothes while he goes bare, a forbidden thing beside a flat dump removed for good.
Evidence for the second: fort B, 27 Dec (scn-20261227134249-7364): put back on 1 Slate 259, one bare again on 6 Slate.

    python tests/test_118w_stores_keep.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
import harness  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402

harness.finish = lambda *a: None                    # (some of these files end in a bare finish(): only their helpers here)
import test_110_stores_lua as TS  # noqa: E402
import test_disposal_brain as B  # noqa: E402
harness.finish = finish


@test("a batch of the field's clothes gone: nothing is let go until they are counted again; counted few, it is")
def _():
    s, m = B.state("destroy")
    m.census["items"]["field_clothes"] = 1400
    got = B.run(s, m)[0]
    assert "disposal_field" in got and "disposal_unforbid" not in got, got.keys()
    m.last_fired["disposal_field"] = B.abs_tick(s)
    got = B.run(s, m)[0]
    assert "disposal_field" not in got and "disposal_unforbid" not in got, "1,100 still lie there"
    m.census["items"]["field_clothes"] = 150
    assert "disposal_unforbid" in B.run(s, m)[0], "under the line: let go as before"


@test("lua: bare beside a piece given him, the uniform stays over his clothes; dressed, it goes back")
def _():
    need_lua()
    lua, w = TS.world()
    man = w.soldier(0, True)
    lua.execute("local m = ...; m.equipment.uniform.shoes[1].assigned[0] = 88", man)
    old = w.env.reqscript
    w.env.reqscript = lua.eval("function(old) return function(n) local m = old(n); if n == 'ai-military' then m.gear_mode = function() "
                               "return true end end return m end end")(old)
    inv = "{{mode=2,item={id=1,getType=function() return 1 end}},{mode=2,item={id=1,getType=function() return 3 end}}"
    w.units[10].inventory = lua.eval(inv + "}")
    act = lambda: TS.act(lua, w, "stores", "stores_dress")
    w.mods["stores"].FEATURE.sections.stores_watch()
    w.tick += 11 * 1200
    assert act().ok and man.equipment.flags.replace_clothing is False
    w.tick += 20 * 1200
    act()
    assert man.equipment.flags.replace_clothing is False, "still barefoot: not back"
    w.units[10].inventory = lua.eval(inv + ",{mode=2,item={id=88,getType=function() return 2 end}}}")
    w.tick += 1200
    assert act().ok and man.equipment.flags.replace_clothing is True


@test("lua: what lies forbidden beside a flat dump is not removed for good; beside a ramp's edge it is, in any order of the zones")
def _():
    need_lua()
    import test_item8_dump_near as T8
    from test_disposal_actions import mk, opts
    for ramps, gone in (((), False), (None, True)):
        lua, env, w = T8.fort() if ramps is None else T8.fort(ramps=ramps)
        a = mk(lua, w, kind="WEAPON", flags={"forbid": True}, pos=(9, 9, 149))
        r = env.empty_dump(opts(lua, near=True), False)
        assert bool(a.flags.removed) is gone and bool(r.ok) is gone, (ramps, dict(r))
    lua, env, w = T8.fort()                          # a flat zone first on the list: the ramp's one is still reached
    w.zones[2], w.zones[1] = w.zones[1], None
    w.zones[1] = w.dump(51, 60, 60, 150)
    w.zones[3] = None
    flat = mk(lua, w, kind="WEAPON", flags={"forbid": True}, pos=(59, 59, 150))
    a = mk(lua, w, kind="ARMOR", flags={"forbid": True}, pos=(9, 9, 149))
    r = env.empty_dump(opts(lua, near=True), False)
    assert r.removed == 1 and a.flags.removed and not flat.flags.removed, dict(r)


finish()
