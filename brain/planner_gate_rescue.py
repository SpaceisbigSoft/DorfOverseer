"""(0.105.151 item11) Citizens shut outside by a gate the walk map holds
shut, in an attack (planner_gates_stuck._gate_stuck_rule): when every enemy
that reaches them is outside too, steps 2 and 3 run in the siege (rescue);
and the highest step tried at a split (top_step), so the steps never go back
to 1 while it lasts. Kept out of planner_gates_stuck (its names and code are
pinned by tests/test_r7_d5)."""

from __future__ import annotations

from digest import _d, _l


def top_step(rec: dict) -> int:
    """(item11) The highest step tried at this split: its last step, or the
    `top` kept over a scan that missed the split (C 5 Dec 18:06-18:07: a
    scan in the lever's close_timer read it joined, the record was forgotten
    and the steps went 1, 2, 1, 2)."""
    st = rec.get("step") if isinstance(rec.get("step"), int) else 0
    top = rec.get("top") if isinstance(rec.get("top"), int) else 0
    return max(st, top)


def outside_rescue(s: dict, pc: dict, rows: list, cfg: dict) -> tuple:
    """(item11) (True, why) when the piece's stuck rows are citizens shut
    outside and every enemy that can reach the dwarves stands outside too
    (its walk group, the report's `walk_group`, not the fort's side of the
    piece), none of them within `gate_stuck_rescue_gate_tiles` of the gate:
    letting them in is what the alarm wants, so steps 2 and 3 run in a
    siege (C 5 Dec: a Cyclops outside, the squads sealed in by hatch 36,
    the 4 shut out killed while steps 2-3 waited for it to be over). An
    enemy inside, at the gate, or one whose side can't be read: (False, why)."""
    if not rows:
        return False, ""
    inside = pc.get("inside_group")
    if inside is None:
        inside = _d(s.get("way_out")).get("inside_group")
    oth = _d(s.get("others_on_map"))
    reach_n = int(oth.get("threats_that_can_reach_dwarves") or 0)
    reaching = [t for t in _l(oth.get("threats")) if isinstance(t, dict) and t.get("can_reach_dwarves") is True]
    if not reach_n or not reaching:
        return False, "no enemy can reach them (the watcher's hold stands)"
    if len(reaching) < reach_n:
        return False, "the enemies' rows aren't all in the report"
    for t in reaching:
        g = t.get("walk_group")
        if g is None or inside is None:
            return False, f"{t.get('name') or 'an enemy'}'s side of the gate can't be read"
        if g == inside:
            return False, f"{t.get('name') or 'an enemy'} is inside the fort"
    gate_tiles = cfg.get("gate_stuck_rescue_gate_tiles", 12)
    ds = [d for d in [pc.get("danger")] + [r.get("gate_danger") for r in rows] if isinstance(d, (int, float))]
    if ds and min(ds) <= gate_tiles:
        return False, f"an enemy is {min(ds)} tiles from the gate"
    return True, f"{len(reaching)} enemy(ies) outside with them, none near the gate"
