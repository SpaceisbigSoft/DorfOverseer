"""(item1, C 29 Nov 22:52-23:01) The cavern beast's hunt commits once posted.

C's journal: the plan "the squads close in (the squads 586 against its 152:
about even or better)" re-issued squad_station for squad 182 every cycle,
flipping between two cavern doors (x113 y173 z125 and x130 y126 z164: the
nearest door to a beast that walked about), and its verdict flipped between
"can win" and "too weak" as squads left to eat (their strength 506..651).

  * kept_door: the door (or the crossbows' post) a hunt chose for a beast is
    kept (memory.beast_hunt["door"] / ["post"]) while the beast lives and the
    door is still a way to it; chosen again only when the door is lost, or
    the beast is clearly at another way (within beast_door_switch_tiles of
    another door, the kept one beast_door_switch_ratio times as far);
  * held_verdict: the can-win verdict on the planner's one Switch
    (planner_switch): on at the bar, off only at beast_win_off_share of it,
    and a minimum hold in real time; "committed" (the game's side) is a hunt
    posting or open for this beast. Squads off eating move the sum within the
    band, and the verdict stays;
  * station_due: an identical squad_station sent for the hunt is not sent
    again while it is in force (the squad on no other post) within
    beast_station_resend_s real seconds.
"""

from __future__ import annotations

from digest import _d, _l
from util import is_num as _num, paced_age
from real_hold import hold_s, switch_hold_s

COMMIT_CONFIG = {
    "beast_win_off_share": 0.7,        # the can-win verdict goes off only below this share of the bar
    "beast_door_switch_tiles": 25,     # the beast this close to another door: clearly at that way
    "beast_door_switch_ratio": 3.0,    # ...and the kept door this many times as far
    "beast_station_resend_s": 300,     # an identical station order not sent again within (real seconds)
    "beast_win_hold_s": 600,           # the verdict's hold after the hunt committed (real seconds; C's flips took ~9 min)
}

STATION_SEEN_S = 20      # real seconds until a station sent shows in the report

COMMITTED = ("posting", "open")
SWITCH_NAME = "beast_win"


def _conf(cfg, k):
    v = cfg.get(k) if isinstance(cfg, dict) else None
    return v if _num(v) else COMMIT_CONFIG[k]


def _xyz(o):
    o = _d(o)
    if all(_num(o.get(k)) for k in ("x", "y", "z")):
        return {k: int(o[k]) for k in ("x", "y", "z")}
    return None


def _far(a, b) -> float:
    a, b = _xyz(a), _xyz(b)
    if not a or not b:
        return 1e9
    return abs(a["x"] - b["x"]) + abs(a["y"] - b["y"]) + 3 * abs(a["z"] - b["z"])


def hunt_of(memory, beast_id) -> dict:
    """This beast's hunt record ({} for another beast's or none)."""
    h = getattr(memory, "beast_hunt", None) if memory is not None else None
    return h if isinstance(h, dict) and beast_id is not None and h.get("id") == beast_id else {}


def committed(memory, beast_id) -> bool:
    """The hunt has posted (or is posting) its squads for this beast, or opened the seal."""
    return hunt_of(memory, beast_id).get("stage") in COMMITTED


def kept_door(memory, beast_id, at, rows: list, cfg=None, key: str = "door"):
    """(row, words): the door (key "door") or post (key "post") the hunt holds,
    from `rows` (the candidates, nearest the beast first). The stored choice
    while it is still among them, unless the beast is clearly at another way;
    words say why the choice changed ("" when kept or first chosen)."""
    rows = [r for r in rows or [] if _xyz(r)]
    if not rows:
        return None, ""
    kept = _xyz(hunt_of(memory, beast_id).get(key))
    if kept is None:
        return rows[0], ""
    mine = next((r for r in rows if _xyz(r) == kept), None)
    if mine is None:
        return rows[0], f"the {key} it held (x{kept['x']} y{kept['y']} z{kept['z']}) is no longer a way to it"
    near = rows[0]
    if _xyz(near) == kept or not _xyz(at):
        return mine, ""
    dn, dk = _far(at, near), _far(at, mine)
    if dn <= _conf(cfg, "beast_door_switch_tiles") and dk >= _conf(cfg, "beast_door_switch_ratio") * max(1.0, dn):
        n = _xyz(near)
        return near, f"it is at another way (x{n['x']} y{n['y']} z{n['z']}, {dn:.0f} tiles off; the held one {dk:.0f})"
    return mine, ""


def _pair(v) -> tuple:
    return (v[0], v[1]) if isinstance(v, (list, tuple)) and len(v) >= 2 else (None, None)


def _goal_odds(plan: dict):
    """(army, need, bar) of the fight the plan builds toward, or None."""
    goal = plan.get("goal")
    if goal == "melee" and not plan.get("no_melee"):
        army, need = _pair(plan.get("melee"))
        bar = plan.get("mbar", plan.get("bar"))
    elif goal == "ranged":
        if any("bolts" in str(m) or "crossbow squad" in str(m) for m in _l(plan.get("missing"))):
            return None
        army, need = _pair(plan.get("ranged"))
        bar = plan.get("bar")
    else:
        return None
    if not (_num(army) and _num(need) and _num(bar)) or need <= 0 or bar <= 0:
        return None
    return float(army), float(need), float(bar)


def held_verdict(s: dict, memory, cfg, beast_id, plan: dict) -> dict:
    """The can-win verdict on the Switch (planner_switch): a hunt committed to
    this beast stays "can win" while the odds are above the off line
    (beast_win_off_share of the bar), and through the hold below it; the plan
    is made ready again for its goal when the Switch holds it. Uncommitted, the
    plan as beast_plan judged it (on at the bar). Reads memory only."""
    odds = _goal_odds(plan)
    if odds is None or memory is None or beast_id is None:
        return plan
    army, need, bar = odds
    from planner_switch import Switch
    share = float(_conf(cfg, "beast_win_off_share"))
    sw = Switch(memory, SWITCH_NAME, beast_id, on_at=bar, off_at=bar * share,
                hold_s=switch_hold_s(_conf(cfg, "beast_win_hold_s"), s, cfg), cfg=cfg)
    on = sw.decide(army / max(1.0, need), s, observed=committed(memory, beast_id))
    if on is True and not plan.get("ready"):
        goal = plan["goal"]
        why = (f"the squads {army:.0f} against its {need:.0f}: under the bar ({bar * need:.0f}) but the squads are "
               f"posted for it, and the plan holds until under {bar * share * need:.0f}")
        if sw.held:
            why += f" ({sw.held_words()})"
        plan.update(tactic=goal, ready=True, held=True, why=why, missing=[])
    return plan


def book_win(memory, beast_id, rule: str, match: dict) -> None:
    """The verdict's flip to "can win", booked (note_switch) when the proposal
    that commits the squads goes."""
    if memory is None or beast_id is None:
        return
    from planner_switch import Switch
    sw = Switch(memory, SWITCH_NAME, beast_id)
    sw.state = True
    sw.expect(rule, match)


def station_due(s: dict, h: dict, squad: dict, at: dict, cfg=None) -> bool:
    """Send this squad its station at `at`? Not when the same station was sent
    for the hunt within beast_station_resend_s real seconds and the squad is
    on no other post (the order is in force, the squad on its way)."""
    from planner_switch import wall_now
    sent = _d(_d(h.get("sent")).get(str(_d(squad).get("id"))))
    if _xyz(sent) != _xyz(at) or not _num(sent.get("t")):
        return True
    st = _xyz(_d(squad).get("stationed"))
    if st is not None and st != _xyz(at):
        return True                                  # moved elsewhere since: sent again
    age = paced_age(float(sent["t"]), wall_now(s))      # (0.106 fps) the squad's walk is game time
    # (0.106) a squad row that was read and shows no station: the order was taken off
    # (a recall, a kill order), not on its way. A thirsty squad is refused one: it waits
    if (st is None and "ai_orders" in _d(squad) and not _d(squad).get("parched")
            and "military" not in _d(s.get("_errors")) and age >= STATION_SEEN_S):
        return True
    return not hold_s(_conf(cfg, "beast_station_resend_s"), s, days=3).on(float(sent["t"]), wall_now(s))


def note_sent(s: dict, h: dict, squad_id, at: dict) -> None:
    """The station sent for the hunt (h["sent"][str id] = {x, y, z, t})."""
    from planner_switch import wall_now
    sent = h.get("sent") if isinstance(h.get("sent"), dict) else {}
    sent[str(squad_id)] = dict(_xyz(at) or {}, t=wall_now(s))
    h["sent"] = sent
