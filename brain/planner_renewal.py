"""(0.109 renewal) An old fort changes a little, seldom, and never what it still needs.

The owner, 23 Dec: "the forts never seem to remove anything to update or change it, this
should happen naturally as the fortress progresses but not constantly changing the shape of
all the spaces." The six forts of 5 Dec bear him out: over five years the only things ever
taken down were extra soap shops and taverns closed for want of guests; three or four fields
of the first spring lay bare on dead ground to the end in every fort.

lua/ai-feat-renewal.lua finds what could change (the report's `renewal` section: `can`) and
does the work, one thing at a time, the new always before the old goes. Here: when.

  small    fields      bare a whole year: taken down
           furniture   old wooden tables and chairs of a hall for finer ones already in store
  big      workshop    the first shop of a kind, long idle beside newer ones: a memorial
           hall        the great dining hall, too small for the fort, one strip larger, once
  pace     none before the fort's `renewal_first_year` years are full; one small one in about
           a year; one big one an era (brain/culture.py), a year apart; `renewal_rest_days`
           after any; at most `renewal_year_max` begun in a year of the calendar
  calm     fed, watered, no crisis, nothing dangerous about or lately (planner_design's own
           test for a landmark), some hands idle and no heap of old hauling

The pace is reckoned from the section's own `past`, kept in the save: an older save loaded
takes both back together. Told in the chronicle when it begins and when it is done.
State, memory.ext["renewal"]: {"told": the last ended one told, "say": lines for the journal}.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import Proposal, TICKS_PER_DAY, abs_tick
from util import is_num

__all__ = ["CONFIG", "SMALL", "BIG", "read", "years", "due", "hold", "pick", "rule", "record", "note", "journal",
           "ruler_row", "ruler_action", "done"]

SMALL, BIG = ("fields", "furniture"), ("workshop", "hall")
CONFIG = {
    "renewal_on": True,                 # off: nothing begun nor looked for; one under way is brought to its end
    "renewal_kinds": [*SMALL, *BIG],
    "renewal_first_year": 3,            # whole years the fort has stood
    "renewal_gap_days": 336,            # between two small ones
    "renewal_big_gap_days": 336,        # between two big ones, besides one an era
    "renewal_rest_days": 56,            # after any
    "renewal_year_max": 2,              # begun in one year (the game's side allows 3, whoever asks)
    "renewal_idle": 2,                  # grown dwarves with nothing to do
    "renewal_backlog": 60,              # hauls waiting for days: above this, no
    "renewal_begin_cooldown_ticks": 7 * TICKS_PER_DAY,
    "renewal_switch_cooldown_ticks": TICKS_PER_DAY,
}
WHY = {
    "fields": "nothing has grown there for a year, and the living fields feed the fort",
    "furniture": "finer pieces lie unused in store",
    "workshop": "it has stood idle a month while newer ones do the work",
    "hall": "it has fewer places to stand than the fort has dwarves",
}


def _n(v) -> int:
    return int(v) if is_num(v) else 0


def read(s: dict) -> dict:
    """The section, or {} when it wasn't read this time (nothing is then begun)."""
    v = s.get("renewal")
    if not isinstance(v, dict) or "error" in v or not is_num(v.get("n")) or "renewal" in _d(s.get("_errors")):
        return {}
    return v


def years(s: dict, memory) -> int | None:
    """Whole years the fort has stood: the chronicle's founding, else the first level on record."""
    from planner_gates import fort_years
    got = fort_years(s, memory)
    if got is not None:
        return got
    d = _d(s.get("date"))
    first = [_d(r.get("started")).get("year") for r in _l(s.get("registry")) if isinstance(r, dict)]
    first = [y for y in first if is_num(y)]
    return max(0, _n(d.get("year")) - min(first)) if first and is_num(d.get("year")) else None


def _era_year(memory) -> int:
    """The year the present era began (0: none on record: the fort's one era)."""
    eras = [e for e in _l(_d(getattr(memory, "culture", None)).get("eras")) if isinstance(e, dict)]
    return _n(eras[-1].get("year")) if eras else 0


def due(sec: dict, s: dict, memory, cfg: dict) -> tuple[str, ...]:
    """The kinds the pace allows now."""
    age = years(s, memory)
    if age is None or age < _n(cfg["renewal_first_year"]):
        return ()
    now, year = abs_tick(s), _n(_d(s.get("date")).get("year"))
    past = [p for p in _l(sec.get("past")) if isinstance(p, dict) and is_num(p.get("at"))]
    if sum(1 for p in past if p.get("begun") == year) >= _n(cfg["renewal_year_max"]):
        return ()

    def rested(rows, key):
        return all(now - p["at"] >= _n(cfg[key]) * TICKS_PER_DAY for p in rows)
    if not rested(past, "renewal_rest_days"):
        return ()
    big = [p for p in past if p.get("kind") in BIG and p.get("ok") is True]
    small = [p for p in past if p.get("kind") in SMALL and p.get("ok") is True]
    out: tuple[str, ...] = ()
    if rested(small, "renewal_gap_days"):
        out += SMALL
    if rested(big, "renewal_big_gap_days") and not any(_n(p.get("begun")) >= _era_year(memory) for p in big):
        out += BIG
    return tuple(k for k in out if k in _l(cfg["renewal_kinds"]))


def hold(s: dict, memory, cfg: dict) -> str | None:
    """Why not now, or None. Anything unread is no calm."""
    bad = {"dwarves", "stocks", "others_on_map", "hauling", "projects"} & set(_d(s.get("_errors")))
    if bad:
        return f"{sorted(bad)[0]} could not be read"
    if s.get("civ_alert") is not False:
        return "the alarm is up"
    from planner_design import landmark_times
    why = landmark_times(s, memory, {}, cfg)
    if why and why != "no hands to spare":       # (its share of idle hands is a set piece's; ours is below)
        return why
    if _n(_d(s.get("dwarves")).get("idle_adults")) < _n(cfg["renewal_idle"]):
        return "no hands to spare"
    old = _d(_d(s.get("hauling")).get("backlog")).get("old")
    if not is_num(old) or old > _n(cfg["renewal_backlog"]):
        return "the haulers are behind"
    return None


def pick(sec: dict, kinds: tuple[str, ...]) -> str | None:
    """Of those allowed and there to do: a big one when it is its turn, else the kind not done for longest."""
    can = _d(sec.get("can"))
    last = {p.get("kind"): _n(p.get("at")) for p in _l(sec.get("past")) if isinstance(p, dict)}
    there = [k for k in kinds if _d(can.get(k)).get("key")]
    return min(there, key=lambda k: (k not in BIG, last.get(k, 0), CONFIG["renewal_kinds"].index(k)), default=None)


def _action(memory, traits: dict, kind: str) -> dict:
    a = {"type": "renewal_begin", "kind": kind}
    if kind == "furniture":
        try:                                     # a timbered fort's wood is no fault
            from culture import new_history, profile_from
            prof = profile_from(traits, memory.culture or new_history())
            if prof.get("palette") == "wood":
                a["wood_ok"] = True
        except Exception:  # noqa: BLE001  (a matter of taste only)
            pass
    return a


def _missed(s: dict, memory, cfg: dict, key) -> bool:
    """The fort's own rule of benches (planner_capacity) would build this shop anew once it is gone."""
    kind, b = str(key).partition(":")[2], _d(s.get("buildings"))
    shops = _d(b.get("workshops"))
    if not _n(shops.get(kind)):
        return False
    from planner_capacity import wants
    one_less = {**s, "buildings": {**b, "workshops": {**shops, kind: shops[kind] - 1}}}
    return any(w.shop == kind for w in wants(one_less, cfg, memory))


def _there(sec: dict, memory, traits: dict, s: dict, cfg: dict) -> dict:
    """What could change; a timbered fort's own wooden furniture only where wood is the fashion."""
    can = {k: _d(v) for k, v in _d(sec.get("can")).items() if k in WHY and _d(v).get("key")}
    if can.get("furniture", {}).get("wood_only") and not _action(memory, traits, "furniture").get("wood_ok"):
        del can["furniture"]
    if can.get("workshop") and _missed(s, memory, cfg, can["workshop"]["key"]):
        del can["workshop"]
    return can


def done(s: dict) -> int | None:
    """How many were brought to their end (the ruler's measure); None: not read."""
    sec = read(s)
    if not sec:
        return None
    return _n(sec["done"]) if is_num(sec.get("done")) else sum(1 for p in _l(sec.get("past")) if _d(p).get("ok") is True)


def ruler_action(s: dict, memory, traits: dict, params: dict, cfg: dict) -> dict | None:
    """The step of the ruler's renewal: the one he chose, else what is there; None while one is under way."""
    sec = read(s)
    if not cfg.get("renewal_on") or not sec or sec.get("now") or hold(s, memory, cfg):
        return None
    can = _there(sec, memory, traits, s, cfg)
    kind = params.get("what") if params.get("what") in can else next((k for k in CONFIG["renewal_kinds"] if k in can), None)
    return _action(memory, traits, kind) if kind else None


def switch(s: dict, ctx, proposals: list, notes: list) -> bool:
    """The game's own survey (every few days, by itself) set as `renewal_on` has it. True: it was not."""
    sec = read(s)
    want = _d(ctx.cfg).get("renewal_on", True) is not False
    if not sec or (sec.get("off") is not True) == want:
        return False
    proposals.append(Proposal("renewal_switch", {"type": "renewal_switch", "on": want},
                              "the look for old parts to renew is switched " + ("on" if want else "off: one under way is "
                                                                                "still brought to its end"), 5))
    return True


def _rulers(ctx) -> bool:
    """Has the ruler a renewal open? Then the choice is his: the fort's own rule took the work from under his
    lease, another part than the one he named, and his undertaking ended as "the rules did it"."""
    import ruler_place
    if not ruler_place.on(ctx.cfg) or ctx.cfg.get("ruler_on", True) is False or ctx.cfg.get("ruler_slot_on", True) is not True:
        return False
    book = _d(_d(getattr(ctx.memory, "ext", None)).get("ruler"))
    return any(_d(e).get("kind") == "renewal" and _d(e).get("state") == "open" for e in _l(book.get("leases")))


def rule(s: dict, ctx, proposals: list, notes: list) -> None:
    sec = read(s)
    if not sec or switch(s, ctx, proposals, notes):
        return
    now = _d(sec.get("now"))
    if now:
        notes.append(f"renewal under way: {now.get('what')} ({_n(now.get('days'))} days"
                     + (f"; it waits: {now['waits']}" if now.get("waits") else "") + ")")
        return
    sec = {**sec, "can": _there(sec, ctx.memory, ctx.traits, s, ctx.cfg)}
    kinds = due(sec, s, ctx.memory, ctx.cfg)
    kind = pick(sec, kinds) if kinds else None
    if kind is None or hold(s, ctx.memory, ctx.cfg) or _rulers(ctx):
        return
    row = _d(sec["can"][kind])
    proposals.append(Proposal("renewal_begin", _action(ctx.memory, ctx.traits, kind),
                              f"the fort is old enough to change a little: {row.get('what')}: {WHY[kind]}", 7))


# --- the telling ----------------------------------------------------------------------------

def _words(what, text) -> str:
    text = f"{what} {text}"
    return text[:1].upper() + text[1:]


def record(action, reply, memory, now) -> None:
    a = _d(action if isinstance(action, dict) else getattr(action, "action", None))
    if a.get("type") != "renewal_begin" or _d(reply).get("ok") is not True or a.get("dry_run"):
        return
    memory.ext["renewal"].setdefault("say", []).append(
        {"state": "begun", "kind": a.get("kind"), "what": reply.get("what"),
         "text": f"renewal: {reply.get('what')}: {WHY.get(a.get('kind'), '')}"})


def _ended(p: dict) -> str:
    became = str(p.get("became") or "")
    if p.get("ok") is not True:
        return f"{p.get('what')}: {became or 'left as it was'}"
    verb = {"workshop": "became", "hall": "was made", "fields": "were cleared:", "furniture": "were changed:"}
    return _words(p.get("what"), f"{verb.get(p.get('kind'), 'became')} {became} ({WHY.get(p.get('kind'), '')})")


def note(s: dict, memory, cfg: dict) -> None:
    """What has ended since the last look, into the chronicle (each once)."""
    sec = read(s)
    if not sec:
        return
    e = memory.ext["renewal"]
    top, told = _n(sec["n"]), e.get("told")
    now, seen = abs_tick(s), e.get("at")
    if not is_num(told):                         # the first look: from here on
        told = top
    elif told > top or (is_num(seen) and now < seen):       # an older save: from where it stood
        told = min(top, _n(sec.get("was", top)))
    e["at"] = now
    import chronicle
    for p in _l(sec.get("past")):
        if not isinstance(p, dict) or _n(p.get("n")) <= told:
            continue
        text = _ended(p)
        if p.get("ok") is True:
            chronicle.add(memory, s, "plan", text)
        e["say"] = (e.get("say") or [])[-4:] + [{"state": "done" if p.get("ok") is True else "kept",
                                                 "kind": p.get("kind"), "what": p.get("what"), "text": text}]
    e["told"] = top


def journal(s: dict, memory) -> list[dict]:
    e = memory.ext["renewal"]
    out = list(e.get("say") or [])
    e["say"] = []
    return out


def ruler_row(s: dict, memory, cfg: dict) -> dict | None:
    """For the ruler's catalogue (brain/ruler_catalog.py MAKERS): a renewal he may choose now. The
    pace is his (the game's side still keeps to one at a time, three a year, never one twice);
    the age of the fort and the calm are not. None: nothing there."""
    sec = read(s)
    age = years(s, memory)
    if not cfg.get("renewal_on") or not sec or age is None or age < _n(cfg["renewal_first_year"]):
        return None
    can = _there(sec, memory, _d(_d(s.get("settings")).get("traits")), s, cfg)
    if not can:                                  # (one under way: what is next isn't looked for yet)
        return None
    have = done(s)
    kinds = sorted(can, key=CONFIG["renewal_kinds"].index)
    why = "; ".join(f"{can[k].get('what')}: {WHY[k]}" for k in kinds)
    return {"now": have, "target": have + 1, "why": why, "params": {"what": kinds}, "block": [hold(s, memory, cfg)]}
