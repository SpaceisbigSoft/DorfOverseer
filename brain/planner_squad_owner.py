"""(0.106 muster) Who sent each squad, why, and when that is over.

Squads were the one actuator nobody owned across cycles: in the 5 Dec run
squads were sent and called back within two minutes 129 times in six forts,
and the general recall ("no more threats", planner_military) kept a growing
list of exceptions that named other modules. Every order the planner lets go
(actuator_claims.claims_commit) now writes an owner record,
memory.claims["squads"][squad id]:

    {rule, what, end, ids | at, t (real seconds), tick, seen, prev}

  what   kill | post | gate | shelter | hospital | hunt | muster
  end    the end condition in words; judged by owner_holds from the report

and the general recall (recall_rule) takes a squad only when its owner's
condition has ended:

  * kill: its targets are dead or off the map (the bridge's kill_dead), a
    great danger or an invader is held off by the gates, or nobody has seen
    them near the dwarves for squadown_quiet_s real seconds (E: a draltha
    alive and still about was hunted and dropped eight times);
  * post / gate: no invader and no great beast outside the gates (B: a hill
    titan outside, one crossbow squad posted and recalled 27 times);
  * a station: its own rule's condition (the intruder, the thief, the beast
    hunt, the moon guard, the muster);
  * shelter: the alarm is down.

A section that couldn't be read ends nothing (unknown is not "over"). The
owner never keeps thirsty or hungry soldiers out: those may always be called.
Off (squadown_on False): the recall as before."""

from __future__ import annotations

from digest import _d, _l
from real_hold import hold_s
from util import paced_age

CONFIG = {
    "squadown_on": True,          # the general recall asks the squad's owner first
    "squadown_quiet_s": 90,       # a living target nobody has seen near the dwarves for this long (real seconds) is let go
    "squadown_rest_s": 60,        # a crossbow squad called off its post to eat isn't posted again within (real seconds)
}

SENDS = {"squad_orders": "kill", "squad_station": "post", "archer_post": "post", "guard_gate": "gate",
         "shelter_squads": "shelter", "hospital_guard": "hospital", "hunt_send": "hunt"}
END_WORDS = {"kill": "its targets are dead, gone or held off by the gates",
             "post": "nothing it stands guard against is about", "gate": "no enemy is outside the gates",
             "shelter": "the alarm is down", "hospital": "the hospital is calm", "hunt": "the hunt is over",
             "muster": "the squads set out, or the fight is off"}
MUSTER_WHAT = "the muster"       # squad_station's `what` for a squad gathering (planner_muster)


def conf(cfg, k):
    v = cfg.get(k) if isinstance(cfg, dict) else None
    return CONFIG[k] if v is None else v


def _clock() -> float:
    import actuator_claims
    return actuator_claims._clock()


def _wall(s) -> float:
    v = s.get("wall_time") if isinstance(s, dict) else None
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else _clock()


def _nums(v) -> list:
    return [i for i in _l(v) if isinstance(i, int) and not isinstance(i, bool)]


def _xyz(o):
    o = _d(o)
    return {k: o.get(k) for k in ("x", "y", "z")}


def owners(memory) -> dict:
    """{squad id (text): record} ({} for none)."""
    c = getattr(memory, "claims", None) if memory is not None else None
    return _d(_d(c).get("squads"))


# --- written when an order goes, taken back when the game refuses it ----------------------

def note_order(claims: dict, rule: str, a: dict, now_tick, squads: list) -> None:
    """actuator_claims.claims_commit: the order `a` of `rule` goes to `squads`."""
    book = claims.get("squads")
    if not isinstance(book, dict):
        book = claims["squads"] = {}
    typ = a.get("type")
    if typ == "hunt_recall" or (typ == "squad_orders" and a.get("clear")):
        for i in squads:                 # the owner's until the game has taken the order off (note_answer)
            old = _d(book.get(str(i)))
            if old:
                book[str(i)] = old if old.get("what") == "clearing" else {
                    "rule": rule, "what": "clearing", "end": "the game answers", "t": _clock(), "tick": now_tick,
                    "prev": {k: v for k, v in old.items() if k != "prev"}}
        return
    what = SENDS.get(typ)
    if what is None:
        return
    if typ == "squad_station" and a.get("what") == MUSTER_WHAT:
        what = "muster"
    now = _clock()
    for i in squads:
        old = _d(book.get(str(i)))
        rec = {"rule": rule, "what": what, "end": END_WORDS[what], "t": now, "tick": now_tick, "seen": now}
        if what == "kill":
            rec["ids"] = _nums(a.get("kill"))[:10]
        elif typ == "squad_station":
            rec["at"] = _xyz(a)
        elif typ == "shelter_squads" and a.get("station"):
            rec["at"] = _xyz(a.get("station"))
        if old.get("what") == "clearing":
            old = _d(old.get("prev"))
        if old:
            rec["prev"] = {k: v for k, v in old.items() if k != "prev"}
        book[str(i)] = rec


def note_answer(memory, a: dict, reply) -> None:
    """The feature's record(): an order the game refused gives the squad back
    to the owner it had (its order still stands in the game)."""
    if (not isinstance(a, dict) or a.get("type") not in (*SENDS, "hunt_recall") or not isinstance(reply, dict)
            or not isinstance(reply.get("ok"), bool)):       # no answer: not known either way
        return
    import actuator_claims
    book = owners(memory)
    for i in actuator_claims.ordered_squads(a):
        rec = book.get(str(i))
        if not isinstance(rec, dict):
            continue
        prev = rec.pop("prev", None)
        if reply.get("ok") is False:
            if isinstance(prev, dict):
                book[str(i)] = prev
            else:
                book.pop(str(i), None)
        elif rec.get("what") == "clearing":
            book.pop(str(i), None)


def tidy(s: dict, memory) -> None:
    """Records of squads that are gone, or idle a minute after the order went."""
    book = owners(memory)
    if not book or "military" in _d(s.get("_errors")) or not isinstance(_d(s.get("military")).get("squads"), list):
        return
    by = {str(q.get("id")): q for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict)}
    now = _wall(s)
    for k in list(book):
        q, r = by.get(k), _d(book[k])
        if q is None or (not q.get("ai_orders") and paced_age(float(r.get("t") or 0), now) > 60):
            del book[k]


# --- the end conditions -------------------------------------------------------------------

def _unread(s: dict, *names) -> str:
    err = _d(s.get("_errors"))
    bad = [n for n in names if n in err]
    return f"{bad[0]} couldn't be read" if bad else ""


def _near_ids(s: dict, cfg: dict) -> set:
    """Living things the report shows near the dwarves or walking to them."""
    from planner_core import thief_rows
    from planner_siege import _kept_near
    out = set(_kept_near(s, cfg))
    out |= {t.get("id") for t in _l(_d(s.get("others_on_map")).get("threats"))
            if isinstance(t, dict) and t.get("can_reach_dwarves") is True}
    out |= {t.get("id") for t in thief_rows(s) if isinstance(t, dict)
            and (t.get("inside") or t.get("can_reach_dwarves") is True)}
    return out


def _kill_holds(s: dict, cfg: dict, q: dict, rec: dict) -> str:
    dead = set(_nums(q.get("kill_dead"))) | set(_nums(q.get("kill_spared")))
    live = [i for i in _nums(q.get("kill_ids")) if i not in dead]
    if not live:
        return ""
    bad = _unread(s, "others_on_map")
    if bad:
        return bad
    rows = {t.get("id"): t for t in _l(_d(s.get("others_on_map")).get("threats")) if isinstance(t, dict)}
    # held off by the gates: that enemy is the gates' and the posts', not a squad's walk out
    foes = {i for i in live if i in rows and (rows[i].get("great_danger") or rows[i].get("invader"))}
    live = [i for i in live if not (i in foes and rows[i].get("can_reach_dwarves") is False)]
    if not live:
        return ""
    if any(rows[i].get("can_reach_dwarves") is None for i in foes & set(live)):
        return "whether their target can reach the dwarves isn't known"
    now = _wall(s)
    from planner_birds import near_bird
    if near_bird(s, cfg, set(live), chase=True):                 # (0.109.1) in the air a bird has no reach and is soon back
        rec["seen"] = now
        return "an agitated flier of theirs is alive near the dwarves"
    if set(live) & _near_ids(s, cfg):
        rec["seen"] = now
        return "a target of theirs is alive near the dwarves"
    if hold_s(conf(cfg, "squadown_quiet_s"), s, days=3).on(float(rec.get("seen") or rec.get("t") or 0), now):
        return "a target of theirs is alive and was near the dwarves a moment ago"
    return ""


def _post_holds(s: dict, memory, cfg: dict, q: dict, rec: dict) -> str:
    rule = rec.get("rule")
    if rule == "lure_archer":
        ls = _d(s.get("lures"))
        return _unread(s, "lures") or ("the lure is open" if any(
            isinstance(r, dict) and r.get("open") for r in _l(ls.get("lures"))) else "")
    if rule == "intruder_guard":
        from planner_threats import unseen_intrusion
        return "the intruder has not been seen yet" if unseen_intrusion(s, memory, cfg) else ""
    if rule == "thief_watch":
        from planner_threats import thief_watchers
        return "the thief is still inside" if q.get("id") in {w.get("id") for w in thief_watchers(s, memory)} else ""
    if rule in ("beast_hunt", "moon_guard"):
        from planner_beast_hold import recall_kept
        return "its own rule keeps it" if q.get("id") in recall_kept(s, memory, cfg) else ""
    from planner_gates import gate_invaders
    from planner_siege import beasts_outside
    bad = _unread(s, "others_on_map")
    if bad:
        return bad
    if rule == "wild_hunt":                          # (0.109.1) the post against the birds
        from planner_birds import near_bird
        return "an agitated flier is alive near the dwarves" if near_bird(s, cfg) else ""
    if rule == "archer_post":
        return "enemies are outside the gates" if gate_invaders(s) or beasts_outside(s) else ""
    # a station ahead of a beast inside (squad_attack): while one can come to the dwarves
    return "the beast is still about" if any(
        t.get("great_danger") and t.get("can_reach_dwarves") is True
        for t in _l(_d(s.get("others_on_map")).get("threats")) if isinstance(t, dict)) else ""


def _in_force(q: dict, rec: dict) -> bool:
    """The game shows the squad on the order the record is about."""
    what = rec.get("what")
    if what == "kill":
        ids = set(_nums(rec.get("ids")))
        return bool(_nums(q.get("kill_ids"))) and (not ids or bool(ids & set(_nums(q.get("kill_ids")))))
    if what in ("post", "muster") and rec.get("at"):
        return bool(q.get("stationed")) and _xyz(q.get("stationed")) == _xyz(rec.get("at"))
    if what in ("post", "gate"):
        return bool(q.get("guarding"))
    if what == "shelter":
        return bool(q.get("sheltering"))
    return bool(q.get("ai_orders"))


def owner_holds(s: dict, memory, cfg: dict, q: dict) -> str:
    """Why the squad's owner still wants it out ("" when its condition has
    ended, or nobody owns it)."""
    rec = owners(memory).get(str(q.get("id")))
    if isinstance(rec, dict) and rec.get("what") == "clearing":
        rec = rec.get("prev")        # called back, and the game never said it took the order off
    if not isinstance(rec, dict) or not q.get("ai_orders"):
        return ""
    parched = q.get("parched")
    if isinstance(parched, int) and parched > 0:
        return ""                    # they eat and drink: no owner keeps them out
    from planner_muster_march import guarding
    if rec.get("what") == "post" and q.get("id") in guarding(memory):
        return "it keeps a gate while the others fight, and in case more come"
    if (rec.get("what") == "kill" and not isinstance(q.get("kill_ids"), list)
            and not (q.get("stationed") or q.get("guarding") or q.get("sheltering"))):
        return "its targets couldn't be read"
    if not _in_force(q, rec):
        return ""
    what = rec.get("what")
    if what == "kill":
        return _kill_holds(s, cfg, q, rec)
    if what == "muster":
        from planner_muster import mustering
        return "the squads are gathering" if q.get("id") in mustering(memory) else ""
    if what == "gate":
        from planner_gates import gate_invaders
        return _unread(s, "others_on_map") or ("enemies are outside the gates" if gate_invaders(s) else "")
    if what == "post":
        return _post_holds(s, memory, cfg, q, rec)
    if what == "shelter":
        return _unread(s, "civ_alert") or ("the alarm is up" if s.get("civ_alert") else "")
    return ""                        # hospital, hunt: old_kept knows them


# --- the general recall ("no more threats") -----------------------------------------------

def _old_kept(s: dict, memory, cfg: dict, squads: list) -> set:
    """The squads other rules hold by a condition of their own in the report
    (planner_military's exceptions as they stood in 0.105.152): the gate
    guard while invaders are near, one after a thief inside or a vampire, a
    thief's watcher and the intruder guard on its post, a hunt's party, a
    squad in the shelter under the alarm, the hospital guards, the beast
    hunt's and the moon guard's."""
    from planner_core import thief_rows
    from planner_gates import gate_invaders
    from planner_threats import thief_watchers, unseen_intrusion
    from planner_holdfast import _hf
    from planner_hunt import hunt_rows
    from planner_killers import killer_rows
    from planner_beast_hold import recall_kept
    from planner_tantrums import guard_ids
    invaders_near = bool(gate_invaders(s))
    # (0.105.33, 0.105.51) a thief inside doesn't count as a threat: the squad sent at them stays
    thieves_in = {x.get("id") for x in thief_rows(s)
                  if isinstance(x, dict) and x.get("id") is not None
                  and (x.get("inside") or x.get("can_reach_dwarves") is True)}
    kept = {w.get("id") for w in thief_watchers(s, memory)} if thieves_in else set()
    if unseen_intrusion(s, memory, cfg):
        for k, g in _d(_hf(memory).get("guards")).items():
            q = next((q for q in squads if str(q.get("id")) == str(k)), None)
            if q and _d(q.get("stationed")) == {c: _d(g).get(c) for c in ("x", "y", "z")}:
                kept.add(q.get("id"))
    # (item1, 14 Nov) one DF shows keeping the dwarves from drink and food
    thieves_in |= {x.get("id") for x in _l(_d(_d(s.get("threats")).get("interrupters")).get("list"))
                   if isinstance(x, dict) and x.get("id") is not None and not x.get("caged")}
    # (0.105.48 K1b) a hunt's party is the hunt rule's; one at a vampire the killers rule's
    hr = hunt_rows(s)
    kept |= {h.get("squad_id") for h in (hr[2] if hr else [])}
    kept |= {q.get("id") for q in (hr[1] if hr else []) if isinstance(q, dict) and q.get("hunting") is not None}
    killers_in = {r["id"] for r in killer_rows(s) if r.get("kind") == "vampire"}
    kept |= recall_kept(s, memory, cfg) | set(guard_ids(s))
    for q in squads:
        kill = set(_l(q.get("kill_ids")))
        if ((q.get("guarding") and invaders_near) or kill & thieves_in or kill & killers_in
                or (q.get("sheltering") and s.get("civ_alert"))):
            kept.add(q.get("id"))
    return kept


def recall_rule(s: dict, memory, cfg: dict, squads: list, proposals: list, notes: list) -> None:
    """Nothing can reach the dwarves: the squads out on the AI's orders come
    home, except the ones whose owner's condition hasn't ended."""
    from planner_core import Proposal
    kept = _old_kept(s, memory, cfg, squads)
    on = bool(conf(cfg, "squadown_on"))
    stay: dict = {}
    for q in squads:
        # a gate guard that is thirsty or hungry goes to eat, enemies outside the shut gates or not
        rest = on and q.get("guarding") and isinstance(q.get("parched"), int) and q["parched"] > 0
        if not q.get("ai_orders") or (q.get("id") in kept and not rest):
            continue
        if on:
            why = owner_holds(s, memory, cfg, q)
            if why:
                stay.setdefault(why, []).append(str(q.get("name") or q.get("id")))
                continue
        proposals.append(Proposal("squad_recall", {"type": "squad_orders", "squad_id": q["id"], "clear": True},
                                  f"no more threats: call {q.get('name') or 'the squad'} back", 1))
    for why, who in stay.items():
        notes.append(f"{len(who)} squad(s) stay out ({', '.join(who)[:60]}): {why}")


# --- a squad called off to eat isn't posted again at once -----------------------------------

def rest_filter(s: dict, ext: dict, cfg: dict, proposals: list, notes: list, last: bool = False) -> None:
    """The archer post and the gate guard take no squad that is thirsty or hungry now, or was
    within squadown_rest_s real seconds: called off to drink, it went straight back. `last` (0.119): the last way out of a fort
    with no food or drink (planner_lastout): no squad waits to eat and drink before it gathers for that."""
    if not conf(cfg, "squadown_on"):
        return
    now = _wall(s)
    rest = {k: t for k, t in _d(ext.get("rest")).items()
            if isinstance(t, (int, float)) and hold_s(conf(cfg, "squadown_rest_s"), s, days=3).on(t, now)}
    for q in _l(_d(s.get("military")).get("squads")):
        if isinstance(q, dict) and isinstance(q.get("parched"), int) and q["parched"] > 0:
            rest[str(q.get("id"))] = now
    if rest or ext.get("rest"):
        ext["rest"] = rest
    from planner_core import reachable_threats, _traits
    from planner_alarm import reach_near
    from planner_siege_watch import invaders
    if rest and "others_on_map" not in _d(s.get("_errors")) and isinstance(s.get("others_on_map"), dict) \
            and reach_near(s, cfg, reachable_threats(s, _traits(s), cfg) + [t["id"] for t in invaders(s)]):   # (at the shut gate too)
        rest = {k: t for k, t in rest.items() if t == now}       # (0.109.4) an enemy near: only the thirsty are left out
    for p in list(proposals):
        a = p.action if isinstance(p.action, dict) else {}
        if a.get("type") == "squad_station" and a.get("what") == MUSTER_WHAT:
            # (0.109.1) nor does it gather again for a day: called to eat, gathered, called to eat, three times in 1.5 days
            t = None if last else rest.get(str(a.get("squad_id")))
            if t is not None and hold_s(conf(cfg, "squadown_rest_s"), s, days=1).on(t, now):
                proposals.remove(p)
                notes.append("the squad eats and drinks before it gathers again")
            continue
        if not (p.rule == "archer_post" and a.get("type") == "archer_post") and a.get("type") != "guard_gate":
            continue
        go = [i for i in _l(a.get("squads")) if str(i) not in rest]
        if go == _l(a.get("squads")):
            continue
        if go:
            p.action = dict(a, squads=go)
        else:
            proposals.remove(p)
            notes.append("the squad eats and drinks before it goes back to its post")
