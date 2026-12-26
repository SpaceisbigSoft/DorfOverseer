"""planner_draft_guard (0.106.2): soldiers in a fort too small for the civilian cap.

`civilians_min` (12) left a fort of 11 with no soldier ever: B on the bench, 23
Dec, 11 adults and five goblins at the gate: floor 3, cap 11 - 12 = 0, no squad.
The same evening the gates shut four seconds after the alarm and the reach read 0
again: a cap lifted only while an enemy can reach the dwarves makes a squad of one
(its leader) and never fills it. And six of eleven were cursed, three changed
inside, no soldier in the fort.

- A danger to the dwarves (reachable_threats: no wild animal but a pack, no lone
  thief; a were loose; a cursed dwarf of the fort's own not sealed in a cell; a
  wild pack): `guard_min_soldiers` at least, a third of the adults at most
  (floor_max_share), and the civilian cap gives way to the defence floor.
- Held off (invaders or a great danger the shut gates keep out) and for
  `gear_guard_hold_days` after, or while the AI's alarm for it is up: those few
  still stand past the cap (danger, noted each cycle in memory.ext["gear"]).
- No danger: a standing guard of `gear_guard_soldiers` from `gear_guard_min_adults`
  adults on, once there are weapons for it or a forge that can make them; not at
  Militarism `gear_guard_min_militarism` or lower, not begun in a crisis. Once
  there it stays down to `gear_guard_keep_adults`. In a fort under
  `train_min_citizens` it works off duty, and trains while many hands are idle.
`gear_guard_on` False: as before."""

from __future__ import annotations

from digest import _d, _l
from planner_core import (GEAR_METALS, GEAR_WEAPONS, TICKS_PER_DAY, _traits, abs_tick, held_off_threats, player_rules,
                          queued, reachable_threats)
from planner_gear_state import gear_mem, off_orders, on

__all__ = ["CONFIG", "danger_now", "note_danger", "held_danger", "danger_soldiers", "raise_floor", "cap_lift",
           "small_guard", "may_train", "keeps_training", "citizen_berserk"]

CONFIG = {
    "gear_guard_on": True,             # (0.106.2) small forts: soldiers past the civilian cap in danger, a guard of two in peace
    "gear_guard_hold_days": 28,        # the danger's few stand this long after it was last seen
    "gear_guard_train_days": 7,        # ...and aren't sent off duty in a small fort for this long
    "gear_guard_min_adults": 10,       # a standing guard from this many adults on...
    "gear_guard_soldiers": 2,          # ...of this many
    "gear_guard_keep_adults": 8,       # ...kept down to this many once it stands
    "gear_guard_min_militarism": -80,  # ...none at this Militarism or lower (0.115; -50: the Monastery, at -60, stood with no guard until 15 adults)
}


def _n(v) -> int | None:
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def _adults(s: dict, citizens: int | None = None) -> int:
    a = _n(_d(s.get("dwarves")).get("adults"))
    c = _n(citizens) or _n(_d(s.get("dwarves")).get("total")) or 0
    return c if a is None else min(a, c) if c else a


def _cursed(s: dict) -> list:
    """The fort's own werebeasts and cursed dwarves not sealed in a cell."""
    w = _d(_d(s.get("threats")).get("were"))
    return [x for x in _l(w.get("list")) if isinstance(x, dict) and x.get("sealed") is not True]


def danger_now(s: dict, cfg: dict) -> tuple[str, str]:
    """(kind, words): "reach" (it can come at the dwarves), "cursed" (one of the
    fort's own will change), "held" (an enemy the gates keep out), or ("", "")."""
    try:
        reach = reachable_threats(s, _traits(s), cfg)
    except Exception:  # noqa: BLE001  (no threats read: the other tests, and the danger remembered)
        reach = []
    if reach:
        return "reach", f"{len(reach)} enemy(s) that can reach the dwarves"
    from planner_military_weres import were_beasts
    if were_beasts(s):
        return "reach", "a werebeast loose"
    cursed = _cursed(s)
    if cursed:
        return "cursed", f"{len(cursed)} of the fort's own cursed (they change at the full moon)"
    held = [t for t in held_off_threats(s) if t.get("invader") or t.get("great_danger")]
    if held:
        return "held", f"{len(held)} enemy(s) held off at the gates"
    return "", ""


def note_danger(s: dict, memory, cfg: dict) -> None:
    """(the gear feature's note_cycle) When a danger that could come at the
    dwarves was last here; one held off, or the alarm still up for it, keeps it."""
    if memory is None or not on(cfg, "gear_guard_on"):
        return
    kind, why = danger_now(s, cfg)
    m, now = gear_mem(memory), abs_tick(s)
    rec = _d(m.get("danger"))
    if kind in ("reach", "cursed"):
        m["danger"] = {"tick": now, "why": why[:80]}
    elif rec and (kind == "held" or (s.get("civ_alert") is True and getattr(memory, "ai_alert_raised", False))):
        m["danger"] = dict(rec, tick=now)
    elif rec and not 0 <= now - int(rec.get("tick") or 0) < cfg.get("gear_guard_hold_days", 28) * TICKS_PER_DAY:
        m.pop("danger", None)


def held_danger(s: dict, memory, cfg: dict, days=None) -> str:
    """The words of the danger last seen, while its hold runs ("" if none)."""
    rec = _d(gear_mem(memory).get("danger")) if memory is not None else {}
    t = _n(rec.get("tick"))
    days = cfg.get("gear_guard_hold_days", 28) if days is None else days
    if t is None or not 0 <= abs_tick(s) - t < days * TICKS_PER_DAY:
        return ""
    return str(rec.get("why") or "a danger")


def _few(cfg: dict, adults: int) -> int:
    return min(int(cfg.get("guard_min_soldiers", 3)), int(adults * float(cfg.get("floor_max_share", 0.33))))


def danger_soldiers(s: dict, memory, cfg: dict, citizens: int | None = None) -> tuple[int, str]:
    """(the few soldiers a danger here now, or lately, asks; why)."""
    if not on(cfg, "gear_guard_on"):
        return 0, ""
    kind, why = danger_now(s, cfg)
    if kind not in ("reach", "cursed"):
        was = held_danger(s, memory, cfg)
        if not was:
            return 0, ""
        why = f"{was}, remembered"
    return _few(cfg, _adults(s, citizens)), why


def raise_floor(s: dict, memory, cfg: dict, citizens: int | None, f: dict) -> dict:
    """The defence floor with the danger's few in it. Not where a peaceful fort
    hides from the beast (planner_defence_floor.hidden_from)."""
    if f.get("hidden"):
        return f
    n, why = danger_soldiers(s, memory, cfg, citizens)
    if n <= int(f.get("soldiers") or 0):
        return f
    return dict(f, soldiers=n, guard=why, threat=max(float(f.get("threat") or 0), 0.1))


def cap_lift(s: dict, memory, cfg: dict, floor: int) -> int:
    """How many soldiers may stand past the civilian cap for the danger: the whole
    floor while it can come at the dwarves, the few while it is held off, will
    change, or is just gone; none for a wild animal alone."""
    if not on(cfg, "gear_guard_on"):
        return floor if _d(s.get("others_on_map")).get("threats_that_can_reach_dwarves") else 0
    kind, _ = danger_now(s, cfg)
    if kind == "reach":
        return floor
    if kind or held_danger(s, memory, cfg):
        return min(floor, int(cfg.get("guard_min_soldiers", 3)))
    return 0


def _armable(s: dict, memory, cfg: dict, n: int) -> bool:
    """Weapons of the AI's kind for `n` soldiers: given, spare or on order, or a
    forge that can make them now."""
    from planner_gear_arms import _melee_given, _spare_weapons
    from planner_war_hold import _cannot_make
    g, rules_ = _d(_d(s.get("military")).get("gear")), player_rules(s)
    if not g or "error" in g or not rules_.get("make_gear", True):
        return False
    squads = [q for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict)]
    have = _melee_given(s, g) + _spare_weapons(g, rules_, squads if on(cfg, "gear_any_weapon_on") else None)
    if have >= n:
        return True
    if not g.get("forges") or _cannot_make(s, memory, cfg, None):
        return False
    if have + queued(s, {GEAR_WEAPONS[rules_["gear_weapon"]]}) >= n:
        return True
    cost = int(_d(cfg.get("gear_bars")).get("weapons") or 1)
    return any(int(_n(_d(g.get("bars")).get(m)) or 0) >= (n - have) * cost for m in GEAR_METALS)


def small_guard(s: dict, memory, cfg: dict, adults: int) -> int:
    """The standing guard of a small fort in peace (0: none)."""
    n = int(cfg.get("gear_guard_soldiers", 2))
    if not on(cfg, "gear_guard_on") or n <= 0:
        return 0
    mil = _d(_d(s.get("settings")).get("traits")).get("militarism")
    mil = mil if isinstance(mil, (int, float)) and not isinstance(mil, bool) else 0
    if mil <= cfg.get("gear_guard_min_militarism", -50):
        return 0
    have = int(_n(_d(s.get("military")).get("soldiers")) or 0)
    stands = min(have, n) if adults >= cfg.get("gear_guard_keep_adults", 8) else 0
    if stands >= n or adults < cfg.get("gear_guard_min_adults", 10):
        return stands
    if _d(getattr(memory, "crisis", None)).get("why") or not _armable(s, memory, cfg, n):
        return stands
    return n


def keeps_training(s: dict, memory, cfg: dict, many_idle: bool) -> bool:
    """A small fort's squad isn't sent off duty: the danger was here days ago (the
    reach comes and goes as the gates move), or many hands are idle anyway."""
    return on(cfg, "gear_guard_on") and (many_idle or bool(
        held_danger(s, memory, cfg, cfg.get("gear_guard_train_days", 7))))


def may_train(s: dict, memory, cfg: dict, q: dict, many_idle: bool, militarism) -> bool:
    """A small fort's squad off duty goes on training while many hands are idle:
    one the AI made, or sent off itself a month ago or more."""
    if not on(cfg, "gear_guard_on") or not many_idle or militarism <= cfg.get("gear_guard_min_militarism", -50):
        return False
    sid = q.get("id")
    from planner_gear_state import is_ready, ready_rests
    if is_ready(q.get("routine")) and sid in ready_rests(memory):
        return True         # (0.107.3) on Ready by the AI's own order (train_rules counts its month): it read as
        # "sent off duty by the player" and a small fort's squad never trained again however many sat idle
    if sid in (getattr(memory, "squads_trained", None) or []):
        if sid not in (getattr(memory, "squads_rested", None) or []) and sid not in off_orders(memory):
            return False                                # the player sent it off duty
        at = _n(_d(gear_mem(memory).get("off_at")).get(str(sid)))
        return at is None or abs_tick(s) - at >= cfg.get("train_rest_month_ticks", 28 * TICKS_PER_DAY)
    return sid in (getattr(memory, "squads_made", None) or [])


def citizen_berserk(s: dict, cfg: dict) -> bool:
    """Is one of the fort's own berserk (no drafting then)? A were from outside,
    or a citizen changed, is no brawl among the squads: the guard is drafted."""
    from planner_military_weres import loose_berserk
    return any(not b.get("changed") for b in loose_berserk(s))
