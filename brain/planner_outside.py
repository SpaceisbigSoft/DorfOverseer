"""(r2 h9) The world outside: a fort DF sends no migrants to for seasons,
and a caravan that never left.

Why (the 15-16 Nov run, R-B.md): from y251 to y261 B had no migrant and no
caravan. The y251 caravan said "will be leaving soon" and never embarked:
its two merchants were still on the map in y261, the fort's 325 goods
stayed locked in its depot, and the 12 waves the recovery called with
DFHack's force Migrants ("ok, queued: 1") brought nobody. DF's own bug
12624 has the same signs (a caravan stuck "Leaving" for years, forced
migrant waves arriving empty). DF sends migrants after the first two waves
by the wealth the fort created, as the outgoing caravan reports it home: a
caravan that never goes home reports nothing. Nothing said so in ten years.

_drought_rule (every cycle, bookkeeping in memory.outside):
  * a migrant wave is a rise of `h9_wave_min` citizens or more at once (one
    alone is a birth); the drought is `h9_drought_days` without one (the
    fort watched that long). Not in Maintain or Extreme-low Growth (no
    newcomers on purpose).
  * the cause, said once a season (a note; a Needs you only where the player
    must act), the first that holds: DF's population cap at or under the
    citizens (the AI's cap rule says why it holds; the player's own cap is a
    Needs you); DFHack's hermit tool; the fort's civilisation gone; a caravan
    stuck leaving (its merchants on the map `h9_caravan_stuck_days` after it
    began to leave); a siege or an enemy at the edge; else not known.
  * what the AI does about it: a stuck caravan's merchants are told to walk
    off the map (`free_caravan`, DFHack emigration's own flags),
    `h9_caravan_free_max` times; (0.105.97) then taken to the map's edge
    (step "edge": teleported to an edge tile of their own walk group,
    `h9_caravan_edge_max` times); once none of its merchants is on the map
    and DF still holds it Leaving, DFHack's own fix/stuck-merchants and
    `caravan leave` (step "dismiss", `h9_caravan_dismiss_max` times); each
    step `h9_caravan_step_days` after the try before; only then a Needs you
    saying what was tried and what DFHack answered; (0.119 n4) one shut in
    has steps of its own ("open", "lift": _shut_step); with no other
    cause a wave is called (`call_migrants`, Rules "call migrants") once a
    season, at most `h9_drought_max_calls` calls that brought nobody, then
    said plainly. A fallen or stalled fort's calls stay the recovery's
    (planner_recovery._migrants_rule): never two callers.

The trade module (lua/ai-trade.lua) is not touched: the caravans are read
by the migration section (lua/ai-recovery.lua caravans()).
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import (PLANNER_CONFIG, TICKS_PER_DAY, Proposal, abs_tick, ask_player, growth_mode,
                          player_rules)

__all__ = ["note_outside", "stuck_caravans", "gone_caravans", "drought_cause", "_drought_rule",
           "note_caravan_try"]

import planner_migrant_calls as CALLS      # (0.106) a wave is called after the own caravan has gone
from util import conf_lookup as _c  # noqa: E402  (r6 c2) was a copy here


def _mem(memory, write: bool = False) -> dict:
    """memory.outside: booked by note_outside (note_cycle), read by the rule
    (plan() never writes memory)."""
    o = getattr(memory, "outside", None)
    if not isinstance(o, dict):
        o = {}
        if write:
            try:
                memory.outside = o
            except Exception:  # noqa: BLE001
                pass
    return o


def _pop(s: dict):
    try:
        from planner_recovery import fort_pop
        return fort_pop(s)
    except Exception:  # noqa: BLE001
        p = _d(s.get("dwarves")).get("total")
        return p if isinstance(p, int) and not isinstance(p, bool) else None


def note_outside(s: dict, memory, cfg: dict) -> dict:
    """Bookkeeping: the first tick watched, the last wave, the citizens last
    seen, the caravans leaving (since when, by civilisation); the drought and
    its cause. Returns the memory (note_cycle, before plan)."""
    o = _mem(memory, True)
    now = abs_tick(s)
    for k in ("first", "last_wave"):
        if isinstance(o.get(k), int) and o[k] > now:          # an older save loaded
            o.pop(k, None)
    if not isinstance(o.get("first"), int):
        o["first"] = now
    pop = _pop(s)
    o["pop_was"] = o.get("last_pop") if isinstance(pop, int) and pop > 0 else None      # (0.119) the cycle before; None: unread now
    if isinstance(pop, int) and pop > 0:
        last = o.get("last_pop")
        if isinstance(last, int) and pop - last >= int(_c(cfg, "h9_wave_min")):
            o["last_wave"] = now
            o["calls"] = []
        o["last_pop"] = pop
    # the caravans leaving with merchants on the map: since when
    mig = _d(s.get("migration"))
    # (0.119 n4) a report that failed is not "no caravan": the books stay as they were
    unread = not mig or "migration" in _d(s.get("_errors")) or mig.get("caravans_unread") is True
    seen = {}
    old = _d(o.get("leaving"))
    for c in _l(mig.get("caravans")):
        c = _d(c)
        ent = c.get("entity")
        if not isinstance(ent, int) or not c.get("leaving") or not int(c.get("merchants") or 0):
            continue
        since = old.get(str(ent))
        seen[str(ent)] = since if isinstance(since, int) and since <= now else now
    if not unread:
        o["leaving"] = seen
    # (0.118c) the caravans with a merchant cut off from the depot and from the map's edge: since when
    was = _d(o.get("cut_off"))
    cut = {str(c["entity"]): min(now, was[str(c["entity"])]) if isinstance(was.get(str(c["entity"])), int) else now
                    for c in map(_d, _l(mig.get("caravans"))) if isinstance(c.get("entity"), int) and int(c.get("cut_off") or 0)}
    if not unread:
        o["cut_off"] = cut
        _book_stuck(o, mig, seen, now, cfg)
    # the AI's calls (record() kept the tick of the rule's last done action)
    lf = _d(getattr(memory, "last_fired", None)).get("migrant_drought")
    if isinstance(lf, int) and lf != o.get("call_seen") and lf <= now:
        o["call_seen"] = lf
        o["calls"] = (_l(o.get("calls")) + [lf])[-10:]
    lf = _d(getattr(memory, "last_fired", None)).get("stuck_caravan")
    if isinstance(lf, int) and lf != o.get("free_seen") and lf <= now:
        o["free_seen"] = lf
        _book_try_seen(o, lf, cfg)
    CALLS.note_calls(o, s, memory, cfg, now)
    # the drought (no wave h9_drought_days) and its cause, for the rule and the digest
    start = max(x for x in (o.get("first"), o.get("last_wave")) if isinstance(x, int))
    mode, _n = growth_mode(s, cfg) if isinstance(s.get("settings"), dict) else ("target", None)
    on_purpose = mode == "shrink" or player_rules(s).get("fort_goal") == "maintain"
    if now - start >= int(_c(cfg, "h9_drought_days")) * TICKS_PER_DAY and not on_purpose:
        kind = drought_cause(s, memory, cfg)[0]
        o["drought"] = {"since": start, "days": (now - start) // TICKS_PER_DAY, "cause": kind}
    else:
        o.pop("drought", None)
    return o


# --- (0.105.97) the stuck caravan's escalation ------------------------------------------
#
# B (23 Nov): a caravan stuck "Leaving" 118 days with 2 merchants on the map;
# told to walk off twice, they stayed, and the AI only said so (a Needs you)
# while no caravan and few migrants came. Each stuck caravan now has its book
# in memory.outside["stuck"] (by civilisation): since when it is stuck, its
# tries ([tick, step, what the bridge said]) and since when its merchants are
# gone from the map while DF still holds it Leaving ("gone").

# (0.119 n4) open, lift: for a merchant shut in (_shut_step), counted in the book's own "shut" as well: neither goods cleared
# nor a long list of tries gives them back
STEPS = ("walk", "edge", "dismiss", "open", "lift")


def _book_stuck(o: dict, mig: dict, seen: dict, now: int, cfg: dict) -> None:
    """The stuck book kept: a caravan leaving with its merchants on the map
    h9_caravan_stuck_days gets an entry; it stays while DF holds the caravan
    leaving (its merchants gone: "gone" since then); a caravan gone home or
    trading again drops it. 0.105.96's walk tries ("frees") are carried over."""
    wait = _told_after(cfg) * TICKS_PER_DAY
    old = _d(o.get("stuck"))
    frees = [t for t in _l(o.get("frees")) if isinstance(t, int)]
    new = {}
    for c in _l(mig.get("caravans")):
        c = _d(c)
        ent = c.get("entity")
        if not isinstance(ent, int) or not c.get("leaving"):
            continue
        k = str(ent)
        e = dict(_d(old.get(k)))
        if int(c.get("merchants") or 0) > 0:
            since = seen.get(k)
            if not e:
                if not isinstance(since, int) or now - since < wait:
                    continue
                e = {"since": since, "tries": [[t, "walk", ""] for t in frees if t >= since][-10:]}
            e.pop("gone", None)
        else:
            if not e:
                continue                         # leaving, no merchant on the map: DF's own business
            if not isinstance(e.get("gone"), int) or e["gone"] > now:
                e["gone"] = now
        if not isinstance(e.get("since"), int) or e["since"] > now:
            e["since"] = now
        e["tries"] = [t for t in _l(e.get("tries")) if isinstance(t, list) and t and isinstance(t[0], int)
                      and t[0] <= now][-12:]
        new[k] = e
    o["stuck"] = new
    o.pop("frees", None)


def _live(e: dict) -> list:
    """(item3) The tries that count: those since its goods were last cleared
    from the depot (planner_trade's caravan_goods); its merchants may have
    waited on them, so the steps start again after."""
    gc = e.get("goods_cleared")
    return [t for t in _l(e.get("tries")) if not isinstance(gc, int)
            or (isinstance(t, list) and t and isinstance(t[0], int) and t[0] > gc)]


def _counts(e: dict) -> dict:
    n = {k: 0 for k in STEPS}
    for t in _live(e):
        st = t[1] if isinstance(t, list) and len(t) > 1 else "walk"
        n[st if st in n else "walk"] += 1
        if st == "open" and len(t) > 3 and t[3]:
            n["walk"] = n["edge"] = 0             # (0.119 n4) a way made since: he is told to walk off again
    for k in ("open", "lift"):
        n[k] = max(n[k], int(_d(e.get("shut")).get(k) or 0))
    return n


def _next_step(e: dict, cfg: dict, at: int | None = None) -> str:
    """The step the rule takes next for this book (by its tries so far; dismiss
    when its merchants were gone by `at`)."""
    if isinstance(e.get("gone"), int) and (at is None or e["gone"] <= at):
        return "dismiss"
    n = _counts(e)
    return "walk" if n["walk"] < int(_c(cfg, "h9_caravan_free_max")) else "edge"


def _book_try_seen(o: dict, lf: int, cfg: dict) -> None:
    """A try the rule's cooldown says was done (record booked last_fired) and
    note_caravan_try did not book (a test, an older record): put in the book
    of the caravan the rule acts on first, its step worked out."""
    books = _d(o.get("stuck"))
    if any(isinstance(t, list) and t and t[0] == lf for e in books.values() for t in _l(_d(e).get("tries"))):
        return
    if not books:
        return
    k = sorted(books, key=lambda k: (isinstance(_d(books[k]).get("gone"), int),
                                     int(_d(books[k]).get("since") or 0)))[0]
    e = _d(books[k])
    e["tries"] = (_l(e.get("tries")) + [[lf, _next_step(e, cfg, lf), ""]])[-12:]


def _said(step: str, r: dict) -> str:
    """What the bridge answered a try, short."""
    if not isinstance(r, dict):
        return ""
    if step == "dismiss":
        ran = r.get("ran")
        ran = list(ran.values()) if isinstance(ran, dict) else _l(ran)
        bits = []
        for x in ran:
            x = _d(x)
            out = " ".join(str(x.get("out") or "").split())[:80]
            bits.append(f"`{x.get('cmd')}`: {'ok' if x.get('ok') else 'failed'}" + (f" ({out})" if out else ""))
        if r.get("skipped"):
            bits.append(str(r["skipped"])[:120])
        if r.get("still") is True:
            bits.append("DF still held it leaving")
        if not bits and r.get("error"):
            bits.append(str(r["error"])[:120])
        return "; ".join(bits)
    if r.get("ok") is False:
        return str(r.get("error") or "refused")[:160]
    if step in ("open", "lift"):
        return f"{r.get('opened')} gate(s) opened" if step == "open" else f"{r.get('moved')} moved"
    if step == "edge":
        extra = [f"{r[k]} {w}" for k, w in (("shut", "with no way out"), ("held", "fighting or held"),
                                            ("no_tile", "with no edge tile"), ("failed", "not moved"))
                 if isinstance(r.get(k), int) and r[k]]
        return f"{r.get('moved', r.get('told'))} taken to the edge" + (" (" + ", ".join(extra) + ")" if extra else "")
    return f"{r.get('told')} told to leave" if r.get("told") is not None else ""


def note_caravan_try(p, r, memory, now: int) -> None:
    """(0.105.97, record) a free_caravan try booked in its caravan's book with
    its step and what the bridge said (refused ones too: a step DF refuses
    counts, so the next step comes). A dry run books nothing."""
    a = _d(getattr(p, "action", None))
    if a.get("type") == "clear_caravan_goods" and not a.get("dry_run"):
        _goods_cleared(a, _d(r), memory, now)
        return
    if a.get("type") != "free_caravan" or a.get("dry_run"):
        return
    if a.get("step") == "depot":
        # (0.118c) no step of the way out: a merchant brought to his fellows. (0.118o) When: the next caravan's turn first
        _mem(memory, True).setdefault("cut_off_tried", {})[str(a.get("entity"))] = now
        return
    step = a.get("step") if a.get("step") in STEPS else "walk"
    o = _mem(memory, True)
    books = o.setdefault("stuck", {})
    k = str(a.get("entity"))
    e = books.get(k)
    if not isinstance(e, dict):
        e = books[k] = {"since": now, "tries": []}
    if _d(r).get("waiting") is True:              # (0.119 n4) an enemy near: no try spent, asked again in HELD_DAYS
        e["held"] = now
        e["held_step"] = {**_d(e.get("held_step")), step: now}
        return
    e.pop("held", None)
    e.pop("held_step", None)
    tries = [t for t in _l(e.get("tries")) if not (isinstance(t, list) and t and t[0] == now)]
    done = [True] if step == "open" and _d(r).get("ok") is True else []
    e["tries"] = (tries + [[now, step, _said(step, _d(r)), *done]])[-12:]
    if step in ("open", "lift"):
        e["shut"] = {**_d(e.get("shut")), step: int(_d(e.get("shut")).get(step) or 0) + 1}


def _goods_cleared(a: dict, r: dict, memory, now: int) -> None:
    """(item3, record) a caravan's goods taken from the depot: its book marks
    when, so its steps (walk off, the edge, DFHack's fixes) start again."""
    if r.get("ok") is not True or not (int(r.get("removed") or 0) or int(r.get("contents") or 0)):
        return
    o = _mem(memory, True)
    books = o.setdefault("stuck", {})
    k = str(a.get("entity"))
    e = books.get(k)
    if not isinstance(e, dict):
        e = books[k] = {"since": now, "tries": []}
    e["goods_cleared"] = now


def gone_caravans(s: dict, memory, cfg: dict) -> list:
    """(0.105.97) The stuck caravans DF still holds leaving with none of their
    merchants on the map: [{entity, ..., days (stuck), gone_days}]."""
    books = _d(_mem(memory).get("stuck"))
    now = abs_tick(s)
    out = []
    for c in _l(_d(s.get("migration")).get("caravans")):
        c = _d(c)
        e = _d(books.get(str(c.get("entity"))))
        if c.get("leaving") and not int(c.get("merchants") or 0) and isinstance(e.get("gone"), int):
            out.append({**c, "days": (now - int(e.get("since") or now)) // TICKS_PER_DAY,
                        "gone_days": (now - e["gone"]) // TICKS_PER_DAY})
    out.sort(key=lambda c: (not c.get("own"), -int(c.get("days") or 0)))
    return out


def _told_after(cfg: dict) -> int:
    """Days a caravan may be leaving before its merchants are told to walk off."""
    from planner_trade_wide import stuck_days as told       # (0.110 4.2) 14
    return told(cfg, int(_c(cfg, "h9_caravan_stuck_days")))


def stuck_caravans(s: dict, memory, cfg: dict) -> list:
    """The caravans stuck leaving: [{entity, own, state, merchants, can_leave, days}]
    (leaving with merchants on the map h9_caravan_stuck_days or longer)."""
    o = _mem(memory)
    now = abs_tick(s)
    wait = _told_after(cfg) * TICKS_PER_DAY
    out = []
    for c in _l(_d(s.get("migration")).get("caravans")):
        c = _d(c)
        since = _d(o.get("leaving")).get(str(c.get("entity")))
        if isinstance(since, int) and now - since >= wait:
            out.append({**c, "days": (now - since) // TICKS_PER_DAY})
    out.sort(key=lambda c: (not c.get("own"), -int(c.get("days") or 0)))
    return out


def drought_cause(s: dict, memory, cfg: dict) -> tuple:
    """(kind, words, player) for a fort DF sends no migrants to: kind one of
    cap, hermit, civ, caravan, danger, word, unknown; player True when only the
    player can act."""
    so = _d(s.get("society"))
    pop = _pop(s) or 0
    pc = so.get("pop_cap")
    rules_ = player_rules(s)
    if isinstance(pc, int) and not isinstance(pc, bool) and pc <= pop:
        if not rules_.get("set_pop_cap", True):
            return ("cap", f"DF's population cap is {pc} with {pop} citizens, and it is yours (the Rules' "
                           "population cap is off): DF sends nobody past it; raise it in DF's settings", True)
        return ("cap", f"DF's population cap is {pc} with {pop} citizens: the AI's cap rule holds newcomers "
                       "out (its note says why)", False)
    mig = _d(s.get("migration"))
    if mig.get("hermit_tool"):
        return ("hermit", "DFHack's own `hermit` tool is on: it turns every migrant and caravan away "
                          "(`disable hermit`)", True)
    if mig.get("civ") is False:
        return ("civ", "the fort's civilisation is gone: no migrant will ever come from it", False)
    stuck = stuck_caravans(s, memory, cfg)
    if stuck:
        c = stuck[0]
        who = "the fort's own civilisation's caravan" if c.get("own") else "a caravan"
        return ("caravan", f"{who} has been leaving {c.get('days')} days with {c.get('merchants')} merchant(s) "
                           f"still on the map (DF's state {c.get('state')}): a caravan that never gets home "
                           "reports no wealth, and DF sends no caravan or migrant while it lasts (DF bug 12624)",
                False)
    gone = gone_caravans(s, memory, cfg)                  # (0.105.97)
    if gone:
        c = gone[0]
        who = "the fort's own civilisation's caravan" if c.get("own") else "a caravan"
        return ("caravan", f"DF still holds {who} leaving {c.get('days')} days, {c.get('gone_days')} days after "
                           f"its last merchant left the map (DF's state {c.get('state')}): DF sends no caravan or "
                           "migrant while it lasts (DF bug 12624)", False)
    try:
        from planner_recovery import migrants_wait
        hold = migrants_wait(s, cfg)
    except Exception:  # noqa: BLE001
        hold = None
    if hold:
        return ("danger", f"migrants come in at the map's edge: a wave is called once {hold}", False)
    if CALLS.verdict(_mem(memory), cfg):               # (0.119)
        w = _d(_mem(memory).get("word"))
        told = f" ({w.get('people')} dwarves, {w.get('wealth')} of wealth)" if w.get("wealth") is not None else ""
        return ("word", f"DF looked for migrants on the word the last caravan from home took with it{told} and found nobody; "
                        "the next word goes home with the next caravan", False)
    return ("unknown", "no cause the AI can see (the cap is open, no caravan is stuck): DF sends migrants by "
                       "the wealth the fort created, as the outgoing caravan reports it", False)


def _cut_off_rule(s: dict, memory, cfg: dict, proposals: list) -> None:
    """(0.118c) A merchant who can reach neither the depot nor the map's edge for a day, his fellows at the depot: taken to
    them. DF holds the trade screen at "still unloading" until all are there: game 8's Garden fort sold nothing all year.
    (0.118o) A rule of its own beside the others: as a stuck_caravan it was booked as a walk off the map, waited 14 days after
    each of those, and while it was refused or waited no caravan was sent off and no wave called."""
    days = _d(cfg).get("tradewide_cut_off_days", 1)
    if not days:
        return
    tried = _d(_mem(memory).get("cut_off_tried"))
    for c in sorted(map(_d, _l(_d(s.get("migration")).get("caravans"))), key=lambda c: tried.get(str(c.get("entity")), 0)):
        since = _d(_mem(memory).get("cut_off")).get(str(c.get("entity")))
        if int(c.get("cut_off") or 0) and isinstance(since, int) and abs_tick(s) - since >= days * TICKS_PER_DAY:
            proposals.append(Proposal("cut_off_caravan", {"type": "free_caravan", "entity": c.get("entity"), "step": "depot"},
                                      f"{c['cut_off']} merchant(s) of a caravan can walk neither to the depot nor off the map, "
                                      "and DF lets nobody trade until all are there: take them to the others at the depot", 2))
            return


def _drought_rule(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    """No migrant wave for h9_drought_days: the cause said, and what the AI
    controls done (a stuck caravan's merchants sent off; a wave called)."""
    o = _mem(memory)
    _cut_off_rule(s, memory, cfg, proposals)
    rules_ = player_rules(s)
    mode, _n = growth_mode(s, cfg) if isinstance(s.get("settings"), dict) else ("target", None)
    if mode == "shrink" or rules_.get("fort_goal") == "maintain":
        # (0.119 n4) no newcomers wanted, but a caravan stuck leaving is sent home there too
        stuck, gone = stuck_caravans(s, memory, cfg), gone_caravans(s, memory, cfg)
        if stuck or gone:
            _caravan_step(s, memory, cfg, stuck, gone, proposals, notes)
        return
    now = abs_tick(s)
    pop = _pop(s) or 0
    if pop <= 0:
        return
    if not isinstance(o.get("first"), int):
        return                                   # not booked yet (note_outside runs before plan)
    start = max(x for x in (o.get("first"), o.get("last_wave")) if isinstance(x, int))
    wait = int(_c(cfg, "h9_drought_days")) * TICKS_PER_DAY
    stuck = stuck_caravans(s, memory, cfg)
    gone = gone_caravans(s, memory, cfg)
    due = CALLS.call_due(o, now, cfg)             # (0.106) the caravan has gone home: a wave is worth calling
    if now - start < wait and not stuck and not gone and not due:
        return
    days = (now - start) // TICKS_PER_DAY
    kind, words, player = drought_cause(s, memory, cfg)
    drought = now - start >= wait
    if drought:
        say = f"no migrants in {days} days: {words}"
        if player:
            ask_player(notes, say)
        else:
            notes.append("MIGRANT DROUGHT: " + say)
    # a caravan stuck leaving: its merchants told to walk off, then taken to the
    # edge, then DFHack's fixes (stuck, drought or not: no caravan comes while it lasts)
    if stuck or gone:
        _caravan_step(s, memory, cfg, stuck, gone, proposals, notes)
        return
    if not (drought or due) or kind != "unknown":
        return
    # nothing the AI can see in the way: a wave called, unless the recovery
    # calls them (a fallen or stalled fort): never two callers
    try:
        from planner_recovery import in_recovery, stalled
        if in_recovery(memory) or stalled(s, memory, cfg):
            return
    except Exception:  # noqa: BLE001
        pass
    if not rules_.get("call_migrants", True):
        notes.append(f"no migrants in {days} days and the Rules' \"call migrants\" is off: no wave is called")
        return
    mig = _d(s.get("migration"))
    if not mig.get("force"):
        return
    if int(mig.get("queued") or 0) > 0:
        notes.append(CALLS.looks(mig))
        return
    calls = [t for t in _l(o.get("calls")) if isinstance(t, int) and t >= start]
    if CALLS.enabled(cfg) and (o.get("own_here") or isinstance(o.get("own_left"), int)):
        # (0.106) paced by the caravans, not by the season: the nine calls of
        # 251 made before the autumn caravan had left brought nobody
        ok, why = CALLS.call_window(o, now, cfg)
        if not ok:
            notes.append(f"no migrants in {days} days: {why}")
            return
        proposals.append(Proposal("migrant_call", {"type": "call_migrants"},
                                  f"no migrants in {days} days and the caravan from home has gone back with word of "
                                  f"the fort: call a wave (DFHack's {mig.get('force')} Migrants)", 6))
        return
    if len(calls) >= int(_c(cfg, "h9_drought_max_calls")):
        notes.append(f"no migrants in {days} days and {len(calls)} wave(s) called brought nobody: the AI stops "
                     "calling; the fort grows by its births and goes on with what it has")
        return
    proposals.append(Proposal("migrant_drought", {"type": "call_migrants"},
                              f"no migrants in {days} days and no cause the AI can see: call a wave "
                              f"(DFHack's {mig.get('force')} Migrants; {len(calls)} called before)", 6))


def _tried(n: dict, e: dict) -> str:
    """What the AI tried on a stuck caravan, in words (with DFHack's answers)."""
    bits = []
    if n["walk"]:
        bits.append(f"told its merchants to walk off {n['walk']} time(s)")
    if n["edge"]:
        last = next((t[2] for t in reversed(_l(e.get("tries"))) if isinstance(t, list) and len(t) > 2
                     and t[1] == "edge" and t[2]), "")
        bits.append(f"took them to the map's edge {n['edge']} time(s)" + (f" ({last})" if last else ""))
    if n["open"]:
        done = any(isinstance(t, list) and len(t) > 3 and t[1] == "open" and t[3] for t in _l(e.get("tries")))
        bits.append("opened its own gate beside them" if done else "tried to open its own gate beside them")
    if n["lift"]:
        last = next((t[2] for t in reversed(_l(e.get("tries"))) if isinstance(t, list) and len(t) > 2
                     and t[1] == "lift" and t[2]), "")
        bits.append(f"moved them to the map's edge without a way {n['lift']} time(s)" + (f" ({last})" if last else ""))
    if n["dismiss"]:
        last = next((t[2] for t in reversed(_l(e.get("tries"))) if isinstance(t, list) and len(t) > 2
                     and t[1] == "dismiss" and t[2]), "")
        bits.append("ran DFHack's fix/stuck-merchants and `caravan leave`" + (f" ({last})" if last else ""))
    return ", ".join(bits) if bits else "nothing yet"


HELD_DAYS = 2


def _shut(c: dict, cfg: dict) -> int:
    """(0.119 n4) How many of its merchants are shut in where a step may move them (ai-recovery shut_in)."""
    return int(c.get("shut") or 0) if _c(cfg, "caravan_shut_in_on") else 0


def _shut_next(c: dict, e: dict, n: dict, cfg: dict) -> str:
    """The next step for those shut in, "" when all are spent: the AI's own gate beside them, then the move to the map's edge
    their fellows got. A gate a danger holds shut no longer goes before the move once that is due."""
    lift = bool(c.get("shut_lift")) and n["lift"] < int(_c(cfg, "caravan_lift_max"))
    held = isinstance(e.get("held"), int) and int(c.get("days") or 0) >= int(_c(cfg, "caravan_lift_days"))
    if c.get("shut_ours") and not n["open"] and not (held and lift):
        return "open"
    return "lift" if lift else ""


def _walks_left(c: dict, n: dict, cfg: dict) -> bool:
    return c.get("can_leave") != 0 and (n["walk"] < int(_c(cfg, "h9_caravan_free_max"))
                                        or n["edge"] < int(_c(cfg, "h9_caravan_edge_max")))


def _last_try(e: dict) -> int:
    return max((t[0] for t in _l(e.get("tries")) if isinstance(t, list) and t and isinstance(t[0], int)), default=0)


def _turn(c: dict, books: dict, cfg: dict, now: int) -> tuple:
    """(0.119 n4) Whose turn it is among the stuck: one with a step to take now, the longest untried first; then one that waits
    (for its rest, its four weeks, a danger gone); one the AI has no step left for comes last."""
    e = _d(books.get(str(c.get("entity"))))
    n = _counts(e)
    last = _last_try(e)
    rested = not last or now - last >= int(_c(cfg, "h9_caravan_step_days")) * TICKS_PER_DAY
    if _walks_left(c, n, cfg):
        return (0 if rested else 1, last)
    step = _shut_next(c, e, n, cfg) if _shut(c, cfg) else ""
    if not step:
        return (2, last)
    return (1 if not rested or _waits(c, e, step, cfg, now) else 0, last)


def _waits(c: dict, e: dict, step: str, cfg: dict, now: int) -> str:
    """What a step for those shut in waits for: "danger", "days", or "" (nothing)."""
    if step == "lift" and int(c.get("days") or 0) < int(_c(cfg, "caravan_lift_days")):
        return "days"
    asked = _d(e.get("held_step")).get(step)
    return "danger" if isinstance(asked, int) and 0 <= now - asked < HELD_DAYS * TICKS_PER_DAY else ""


def _where(c: dict) -> str:
    r = _d((_l(c.get("shut_in")) or [None])[0])
    if not r:
        return ""
    return (f" ({str(r.get('race') or 'one').lower()} at x{r.get('x')} y{r.get('y')} z{r.get('z')}"
            + (f", {r['ground']}" if r.get("ground") else "") + (", its wagon gone" if r.get("wagon") == "gone" else "") + ")")


def _shut_step(c: dict, e: dict, n: dict, cfg: dict, now: int, rested: bool, proposals: list, notes: list) -> None:
    """(0.119 n4) The Monastery, y251-254: a yak left behind by its wagon one tile from the map's edge, and for 886 days only a
    Needs you. The AI ends it itself, a step each h9_caravan_step_days; an enemy near waits without spending one."""
    step, days, k = _shut_next(c, e, n, cfg), int(c.get("days") or 0), _shut(c, cfg)
    if not step:
        ask_player(notes, f"a caravan has been leaving {days} days and {k} of its {c.get('merchants')} merchant(s) is shut in"
                          f"{_where(c)}; the AI {_tried(n, e)}, and it stayed: that people send no caravan while it lasts")
        return
    why = _waits(c, e, step, cfg, now)
    if why or not rested:
        notes.append(f"{k} merchant(s) of a caravan leaving {days} days shut in{_where(c)}: the AI's next step is "
                     + ("its own gate opened" if step == "open" else "a move to the map's edge")
                     + (" once no danger is near" if why == "danger" else " in a few days"))
        return
    do = {"open": "open the AI's own gate beside them, so they walk off",
          "lift": "take them to the map's edge as their fellows were, with no walkable way"}[step]
    proposals.append(Proposal("stuck_caravan", {"type": "free_caravan", "entity": c.get("entity"), "step": step},
                              f"a caravan has been leaving {days} days and {k} of its {c.get('merchants')} merchant(s) "
                              f"has no way to the map's edge{_where(c)}: {do}", 5))


def _caravan_step(s: dict, memory, cfg: dict, stuck: list, gone: list, proposals: list, notes: list) -> None:
    """(0.105.97) The stuck caravan's next step, each h9_caravan_step_days
    after the try before: walk off (free_max), taken to the edge (edge_max),
    with its merchants gone DFHack's fixes (dismiss_max); then a Needs you
    saying what was tried. B, 23 Nov: 118 days stuck, two walk-offs, and
    only a Needs you."""
    now = abs_tick(s)
    books = _d(_mem(memory).get("stuck"))
    on_map = bool(stuck)
    c = min(stuck, key=lambda x: _turn(x, books, cfg, now)) if on_map else gone[0]      # (0.119 n4) none holds up the others
    ent = c.get("entity")
    e = _d(books.get(str(ent)))
    n = _counts(e)
    ticks = [t[0] for t in _l(e.get("tries")) if isinstance(t, list) and t and isinstance(t[0], int)]
    gap = int(_c(cfg, "h9_caravan_step_days")) * TICKS_PER_DAY
    rested = not ticks or now - max(ticks) >= gap
    tried = _tried(n, e)
    if on_map:
        if _shut(c, cfg) and not _walks_left(c, n, cfg):
            _shut_step(c, e, n, cfg, now, rested, proposals, notes)
            return
        if c.get("can_leave") == 0:
            ask_player(notes, f"a caravan has been leaving {c.get('days')} days and none of its "
                              f"{c.get('merchants')} merchant(s) has a way to the map's edge: open the way out "
                              "(gates, bridges, walls) so they can go home")
            return
        if n["walk"] < int(_c(cfg, "h9_caravan_free_max")):
            if rested:
                proposals.append(Proposal("stuck_caravan", {"type": "free_caravan", "entity": ent},
                                          f"a caravan has been leaving {c.get('days')} days and {c.get('merchants')} "
                                          "of its merchants are still on the map: tell them to walk off it, so the "
                                          "caravan gets home (and DF sends caravans and migrants again)", 5))
            return
        if n["edge"] < int(_c(cfg, "h9_caravan_edge_max")):
            if rested:
                proposals.append(Proposal("stuck_caravan", {"type": "free_caravan", "entity": ent, "step": "edge"},
                                          f"a caravan has been leaving {c.get('days')} days and its "
                                          f"{c.get('merchants')} merchant(s) stayed when told to walk off "
                                          f"{n['walk']} time(s) (DF bug 12624): take them to the map's edge, "
                                          "so they leave at once", 5))
            return
        ask_player(notes, f"a caravan has been leaving {c.get('days')} days with {c.get('merchants')} "
                          f"merchant(s) on the map; the AI {tried}, and they stayed (DF bug 12624): DF sends "
                          "no caravan, and maybe no migrant, while it lasts; DFHack's `caravan` command shows it")
        return
    # its merchants gone, DF still holding it leaving
    others = sum(int(_d(x).get("merchants") or 0) for x in _l(_d(s.get("migration")).get("caravans")))
    if n["dismiss"] < int(_c(cfg, "h9_caravan_dismiss_max")):
        if others > 0:
            notes.append(f"a caravan's merchants are gone from the map but DF still holds it leaving "
                         f"({c.get('gone_days')} days): DFHack's fix/stuck-merchants waits until no merchant of "
                         f"any caravan is on the map ({others} now)")
            return
        if rested and now - int(e.get("gone") or now) >= gap:
            proposals.append(Proposal("stuck_caravan", {"type": "free_caravan", "entity": ent, "step": "dismiss"},
                                      f"DF still holds a caravan leaving {c.get('gone_days')} days after its last "
                                      "merchant left the map (DF bug 12624): DFHack's fix/stuck-merchants and "
                                      "`caravan leave` dismiss it, so DF sends caravans and migrants again", 5))
        return
    ask_player(notes, f"DF still holds a caravan leaving {c.get('days')} days, {c.get('gone_days')} days after its "
                      f"last merchant left the map; the AI {tried}, and DF still holds it (DF bug 12624): DF "
                      "sends no caravan, and maybe no migrant, while it lasts; DFHack's `caravan` command shows it")
