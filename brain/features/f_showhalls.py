"""(0.110 6.3) Halls worth visiting (lua/ai-feat-showhalls.lua).

The night of 24 Dec and run200: taverns worth 144, 205 and 741, temples 183-279 in the eighth year. Only the last 20 closed
levels were ever looked at for polish, so no hall of the first three years was; 34 of 53 engraving orders found no smooth rock
(mended in 0.109.2); and one or two free hands stood before 2,900 marked tiles.

  the hall in hand   the best tavern, then temple, then dining hall, then the others: smoothed and engraved before the next.
                     No progress for `showhalls_stall_days`: it rests, the next.
  statues            until a hall is worth `showhalls_value`, beside the hall in hand (0.118 s1: a dining hall with all its rock
                     engraved held the place 28 days, then 35 more, for statues that went to the nobles' rooms, 25 to 45 a piece).
  the crew           two dwarves, three in a fort with 45 workers, do nothing else while its rock is unfinished; none with
                  under `showhalls_min_workers` workers, short food or drink, or an alarm. (0.118) The hall's next tiles go
                  before every other mark, one for each of them (`showhalls_first_on`): DF gives out the nearest, and in
                  game 7 the tavern stood at 67 of 82 for weeks while the mayor's rooms were engraved.
  a crew of one   (0.118 q1, `showhalls_small_on`) the six types' first two years (27 Dec) had 11 to 19 workers from day 250 to 670, so no
                  crew: 71 to 160 tiles marked, not one done in 28 days, and the next hall the same (Merchant city: five turns of eight; two dwarves
                  then did 139 tiles in 8 days). One dwarf, once the hall has not moved for `showhalls_small_days`, from 11 workers in a
                  Monastery to 15 in a War-hold (`small_line`); more food and drink in hand than for two, and beds for nearly all.
                     (0.119) Two dwarves fewer for each hall that rested with nobody at it, down to 11: the War-hold of 28 Dec had 10 to 13
                     workers beside its squads for two years, so ten halls rested untouched and the first was done on 11 Felsite 252.
  smoothing          only the hall's and `showhalls_beside` more tiles stay marked; what was set aside is dropped (f_smooth).
  temples            a temple asked for while the building slots are full: one of two or more temples to every god is given to
                     that god, no digging; else after `showhalls_temple_days` the level is urgent (two places past the slots).

ext: {"untouched": n halls that rested without a crew, "zone", "since", "best", "moved", "tries", "rest": {zone: tick}, "done": {zone: value}, "asked": tick, "say": [],
      "given": {god: [tick, spare temples then]}, "spare": n, "statues_at": {zone: tick}}
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, Proposal, abs_tick, queued, stone_short, young_fort
from util import int_or_none as _int

NAME = "showhalls"
CONFIG = {
    "showhalls_on": True,
    "showhalls_splendid_on": True,
    "showhalls_value": 2000,
    "showhalls_statues": 6,           # in one hall at most
    "showhalls_first_on": True,       # (0.118) the hall's next tiles done before other smoothing
    "showhalls_min_workers": 20,      # grown dwarves outside the squads
    "showhalls_small_on": True,       # (0.118 q1) one dwarf for the hall in a fort with fewer (`small_line`), once it stands still
    "showhalls_small_days": 7,
    "showhalls_beside": 40,
    "showhalls_stall_days": 28,
    "showhalls_rest_days": 112,
    "showhalls_temple_days": 45,
    "showhalls_work_cooldown_ticks": 1200,
    "showhalls_crew_cooldown_ticks": 3 * 1200,
    "showhalls_release_cooldown_ticks": 1200,
    "showhalls_statue_cooldown_ticks": 2 * 1200,
    "showhalls_temple_cooldown_ticks": 14 * 1200,
}
ORDER = ("tavern", "temple", "dining", "guildhall", "library")
HALL_TRAIT = {"temple": "piety", "tavern": "trade", "guildhall": "trade", "dining": "agriculture", "library": "wonder"}
FEW = 3                               # so many tiles left over hold no hall up


def opt(cfg, k):
    v = _d(cfg).get(k)
    return CONFIG[k] if v is None else v


def _n(v) -> int:
    return _int(v) or 0


def halls(s: dict) -> list:
    x = _d(s.get("show_halls"))
    if x.get("error") or "show_halls" in _d(s.get("_errors")):
        return []
    from planner_slider_shows import no_temples          # (0.110, 7.2) Piety -50 and lower
    skip = "temple" if no_temples(s) else None
    return [h for h in _l(x.get("halls")) if isinstance(h, dict) and _int(h.get("zone")) is not None and h.get("kind") != skip]


def rock_left(h: dict) -> int:
    return _n(h.get("rough")) + _n(h.get("plain")) + _n(h.get("waiting"))


def finished(h: dict, cfg: dict) -> bool:
    """Its rock smooth and engraved; what it is worth is told apart (a hall in soil has no rock to work)."""
    return rock_left(h) <= FEW


def worth(h: dict, cfg: dict) -> bool:
    return _n(h.get("value")) >= opt(cfg, "showhalls_value")


def ranked(rows: list) -> list:
    """The best of each kind in ORDER, then the second of each, and so on: those most seen first."""
    by = {k: sorted((h for h in rows if h.get("kind") == k),
                    key=lambda h: (-_n(h.get("value")), -_n(h.get("area")), h["zone"])) for k in ORDER}
    out = []
    for i in range(max((len(v) for v in by.values()), default=0)):
        out += [by[k][i] for k in ORDER if i < len(by[k])]
    return out


def finish_order(s, rows, cfg):
    ordered = ranked(rows)
    if not opt(cfg, "showhalls_splendid_on") or not any(_n(h.get("occupants")) > 0 for h in ordered):
        return ordered
    if not quiet(s) or not fed(s, cfg) or _n(_d(s.get("labor")).get("adults")) < small_line(s):
        return ordered
    from planner_locations import _wish_met

    required = set()
    for w in _l(_d(s.get("petitions")).get("agreed")):
        loc = _wish_met(s, w, cfg) if isinstance(w, dict) else None
        if loc and _n(loc.get("tier")) < (_n(w.get("tier")) or 1):
            required.update(z for z in _l(loc.get("zones")) if type(z) is int)
    traits = _d(_d(s.get("settings")).get("traits"))
    wonder = _n(traits.get("wonder"))

    def score(h):
        if h["zone"] in required:
            return 1, 0, 0
        use = max(0, _n(h.get("occupants")))
        weight = 100 + max(0, _n(traits.get(HALL_TRAIT.get(h["kind"]))))  # a guess for the slider's weight
        return 0, use * weight, _n(h.get("area")) if use and wonder > 0 else 0

    return sorted(ordered, key=score, reverse=True)


def book(memory) -> dict:
    ext = memory.ext if isinstance(getattr(memory, "ext", None), dict) else {}
    return ext.setdefault(NAME, {}) if isinstance(ext, dict) else {}


def in_hand(s: dict, memory) -> dict | None:
    z = book(memory).get("zone")
    return next((h for h in halls(s) if h["zone"] == z), None) if z is not None else None


def tidy_cap(s: dict, ctx, most: int) -> int:
    """(f_smooth) How many smoothing jobs may stand open: the hall's in hand and a few."""
    h = in_hand(s, ctx.memory) if opt(ctx.cfg, "showhalls_on") else None
    return max(opt(ctx.cfg, "showhalls_beside"), _n(h.get("waiting")) + opt(ctx.cfg, "showhalls_beside")) if h else most


def _full(memory, zone, now) -> bool:
    try:
        from planner_core import zone_full_days
    except ImportError:
        from planner_core_refusals import zone_full_days
    return zone_full_days(memory, zone, now) is not None


def statues_wanted(h: dict, memory, cfg: dict, now: int) -> bool:
    return (not worth(h, cfg) and _n(h.get("statues")) < opt(cfg, "showhalls_statues")
            and not _full(memory, h["zone"], now))


def quiet(s: dict) -> bool:
    return s.get("civ_alert") is False and "civ_alert" not in _d(s.get("_errors"))


def fed(s: dict, cfg: dict, crew: bool = False) -> bool:
    from dig_keepers import FED
    from dig_keepers import fed as enough
    try:
        return enough(s, cfg, 1.0 if crew else FED)
    except KeyError:
        return True


def crew_wanted(s: dict, cfg: dict, crew: int = 0, still: int = 0, untouched: int = 0) -> int:
    """crew: so many stand already: they stay down to the urgent line itself, as the digging crew's. still: days without a tile done."""
    w, least = _n(_d(s.get("labor")).get("adults")), opt(cfg, "showhalls_min_workers")
    if not quiet(s):
        return 0
    if w >= least:
        return (3 if w >= 45 else 2) if fed(s, cfg, bool(crew)) else 0
    return 1 if opt(cfg, "showhalls_small_on") and _small(s, cfg, w, crew, still, untouched) else 0


SMALL_FED, SMALL_KEPT = 2.0, 1.5      # times the urgent line of drink and meals: to begin, to stay (one of twelve is a cook's or a hauler's day)


SMALL_LEAST = 11                      # (0.119) nor under the Monastery's own line, however many halls rested


def small_line(s: dict, untouched: int = 0) -> int:
    """Workers from which one is given to the hall: 11 where leisure and the gods count (Monastery), 12 Merchant city, 13 Garden fort,
    14 Hermit hold and Deep mine, 15 War-hold."""
    from planner_fort_type import ease
    line = round(16 - 5 * ease(s))
    return max(min(line, SMALL_LEAST), line - 2 * untouched)


def _small(s: dict, cfg: dict, w: int, crew: int, still: int, untouched: int = 0) -> bool:
    from dig_keepers import fed as enough
    if w < small_line(s, untouched) - (1 if crew else 0) or not (crew or still >= opt(cfg, "showhalls_small_days")):
        return False
    try:
        if not enough(s, cfg, SMALL_KEPT if crew else SMALL_FED):
            return False
    except KeyError:
        return False
    x = _d(s.get("homes"))
    adults, bare = _int(x.get("adults")), _int(x.get("adults_roomless"))
    if x.get("error") or "homes" in _d(s.get("_errors")) or not adults or bare is None:
        return bool(crew)                               # (unread: nobody is taken, nobody sent home)
    return bare * (3 if crew else 5) <= adults          # beds first: a fifth without a room to begin, a third to stay


def note(s: dict, memory, cfg) -> list:
    """Which hall is in hand, from the report alone: done, stalled, gone, or the next one taken up."""
    b, rows, now = book(memory), halls(s), abs_tick(s)
    if not rows or not isinstance(now, int):
        return []
    out, say = [], b.setdefault("say", [])
    rest, done = b.setdefault("rest", {}), b.setdefault("done", {})
    for z, t in list(rest.items()):
        if not isinstance(t, int) or now >= t or t - now > opt(cfg, "showhalls_rest_days") * TICKS_PER_DAY:
            del rest[z]
    live = {str(h["zone"]) for h in rows}
    if not _n(_d(s.get("show_halls")).get("unread")):
        for z in [z for z in done if z not in live]:
            del done[z]
    h = in_hand(s, memory)
    if b.get("zone") is not None and h is None:
        b.pop("zone")                                   # its zone is gone, or nobody's any more
    if h is not None:
        so_far = _n(h.get("smooth")) + _n(h.get("engraved")) + 5 * _n(h.get("statues"))
        # (an alarm is no stall; a clock gone back begins anew; 0.118: nor a fort young again, where nothing is asked: a War-hold's
        # tavern and temple, game 7, rested 112 days each after 28 in which no statue and no tile was ever asked for)
        if so_far > _n(b.get("best")) or not quiet(s) or young_fort(s, cfg) or not isinstance(b.get("moved"), int) or now < b["moved"]:
            if so_far > _n(b.get("best")):
                b["tries"] = {}                         # (0.118 s1: the orders that count are those nothing came of)
            b["best"], b["moved"] = max(so_far, _n(b.get("best"))), now
        what = None
        if finished(h, cfg):                            # (its statues: `statue_rule`)
            done[str(h["zone"])] = _n(h.get("value"))
            what = "finished"
        elif now - b["moved"] >= opt(cfg, "showhalls_stall_days") * TICKS_PER_DAY:
            rest[str(h["zone"])] = now + opt(cfg, "showhalls_rest_days") * TICKS_PER_DAY
            what = "rests"
            if not _l(_d(s.get("show_halls")).get("crew")):
                b["untouched"] = min(9, _n(b.get("untouched")) + 1)
        if what:
            say.append({"what": what, "zone": h["zone"], "hall": h.get("kind"), "value": h.get("value"),
                        "smooth": h.get("smooth"), "tiles": h.get("tiles"), "engraved": h.get("engraved"),
                        "to_engrave": h.get("to_engrave"), "statues": h.get("statues"),
                        "days": round((now - _n(b.get("since"))) / TICKS_PER_DAY)})
            out.append(f"halls: the {h.get('kind')} (zone {h['zone']}) " + (
                f"is finished, worth {h.get('value')}" if what == "finished" else
                f"has not moved on in {opt(cfg, 'showhalls_stall_days')} days ({rock_left(h)} tiles left): the next one first"))
            b.pop("zone")
    b["say"] = say[-6:]
    if b.get("zone") is None and not young_fort(s, cfg):
        for h in finish_order(s, rows, cfg):
            if str(h["zone"]) in rest or finished(h, cfg):
                continue
            b.update(zone=h["zone"], since=now, moved=now, tries={},
                     best=_n(h.get("smooth")) + _n(h.get("engraved")) + 5 * _n(h.get("statues")))
            break
    return out


def _read_since(h: dict, tick, now: int) -> bool:
    """The hall was read after the last statue was set there (a hall not in the bridge's hand: every 7 days only)."""
    return not isinstance(tick, int) or now < tick or now - (_n(h.get("days")) + 1) * TICKS_PER_DAY >= tick


def statue_rule(s, ctx, proposals) -> None:
    """(0.118 s1) One statue at a time for the best hall whose rock is done, whichever hall is in hand."""
    cfg, now, at = ctx.cfg, abs_tick(s), _d(book(ctx.memory).get("statues_at"))
    h = next((h for h in ranked(halls(s)) if finished(h, cfg) and statues_wanted(h, ctx.memory, cfg, now)
              and not _n(h.get("statues_pending")) and _read_since(h, at.get(str(h["zone"])), now)), None)
    if h is None:
        return
    if _n(_d(s.get("supplies")).get("statues")) > 0:
        proposals.append(Proposal("showhalls_statue", {"type": "place_in_zone", "zone_id": h["zone"], "what": "statue"},
                                  f"the {h['kind']} is worth {_n(h.get('value'))} of {opt(cfg, 'showhalls_value')}: a statue", 5))
    elif not queued(s, {"stone_statue"}) and not stone_short(s, 10):
        proposals.append(Proposal("showhalls_statue", {"type": "work_order", "recipe": "stone_statue", "amount": 3},
                                  f"the {h['kind']} is worth {_n(h.get('value'))} of {opt(cfg, 'showhalls_value')}: statues for it", 6, True))


def work_rule(s, ctx, proposals, notes) -> None:
    x, cfg = _d(s.get("show_halls")), ctx.cfg
    h, crew = in_hand(s, ctx.memory), _l(x.get("crew"))
    moved = _int(book(ctx.memory).get("moved"))
    still = (abs_tick(s) - moved) // TICKS_PER_DAY if h and moved is not None else 0
    want = crew_wanted(s, cfg, len(crew), still, _n(book(ctx.memory).get("untouched"))) if h and rock_left(h) > FEW else 0
    from dig_keepers import stocks_read
    # (one report without the stocks sends nobody home; nor is the crew asked for again: its week runs out by itself)
    unread = bool(crew) and want == 0 and h is not None and rock_left(h) > FEW and quiet(s) and not stocks_read(s)
    if want == 0 and not unread and (crew or (h is None and x.get("at") is not None)):
        proposals.append(Proposal("showhalls_release", {"type": "hall_crew", "want": 0, "done": h is None},
                                  "the finishing crew goes back to all its work" if crew else "no hall is in hand any more", 4))
    if young_fort(s, cfg) or not quiet(s):
        return
    statue_rule(s, ctx, proposals)
    if not h:
        return
    if want:                                            # (asked every third day: it binds them for a week)
        proposals.append(Proposal("showhalls_crew", {"type": "hall_crew", "want": want, "days": 7, "zone_id": h["zone"], **({"first": True} if opt(cfg, "showhalls_first_on") else {})},
                                  f"{want} dwar{'f keeps' if want == 1 else 'ves keep'} to finishing the {h['kind']} (zone {h['zone']}): {_n(h.get('smooth'))} of "
                                  f"{_n(h.get('tiles'))} tiles smooth, {_n(h.get('engraved'))} of {_n(h.get('to_engrave'))} engraved", 5))
    tries = book(ctx.memory).setdefault("tries", {})
    rough, plain, waiting = (_n(h.get(k)) for k in ("rough", "plain", "waiting"))
    late = abs_tick(s) - _n(book(ctx.memory).get("moved")) >= 14 * TICKS_PER_DAY
    step = None
    if rough and _n(tries.get("smooth")) < 4:
        step, n = "smooth", rough
    elif plain and _n(tries.get("engrave")) < 6 and (waiting <= max(FEW, _n(h.get("tiles")) // 10) or late):
        step, n = "engrave", plain                      # smooth first, but for the last tenth (0.118 s1) or what nobody gets to
    # (0.118: the bridge reads the hall in hand each day, another each week, and knows of this one only by hall_work, which
    # reads it anew: the crew stood up to five days without a mark at each change of hall)
    if step and (_n(h.get("days")) <= 1 or x.get("at") != h["zone"]):
        action = {"type": "hall_work", "zone_id": h["zone"], "step": step}
        if step == "engrave" and opt(cfg, "showhalls_splendid_on"):
            action["quiet_engrave"] = True
        proposals.append(Proposal("showhalls_work", action,
                                  f"the {h['kind']} (zone {h['zone']}, worth {_n(h.get('value'))} of {opt(cfg, 'showhalls_value')}) is the "
                                  f"hall in hand: {step} {n} tiles", 5))


def polish_filter(s, ctx, proposals, notes) -> None:
    """One hall at a time: no other level is polished beside it (0.118: but while the fort is young again nothing is asked for it)."""
    if in_hand(s, ctx.memory) and not young_fort(s, ctx.cfg):
        proposals[:] = [p for p in proposals if p.action.get("type") != "polish"]


# --- temples --------------------------------------------------------------------------------

def spare_temples(s: dict) -> int:
    """Temples to every god past the one that stays so."""
    if "locations" in _d(s.get("_errors")):
        return 0
    return max(0, sum(1 for e in _l(_d(s.get("locations")).get("list")) if isinstance(e, dict) and e.get("type") == "TEMPLE"
                      and e.get("any_deity") and not e.get("inactive")) - 1)


def slots_full(s: dict, action: dict, cfg: dict) -> bool:
    import planner_slots
    n = planner_slots._counted(s)
    room = planner_slots._room(s, action, cfg) if n is not None else None      # (it wants a cap that can be read)
    return room is not None and n >= room


def _god(w: dict) -> dict:
    return {k: w[k] for k in ("religion", "deity_hf") if _int(w.get(k)) is not None and (k == "religion" or w.get("religion") is None)}


def _refused(b: dict, god: dict, spare: int, now: int) -> bool:
    """This god was given a temple before, or refused one, and as many spare ones stand as then: not asked again for long."""
    b["spare"] = spare
    was = _l(_d(b.get("given")).get(_key(god)))
    return len(was) == 2 and was[1] == spare and 0 <= now - was[0] < 112 * TICKS_PER_DAY


def _key(a: dict) -> str:
    return f"r{a['religion']}" if a.get("religion") is not None else f"g{a.get('deity_hf')}"


def temple_rule(s, ctx, proposals, notes) -> None:
    b, cfg, now = book(ctx.memory), ctx.cfg, abs_tick(s)
    asked = next((p for p in proposals if p.action.get("type") == "start_project" and p.action.get("kind") == "temple"), None)
    spare = spare_temples(s)
    if asked is not None and slots_full(s, asked.action, cfg):
        god = _god(asked.action)
        if god and spare and not _refused(b, god, spare, now):
            asked.rule, asked.action = "showhalls_temple", dict(god, type="dedicate_spare")
            asked.reason += " (the building slots are full: one of the temples to every god is given to it)"
            return
        if not isinstance(b.get("asked"), int) or now < b["asked"] or now - _n(b.get("asked_last")) > 56 * TICKS_PER_DAY:
            b["asked"] = now
        b["asked_last"] = now
        if now - b["asked"] >= opt(cfg, "showhalls_temple_days") * TICKS_PER_DAY and not asked.action.get("urgent"):
            asked.action = dict(asked.action, urgent=True)
            asked.reason += f" (asked for {round((now - b['asked']) / TICKS_PER_DAY)} days: ahead of the slots)"
        return
    if asked is not None:
        b.pop("asked", None)
        return
    if not spare:
        return
    from planner_locations import _wish_met, _wish_words
    for w in _l(_d(s.get("petitions")).get("agreed")):
        if isinstance(w, dict) and w.get("loc") == "TEMPLE" and _god(w) and not _wish_met(s, w, cfg) \
                and not _refused(b, _god(w), spare, now):
            proposals.append(Proposal("showhalls_temple", dict(_god(w), type="dedicate_spare"),
                                      f"the fort agreed to {_wish_words(w)}: one of its temples to every god is given to it", 5))
            return


def _record(action, reply, memory, now) -> None:
    b = book(memory)
    if action.get("type") == "dedicate_spare" and not action.get("dry_run") and reply.get("dry_run") is not True:
        b.setdefault("given", {})[_key(action)] = [now, _n(b.get("spare"))]
    if action.get("type") == "place_in_zone" and action.get("what") == "statue" and _int(action.get("zone_id")) is not None and reply.get("ok") is True and not action.get("dry_run"):
        b["statues_at"] = {**{z: t for z, t in _d(b.get("statues_at")).items() if _n(t) > now - 28 * TICKS_PER_DAY}, str(action["zone_id"]): now}
    if action.get("type") != "hall_work" or action.get("dry_run") or reply.get("waiting") is True:
        return
    tries = book(memory).setdefault("tries", {})
    # (one that took nothing: not asked over and over)
    tries[action.get("step")] = _n(tries.get(action.get("step"))) + (1 if reply.get("ok") is True else 2)


def _journal(s, memory) -> list:
    b = book(memory)
    say, b["say"] = _l(b.get("say")), []
    return [{"kind": "show_hall", **e} for e in say if isinstance(e, dict)]


def _off(s, ctx, proposals, notes) -> None:
    x = _d(s.get("show_halls"))
    if _l(x.get("crew")) or x.get("at") is not None:
        proposals.append(Proposal("showhalls_release", {"type": "hall_crew", "want": 0, "done": True},
                                  "showhalls_on is off: the finishing crew goes back to all its work", 4))


FEATURE = {
    "name": NAME,
    "config": CONFIG,
    "rules": [("works", work_rule), ("works", temple_rule), ("filter", polish_filter)],
    "off": _off,
    "note_cycle": note,
    "record": _record,
    "journal": _journal,
    "classes": {"showhalls_work": "expansion", "showhalls_crew": "expansion", "showhalls_statue": "expansion",
                "showhalls_release": "survival", "showhalls_temple": "expansion",
                "hall_work": "expansion", "hall_crew": "expansion", "dedicate_spare": "expansion"},
    "sections": {"show_halls": {}},
    "words": {"hall_work": "smooth or engrave the hall in hand", "hall_crew": "a small crew that finishes the halls",
              "dedicate_spare": "give one of the temples to every god to one of them"},
    "themes": {"showhalls_work": "halls worth visiting", "showhalls_crew": "halls worth visiting",
               "showhalls_statue": "halls worth visiting", "showhalls_release": "halls worth visiting",
               "showhalls_temple": "a place to pray"},
    "limit_exempt": ["showhalls_work", "showhalls_crew", "showhalls_release", "showhalls_temple"],
}
