"""(0.109.4) An army that came to talk waits at the map's edge: told, and at poor odds left alone.

24 Dec 2026 (bench scn-20261224195001-fe81): 49 invaders "seeking a parley" stood 14 days, none within
135 tiles of a gate. The AI knew nothing of it: kill orders within seconds, and for a fort too weak the
all-out attack after `siege_wait_max_days` (4) at 0.25x (gone since 0.109.5: planner_siege_hold). The owner's word (24 Dec): say who they are and
what they want, never answer, never give an artifact away; at poor odds the squads stay in, eat, drink
and rest; at good odds they attack as before.

Read from the bridge's `parley` section (lua/ai-feat-parley.lua: DF's flag want_parley). Not read, or
the flag gone: no parley, every rule as before.

  odds   every squad able to fight, together, against the whole army (planner_matchup, as the rules
         judge). The rules' own number is of the smallest party that reaches 1x, so it reads 1.0-1.2x
         whatever the fort holds. The three sieges of 24 Dec: 1.0-1.2x by the rules, about 1.5x so, and
         41-47 killed for 0-2 dead: at `parley_go_ratio` (1.25) all three still go.
  hold   below parley_go_ratio. Once let go, again only under `parley_hold_ratio` (1.0), and neither
         turn sooner than `parley_turn_days` (1) after the last.
         While they still walk in (parley_come_days) the army is as big as DF says it set out: 24 Dec, 16 of
         49 stood there at the announcement, and a weak fort would have gone at those 16.
  over   at once, every rule as before: the flag drops; the petition's end has passed, the demand was refused,
         or DF no longer marks one of them as waiting (each where it was read: the flag may outlive them); an invader within alarm_far_off_tiles (35) of a
         dwarf (indoors or out), or at a caravan, or in the fort, or his distance unread; a citizen
         killed by one of them in the last day; a squad out on them (nobody is called back); the shelter short of drink
         or food (planner_matchup.all_out but for its count of days). Held again only with all of them
         `alarm_far_tiles` (45) away and parley_turn_days after.
         The all-out attack's wait (siege_wait_max_days) counts from the end of the hold, not from the
         day the army came: a fort too weak holds its gate first, as on any siege's first day.

While it holds: no NEW kill order at that army and no archers posted for its sake alone (parley_filter);
other enemies are fought as ever. The muster lets the squads off its spot by itself. Alarm, gates and
work outside are left as they are; the food and drink work under the roof is let into the shelter at
once instead of after three days (f_alarm.work_rule).

drink_rule (parley_drink_on) is wider than a parley: with an enemy in reach the general recall
(planner_squad_owner.recall_rule) never runs, so a squad standing at the muster's spot, a gate or the
archers' post was let off by nobody: soldiers at 37,000 thirst in that run. One squad at a time goes
to drink, with no enemy near, one behind a gate that can't reach anybody yet too.
(The bridge reports a squad on a station, the muster's too, as `sheltering`: the shelter's own rule lets those off,
planner_army._shelter_squads_rule. In a game this rule is the gates' and the archers'.)

State: memory.ext["parley"] = {a: {army id: {t, n, name, go, turn, hold, off, why, far, end, waited}}, d: {squad id: tick}, out}."""

from __future__ import annotations

from digest import _d, _l, game_text
from planner_core import PLANNER_CONFIG, TICKS_PER_DAY, Proposal, abs_tick
from planner_core_rules import NEEDS_YOU
from util import is_int as _int, is_num as _num

CONFIG = {
    "parley_on": True,
    "parley_go_ratio": 1.25,       # the owner, 28 Dec: "wait for 1.25": from here on squads leave the gate, by every rule (planner_matchup.go_bar)...
    "parley_hold_ratio": 1.0,      # ...and, once let go, stay in again only under this
    "parley_turn_days": 1,         # ...neither sooner than this after the last turn
    "parley_come_days": 3,         # this long after they are first seen the whole army counts, on the map or not
    "parley_drink_on": True,       # a squad at a post, thirsty or hungry, goes to drink with enemies in reach but far
    "parley_drink_days": 2,        # ...the next one no later than this after it
}


def _conf(cfg, k):
    v = cfg.get(k) if isinstance(cfg, dict) else None
    if v is None:
        v = CONFIG[k] if k in CONFIG else PLANNER_CONFIG[k]
    return v


def _book(memory) -> dict:
    return _d(_d(getattr(memory, "ext", None)).get("parley")) if memory is not None else {}


def armies(s: dict) -> list:
    """The armies that ask for a parley ([]: none, or not read)."""
    p = s.get("parley")
    if "parley" in _d(s.get("_errors")) or not isinstance(p, dict) or p.get("ok") is not True:
        return []
    return [a for a in _l(p.get("armies")) if isinstance(a, dict) and _int(a.get("id")) and _ids(a)]


def _ids(a: dict) -> set:
    return {i for i in _l(a.get("ids")) if _int(i)}


def _squads(s: dict) -> list:
    return [q for q in _l(_d(s.get("military")).get("squads")) if isinstance(q, dict) and q.get("id") is not None]


def odds(s: dict, memory, cfg: dict, rows: list):
    """Every squad able to fight, together, against these (None: their strength isn't known)."""
    from planner_core import can_fight
    from planner_holdfast import _fit, _players, _ratio
    from planner_muster import held_view
    if "military" in _d(s.get("_errors")) or not isinstance(_d(s.get("military")).get("squads"), list):
        return None
    qs = [q for q in _squads(s) if can_fight(q, cfg) and not _players(q)]
    if any(not _num(_d(q.get("power")).get("power")) for q in qs):
        return None
    return _ratio(rows, _fit(rows, [held_view(q) for q in qs]), memory)


def _ended(a: dict, r: dict, now: int) -> str:
    """DF's flag still stands, and yet they wait no longer ("" if nothing says so)."""
    if _int(a.get("until_")) and a["until_"] > 0:
        r["end"] = a["until_"]                   # (kept: the petition is gone from DF's list once it has run out)
    if _int(a.get("waits")) and a["waits"] > 0:
        r["waited"] = True
    if a.get("refused") is True:
        return "their demand was refused"
    if _int(r.get("end")) and now > r["end"]:
        return "the petition has run out"
    return "they no longer wait for an answer" if r.get("waited") and a.get("waits") == 0 else ""


def _killed(memory, ids: set, now: int) -> bool:
    """One of them killed a citizen in the last day. By the book kept BEFORE note_cycle (planner_fliers.note_kills):
    live_killers' is written after it, and a cycle is often more than its one day (24 Dec: 21 cycles in 24 days)."""
    from planner_fliers import killed_at
    return any(t is not None and 0 <= now - t < TICKS_PER_DAY for t in (killed_at(memory, i) for i in ids))


def _army_size(a: dict, r: dict | None, now: int, cfg: dict) -> int:
    """How many to weigh: those alive on the map (the report's rows may leave some out), all who set out while they walk in."""
    n = a["n"] if _int(a.get("n")) else len(_ids(a))
    walk = r is None or now - r["t"] < _conf(cfg, "parley_come_days") * TICKS_PER_DAY
    return max(n, a["size"]) if walk and _int(a.get("size")) else n


def _trouble(s: dict, memory, cfg: dict, a: dict, rows: list, far: bool) -> str:
    """Why every rule is as it was, parley or not ("" if they only stand and wait)."""
    from planner_killer_hold import live_killers
    from planner_matchup import all_out
    from planner_siege_watch import invaders
    ids = _ids(a)
    if any(ids & set(_l(q.get("kill_ids"))) for q in _squads(s)):
        return "a squad is out on them"
    inside = set(_l(_d(s.get("entrances")).get("intruders_inside")))
    lim = _conf(cfg, "alarm_far_off_tiles" if far else "alarm_far_tiles")
    seen = {t.get("id"): t for t in invaders(s) + rows}
    for t in seen.values():
        d = t.get("distance_to_nearest_dwarf")
        if t.get("in_fort") is True or t.get("id") in inside:
            return "an invader is in the fort"
        if t.get("attacking") or not _num(d) or d <= lim:
            return f"an invader is within {lim} tiles of a dwarf" if _num(d) else "how near they are isn't known"
    if ids & {t.get("id") for t in _l(_d(s.get("field_watch")).get("caravan")) if isinstance(t, dict)}:
        return "they are at a caravan"
    if ids & {t.get("id") for t in live_killers(s, memory)} or _killed(memory, ids, abs_tick(s)):
        return "one of them killed a citizen"
    return all_out(s, memory, dict(cfg, siege_wait_max_days=10 ** 6))


def _who(r: dict) -> str:
    return f"an army of {r.get('name') or 'an unknown people'} ({r.get('n')} invaders)"


def _wants(s: dict, a: dict) -> str:
    """What they want in words: the artifact DF has written down, else those in the fort their people claim."""
    d = _d(a.get("demand"))
    if d:
        return f"they want {d.get('name') or 'an artifact of the fort (its name could not be read)'}"
    mine = [game_text(r.get("name") or "one without a name", 40) for r in _l(_d(s.get("artifacts")).get("artifacts"))
            if isinstance(r, dict) and a.get("name") and a["name"] in _l(r.get("claimed_by"))]
    if mine:
        return (f"most likely for {', '.join(mine[:3])}" + (f" or {len(mine) - 3} more" if len(mine) > 3 else "")
                + ", which their people claim")
    return "which artifact they want can't be read"


def _until(a: dict) -> str:
    from saga import when
    u = a.get("until_")
    return f"the petition runs until {when(u)['date']}" if _int(u) and u > 0 else "how long they wait isn't known"


def _say(e: dict, what: str, text: str) -> None:
    e["out"] = (_l(e.get("out")) + [{"kind": "parley", "what": what, "text": text}])[-6:]


def note_cycle(s: dict, memory, cfg: dict) -> list | None:
    """Before planning: who asks, whether the squads wait, and what is told."""
    now = abs_tick(s)
    if memory is None or not _int(now):
        return None
    here = armies(s)
    if not here and not _book(memory):
        return None
    if not isinstance(getattr(memory, "ext", None), dict):
        memory.ext = {}
    e = memory.ext["parley"] = _book(memory)
    book = {k: r for k, r in _d(e.get("a")).items() if isinstance(r, dict) and _int(r.get("t")) and r["t"] <= now}
    e["a"], notes = book, []
    read = "parley" not in _d(s.get("_errors")) and _d(s.get("parley")).get("ok") is True
    for k in [k for k in book if k not in {str(a["id"]) for a in here}]:
        if read:
            _say(e, "over", f"{_who(book[k])} no longer asks for a parley, after "
                 f"{(now - book[k]['t']) / TICKS_PER_DAY:.1f} days: every rule as usual")
            del book[k]
        else:
            book[k].update(hold=False, near=True)
    by = {t.get("id"): t for t in _l(_d(s.get("others_on_map")).get("threats")) if isinstance(t, dict)}
    turn = _conf(cfg, "parley_turn_days") * TICKS_PER_DAY
    for a in here:
        r = book.get(str(a["id"]))
        new = r is None
        if new:
            r = book[str(a["id"])] = {"t": now, "far": True}
        r["n"], r["name"] = a.get("n") if _int(a.get("n")) else len(_ids(a)), a.get("name")
        said = f"{_who(r)} asks for a parley: {_wants(s, a)}; {_until(a)}"
        if new:
            _say(e, "asks", f"{said}. The AI does not answer and gives nothing away")
        rows = [by[i] for i in sorted(_ids(a)) if i in by]
        was = bool(r.get("hold"))
        bad = _ended(a, r, now) or (_trouble(s, memory, cfg, a, rows, bool(r.get("far"))) if rows
                                    else "none of them is in the report")
        r["near"] = bool(bad)
        if bad:
            r.update(hold=False, far=False, off=now, why=bad)
        elif not r.get("far") and now - r.get("off", 0) < turn:
            r["hold"] = False                    # quiet again only a moment ago
        else:
            r["far"] = True
            # (two armies at once: against both, whichever is gone at the other is about too)
            them = [by[i] for i in sorted(set().union(*(_ids(b) for b in here))) if i in by]
            x = odds(s, memory, cfg, them)
            if x is not None:
                x *= len(them) / max(len(them), sum(_army_size(b, book.get(str(b["id"])), now, cfg) for b in here))
            if x is None:
                r.update(hold=False, why="the squads' strength isn't known")
            else:
                go, fresh = r.get("go"), not _int(r.get("turn")) or now - r["turn"] >= turn
                if go is None or (fresh and (x >= _conf(cfg, "parley_go_ratio") if not go else x < _conf(cfg, "parley_hold_ratio"))):
                    r["go"], r["turn"] = (x >= _conf(cfg, "parley_go_ratio")) if go is None else not go, now
                r["hold"] = not r["go"]
                r["why"] = (f"every squad together {x:.1f}x of them, " + (
                    f"{_conf(cfg, 'parley_go_ratio'):g}x wanted: the squads stay in, eat, drink and rest" if r["hold"]
                    else "enough: they are attacked as any siege"))
        if bool(r["hold"]) != was:
            _say(e, "waits" if r["hold"] else "as usual", f"{_who(r)} wants to talk; {r.get('why') or 'as usual'}")
        notes.append(f"{NEEDS_YOU}{said}. The petitions screen answers it, if you want to; the AI never does and gives no "
                     f"artifact away, and nothing waits for you. {r.get('why') or 'Every rule is as usual'}")
    siege = _d(getattr(memory, "holdfast", None)).get("siege")
    if isinstance(siege, dict) and any(r.get("hold") for r in book.values()):
        siege["let_be"] = now                    # (planner_matchup.all_out: the siege's wait begins when this ends)
    return notes


def held(memory, cfg: dict) -> set:
    """The ids of the armies ({army id as text}) the squads leave alone now."""
    return {k for k, r in _d(_book(memory).get("a")).items() if _d(r).get("hold") is True} if _conf(cfg, "parley_on") else set()


def held_ids(s: dict, memory, cfg: dict) -> set:
    h = held(memory, cfg)
    return {i for a in armies(s) if str(a["id"]) in h for i in _ids(a)} if h else set()


def standing(s: dict, memory, cfg: dict) -> bool:
    """An army waits to talk, and there is no trouble with any."""
    book = _d(_book(memory).get("a"))
    here = armies(s) if _conf(cfg, "parley_on") and book else []
    return bool(here) and all(_d(book.get(str(a["id"]))).get("near") is False for a in here)


def parley_filter(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    """No new kill order at an army that waits to talk, none posted for its sake alone. Before the muster."""
    ids = held_ids(s, memory, cfg)
    if not ids:
        return
    from planner_gates import gate_invaders
    from planner_siege import beasts_outside
    kept, gone = [], 0
    for p in proposals:
        a = p.action if isinstance(p.action, dict) else {}
        kill = _l(a.get("kill"))
        if a.get("type") == "squad_orders" and not a.get("clear") and ids & set(kill):
            rest = [i for i in kill if i not in ids]
            if not rest:
                gone += 1
                continue
            p.action = dict(a, kill=rest)
        elif p.rule == "archer_post" and not beasts_outside(s) and all(t.get("id") in ids for t in gate_invaders(s)):
            gone += 1
            continue
        kept.append(p)
    proposals[:] = kept
    if gone:
        notes.append(f"an army waits to talk: {gone} squad order(s) at it taken back, they stay in (parley_on)")


def drink_rule(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    """A squad that stands at the muster's spot, a gate or the archers' post, thirsty or hungry, goes to
    drink while enemies are in reach but none is near: one at a time."""
    if not _conf(cfg, "parley_drink_on") or memory is None or {"military", "others_on_map"} & set(_d(s.get("_errors"))):
        return
    dry = [q for q in _squads(s) if _int(q.get("parched")) and q["parched"] > 0]
    old = _d(_book(memory).get("d"))
    if not dry and not old:
        return
    from planner_alarm import reach_near
    from planner_core import reachable_threats, _traits
    from planner_holdfast import _players
    from planner_siege_watch import invaders
    from planner_squad_owner import owners
    now, by = abs_tick(s), {str(q["id"]): q for q in dry}
    out = {k: t for k, t in old.items() if k in by and not by[k].get("ai_orders") and _int(t)
           and 0 <= now - t < _conf(cfg, "parley_drink_days") * TICKS_PER_DAY}
    if not isinstance(getattr(memory, "ext", None), dict):
        memory.ext = {}
    memory.ext["parley"] = dict(_book(memory), d=out)
    reach = reachable_threats(s, _traits(s), cfg)
    if not reach or out or reach_near(s, cfg, reach + [t["id"] for t in invaders(s)]):
        return                       # none in reach: the general recall's; one near, at the shut gate too: they stay
    ordered = {p.action.get("squad_id") for p in proposals if isinstance(p.action, dict)}
    for q in sorted(dry, key=lambda q: -q["parched"]):
        rec = _d(owners(memory).get(str(q["id"])))
        if (not q.get("ai_orders") or _players(q) or _l(q.get("kill_ids")) or q.get("sheltering") or q["id"] in ordered
                or not (q.get("stationed") or q.get("guarding"))
                or not (rec.get("what") in ("muster", "gate") or rec.get("rule") == "archer_post")):
            continue
        proposals.append(Proposal("squad_recall", {"type": "squad_orders", "squad_id": q["id"], "clear": True},
                                  f"{q['parched']} soldier(s) of {q.get('name') or 'the squad'} at their post are thirsty or "
                                  "hungry and no enemy is near: they go to drink, one squad at a time", 1))
        memory.ext["parley"]["d"] = {str(q["id"]): now}
        return


def journal(s: dict, memory) -> list:
    e = _book(memory)
    out = _l(e.pop("out", None)) if e else []
    if e and not e.get("a") and not e.get("d"):
        e.clear()
    return out
