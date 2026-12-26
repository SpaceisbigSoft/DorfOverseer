"""(0.113 armies) The fight outside as one: out together, the other gates kept, the dangerous first.

The staged fights of 0.111 (25 Dec 2026, ev/game3): five goblins five times, two squads sent at 5 to 10x with "no
waiting", 17-20 soldiers, and 1 to 3 of them beside the enemy at the first blow. In the journals of six years in four
forts nobody ever left "standing together": 53 orders went when the time was up, 80 without any wait. A cycle is some
600 ticks; the gathering is the game side's now, which looks every 25 (lua/ai-muster-march.lua). Here:

  * muster_march_on: with the kill orders of squads sent at an enemy outside goes one `muster_march`: they gather just
    inside the gate they come to (`muster.posts`), go as one, wait for each other on the way, do not run after one who
    flees past 40 tiles, and the bleeding go back behind the others. Not for the weak, a rescue from an animal, a were
    at grips, a thief: as before.
  * muster_guard_on: with `muster_guard_from` invaders outside and squads to spare: a crossbow squad with bolts at the
    fortifications of the gate they come at (else just inside it), then one squad just inside each other open gate,
    the one most of them head for first. They stay `muster_wave_ticks` after the last is seen: a second wave finds them
    there. A kill order takes a guard like any free squad (planner_holdfast._free).
  * muster_danger_on: engineers and diggers, then rams, then breakers stand first in the kill lists (seen by
    lua/ai-army-kinds); of two squads sent the second gets those alone, the first everyone. DF's own word on the list's
    order is not known; the next cycle gives the second squad the rest.
  * muster_lost_on: a squad's losses (a third: it falls back) are counted against those who went, not with the unarmed
    who stayed inside.

An older bridge without `muster.posts` or `muster.march`: as before. State: memory.ext["muster"]["guard"] {squad id:
{at, id, t}}, ["guard_t"], ["went"] {squad id: [soldiers, of them sent]}."""

from __future__ import annotations

from digest import _d, _l
from util import int_or_none as _int

CONFIG = {
    "muster_march_on": True,
    "muster_guard_on": True,
    "muster_guard_from": 4,              # invaders outside (not fewer)
    "muster_guard_gates": 2,             # other gates kept, at most
    "muster_wave_ticks": 1200,           # the gates kept this long after the last invader
    "muster_danger_on": True,
    "muster_lost_on": True,
}
RANK = {"engineer": 0, "digger": 0, "ram": 1, "breaker": 2}


def conf(cfg, k):
    v = cfg.get(k) if isinstance(cfg, dict) else None
    return CONFIG[k] if v is None else v


def _book(memory) -> dict:
    return _d(_d(getattr(memory, "ext", None)).get("muster"))


def _xyz(o) -> dict:
    return {k: _d(o).get(k) for k in "xyz"}


# --- out as one ----------------------------------------------------------------------------

def march_rule(s: dict, cfg: dict, able: list, at_gate, proposals: list) -> None:
    """After the kill orders of these squads ([(proposal, squad)]): gathered by the game's side at the gate."""
    if not able or not at_gate or not conf(cfg, "muster_march_on") or not isinstance(_d(s.get("muster")).get("march"), dict):
        return
    from planner_core import Proposal
    ids = sorted({q["id"] for _p, q in able})
    proposals.append(Proposal("muster", {"type": "muster_march", "squads": ids, **_xyz(at_gate)},
                              f"{len(ids)} squad(s) gather just inside the gate at x{at_gate['x']} y{at_gate['y']} and go out as one",
                              max(p.priority for p, _q in able)))


# --- the losses ----------------------------------------------------------------------------

def note_went(book: dict, q: dict, sent: int) -> None:
    n, went = int(q.get("members") or 0), book.setdefault("went", {})
    old = went.get(str(q["id"])) if q.get("kill_ids") else None          # (ordered anew while out: his wounds are the fight's)
    hurt = old[2:3] if isinstance(old, list) else [_int(_d(q.get("power")).get("wounded")) or 0]
    went[str(q["id"])] = [n, sent] + [min(h, n - sent) for h in hurt if h and n > sent]


def note_stayed(s: dict, memory, cfg) -> None:
    """Before planning: each squad out on a kill order with the soldiers of it who stayed inside (`stayed_in`: read by
    planner_matchup.losses_turned), and how many of those were wounded before (`stayed_hurt`)."""
    note_guard(s, memory)
    went = _d(_book(memory).get("went"))
    for q in _l(_d(s.get("military")).get("squads")) if went else []:
        r = went.get(str(_d(q).get("id")))
        if r is None:
            continue
        if not q.get("kill_ids"):
            went.pop(str(q["id"]))
        elif conf(cfg, "muster_lost_on") and isinstance(r, list) and len(r) in (2, 3) and 0 < r[1] < r[0]:
            q["stayed_in"], q["stayed_hurt"] = r[0] - r[1], sum(r[2:])


# --- the dangerous first -------------------------------------------------------------------

def ranks(s: dict) -> dict:
    from planner_siegecraft import army
    return {u["id"]: RANK[u["kind"]] for u in _l(army(s).get("units"))
            if isinstance(u, dict) and _int(u.get("id")) is not None and u.get("kind") in RANK}


def danger_first(s: dict, cfg: dict, ps: list, out: list, plain: bool) -> None:
    """The kill lists of this party ([(proposal, squad)]) in the order of danger; `out`: squads on these enemies already;
    plain: the first squad alone beats them all."""
    r = ranks(s) if conf(cfg, "muster_danger_on") and ps else {}
    worst = [i for i in dict.fromkeys(i for p, _q in ps for i in _l(p.action.get("kill"))) if i in r]
    if not worst:
        return
    for p, _q in ps:
        p.action = dict(p.action, kill=sorted(p.action["kill"], key=lambda i: r.get(i, 9)))
    if len(ps) > 1 and not out and plain and len(worst) < len(ps[0][0].action["kill"]):
        p = ps[1][0]
        p.action = dict(p.action, kill=sorted(worst, key=lambda i: r[i]))
        p.reason += f"; {len(worst)} who dig, build or ram first"


# --- the gates kept ------------------------------------------------------------------------

def guarding(memory) -> set:
    return {int(k) for k in _d(_book(memory).get("guard")) if str(k).lstrip("-").isdigit()}


def named(a) -> set:
    """The squads an action names, however it does (a mission and a hunt: squad_ids)."""
    a = _d(a)
    return {i for i in [a.get("squad_id"), *_l(a.get("squads")), *_l(a.get("squad_ids"))] if _int(i) is not None}


def note_guard(s: dict, memory) -> None:
    """A guard is one till the report shows him off the order that put him there (the player's, a kill order, a recall).
    (0.113 review) Not when an order is only proposed: one never given left a squad at the gate that no record knew."""
    kept, rows = _d(_book(memory).get("guard")), _d(s.get("military")).get("squads")
    if not kept or "military" in _d(s.get("_errors")) or not isinstance(rows, list):
        return
    from planner_core import abs_tick
    now, squads = abs_tick(s), {str(q.get("id")): q for q in rows if isinstance(q, dict)}
    for k in list(kept):
        q, r = squads.get(k), _d(kept[k])
        stands = (q is not None and q.get("ai_orders") and not q.get("kill_ids")
                  and int(q.get("orders") or 0) <= int(q.get("ai_orders") or 0)
                  and (bool(q.get("guarding")) if r.get("shoot") else _xyz(q.get("stationed")) == r.get("at")))
        if not stands and not now - r.get("t", now) < 50:
            del kept[k]


def _wanted(s: dict, memory, cfg, foes: list) -> list:
    """[(entrance, spot, posts)]: the gate they come at, then the other open ones."""
    from planner_siege import siege_of
    from planner_siege_watch import gate_they_come_at
    main, counts = gate_they_come_at(s, foes, memory)
    spots = _d(_d(s.get("muster")).get("posts"))
    shoot = {e.get("id"): int(e.get("posts") or 0) for e in _l(siege_of(s).get("entrances")) if isinstance(e, dict)}
    out = []
    for e in _l(_d(s.get("entrances")).get("entrances")):
        at = _d(spots.get(str(_d(e).get("id"))))
        if not isinstance(e, dict) or e.get("kind") == "cavern" or any(_int(at.get(k)) is None for k in "xyz"):
            continue
        if main is not None and e["id"] == main["id"]:
            out.insert(0, (e, _xyz(at), shoot.get(e["id"], 0)))
        elif not e.get("closed") and not e.get("closing"):
            out.append((e, _xyz(at), 0))
    if main is None or not out or out[0][0]["id"] != main["id"]:
        return []
    return out[:1] + sorted(out[1:], key=lambda r: (-counts.get(r[0]["id"], 0), r[0]["id"]))[:int(conf(cfg, "muster_guard_gates"))]


def guard_rule(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    """Who keeps which gate while the others fight; called after the sorties are settled."""
    if memory is None:
        return
    on = conf(cfg, "muster_guard_on") and _d(cfg).get("muster_on") is not False      # (muster_on off: every order as it was)
    book = _book(memory)
    kept = _d(book.get("guard"))
    if not on and not kept:
        return
    if {"military", "others_on_map", "muster"} & set(_d(s.get("_errors"))) or not isinstance(_d(s.get("military")).get("squads"), list):
        return
    from planner_core import Proposal, abs_tick, can_post, player_rules
    from planner_matchup import melee_bar, shoots
    from planner_muster import may_go, mustering
    from planner_siege_watch import invaders
    now = abs_tick(s)
    squads = {q["id"]: q for q in _l(s["military"]["squads"]) if isinstance(q, dict) and _int(q.get("id")) is not None}
    ordered = {i for p in proposals for i in (named(p.action) if p.rule != "gate_guard" else [_d(p.action).get("squad_id")])}
    note_guard(s, memory)
    outside = set(_l(_d(s.get("muster")).get("outside")))
    foes = [t for t in invaders(s) if t.get("id") in outside]
    if foes and on:
        from planner_muster import _book as own
        book = own(memory)              # (made when there is none yet: a guard with no record is never called home)
        book["guard_t"] = now
    quiet = not foes and not 0 <= now - (_int(book.get("guard_t")) or 0) < conf(cfg, "muster_wave_ticks")
    if quiet or not on:
        for k in kept:                  # (on record till the report shows them gone: asked again if this one is held)
            if int(k) not in ordered:
                proposals.append(Proposal("squad_recall", {"type": "squad_orders", "squad_id": int(k), "clear": True},
                                          "no second wave: the gate is left" if quiet else "switched off: the gate is left", 1))
        if not kept:
            book.pop("guard", None)
        book.pop("guard_t", None)
        return
    if kept:
        notes.append(f"{len(kept)} squad(s) keep the gates" + ("" if foes else ", in case more come"))
    rules = player_rules(s)
    from planner_enough import kept_home              # (0.114) one big beast, and squads kept at home from it
    few = len(foes) < conf(cfg, "muster_guard_from")
    if (few and not kept_home(memory, {t.get("id") for t in foes}) or not rules.get("train_squads", True) or rules.get("attack_policy") == "never"
            or any(melee_bar(t) or t.get("great_danger") for t in foes)       # (hidden from, not stood against)
            or not any(t.get("can_reach_dwarves") for t in foes)):            # (all gates shut: the gate guard's)
        return
    have = {_d(r).get("id") for r in kept.values()}
    held = guarding(memory) | mustering(memory)
    free = [q for i, q in squads.items() if i not in ordered and i not in held and not q.get("ai_orders")
            and not (q.get("orders") or 0) and can_post(q, cfg) and may_go(q, cfg) and not int(q.get("parched") or 0)]
    if few:                                           # (nobody weaker than the beast at a gate it may come to)
        from planner_muster import held_view
        from planner_war_hold import _ratio
        free = [q for q in free if _ratio(s, memory, foes, [held_view(q)]) >= 1]
    free.sort(key=lambda q: (-float(_d(q.get("power")).get("power") or 0), q["id"]))
    for n, (e, at, posts) in enumerate(_wanted(s, memory, cfg, foes)):
        if e["id"] in have:
            continue
        # crossbows at the gate they come at, a melee squad at the others: the party that fights has the first one's melee
        q = next((q for q in free if (n == 0) == shoots(q) and (n or (_int(_d(q.get("power")).get("ranged")) or 0) > 0)), None)
        if q is None:
            continue
        free.remove(q)
        a = ({"type": "archer_post", "entrance_id": e["id"], "squads": [q["id"]]} if posts > 0 else
             {"type": "squad_station", "squad_id": q["id"], **at, "what": "the gate"})
        why = (f"{len(foes)} invaders come at the gate x{e['x']} y{e['y']}: {q.get('name') or q['id']} shoots from "
               + ("behind its fortifications" if posts > 0 else "just inside it") if n == 0 else
               f"the gate x{e['x']} y{e['y']} is open while the others fight: {q.get('name') or q['id']} keeps it")
        proposals.append(Proposal("muster", a, why, 1))
        book.setdefault("guard", kept)[str(q["id"])] = {"id": e["id"], "at": at, "shoot": posts > 0, "t": now}
