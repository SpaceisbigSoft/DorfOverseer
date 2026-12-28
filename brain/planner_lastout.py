"""(0.119) A great beast at the shut gate, and the fort out of food or drink: then every fit squad goes out at it.

The owner, 27 Dec: at a great beast (megabeast, titan, forgotten beast), a troll or other building destroyer, or a flier held off
by the shut gate, with no army beside it (`army`), the squads go out only when food or drink is completely gone (planner_siege_hold.fort_dry: no drink and no usable
water, or no food at all), never because the shelter runs short, days pass or the mood falls.
His word of 28 Dec 18:02 ("dwarves shouldnt just hide forever, if the beast is something they can kill they should attack it or lure it
into a trap") makes this the last way out for one they can NOT beat: one they can is gone out at at once (planner_beast_gate).

Before, they never went, for five reasons one after the other: the military rules look at enemies "in reach" only, and one behind
a shut gate is not; the sortie for those held off (planner_alarm_held._plain) leaves out exactly these; an all-out attack wanted
0.25x; the hiding rule and "no more threats" call back whoever stands on such an order; and a squad with a thirsty soldier may not
gather before it has drunk (planner_squad_owner.rest_filter), which in a dry fort is never.

  on     every threshold is of the fort's own store. Dry in each report for `lastout_dry_ticks` with one of these outside and the
         gates shut. Not read, one drink left or a well that gives water: they stay. A drink brewed before anybody left: they stay
  go     the alarm first (the civilians in the shelter), then the kill orders, archers named first when one flies or breathes, then
         the gates (planner_gates_lockdown.sortie_out: opened by their levers, open while the squads are out). The muster gathers
         them, so they go together; its own rules keep each soldier without a weapon inside
  odds   no floor. Behind the gate all die for certain, so 0.05x is better than staying; a floor would only pick who starves. The
         limit is on who goes: a squad fit to fight by the usual measure (planner_core.can_send), with enough of it unhurt, not the
         training squad, nor one on the player's own orders. For the same reason melee goes at breath, webs and fire here, and
         nobody is called back for losses
  back   stores back (`lastout_back_per_dwarf` of food and of drink for each, or water) and out for `lastout_hold_ticks`: called
         back, but only with each of them known to be `lastout_safe_tiles` from every dwarf (a flier twice that). Else they fight on:
         turning round under it, with the gate open, is worse; but no longer than a week (STUCK_TICKS). Not out again within `lastout_hold_ticks`

"Never attack" on the Rules tab holds here too. An army is planner_siege_hold's as before, trolls, fliers or a great beast in it or
not: a short shelter, thirst or the mood still ends the wait. This rule takes one with such in it only when the fort is dry and that
rule has sent nobody in the time: held off by the gate it is not "in reach", and the sortie leaves it out.
State: memory.holdfast["lastout"] = {dry, why, on, out, ids, off, back}; written in note() only."""

from __future__ import annotations

from digest import _d, _l
from planner_core import abs_tick
from util import conf_get as _c, is_int as _int, is_num as _num

KEY = "lastout"
STUCK_TICKS = 7 * 1200      # out this long with the stores back: no fight comes of it (one that hovers over their heads), and the gate stands open
SENT = ("squad_orders", "squad_station", "archer_post", "guard_gate", "shelter_squads", "hospital_guard", "hunt_send")


def on(cfg: dict) -> bool:
    from planner_siege_hold import on as hold_on
    return bool(_c(cfg, "lastout_on")) and hold_on(cfg)


def _rec(memory) -> dict:
    return _d(_d(getattr(memory, "holdfast", None) if memory is not None else None).get(KEY))


def _threats(s: dict) -> dict:
    return {t["id"]: t for t in _l(_d(s.get("others_on_map")).get("threats"))
            if isinstance(t, dict) and _int(t.get("id")) and not t.get("caged")}


def _squads(s: dict) -> list:
    return [q for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict) and _int(q.get("id"))]


def hard(t: dict) -> bool:
    """One the owner's rule is about."""
    from planner_matchup import fire_breather
    return bool(t.get("great_danger") or t.get("destroyer") or t.get("flier") or fire_breather(t))


def army(s: dict, cfg: dict) -> bool:
    """Ordinary invaders outside, more than `lone_intruder_max`: from there on the matchup, all_out's own caller, takes them for an
    ambush or a siege (planner_holdfast._many_matchup, and _beats_led for one a great danger leads). Trolls and fliers don't count."""
    from planner_holdfast import _inside_ids
    inside = _inside_ids(s)
    return sum(1 for i, t in _threats(s).items() if t.get("invader") is True and not hard(t) and i not in inside
               and not str(t.get("layer") or "").startswith("Cavern")) > int(cfg.get("lone_intruder_max", 2))


def _taken(s: dict, memory, ids) -> bool:
    """The old rule has squads out at them, or gathering."""
    from planner_muster import mustering
    return bool(out_on(s, ids) or mustering(memory))


def _foes(s: dict, memory, cfg: dict) -> list:
    """The enemies outside, when one of them is `hard` ([] else)."""
    from planner_core import held_off_threats, reachable_threats
    from planner_holdfast import _inside_ids
    from planner_parley import held_ids
    skip = _inside_ids(s) | held_ids(s, memory, cfg)
    want = {t.get("id") for t in held_off_threats(s)} | set(
        reachable_threats(s, _d(_d(s.get("settings")).get("traits")), cfg))
    rows = [t for i, t in _threats(s).items() if i in want and i not in skip and not t.get("transformed")
            and t.get("in_fort") is not True and not str(t.get("layer") or "").startswith("Cavern")]
    return rows if any(hard(t) for t in rows) else []


def only_dry(s: dict, memory, cfg: dict, ids) -> bool:
    """Are these enemies such that only an empty store ends the wait (planner_matchup.all_out)?"""
    if not on(cfg) or not ids or army(s, cfg):
        return False
    from planner_gates_lockdown import ai_gates_shut
    from planner_holdfast import _inside_ids
    th, inside = _threats(s), _inside_ids(s)
    # (cross-check) the gate still open behind squads called back is no open gate: a short shelter sent them out again at once
    return (ai_gates_shut(s, memory) or _rests(s, memory, cfg)) and any(i in th and i not in inside and hard(th[i]) for i in ids)


def _rests(s: dict, memory, cfg: dict) -> bool:
    """Home from such a fight less than `lastout_hold_ticks` ago."""
    off, now = _rec(memory).get("off"), abs_tick(s)
    return _int(off) and _int(now) and 0 <= now - off < _c(cfg, "lastout_hold_ticks")


def dry_long(s: dict, memory, cfg: dict) -> str:
    """fort_dry for the older rules (planner_matchup.all_out), by this rule's own times: half a day of it, and a day at home
    between. By the first dry report they went at 0.25x and the next drink brewed called them back, and so on."""
    from planner_siege_hold import fort_dry
    dry, now = _rec(memory).get("dry"), abs_tick(s)
    if not _int(dry) or not _int(now) or now - dry < _c(cfg, "lastout_dry_ticks") or _rests(s, memory, cfg):
        return ""
    return fort_dry(s, cfg)


def fit(s: dict, cfg: dict, ids) -> list:
    """The squads that go: fit to fight, enough of them unhurt, not on the player's orders, on a hunt or only training."""
    from planner_core import can_send
    from planner_military_threats import _players
    from planner_training import training_squads
    train = set() if _d(s.get("military")).get("training_called") else {q.get("id") for q in training_squads(s)}
    need = int(cfg.get("min_squad_to_fight", 3))
    out = []
    for q in _squads(s):
        hurt = _d(q.get("power")).get("wounded")
        if (q["id"] not in train and not _players(q) and q.get("hunting") is None and can_send(s, q, cfg, ids)
                and int(q.get("members") or 0) - (hurt if _int(hurt) else 0) >= need):
            out.append(q)
    return out


def _kill(q: dict) -> set:
    return {i for i in _l(q.get("kill_ids")) if _int(i)}


def out_on(s: dict, ids) -> list:
    """The squads out on one of these by the AI's order."""
    return [q for q in _squads(s) if q.get("ai_orders") and not q.get("sheltering") and not q.get("guarding") and _kill(q) & set(ids)]


def _read(s: dict) -> bool:
    return isinstance(s.get("stocks"), dict) and not {"stocks", "buildings"} & set(_d(s.get("_errors")))


def stores_back(s: dict, cfg: dict) -> bool:
    """Food and drink again for everybody (the off mark; the on mark is none at all)."""
    from planner_core_fort import ALL_FOOD
    from planner_wells_caverns import usable_wells, water_zones_usable
    st, n = s.get("stocks"), _d(s.get("dwarves")).get("total")
    if not _read(s) or not _int(n) or not all(_num(st.get(k)) for k in ALL_FOOD):
        return False
    want = max(1, n) * _c(cfg, "lastout_back_per_dwarf")
    wet = _num(st.get("drink")) and st["drink"] >= want or usable_wells(s) or water_zones_usable(s)
    return bool(wet) and sum(st[k] for k in ALL_FOOD) >= want


def safe_back(s: dict, cfg: dict, ids) -> bool:
    """Can the squads turn round: each of these far from every dwarf (the squads' own soldiers are dwarves too)."""
    far, th = _c(cfg, "lastout_safe_tiles"), _threats(s)
    return all(_num(t.get("distance_to_nearest_dwarf")) and t["distance_to_nearest_dwarf"] >= far * (2 if t.get("flier") else 1)
               for t in (th[i] for i in ids if i in th))


def note(s: dict, memory, cfg: dict) -> None:
    """Once a cycle, before planning: dry since when, out since when, over or not."""
    if memory is None or not isinstance(getattr(memory, "holdfast", None), dict):
        return
    now = abs_tick(s)
    if not on(cfg):
        memory.holdfast.pop(KEY, None)
        return
    if not _int(now) or {"others_on_map", "entrances", "military"} & set(_d(s.get("_errors"))):
        return                                  # not read: as it was
    from planner_core import player_rules
    from planner_gates_lockdown import ai_gates_shut
    from planner_siege_hold import fort_dry
    rec = {k: v for k, v in _rec(memory).items() if not (k in ("dry", "on", "out", "off", "back") and (not _int(v) or v > now))}
    why = fort_dry(s, cfg)
    if why:
        rec.setdefault("dry", now)
        rec["why"] = why
    elif _read(s):
        rec.pop("dry", None)
    never = player_rules(s).get("attack_policy") == "never"
    foes, th, hold = _foes(s, memory, cfg), _threats(s), _c(cfg, "lastout_hold_ticks")
    if "on" in rec:
        # those once gone out at stay theirs wherever they go: one that comes in by the open gate too
        ids = [i for i in _l(rec.get("ids")) if i in th]
        ids += [t["id"] for t in foes if t["id"] not in ids]
        gone = out_on(s, ids)
        if gone:
            rec.setdefault("out", now)
        over = never or not any(hard(th[i]) for i in ids) or not gone and not fit(s, cfg, ids)
        rec["ids"] = sorted(ids, key=lambda i: not hard(th[i]))[:80]        # (of a great army: the beast never cut off)
        if "out" not in rec and _read(s) and not why:
            over = True                         # nobody had left yet, and it is not completely gone any more
        elif "out" in rec and not over and now - rec["out"] >= hold and stores_back(s, cfg) and (
                safe_back(s, cfg, ids) or now - rec["out"] >= STUCK_TICKS):
            rec["back"], over = now, True
        if over:
            if "out" in rec:
                rec["off"] = now
            for k in ("on", "out"):
                rec.pop(k, None)
    elif (foes and why and not never and now - rec["dry"] >= _c(cfg, "lastout_dry_ticks") and s.get("civ_alert_ready") is True
          and now - rec.get("off", now - hold) >= hold and ai_gates_shut(s, memory) and fit(s, cfg, [t["id"] for t in foes])
          and not (army(s, cfg) and _taken(s, memory, [t["id"] for t in foes]))):
        rec["on"], rec["ids"] = now, [t["id"] for t in sorted(foes, key=lambda t: not hard(t))][:80]
        rec.pop("back", None)
    if "back" in rec and not out_on(s, _l(rec.get("ids"))):
        rec.pop("back")
    if "on" not in rec and "back" not in rec:
        rec.pop("ids", None)
    if set(rec) - {"why"}:
        memory.holdfast[KEY] = rec
    else:
        memory.holdfast.pop(KEY, None)


def targets(memory) -> list:
    """The enemies the squads go out at now ([]: none)."""
    r = _rec(memory)
    return [i for i in _l(r.get("ids")) if _int(i)] if _int(r.get("on")) else []


def mine(memory, kill) -> bool:
    """An order at these is this rule's: no other judges its odds, its losses or how many are enough."""
    return bool(set(targets(memory)) & set(kill or ()))


def alarm_why(s: dict, memory, cfg: dict) -> str:
    """The alarm goes up before anybody goes out."""
    if not targets(memory) or s.get("civ_alert") is not False:
        return ""
    return f"the squads go out at what stands before the gate ({_rec(memory).get('why')}): the civilians into the shelter first"


def gates(s: dict, memory, opening: bool) -> list:
    """The enemies the gates open for (opening: the alarm must be up), and stay open while squads are out at them."""
    ids = targets(memory)
    if not ids or not _d(s.get("entrances")).get("scanned") or opening and s.get("civ_alert") is not True:
        return []
    return sorted({i for q in out_on(s, ids) for i in _kill(q)} & set(ids))


def _others_off(proposals: list, squads: set, ids: set) -> tuple[list, set]:
    """(the proposals without another rule's order for these squads, the squads sent at somebody else: inside, say)."""
    from planner_muster_march import named
    busy = {p.action["squad_id"] for p in proposals if isinstance(p.action, dict) and p.action.get("type") == "squad_orders"
            and p.action.get("squad_id") in squads and _l(p.action.get("kill")) and not set(p.action["kill"]) & ids}
    take, out = squads - busy, []
    for p in proposals:
        a = p.action if isinstance(p.action, dict) else {}
        if a.get("type") == "civ_alert" and a.get("on") is False:
            continue                            # (the thirsty let out under the open gate too: there is nothing to drink)
        if a.get("type") not in SENT or not named(a) & take:
            out.append(p)
            continue
        key = next((k for k in ("squads", "squad_ids") if isinstance(a.get(k), list)), None)
        left = [i for i in a[key] if i not in take] if key else []
        if left:
            p.action = dict(a, **{key: left})
            out.append(p)
    return out, busy


def rule(s: dict, memory, cfg: dict, proposals: list, notes: list) -> list:
    """The kill orders, in place of what other rules want of these squads; or the way back."""
    from planner_core import Proposal
    rec, ids = _rec(memory), targets(memory)
    th = _threats(s)
    if not ids:
        if _int(rec.get("back")):
            home = [q["id"] for q in out_on(s, _l(rec.get("ids")))]
            if home:
                from planner_army import fall_back
                proposals, busy = _others_off(proposals, set(home), set(_l(rec.get("ids"))))
                proposals = proposals + fall_back(s, cfg, [i for i in home if i not in busy],
                                                  "food and drink are back and the way home is clear", proposals)
        elif on(cfg) and _int(rec.get("dry")) and _foes(s, memory, cfg):
            notes.append(f"{rec.get('why')} and a beast stands outside: every fit squad goes out at it once it has been so for "
                         f"{_c(cfg, 'lastout_dry_ticks') // 50} game hours, the gates shut")
        return proposals
    rows = [th[i] for i in ids if i in th]
    names = ", ".join(sorted({str(t.get("name") or "an enemy") for t in rows if hard(t)}))[:80]
    if s.get("civ_alert") is not True:
        notes.append(f"{names}: the squads go out ({rec.get('why')}) as soon as the alarm has the civilians in the shelter")
        return [p for p in proposals if not (_d(p.action).get("type") == "civ_alert" and p.action.get("on") is False)]
    from planner_holdfast import _ratio
    from planner_matchup import melee_bar, shoots
    out = {q["id"] for q in out_on(s, ids)}
    go = [q for q in _squads(s) if q["id"] in out or q["id"] in {x["id"] for x in fit(s, cfg, ids)}]
    proposals, busy = _others_off(proposals, {q["id"] for q in go}, set(ids))
    if any(t.get("flier") or melee_bar(t) for t in rows):
        go.sort(key=lambda q: not shoots(q))
    kill = sorted((t["id"] for t in rows), key=lambda i: not hard(th[i]))[:50]
    r = _ratio(rows, go, memory)
    book = _d(getattr(memory, "kill_sent", None))
    for q in go:
        # (one already out: only for an enemy its order never named; one the game refused isn't asked for each cycle)
        if q["id"] in busy or q["id"] in out and not set(kill) - _kill(q) - set(_l(book.get(str(q["id"])))):
            continue
        proposals.append(Proposal("squad_attack", {"type": "squad_orders", "squad_id": q["id"], "kill": list(kill)},
                                  f"{rec.get('why')}, and {names} stands outside: behind the gate all die, so every fit squad goes "
                                  f"out at it together, {q.get('name') or 'the squad'} too ({r:.2f}x, whatever the odds)", 0))
    notes.append(f"{names}: {len(go)} squad(s) go out at it ({r:.2f}x): {rec.get('why')}; the civilians stay in the shelter and the "
                 "gates open behind the squads; back when the stores are and the way is clear")
    return proposals
