"""(0.106 muster) Gather first, then go together; only the armed go.

R3 (5 Dec): seven squads were ordered at a giantess the moment she appeared
(C, 25 Opal); the first soldier to arrive died alone and she was dead four
seconds later. F sent a squad with 0 of 14 weapons in hand 117 tiles out
(17 Granite): two dead. `power.armed` counts a weapon GIVEN, which may still
lie in a bin (squads on staggered training held 39% of theirs).

  * ready_n: the soldiers of a squad who can fight now: weapons in hand
    (power.weapons), for a crossbow squad the ones with bolts in the quiver
    (power.ranged). An older bridge without the counts: as before.
  * muster_filter (just before the plan's final sort): the kill orders at
    enemies outside become a station at one safe spot inside (the choke
    behind the gate, else the main stair); there the soldiers also pick up
    their gear. They set out together when they stand there (the bridge's
    `muster` section) or, whatever the count, before `muster_limit_s` real
    seconds are over (`muster_hurry_s` when a dwarf is being attacked or the
    enemy is close to one). A cycle too slow for that: they go at once. A
    squad without `min_squad_to_fight` soldiers ready stays at the spot.
  * no waiting for an enemy not seen to be outside, a thief, one near the spot already, a
    berserk or changed dwarf (no threat row), a small animal, or for squads
    already out; nor for a squad that joins a fight others are out at (0.109.4 _joins).
  * the unarmed soldiers of a squad that goes stay behind (muster_stay,
    lua/ai-feat-muster.lua).

State: memory.ext["muster"]["m"][key] = {t, limit, at, squads, kill, rule,
stage gather|out, miss}. Off (muster_on False): every order as it was."""

from __future__ import annotations

from digest import _d, _l
from util import paced_age          # (0.106 fps) the squads' walk is game time: by its pace at a raised cap
from util import int_or_none as _int
from real_hold import hold_s
from planner_squad_owner import MUSTER_WHAT, _nums, _wall, _xyz
import planner_muster_gate as gate          # (0.111) the place at the gate, the enemy's walk, two squads, the call
import planner_muster_march as march        # (0.113) out as one, the gates kept, the dangerous first

CONFIG = {
    **gate.CONFIG,
    **march.CONFIG,
    "muster_on": True,
    "muster_limit_s": 30,          # the longest a fight outside waits for the squads to gather (real seconds)
    "muster_hurry_s": 20,          # the same with a dwarf attacked, or the enemy this close to one:
    "muster_hurry_tiles": 25,
    "muster_were_tiles": 5,        # a were in beast form this close to a dwarf (inside or not isn't always said): no waiting
    "muster_near_tiles": 15,       # an enemy this close to the spot: no waiting
    "muster_small_power": 3.0,     # enemies weaker than this together (threat_power; 3 is about a dwarf's
                                   # size as DF counts it, ~6,000): no waiting
    "muster_there_share": 0.7,     # of the soldiers standing at the spot: they set out
    "muster_join_on": True,        # (0.109.4) a squad added to a sortie already out goes straight after it
    "muster_join_share": 0.5,      # ...when more than this much of its enemies (threat_power) is on orders of squads out
    "muster_off_s": 30,            # the fight no longer wanted for this long: the squads go home (real seconds)
    "muster_unarmed_stay": True,   # the unarmed soldiers of a squad that goes stay at the spot
    "muster_losses_on": True,      # a fight's losses are judged against the squads that fought (fight_losses)
    "muster_far_log_on": True,     # (0.109) with an enemy outside: a line for each soldier far from his squad's post
    "muster_far_ticks": 1200,      # ...again this often, or after a quarter of it when his job or order changed
    "muster_lone_kill_teaches": False,   # one dwarf's finishing blow teaches that the beast is weak
}
ARMY = 4          # (0.118d) this many invaders are an army (_outdoor); (0.118y) was 10: five with one under a tree, nobody gathered
RULES = {"squad_attack": "attack", "wild_hunt": "wild_hunt", "caravan_guard": "caravan_guard"}


def conf(cfg, k):
    v = cfg.get(k) if isinstance(cfg, dict) else None
    return CONFIG[k] if v is None else v


# --- who can fight now ----------------------------------------------------------------------

def held_n(q: dict) -> int | None:
    """Weapons in hand (the bridge's power.weapons, by class; left out when
    none is held). None: a bridge that doesn't count them."""
    p = _d(q.get("power"))
    w = p.get("weapons")
    if isinstance(w, dict):
        return sum(v for v in w.values() if _int(v) is not None)
    return 0 if "coverage" in p else None


def ready_n(q: dict) -> int:
    """The soldiers who can fight now: weapon in hand, a crossbow with bolts."""
    from planner_core import is_ranged
    p = _d(q.get("power"))
    held = held_n(q)
    if held is None:
        n = _int(p.get("armed"))
        return n if n is not None else int(q.get("members") or 0)
    if is_ranged(q) and _int(p.get("ranged")) is not None:
        return min(held, p["ranged"])
    return held


def may_go(q: dict, cfg: dict) -> bool:
    need = int(cfg.get("min_squad_to_fight", 3))
    fitting_kit = q.get("_counter_kit_fitting") and cfg.get("counter_kit_fit_on") and cfg.get("counter_kit_on", True)
    return not fitting_kit and int(q.get("members") or 0) >= need and ready_n(q) >= need


def held_view(q: dict) -> dict:
    """The squad with its power counted by the weapons it holds: one given but
    not in hand fights with his fists (ai-military soldier_power: x0.4)."""
    p, held = _d(q.get("power")), held_n(q)
    armed, m = _int(p.get("armed")), p.get("melee_power")
    if held is None or not armed or held >= armed or not isinstance(m, (int, float)) or isinstance(m, bool):
        return q
    m2 = m * (held + 0.4 * (armed - held)) / armed
    pw = p.get("power")
    pw = pw if isinstance(pw, (int, float)) and not isinstance(pw, bool) else m
    return dict(q, power=dict(p, melee_power=round(m2, 1), power=round(max(0.0, pw - (m - m2)), 1)))


# --- the squads that fought (planner_military_threats' fight record) ------------------------

def note_engaged(s: dict, memory, f: dict) -> None:
    """The squads with a kill order on the fight's beasts: how many went (the
    count of the last cycle before it was seen on them: soldiers die within
    one) and the most each has lost."""
    rows = _d(s.get("military")).get("squads")
    if (not isinstance(f, dict) or not f or "military" in _d(s.get("_errors")) or not isinstance(rows, list)
            or not rows or any(isinstance(q, dict) and _int(q.get("members")) is None for q in rows)):
        return                       # not read this cycle: nobody is counted lost
    from planner_holdfast import kill_start
    want = set(_nums(f.get("ids")))
    start = kill_start(memory) if memory is not None else {}
    sq = {k: r for k, r in _d(f.get("sq")).items() if isinstance(r, list) and len(r) == 3}
    mem, here = _d(f.get("mem")), {}
    went = {k: n for r in _d(_d(_d(getattr(memory, "ext", None)).get("muster")).get("m")).values()
            for k, n in _d(_d(r).get("sent")).items()}
    for q in rows:
        if not isinstance(q, dict) or q.get("id") is None:
            continue
        k, n = str(q["id"]), int(q.get("members") or 0)
        here[k] = n
        if k not in sq and q.get("ai_orders") and want & set(_nums(q.get("kill_ids"))):
            full = max(n, _int(mem.get(k)) or 0, _int(start.get(k)) or 0)
            # [went, lost, the squad's soldiers then]: the unarmed ones stayed inside (muster_stay)
            sq[k] = [min(full, _int(went.get(k)) or full), 0, full]
    for k, r in sq.items():          # (a squad no longer in a list that was read: gone)
        r[1] = min(int(r[0]), max(int(r[1]), int(r[2]) - here.get(k, 0)))
    f["sq"], f["mem"] = sq, {k: n for k, n in here.items() if k not in sq}


def fight_losses(s: dict, memory, f: dict, cfg=None) -> tuple[int, int] | None:
    """(went, lost) of the squads that fought; None: not judged so (switched
    off, a record from before, or no squad seen on them yet: the whole army's
    count, as it was)."""
    if not conf(cfg, "muster_losses_on") or not isinstance(f, dict) or "sq" not in f:
        return None
    note_engaged(s, memory, f)
    if not f.get("sq"):
        return None
    return sum(int(r[0]) for r in f["sq"].values()), sum(int(r[1]) for r in f["sq"].values())


# --- the muster -----------------------------------------------------------------------------

def _book(memory) -> dict:
    ext = getattr(memory, "ext", None)
    if not isinstance(ext, dict):
        ext = {}
        memory.ext = ext
    e = ext.get("muster")
    if not isinstance(e, dict):
        e = ext["muster"] = {}
    return e


def mustering(memory) -> set:
    """The squads a muster holds now (gathering, or kept back when it left)."""
    m = _d(_d(_d(getattr(memory, "ext", None)).get("muster")).get("m"))
    return {i for r in m.values() for i in _nums(_d(r).get("squads"))}


def gathering(memory, ids) -> bool:
    """(0.119) A muster for one of these enemies is under way: decided at the owner's 1.25x, it is given up under even odds, not at 1.24x."""
    m = _d(_d(_d(getattr(memory, "ext", None)).get("muster")).get("m"))
    return any(set(_l(_d(r).get("kill"))) & set(ids) for r in m.values())


def _rows(s: dict) -> dict:
    fw = _d(s.get("field_watch"))
    out = {}
    for t in _l(fw.get("caravan")) + _l(fw.get("wild")) + _l(_d(s.get("others_on_map")).get("threats")):
        if isinstance(t, dict) and _int(t.get("id")) is not None:
            out[t["id"]] = {**out.get(t["id"], {}), **t}
    return out


def _outdoor(s: dict, ids: list, rows: dict, ins: set) -> bool:
    """All of them seen out under the open sky: the bridge's `muster.outside`,
    or the field watch's own mark. Not said (an older bridge, a section that
    failed): taken as inside, where nobody waits (B's Len Karaura, a visitor
    turned killer in the halls, has no mark of being inside in his row)."""
    from planner_inside_beast import beast_inside
    out = set(_nums(_d(s.get("muster")).get("outside")))
    # (0.118d) of an army most: one of the fifty under a rock (their diggers) or a tree, and four squads left with no
    # gathering at all (27 Dec, army 7: six dead 40 to 130 tiles out, 2 together at the first blow). None of them inside
    # the fort; one who gets in ends the gathering (lua/ai-muster-march.lua)
    # (0.118p) in a yard under the open sky is inside too; and "most" only while the gates' scan and the muster say who is where
    if any(i in rows and rows[i].get("in_fort") is True for i in ids):
        return False
    army = [i for i in ids if i in rows and rows[i].get("invader") and not rows[i].get("great_danger")]
    told = (isinstance(_d(s.get("muster")).get("outside"), list)
            and isinstance(_d(s.get("entrances")).get("intruders_inside"), list))
    if told and len(army) >= ARMY and len(army) == len(ids) and not any(
            i in ins or beast_inside(s, rows[i])
            or str(rows[i].get("layer") or "").startswith("Cavern") for i in ids):
        return 2 * sum(1 for i in ids if i in out or rows[i].get("outside") is True) > len(ids)
    return bool(ids) and all(i in rows and (i in out or rows[i].get("outside") is True)
                             and i not in ins and not beast_inside(s, rows[i])
                             and not str(rows[i].get("layer") or "").startswith("Cavern") for i in ids)


def _spot(s: dict, memory, cfg: dict, proposals: list) -> dict | None:
    """One safe spot inside: the choke behind the gate (the squads' own post
    while the dwarves hide), else the main stair (the intruder guard's)."""
    from planner_shelter import squad_station_spot
    from planner_holdfast import _stair_spot
    for at in (squad_station_spot(s, cfg, proposals), _stair_spot(s, memory)):
        if at and all(_int(v) is not None for v in _xyz(at).values()):
            return _xyz(at)
    return None


def _close(rows: list, at: dict, tiles) -> bool:
    for t in rows:
        p = _d(t.get("pos"))
        if all(_int(p.get(k)) is not None for k in ("x", "y", "z")):
            if max(abs(p["x"] - at["x"]), abs(p["y"] - at["y"])) + 3 * abs(p["z"] - at["z"]) <= tiles:
                return True
    return False


def _hurry(rows: list, cfg: dict) -> bool:
    lim = float(conf(cfg, "muster_hurry_tiles"))
    for t in rows:
        d = [t.get(k) for k in ("distance_to_nearest_dwarf", "distance_outside", "distance")]
        d = [x for x in d if isinstance(x, (int, float)) and not isinstance(x, bool)]
        if t.get("attacking") or not d or min(d) <= lim:      # no distance read: taken as close
            return True
    return False


def _were_at_grips(s: dict, rows: list, cfg: dict) -> bool:
    from planner_military_weres import were_ids
    weres = were_ids(s)
    lim = float(conf(cfg, "muster_were_tiles"))
    return any(t.get("id") in weres and isinstance(t.get("distance_to_nearest_dwarf"), (int, float))
               and t["distance_to_nearest_dwarf"] <= lim for t in rows)


def _no_sortie(q: dict, rows: list) -> bool:
    """Crossbows at a beast no melee may face: they shoot from inside the
    walls (planner_firebreath, _no_melee_beasts), nobody walks out."""
    from planner_matchup import melee_bar, shoots
    return shoots(q) and all(t.get("fire_breather") or melee_bar(t) for t in rows)


def _small(rows: list, cfg: dict) -> bool:
    from planner_military_threats import threat_power
    return (not any(t.get("great_danger") or t.get("invader") for t in rows)
            and all(isinstance(t.get("size"), (int, float)) for t in rows)
            and sum(threat_power(t) for t in rows) < float(conf(cfg, "muster_small_power")))


def _there(s: dict, squads: list, cfg: dict, at: dict) -> bool:
    """The bridge counts enough of these squads' soldiers at the spot (each
    squad on the station there: `near` is counted from its own station)."""
    if any(_xyz(q.get("stationed")) != at for q in squads):
        return False
    sec = _d(_d(s.get("muster")).get("squads"))
    n = near = ready = ready_near = 0
    for q in squads:
        r = _d(sec.get(str(q.get("id"))))
        if _int(r.get("n")) is None or _int(r.get("near")) is None:
            return False
        n, near = n + r["n"], near + r["near"]
        if _int(r.get("ready_near")) is not None:       # (0.118) seven recruits at the spot are no three fighters there
            ready, ready_near = ready + (_int(r.get("ready")) or 0), ready_near + r["ready_near"]
    share = float(conf(cfg, "muster_there_share"))
    return n > 0 and near >= n * share and ready_near >= ready * share


def _joins(squads, rows: list, cfg: dict) -> bool:
    """(0.109.4) Squads fit to fight are out at most of these enemies already: whoever is sent now
    goes after them. 24 Dec: three squads left at once (a cycle of 48 s: no waiting, and no record of
    it), nine more goblins came in, and the fourth squad gathered alone for a game day behind them.
    By power, not heads: a squad out at a thief is no sortie against the giantess who comes next.
    Asked only before a gathering begins: one that began goes on to its own end."""
    if not conf(cfg, "muster_join_on"):
        return False
    from planner_military_threats import threat_power
    on = {i for q in squads if q.get("ai_orders") and may_go(q, cfg) for i in _nums(q.get("kill_ids"))}
    if not on:
        return False
    power = [(t.get("id") in on, threat_power(t)) for t in rows]
    return sum(p for yes, p in power if yes) > float(conf(cfg, "muster_join_share")) * sum(p for _y, p in power)


def _still_wanted(s: dict, cfg: dict, key: str, ids: list, rows: dict) -> bool:
    """The lone rule (planner_siege's wildlife or caravan guard) would still
    send a squad at these: it can't say so itself while its squad gathers."""
    from planner_core import player_rules
    from planner_siege import _held, _kept_near, field_of
    policy = player_rules(s)["attack_policy"]
    if _held(s, cfg, "the gathering squad's target", []) or not set(ids) & _kept_near(s, cfg):
        return False
    if policy != "all" and any(rows[i].get("fire_breather") for i in ids):
        return False
    if key == "caravan_guard":
        return int(field_of(s).get("merchants") or 0) > 0
    if not s.get("civ_alert"):
        return True
    from planner_core import wild_pack       # the alarm is up for the pack itself, and the squads beat it
    wp = wild_pack(s, cfg)
    return bool(wp.get("danger") and wp.get("fight") and set(wp.get("ids") or []) & set(ids))


def _gathered(memory, q: dict | None, at) -> bool:
    """The squad stands at the spot by the muster's own order (not a gate
    guard's, nor another rule's post on the very same tile)."""
    from planner_squad_owner import owners
    if q is None or q.get("guarding") or _nums(q.get("kill_ids")) or _xyz(q.get("stationed")) != at:
        return False
    if int(q.get("orders") or 0) > int(q.get("ai_orders") or 0):
        return False
    return _d(owners(memory).get(str(q.get("id")))).get("what") in (None, "muster")


def _name(q: dict) -> str:
    return str(q.get("name") or f"squad {q.get('id')}")


def far_lines(s: dict, memory, cfg: dict) -> list[str]:
    """(0.109) The soldiers far from the post their squad's order names while an
    enemy is outside, a line each: where, the job, where to, the gear. 23 Dec: a
    recruit died 44 tiles out with his squad ordered to the gate, and no log
    said what he was doing. Nothing is decided by it."""
    if not conf(cfg, "muster_far_log_on"):
        return []
    from planner_core import abs_tick
    now = abs_tick(s)
    rows = [r for r in _l(_d(s.get("muster")).get("far")) if isinstance(r, dict) and _int(r.get("id")) is not None]
    old = _d(_d(_d(getattr(memory, "ext", None)).get("muster")).get("far"))
    if now is None or not rows and not old:
        return []
    every, said, out = int(conf(cfg, "muster_far_ticks")), {}, []
    for i, (t, _sig) in ((i, v) for i, v in old.items() if isinstance(v, list) and len(v) == 2):
        if 0 <= now - t < every:                # kept a while: one who steps in and out is not said each time
            said[i] = old[i]
    for r in rows:
        i, sig = str(r["id"]), f"{r.get('job')}|{r.get('order')}"
        last = said.get(i)
        if last and (last[1] == sig or now - last[0] < every // 4):
            continue
        said[i] = [now, sig]
        p, q, g = _xyz(r), _xyz(r.get("post")), _xyz(r.get("dest"))
        gear = "?" if r.get("held") is None else "in hand" if r["held"] else "none in hand"
        out.append(f"soldier far from his post: {r.get('name')} (squad {r.get('squad')}) at x{p['x']} y{p['y']} z{p['z']}, "
                   f"{r.get('d')} tiles from '{r.get('order')}' x{q['x']} y{q['y']} z{q['z']}; job {r.get('job')}, "
                   f"path {r.get('goal')}" + (f" to x{g['x']} y{g['y']} z{g['z']}" if r.get("dest") else "")
                   + f"; way to the post: {({True: 'yes', False: 'no'}).get(r.get('way'), '?')}; weapon {gear}, "
                   f"{r.get('pickup', '?')} piece(s) to fetch" + ("; thirsty or hungry" if r.get("needy") else ""))
    _book(memory)["far"] = said
    return out


def note_cycle(s: dict, memory, cfg: dict) -> list[str] | None:
    """Before planning: how long a cycle takes now (real seconds); the soldiers far from their post."""
    if memory is None or not conf(cfg, "muster_on"):
        return None
    e, now = _book(memory), _wall(s)
    last = e.get("last")
    e["gap"] = round(now - last, 1) if isinstance(last, (int, float)) and 0 < now - last < 3600 else 14.0
    e["last"] = now
    from planner_core import abs_tick
    march.note_stayed(s, memory, cfg)
    t, t0 = abs_tick(s), e.get("last_t")          # (0.111) the same in game ticks
    if isinstance(t, int):
        if isinstance(t0, int) and 0 < t - t0 < 5000:
            e["gap_t"] = t - t0
        e["last_t"] = t
    return far_lines(s, memory, cfg)


def muster_filter(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    if memory is None or not conf(cfg, "muster_on"):
        return
    from planner_core import Proposal, thief_ids
    from planner_holdfast import _inside_ids
    gate.call_rule(s, memory, cfg, proposals, notes)
    if "military" in _d(s.get("_errors")) or not isinstance(_d(s.get("military")).get("squads"), list):
        return                                       # not read this cycle: nothing begins or ends by it
    now = _wall(s)
    ext = getattr(memory, "ext", None)
    e = _d(_d(ext).get("muster"))            # (a quiet cycle writes nothing)
    gap = float(e.get("gap") or 14.0)
    if isinstance(e.get("last"), (int, float)):      # (0.106 fps) by the pace, noted since note_cycle
        gap = paced_age(e["last"] - gap, e["last"])
    book = e.get("m") if isinstance(e.get("m"), dict) else {}
    squads = {q["id"]: q for q in _l(_d(s.get("military")).get("squads"))
              if isinstance(q, dict) and _int(q.get("id")) is not None}
    rows, ins = _rows(s), _inside_ids(s)
    thieves = thief_ids(s)

    def out_now(q):
        return bool(q.get("ai_orders") and _nums(q.get("kill_ids")))

    groups: dict = {}
    for p in proposals:
        a = p.action if isinstance(p.action, dict) else {}
        q = squads.get(a.get("squad_id"))
        ids = _nums(a.get("kill"))
        if (p.rule not in RULES or a.get("type") != "squad_orders" or a.get("clear") or q is None or out_now(q)
                or int(q.get("orders") or 0) > int(q.get("ai_orders") or 0) or not _outdoor(s, ids, rows, ins)
                or all(i in thieves for i in ids)          # a thief runs: whoever is sent goes now
                or _no_sortie(q, [rows[i] for i in ids])):
            continue
        groups.setdefault(RULES[p.rule], []).append((p, q, ids))

    def drop(ps):
        gone = {id(p) for p in ps}
        proposals[:] = [p for p in proposals if id(p) not in gone]

    def stay(p, q, at, pri):
        n = int(q.get("members") or 0) - ready_n(q)
        if at and n > 0 and held_n(q) is not None and conf(cfg, "muster_unarmed_stay"):
            # with the kill order itself (ai-military orders); the action after it finds them staying
            # already, or puts them there where the bridge passes no stay_at
            p.action = dict(p.action, stay_at=dict(at))
            proposals.append(Proposal("muster", {"type": "muster_stay", "squad_id": q["id"], **at},
                                      f"{_name(q)}: {n} without a weapon in hand (or bolts) stay inside", pri))

    ordered = {i for p in proposals for i in march.named(p.action)}
    # (0.109.4) called off by this same cycle: no fight of theirs to join (_joins)
    fled = {i for p in proposals if p.rule == "squad_recall" and isinstance(p.action, dict)
            for i in [p.action.get("squad_id"), *_nums(p.action.get("squads"))]}

    if not groups and not book:
        return
    _book(memory)["m"] = book

    # a lone rule's muster goes on while its target is about (its squad is on the
    # station now, so the rule itself looks for another one)
    for key, r in book.items():
        if r.get("stage") == "gather" and key != "attack" and key not in groups:
            ids = [i for i in _nums(r.get("kill")) if i in rows]
            if (ids and _outdoor(s, ids, rows, ins) and _still_wanted(s, cfg, key, ids, rows)
                    and any(_gathered(memory, squads.get(i), r.get("at")) for i in _nums(r.get("squads")))):
                groups[key] = []

    for key, ps in groups.items():
        r = book.get(key)
        kill = list(dict.fromkeys(i for _p, _q, ids in ps for i in ids))
        mine = [i for i in _nums(_d(r).get("squads")) if _gathered(memory, squads.get(i), _d(r).get("at"))]
        if (key != "attack" and any(may_go(q, cfg) for _p, q, _i in ps)
                and not any(may_go(squads[i], cfg) for i in mine)):
            mine = []                # (0.109.1) the rule found a squad that is ready: not held back by one that isn't
        if key != "attack" and _d(r).get("stage") == "gather" and mine:
            # the squads it gathered go, not the other one the rule picked now
            old = [i for i in _nums(r.get("kill")) if i in rows and _outdoor(s, [i], rows, ins)
                   and _still_wanted(s, cfg, key, [i], rows)]
            kill = list(dict.fromkeys(old + kill))
            drop([p for p, _q, _i in ps])
            ps = []
            for i in mine:
                p = Proposal(str(r.get("rule") or key), {"type": "squad_orders", "squad_id": i, "kill": kill[:10]},
                             str(r.get("why") or "enemies outside"), int(r.get("pri") or 0))
                proposals.append(p)
                ps.append((p, squads[i], kill))
        rs = [rows[i] for i in kill]
        # (0.111) just inside the gate they come to; the unarmed of those who go stay deep inside, not in the way in
        at_gate = gate.gate_spot(s, memory, cfg, rs)
        deep = _spot(s, memory, cfg, proposals) if at_gate or gate.conf(cfg, "muster_gate_on") else None
        at = _d(r).get("at") or at_gate or deep or _spot(s, memory, cfg, proposals)
        # (0.107.2) a squad crosses the map in about a day: no longer than that
        limit = (hold_s(conf(cfg, "muster_hurry_s"), s, days=1, cycles=0).paced if _hurry(rs, cfg)
                 else hold_s(conf(cfg, "muster_limit_s"), s, days=1.5, cycles=0).paced)
        # an animal at grips with a dwarf, and one squad that beats it: it runs to him now
        rescue = key != "attack" and any(t.get("attacking") for t in rs) and not any(t.get("great_danger") for t in rs)
        go = (not at or rescue or _small(rs, cfg) or _were_at_grips(s, rs, cfg) or _close(rs, at, float(conf(cfg, "muster_near_tiles")))
              or (isinstance(r, dict) and r.get("stage") == "out"))
        names = ", ".join(sorted({str(t.get("name") or "?") for t in rs}))[:60]
        qs = [q for _p, q, _i in ps]
        why = "close, weak or on a dwarf: no waiting" if at else "no spot inside known to gather at"
        if not go and key == "attack" and any(may_go(q, cfg) for q in qs):
            plain, most = gate.timing(s, memory, cfg, rs, [q for q in qs if may_go(q, cfg)], gap, _hurry(rs, cfg))
            if plain:
                go, why = True, plain
            elif most is not None:
                # no longer than their walk to the gate; at even odds one look long at least: they go together or stay
                limit = min(limit, max(most, 1.5 * gap))
        if (not go and key == "attack" and not isinstance(r, dict) and any(may_go(q, cfg) for q in qs)
                and _joins([q for i, q in squads.items() if i not in fled], rs, cfg)):
            go, why = True, "after the squads already out: no waiting"
        if not go:
            if not isinstance(r, dict):
                if gap > limit:
                    go, why = True, f"a cycle takes {gap:.0f} s: no waiting"
                else:
                    r = book[key] = {"t": now, "at": at, "limit": limit, "stage": "gather", "squads": [],
                                     "why": ps[0][0].reason[:160], "rule": ps[0][0].rule, "pri": ps[0][0].priority}
            else:
                r["limit"] = min(float(r.get("limit") or limit), limit)
                age = paced_age(float(r.get("t") or 0), now)
                if age < 0 or age + gap > r["limit"]:
                    go, why = True, f"{max(0, age):.0f} s of at most {r['limit']:.0f} s waited"
                elif _there(s, qs, cfg, at):
                    go, why = True, "they stand together"
        able = [(p, q) for p, q, _i in ps if may_go(q, cfg)]
        left = [(p, q) for p, q, _i in ps if not may_go(q, cfg)]
        if isinstance(r, dict):
            r.pop("miss", None)
            r["kill"] = kill[:10]
        if go:
            if not able and key != "attack" and not isinstance(r, dict):
                # the one squad its rule picked holds too few weapons: another free one that does
                from planner_birds import stand_in       # (0.109.1) recruits are no stand-in at birds
                alt = stand_in(s, [q for q in squads.values() if may_go(q, cfg) and not q.get("ai_orders")
                                   and not q.get("orders") and q["id"] not in ordered], rs, cfg, memory)
                if alt is not None and left:
                    p = left[0][0]
                    p.action = dict(p.action, squad_id=alt["id"])
                    p.reason += f" ({_name(alt)} goes: {_name(left[0][1])} holds {ready_n(left[0][1])} weapons)"
                    able, left = [(p, alt)], []
            drop([p for p, _q in left])
            for p, q in able:
                p.reason += f" ({ready_n(q)} of {q.get('members')} armed; {why})"
                stay(p, q, deep or at, p.priority)
                march.note_went(_book(memory), q, ready_n(q) if p.action.get("stay_at") else int(q.get("members") or 0))
            if key == "attack":
                from planner_war_hold import _ratio
                march.danger_first(s, cfg, able, [q for q in squads.values() if out_now(q) and set(kill) & set(_nums(q.get("kill_ids")))],
                                   bool(able) and _ratio(s, memory, rs, [held_view(able[0][1])]) >= conf(cfg, "muster_plain_ratio"))
                if not (rescue or _small(rs, cfg) or _were_at_grips(s, rs, cfg)):
                    march.march_rule(s, cfg, able, at_gate, proposals)
            if left:
                notes.append(f"{names}: {', '.join(_name(q) for _p, q in left)[:80]} stay in (fewer than "
                             f"{cfg.get('min_squad_to_fight', 3)} soldiers with a weapon in hand, or bolts)")
            if isinstance(r, dict):
                # (0.111) and those kept back before, standing there still: not sent home by who joins later
                r["squads"] = sorted({q["id"] for _p, q in left if _xyz(q.get("stationed")) == at}
                                     | {i for i in _nums(r.get("squads")) if _gathered(memory, squads.get(i), at)
                                        and i not in {q["id"] for _p, q in able}})
                if able:
                    r["stage"], r["t_out"] = "out", now
                    sent = _d(r.get("sent"))
                    for p, q in able:
                        sent[str(q["id"])] = ready_n(q) if p.action.get("stay_at") else int(q.get("members") or 0)
                    r["sent"] = sent
                else:
                    # nobody holds enough weapons: they stay at the spot and pick up their gear there
                    r["squads"] = [q["id"] for _p, q in left]
            if able or not at:
                continue
            if not isinstance(r, dict):
                continue
        # to the spot: the soldiers pick up their gear and stand together there
        send = [(p, q) for p, q, _i in ps]
        if go:                                   # (dropped above) the ones not on the spot yet
            proposals.extend(p for p, _q in send)
        there = []
        for p, q in send:
            if _xyz(q.get("stationed")) == at:
                there.append(p)
                continue
            p.rule = "squad_attack"
            p.action = {"type": "squad_station", "squad_id": q["id"], **at, "what": MUSTER_WHAT}
            p.reason = (f"{names} outside: {_name(q)} gathers inside at x{at['x']} y{at['y']} z{at['z']} first, "
                        f"then the squads go together (at most {r['limit']:.0f} s)")
        drop(there)
        r["squads"] = sorted({q["id"] for _p, q in send} | (set(_nums(r.get("squads"))) if key != "attack" else set()))
        notes.append(f"{names} outside: {len(send)} squad(s) gather at x{at['x']} y{at['y']} z{at['z']} "
                     f"({sum(ready_n(q) for _p, q in send)} soldiers armed)")

    # over: nobody wants the fight any more
    ordered = {i for p in proposals for i in march.named(p.action)}
    for key in [k for k in book if k not in groups]:
        r = book[key]
        want = set(_nums(r.get("kill")))
        if r.get("stage") == "out" and any(want & (set(_nums(q.get("kill_ids"))) - set(_nums(q.get("kill_dead")))
                                                   - set(_nums(q.get("kill_spared")))) for q in squads.values()):
            r.pop("miss", None)
            continue
        miss = r.setdefault("miss", now)
        if 0 <= paced_age(miss, now) < float(conf(cfg, "muster_off_s")):
            continue
        others = {i for k, o in book.items() if k != key for i in _nums(_d(o).get("squads"))}
        for i in _nums(r.get("squads")):
            q = squads.get(i)
            if i not in ordered and i not in others and _gathered(memory, q, _d(r.get("at"))):
                proposals.append(Proposal("squad_recall", {"type": "squad_orders", "squad_id": i, "clear": True},
                                          f"the fight outside is off: {_name(q)} leaves the gathering spot", 1))
        del book[key]
