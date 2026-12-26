"""(0.109.1 birdsquads) Which squad goes at the agitated birds, where it stands, and how long.

B, the night of 24 Dec 2026: giant sparrows, ravens and cardinals (bodies of ~20,000, one to four
kills each) came for two years. Only crossbow squads might go at a flier, and the one there was
had 3 to 7 shooters of skill 5; when too few of them held a bolt, the muster sent the FIRST armed
squad instead: ten recruits of skill 0, power 17. Five squads of power 78 to 125 were never asked.
Sixty kills in the journals say what works: shooters at any height, melee on the level the bird
struck at. (Whether a soldier strikes at a bird still in the air is not known.)

  * pick: a crossbow squad with enough shooters that beats the biggest of them wild_flier_ratio
    times over; else, with a bird on a dwarf or on the ground, the strongest melee squad that does
    (never one under wild_flier_melee_power: recruits); else the crossbows there are;
  * the melee squad is posted (squad_station) where the bird struck or came down (field_watch
    wild[].spot): it stands by the civilians rather than running under a bird. An older bridge
    without the spot: a kill order;
  * near_bird: no "no more threats" while an agitated flier lives within wild_flier_keep_tiles of
    a dwarf (planner_squad_owner; thirst and hunger still call them back);
  * killer_bird: one with a kill is rested between hunts, never given up (planner_hunt);
  * ranged_squads: a second crossbow squad once one has killed or bird_flock of them came, given
    back second_crossbow_ticks (a year) after the last such day.

Off (wild_flier_melee_on / second_crossbow_squad_on False): as before.

(0.110, package 1.11, switch arrivals_birds_on in features/f_arrivals) Hunts of single birds: 73 parties sent in
the night of 24 Dec, most home without a kill after three days. Now a bird in the air is chased by nobody
(planner_hunt sends no party at one): a squad stands where the dwarves work farthest out (the bridge's
arrivals `work`), loaded crossbows before veterans, and goes with them as the work moves (escort); a kill order
only at a bird that strikes or has come down, and only to a squad with bolts in hand."""

from __future__ import annotations

from digest import _d, _l
from util import int_or_none as _int, num_or_none as _num

CONFIG = {
    "wild_flier_melee_on": True,
    "wild_flier_ratio": 4.0,            # a squad's strength over the biggest bird's (a giant sparrow: 9)
    "wild_flier_melee_power": 40.0,     # a melee squad weaker than this is never sent at birds
    "wild_flier_shooters": 3,           # soldiers with crossbow and bolts, at least
    "wild_flier_keep_tiles": 60,        # squads out stay while an agitated flier is this near a dwarf
    "wild_flier_posts": 2,              # melee squads posted against birds at once
    "wild_flier_post_tiles": 25,        # a post answers for the birds this near it
    "wild_flier_move_ticks": 600,       # a post stands this long before it moves
    "second_crossbow_squad_on": True,
    "second_crossbow_ticks": 403200,    # a year after the last killer bird or flock
    "second_crossbow_from_squads": 4,   # squads with soldiers, before two of them shoot
    "bird_flock": 3,
    "wild_flier_escort_from": 2,        # dwarves at one place outside before a squad stands by them
    "wild_flier_escort_tiles": 20,      # a post answers for the work this near it
    "wild_flier_post_levels": 5,        # ...and no more levels than this above or under it (the bridge's one place)
    "wild_flier_shooters_off": 2,       # fewer loaded crossbows than this at a post: called home for bolts
}
RULE = "wild_hunt"


def conf(cfg, k):
    v = cfg.get(k) if isinstance(cfg, dict) else None
    return CONFIG[k] if v is None else v


def on(cfg) -> bool:
    return bool(conf(cfg, "wild_flier_melee_on"))


def answered(cfg) -> bool:
    """(0.110) Package 1.11's one switch."""
    v = cfg.get("arrivals_birds_on") if isinstance(cfg, dict) else None
    return True if v is None else bool(v)


def _threats(s: dict) -> dict:
    return {t["id"]: t for t in _l(_d(s.get("others_on_map")).get("threats"))
            if isinstance(t, dict) and _int(t.get("id")) is not None}


def is_bird(t: dict, cfg=None) -> bool:
    """A flier a squad can face hand to hand: small, no fire, no webs, no great danger, no invader."""
    from planner_matchup import melee_bar
    size = _num(t.get("size"))
    big = _num(_d(cfg).get("wild_big_size")) or 200000
    return bool(t.get("flier") and not (t.get("great_danger") or t.get("great") or t.get("invader") or t.get("caged"))
                and not melee_bar(t) and (size is None or size < big))


def merged(s: dict, rows: list) -> list:
    """The field watch's rows with the facts of the threats section (attacks, strength, kills)."""
    th = _threats(s)
    return [{**_d(th.get(r.get("id"))), **{k: v for k, v in r.items() if v is not None}} for r in rows]


def matters(t: dict, cfg=None) -> bool:
    """Big enough to hurt a dwarf (planner_fliers' floor: no raven of 120), or it has killed."""
    size = _num(t.get("size"))
    return size is None or size >= (_num(_d(cfg).get("wild_pack_member_size")) or 2500) or (_num(t.get("kills")) or 0) >= 1


def agitated(s: dict, cfg=None) -> list:
    return [t for t in _threats(s).values() if t.get("agitated") and is_bird(t, cfg) and matters(t, cfg)
            and not str(t.get("layer") or "").startswith("Cavern")]


def not_the_defences(s: dict, cfg, ids) -> set:
    """Which of these enemies the defence sends nobody at, whatever the attack policy: agitated birds outside the
    fort are this file's (planner_siege._wild_rule). Bird folk, the great and the burning stay the defence's."""
    from planner_holdfast import _inside_ids
    from planner_siege import _on
    if not on(cfg) or not _on(s, "wildlife_hunts") or not isinstance(s.get("field_watch"), dict):
        return set()
    return ({t["id"] for t in agitated(s, cfg) if t.get("animal") is True} & set(ids)) - _inside_ids(s)


def alarming(s: dict, cfg, have: set) -> list:
    """The birds the alarm counts as in reach, beyond the field watch's rows (`have`): with the defence out of
    it and no hunt under an alarm, the crossbows go at these too. No melee: they are far from anybody."""
    from planner_core import _traits, reachable_threats
    th = _threats(s)
    return [{"id": i, "name": th[i].get("name"), "size": th[i].get("size"), "flier": True, "wild": True,
             "distance": th[i].get("distance_to_nearest_dwarf")}
            for i in sorted(not_the_defences(s, cfg, reachable_threats(s, _traits(s), cfg)) - have)]


def striking(s: dict, cfg=None) -> list:
    """The field watch's birds, agitated or not, on a dwarf or on the ground: what `send` posts squads at."""
    return [r for r in merged(s, [r for r in _l(_d(s.get("field_watch")).get("wild"))
                                  if isinstance(r, dict) and _int(r.get("id")) is not None])
            if (r.get("attacking") or r.get("reach") is True) and is_bird(r, cfg)]


def killer_bird(t: dict, cfg=None) -> bool:
    return is_bird(t, cfg) and (_num(t.get("kills")) or 0) >= 1


def near_bird(s: dict, cfg, ids=None, chase: bool = False) -> bool:
    """An agitated flier (one of `ids`, when given) alive within wild_flier_keep_tiles of a dwarf, or any
    bird striking near one."""
    if not on(cfg):
        return False
    # (0.110) a kill order (`chase`) ends sooner than a post: a bird up and away again is not chased across the map
    lim = float(conf(cfg, "wild_flier_post_tiles" if chase and answered(cfg) else "wild_flier_keep_tiles"))
    return any((ids is None or t["id"] in ids) and _num(t.get("distance_to_nearest_dwarf")) is not None
               and t["distance_to_nearest_dwarf"] <= lim for t in agitated(s, cfg)) or any(
                   ids is None or r["id"] in ids for r in striking(s, cfg))


# --- which squad ------------------------------------------------------------------------------

def ratio(rows: list, q: dict) -> float:
    """The squad against the biggest of them: they strike one at a time."""
    from planner_matchup import matchup
    from planner_military import threat_power
    return matchup([max(rows, key=threat_power)], [q])[0]


def veteran(q: dict, rows: list, cfg) -> bool:
    from planner_core import is_ranged
    from planner_muster import may_go
    p = _num(_d(q.get("power")).get("melee_power"))
    if p is None:
        p = _num(_d(q.get("power")).get("power")) or 0
    return (not is_ranged(q) and not (_int(q.get("parched")) or 0) and may_go(q, _d(cfg))
            and p >= float(conf(cfg, "wild_flier_melee_power")) and ratio(rows, q) >= float(conf(cfg, "wild_flier_ratio")))


def shooters(q: dict, rows: list, cfg) -> bool:
    from planner_core import is_ranged
    from planner_muster import ready_n
    return (is_ranged(q) and not (_int(q.get("parched")) or 0) and ready_n(q) >= int(conf(cfg, "wild_flier_shooters"))
            and ratio(rows, q) >= float(conf(cfg, "wild_flier_ratio")))


def resting(s: dict, memory) -> set:
    """The squads let off a post to eat, sleep and train (planner_army's book: three days on, two off)."""
    from planner_military_few import _resting
    off = _resting(s, memory)
    return {q["id"] for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict) and str(q.get("id")) in off}


def strongest(squads: list, rows: list, cfg, fit):
    able = [q for q in squads if fit(q, rows, cfg)]
    return max(able, key=lambda q: (ratio(rows, q), -q["id"])) if able else None


def stand_in(s: dict, squads: list, rows: list, cfg, memory=None):
    """(planner_muster) The squad that goes instead of one short of weapons: for birds a veteran one or none."""
    squads = list(squads)
    if on(cfg) and rows and all(is_bird(t, cfg) for t in rows):
        if worse(s, memory, cfg):
            return None
        off = resting(s, memory)
        q = strongest([q for q in squads if q["id"] not in off], rows, cfg, veteran)
        return None if q is None or _for_caravan(s, cfg, q, rows) else q
    return squads[0] if squads else None


# --- the order --------------------------------------------------------------------------------

def _xyz(p) -> dict | None:
    p = _d(p)
    return {k: p[k] for k in "xyz"} if all(_int(p.get(k)) is not None for k in "xyz") else None


def _spot(r: dict) -> dict | None:
    """Where a squad can stand: the bridge's `spot`, or under a bird on the ground its own tile."""
    return _xyz(r.get("spot")) or (_xyz(r.get("pos")) if r.get("reach") is True else None)


def posts(s: dict, memory) -> list:
    """[(squad, its tile, the tick it was posted)] of the squads standing guard against birds."""
    from planner_squad_owner import owners
    own = owners(memory)
    out = []
    for q in _l(_d(s.get("military")).get("squads")):
        r = _d(own.get(str(q.get("id")))) if isinstance(q, dict) else {}
        at = _xyz(q.get("stationed")) if r else None
        if at and r.get("rule") == RULE and r.get("what") == "post" and at == _xyz(r.get("at")):
            out.append((q, at, _int(r.get("tick"))))
    return out


def worse(s: dict, memory, cfg: dict) -> str:
    """Why no melee squad may stand out against birds now: an enemy that is no bird in reach, or invaders outside."""
    from planner_core import _traits, reachable_threats
    from planner_gates import gate_invaders
    birds = {t["id"] for t in agitated(s, cfg) + striking(s, cfg)}
    if set(reachable_threats(s, _traits(s), cfg)) - birds:
        return "a worse enemy than the birds can reach the dwarves"
    return "invaders are outside the gates" if gate_invaders(s) else ""


def spent(s: dict, q: dict, cfg: dict) -> str:
    """(0.110) Why a squad on a post is of no more use there: its bolts shot, half of it parched, or too few left."""
    from planner_core import is_ranged
    from planner_muster import may_go, ready_n
    if not answered(cfg):
        return ""
    if 2 * (_int(q.get("parched")) or 0) >= max(1, _int(q.get("members")) or 0):
        return "half of them are thirsty or hungry"
    if is_ranged(q):
        return "too few loaded crossbows are left" if ready_n(q) < int(conf(cfg, "wild_flier_shooters_off")) else ""
    rows = agitated(s, cfg)
    if not may_go(q, _d(cfg)) or rows and ratio(rows, q) < float(conf(cfg, "wild_flier_ratio")) / 2:
        return "too few of them are left fit to fight"
    return ""


def able_posts(s: dict, memory, cfg: dict) -> list:
    return [x for x in posts(s, memory) if not spent(s, x[0], cfg)]


def _spare(s: dict, cfg: dict, but=None) -> bool:
    """A squad at home that could go at a caravan's attacker now, beside `but`."""
    from planner_muster import may_go
    return any(isinstance(q, dict) and q.get("id") != but and not q.get("ai_orders") and not (q.get("orders") or 0)
               and not (_int(q.get("parched")) or 0) and may_go(q, cfg)
               for q in _l(_d(s.get("military")).get("squads")))


def _caravan_hit(s: dict, cfg: dict) -> bool:
    fw = _d(s.get("field_watch"))
    lim = _num(_d(cfg).get("caravan_guard_tiles")) or 12
    return bool(_int(fw.get("merchants")) or 0) and any(
        isinstance(r, dict) and _num(r.get("distance")) is not None and r["distance"] <= lim for r in _l(fw.get("caravan")))


def _for_caravan(s: dict, cfg: dict, q: dict, rows: list) -> bool:
    """Merchants are here and `q` is the last squad at home that could guard them: it stays, but for a dwarf
    under attack while nobody attacks the caravan."""
    if not (_int(_d(s.get("field_watch")).get("merchants")) or 0) or _spare(s, cfg, q["id"]):
        return False
    return _caravan_hit(s, cfg) or not any(r.get("attacking") for r in rows)


def send(s: dict, memory, cfg: dict, proposals: list, notes: list, rows: list, free: list) -> None:
    """One order at most at these birds (`free`: the squads that may go, planner_siege)."""
    from planner_core import Proposal, abs_tick, is_ranged
    rows = merged(s, rows)
    rows.sort(key=lambda r: (not r.get("attacking"), r.get("reach") is not True, r["id"]))
    names = ", ".join(str(r.get("name") or "?") for r in rows[:3])
    down = [r for r in rows if r.get("attacking") or r.get("reach") is True]
    new = answered(cfg)
    hit = any(r.get("attacking") for r in rows)
    what = "attacking a dwarf" if hit else "come down near the dwarves" if down else "a dangerous wild animal"
    pri = 1 if hit else 2

    def kill(q, why):
        proposals.append(Proposal(RULE, {"type": "squad_orders", "squad_id": q["id"], "kill": [r["id"] for r in (down if new else rows)][:10]},
                                  f"{names} ({what}) near the dwarves at work outside: send "
                                  f"{q.get('name') or 'the squad'} to kill it{why}", pri))
    q = strongest(free, rows, cfg, shooters)
    if new and not down:                       # (0.110) in the air: nobody runs after it
        if not escort(s, memory, cfg, proposals, notes, free):
            notes.append(f"{names} ({what}): in the air, and not hunted; squads stand by the dwarves at work outside")
        return
    if q is not None:
        return kill(q, "")
    lim = float(conf(cfg, "wild_flier_post_tiles"))
    out, lev = able_posts(s, memory, cfg), int(conf(cfg, "wild_flier_post_levels")) if new else None

    def covered(r):
        at = _spot(r)
        return at and any(_by(p, at, lim, lev) for _q, p, _t in out)
    left = [r for r in down if not covered(r)]
    bad = worse(s, memory, cfg)
    if down and not left:
        notes.append(f"{names} ({what}): a squad stands guard there already")
        return
    if left:
        at = next((x for x in map(_spot, left) if x), None)
        v = strongest(free, rows, cfg, veteran) if (
            not bad and len(out) < int(conf(cfg, "wild_flier_posts"))) else None
        if v is not None and _for_caravan(s, cfg, v, rows):
            notes.append(f"{names} ({what}): {v.get('name') or 'the last squad'} stays in for the caravan")
            v = None
        moved = False
        if v is None and at and out and not bad:
            now = abs_tick(s)
            due = [(q, t) for q, _p, t in out if t is None or now - t >= int(conf(cfg, "wild_flier_move_ticks"))]
            if not due:
                notes.append(f"{names} ({what}): the squads posted against birds have just been sent elsewhere")
                return
            v, moved = min(due, key=lambda x: x[1] or 0)[0], True
        if v is not None and at:
            proposals.append(Proposal(RULE, {"type": "squad_station", "squad_id": v["id"], **at, "what": "the birds"},
                                      f"{names} ({what}) near the dwarves at work outside: no crossbow squad strong "
                                      f"enough is free, {v.get('name') or 'squad %s' % v['id']} "
                                      f"({'moves to' if moved else 'stands guard at'} x{at['x']} y{at['y']} z{at['z']}, "
                                      f"{ratio(rows, v):.1f}x the biggest)", pri))
            return
        if v is not None and new and not hit:    # (hand to hand at a bird only while it has a dwarf)
            notes.append(f"{names} ({what}): no crossbow squad strong enough is free and no place to stand is known")
            return
        if v is not None:
            return kill(v, " (no crossbow squad strong enough is free)")
        weak = [q for q in free if is_ranged(q) and not (_int(q.get("parched")) or 0)]
        if weak and new:
            notes.append(f"{names} ({what}): the crossbow squad has too few loaded crossbows for it and stays in")
            return
        if weak:                                 # no better squad in the fort: as before
            return kill(weak[0], " (no stronger squad is free)")
    notes.append(f"{names} near the dwarves outside and no squad free to hunt it (a flier: a crossbow squad with bolts, "
                 f"{conf(cfg, 'wild_flier_ratio'):g}x its strength; a veteran melee squad once it strikes or lands)")


def sites(s: dict, cfg) -> list:
    """(0.110) Where civilians work outside now: [{x, y, z, n, d}], most first ([]: nobody, or not read)."""
    least = int(conf(cfg, "wild_flier_escort_from"))
    return [r for r in _l(_d(s.get("arrivals")).get("work")) if _xyz(r) and (_int(r.get("n")) or 0) >= least]


def _by(p: dict, r: dict, lim, levels=None) -> bool:
    return max(abs(p["x"] - r["x"]), abs(p["y"] - r["y"])) <= lim and (levels is None or abs(p["z"] - r["z"]) <= levels)


def escort(s: dict, memory, cfg: dict, proposals: list, notes: list, free: list) -> bool:
    """One squad at most to the outdoor work nobody guards, or the post that guards none moved there. True: a
    post stands or was asked for."""
    from planner_core import Proposal, abs_tick
    work = sites(s, cfg)
    birds = agitated(s, cfg)
    if not work or not birds or worse(s, memory, cfg) or not near_bird(s, cfg):
        return False
    out, lim = able_posts(s, memory, cfg), float(conf(cfg, "wild_flier_escort_tiles"))
    lev = int(conf(cfg, "wild_flier_post_levels"))
    left = [r for r in work if not any(_by(p, r, lim, lev) for _q, p, _t in out)]
    if not left:
        return True
    at, moved, now = _xyz(left[0]), False, abs_tick(s)
    q = None
    if len(out) < int(conf(cfg, "wild_flier_posts")):
        q = strongest(free, birds, cfg, shooters) or strongest(free, birds, cfg, veteran)
        if q is not None and _for_caravan(s, cfg, q, [dict(b, attacking=False) for b in birds]):
            q = None
    if q is None:                                        # a post whose people have gone moves with the work
        due = [(p, t) for p, a, t in out if not any(_by(a, r, lim, lev) for r in work)
               and (t is None or now - t >= int(conf(cfg, "wild_flier_move_ticks")))
               and not any(_by(a, _spot(r), float(conf(cfg, "wild_flier_post_tiles")), lev) for r in striking(s, cfg) if _spot(r))]
        if not due:
            return bool(out)
        q, moved = min(due, key=lambda x: x[1] or 0)[0], True
    proposals.append(Proposal(RULE, {"type": "squad_station", "squad_id": q["id"], **at, "what": "the work outside"},
                              f"{birds[0].get('name') or 'agitated birds'} about and {left[0]['n']} dwarves at work outside, "
                              f"{left[0].get('d', '?')} tiles from the gates: {q.get('name') or 'squad %s' % q['id']} "
                              f"{'goes with them to' if moved else 'stands by them at'} x{at['x']} y{at['y']} z{at['z']}", 2))
    return True


def escort_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    """(0.110, a rule of features/f_arrivals) The same when no bird is near enough for planner_siege's wild rule."""
    from planner_core import player_rules
    from planner_siege import _free_squads, _on, _weather
    cfg, memory = ctx.cfg, ctx.memory
    if (not answered(cfg) or not on(cfg) or not sites(s, cfg) or not agitated(s, cfg) or not _on(s, "wildlife_hunts")
            or player_rules(s)["attack_policy"] == "never" or _weather(s, cfg)
            or any(p.rule == RULE for p in proposals)):
        return
    taken = resting(s, memory) | {i for p in proposals if p.action.get("type") in ("squad_station", "hunt_send")
                                  for i in [p.action.get("squad_id"), *_l(p.action.get("squad_ids"))]}
    escort(s, memory, cfg, proposals, notes,
           [q for q in _free_squads(s, cfg, proposals, rows=agitated(s, cfg)) if q["id"] not in taken])


def not_hunted(s: dict, t: dict, cfg) -> bool:
    """(0.110, planner_hunt) No party is sent after a bird: the posts and the leash answer it."""
    r = {**t, **_d(_threats(s).get(t.get("id")))}
    return (answered(cfg) and on(cfg) and is_bird(r, cfg)
            and (r.get("agitated") is True or r.get("animal") is True or r.get("why") == "hostile_wild"))


def release(s: dict, memory, cfg: dict, proposals: list) -> None:
    """plan()'s last step (after the filters, which drop orders and must not drop this): a worse enemy, and
    every post without another order this cycle is given up; a caravan under attack and no squad at home for
    it, one of them."""
    from actuator_claims import ordered_squads
    from planner_core import Proposal
    out = posts(s, memory)
    if not out:
        return
    sent = {i for p in proposals for i in ordered_squads(p.action)}
    for q, _at, _t in out:                               # (0.110) one of no use there comes home for bolts and drink
        bad = spent(s, q, cfg)
        if bad and q["id"] not in sent:
            proposals.append(Proposal("squad_recall", {"type": "squad_orders", "squad_id": q["id"], "clear": True},
                                      f"{bad}: {q.get('name') or 'the squad'} leaves its post against the birds", 1))
    out = [x for x in out if not spent(s, x[0], cfg)]
    if not out:
        return
    why, most = worse(s, memory, cfg), len(out)
    if not why:
        if _spare(s, cfg) or not _caravan_hit(s, cfg):
            return
        why, most = "the caravan is under attack and no squad is at home for it", 1
    ours = {q["id"] for q, _at, _t in out}
    proposals[:] = [p for p in proposals if not (p.rule == RULE and p.action.get("type") == "squad_station"
                                                 and p.action.get("squad_id") in ours)]
    sent = {i for p in proposals for i in ordered_squads(p.action)}
    for q in [q for q, _at, _t in out if q["id"] not in sent][:most]:
        proposals.append(Proposal("squad_recall", {"type": "squad_orders", "squad_id": q["id"], "clear": True},
                                  f"{why}: {q.get('name') or 'the squad'} leaves its post against the birds", 0))


# --- how many crossbow squads -------------------------------------------------------------------

def ranged_squads(s: dict, memory, cfg, squads: list, peaceful: bool = False) -> tuple[int, str]:
    """(how many crossbow squads, why). Two for a year after a killer bird or a flock."""
    from planner_core import abs_tick
    if peaceful or memory is None or not conf(cfg, "second_crossbow_squad_on"):
        return 1, ""
    ext = getattr(memory, "ext", None)
    if not isinstance(ext, dict):
        return 1, ""
    now, rows = abs_tick(s), agitated(s, cfg)
    bad = next((t for t in rows if killer_bird(t, cfg)), None)
    if bad is not None or len(rows) >= int(conf(cfg, "bird_flock")):
        why = f"{bad.get('name') or 'a bird'} has killed" if bad is not None else f"a flock of {len(rows)} birds came"
        ext["birds"] = dict(_d(ext.get("birds")), tick=now, why=str(why)[:100])
    r = _d(ext.get("birds"))
    t = _int(r.get("tick"))
    if t is None or not 0 <= now - t <= int(conf(cfg, "second_crossbow_ticks")):
        return 1, ""
    from planner_core import is_ranged
    n = len([q for q in squads if (_int(q.get("members")) or 0) > 0])
    need = int(conf(cfg, "second_crossbow_from_squads"))
    if len([q for q in squads if is_ranged(q)]) > 1:
        need -= 1                                # one squad fewer for a while: not given back for that
    return (2, str(r.get("why") or "birds")) if n >= need else (1, "")


def second_squad(pool: list, cfg):
    """The squad that becomes the second to shoot: the fullest, then the weakest hand to hand; never a veteran one.
    (0.118) Nor one nobody of is on the map: its power reads 0.0. Games 7 and 8: The Hollow Ironhands, mean skill 35, was
    on a raid when four birds came, and was made ten crossbowmen of skill 0 with no crossbow; 15 days on 1 and 8 were armed."""
    from planner_core import is_ranged

    def p(q):
        v = _num(_d(q.get("power")).get("power"))
        return v if v else float("inf")                      # not read, or away: not chosen
    able = [q for q in pool if not is_ranged(q) and p(q) < float(conf(cfg, "wild_flier_melee_power"))]
    return min(able, key=lambda q: (-(_int(q.get("members")) or 0), p(q), -q["id"])) if able else None


def note_second(memory, q: dict) -> None:
    """Which squad was made the second to shoot: it is the one that goes back to its axes."""
    ext = getattr(memory, "ext", None)
    if isinstance(ext, dict):
        ext["birds"] = dict(_d(ext.get("birds")), second=q["id"])


def gives_back(memory, ranged: list):
    """The second crossbow squad among `ranged` (None: not known, planner_military_squads' own choice)."""
    i = _d(_d(getattr(memory, "ext", None)).get("birds")).get("second")
    return next((q for q in ranged if q["id"] == i), None) if i is not None else None
