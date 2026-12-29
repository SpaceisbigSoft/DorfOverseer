"""(0.109.1 alarm) The alarm only where it protects someone.

A game year through the real planner (tests/alarm_year.py): the caps on a long alarm
(planner_alarm.reach_alarm_over, planner_war_hold.unfought) all ask for enemies that CAN reach
the dwarves. Once the watcher has shut the gate behind the last one in, none can, and the same
enemies "held off" kept the alarm up for as long as one stood on the map: 333 of 336 days for
five that never came, nothing dug, nobody buried, no trade. Four rules, each its own switch:

  * held: every enemy held off outside, all the citizens in, for `alarm_held_ticks`: the shut
    gate protects them and the shelter adds nothing. The alarm comes down, the gates stay shut,
    work goes on inside. Again within a month: twice, then four times as long first. It goes up
    again for one that gets near or a new one (planner_alarm.reach_raise_held). Never with a
    great danger, a flier, one that breaks buildings or breathes fire, one hidden, a siege
    party (`reach_alarm_siege_days` at most) or a report that couldn't be read.
  * sortie: the squads sent at them were called off when the gate shut. With the odds clearly
    good (`alarm_sortie_ratio`; the owner's "fight back" is about even), or (0.109.5) the fort short
    of drink or food, or (0.119) thirst deaths or the mood fallen since the gate shut (at any odds), they go on: the alarm
    up, the gates opened for them (planner_gates_lockdown.sortie_out). `alarm_sortie_ticks` at
    most, and the same enemies not again for `alarm_sortie_rest_ticks`.
  * relief (0.110): the same with citizens shut out beside them. Those make the enemies "able to reach the dwarves", so
    none counted as held off and no sortie came: the first game of 0.110 (fort B's copy, 25 Dec) kept a squad of ten
    with orders on five goblins (3.9x) behind the shut gates while two soldiers outside bled to death. When all an enemy
    in reach can walk to is those outside, and the squads already sent are clearly the stronger, the gates open for them.
  * far: no work outside "while an enemy can reach the dwarves", however far: one that never
    came within 60 tiles stopped it all year. With the alarm down and none within
    `alarm_far_tiles` for `alarm_far_ticks` it goes on, till one is within `alarm_far_off_tiles`,
    or a new one comes.
  * lift: held off, the alarm down, and none within `reach_gate_clear_tiles` of a gate for
    `alarm_lift_ticks` (longer after each time): the gates open again, armed as ever ("never
    sealed in"). The alarm's cap did this only for enemies in reach.

State: memory.alarm_gov: held {since}, sortie {since, ids}, sortie_tried {id: tick}, afar {since,
on, ids}, out {n, since}, clear {since}, shut {since, unhappy, last}, lifts [ticks], raise_near, held_down (it came down by `held`), out_raise tick. Written only in note(), once a cycle (planner_cycle.note_cycle)."""

from __future__ import annotations

from digest import _d, _l
from planner_core import PLANNER_CONFIG, TICKS_PER_DAY, abs_tick, great_present, held_off_threats, reachable_threats
from util import conf_get as _c, is_int as _int, is_num as _num

HELD_CONFIG = {
    "alarm_held_on": True,
    "alarm_held_ticks": 2 * TICKS_PER_DAY,
    "alarm_walled_on": True,            # (0.119) a door-breaker outside raised bridges is held off too (planner_alarm_walled)
    # (0.119 n5) shut in, life goes on: a beast that breathes fire, or a way in it could break (planner_alarm_walled)
    "alarm_shutin_on": True,
    "alarm_shutin_far_tiles": 45,       # the alarm comes down with it farther than this from every such way...
    "alarm_shutin_near_tiles": 30,      # ...and is up again with it this near one
    "alarm_shutin_out_ticks": 7 * TICKS_PER_DAY,    # those outside so long, and no more of them: nobody inside hides on for them
    "alarm_shut_out_ticks": 14 * TICKS_PER_DAY,     # up again for citizens shut out, no oftener than this
    "alarm_sortie_on": True,
    "alarm_sortie_ratio": 2.0,          # the squads with weapons in hand against all of them: they go...
    "alarm_sortie_keep_ratio": 1.4,     # ...and go on down to this
    "alarm_sortie_ticks": 6 * TICKS_PER_DAY,
    "alarm_sortie_rest_ticks": 28 * TICKS_PER_DAY,
    "alarm_relief_on": True,            # (0.110) the gates open for the squads sent at enemies beside citizens shut out
    "alarm_far_on": True,
    "alarm_far_tiles": 45,
    "alarm_far_off_tiles": 35,
    "alarm_far_ticks": 2 * TICKS_PER_DAY,
    "alarm_lift_on": True,
    "alarm_lift_ticks": 10 * TICKS_PER_DAY,
}
PLANNER_CONFIG.update({k: v for k, v in HELD_CONFIG.items() if k not in PLANNER_CONFIG})
MONTH = 28 * TICKS_PER_DAY
HELD_WHY = "every enemy left is held off outside"
OUT_WHY = "shut out with enemies about"


def _gov(memory) -> dict:
    g = getattr(memory, "alarm_gov", None) if memory is not None else None
    return g if isinstance(g, dict) else {}


def _reach(s: dict, cfg: dict) -> list:
    return reachable_threats(s, _d(_d(s.get("settings")).get("traits")), cfg)


def _plain(t: dict) -> bool:
    """An enemy a shut gate stops and a squad may go at."""
    from planner_matchup import fire_breather
    return not (t.get("great_danger") or t.get("flier") or t.get("destroyer") or fire_breather(t)
                or t.get("hidden") or t.get("ambush") or t.get("were_curse") or t.get("transformed"))


def _unread(s: dict) -> bool:
    err = _d(s.get("_errors"))
    return any(k in err or not isinstance(s.get(k), dict) for k in ("others_on_map", "entrances")) or "civ_alert" in err


def _out_known(memory, cfg: dict, now) -> int:
    """(0.119 n5) How many citizens have been outside for `alarm_shutin_out_ticks` (`out` in note): the alarm called them all that time."""
    r = _d(_gov(memory).get("out"))
    old = _int(now) and _int(r.get("since")) and now - r["since"] >= _c(cfg, "alarm_shutin_out_ticks")
    return r["n"] if old and _int(r.get("n")) and _c(cfg, "alarm_shutin_on") else 0


def _cut_off(s: dict):
    """(0.119 n5) How many citizens the shut ways keep out. `citizens_outside` counts whoever stands off the map of the inside: old fort
    A's own archers at their post behind the fortifications (one to three of them, `stranded_total` 0) kept its alarm up for a year."""
    e = _d(s.get("entrances"))
    n = e.get("stranded_total")
    return n if _int(n) and not e.get("stranded_error") else e.get("citizens_outside")


def _shutin_rows(s: dict, memory, cfg: dict) -> list:
    """held_rows as the alarm asks it: with a door-breaker or great beast that the shut ways hold, the archers at their post and
    those long outside don't count."""
    from planner_alarm_walled import view
    v, n = view(s, cfg), _cut_off(s)
    return held_rows(v, cfg, out_ok=bool(v is not s and _c(cfg, "alarm_shutin_on") and _int(n)
                                         and n <= _out_known(memory, cfg, abs_tick(s))))


def held_rows(s: dict, cfg: dict, inside_ok: bool = False, out_ok: bool = False) -> list:
    """The enemies held off outside when they are all there is and a shut gate (or their own
    ground) stops them; [] otherwise. inside_ok: the citizens still out aren't looked at (out_ok: nor by the alarm)."""
    if _unread(s) or _reach(s, cfg) or great_present(s):
        return []
    rows, e = held_off_threats(s), s["entrances"]
    if (not rows or any(t.get("can_reach_dwarves") is not False or not _plain(t) for t in rows)
            or e.get("scanned") is not True or _l(e.get("intruders_inside"))):
        return []
    from planner_fliers import hovering          # (0.109.1) a bird about: no gate stops it
    if hovering(s, cfg, alarm=not inside_ok):
        return []
    lurk = _d(s.get("alarm_foes")).get("lurk")
    if _int(lurk) and lurk > 0 or _d(s.get("alarm_foes")).get("lurk_unread"):
        return []
    return rows if inside_ok or out_ok or e.get("citizens_outside") == 0 else []


def _entrance_gap(s: dict, rows: list):
    """Tiles (a level counts 3) from the nearest of these to an entrance with a gate; None: not known."""
    es = [e for e in _l(_d(s.get("entrances")).get("entrances")) if isinstance(e, dict) and _l(e.get("equipment"))]
    best = None
    for t in rows:
        p = _d(t.get("pos"))
        for e in es:
            if not all(_num(v.get(k)) for v in (p, e) for k in "xyz"):
                return None
            d = max(abs(p["x"] - e["x"]), abs(p["y"] - e["y"])) + 3 * abs(p["z"] - e["z"])
            best = d if best is None else min(best, d)
    return best


def _since(rec, now: int) -> int:
    t = _d(rec).get("since")
    return t if _int(t) and t <= now else now


def note(s: dict, memory, cfg: dict) -> None:
    now = abs_tick(s)
    if memory is None or not _int(now):
        return
    from planner_alarm import siege_party
    g = dict(_gov(memory))
    n = _cut_off(s)
    if _int(n) and not _unread(s):                   # (0.119 n5) how many are shut out, and since when no more than that
        was = _d(g.get("out"))
        g["out"] = {"n": n, "since": _since(was, now) if _int(was.get("n")) and n <= was["n"] else now} if n > 0 else {}
        memory.alarm_gov = dict(_gov(memory), out=g["out"])
    held = _shutin_rows(s, memory, cfg)
    if held:
        g["held"] = {"since": _since(g.get("held"), now)}
    elif not _unread(s):
        g.pop("held", None)
    # none near a gate, for the lift
    away = held_rows(s, cfg, True) if _d(s.get("entrances")).get("armed") and s.get("civ_alert") is False else []
    gap = _entrance_gap(s, away) if away else None
    if gap is not None and gap > _c(cfg, "reach_gate_clear_tiles"):
        g["clear"] = {"since": _since(g.get("clear"), now)}
    else:
        g.pop("clear", None)
    was = _d(_gov(memory).get("clear"))
    if was and _d(s.get("entrances")).get("armed") is False and now - _since(was, now) >= _lift_wait(cfg, g):
        g["lifts"] = _l(g.get("lifts")) + [now]          # it opened them: longer before the next time
    g["lifts"] = [t for t in _l(g.get("lifts")) if _int(t) and 0 <= now - t < 4 * MONTH]
    # work outside with all of them far
    ids = [] if _unread(s) else _reach(s, cfg)
    rows = {t.get("id"): t for t in _l(_d(s.get("others_on_map")).get("threats")) if isinstance(t, dict)}
    old = _d(g.get("afar"))
    lim = _c(cfg, "alarm_far_off_tiles" if old.get("on") else "alarm_far_tiles")
    from planner_fliers import hovering
    far = bool(ids) and not hovering(s, cfg) and s.get("civ_alert") is False and not siege_party(s, cfg, ids) and all(
        i in rows and _plain(rows[i]) and _num(rows[i].get("distance_to_nearest_dwarf"))
        and rows[i]["distance_to_nearest_dwarf"] >= lim for i in ids) and not set(ids) - set(_l(old.get("ids")) or ids)
    if far:
        t = _since(old, now)
        g["afar"] = {"since": t, "on": bool(old.get("on")) or now - t >= _c(cfg, "alarm_far_ticks"), "ids": ids[:50]}
    else:
        g.pop("afar", None)
    # near as the alarm goes up: planner_alarm.note_alarm_change takes it over (_near_quiet sees later cycles)
    g.pop("raise_near", None)
    if ids and s.get("civ_alert") is False and _c(cfg, "alarm_far_on"):
        from planner_alarm import reach_near, reach_never_capped
        from planner_gates_lockdown import few_near
        near = {"few_at": few_near(s, cfg, ids), "near_at": bool(reach_near(s, cfg, ids) or reach_never_capped(s, cfg, ids))}
        g["raise_near"] = {k: now for k, v in near.items() if v}
    # (0.119) shut in since when, and how unhappy they were then: planner_siege_hold's record ends half a day after the gate shut
    if not _unread(s) and not shut_out(s, memory):
        if _d(g.get("sortie")).get("short") is not True:     # (open for the squads sent for it: the reason is still judged from then on)
            last = _d(g.get("shut")).get("last")             # (a migrant beside them, a gate open for a moment: no new siege)
            if not _int(last) or not 0 <= now - last < TICKS_PER_DAY // 2:
                g.pop("shut", None)
    elif not _unread(s) and _int(_d(g.get("shut")).get("since")):
        g["shut"] = dict(g["shut"], last=now)
    elif not _unread(s):
        try:
            from planner_society import unhappy_share
            share = round(unhappy_share(s), 3)
        except Exception:  # noqa: BLE001
            share = None
        g["shut"] = {"since": now, "unhappy": share, "last": now}
    memory.alarm_gov = {**{k: v for k, v in _gov(memory).items() if k != "shut"}, **{k: g[k] for k in ("shut",) if k in g}}
    _note_sortie(s, memory, cfg, g, now)
    # the enemy can reach the fort through the opened gate: the siege's record begins anew, without the deaths and the mood they went for
    sg = _d(_d(getattr(memory, "holdfast", None)).get("siege"))
    if sg and _d(g.get("sortie")).get("short") is True and _short(s, memory, cfg):
        sg["worn"] = {"t": now, "why": "the fort can't hold on"}
    memory.alarm_gov = {k: v for k, v in g.items() if v or k in _gov(memory)}


# --- the alarm ---------------------------------------------------------------------------

def held_over(s: dict, memory, cfg: dict) -> str:
    """Why the AI's alarm comes down with enemies about, all held off ("" if it stays)."""
    from planner_alarm import _siege_size
    from planner_military import hazard_alert
    from planner_siege_hold import fort_dry
    from planner_threats import alarm_held, unseen_intrusion
    g, now = _gov(memory), abs_tick(s)
    on = _d(g.get("on"))
    if (not _c(cfg, "alarm_held_on") or s.get("civ_alert") is not True or not getattr(memory, "ai_alert_raised", False)
            or not _int(now) or not _int(on.get("tick")) or not g.get("held") or g.get("sortie")):
        return ""
    if on.get("cause") not in ("reach", "other", "intruder", "snatcher"):
        return ""                            # fire, a cloud, a cavern beast, weather: their own ends
    from planner_alarm_walled import view            # (0.119) a door-breaker the raised bridges hold
    rows, s = _shutin_rows(s, memory, cfg), view(s, cfg)
    if not rows or now - _since(g["held"], now) < _c(cfg, "alarm_held_ticks") * 2 ** min(on.get("back") or 0, 2):
        return ""
    # (0.118y) as planner_alarm.siege_party and _near_quiet: shut in with nothing to drink or eat is no safety
    sup = _d(getattr(memory, "shelter_supply", None))
    empty = _d(s.get("stocks")).get("drink") == 0 or any(sup.get(k) for k in ("no_water", "dry", "no_food")) or bool(fort_dry(s, cfg))
    if not empty and _siege_size(dict(s, others_on_map={"threats": [dict(t, can_reach_dwarves=True) for t in rows]}), cfg,
                   [t.get("id") for t in rows]) and now - on["tick"] < _c(cfg, "reach_alarm_siege_days") * TICKS_PER_DAY:
        return ""
    from planner_siegecraft import no_wall
    if hazard_alert(s, cfg) or unseen_intrusion(s, memory, cfg) or alarm_held(s, memory, cfg) or no_wall(s, memory, cfg):
        return ""                            # (0.112: besiegers who cut through the rock are held off by no gate)
    left = _cut_off(s) if _out_known(memory, cfg, now) else 0
    return (f"{HELD_WHY} ({len(rows)}) and every citizen " + (f"but {left} long outside " if left else "") + f"has been in for {(now - g['held']['since']) // TICKS_PER_DAY} "
            "days: the shut gates protect them, so the alarm comes down and work goes on inside (the gates stay "
            "shut; it sounds again for one that gets near a dwarf, or a new one)")


def out_raise(s: dict, memory, cfg: dict) -> str:
    """The alarm up again for citizens shut out (migrants walking in) once it came down on held-off
    enemies: ai-gate-call calls them to the gate only under it."""
    from planner_gates_lockdown import ai_gates_shut
    g, now = _gov(memory), abs_tick(s)
    from planner_alarm_walled import walled_ids
    beast = _c(cfg, "alarm_shutin_on") and walled_ids(s, cfg)       # (0.119 n5) one held off, near nobody: it hunts those shut out all the same
    n = _cut_off(s) if beast else _d(s.get("entrances")).get("citizens_outside")
    if (not _c(cfg, "alarm_held_on") or s.get("civ_alert") is not False or s.get("civ_alert_ready") is not True or _unread(s)
            or not _int(n) or n <= 0 or not _int(now) or not g.get("held_down") or not ai_gates_shut(s, memory)
            or not (beast or _reach(s, cfg)) or beast and n <= _out_known(memory, cfg, now)):
        return ""
    last = g.get("out_raise")
    if _int(last) and 0 <= now - last < _c(cfg, "alarm_shut_out_ticks"):
        return ""
    return f"{n} citizen(s) {OUT_WHY}: the alarm calls them to the gate"


def shut_out(s: dict, memory) -> int:
    """How many enemies the AI's shut gates hold off now: no work outside for them."""
    from planner_gates_lockdown import ai_gates_shut
    if not isinstance(s.get("others_on_map"), dict) or not ai_gates_shut(s, memory):
        return 0
    return len(held_off_threats(s))


def far_work(s: dict, memory, cfg: dict, ids: list) -> bool:
    """These, in reach, are all far, and have been for a while: work outside goes on."""
    a = _d(_gov(memory).get("afar"))
    return bool(_c(cfg, "alarm_far_on") and a.get("on") and s.get("civ_alert") is False and set(ids) <= set(_l(a.get("ids"))))


# --- the gates ---------------------------------------------------------------------------

def _lift_wait(cfg: dict, g: dict) -> int:
    return _c(cfg, "alarm_lift_ticks") * 2 ** min(len(_l(g.get("lifts"))), 2)


def lift(s: dict, memory, cfg: dict) -> str:
    """Why the gates open with enemies held off, all far from them ("" if they stay shut)."""
    from planner_gates_lockdown import ai_gates_shut
    g, now = _gov(memory), abs_tick(s)
    if not _c(cfg, "alarm_lift_on") or not g.get("clear") or not _int(now) or not ai_gates_shut(s, memory):
        return ""
    wait = _lift_wait(cfg, g)
    if now - _since(g["clear"], now) < wait or not held_rows(s, cfg, True):
        return ""
    return (f"no enemy within {_c(cfg, 'reach_gate_clear_tiles')} tiles of a gate for {wait // TICKS_PER_DAY} days: the gates "
            "open again (armed: they close when one comes within 12 tiles, or near with everyone inside)")


# --- the squads --------------------------------------------------------------------------

def _short(s: dict, memory, cfg: dict) -> bool:
    """(0.109.5) Shut in and short of drink or food: the squads that held the gate go out at bad odds too. (0.119) So they do when
    dwarves died of thirst or the mood fell since the gate shut (planner_matchup._worn; `shut` in note)."""
    from planner_matchup import _worn
    from planner_siege_hold import fort_short, on
    if not on(cfg):
        return False
    rec = _d(_gov(memory).get("shut"))
    if cfg.get("all_out_any_odds_on", True) and _int(rec.get("since")):
        return bool(_worn(s, memory, cfg, rec))
    return bool(fort_short(s, memory, cfg))


def _floor(s: dict, cfg: dict) -> float:
    """(0.119, the owner) Short, they go at any odds."""
    from planner_siege_hold import fort_dry
    return 0.0 if cfg.get("all_out_any_odds_on", True) or fort_dry(s, cfg) else float(cfg.get("all_out_min_ratio", 0.25))


def _party(s: dict, memory, cfg: dict, rows: list, bar: float, every: bool = False) -> tuple[list, float]:
    """(the strongest squads, as few as reach the bar; their odds), by the weapons they hold. every: all of them,
    the thirsty too, (0.119) and as in any all-out attack the militia with a weapon and those just called back."""
    from planner_core import can_fight
    from planner_holdfast import armed_militia, regrouping
    from planner_military_threats import _players
    from planner_muster import held_view
    from planner_war_hold import _can_go, _ratio
    rest = set() if every else regrouping(s, memory, cfg)
    qs = [q for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict) and q.get("id") is not None
          and (can_fight(q, cfg) or every and armed_militia(q)) and not _players(q) and str(q["id"]) not in rest and (every or not int(q.get("parched") or 0))
          and all(_can_go(q, t) for t in rows)]
    from planner_recall_hold import together_view
    qs = sorted((held_view(together_view(s, q)) for q in qs), key=lambda q: -float(_d(q.get("power")).get("power") or 0))
    for n in range(1, len(qs) + 1):
        r = _ratio(s, memory, rows, qs[:n])
        if r >= bar and not every:
            return qs[:n], r
    return qs, _ratio(s, memory, rows, qs)


def _army_view(s: dict, memory, cfg: dict) -> dict:
    """(0.119) An army with a troll, a flier or a great danger in it, outside the shut gate of a fort that can't hold on: the squads go at
    all of it, so these count as any other. Else s itself (one alone, without an army: planner_lastout, planner_beast_gate)."""
    from planner_lastout import army, hard
    if not cfg.get("all_out_any_odds_on", True) or not army(s, cfg) or not (
            _d(_gov(memory).get("sortie")).get("short") is True or _short(s, memory, cfg)):       # (one sent for it goes on, as its record does)
        return s
    o = s["others_on_map"]
    rows = [dict({k: v for k, v in t.items() if k != "breath"}, destroyer=None, flier=None, great_danger=False, fire_breather=False)
            if isinstance(t, dict) and hard(t) else t for t in _l(o.get("threats"))]
    was = {t.get("id") for t in _l(o.get("threats")) if isinstance(t, dict) and hard(t)}
    return dict(s, others_on_map=dict(o, threats=sorted(rows, key=lambda t: not (isinstance(t, dict) and t.get("id") in was))))


def _talks(s: dict, memory, cfg: dict, rows: list) -> bool:
    """(0.109.4) Among these is an army that waits to talk and is let be (planner_parley): no squad gets an order
    at it, so no alarm "for the squads that go out" and no try used up."""
    from planner_parley import held_ids
    return bool(held_ids(s, memory, cfg) & {t.get("id") for t in rows})


def _note_sortie(s: dict, memory, cfg: dict, g: dict, now: int) -> None:
    from planner_core import player_rules
    tried = {k: t for k, t in _d(g.get("sortie_tried")).items() if _int(t) and 0 <= now - t < _c(cfg, "alarm_sortie_rest_ticks")}
    rec, here = _d(g.get("sortie")), {t.get("id") for t in _l(_d(s.get("others_on_map")).get("threats")) if isinstance(t, dict)}
    rows = held_rows(_army_view(s, memory, cfg), cfg, True)
    want = [t for t in rows if _int(t.get("id"))]
    if _talks(s, memory, cfg, rows):
        g.pop("sortie", None)
        g["sortie_tried"] = tried
        return
    if rec:
        ids = [i for i in _l(rec.get("ids")) if i in here]
        since = _since(rec, now)
        if _unread(s) and now - since < _c(cfg, "alarm_sortie_ticks"):
            return
        short = rec.get("short") is True or _short(s, memory, cfg)       # (0.119) also one begun at good odds
        keep = _floor(s, cfg) if short else _c(cfg, "alarm_sortie_keep_ratio")
        party, r = _party(s, memory, cfg, rows, keep, short) if rows else ([], keep)
        over = not ids or now - since >= _c(cfg, "alarm_sortie_ticks") or bool(rows and (not party or r < keep))
        if over:
            tried.update({str(i): now for i in ids})
            g.pop("sortie", None)
        else:
            g["sortie"] = dict({"since": since, "ids": ids + [t["id"] for t in want if t["id"] not in ids][:50]},
                               **({"short": True} if short else {}))
    elif (_c(cfg, "alarm_sortie_on") and want and len(want) == len(rows)
          and player_rules(s).get("attack_policy") != "never" and s.get("civ_alert_ready") is True
          and shut_out(s, memory) and (any(str(t["id"]) not in tried for t in want)
                                       or _short(s, memory, cfg) and now - max(tried.values()) >= TICKS_PER_DAY)):
        # (0.119) at enemies gone out at before: a day's rest for a fort that can't hold on, not `alarm_sortie_rest_ticks`
        bar = _c(cfg, "alarm_sortie_ratio")
        short = _short(s, memory, cfg)            # (0.119) at good odds too: all of them go, not as few as reach the bar
        if short:
            bar = _floor(s, cfg)
        party, r = _party(s, memory, cfg, rows, bar, short)
        if all(t.get("invader") for t in want) and party and r >= bar:
            g["sortie"] = dict({"since": now, "ids": [t["id"] for t in want][:50]}, **({"short": True} if short else {}))
    g["sortie_tried"] = tried


def sortie_raise(s: dict, memory, cfg: dict) -> str:
    """The alarm goes up before the gates open for the squads."""
    rec = _d(_gov(memory).get("sortie"))
    rows = held_rows(_army_view(s, memory, cfg), cfg, True)
    if not rec or s.get("civ_alert") is not False or not rows or _talks(s, memory, cfg, rows):
        return ""
    return f"the squads go out at the {len(rec['ids'])} enemies held off outside: the civilians in while the gates are open"


def sortie_rule(s: dict, memory, cfg: dict, proposals: list, notes: list) -> set:
    """The kill orders on the enemies the shut gates hold off; the squads that have or get one."""
    from planner_core import Proposal
    rec, rows = _d(_gov(memory).get("sortie")), held_rows(_army_view(s, memory, cfg), cfg, True)
    if not rec or not rows or s.get("civ_alert") is not True or _talks(s, memory, cfg, rows):
        return set()
    ids = [t["id"] for t in rows]
    short = rec.get("short") is True
    party, r = _party(s, memory, cfg, rows, _floor(s, cfg) if short else _c(cfg, "alarm_sortie_ratio"), short)
    out = {q["id"] for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict) and q.get("ai_orders")
           and set(_l(q.get("kill_ids"))) & set(ids)}
    names = ", ".join(sorted({str(t.get("name") or "?") for t in rows}))[:60]
    # (0.118y) nobody on them yet, or not enough: one order refused or put off left the rest of the party at home, booked as gone
    from planner_core import can_fight
    from planner_muster import held_view
    from planner_war_hold import _ratio
    gone = [held_view(q) for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict) and q.get("id") in out and can_fight(q, cfg)]
    # (0.118z) by who is missing, not by how many: one weak squad out kept the one strong enough at home; short, all go
    if any(q["id"] not in out for q in party) and (
            not out or short or _ratio(s, memory, rows, gone) < _c(cfg, "alarm_sortie_keep_ratio")):
        for q in (q for q in party if q["id"] not in out):
            proposals.append(Proposal("squad_attack", {"type": "squad_orders", "squad_id": q["id"], "kill": ids[:50]},
                                      f"{len(ids)} enemies held off outside ({names}): send {q.get('name') or 'the squad'} "
                                      f"({r:.1f}x: " + ("the fort can't hold on, so every squad goes)" if short
                                                        else "clearly the stronger), so the fort needn't stay shut"), 0))
    notes.append(f"{names}: {len(out or party)} squad(s) go at the {len(ids)} held off outside ({r:.1f}x); the alarm "
                 "stays up meanwhile")
    return out | {q["id"] for q in party}


def relief(s: dict, memory, cfg: dict) -> list:
    """(0.110) The enemies a squad is sent at that reach only citizens the AI's own gates shut out: the gates open for the
    squads. By DF's walk groups: each enemy in reach stands on the ground of one shut out, not on the fort's. [] when
    anything can't be read, one is no plain invader, one is inside, or the squads sent aren't `alarm_sortie_ratio` times
    as strong as all of them."""
    from planner_core import can_fight, player_rules
    from planner_gates_lockdown import ai_gates_shut
    from planner_muster import held_view
    from planner_war_hold import _ratio
    from planner_holdfast import armed_militia
    short = _short(s, memory, cfg)
    s = _army_view(s, memory, cfg)                 # (0.119) the enemies and the squads as the sortie of a fort that can't hold on takes them
    if (not _c(cfg, "alarm_relief_on") or _unread(s) or s.get("civ_alert") is not True or great_present(s)
            or player_rules(s).get("attack_policy") == "never" or not ai_gates_shut(s, memory)):
        return []
    e = s["entrances"]
    home = _d(e.get("interior")).get("group")
    if e.get("scanned") is not True or _l(e.get("intruders_inside")) or not _int(home) or home <= 0:
        return []
    ground = {r.get("group") for r in _l(e.get("stranded")) if isinstance(r, dict) and r.get("by_ai") is True
              and not r.get("in_cavern") and r.get("cause") in ("gate_shut", "lockdown")}
    ground = {g for g in ground if _int(g) and g > 0 and g != home}
    ids, listed = _reach(s, cfg), {t.get("id"): t for t in _l(s["others_on_map"].get("threats")) if isinstance(t, dict)}
    if not ground or not ids or any(i not in listed or listed[i].get("walk_group") not in ground for i in ids):
        return []
    rows = [listed[i] for i in ids] + [t for t in held_off_threats(s) if t.get("id") not in ids]
    if any(not _plain(t) or not t.get("invader") for t in rows) or _talks(s, memory, cfg, rows):
        return []
    sent = [q for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict) and q.get("ai_orders")
            and (can_fight(q, cfg) or short and armed_militia(q)) and not q.get("sheltering") and not q.get("guarding")
            and set(_l(q.get("kill_ids"))) & set(ids)]
    # (0.119) at any odds once the fort can't hold on: sent, and the gate stayed shut before them
    if not sent or _ratio(s, memory, rows, [held_view(q) for q in sent]) < (
            _floor(s, cfg) if short else _c(cfg, "alarm_sortie_ratio")):
        return []
    return sorted({i for q in sent for i in _l(q.get("kill_ids"))} & {t.get("id") for t in rows})


def judged(memory, kill) -> bool:
    """These targets are the sortie's: its party was picked by its own, higher bar."""
    ids = set(_l(_d(_gov(memory).get("sortie")).get("ids")))
    return bool(kill) and bool(ids) and set(kill) <= ids


def goes_short(s: dict, memory, cfg: dict, q: dict) -> bool:
    """(0.119) One too small to be sent as a squad, out with the rest of a fort that can't hold on: the gates open for it as well."""
    from planner_holdfast import armed_militia
    return bool(memory is not None and cfg.get("all_out_any_odds_on", True) and armed_militia(q) and _short(s, memory, cfg))
