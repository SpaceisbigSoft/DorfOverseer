"""(0.114 onebeast) One or two enemies: enough to win safely, the rest at home.

25 Dec 2026, ev/game4rest: six squads, 51 soldiers, four times at one Minotaur, judged 18 to 20 times as strong. The
military rules send every squad that can fight; only from three enemies on does the matchup (planner_holdfast._many_matchup)
keep a reserve. What the logs of forts A, B, C, F and the staged games say of single enemies:

  * a big one (Minotaur, Cyclops, Ettin, Giantess), whole: 5.0x, 5.7, 5.8, 6.1, 10.5, 13.1, 15.5, 18 to 20x: none of the soldiers
    lost, all with every squad sent. At 3.8x one soldier died. Nothing under 5x is known to be safe, so under it all go, as before.
    An ettin with 43% of its blood gone fell to 1.5x: no rule is made of that;
  * a small one (a giant marmot, skunk, echidna, a swordsman), one squad, 2.6x to 3.5x: nobody lost.

So a party of `muster_enough_big_ratio` / `muster_enough_small_ratio`, never one squad alone at a big one, the nearest first among parties as
small; no soldier counted who holds no weapon. A second wave when those out fall under `muster_enough_wave_share` of that, lose
`muster_enough_wave_dead`, or are too few squads: strong enough by itself, or everybody. Meanwhile the squads at home train, rest, and
against a big one keep the gates (planner_muster_march.guard_rule).

Left alone, every squad as before: a great danger by DF's own word (titan, forgotten beast: A lost 25 at 12x), whatever breathes,
webs or flies, a were, one inside the fort, a citizen; and a thief: he runs, so what beats him doesn't catch him, and
planner_lurkers.party has its own two squads for him (the crossbows, and one that is a match). State: memory.ext["muster"]["enough"] {ids, party, t, big,
dead: those a wave went for, wave: those the party called now is for}."""

from __future__ import annotations

from itertools import combinations

from digest import _d, _l
from util import int_or_none as _int

CONFIG = {
    "muster_enough_on": True,
    "muster_enough_big_ratio": 5.0,        # so many times as strong as a big enemy: the lowest odds at which no soldier was ever lost
    "muster_enough_big_squads": 2,         # and never fewer squads
    "muster_enough_small_ratio": 3.0,      # any other enemy: one squad so strong
    "muster_enough_wave_share": 0.75,      # those out weaker than this much of it: the second wave
    "muster_enough_wave_dead": 2,          # ...or so many of them dead
}
BIG_POWER = 15.0                    # threat_power of an enemy no kind makes big (a goblin 3, a giant marmot 12)


def conf(cfg, k):
    v = cfg.get(k) if isinstance(cfg, dict) else None
    return CONFIG[k] if v is None else v


def big(t: dict) -> bool:
    from planner_military_threats import threat_power
    return bool(set(_l(t.get("kinds"))) - {"Undead"}) or threat_power(t) >= BIG_POWER


def _book(memory) -> dict:
    return _d(_d(getattr(memory, "ext", None)).get("muster"))


def kept_home(memory, ids) -> bool:
    """Squads were kept at home from a big enemy among these: they keep the gates."""
    r = _d(_book(memory).get("enough"))
    return bool(r.get("big") and set(_l(r.get("ids"))) & set(ids))


def _judged_here(s: dict, cfg: dict, key: frozenset, rows: list) -> bool:
    from planner_holdfast import _inside_ids
    from planner_inside_beast import beast_inside
    from planner_matchup import melee_bar
    from planner_military_weres import were_ids
    if not rows or len(rows) != len(key) or len(rows) > int(cfg.get("lone_intruder_max", 2)) or key & (were_ids(s) | _inside_ids(s)):
        return False
    return not any(t.get("great_danger") or t.get("flier") or melee_bar(t) or beast_inside(s, t) for t in rows)


def pick(s: dict, memory, cfg: dict, rows: list, pool: list, bar: float, least: int, before=()) -> list | None:
    """The fewest squads of the pool that reach the bar: those picked last cycle if they still do, else the soonest
    there, else the strongest. None: not even all of them do."""
    from planner_muster import held_view
    from planner_muster_gate import gate_of, squad_ticks
    from planner_war_hold import _ratio
    r = {q["id"]: _ratio(s, memory, rows, [held_view(q)]) for q in pool}

    def good(qs):
        return len(qs) >= least and _ratio(s, memory, rows, [held_view(q) for q in qs]) >= bar
    old = [q for q in pool if q["id"] in set(before)]
    if old and len(old) == len(set(before)) and good(old):
        return old
    e = gate_of(s, memory, rows)
    # (the twelve strongest: enough for any fort, and few enough to try every party)
    pool = sorted(pool, key=lambda q: (-r[q["id"]], q["id"]))[:12]
    way = {q["id"]: (squad_ticks(s, cfg, q, e) if e else None) for q in pool}
    for n in range(least, len(pool) + 1):
        fit = [qs for qs in combinations(pool, n) if good(qs)]
        if fit:
            known = all(v is not None for v in way.values())
            return list(min(fit, key=lambda qs: (max(way[q["id"]] for q in qs) // 270 if known else 0,
                                                 -sum(r[q["id"]] for q in qs), [q["id"] for q in qs])))
    return None


def trim(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    """The kill orders at one or two enemies outside: those who are not needed stay at home."""
    if memory is None or not conf(cfg, "muster_enough_on") or {"military", "others_on_map"} & set(_d(s.get("_errors"))):
        return
    from planner_core import abs_tick, thief_ids
    from planner_holdfast import _kill_set, _target_rows, kill_start
    from planner_muster import _book as own, held_view, may_go
    from planner_war_hold import _ratio
    squads = {q["id"]: q for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict) and _int(q.get("id")) is not None}
    groups: dict = {}
    for p in proposals:
        a = p.action if isinstance(p.action, dict) else {}
        q = squads.get(a.get("squad_id"))
        ids = frozenset(i for i in _l(a.get("kill")) if _int(i) is not None)
        if (p.rule == "squad_attack" and a.get("type") == "squad_orders" and not a.get("clear") and ids and q is not None
                and int(q.get("orders") or 0) <= int(q.get("ai_orders") or 0) and not _kill_set(q) & ids):
            groups.setdefault(ids, []).append((p, q))
    # called back this same cycle: out on nothing
    fled = {i for p in proposals if p.rule == "squad_recall" and isinstance(p.action, dict)
            for i in [p.action.get("squad_id"), *_l(p.action.get("squads"))]}
    was = _d(_book(memory).get("enough"))
    if was and not set(_l(was.get("ids"))) & {_d(t).get("id") for t in _l(_d(s.get("others_on_map")).get("threats"))}:
        own(memory).pop("enough", None)
    thieves = thief_ids(s)
    from planner_lastout import mine as lastout
    for key, ps in groups.items():
        if lastout(memory, key):
            continue                                 # (0.119) out of food or drink: all of them go
        if key <= thieves:
            continue                                 # (the thieves' rule picked them, the muster lets them go at once)
        rows = _target_rows(s, key)
        if not _judged_here(s, cfg, key, rows):
            continue
        large = any(big(t) for t in rows)
        bar = float(conf(cfg, "muster_enough_big_ratio" if large else "muster_enough_small_ratio"))
        least = int(conf(cfg, "muster_enough_big_squads")) if large else 1
        names = ", ".join(sorted({str(t.get("name") or "an enemy") for t in rows}))[:60]
        out = [q for q in squads.values() if q.get("ai_orders") and _kill_set(q) & key and q["id"] not in fled]
        now_x, wave = _ratio(s, memory, rows, [held_view(q) for q in out]) if out else 0.0, ""
        rec = _d(_book(memory).get("enough"))
        if not set(_l(rec.get("ids"))) & key:
            rec = {}
        dead = sent_for = 0
        # (0.114) the wave called for so many dead answers them once a squad of it is out: one that gathers still, or whose
        # orders were refused, is asked for again
        if _int(rec.get("wave")) and set(_l(rec.get("party"))) & {q["id"] for q in out}:
            rec["dead"] = rec.pop("wave")
        if out:
            went = kill_start(memory)
            dead = sum(max(0, (_int(went.get(str(q["id"]))) or 0) - int(q.get("members") or 0)) for q in out)
            sent_for = min(_int(rec.get("dead")) or 0, dead)       # (those a wave went for already call no other)
            if (now_x >= bar * float(conf(cfg, "muster_enough_wave_share")) and len(out) >= least
                    and dead - sent_for < int(conf(cfg, "muster_enough_wave_dead"))):
                if rec.get("dead"):
                    rec["dead"] = sent_for
                gone = {id(p) for p, _q in ps}
                proposals[:] = [p for p in proposals if id(p) not in gone]
                memory.matchup_judged = abs_tick(s)
                notes.append(f"{names}: the {len(out)} squad(s) out are enough ({now_x:.1f}x); {len(ps)} stay ready at home")
                continue
            wave = f"; the second wave: {len(out)} squad(s) out are {now_x:.1f}x" + (f", {dead} dead" if dead else "")
        pool = [q for _p, q in ps if may_go(q, cfg) and not int(q.get("parched") or 0)]
        party = pick(s, memory, cfg, rows, pool, bar, least, _l(rec.get("party")))
        if party is None or len(party) == len(ps):
            own(memory).pop("enough", None)
            if wave:
                for p, _q in ps:
                    p.reason += wave
            continue                                 # all of them, as the rules gave them
        ids = {q["id"] for q in party}
        x = _ratio(s, memory, rows, [held_view(q) for q in party])
        # (the matchup's word on all of them is no longer so)
        notes[:] = [n for n in notes if not (str(n).startswith(names + ": ") and " goes (" in n)]
        drop = {id(p) for p, q in ps if q["id"] not in ids}
        proposals[:] = [p for p in proposals if id(p) not in drop]
        for p, q in ps:
            if q["id"] in ids:
                p.reason += f"; {len(ids)} squad(s) are enough: {x:.1f}x, {bar:g}x wanted{wave}"
        own(memory)["enough"] = {"ids": sorted(key), "party": sorted(ids), "t": abs_tick(s), "big": large, **({"dead": sent_for} if sent_for else {}),
                                 **({"wave": dead} if dead > sent_for else {})}
        memory.matchup_judged = abs_tick(s)          # select() sends none of those kept home in another's place
        notes.append(f"{names}: {', '.join(str(q.get('name') or q['id']) for q in party)} go ({x:.1f}x, {bar:g}x wanted{wave}); "
                     f"{len(drop)} squad(s) stay ready at home")
