"""(0.109.3) One journal line a squad fight: its estimate beside its outcome. python3 tests/test_1093_fight_record.py"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))

from harness import test, finish  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_combat_log import combat_journal  # noqa: E402
import features  # noqa: E402

GOB = {"facts": 1, "facts_v": 2, "strength": 1250, "attacks": {"main": 3, "edge": 3}}   # what a goblin row may carry
POWER = {203: 133.4, 206: 122.4, 214: 76.4, 215: 71.7}                                  # the bench's four squads
DAY = 1200


def fort(tick, n, out=(), dead=(), power=POWER, **kw):
    ids = list(range(1, n + 1))
    return {"date": {"year": 257, "tick": tick}, "others_on_map": {"threats": [
        dict(GOB, id=i, name=f"G{i}, Goblin Spearman", size=6000, invader=True) for i in ids if i not in dead]},
        "military": {"squads": [{"id": k, "members": 9, "ai_orders": int(k in out), "orders": int(k in out),
                                 "kill_ids": ids if k in out else None, "power": {"power": p, "melee_power": p,
                                 "ranged_power": 0, "skill": 25}} for k, p in power.items()]}, **kw}


def cycle(m, s, orders=(), events=(), cfg=PLANNER_CONFIG, ok=True):
    """The overseer's order: deaths, the features' note_cycle and journal, then what was sent."""
    now = 257 * 403200 + s["date"]["tick"]
    features.note_cycle(s, m, cfg, now)
    combat_journal(s, m, list(events))
    lines = [e for e in features.journal(s, m, cfg) if e["kind"] == "fight_record"]
    for sq, kill in orders:
        features.record({"type": "squad_orders", "squad_id": sq, "kill": kill}, {"ok": ok}, m, now, cfg)
    return lines


def death(i, killer=17658, **kw):
    return dict({"kind": "death", "unit_id": i, "killer_id": killer, "hostile": True, "killer_kind": "citizen"}, **kw)


@test("the bench's siege: 41 enemies, then 50, a squad joining later: one line, the odds, what died")
def _():
    m = Memory()
    k41, k50 = list(range(1, 42)), list(range(1, 51))
    assert cycle(m, fort(1000, 41), [(q, k41) for q in (203, 206, 214)]) == []
    assert cycle(m, fort(1300, 50, out=(203, 206, 214)), [(q, k50) for q in (203, 206, 214)]) == []
    assert cycle(m, fort(2300, 50, out=(203, 206, 214)), [(215, k50)]) == []
    assert len(json.dumps(m.ext["fightrec"])) < 4096
    gone = range(1, 48)
    assert cycle(m, fort(4000, 50, out=(203, 206, 214, 215), dead=gone), events=[death(i) for i in gone]) == []
    assert cycle(m, fort(4600, 50, dead=range(1, 51))) == []        # called back; three fled: not a day yet
    [e] = cycle(m, fort(4000 + DAY, 50, dead=range(1, 51)))
    assert (e["n"], e["killed"], e["by_fort"], e["lost"], e["left"]) == (50, 47, 47, 0, 0), e
    assert e["squads"] == [203, 206, 214, 215] and e["enemies"] == {"Goblin Spearman": 50}, e
    a, b = e["est"], e["est_most"]
    assert (a["n"], a["squads"], a["army"]) == (41, 3, 332.2) and (b["n"], b["squads"], b["army"]) == (50, 4, 403.9), e
    assert abs(a["base"] - 41 * 3.162) < 0.2 and 1.5 < a["need"] / a["base"] < 2.5, a    # the facts' share shows
    from planner_holdfast import _ratio
    s = fort(1000, 41)
    want = _ratio(s["others_on_map"]["threats"], s["military"]["squads"][:3], m)
    assert abs(a["ratio"] - want) < 0.01, (a, want)                  # the rules' own odds
    assert cycle(m, fort(9000, 0)) == [] and not m.ext["fightrec"]["open"]


@test("a fight lost: the fort's people its enemies killed, the enemies left; an order given again is the same fight")
def _():
    m = Memory()
    cycle(m, fort(1000, 3), [(203, [1, 2, 3])])
    cycle(m, fort(1500, 3), [(203, [2])])
    cycle(m, fort(1600, 3, out=(203,)), events=[death(900, killer=2, hostile=False, killer_kind=None), death(3)])
    [e] = cycle(m, fort(1600 + DAY, 3, dead=(3,)))
    assert (e["n"], e["killed"], e["left"], e["lost"], e["squads"]) == (3, 1, 2, 1, [203]), e


@test("ended at once when all are dead; not by an unread report; nothing for a refused order, a citizen, or switched off")
def _():
    m = Memory()
    cycle(m, fort(1000, 1), [(203, [1])])
    assert cycle(m, fort(1000 + 2 * DAY, 1, _errors={"military": "x"})) == []
    assert cycle(m, fort(1000 + 2 * DAY, 1, dead=(1,)), events=[death(1)])[0]["killed"] == 1
    for kw, kill in (({"ok": False}, [1]), ({}, [777]), ({"cfg": dict(PLANNER_CONFIG, fightrec_on=False)}, [1])):
        m = Memory()
        cycle(m, fort(1000, 1), [(203, kill)], **kw)
        assert not (m.ext.get("fightrec") or {}).get("open"), (kw, kill)


@test("an older save loaded: the fight not fought there is dropped")
def _():
    m = Memory()
    cycle(m, fort(5000, 1), [(203, [1])])
    assert cycle(m, fort(1000, 1)) == [] and not m.ext["fightrec"]["open"]


if __name__ == "__main__":
    finish()
