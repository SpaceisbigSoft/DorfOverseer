"""Offer and pause the apron using only a valid report and quiet policy."""
from pathlib import Path
from types import SimpleNamespace
import sys

from harness import finish, test

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "brain"))


@test("the apron starts or resumes only with strict reports and quiet entrance policy")
def _():
    from planner import Memory, PLANNER_CONFIG
    from planner_core import abs_tick
    from planner_dry_front import offer, off, record

    row = {"enabled": True, "has_plan": False, "eligible": True, "done": False, "pending": False}
    s = {"civ_alert": False, "others_on_map": {"threats": []}, "settings": {"preset": "War-hold"},
         "date": {"year": 250, "tick": 1000}, "dry_front": row}
    ctx = SimpleNamespace(cfg=dict(PLANNER_CONFIG), rules={}, traits={"fortification": 80}, memory=Memory(), now=abs_tick(s))
    ctx.cfg["dry_front_on"] = True

    def choices(call=offer):
        picked = []
        call(s, ctx, picked, [])
        return [p.action for p in picked]

    assert choices() == [{"type": "dry_front"}]
    record({"type": "dry_front"}, {"ok": False}, ctx.memory, ctx.now)
    assert choices() == []
    ctx.now += 3 * 1200
    assert choices() == [{"type": "dry_front"}]
    row.update(has_plan=True, enabled=False)
    assert choices() == [{"type": "dry_front", "enabled": True}]
    ctx.rules["fortify_entrances"] = False
    assert choices() == []
    ctx.rules.clear()
    ctx.memory.last_threat_tick = abs_tick(s)
    assert choices() == []
    ctx.memory.last_threat_tick = None
    s["_errors"] = {"dry_front": "unread"}
    assert choices() == []
    del s["_errors"]
    before = dict(ctx.memory.ext)
    row["enabled"] = 1
    assert choices() == [] and ctx.memory.ext == before
    row["enabled"] = True
    ctx.cfg["dry_front_on"] = False
    assert choices() == [] and choices(off) == [{"type": "dry_front", "enabled": False}]
    row["enabled"] = False
    assert choices(off) == []


if __name__ == "__main__":
    finish()
