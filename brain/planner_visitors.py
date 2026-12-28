"""planner_visitors: visitors, petitions and the fort's doors to outsiders
(split out of planner_society in 0.105.25, 13c): petitions answered by
Outsiders (performers, scholars, hunters, residency, citizenship notes);
artifact heists and the lockout after one; the mayor swamped by visitors;
the tavern, temples, library and guildhalls shut to visitors (or opened
again). planner_society re-exports every name here."""

from __future__ import annotations

from digest import _d, _l
from fort_people import fort_people
from rests import citizen_death  # (r5 p2) a ghost laid to rest is no death
import planner_petition_code as _code      # (0.118) DF's number for "ask" is 1; the one for "accept" is found out
from planner_core import *  # noqa: F401,F403

__all__ = ["PETITION_KINDS", "petition_orders_wanted", "_petition_rules", "_citizenship_notes", "petition_kind", "orders_set_by_ai", "note_petition_orders", "_citizenship_rule", "residency_stance", "residency_kind", "residency_room", "residency_verdict", "note_residency", "_residency_rule", "CLOSABLE_LOCATIONS", "HEISTS_KEEP", "note_heists", "heist_lockout", "heist_lockout_days", "visitor_danger", "LIBRARY_OPEN", "mayor_meetings", "_complaint_holder", "visitor_shut", "location_stale", "note_locations", "LOCATION_WORDS", "_location_words", "_location_access_rule", "outsider_orders", "yours_since", "sought_artifact", "artifacts_at_risk", "note_artifact_risk", "claimed_shut"]


PETITION_KINDS = ("performer", "scholar", "monster_hunter", "mercenary", "sanctuary", "citizenship")


def petition_orders_wanted(s: dict, cfg: dict) -> dict:
    """(0.87) What DF's standing orders should answer residency and
    citizenship petitions with (1 accept, 0 ask): performers (the tavern's
    music and stories), scholars (the library's writing), those seeking
    sanctuary; monster hunters from a Militarism of 0, mercenaries from 30;
    citizenship while the fort is under its population target. Residents
    live at the tavern and do only the work they came for; mercenaries and
    monster hunters never ask to be citizens (DF wiki, Petition)."""
    traits = _d(_d(s.get("settings")).get("traits"))
    mil = traits.get("militarism", 0) or 0
    citizens = int(fort_people(s) or 0)
    o = outsider_orders(traits)          # (0.96) Outsiders: guests from -30, nobody at -50 or lower
    g = o["guests"]
    # (0.111) DF's order takes everyone who asks: not past what the fort can keep, nor while a were is known among them
    stay = not o["closed"]
    if stay:
        from planner_guests import cursed, full
        now = _d(_d(s.get("petitions")).get("orders"))
        if cursed(s, cfg):
            o = dict(o, closed=True)
        if o["closed"] or full(s, cfg, taking=_code.taking(now, PETITION_KINDS[:-1], cfg)):
            g, stay = 0, False
    return {"performer": g, "scholar": g, "sanctuary": g,
            "monster_hunter": 1 if mil >= cfg["petition_hunters_militarism"] and stay else 0,
            "mercenary": 1 if mil >= cfg["petition_mercenaries_militarism"] and stay else 0,
            "citizenship": 1 if (citizens < growth_target(s, cfg) - cfg["petition_citizen_margin"]
                                 and not o["closed"]) else 0}


def _petition_danger(s: dict, cfg: dict) -> bool:
    """(r10 p1) Threats that can reach the dwarves: nothing about petitions is
    changed then (a visitor taken in, or turned out, mid-attack)."""
    try:
        traits = _traits(s) if isinstance(s.get("settings"), dict) else {}
        return bool(reachable_threats(s, traits, cfg))
    except Exception:  # noqa: BLE001  (a report without others_on_map: no danger known)
        return False


def petition_kind(e: dict) -> str:
    """(r10 p1) The standing order a waiting petition falls under:
    citizenship, or a petition to stay's kind (residency_kind)."""
    e = _d(e)
    if str(e.get("type") or "").lower() == "citizenship":
        return "citizenship"
    return residency_kind(e) if e.get("type") == "Residency" else "?"


def _pending_ids(pt: dict, kind: str) -> list:
    return [e.get("id") for e in _l(_d(pt).get("pending"))
            if isinstance(e, dict) and isinstance(e.get("id"), int) and petition_kind(e) == kind]


def _part(book: dict, name: str) -> dict:
    """(0.111) A dict inside a kept dict. The game's save gives an empty {} back as []: every note of a standing order
    you changed then failed, unseen, for good."""
    if not isinstance(book.get(name), dict):
        book[name] = {}
    return book[name]


def orders_set_by_ai(s: dict, memory, wanted: dict, now: int) -> None:
    """(r10 p1) The AI set DF's petition standing orders (planner_record):
    what it set (a later different reading is yours), and for each kind set
    to accept, when and which petitions of that kind waited then (did DF's
    order take those too? note_petition_orders says, r10p1_orders_sweep_days on)."""
    if memory is None or not isinstance(wanted, dict):
        return
    po = memory.petition_orders if isinstance(memory.petition_orders, dict) else {}
    memory.petition_orders = po
    pt = _d(s.get("petitions"))
    for k, v in wanted.items():
        if k not in PETITION_KINDS or v not in (0, 1, 2):
            continue
        _part(po, "set")[k] = v
        _d(po.get("yours")).pop(k, None)
        if _code.accepts(v, memory, PLANNER_CONFIG):
            _part(po, "at")[k] = now
            _part(po, "before")[k] = _pending_ids(pt, k)[:50]
            _d(po.get("swept")).pop(k, None)
        else:
            _d(po.get("at")).pop(k, None)
            _d(po.get("before")).pop(k, None)
    _code.set_by_ai(s, memory, wanted, now, PLANNER_CONFIG)


def note_petition_orders(s: dict, memory, cfg: dict = PLANNER_CONFIG) -> None:
    """(r10 p1) Bookkeeping before planning: a standing order that reads other
    than the AI set it was changed by you (left alone
    r10p1_orders_yours_days); and once r10p1_orders_sweep_days have passed
    since an order was set to accept, whether the petitions of its kind that
    waited before were taken by DF (gone from the waiting list: swept True)
    or left (False: they wait for the petitions screen)."""
    if memory is None:
        return
    pt = _d(s.get("petitions"))
    orders = _d(pt.get("orders"))
    if "error" in pt or not orders:
        return
    po = memory.petition_orders if isinstance(memory.petition_orders, dict) else {}
    memory.petition_orders = po
    now = abs_tick(s)
    st = _d(po.get("set"))
    for k, v in list(st.items()):
        if orders.get(k) in (0, 1, 2) and orders.get(k) != v:
            _part(po, "yours")[k] = now
            del st[k]
            _d(po.get("at")).pop(k, None)
            _d(po.get("before")).pop(k, None)
    at, before = _d(po.get("at")), _d(po.get("before"))
    for k, t in list(at.items()):
        ids = before.get(k)
        if not isinstance(t, int) or not isinstance(ids, list):
            continue
        if now - t >= cfg["r10p1_orders_sweep_days"] * TICKS_PER_DAY:
            if ids:                                  # nothing waited before: nothing to learn
                still = set(_pending_ids(pt, k))
                _part(po, "swept")[k] = not any(i in still for i in ids)
            before.pop(k, None)


def _petition_rules(s: dict, cfg: dict, proposals: list, notes: list, memory=None) -> None:
    """(0.87) Petitions DF waits on an answer for (the log: citizenship and
    guildhall petitions "ignored" again and again): with the Rules switch on,
    DF's own standing orders answer residency and citizenship petitions
    (petition_orders_wanted); the AI changes them only when they differ.
    Petitions waiting are noted by kind; temples and guildhalls stay yours
    (0.89: the AI answers and builds them itself, _location_petition_rules).
    (r10 p1) The orders are reached on Windows now (the bridge binds DF's
    own symbol names, `orders_via` "symbols"). Nothing is changed while DF's
    petitions screen or the standing orders' Petitions tab is open, or while
    threats can reach the dwarves; a standing order you changed after the AI
    set it is left alone r10p1_orders_yours_days; with the Rules switch
    "accept visitors" off the orders are not touched, but those the AI set
    to accept are put back to ask (0)."""
    pt = s.get("petitions")
    if not isinstance(pt, dict) or "error" in pt:
        return
    pending = [e for e in _l(pt.get("pending")) if isinstance(e, dict)]
    if pending:
        kinds = {}
        for e in pending:
            k = e.get("type") or "?"
            kinds[k] = kinds.get(k, 0) + 1
        vamp = [e.get("name") for e in pending if e.get("vampire")]
        notes.append("petitions waiting for an answer: " + ", ".join(f"{k} {n}" for k, n in sorted(kinds.items()))
                     + (f" (a vampire among them: {', '.join(str(v) for v in vamp)})" if vamp else ""))
        _citizenship_notes(s, cfg, pending, notes, memory)
    orders = _d(pt.get("orders"))
    welcome = player_rules(s).get("accept_visitors", True)
    if not orders:
        # (live, 0.87.0 to 0.105.65: on Windows DFHack 53.16-r3 and 53.17-r1
        # bind these by names the win64 symbol tables don't use; r10 p1's
        # bridge binds DF's own names, so this is now a bridge that couldn't)
        if pending and welcome:
            # (0.105.35) the residency rule answers them one by one meanwhile
            why = pt.get("orders_why")
            notes.append("the bridge can't reach DF's petition standing orders" + (f" ({why})" if why else "")
                         + ": the AI answers the petitions to stay one by one instead")
        return
    po = _d(getattr(memory, "petition_orders", None)) if memory is not None else {}
    # (0.118) taverns_petitions_on switched off: a 2 of the AI's own goes back to DF's `ask` first
    mine = {} if _code.on(cfg) else {k: _code.ASK for k in PETITION_KINDS if orders.get(k) == 2 and _d(po.get("set")).get(k) == 2}
    odd = any(orders.get(k) not in ((0, 1, 2) if _code.on(cfg) or k in mine else (0, 1)) for k in PETITION_KINDS)
    if odd:
        notes.append("DF's petition standing orders hold values the AI doesn't know: left alone")
        if not mine:
            return
    # the switch off: the orders are never touched, but for the AI's own
    # accepts, put back to ask (DF would go on taking visitors in by them)
    want = (_code.cap_kinds(petition_orders_wanted(s, cfg), s, memory, cfg) if welcome
            else {k: 0 for k, v in _d(po.get("set")).items() if (v != _code.ASK if _code.on(cfg) else v == 1) and k in PETITION_KINDS})
    want.update(mine)
    orders = _code.read(orders, memory, cfg)            # (0.118) in the AI's words from here: 1 accept, 0 ask
    # (r10 v12) DF's orders take a whole kind: while a vampire's petition of a
    # kind waits, that kind stays at ask (0) until it has been declined
    vamp_kinds = sorted({petition_kind(e) for e in pending if e.get("vampire")} & set(PETITION_KINDS))
    for k in vamp_kinds:
        if k not in mine and (want.get(k) == 1 or orders.get(k) == 1):
            want[k] = 0
    if vamp_kinds:
        notes.append("a vampire's petition waits (" + ", ".join(k.replace("_", " ") for k in vamp_kinds)
                     + "): DF's standing order takes a whole kind, so that kind stays at ask until it is declined")
    now = abs_tick(s)
    held = sorted(k for k, t in _d(po.get("yours")).items()
                  if isinstance(t, int) and 0 <= now - t < cfg["r10p1_orders_yours_days"] * TICKS_PER_DAY)
    change = {k: v for k, v in want.items() if orders.get(k) != v and k not in held and (k in mine or not odd)}
    if held and any(orders.get(k) != want.get(k) for k in held):
        notes.append("you changed DF's petition standing order for " + ", ".join(k.replace("_", " ") for k in held)
                     + ": the AI leaves it as you set it")
    if not change:
        return
    busy = pt.get("screen_busy")
    if busy:
        notes.append(f"{busy}: DF's petition standing orders are set once it is closed")
        return
    if _petition_danger(s, cfg):
        notes.append("threats can reach the dwarves: DF's petition standing orders are set once they are gone")
        # (0.118b) but for "ask": accepting lets strangers in now, and a were or a vampire among the guests is such a threat
        change = {k: v for k, v in change.items() if k in mine or v == 0 and _code.on(cfg)}
        if not change:
            return
    what = ", ".join(f"{'accept' if v and k not in mine else 'ask about'} {k.replace('_', ' ')}" for k, v in change.items())
    act = {"type": "petition_orders", "orders": {k: _code.raw(v, memory, cfg) for k, v in change.items()}}
    if _code.on(cfg):
        act["accept"] = sorted(k for k, v in change.items() if v)
    proposals.append(Proposal("petitions", act,
                              f"petitions to stay: {what} (DF's standing orders answer them)", 6))


def _citizenship_notes(s: dict, cfg: dict, pending: list, notes: list, memory=None) -> None:
    """(0.105.24, 12b) Citizenship petitions waiting. The bridge answers
    temple, guildhall and residency petitions only: agreeing by the
    agreement's flag left a residency applicant a guest in B (0.105.11), so
    agreeing to citizenship that way isn't known to make a citizen. (r10 p1)
    DF's own standing order is how the AI agrees now (_petition_rules):
    while it is set to accept and the AI waits r10p1_orders_sweep_days to see
    whether DF takes the ones that waited before, a note; once DF is seen to
    leave them (or the order can't be reached), a Needs you when the fort
    would take them (under its population target, not closed, the Rules let
    visitors stay), else a note. Applicants who left or died are counted
    apart (nothing to agree to)."""
    cit = [e for e in pending if str(e.get("type") or "").lower() == "citizenship"]
    if not cit:
        return
    gone = [e for e in cit if not _d(e.get("applicant")).get("on_map") or _d(e.get("applicant")).get("dead")]
    here = [e for e in cit if e not in gone]
    tail = f" ({len(gone)} more from visitors who left or died)" if gone else ""
    pt = _d(s.get("petitions"))
    orders = _code.read(pt.get("orders"), memory, cfg)
    po = _d(getattr(memory, "petition_orders", None)) if memory is not None else {}
    if not here:
        notes.append(f"{len(gone)} citizenship petition(s) from visitors who left or died wait on DF's petitions "
                     "screen (nobody to agree to)")
        return
    vamp = [e for e in here if e.get("vampire")]
    names = ", ".join(str(e.get("name")) for e in here[:3] if e.get("name"))
    citizens = int(fort_people(s) or 0)
    target = growth_target(s, cfg)
    wanted = petition_orders_wanted(s, cfg).get("citizenship") == 1 and player_rules(s).get("accept_visitors", True)
    if wanted and len(vamp) < len(here):
        swept = _d(po.get("swept")).get("citizenship")
        before = _l(_d(po.get("before")).get("citizenship"))
        if orders.get("citizenship") == 1 and any(e.get("id") in before for e in here):
            notes.append(f"{len(here) - len(vamp)} citizenship petition(s) waited before DF's standing order was set "
                         "to accept: the AI watches whether DF takes them in by the order")
            return
        if orders.get("citizenship") == 1:
            how = ("DF's standing order, set to accept, takes new ones" + (", and left these" if swept is False else ""))
        elif orders:
            how = "DF's standing order for citizenship isn't set to accept yet"
        else:
            how = ("the bridge can't reach DF's standing order" + (f" ({pt.get('orders_why')})" if pt.get("orders_why")
                                                                 else "")
                   + ", and agreeing outside the screen isn't known to make a citizen")
        ask_player(notes, f"{len(here) - len(vamp)} citizenship petition(s) wait and the fort would take them "
                          f"({citizens} citizens, the target {target}): agree on DF's petitions screen"
                          + (f" ({names})" if names else "") + tail
                          + f" ({how}); meanwhile the applicants stay as visitors and the AI grows the fort by its "
                            "migrants"
                          + (f"; {len(vamp)} of them a vampire: leave that one" if vamp else ""))
    else:
        why = ("a vampire" if wanted else "this fort isn't taking citizens now (closed, at its population target, "
                                          "or the Rules keep visitors out)")
        notes.append(f"{len(here)} citizenship petition(s) wait{tail}: {why}; the AI declines them in time "
                     "(_citizenship_rule)")


def _citizenship_rule(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    """(r10 p1, 12b) Citizenship petitions the fort won't take are declined,
    as petitions to stay are (taken off DF's waiting list: lua answer_petition):
    at once from a visitor who left or died, a vampire, or a closed fort
    (Outsiders -50 or lower); after h9_residency_player_days when the fort is
    at its population target or the Rules keep visitors out (you may still
    agree on DF's petitions screen meanwhile). The ones it would take are
    agreed by DF's own standing order (_petition_rules) or by you on the
    screen (_citizenship_notes says which). Never while DF's petitions screen
    is open or threats can reach the dwarves."""
    pt = _d(s.get("petitions"))
    if "error" in pt:
        return
    cit = [e for e in _l(pt.get("pending")) if isinstance(e, dict) and isinstance(e.get("id"), int)
           and str(e.get("type") or "").lower() == "citizenship"]
    if not cit or pt.get("screen_busy") or _petition_danger(s, cfg):
        return                                   # (said by the residency rule's notes)
    traits = _traits(s) if isinstance(s.get("settings"), dict) else {}
    batch = cfg["residency_batch"]
    wanted = petition_orders_wanted(s, cfg).get("citizenship") == 1 and player_rules(s).get("accept_visitors", True)
    wait = int(_h9(cfg, "h9_residency_player_days"))
    no, why = [], {}
    for e in cit:
        a = _d(e.get("applicant"))
        w = None
        if not a.get("on_map") or a.get("dead"):
            w = "the visitor left or died"
        elif e.get("vampire"):
            w = "a vampire"
        elif residency_stance(traits, cfg) == "decline":
            w = f"the fort keeps to itself (Outsiders {traits.get('outsiders', 0)})"
        elif not wanted and isinstance(e.get("days"), int) and e["days"] >= wait:
            w = f"not taking citizens now, and it waited {wait} days or more"
        if w:
            no.append(e["id"])
            why[w] = why.get(w, 0) + 1
    if not no:
        return
    ids = no[:batch]
    whys = "; ".join(f"{w} ({n})" if n > 1 else w for w, n in sorted(why.items(), key=lambda kv: -kv[1])[:3])
    proposals.append(Proposal("citizenship", {"type": "answer_petition", "ids": ids, "accept": False,
                                              "citizenship": True},
                              f"{len(no)} citizenship petition(s) the fort won't take: {whys}: decline {len(ids)}", 6))


def residency_stance(traits: dict, cfg: dict) -> str:
    """(0.105.9) Outsiders: "accept" petitions to stay from a welcoming fort
    (30 and up), "decline" from a closed one (-50 and below), else "weigh"
    ((r2 h9) a fort between them answers each by its character and room,
    residency_verdict: A3 finding 3, E had 30 waiting, the oldest 78 days)."""
    o = traits.get("outsiders", 0) or 0
    if o >= cfg["residency_accept_outsiders"]:
        return "accept"
    if outsider_orders(traits)["closed"]:          # (review) -50 and below, as DF's standing orders
        return "decline"
    return "weigh"


from util import conf_lookup as _h9  # noqa: E402  (r6 c2) was a copy here


def residency_kind(e: dict) -> str:
    """What a petition to stay comes for (DF's reason): performer, scholar,
    mercenary, monster_hunter, sanctuary ((0.111) DF's seek_sanctuary, flight,
    fear_of_persecution, be_brought_to_safety: was "other", so a vampire asking
    for it didn't hold that order at ask), or other."""
    r = str(_d(e).get("reason") or "").lower()
    if "merc" in r or "warrior" in r:
        return "mercenary"
    if "monster" in r or "hunt" in r or "beast" in r:
        return "monster_hunter"
    if "entertain" in r or "perform" in r:
        return "performer"
    if "stud" in r or "knowledge" in r or "scholar" in r or "research" in r:
        return "scholar"
    if any(w in r for w in ("sanctuary", "flight", "persecution", "safety")):
        return "sanctuary"
    return "other"


def residency_room(s: dict, cfg: dict) -> str | None:
    """(r2 h9) Why the fort has no room for a visitor to stay, or None: beds
    to spare, food and drink a dwarf, not strained (planner_growth)."""
    import outcomes
    m = outcomes.measure(s)
    fb = m.get("free_beds")
    if isinstance(fb, (int, float)) and fb < int(_h9(cfg, "h9_residency_neutral_beds")):
        return f"{int(fb)} spare bed(s)"
    if food_per_dwarf(s) < float(_h9(cfg, "h9_residency_neutral_food_pd")):
        return f"food {food_per_dwarf(s):g} a dwarf"
    dr = m.get("drink_pd")
    if isinstance(dr, (int, float)) and dr < float(_h9(cfg, "h9_residency_neutral_drink_pd")):
        return f"drink {dr:g} a dwarf"
    try:
        from planner_growth import fort_strain
        strain = fort_strain(s, cfg)
    except Exception:  # noqa: BLE001
        strain = []
    if strain:
        return "the fort is strained (" + "; ".join(strain) + ")"
    return None


def residency_verdict(e: dict, s: dict, cfg: dict, stance: str, memory=None) -> tuple:
    """(r2 h9) (accept, why) for one petition to stay. Never a vampire;
    mercenaries and monster hunters only as Militarism takes them. A welcoming
    fort takes the rest; a fort between closed and welcoming takes a visitor
    only with room for one (residency_room), no heist lockout, and the place
    the visitor comes for (a tavern for a performer, a library for a
    scholar); below Outsiders 0 only those (an "other" reason is declined)."""
    e = _d(e)
    if e.get("vampire"):
        return False, "a vampire"
    if _d(e.get("applicant")).get("unit") is None:
        return False, "the visitor can't be found"
    from planner_guests import cursed, full               # (0.111) a known were, or no place left
    if cursed(s, cfg, e.get("applicant")):
        return False, "a werebeast"
    # (0.119) by the line DF's standing orders are held to: the Monastery had 24 residents of 25, its orders off until under 20, and 55
    # times the player was asked to agree to 3 to 13 petitions "this fort would take", which nobody could
    orders = _d(_d(s.get("petitions")).get("orders"))
    by_order = stance == "accept" and _code.on(cfg) and bool(orders)
    no = full(s, cfg, taking=not by_order or _code.taking(orders, PETITION_KINDS[:-1], cfg))
    kind = residency_kind(e)
    fighters = petition_orders_wanted(s, cfg)
    if kind in ("mercenary", "monster_hunter") and not fighters.get(kind):
        return False, f"a {kind.replace('_', ' ')} (Militarism doesn't take them)"
    if stance == "accept":
        return (False, f"no place for another resident ({no})") if no else (True, "a welcoming fort")
    traits = _traits(s) if isinstance(s.get("settings"), dict) else {}
    o = traits.get("outsiders", 0) or 0
    room = residency_room(s, cfg)
    if room:
        return False, f"no room for a guest ({room})"
    if no:
        return False, f"no place for another resident ({no})"
    if memory is not None and heist_lockout(s, memory, cfg):
        return False, "a heist lately: the fort is shut to visitors"
    count = _d(_d(s.get("locations")).get("count"))
    if kind == "performer" and not count.get("INN_TAVERN"):
        return False, "a performer, and the fort has no tavern"
    if kind == "scholar" and not count.get("LIBRARY"):
        return False, "a scholar, and the fort has no library"
    if kind == "other" and o < 0:          # (0.111: not who seeks sanctuary: DF's order takes those from -30 on, likewise)
        return False, f"the fort keeps to itself (Outsiders {o}) and the visitor brings nothing it needs"
    return True, f"Outsiders {o}, room for a guest" + ("" if kind in ("other", "sanctuary") else f", a {kind.replace('_', ' ')}")


def note_residency(s: dict, memory) -> None:
    """(r2 h9) When each petition to stay was first seen (note_cycle): its
    age where the report gives none. (r10 p1) Then DF's petition standing
    orders' bookkeeping (note_petition_orders)."""
    pt = _d(s.get("petitions"))
    if "error" in pt:
        return
    try:
        note_petition_orders(s, memory)
    except Exception:  # noqa: BLE001  (bookkeeping only: the residency ages still go on)
        pass
    ids = {str(e.get("id")) for e in _l(pt.get("pending")) if isinstance(e, dict) and e.get("type") == "Residency"}
    st = getattr(memory, "residency", None)
    if not isinstance(st, dict) or (not ids and "seen" not in st):
        return
    now = abs_tick(s)
    seen = {k: v for k, v in _d(st.get("seen")).items() if k in ids and isinstance(v, int) and v <= now}
    for k in ids:
        seen.setdefault(k, now)
    st["seen"] = seen


def _residency_rule(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    """(0.105.9, 14.1) Petitions to stay (Residency) waited by the hundred in
    every fort (300+ each at y257), whatever the Outsiders slider said: DF's
    standing orders that answer them are out of DFHack's reach (53.16-r3 and,
    in the 15-16 Nov run, 53.17-r1: the report read no standing order).
    The AI answers every one itself (r2 h9: none is left pending):
      * a closed fort declines them, 25 at a time; every fort clears the ones
        whose visitor has left or died;
      * otherwise each is weighed (residency_verdict): declined when the fort
        won't take that visitor (a vampire, a fighter Militarism doesn't
        want; between closed and welcoming: no room, no tavern or library for
        what they came to do);
      * the rest the fort would take. Agreeing by the agreement's flag left
        B's visitor a guest (0.105.11), so with residency_accept_by_flag off
        (the default) they are left to the player's answer on DF's petitions
        screen h9_residency_player_days, then declined, said plainly; with it
        on, one is agreed as a probe and the rest follow once it shows as a
        resident (petitions.residents).
    With the Rules switch "accept visitors" off, none is agreed: they are
    left the same days, then declined. (r10 p1) Citizenship petitions the
    fort won't take are declined first (_citizenship_rule, a rule of its own)."""
    pt = _d(s.get("petitions"))
    if "error" in pt:
        return
    try:
        _citizenship_rule(s, memory, cfg, proposals, notes)
    except Exception as e:  # noqa: BLE001  (its own failure never stops the petitions to stay)
        notes.append(f"rule citizenship failed: {e}")
    pending = [e for e in _l(pt.get("pending")) if isinstance(e, dict) and e.get("type") == "Residency"
               and isinstance(e.get("id"), int)]
    st = _d(memory.residency)
    memory.residency = st
    now = abs_tick(s)
    residents = pt.get("residents")
    # the probe's verdict (a visitor who left before it could show is no verdict)
    probe = _d(st.get("probe"))
    if probe and st.get("works") is None and isinstance(residents, list):
        if probe.get("unit") in residents:
            st["works"] = True
            st["since"] = now
        elif (isinstance(probe.get("tick"), int)
              and now - probe["tick"] >= cfg["residency_probe_days"] * TICKS_PER_DAY):
            # (review) the visitor may have left in the meantime: a second
            # probe before the verdict
            st["tries"] = int(st.get("tries") or 0) + 1
            if st["tries"] < 2:
                st.pop("probe", None)
                probe = {}
            else:
                st["works"] = False
                st["since"] = now
    if (st.get("works") is False and isinstance(st.get("since"), int)
            and now - st["since"] >= cfg["residency_reprobe_days"] * TICKS_PER_DAY):
        st.clear()                                  # a year on: one more probe
        probe = {}
    if not pending:
        return
    # (r10 p1) never under the player's eyes, never while threats reach the dwarves
    if pt.get("screen_busy"):
        notes.append(f"{pt['screen_busy']}: the petitions to stay are answered once it is closed")
        return
    if _petition_danger(s, cfg):
        notes.append(f"{len(pending)} petition(s) to stay wait: answered once no threat can reach the dwarves")
        return
    # (0.118f) he who was told no asks again the next day under a new number (27 Dec: two hunters, 88 answers in half a year): his next no
    # waits, and while it waits he asks nothing new. (0.118p) Only a no waits: whom the fort would take now is taken. One who has left or died is cleared at once, as before
    told = {e.get("unit") for e in _l(pt.get("answered")) if isinstance(e, dict) and e.get("ok") is False and isinstance(e.get("unit"), int)
            and isinstance(e.get("tick"), int) and 0 <= now - e["tick"] < cfg.get("residency_no_again_days", 14) * TICKS_PER_DAY}
    rest = [e for e in pending if _d(e.get("applicant")).get("on_map") and not _d(e.get("applicant")).get("dead") and _d(e.get("applicant")).get("unit") in told]

    def refusable(rows):
        held = [e for e in rows if e in rest]
        if held:
            notes.append(f"{len(held)} petition(s) to stay from visitors told no in the last {cfg.get('residency_no_again_days', 14):g} days wait")
        return [e for e in rows if e not in rest]
    # (r10 p1) why the AI doesn't agree itself, as it stands in this fort
    cant = ("DF's standing orders take in everybody of a kind, so only a fort open to strangers uses them"
            if _code.on(cfg) and not any(_code.read(pt.get("orders"), memory, cfg).get(k) == 1 for k in PETITION_KINDS[:-1])
            else "DF's standing orders take new ones as they come, not these" if _d(pt.get("orders"))
            else "DFHack can't reach DF's standing orders")
    traits = _traits(s) if isinstance(s.get("settings"), dict) else {}
    stance = residency_stance(traits, cfg)
    gone = [e["id"] for e in pending
            if not _d(e.get("applicant")).get("on_map") or _d(e.get("applicant")).get("dead")]
    batch = cfg["residency_batch"]
    if stance == "decline":
        pending = refusable(pending)
        if not pending:
            return
        ids = [e["id"] for e in pending][:batch]
        proposals.append(Proposal("residency", {"type": "answer_petition", "ids": ids, "accept": False,
                                                "residency": True},
                                  f"{len(pending)} petition(s) to stay wait, and this fort keeps to itself "
                                  f"(Outsiders {traits.get('outsiders', 0)}): decline {len(ids)}", 6))
        return
    if gone:
        ids = gone[:batch]
        proposals.append(Proposal("residency", {"type": "answer_petition", "ids": ids, "accept": False,
                                                "residency": True},
                                  f"{len(gone)} petition(s) to stay from visitors who have left or died: "
                                  f"clear {len(ids)}", 7))
        return
    # (r2 h9) every petition weighed: declined now, or one the fort would take
    no, yes, why_no = [], [], {}
    for e in pending:
        ok, why = residency_verdict(e, s, cfg, stance, memory)
        if ok:
            yes.append(e)
        else:
            no.append(e)
            if e not in rest:
                why_no[why] = why_no.get(why, 0) + 1
    no = refusable(no)
    if no:
        ids = [e["id"] for e in no][:batch]
        whys = "; ".join(f"{w} ({n})" if n > 1 else w for w, n in sorted(why_no.items(), key=lambda kv: -kv[1])[:3])
        proposals.append(Proposal("residency", {"type": "answer_petition", "ids": ids, "accept": False,
                                                "residency": True},
                                  f"{len(no)} petition(s) to stay the fort won't take "
                                  f"(Outsiders {traits.get('outsiders', 0)}): {whys}: decline {len(ids)}", 6))
        return
    here = yes
    if not here:
        return
    works = st.get("works")
    agree_ok = cfg["residency_accept_by_flag"] and player_rules(s).get("accept_visitors", True) and works is not False
    if not agree_ok:
        # the AI can't make a resident: they wait for you a while, then are declined
        wait = int(_h9(cfg, "h9_residency_player_days"))
        # a petition's age: DF's (the report's days), else since the AI first saw it (note_residency)
        seen = _d(st.get("seen"))

        def age(e):
            d = e.get("days")
            if isinstance(d, int) and not isinstance(d, bool):
                return d
            t = seen.get(str(e["id"]))
            return (now - t) // TICKS_PER_DAY if isinstance(t, int) and t <= now else 0
        old = refusable([e for e in here if age(e) >= wait])
        if old:
            ids = [e["id"] for e in old][:batch]
            proposals.append(Proposal("residency", {"type": "answer_petition", "ids": ids, "accept": False,
                                                    "residency": True},
                                      f"{len(old)} petition(s) to stay waited {wait} days or more on DF's petitions "
                                      f"screen for you; the AI can't agree to them ({cant}, and agreeing outside "
                                      "the screen leaves the visitor a guest): "
                                      f"decline {len(ids)} rather than leave them waiting", 7))
            return
        if not player_rules(s).get("accept_visitors", True):
            notes.append(f"{len(here)} petition(s) to stay wait and the Rules keep visitors out: declined after "
                         f"{wait} days unless you answer them on DF's petitions screen")
            return
        ask_player(notes, f"{len(here)} petition(s) to stay from visitors this fort would take: agree to them on "
                          f"DF's petitions screen within {wait} days of their asking; the AI can't ({cant}, "
                          "and agreeing from outside the screen leaves the visitor a "
                          "guest); meanwhile it declines the ones it wouldn't take and, after that, these")
        return
    if works is None and not probe:
        e = here[0]
        proposals.append(Proposal("residency", {"type": "answer_petition", "id": e["id"], "accept": True,
                                                "residency": True},
                                  f"{'a welcoming fort' if stance == 'accept' else 'room for a guest'} "
                                  f"(Outsiders {traits.get('outsiders', 0)}): agree to "
                                  f"{e.get('name') or 'a visitor'}'s petition to stay (the first: the AI watches "
                                  "that DF makes them a resident)", 6))
        return
    if works is None:
        return                                  # waiting on the probe
    ids = [e["id"] for e in here][:batch]
    proposals.append(Proposal("residency", {"type": "answer_petition", "ids": ids, "accept": True,
                                            "residency": True},
                              f"{'a welcoming fort' if stance == 'accept' else 'room for guests'} "
                              f"(Outsiders {traits.get('outsiders', 0)}): agree to {len(ids)} petition(s) to stay", 6))


CLOSABLE_LOCATIONS = ("INN_TAVERN", "TEMPLE", "LIBRARY", "GUILDHALL")
# (item6, the player 26 Nov: "open") these stay open to visitors except in a
# fort that keeps to itself (the player's Outsiders slider) or while a visitor's
# killing holds (visitor_danger); one the AI shut before is opened again
LIBRARY_OPEN = ("LIBRARY",)


HEISTS_KEEP = 20            # (0.105.24) heists remembered (each [tick, who])


def note_heists(state: dict, memory, events: list) -> int:
    """(0.105.24) Artifact heists and visitors' killings, from the bridge's
    events, one a thief a day. A heist is DF's "X was spotted sneaking
    around! "You will not stand between me and <artifact>!"" (a snatcher or a
    raider fleeing says other words). A citizen killed by a visitor counts
    too, unless the citizen was berserk (C, E, F, 2 Nov: three failed moods
    went berserk and the bards and poets fought back) or the killer died
    first (an old wound, not a visitor about now). 2-5 Nov forensics: 34
    citizens killed by outsiders; 24 by artifact thieves, most of whom had
    come in as visitors (19 of 23 asked the mayor for a meeting first)."""
    now = abs_tick(state)
    day = now // TICKS_PER_DAY
    have = {(int(t[0]) // TICKS_PER_DAY, str(t[1])) for t in memory.heists
            if isinstance(t, list) and len(t) == 2 and isinstance(t[0], int)}
    n = 0
    for e in events or []:
        if not isinstance(e, dict):
            continue
        who = None
        if e.get("kind") == "report":
            text = " ".join(str(e.get("text") or "").split())
            if "sneaking around" in text and "stand between me and" in text:
                who = text.split(" was spotted")[0].replace("The ", "", 1)[:40]
        elif (citizen_death(e)        # (r5 p2) no ghost laid to rest
                and e.get("killer_visitor") and not e.get("killer_dead")
                # (item18) never a beast's or night creature's kill: the bridge
                # once set killer_visitor on every killer (DF's uninvited flag)
                and e.get("killer_kind") in (None, "outsider", "citizen")
                and str(e.get("mood") or "").lower() != "berserk"):
            who = str(e.get("killer") or "a visitor").split(",")[0][:40]
        if e.get("kind") == "report":
            # (r1 g7) the artifact a spotted hero named is sought: the locations
            # stay shut while it is in the fort (claimed_shut)
            art = sought_artifact(e.get("text"))
            if art and isinstance(now, int):
                sought = dict(_d(getattr(memory, "artifacts_sought", None)))
                sought[art] = now
                keep = int(PLANNER_CONFIG.get("g7_sought_keep_max", 30) or 30)
                memory.artifacts_sought = dict(sorted(sought.items(), key=lambda kv: kv[1])[-keep:])
        if not who:
            continue
        if e.get("kind") != "report":
            # (item6) a killing kept apart too: the library shuts only for this (visitor_danger)
            # (0.111) also when the same one was spotted as a thief that day: he was in `have`, his killing in no book
            kills = [k for k in _l(getattr(memory, "visitor_kills", None)) if isinstance(k, list) and len(k) == 2]
            if not any(isinstance(k[0], int) and k[0] // TICKS_PER_DAY == day and k[1] == who for k in kills):
                memory.visitor_kills = (kills + [[now, who]])[-HEISTS_KEEP:]
        if (day, who) in have:
            continue
        have.add((day, who))
        memory.heists.append([now, who])
        n += 1
    memory.heists = [t for t in memory.heists if isinstance(t, list) and len(t) == 2][-HEISTS_KEEP:]
    return n


def visitor_danger(s: dict, memory, cfg: dict):
    """(item6) A live danger from visitors: the last visitor's killing of one
    of the fort's own ([tick, who], note_heists) within heist_lockout_days, or
    None. Never with the Rules switch heist_lockout off. Only this shuts a
    library to visitors (LIBRARY_OPEN): the player (26 Nov) wants visiting
    scholars to come and write, so a heist, a stranger's meeting, a claimed
    artifact or the mayor's rest leave the library open."""
    days = heist_lockout_days(s, cfg, memory)
    if days <= 0 or (isinstance(s.get("settings"), dict) and not player_rules(s)["heist_lockout"]):
        return None
    now = abs_tick(s)
    if not isinstance(now, int):
        return None
    recent = [k for k in _l(getattr(memory, "visitor_kills", None)) if isinstance(k, list) and len(k) == 2
              and isinstance(k[0], int) and 0 <= now - k[0] < days * TICKS_PER_DAY]
    return max(recent, key=lambda k: k[0]) if recent else None


def sought_artifact(text) -> str:
    """(r1 g7) The artifact a spotted hero names: "...was spotted sneaking
    around!  "You will not stand between me and Nettlewalk!"" -> "Nettlewalk";
    "" for any other text."""
    t = " ".join(str(text or "").split())
    key = "stand between me and "
    if "sneaking around" not in t or key not in t:
        return ""
    name = t.split(key, 1)[1]
    for end in ('!"', '!', '"'):
        name = name.split(end, 1)[0]
    return name.strip()[:60]


def artifacts_at_risk(s: dict, memory, cfg: dict):
    """(r1 g7) The artifacts in the fort that someone may come for: claimed by
    another civ (DF's entity_claims), by a historical figure from afar
    (remote_claims, `sought`; with g7_hf_claims_risk) or named by a spotted
    hero within g7_sought_keep_days ("You will not stand between me and X").
    A list of {name, why} (with "a claimed artifact" stand-ins for ones the
    report counts but doesn't list), or None without an artifacts report.
    B (16 Nov): ~19 artifacts other civs claimed; every claim sent a hero who
    came in as a guest (Itvid y258, Len Karaura y262); F's Nettlewalk was
    claimed by no civ, and heroes came for it too."""
    a = _d(s.get("artifacts"))
    if not a or not isinstance(a.get("artifacts"), list):
        return None
    now = abs_tick(s)
    keep = int(cfg.get("g7_sought_keep_days", 1008) or 0) * TICKS_PER_DAY
    sought = {str(k).lower() for k, t in _d(getattr(memory, "artifacts_sought", None)).items()
              if isinstance(t, int) and isinstance(now, int) and 0 <= now - t < keep}
    hf = cfg.get("g7_hf_claims_risk", True)
    out = []
    for r in _l(a.get("artifacts")):
        if not isinstance(r, dict):
            continue
        name = str(r.get("name") or "an artifact")
        if r.get("claimed_by"):
            out.append({"name": name, "why": "claimed by " + ", ".join(str(w) for w in _l(r["claimed_by"])[:2])})
        elif hf and isinstance(r.get("sought"), int) and r["sought"] > 0:
            out.append({"name": name, "why": "claimed by someone from afar"})
        elif name.lower() in sought:
            out.append({"name": name, "why": "a hero came for it"})
    c = _d(a.get("counts"))
    n = c.get("at_risk") if hf and isinstance(c.get("at_risk"), int) else c.get("claimed")
    listed = sum(1 for x in out if x["why"] != "a hero came for it")
    if isinstance(n, int) and not isinstance(n, bool) and n > listed:
        out += [{"name": "a claimed artifact", "why": "claimed (not listed)"}] * (n - listed)
    return out


def note_artifact_risk(s: dict, memory, cfg: dict) -> None:
    """(r1 g7) The artifacts at risk, kept from a fresh artifacts report
    (claimed_shut holds on it between reports): {seen, n, names}, or
    {clear} when the report shows none. No report: memory unchanged."""
    risk = artifacts_at_risk(s, memory, cfg)
    now = abs_tick(s)
    if risk is None or not isinstance(now, int):
        return
    if risk:
        memory.artifact_risk = {"seen": now, "n": len(risk),
                                "names": [f"{x['name']} ({x['why']})" for x in risk[:3]]}
    else:
        memory.artifact_risk = {"clear": now} if _d(getattr(memory, "artifact_risk", None)).get("seen") else {}


def claimed_shut(s: dict, memory, cfg: dict):
    """(r1 g7) Keep visitors out while artifacts someone may come for are in
    the fort: {n, names}, or None. Whatever Outsiders says (a welcoming fort
    too: B was Outsiders +60 and let its killers in as guests); never with
    g7_claimed_shut off or the Rules switch heist_lockout off. From this
    cycle's artifacts report, else the last one (memory.artifact_risk)
    within g7_risk_hold_days.
    Why shut rather than hand the artifacts back: DF has no way for the fort
    to return an artifact (it can't be traded or given to a visitor), and a
    shut location costs only the visitors' company; the claimed artifacts
    were the player's (in the world before the AI) and are left where they
    are."""
    if not cfg.get("g7_claimed_shut", True):
        return None
    if isinstance(s.get("settings"), dict) and not player_rules(s)["heist_lockout"]:
        return None
    risk = artifacts_at_risk(s, memory, cfg)
    if risk is not None:
        if not risk:
            return None
        return {"n": len(risk), "names": [f"{x['name']} ({x['why']})" for x in risk[:3]]}
    w = _d(getattr(memory, "artifact_risk", None))
    now = abs_tick(s)
    hold = int(cfg.get("g7_risk_hold_days", 7) or 0) * TICKS_PER_DAY
    if isinstance(w.get("seen"), int) and isinstance(now, int) and 0 <= now - w["seen"] < hold:
        return {"n": int(w.get("n") or 1), "names": [str(x) for x in _l(w.get("names"))]}
    return None


def heist_lockout_days(s: dict, cfg: dict, memory=None) -> int:
    """(0.105.26) How long a heist shuts the locations to visitors:
    `heist_lockout_days` (168), but `heist_lockout_days_welcoming` (28) in a
    fort whose point is visitors (Outsiders `visitor_shut_welcoming`, 100, or
    more: the Merchant city, shut half a year a heist before). 0: never."""
    days = int(cfg.get("heist_lockout_days") or 0)
    traits = _traits(s) if isinstance(s.get("settings"), dict) else {}
    from planner_petitions import open_fort      # (0.110) a fort open to all visitors: likewise
    if days > 0 and (int(traits.get("outsiders", 0) or 0) >= int(cfg.get("visitor_shut_welcoming") or 100) or open_fort(s, cfg, memory)):
        days = min(days, int(cfg.get("heist_lockout_days_welcoming", 28) or 0))
    return days


def heist_lockout(s: dict, memory, cfg: dict):
    """(0.105.24) The last heist still inside the lockout ([tick, who]), or None.
    (0.105.24) None too while the Rules switch heist_lockout is off.
    (0.105.26) The lockout's length: heist_lockout_days (shorter in a welcoming fort)."""
    days = heist_lockout_days(s, cfg, memory)
    if days <= 0:
        return None
    if isinstance(s.get("settings"), dict) and not player_rules(s)["heist_lockout"]:
        return None
    now = abs_tick(s)
    recent = [t for t in _l(getattr(memory, "heists", None)) if isinstance(t, list) and len(t) == 2
              and isinstance(t[0], int) and 0 <= now - t[0] < days * TICKS_PER_DAY]
    return max(recent, key=lambda t: t[0]) if recent else None


def mayor_meetings(s: dict, first: str = "") -> tuple:
    """(0.105.24) The meetings of the noble who hears complaints (`first`: the
    start of their name, "" for any noble): (under way, waiting, with visitors)."""
    m = _d(s.get("meetings"))
    acts = [a for a in _l(m.get("activities")) if isinstance(a, dict)
            and (not first or first in str(a.get("noble") or ""))]
    waiting = int(m.get("requests") or 0)
    # (0.105.26) residents (living here, not citizens) aren't visitors come to ask
    vis = (max(0, int(m.get("requests_visitors") or 0) - int(m.get("requests_residents") or 0))
           + sum(1 for a in acts if a.get("visitor") and not a.get("resident")))
    return acts, waiting, vis


def _complaint_holder(s: dict):
    """(0.105.24) The mayor (or expedition leader): (office code, [names]), or None."""
    offices = _d(_d(s.get("offices")).get("offices"))
    return next(((code, _l(_d(offices.get(code)).get("held"))) for code in ("MAYOR", "EXPEDITION_LEADER")
                 if _l(_d(offices.get(code)).get("held"))), None)


def visitor_shut(s: dict, memory, cfg: dict):
    """(0.105.24) The mayor's rest from visitors, or None. It starts when the
    mayor's meetings (under way and waiting) are mostly with visitors
    (`visitor_shut_share`, at least `visitor_shut_meetings_min`) while
    `visitor_shut_unheard_min` citizens went unable to complain lately; it
    lasts `visitor_shut_days`, then the locations open and it is looked at
    afresh. Never with the Rules switch shut_to_visitors off, nor in a fort
    whose point is visitors (Outsiders `visitor_shut_welcoming` or more: the
    Merchant city).
    (0.105.26) Changes no memory (plan() never does): the rest under way is a
    copy of memory.visitor_shut; a new one comes back with "new": True, and
    the rule carries it on its location_access action, which record() keeps
    only when the shut went through (a shut held back by a cooldown, the
    action limit or the halt starts no clock). After the AI reopened (memory
    {"reopened", "unheard_at"}) it shuts again only for complaints made
    since: "unable to complain" lingers in the census (its 28 days), so the
    count at the reopen alone shut it again right away. Residents meeting
    the mayor aren't visitors (mayor_meetings)."""
    w = memory.visitor_shut if isinstance(getattr(memory, "visitor_shut", None), dict) else {}
    traits = _traits(s) if isinstance(s.get("settings"), dict) else {}
    if isinstance(s.get("settings"), dict) and not player_rules(s)["shut_to_visitors"]:
        return None
    if int(traits.get("outsiders", 0) or 0) >= cfg["visitor_shut_welcoming"]:
        return None
    now = abs_tick(s)
    until = w.get("until")
    if isinstance(until, int) and int(w.get("tick") or 0) <= now:
        if now < until:
            return dict(w)
        return None             # over: the locations open first (record or note_locations then forget it)
    from planner_society import _cause_citizens     # (13c) the stress census lives there
    unheard = _cause_citizens(s, "UnableComplain")
    if unheard < cfg["visitor_shut_unheard_min"]:
        return None
    back = w.get("reopened")
    if isinstance(back, int) and 0 <= now - back:
        census = int(_d(_d(s.get("needs")).get("stress_causes")).get("days") or 28)
        # the census still holds thoughts from before the reopen: only those
        # past the count then are surely new (each citizen counted once)
        if now - back < census * TICKS_PER_DAY and unheard - int(w.get("unheard_at") or 0) < cfg["visitor_shut_unheard_min"]:
            return None
    holder = _complaint_holder(s)
    name = str(holder[1][0]) if holder else ""
    acts, waiting, vis = mayor_meetings(s, name.split(" ")[0] if name else "")
    total = len(acts) + waiting
    if vis < cfg["visitor_shut_meetings_min"] or total <= 0 or vis < cfg["visitor_shut_share"] * total:
        return None
    return {"tick": now, "until": now + int(cfg["visitor_shut_days"]) * TICKS_PER_DAY,
            "visitors": vis, "meetings": total, "unheard": unheard, "new": True}


def strangers_seeking(s: dict) -> list:
    """(0.105.30 live fixes) Strangers seeking a meeting with a noble now (under
    way or waiting): visitors not of the fort's race and not residents (the
    bridge's meetings: activities' `stranger`, `strangers` waiting). Their
    names, or "a stranger" for each one the report doesn't name."""
    m = _d(s.get("meetings"))
    out = [str(a.get("actor") or "a stranger") for a in _l(m.get("activities"))
           if isinstance(a, dict) and a.get("stranger")]
    named = [str(x) for x in _l(m.get("strangers")) if x]
    out += named
    n = m.get("requests_strangers")
    if isinstance(n, int) and not isinstance(n, bool) and n > len(named):
        out += ["a stranger"] * (n - len(named))
    return out


def stranger_shut(s: dict, memory, cfg: dict):
    """(0.105.30 live fixes) The wary days after a stranger sought a meeting
    ({seen, who, until}), or None. 2-5 Nov: 19 of 23 thieves asked the mayor
    for a meeting first; E (8 Nov) was asked by a weasel woman from 13:44 and
    she struck at 13:51 (3 citizens dead). The tavern, temples, library and
    guildhalls are shut to visitors for `stranger_shut_days` after the last
    such meeting seen (note_locations keeps it), only below Outsiders
    `stranger_shut_outsiders` (the Merchant city stays open), and never with
    the Rules switch heist_lockout off."""
    traits = _traits(s) if isinstance(s.get("settings"), dict) else {}
    if int(traits.get("outsiders", 0) or 0) >= int(cfg.get("stranger_shut_outsiders", 50)):
        return None
    if isinstance(s.get("settings"), dict) and not player_rules(s)["heist_lockout"]:
        return None
    days = int(cfg.get("stranger_shut_days", 7) or 0)
    w = getattr(memory, "stranger_shut", None)
    now = abs_tick(s)
    if days <= 0 or not isinstance(w, dict) or not isinstance(w.get("seen"), int) or not isinstance(now, int):
        return None
    if not 0 <= now - w["seen"] < days * TICKS_PER_DAY:
        return None
    return dict(w, until=w["seen"] + days * TICKS_PER_DAY)


def location_stale(s: dict, memory, cfg: dict, loc_id: int) -> bool:
    """(0.105.26) A location the AI shut that reads open: is the report older
    than the shut? The locations section is cached (2 days), and before
    0.105.26 a shut didn't clear it, so the next cycles read the old "open",
    took it for the player's doing and never reopened it (locations_yours).
    Stale when the section was built (its `built` tick) no later than the
    AI's last action on it; from an older bridge (no `built`), when it reads
    open within `location_stale_days` of that action."""
    t = _d(getattr(memory, "locations_acted", None)).get(str(loc_id))
    if not isinstance(t, int):
        return False
    built = _d(s.get("locations")).get("built")
    if isinstance(built, int):
        return built <= t
    return abs_tick(s) - t < int(cfg.get("location_stale_days", 4)) * TICKS_PER_DAY


def note_locations(s: dict, memory, cfg: dict) -> None:
    """(0.105.26) The locations' bookkeeping, from a fresh report before
    planning (moved out of plan(), which never changes memory): one the AI
    shut that you opened again (in a report built since the shut) is yours,
    forgotten and never shut again; the mayor's rest over with nothing of the
    AI's left shut (you opened them, or they opened already) is forgotten,
    leaving the reopen's mark for the complaints counted then."""
    # (0.105.30 live fixes) a stranger seeking a meeting: when, and who (stranger_shut)
    who = strangers_seeking(s)
    if who and isinstance(abs_tick(s), int):
        memory.stranger_shut = {"seen": abs_tick(s), "who": who[0][:60], "n": len(who)}
    note_artifact_risk(s, memory, cfg)          # (r1 g7) the artifacts someone may come for
    from planner_taverns import owned           # (0.110) those whose doors are decided there are left alone here
    others = owned(s, cfg, memory)
    locs = [e for e in _l(_d(s.get("locations")).get("list"))
            if isinstance(e, dict) and isinstance(e.get("id"), int) and isinstance(e.get("flags"), list) and e["id"] not in others]
    if not locs:
        return
    mine = [i for i in (memory.locations_closed or []) if isinstance(i, int)]
    # (0.106 homes) one made citizens-only: opened to residents again is yours too; with that
    # rule off, one that lets residents in as it did before is as you had it
    from planner_comfort import access_book, on
    from planner_petitions import open_fort      # (0.110 4.4) off: the owner's citizens only stands
    acc, ours = access_book(memory), on(cfg, "homes_citizens_only") and not open_fort(s, cfg, memory)
    yours = {e["id"] for e in locs if e["id"] in mine
             and ("VISITORS_ALLOWED" in e["flags"]
                  or (ours and str(e["id"]) in acc and "NON_CITIZENS_ALLOWED" in e["flags"]))
             and not location_stale(s, memory, cfg, e["id"])}
    for e in locs:
        was = acc.get(str(e["id"]))
        if was and e["id"] in yours:
            del acc[str(e["id"])]
        elif was and not ours and not location_stale(s, memory, cfg, e["id"]) \
                and ("NON_CITIZENS_ALLOWED" in e["flags"]) == was[1]:
            del acc[str(e["id"])]
            if not was[0]:                  # visitors were shut out by you: not the AI's to open
                memory.locations_closed = mine = [i for i in mine if i != e["id"]]
    if yours:
        memory.locations_closed = [i for i in mine if i not in yours]
        memory.locations_yours = sorted(set(memory.locations_yours or []) | yours)
        mine = memory.locations_closed
        # (0.105.51) when: a theft after it shuts it again (yours_since)
        if isinstance(abs_tick(s), int):
            memory.locations_yours_at = dict(_d(getattr(memory, "locations_yours_at", None)),
                                             **{str(i): abs_tick(s) for i in yours})
    w = memory.visitor_shut if isinstance(getattr(memory, "visitor_shut", None), dict) else {}
    now = abs_tick(s)
    # (0.111) an open fort's rest is ended by planner_taverns.note, once its doors stand open again
    if isinstance(w.get("until"), int) and now >= w["until"] and not (others and open_fort(s, cfg, memory)):
        held = [e["id"] for e in locs if e["id"] in mine and "VISITORS_ALLOWED" not in e["flags"]]
        if not held:
            from planner_society import _cause_citizens
            memory.visitor_shut = {"reopened": now, "unheard_at": _cause_citizens(s, "UnableComplain")}
    acted = _d(getattr(memory, "locations_acted", None))
    stale = int(cfg.get("location_stale_days", 4)) * TICKS_PER_DAY
    memory.locations_acted = {k: t for k, t in acted.items() if isinstance(t, int) and 0 <= now - t < max(stale, TICKS_PER_YEAR)}


def yours_since(memory, loc_id: int) -> int:
    """(0.105.51) When a location the AI shut was found opened by you (0:
    before 0.105.51, unknown)."""
    t = _d(getattr(memory, "locations_yours_at", None)).get(str(loc_id))
    return t if isinstance(t, int) and not isinstance(t, bool) else 0


LOCATION_WORDS = {"INN_TAVERN": "tavern", "TEMPLE": "temple", "LIBRARY": "library", "GUILDHALL": "guildhall"}


def _location_words(locs: list, ids) -> str:
    """(0.105.24) "the tavern, 2 temples and the library", in plain words."""
    n = {}
    for e in locs:
        if e["id"] in ids and e.get("type") in LOCATION_WORDS:
            n[e["type"]] = n.get(e["type"], 0) + 1
    parts = [(f"the {LOCATION_WORDS[k]}" if c == 1 else f"{c} {LOCATION_WORDS[k]}s")
             for k, c in sorted(n.items(), key=lambda kv: CLOSABLE_LOCATIONS.index(kv[0]))]
    return (", ".join(parts[:-1]) + " and " + parts[-1]) if len(parts) > 1 else (parts[0] if parts else "")


def _location_access_rule(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    """(0.105.12, 14.1 step 4) A closed fort (Outsiders -50 or lower: the
    Hermit hold, the War-hold) keeps its tavern, temples, library and
    guildhalls to its own: visitors not allowed (DF's location screen;
    residents still welcome; a hospital always open). A fort that opens up
    again gets back the ones the AI shut. Why: at y257 the Hermit hold had the
    most visitors of the six (92), Outsiders -150 showing nothing.
    (0.105.24) Any fort does the same for `heist_lockout_days` after an
    artifact heist or a visitor's killing (note_heists): the 2-5 Nov thieves
    were visitors first; D, shut at 23:06 2 Nov, had 8 heists before and none
    after, and A's later thieves all came from the map's edge, where the
    gate and the squad meet them. Then the ones the AI shut open again.
    (0.105.24) The lockout has its Rules switch (heist_lockout; off, a
    lockout under way is lifted); and the same locations shut for
    `visitor_shut_days` when the mayor is swamped by visitors (visitor_shut,
    its switch shut_to_visitors). Shut while either holds, the longer
    winning; one the player shut is never the AI's to open.
    (item6, the player 26 Nov) A library stays open to visitors (visiting
    scholars write there) but in a fort that keeps to itself or while a
    visitor's killing holds (visitor_danger); one the AI shut is reopened."""
    from planner_taverns import owned           # (0.110) those whose doors are decided there are left alone here
    others = owned(s, cfg, memory)
    locs = [e for e in _l(_d(s.get("locations")).get("list"))
            if isinstance(e, dict) and isinstance(e.get("id"), int) and isinstance(e.get("flags"), list) and e["id"] not in others]
    if not locs:
        return
    traits = _traits(s) if isinstance(s.get("settings"), dict) else {}
    closed = outsider_orders(traits)["closed"]
    # (0.106 homes; the player, 26 Nov 20:32, in place of "libraries open") citizens only in
    # every fort: a location you opened again stays yours, but for a theft since (the lockout)
    from planner_comfort import access_book, on
    from planner_petitions import open_fort
    ours = on(cfg, "homes_citizens_only") and not open_fort(s, cfg, memory)
    lock = None if closed else heist_lockout(s, memory, cfg)
    was = dict(memory.visitor_shut) if isinstance(getattr(memory, "visitor_shut", None), dict) else {}
    was = was if isinstance(was.get("until"), int) else {}
    swamp = None if closed or ours else visitor_shut(s, memory, cfg)
    wary = None if closed or ours else stranger_shut(s, memory, cfg)       # (0.105.30 live fixes)
    # (0.111) never in a fort open to all visitors (the owner, 25 Dec: claimed artifacts shut no open door)
    claimed = None if closed or ours or open_fort(s, cfg, memory) else claimed_shut(s, memory, cfg)     # (r1 g7) artifacts heroes come for
    danger = None if closed else visitor_danger(s, memory, cfg)    # (item6) the library's one reason
    lib_shut = bool(closed or ours or danger)
    now = abs_tick(s)
    mine = [i for i in (memory.locations_closed or []) if isinstance(i, int)]
    # (item6) a library the AI shut, opened again unless the fort keeps to itself or a killer visitor holds
    lib_open = [] if lib_shut else [e["id"] for e in locs if e["id"] in mine and e.get("type") in LIBRARY_OPEN
                                    and "VISITORS_ALLOWED" not in e["flags"]]
    # (0.105.26) plan() changes no memory: one the AI shut and you opened again
    # (in a report built since) is yours, left alone here and forgotten by
    # note_locations; one that reads open in a report older than the AI's own
    # shut is that old report: neither yours nor shut again
    stale = {i for i in mine if location_stale(s, memory, cfg, i)}
    acc = access_book(memory)
    yours = {e["id"] for e in locs if e["id"] in mine and e["id"] not in stale
             and ("VISITORS_ALLOWED" in e["flags"]
                  or (ours and str(e["id"]) in acc and "NON_CITIZENS_ALLOWED" in e["flags"]))}
    if not ours:
        # (0.106 homes) the rule switched off: each location lets in again exactly whom it did
        # (visitors not while a cause above still shuts them out)
        cause = bool(closed or lock or swamp or wary or claimed)
        back = [(e["id"], bool(acc[str(e["id"])][0] and not cause)) for e in locs
                if str(e["id"]) in acc and acc[str(e["id"])][1] and e["id"] in mine and e["id"] not in stale
                and "NON_CITIZENS_ALLOWED" not in e["flags"]]
        if back:
            vis = back[0][1]
            ids = [i for i, v in back if v == vis]
            proposals.append(Proposal("location_access", {"type": "location_access", "ids": ids, "visitors": vis,
                                                          "non_citizens": True},
                                      f"locations are no longer for citizens only: {_location_words(locs, set(ids))} "
                                      f"let residents{' and visitors' if vis else ''} in again, as before", 6))
            return
    if closed or ours or lock or swamp or wary or claimed:
        # (review) one the AI shut and you opened again is yours: forgotten, never shut again
        left_open = set(memory.locations_yours or []) | yours
        if lock and not closed:
            # (0.105.51) a thief struck since you opened it: shut again (thieves come as
            # guests). E (15 Nov): its taverns, temple and library were "yours" since
            # y251 and stayed open through every theft; only the guildhall shut, and
            # three tavern fights followed (~26 visitors drawn in)
            left_open -= {i for i in left_open if i not in yours and yours_since(memory, i) < lock[0]}
        let_in = {"VISITORS_ALLOWED", "NON_CITIZENS_ALLOWED"} if ours else {"VISITORS_ALLOWED"}
        shut = [e["id"] for e in locs if e.get("type") in CLOSABLE_LOCATIONS and let_in & set(e["flags"])
                and e["id"] not in left_open and e["id"] not in stale
                and (lib_shut or e.get("type") not in LIBRARY_OPEN)]
        lock_left = (heist_lockout_days(s, cfg, memory) - (now - lock[0]) // TICKS_PER_DAY) if lock else 0
        swamp_left = -(-(int(swamp["until"]) - now) // TICKS_PER_DAY) if swamp else 0
        wary_left = -(-(int(wary["until"]) - now) // TICKS_PER_DAY) if wary else 0
        # (0.105.24) the mayor's rest said while it lasts, with what is shut
        # (0.105.26) a new one only with something to shut (it starts when the shut goes through)
        held = [i for i in mine if i not in yours and i not in lib_open]
        if lib_open:
            # (item6) no visitor_shut carried: the mayor's rest under way is left as it is
            proposals.append(Proposal("location_access", {"type": "location_access", "ids": lib_open, "visitors": True},
                                      f"libraries stay open to visitors (visiting scholars come to write; only a "
                                      f"visitor's killing shuts them): {_location_words(locs, set(lib_open))} "
                                      f"({len(lib_open)} location(s)) the AI closed let visitors in again", 6))
        if swamp and not closed and swamp_left >= lock_left and (shut or (held and not swamp.get("new"))):
            notes.append(f"visitors kept out of {_location_words(locs, set(shut) | set(held)) or 'the locations'} "
                         f"for {max(1, swamp_left)} more day(s) (residents still welcome): {swamp.get('visitors')} "
                         f"of the mayor's {swamp.get('meetings')} meetings were with visitors (performers and "
                         f"scholars asking to stay) and {swamp.get('unheard')} citizens couldn't lodge a complaint; "
                         "the Rules switch \"Shut to visitors when mayor swamped\" turns this off")
        # (0.105.30 live fixes) the wary days after a stranger sought a meeting, said while they hold
        if claimed and not closed and not lock and held and not shut:
            notes.append(f"visitors kept out of {_location_words(locs, set(held)) or 'the locations'} while "
                         f"{claimed['n']} artifact(s) someone may come for lie in the fort "
                         f"({'; '.join(claimed['names'][:2])}): heroes come for them as guests. The Rules "
                         "switch \"Shut to visitors a while after a theft\" turns this off")
        if wary and not closed and not lock and not claimed and (shut or held):
            notes.append(f"a stranger ({wary.get('who') or 'a visitor not of the fort'}) sought a meeting with the "
                         f"mayor: visitors kept out of {_location_words(locs, set(shut) | set(held)) or 'the locations'} "
                         f"for {max(1, wary_left)} more day(s) (residents still welcome; 19 of 23 thieves asked for a "
                         "meeting first). The Rules switch \"Shut to visitors a while after a theft\" turns this off")
        if shut:
            if closed:
                why = f"this fort keeps to itself (Outsiders {traits.get('outsiders', 0)})"
            elif ours and not lock:
                why = "taverns, temples and libraries are for the citizens (artifact hunters, spies and hidden weres come as visitors)"
            elif lock and lock_left >= max(swamp_left, wary_left):
                why = (f"a thief or a violent visitor ({lock[1]}) struck: visitors kept out "
                       f"for {max(1, lock_left)} more day(s) (thieves came as guests)")
            elif claimed:
                why = (f"{claimed['n']} artifact(s) in the fort are claimed or sought "
                       f"({'; '.join(claimed['names'][:2])}): heroes come for them as guests (B, y262: one "
                       "killed 19 citizens in 65 seconds), so visitors are kept out while they are here, "
                       "whatever Outsiders says")
            elif wary and wary_left >= swamp_left:
                why = (f"a stranger ({wary.get('who') or 'a visitor not of the fort'}) seeks a meeting with the "
                       f"mayor (19 of 23 thieves did first): visitors kept out for {max(1, wary_left)} day(s)")
            else:
                why = (f"the mayor is swamped by visitors ({swamp.get('visitors')} of {swamp.get('meetings')} "
                       f"meetings; {swamp.get('unheard')} citizens couldn't lodge a complaint): visitors kept "
                       f"out for {max(1, swamp_left)} day(s) so the citizens are heard")
            action = {"type": "location_access", "ids": shut, "visitors": False}
            if ours:                 # DF's "citizens only": residents out too
                action["non_citizens"] = False
                action["ours"] = [i for i in shut if i in mine]
            if swamp and swamp.get("new") and not closed:
                # (0.105.26) the mayor's rest, kept by record() when the shut goes through
                action["visitor_shut"] = {k: v for k, v in swamp.items() if k != "new"}
            proposals.append(Proposal("location_access", action,
                                      f"{why}: {_location_words(locs, set(shut))} ({len(shut)} location(s)) "
                                      + ("for the citizens only" if ours else
                                         "closed to visitors (residents still welcome)"),
                                      3 if lock or wary or claimed else 5 if swamp and not closed else 6))
        return
    reopen = [e["id"] for e in locs if e["id"] in mine and "VISITORS_ALLOWED" not in e["flags"]
              and acc.get(str(e["id"]), [True])[0]]
    if not reopen:
        return                                    # (0.105.26) nothing held: note_locations forgets the mayor's rest
    rules_ = player_rules(s) if isinstance(s.get("settings"), dict) else {}
    why = [f"Outsiders {traits.get('outsiders', 0)}"]
    if _l(getattr(memory, "heists", None)):
        why.append("the lockout after a theft is off on the Rules tab" if rules_.get("heist_lockout") is False
                   else f"no heist for {heist_lockout_days(s, cfg, memory)} days")
    ws = getattr(memory, "stranger_shut", None)
    if (isinstance(ws, dict) and isinstance(ws.get("seen"), int)
            and 0 <= now - ws["seen"] < (int(cfg.get("stranger_shut_days", 7)) + 2) * TICKS_PER_DAY):
        why.append(f"no stranger sought a meeting for {int(cfg.get('stranger_shut_days', 7))} days")
    if _d(getattr(memory, "artifact_risk", None)).get("clear"):
        why.append("no claimed or sought artifact left in the fort")
    if was:
        why.append("shutting out visitors for the mayor is off on the Rules tab"
                   if rules_.get("shut_to_visitors") is False
                   else f"the mayor's {int(cfg['visitor_shut_days'])} days without visitors are over")
    from planner_society import _cause_citizens
    # (0.105.26) the reopen's mark (the complaints counted now), kept by
    # record() when it goes through: the mayor's rest starts again only for
    # complaints made since
    action = {"type": "location_access", "ids": reopen, "visitors": True,
              "visitor_shut": {"reopened": now, "unheard_at": _cause_citizens(s, "UnableComplain")}}
    proposals.append(Proposal("location_access", action,
                              f"the fort opens up again ({'; '.join(why)}): "
                              f"{len(reopen)} location(s) the AI closed let visitors in again", 6))


def outsider_orders(traits: dict) -> dict:
    """Outsiders (closed - welcoming): which petitions to stay DF's standing
    orders may accept: performers, scholars and those seeking sanctuary
    from -30; monster hunters, mercenaries and new citizens never at -50 or
    lower (whatever Militarism and Growth say)."""
    o = traits.get("outsiders", 0) or 0
    guests = 1 if o >= -30 else 0
    closed = o <= -50
    return {"guests": guests, "closed": closed}
