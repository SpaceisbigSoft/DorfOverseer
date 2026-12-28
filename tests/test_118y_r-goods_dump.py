"""(0.118y r-goods) What the outside readers found true on the joined change: the ordinary dump marking let go the clothes
armies left and called haulers out for them while they are held for their removal; metal arms lying beside a dump (a fight
there) were marked for it, or removed with what DF had dumped.

    python tests/test_118y_r-goods_dump.py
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
import test_disposal_actions as A  # noqa: E402
import test_disposal_brain as B  # noqa: E402
import test_item8_dump_near as T8  # noqa: E402
harness.finish = finish


@test("while the field's clothes are held, the dump asks for no enemy's gear: neither beside a batch nor between two")
def _():
    s, m = B.state("destroy")
    for lying in ({}, {"field_forbidden": 240}):
        m.last_fired.pop("disposal_field", None)
        m.census["items"].update(field_clothes=1400, **lying)
        for between in (False, True):
            if between:
                m.last_fired["disposal_field"] = B.abs_tick(s)
            got = B.run(s, m)[0]
            assert ("disposal_field" in got) is not between, got.keys()
            assert "other_dead" not in got["disposal_dump"].action["reasons"], (lying, between)
            assert "free" in got["disposal_dump"].action["reasons"], "our own rags still go"
    m.census["items"]["forbidden"]["worn"] = 5
    assert "disposal_dump" not in B.run(s, m)[0], "the clothes alone are no reason to ask"
    m.census["items"]["field_clothes"] = 150
    assert "other_dead" in B.run(s, m)[0]["disposal_dump"].action["reasons"], "under the line: as before"


@test("lua: metal arms and bolts beside a dump are neither marked for it nor removed, and the report says the same")
def _():
    need_lua()
    kinds = ("WEAPON", "ARMOR", "AMMO")
    for ramps in (True, False):
        lua, env, w = T8.fort() if ramps else T8.fort(ramps=())
        metal = [A.mk(lua, w, kind=k, metal=True, flags={"forbid": True}, pos=(9, 9, 149)) for k in kinds]
        rag = A.mk(lua, w, kind="ARMOR", flags={"forbid": True}, pos=(9, 9, 149))
        zn = env.report().dump_zones[1]
        assert (zn.near_dumped, zn.near_refuse) == (1, 1), (ramps, zn.near_dumped, zn.near_refuse)
        r = (env.empty_dump if ramps else env.mark_dump)(A.opts(lua, near=True), False)
        assert r.n == 1 and A.skipped(r)["metal"] == 3, (ramps, dict(r), A.skipped(r))
        assert (rag.flags.removed if ramps else rag.flags.dump), ramps
        assert all(i.flags.forbid and not i.flags.dump and not i.flags.removed for i in metal), ramps


finish()
