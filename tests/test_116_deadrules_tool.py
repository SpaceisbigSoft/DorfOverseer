"""(0.116) No rule waits for what the bridge never sends (tools/dead_rules.py), and every switch the brain sends to the
game is read back as it was sent (0.114's `caverns_lost_on` was dropped by the bridge: never on, asked for ever).

    python tests/test_116_deadrules_tool.py
"""

from __future__ import annotations

import gzip
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for d in ("tests", "brain", "tools"):
    sys.path.insert(0, str(ROOT / d))
from harness import finish, need_lua, test  # noqa: E402

import dead_rules as D  # noqa: E402

# action -> the report's section its rule reads the switch from
MODES = {"army_mode": "army", "arrivals_set": "arrivals", "bodies_mode": "bodies", "caverns_switches": "caverns", "defence_switch": "defence",
         "donow_mode": "do_now", "farms_mode": "farms", "finished_mode": "finished", "gates_switch": "entrances", "gear_far_mode": "gear_far",
         "gear_mode": "military", "marks_mode": "marks", "renewal_switch": "renewal", "reuse_mode": "reuse", "works_mode": "works_finish"}


@test("no field, text, action, setting or function in brain/ that nothing answers; no stale line on ALLOWED")
def _():
    found = D.hits()
    bad = {k: v[:3] for k, v in found.items() if k not in D.ALLOWED}
    assert not bad, f"look at each, mend it or give ALLOWED the reason it is right: {bad}"
    assert not set(D.ALLOWED) - set(found), f"no longer a hit: {set(D.ALLOWED) - set(found)}"


@test("the tool finds one of each kind, and lets the right ones be")
def _():
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        for d in ("brain/features", "lua", "tools", "tests/fixtures"):
            (root / d).mkdir(parents=True)
        (root / "tests/fixtures/df-names.json").write_text('{"v": ["MakeMerry"]}')
        (root / "lua/ai-bridge-sections.lua").write_text("SECTIONS = {\n    trade = function() return reqscript('ai-trade').report() end,\n}\n")
        (root / "lua/ai-bridge-catalog.lua").write_text("ACTIONS = {\n    sell = function(a) return reqscript('ai-trade').sell(a.id) end,\n}\n")
        (root / "lua/ai-trade.lua").write_text("function report() return {goods = 1, state = 'open'} end\n-- wagons = 3\n")
        (root / "lua/ai-other.lua").write_text("x.carts = 2\n")
        (root / "lua/ai-feat-lost.lua").write_text("FEATURE = {name = 'x'}\n")
        (root / "brain/planner_x.py").write_text('''
CONFIG = {"trade_on": True, "trade_a_on": True, "gone_dead_on": True}


def rule(s, cfg, out):
    t = s.get("trade") or {}
    if cfg["trade_on"] and t.get("goods") and t.get("state") == "open" and cfg[f"trade_{'a'}_on"]:
        out.append({"type": "sell", "id": 1, "loud": True})
    if t.get("wagons") or part(t) or t.get("state") == "ajar" or t.get("state") == "MakeMerry" or s.get("nowhere"):
        out.append({"type": "buy"})


def part(row):
    return row.get("carts")


def forgotten(s, cfg, out):
    rule(s, cfg, out)
''')
        got = set(D.hits(root))
    assert got == {("field", "trade.wagons"), ("field", "trade.carts"), ("value", "trade.state=ajar"), ("section", "nowhere"), ("action", "buy"),
                   ("param", "sell.loud"), ("setting", "gone_dead_on"), ("function", "forgotten"), ("feature", "ai-feat-lost")}, got


@test("a chronic tantrum over merriment gets its chair in the tavern (DF calls the need MakeMerry)")
def _():
    from planner_tantrums import chronic_need_actions
    zone = {"id": 7, "chairs": 4}
    import planner_locations as L
    was, L.zone_has_chairs = L.zone_has_chairs, lambda e, z: True
    try:
        s = {"locations": {"list": [{"type": "INN_TAVERN", "zones": [zone["id"]]}]}, "needs": {}, "buildings": {}}
        got = chronic_need_actions(s, {}, {"id": 1, "unmet": ["MakeMerry"]})
    finally:
        L.zone_has_chairs = was
    assert [a["type"] for _, a, *_ in got] == ["pair_chairs"], got


@test("every switch sent to the game is read back as sent: all on, all off, the parts alone off, as shipped: never asked twice")
def _():
    need_lua()
    import embark_world
    import planner
    from planner_core import PLANNER_CONFIG, Memory
    E = embark_world.Embark("flat")
    base = json.loads(gzip.decompress((ROOT / "tests/fixtures/f106/states/b-y252-winter.json.gz").read_bytes()))
    bools = [k for k, v in PLANNER_CONFIG.items() if isinstance(v, bool) and not k.startswith(("strategist", "ruler"))]
    whole = {k for k in bools if k.count("_") == 1 and k.endswith("_on")}

    def report(turn):
        B, s = E.mod("ai-bridge"), json.loads(json.dumps(base))
        for sec in set(MODES.values()):
            r = E.call(B.SECTIONS[sec], {"dwarves": {"total": 7}, "units": [], "tier": "daily"})
            s[sec] = r[0] if isinstance(r, tuple) else r
            assert isinstance(s[sec], dict) and "error" not in s[sec], (sec, s[sec])
        s["date"]["tick"] += turn * 4800
        return s

    seen = set()
    for label, val in (("all on", lambda k: True), ("all off", lambda k: False), ("parts off", lambda k: k in whole),
                       ("as shipped", lambda k: PLANNER_CONFIG[k]), ("parts off again", lambda k: k in whole)):
        cfg, m, asked = {**PLANNER_CONFIG, **{k: val(k) for k in bools}}, Memory(), []
        for turn in range(4):
            s = report(turn)
            planner.note_cycle(s, m, cfg)
            now = [p.action for p in planner.plan(s, m, cfg)[0] if p.action.get("type") in MODES]
            asked.append(sorted(a["type"] for a in now))
            for a in now:
                r = E.act(a["type"], **{k: v for k, v in a.items() if k != "type"})
                r = r[0] if isinstance(r, tuple) else r
                assert r.get("ok") is True, (label, a, r)
        # (these two in two parts: the second once the first is read back; a work's days are counted from the first look)
        assert not asked[2] and not asked[3] and set(asked[1]) <= {"finished_mode", "works_mode"}, (label, asked)
        seen |= {x for turn in asked for x in turn}
    assert seen == set(MODES), f"never asked here: {set(MODES) - seen}"


if __name__ == "__main__":
    finish()
