"""(0.110 6.5) A royal court: the rooms of the monarch, the duke, the count and the baron brought to the worth
their office asks, one room after the other, with the finest statues the fort can make (lua/ai-feat-court.lua).

Fort A's queen, y252 to y256: 24 stone statues, one to a room in turn, and four rooms worth 18 to 1,272 of the
10,000 asked. A statue is worth 25 times its metal (rock 1, silver 10, gold 30) times the maker's skill (to 12).

  one room       the one nearest its worth first, and that one until it is there (or nothing moved it for
                 `court_room_days`): one worthy room pleases, four poor ones don't.
  the finest     a statue of `court_fine` or more is built there by itself, in a full room in place of the poorest.
  the metal      a precious metal's bars over what the fort keeps become statues, not trinkets, while a room is
                 short; with none, the caravans are asked for gold and silver (planner_trade_wide). (0.118) The fort's
                 own ore first: fort A's queen waited four years beside nine stones of native platinum (36 bars, each
                 statue a thousand and more); the only rule that smelted one was that of the goods to sell.

The smoothing and engraving stay planner_nobles'; its stone statues too, as long as there is no metal for better.
(0.111, lua/ai-court-rooms.lua) Beside the statues:
  what is asked  DF's own demands first (a noble wants a table in his dining room, of that metal), then the chests,
                 cabinets, racks and stands every office asks for: what lies free is put in, what is missing ordered.
  artifacts      the fort's own artifact furniture, standing nowhere yet, goes into the court's room in hand: one can
                 be worth more than ten statues.
  fine pieces    a room that holds no more statues gets cabinets and stands of the spare precious metal.
  the suite      a titled noble whose rooms are far from their worth: bedroom, office, dining room and tomb dug as one
                 level by the dining hall (start_project suites{royal}), furnished, then given together. (0.118) Wanted for
                 `court_suite_wait_days` with no place free, or the free one kept for a landmark, it goes ahead of the
                 places: A had none free in the queen's first year, and after it a landmark had the next. (0.118q) And for any
              titled noble with a room that can never be worthy (`stuck`): the tomb of a tombs level is one tile under its
              coffin, 14 of the 500 B's baroness is owed, and her three worthy rooms spoke against a suite.

ext: {"no": [zone, best, tick], "zone", "worth", "at", "rest": {zone: tick}, "want": bars, "shut": {unit|what: tick},
      "suite": {unit: tick dug for}, "suite_unit": unit, "suite_since": [unit, tick it was first wanted and could be dug],
      "suite_dug": {unit: [project, tick]} until it is given, "suite_lost": {unit: how many were cancelled}}
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import Proposal, TICKS_PER_DAY, _has_shop, abs_tick, queued
from util import int_or_none as _int

CONFIG = {
    "court_on": True,
    "court_polish_on": True,        # (0.111) a few tiles nobody came to polish don't hold back the rest of the room
    "court_need": 1000,             # a titled noble's room that asks for so much is the court's
    "court_fine": 200,              # a free statue worth this is put in by itself
    "court_statues_max": 10,        # statues in one room
    "court_room_days": 112,         # a room no richer for so long gives way to the next (for as long)
    "court_bars": 9,                # precious bars asked of a caravan while a room is short
    "court_no_days": 28,            # a room that would not take the best statue is left alone until there is a better one
    "court_furnish_on": True,       # (0.111) the demands, the storage asked for, fine pieces
    "court_artifacts_on": True,     # (0.111) the fort's own artifact furniture in the court's room
    "court_suite_on": True,         # (0.111) the royal suite dug as one work and given
    "court_suite_share": 0.5,       # the best room at under this share of its worth: a suite
    "court_suite_stuck_on": True,   # (0.118q) a room of a titled noble's that can never be worthy: a suite, whatever the others are
    "court_suite_adults": 25,         # workers (fort A with its queen: 31 of 101 adults)
    "court_suite_miners": 3,
    "court_suite_wait_days": 56,    # (0.118)
    "court_ore_on": True,           # (0.118) the fort's own gold, silver and platinum ore smelted for the court
    "court_ore_cooldown_ticks": 7 * TICKS_PER_DAY,
    "court_piece_worth": 100,       # a fine piece of furniture (a plain silver one)
    "court_made_tries": 2,          # (0.112) a piece an office asks for, made so often and never free to be set: no more of it...
    "court_made_days": 168,         # ...for so long
    "court_furnish_cooldown_ticks": 1200,
    "court_piece_cooldown_ticks": 2 * TICKS_PER_DAY,
    "court_suite_cooldown_ticks": 2 * TICKS_PER_DAY,
    "court_suite_dig_cooldown_ticks": 28 * TICKS_PER_DAY,
    "court_place_cooldown_ticks": 1200,
    "court_statue_cooldown_ticks": 7 * TICKS_PER_DAY,
}
# the dearest first; none of them makes arms
METALS = ("PLATINUM", "ALUMINUM", "GOLD", "ROSE_GOLD", "ELECTRUM", "SILVER", "STERLING_SILVER")
BARS = 3                            # a statue takes


def opt(cfg, k):
    v = _d(cfg).get(k)
    return CONFIG[k] if v is None else v


def rooms(s: dict, cfg: dict, memory) -> list:
    """The court's rooms still short of their worth (planner_nobles' rows), the nearest to it first."""
    from planner_nobles import noble_room_plan
    if not _l(_d(s.get("noble_demands")).get("nobles")) or "noble_demands" in _d(s.get("_errors")):
        return []
    out = [e for e in noble_room_plan(s, cfg, memory)
           if e.get("title") and e["given"] and e["status"] == "under" and e["need"] >= opt(cfg, "court_need")]
    return sorted(out, key=lambda e: -(e["value"] or 0) / e["need"])


def bars(s: dict) -> dict:
    gear = _d(_d(s.get("military")).get("gear"))
    return {k: v for k, v in _d(gear.get("all_bars")).items() if _int(v) is not None}


def metal(s: dict, cfg: dict):
    """(metal, statues it makes) over what the fort keeps (precious_crafts_bars), or None."""
    b, keep = bars(s), int(_d(cfg).get("precious_crafts_bars") or 0)
    return next(((m, (b[m] - keep) // BARS) for m in METALS if b.get(m, 0) - keep >= BARS), None)


def forge(s: dict) -> bool:
    fuel = _d(s.get("supplies")).get("fuel")
    b = _d(s.get("buildings"))
    return _has_shop(b, "MetalsmithsForge") and ((_int(fuel) or 0) >= 3 or bool(_d(b.get("workshops")).get("MagmaForge")))


def holds_metal(s: dict, memory, cfg: dict) -> bool:
    """The gold and silver to spare is for a noble's room in hand: no goods to sell are made of it (court_filter's own test)."""
    return _d(_d(getattr(memory, "ext", None)).get("court")).get("zone") is not None and _read(s) and forge(s) and metal(s, cfg) is not None


def note(s: dict, memory, cfg: dict) -> None:
    """The room in hand: kept until it is worthy, lost or stands still too long."""
    e, now = memory.ext["court"], abs_tick(s)
    if "noble_demands" in _d(s.get("_errors")) or not isinstance(s.get("noble_demands"), dict):
        return
    _new_rooms(s, e)
    _given_up(s, e, now)
    lord = suite_for(s, cfg, memory)
    e["suite_unit"] = lord["unit_id"] if lord else None     # (0.111) whom a suite asked for now is for
    left = rooms(s, cfg, memory)
    span = opt(cfg, "court_room_days") * TICKS_PER_DAY
    rest = e["rest"] = {z: t for z, t in _d(e.get("rest")).items() if _int(t) is not None and 0 <= now - t < span}
    mine = next((r for r in left if r["zone_id"] == e.get("zone")), None)
    if mine:
        if (mine["value"] or 0) > (_int(e.get("worth")) or 0):
            e["worth"], e["at"] = mine["value"], now
        if now - (_int(e.get("at")) or now) < span:
            e["want"] = _want(s, cfg)
            return
        rest[str(e["zone"])] = now
    r = next((r for r in left if str(r["zone_id"]) not in rest), None)
    if r is None:
        for k in ("zone", "worth", "at", "want"):
            e.pop(k, None)
        return
    e.update(zone=r["zone_id"], worth=r["value"] or 0, at=now, want=_want(s, cfg))


def _given_up(s: dict, e: dict, now: int) -> None:
    """(0.118) A suite begun and cancelled was still "dug for him": the noble was given no other all his life. Gone from the
    bridge's view before he had it: asked for again, twice at most."""
    dug, x = _d(e.get("suite_dug")), _d(s.get("court"))
    if not dug or not x.get("suite_read") or "court" in _d(s.get("_errors")):
        return
    v, left = _d(x.get("suite")), {}
    for uid, row in dug.items():
        pid, at = (_l(row) + [None, None])[:2]
        if str(v.get("owner")) == uid:
            continue                                     # (his)
        if _int(at) is None or v.get("project_id") == pid or now - at < 3 * TICKS_PER_DAY:
            left[uid] = row
            continue
        lost = _d(e.get("suite_lost"))
        n = (_int(lost.get(uid)) or 0) + 1
        e["suite_lost"] = {**lost, uid: n}
        if n <= 2:
            _d(e.get("suite")).pop(uid, None)
    e["suite_dug"] = left


def _new_rooms(s: dict, e: dict) -> None:
    """(0.115) What a noble's rooms had no floor for is asked for again once he has another room. e["had"]: {unit: zones seen}"""
    held = {str(u) for u in _d(e.get("full"))} | {str(k).split("|")[0] for k in _d(e.get("shut"))}
    was, had = _d(e.get("had")), {}
    for n in map(_d, _l(_d(s.get("noble_demands")).get("nobles"))):
        uid, zones = str(n.get("unit_id")), {z for z in (_int(_d(r).get("zone_id")) for r in _l(n.get("rooms"))) if z is not None}
        if uid not in held:
            continue
        old = set(_l(was.get(uid)))
        if old and zones - old:
            _d(e.get("full")).pop(uid, None)
            e["shut"] = {k: t for k, t in _d(e.get("shut")).items() if not str(k).startswith(uid + "|")}
        had[uid] = sorted(old | zones)
    e["had"] = had


def _want(s: dict, cfg: dict) -> int:
    """Precious bars to buy: none while there is metal to work or no forge."""
    gear = _d(_d(s.get("military")).get("gear"))
    # (0.118: no bar at all: ai-military-gear leaves the table out, and nothing was asked for just then)
    if "error" in gear or not isinstance(gear.get("all_bars"), dict) and not (gear.get("all_bars") in (None, []) and "forges" in gear):
        return 0                                        # not counted
    return 0 if metal(s, cfg) or not forge(s) else int(opt(cfg, "court_bars"))


def wants(cfg: dict, memory) -> list:
    """What a caravan is asked for (planner_trade_wide): gold, then silver, for the court."""
    n = _int(_d(_d(getattr(memory, "ext", None)).get("court")).get("want")) or 0
    if not _d(cfg).get("court_on") or n <= 0:
        return []
    return [{"key": "BAR:GOLD", "count": n}, {"key": "BAR:SILVER", "count": n}]


def _read(s: dict) -> bool:
    return "court" not in _d(s.get("_errors")) and _int(_d(s.get("court")).get("best")) is not None


def _refused(e: dict, s: dict, cfg: dict) -> bool:
    """The room turned down a statue as good as the best there is now."""
    no = _l(e.get("no"))
    return len(no) == 3 and no[0] == e.get("zone") and _int(_d(s.get("court")).get("best")) is not None \
        and s["court"]["best"] <= no[1] and 0 <= abs_tick(s) - no[2] < opt(cfg, "court_no_days") * TICKS_PER_DAY


def _heap(s: dict) -> bool:
    return (_int(_d(s.get("court")).get("fine")) or 0) > 3


# --- (0.111) what is asked for, fine pieces, the suite --------------------------------------------

STORE = {"boxes": "Box", "cabinets": "Cabinet", "racks": "Weaponrack", "stands": "Armorstand"}
WORD = {"Box": "chest", "Cabinet": "cabinet", "Weaponrack": "weapon rack", "Armorstand": "armor stand", "Table": "table",
        "Chair": "chair", "Statue": "statue", "Bed": "bed", "Coffin": "coffin"}
FINE_KINDS = ("Cabinet", "Armorstand", "Weaponrack", "Box")
ROOM_WORD = {"dining": "dining room"}


def _pieces(s: dict) -> dict:
    p = _d(_d(s.get("court")).get("pieces"))
    return p if "court" not in _d(s.get("_errors")) and (isinstance(p.get("free"), dict) or p.get("free") == []) else {}


def _free(p: dict, what: str, key: str = "n") -> int:
    return _int(_d(_d(p.get("free")).get(what)).get(key)) or 0


def _shut(e: dict, key: str, now: int, cfg: dict) -> bool:
    t = _int(_d(e.get("shut")).get(key))
    return t is not None and 0 <= now - t < opt(cfg, "court_no_days") * TICKS_PER_DAY


def _full(e: dict, uid, now: int, cfg: dict) -> bool:
    """(0.115, game 6: 13 refusals in a year, all "no free floor", for two officers) No floor for one piece of the store, none for the
    other: his rooms rest 28 days, then 56, then 112, until one goes in."""
    v = _l(_d(e.get("full")).get(str(uid)))
    if len(v) != 2 or _int(v[0]) is None or _int(v[1]) is None:
        return False
    return 0 <= now - v[1] < opt(cfg, "court_no_days") * min(4, 2 ** (v[0] - 1)) * TICKS_PER_DAY


def _made(e: dict, key: str) -> tuple:
    v = _l(_d(e.get("made")).get(key))
    return (v[0], v[1]) if len(v) == 2 and all(_int(x) is not None for x in v) else (0, 0)


def _ways(what: str) -> list:
    w = WORD[what].replace(" ", "_")
    return ["wooden_bed"] if what == "Bed" else [f"stone_{w}", f"wooden_{w}", f"metal_{w}"]


def _order(s: dict, cfg: dict, what: str, fine=None, token=None):
    """The work order of one piece, or None (one is being made, or there is nothing for it)."""
    from planner_mandates import can_make
    ways = _ways(what)
    if not isinstance(s.get("orders"), list) or not token and queued(s, set(ways)):
        return None
    if token:                                            # the material DF's demand names
        if not str(token).startswith("INORGANIC:"):
            return None
        # (0.115, game 6: a rack of brass asked for four times as a stone one, for no bar of it lay in the fort)
        name, gear = str(token).split(":", 1)[1], _d(_d(s.get("military")).get("gear"))
        said = next((d["metal"] for d in map(_d, _l(_pieces(s).get("asks"))) if d.get("material_token") == token and isinstance(d.get("metal"), bool)), None)
        metal_ = said if said is not None else name in bars(s) or name in _d(gear.get("bar_values"))
        ways = [w for w in ways if w.startswith("metal_" if metal_ else "stone_")]
        # (only an order of that material answers it; one whose material is not told may)
        if queued({"orders": [o for o in map(_d, s["orders"]) if o.get("material") in (token, None)]}, set(ways)):
            return None
    elif fine:
        return {"type": "work_order", "recipe": ways[-1], "amount": 1, "material": f"INORGANIC:{fine}"} if what != "Bed" else None
    else:
        ways = [w for w in ways if not w.startswith("metal_")]
    for w in ways:
        n, _m, _lack = can_make(w, token, 1, s, cfg)
        if n >= 1:
            return {"type": "work_order", "recipe": w, "amount": 1, **({"material": token} if token else {})}
    return None


def _wishes(s: dict, cfg: dict, memory, kinds) -> list:
    """What the nobles ask for and have not: [(who, unit, what, room or None, token or None, why, free ones of that
    material or None)], DF's own demands first."""
    from planner_nobles import noble_rank
    p, out = _pieces(s), []
    if not p or not kinds:
        return []
    for d in _l(p.get("asks")):
        d = _d(d)
        if d.get("what") in WORD and d.get("room") and not d.get("met") and not d.get("no_room"):
            out.append((d.get("name"), d.get("unit_id"), d["what"], d["room"], d.get("material_token"),
                        f"demands a {WORD[d['what']]} in the {ROOM_WORD.get(d['room'], d['room'])}",
                        _int(d.get("free")) if d.get("material_token") else None))
    have = {_d(h).get("unit_id"): _d(h) for h in _l(p.get("have"))}
    for n in sorted((_d(n) for n in _l(_d(s.get("noble_demands")).get("nobles"))), key=noble_rank):
        h = have.get(n.get("unit_id"))
        for k, what in STORE.items() if h else ():
            want, got = _int(_d(n.get("storage")).get(k)) or 0, _int(h.get(k))
            if got is not None and got < want:
                out.append((n.get("name"), n.get("unit_id"), what, None, None, f"has {got} of the {want} {k} the office asks for", None))
    return out


def furnish(s: dict, ctx, proposals: list, notes: list) -> None:
    """One piece put in and one ordered a cycle, the first wish that can be helped."""
    from planner_core import noble_room_kinds
    cfg, e, now, p = ctx.cfg, _d(ctx.memory.ext.get("court")), abs_tick(s), _pieces(s)
    kinds = noble_room_kinds(_d(ctx.traits), ctx.memory)
    put = made = False
    free = {k: _free(p, k) for k in WORD}
    if opt(cfg, "court_furnish_on"):
        for who, uid, what, room, token, why, there in _wishes(s, cfg, ctx.memory, kinds):
            if put and made:
                break
            if _shut(e, f"{uid}|{what}|{room or ''}", now, cfg) or (not room and _full(e, uid, now, cfg)):
                continue
            no = bool(token) and _shut(e, f"{uid}|{what}|{token}", now, cfg)
            if there and no:
                continue                                 # made, and the room would not take it: no second one is ordered
            if (free[what] if there is None else there) > 0 and not no:
                if not put:
                    put = True
                    a = {"type": "court_furnish", "unit_id": uid, "what": what}
                    a.update({k: v for k, v in (("room", room), ("material", token)) if v})
                    proposals.append(Proposal("court_furnish", a, f"{who or 'a noble'} {why}: a free one goes in", 4 if room else 5))
                continue
            if not made:
                # (0.112, B 257: 34 racks, stands and chests in nine months for three places, two ever free; each 17 to 29 days
                # at the fort's one mason's bench)
                n, at = _made(e, f"{uid}|{what}")
                if not token and n >= opt(cfg, "court_made_tries") and 0 <= now - at < opt(cfg, "court_made_days") * TICKS_PER_DAY:
                    notes.append(f"{who or 'a noble'} {why}: {n} made, and none was ever free to be set: no more for a while")
                    continue
                a = _order(s, cfg, what, token=token)
                if a:
                    made = True
                    e["ask"] = [a["recipe"], f"{uid}|{what}", token]
                    proposals.append(Proposal("court_piece", a, f"{who or 'a noble'} {why}: one ordered", 4 if room else 6, True))
        lost = next((d for d in map(_d, _l(p.get("asks"))) if not d.get("met") and d.get("what") not in WORD), None)
        if lost:
            notes.append(f"{lost.get('name')} demands {str(lost.get('item')).lower().replace('_', ' ')} in a room of theirs: "
                         "the AI sets none of that")
    r = next((r for r in rooms(s, cfg, ctx.memory) if r["zone_id"] == e.get("zone")), None)
    if r is None or put:
        return
    who = f"{r['name'] or 'a noble'}'s {ROOM_WORD.get(r['kind'], r['kind'])} is worth {r['value'] or 0} of the {r['need']} asked"
    if opt(cfg, "court_artifacts_on"):
        for a in map(_d, _l(p.get("art"))):
            if a.get("what") in WORD and not _shut(e, f"art|{a.get('item_id')}|{r['zone_id']}", now, cfg):
                proposals.append(Proposal("court_furnish", {"type": "court_furnish", "unit_id": r["unit_id"], "what": a["what"],
                                                            "room": r["kind"], "zone_id": r["zone_id"], "artifact": a.get("item_id")},
                                          f"{who}: the fort's own artifact {WORD[a['what']]} (worth {a.get('value')}) goes in", 5))
                return
    if not opt(cfg, "court_furnish_on"):
        return
    # no more statues in here: cabinets and stands of the precious metal
    row = _row(s, r["zone_id"])
    if not _pieces(s) or (_int(row.get("statues")) or 0) < opt(cfg, "court_statues_max"):
        return
    open_ = [w for w in FINE_KINDS if not _shut(e, f"{r['unit_id']}|{w}|{r['zone_id']}", now, cfg)]
    ready = max(open_, key=lambda w: _free(p, w, "best"), default=None)
    if ready and _free(p, ready, "best") >= opt(cfg, "court_piece_worth"):
        proposals.append(Proposal("court_furnish", {"type": "court_furnish", "unit_id": r["unit_id"], "what": ready, "room": r["kind"], "zone_id": r["zone_id"]},
                                  f"{who}: a fine {WORD[ready]} goes in", 6))
        return
    m = metal(s, cfg)
    if m and forge(s) and open_ and not made and not queued(s, {"metal_statue"}):
        a = _order(s, cfg, open_[0], fine=m[0])
        if a:
            proposals.append(Proposal("court_piece", a, f"{who}, and holds no more statues: a {m[0].lower().replace('_', ' ')} "
                                                        f"{WORD[open_[0]]} made for it", 6, True))


def suite_for(s: dict, cfg: dict, memory):
    """The titled noble a suite is dug for: {unit_id, name}, whose best room of four is far from its worth."""
    from planner_nobles import noble_room_plan, noble_rank
    by: dict = {}
    for r in noble_room_plan(s, cfg, memory):
        if r.get("title") and r["given"]:
            by.setdefault(r["unit_id"], []).append(r)
    dug = _d(_d(memory.ext.get("court")).get("suite"))
    for uid, rs in sorted(by.items(), key=lambda x: (noble_rank(x[1][0]), str(x[0]))):
        if len(rs) != 4 or str(uid) in dug:
            continue
        if min(r["need"] for r in rs) >= opt(cfg, "court_need") and max((r["value"] or 0) / r["need"] for r in rs) < opt(cfg, "court_suite_share"):
            return rs[0]
        no = next((r for r in rs if stuck(s, cfg, memory, r)), None)
        if no:
            return dict(no, stuck=True)
    return None


def stuck(s: dict, cfg: dict, memory, r: dict) -> bool:
    """(0.118q) Far from its worth, nothing left to smooth or engrave, and twice in a row no floor for a statue."""
    if not opt(cfg, "court_suite_stuck_on") or r["zone_id"] is None or r["need"] <= 0 or (r["value"] or 0) / r["need"] >= opt(cfg, "court_suite_share"):
        return False
    row, no = _row(s, r["zone_id"]), _d(_d(getattr(memory, "place_full", None)).get(str(r["zone_id"])))
    return (_int(no.get("n")) or 0) >= 2 and not any(_int(row.get(k)) for k in ("smooth_left", "engrave_left", "polish_pending", "statues_pending"))


def suite(s: dict, ctx, proposals: list, notes: list) -> None:
    from features.f_showhalls import fed, quiet
    from planner_core import young_fort
    cfg, x, pr = ctx.cfg, _d(s.get("court")), _d(s.get("projects"))
    v, top = _d(x.get("suite")), None
    if v.get("project_id") is not None and v.get("phase") not in ("done", "decorate") or not x.get("suite_read"):
        return                                           # under way, or not read
    if v.get("ready") and not v.get("split"):             # (split: two dwarves have rooms of it, it is never given)
        from planner_nobles import noble_rank
        owner = v.get("owner")
        lords = sorted((_d(n) for n in _l(_d(s.get("noble_demands")).get("nobles")) if _d(n).get("title")), key=noble_rank)
        # nobody's yet: the one it was dug for last, before a higher one who has a suite or needs none
        dug = _d(_d(ctx.memory.ext.get("court")).get("suite"))
        last = max((k for k in dug if _int(dug[k]) is not None), key=lambda k: dug[k], default=None)
        top = next((n for n in lords if n.get("unit_id") == owner), None) if owner is not None else next(
            (n for n in lords if str(n.get("unit_id")) == last), (lords or [None])[0])
        if top and (_int(v.get("unowned")) or _int(v.get("old"))):
            what = "the royal suite is ready" if _int(v.get("unowned")) else "the new rooms are worth the old ones by now"
            proposals.append(Proposal("court_suite", {"type": "court_suite", "unit_id": top["unit_id"], "project_id": v["project_id"]},
                                      f"{top.get('name')}: {what}", 4))
        if v.get("unowned") and (top or owner is None):   # (0.118s: a citizen in one room of it, the year it was kept over: no noble's any more)
            return
    r, e, now = suite_for(s, cfg, ctx.memory), _d(ctx.memory.ext.get("court")), abs_tick(s)
    if r is None:
        e.pop("suite_since", None)
        return
    lab, open_ = _d(s.get("labor")), _l(pr.get("open"))
    if (young_fort(s, cfg) or not quiet(s) or not fed(s, cfg) or (_int(lab.get("adults")) or 0) < opt(cfg, "court_suite_adults")
            or (_int(lab.get("miners")) or 0) < opt(cfg, "court_suite_miners") or "projects" in _d(s.get("_errors"))
            or any(_d(o).get("kind") == "suites" for o in open_)):
        return
    since = _l(e.get("suite_since"))
    if len(since) != 2 or since[0] != r["unit_id"] or _int(since[1]) is None or now < since[1]:
        since = e["suite_since"] = [r["unit_id"], now]
    late = now - since[1] >= opt(cfg, "court_suite_wait_days") * TICKS_PER_DAY
    action = {"type": "start_project", "kind": "suites", "suites": 2, "royal": True, **({"urgent": True} if late else {})}
    if len(open_) >= (_int(pr.get("max_open")) or 2):
        from planner_slots import _counted, _room
        n, room = _counted(s), _room(s, action, cfg)
        # (urgent: the bridge takes two past its places; 0.118b: the last of them is the wounded's, the dead's and the water's)
        if not late or n is not None and room is not None and n + 1 >= room:
            return
    proposals.append(Proposal("court_suite_dig", action,
                              (f"{r['name'] or 'a noble'}'s {ROOM_WORD.get(r['kind'], r['kind'])} is worth {r['value'] or 0} of the {r['need']} the office "
                               "asks and has no floor for more: a suite dug as one " if r.get("stuck") else
                               f"{r['name'] or 'a noble'}'s best room is far from the {r['need']} the office asks: a royal suite dug as one ")
                              + "work, bedroom, office, dining room and tomb"
                              + (f" (wanted for {round((now - since[1]) / TICKS_PER_DAY)} days: ahead of the building places)" if late else ""), 7))


def record(action, reply, memory, now) -> None:
    a, r, e = _d(action), _d(reply), memory.ext["court"]
    ask = _l(e.get("ask"))
    if a.get("type") == "work_order" and len(ask) == 3 and a.get("recipe") == ask[0] and ask[2] in (None, a.get("material")) \
            and r.get("ok") and not a.get("dry_run"):
        n, at = _made(e, ask[1])
        n = n if 0 <= now - at < 336 * TICKS_PER_DAY else 0
        e["made"] = dict(sorted({**_d(e.get("made")), ask[1]: [n + 1, now]}.items(), key=lambda x: -x[1][1])[:40])
        e["ask"] = None
    if a.get("type") == "court_furnish" and r.get("ok") and not a.get("dry_run"):
        _d(e.get("made")).pop(f"{a.get('unit_id')}|{a.get('what')}", None)
        if not a.get("room") and not a.get("artifact"):  # (a piece set in one named room says nothing of the others' floor)
            _d(e.get("full")).pop(str(a.get("unit_id")), None)
    if a.get("type") == "court_furnish" and not a.get("dry_run") and r.get("ok") is False:
        shut = {k: t for k, t in _d(e.get("shut")).items() if _int(t) is not None and 0 <= now - t < 336 * TICKS_PER_DAY}
        where = a["zone_id"] if a.get("zone_id") is not None else a.get("room") or ""      # (0.118) one full room, not all of its kind
        keys = [f"art|{a['artifact']}|{where}"] if a.get("artifact") else [f"{a.get('unit_id')}|{a.get('what')}|{a.get('material') or where}"]
        shut.update({k: now for k in keys})
        e["shut"] = dict(sorted(shut.items(), key=lambda x: -x[1])[:40])
        if not a.get("room") and not a.get("artifact") and any(
                w in str(r.get("error")) for w in ("no free floor", "way through the rooms")):       # (0.118: no floor either)
            was = _l(_d(e.get("full")).get(str(a.get("unit_id"))))
            n = (_int(was[0]) or 0) + 1 if len(was) == 2 and 0 <= now - (_int(was[1]) or 0) < 336 * TICKS_PER_DAY else 1
            e["full"] = dict(sorted({**_d(e.get("full")), str(a.get("unit_id")): [n, now]}.items(), key=lambda x: -x[1][1])[:20])
    if a.get("type") == "start_project" and a.get("royal") and not a.get("dry_run") and r.get("ok") and e.get("suite_unit") is not None:
        e["suite"] = {**_d(e.get("suite")), str(e.get("suite_unit")): now}
        e.pop("suite_since", None)
        e["suite_dug"] = {**_d(e.get("suite_dug")), str(e.get("suite_unit")): [r.get("project_id"), now]}
    if a.get("type") == "court_suite" and r.get("ok") and not a.get("dry_run"):
        _d(e.get("suite_dug")).pop(str(a.get("unit_id")), None)
        if r.get("given"):                               # (0.118s) dug for one who died: whoever has it now needs no second one
            e["suite"] = {str(a.get("unit_id")): now, **_d(e.get("suite"))}
    if a.get("type") == "court_place" and not a.get("dry_run") and r.get("ok") is False and not r.get("waiting"):
        e["no"] = [a.get("zone_id"), _int(a.get("best")) or 0, now]


def _row(s: dict, zone) -> dict:
    return next((x for n in _l(_d(s.get("noble_demands")).get("nobles")) for x in _l(_d(n).get("rooms"))
                 if _d(x).get("zone_id") == zone), {})


def court_rule(s, ctx, proposals, notes) -> None:
    from planner_traffic import _danger_near
    cfg, e = ctx.cfg, _d(ctx.memory.ext.get("court"))
    e["ask"] = None                                      # (one asked for earlier and never sent: another's order is not it)
    if not s.get("civ_alert") and not _danger_near(s) and _read(s) and "noble_demands" not in _d(s.get("_errors")):
        furnish(s, ctx, proposals, notes)
        if opt(cfg, "court_suite_on"):
            suite(s, ctx, proposals, notes)
    if e.get("zone") is None or s.get("civ_alert") or _danger_near(s) or not _read(s):
        return
    r = next((r for r in rooms(s, cfg, ctx.memory) if r["zone_id"] == e["zone"]), None)
    if r is None:
        return
    row = _row(s, e["zone"])
    who = f"{r['name'] or 'a noble'}'s {r['kind']} is worth {r['value'] or 0} of the {r['need']} asked"
    x = _d(s.get("court"))
    if (_int(x.get("best")) or 0) >= opt(cfg, "court_fine") and not _refused(e, s, cfg):
        if not _int(row.get("statues_pending")):
            proposals.append(Proposal("court_place", {"type": "court_place", "zone_id": e["zone"], "most": int(opt(cfg, "court_statues_max")),
                                                       "best": x["best"]},
                                      f"{who}: the finest free statue (worth {x['best']}) goes in", 5))
        if (_int(x.get("fine")) or 0) > 1:
            return
    if _heap(s):                                         # (0.118) refused, and more of them lie there than one order makes
        return
    m = metal(s, cfg) if not any(p.rule == "court_piece" and str(p.action["recipe"]).startswith("metal_") for p in proposals) else None
    if m and forge(s) and isinstance(s.get("orders"), list) and queued(s, {"metal_statue"}) == 0:
        proposals.append(Proposal("court_statue", {"type": "work_order", "recipe": "metal_statue", "amount": min(3, m[1]),
                                                   "material": f"INORGANIC:{m[0]}"},
                                  f"{who}: {min(3, m[1])} of {m[0].lower().replace('_', ' ')} made for it", 5, True))


def ore_rule(s, ctx, proposals, notes) -> None:
    """(0.118) No precious bar to spare for the room in hand, and precious ore in store: that smelted, four stones at a time."""
    from planner_trade_more import PRECIOUS_ORES, precious_ore
    from planner_traffic import _danger_near
    cfg = ctx.cfg
    if (not opt(cfg, "court_ore_on") or _d(ctx.memory.ext.get("court")).get("zone") is None or not _read(s) or not forge(s) or metal(s, cfg) or _heap(s)
            or s.get("civ_alert") or _danger_near(s) or not isinstance(s.get("orders"), list)
            or any(str(p.action.get("material")).split(":")[-1] in PRECIOUS_ORES for p in proposals)):
        return
    got = precious_ore(s, cfg)
    if got:
        proposals.append(Proposal("court_ore", {"type": "work_order", "recipe": "smelt_ore", "amount": got[1], "material": f"INORGANIC:{got[0]}"},
                                  f"a noble's room is far from its worth and no gold, silver or platinum is to spare: {got[1]} stone(s) of "
                                  f"{got[0].lower().replace('_', ' ')} smelted for its statues", 6, True))


def court_filter(s, ctx, proposals, notes) -> None:
    """While the court has metal or a fine statue for a room, no stone one goes in there and no trinket takes the bars."""
    e = _d(ctx.memory.ext.get("court"))
    if e.get("zone") is None or not _read(s):
        return
    fine = (_int(_d(s.get("court")).get("best")) or 0) >= opt(ctx.cfg, "court_fine") and not _refused(e, s, ctx.cfg)
    m = forge(s) and metal(s, ctx.cfg)

    def drop(p) -> bool:
        a = p.action
        if p.rule == "noble_value":
            # (0.118s) a fine one lies free: "a statue" for another room might be that very one
            return bool(fine or m) and (a.get("recipe") == "stone_statue" or
                                        a.get("what") == "statue" and (fine or a.get("zone_id") == e["zone"]))
        if p.rule in ("showhalls_statue", "grandeur"):      # (0.118u) nor for a hall; one promised in a petition has its date
            return fine and a.get("what") == "statue"
        return bool(m) and p.rule in ("crafts", "idle") and a.get("recipe") == "metal_crafts" \
            and str(a.get("material")).split(":")[-1] in METALS
    proposals[:] = [p for p in proposals if not drop(p)]


FEATURE = {
    "name": "court",
    "config": CONFIG,
    "rules": [("late", court_rule), ("late", ore_rule), ("filter", court_filter)],
    "classes": {"court_ore": "expansion", "court_place": "expansion", "court_statue": "expansion", "court_furnish": "expansion", "court_piece": "expansion",
                "court_suite": "expansion", "court_suite_dig": "expansion"},
    "sections": {"court": {}},
    "words": {"court_place": "a fine statue for the court", "court_furnish": "what a noble's rooms want",
              "court_suite": "the royal suite given"},
    "themes": {"court_ore": "rooms worthy of the nobles", "court_furnish": "rooms worthy of the nobles", "court_piece": "rooms worthy of the nobles",
               "court_suite": "rooms worthy of the nobles", "court_suite_dig": "rooms worthy of the nobles",
               "court_place": "rooms worthy of the nobles", "court_statue": "rooms worthy of the nobles"},
    "note_cycle": note,
    "record": record,
}
