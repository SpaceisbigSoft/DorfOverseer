"""3.9 The effect ledger, second half: what must be true after the other things the forts do, so that 9 in 10 of a
night's actions have a check. Another package's check of the same action goes before these (BASE).
Where a report has no word on an action's effect there is no check: better none than a wrong one."""

from __future__ import annotations

from effects._ways import at, book, num, row, rows, since, no_goods

PACKAGE = "3.9"
SWITCH = "effect_holds_on"
BASE = True
TITLE = "The rest of what the forts do, checked; what never comes is not asked again and again"
DONE = "90% of a night's actions judged; no action asked over 12 times a year at one target that never came"
LABOR_JOBS = ("SmoothWall", "SmoothFloor", "DetailWall", "DetailFloor", "CarveFortification")


def _true(way, wanted=True):
    def check(before, now, a, r):
        v = at(now, way)
        return v is wanted if isinstance(v, bool) else None
    return check


def _zero(way):
    def check(before, now, a, r):
        v = num(now, way)
        return None if v is None else v == 0
    return check


def _off_list(way, key, ask=None):
    """The row the action named is gone from that list."""
    def check(before, now, a, r):
        q = row(now, way, key, a.get(ask or key))
        return None if q is None else not q
    return check


def _jobs(*kinds):
    """Such jobs are there. None: they may all be done already, no count says so."""
    def check(before, now, a, r):
        v = at(now, "jobs.by_type")
        return True if isinstance(v, dict) and any(v.get(k) for k in kinds) else None
    return check


def _first(before, now, a, r):
    """One of the orders put first got smaller, or is off the list."""
    b, n = rows(before, "orders"), rows(now, "orders")
    if b is None or n is None:
        return None
    was, left = [{o.get("id"): o.get("amount_left") for o in x} for x in (b, n)]
    ids, off = [i for i in a.get("orders") or [] if i in was], since(now, "cancelled")
    if any(o.get("id") in ids and (at(o, "jobs.working") or 0) > 0 for o in n):
        return True                                    # (0.113) somebody is at it: that is what was asked for
    got = any((i not in left and i not in off) or (left.get(i, was[i]) or 0) < (was[i] or 0) for i in ids) if ids else None
    # (0.119) every one of them waits for an animal or a material: no hands were wanting
    here = {o.get("id"): o for o in n}
    return None if got is False and all(no_goods(now, here.get(i), i) for i in ids) else got


def _crops(before, now, a, r):
    """The plots carry the crops they were set to (four fifths of those named)."""
    have = {q.get("id"): q.get("crops") for q in rows(now, "farms.plot_list") or []}
    got = []
    for q in r.get("set") if isinstance(r.get("set"), list) else []:
        crops = q.get("crops") if isinstance(q, dict) else None
        if isinstance(crops, dict) and crops and isinstance(have.get(q.get("id")), list):
            got.append(set(map(str, crops.values())) <= set(map(str, have[q["id"]])))
    return sum(got) >= 0.8 * len(got) if got else None


def _painted(before, now, a, r):
    v = at(now, "traffic.pending")
    v = [] if v == {} else v
    return None if not isinstance(v, list) or not r.get("key") else not any((q.get("key") if isinstance(q, dict) else q) == r["key"] for q in v)


def _quiet(before, now, a, r):
    v = at(now, "fights.now")
    return not v if isinstance(v, (list, dict)) else None


def _furnished(before, now, a, r):
    """Another piece of the level stands, or the level is past furnishing."""
    b, n = row(before, "projects.open", "id", a.get("project_id")), row(now, "projects.open", "id", a.get("project_id"))
    if n is None or b is None:
        return None
    if not n or n.get("phase") not in ("furnish", "dig", (b or {}).get("phase")):
        return True
    if a.get("early") and n.get("phase") == "dig":       # (0.118) a shop of a level still being dug
        old, new = num(b, "early.done") or 0, num(n, "early.done")
        return None if new is None else new > old
    old, new = num(b or {}, "furnish.done") or 0, num(n, "furnish.done")
    return None if new is None else new > old or 0 < (num(n, "furnish.placed") or 0) <= new


def _unloaded(before, now, a, r):
    b, n = num(before, "trade.at_depot"), num(now, "trade.at_depot")
    return None if b is None or n is None else n == 0 or n < b


def _approved(before, now, a, r):
    b, n = rows(before, "orders"), rows(now, "orders")
    if b is None or n is None:
        return None
    ids = {o.get("id") for o in b if o.get("validated") is False}
    return not any(o.get("id") in ids and o.get("validated") is False for o in n) if ids else None


def _mood_fed(before, now, a, r):
    """Of the moods that waited one has more of what it wants, or is over."""
    b, n = rows(before, "moods.list"), rows(now, "moods.list")
    if b is None or n is None:
        return None
    have = {q.get("unit_id"): q.get("items_have") or 0 for q in n}
    short = [q for q in b if (q.get("items_have") or 0) < (q.get("items_needed") or 0)]
    return any(q.get("unit_id") not in have or have[q["unit_id"]] > (q.get("items_have") or 0) for q in short) if short else None


def _instruments(before, now, a, r):
    b, n = [sum(num(q, "have.instruments") or 0 for q in x) if x is not None else None for x in (rows(before, "locations.list"), rows(now, "locations.list"))]
    return None if b is None or n is None else n > b


def _felled(before, now, a, r):
    b, n = num(before, "wood.trees_removed"), num(now, "wood.trees_removed")
    if n is not None and b is not None and n < b:
        return None                     # a new count
    return None if b is None or n is None else n > b


def _petition(before, now, a, r):
    p = at(now, "petitions")
    if not isinstance(p, dict) or "error" in p or "orders" not in p or a.get("id") is None:
        return None
    left = [] if p.get("pending") is None else rows(now, "petitions.pending")       # (none waits: the bridge leaves the list out)
    return None if left is None else not any(q.get("id") == a["id"] for q in left)


def _terms(before, now, a, r):
    have, want = at(now, "trade.terms"), r.get("terms")
    return all(have.get(k) == v for k, v in want.items()) if isinstance(have, dict) and isinstance(want, dict) else None


def _focus(before, now, a, r):
    n = num(now, "wood.focus")
    return None if n is None else (n > 0) == bool(a.get("on"))


def _opened(before, now, a, r):
    v = at(now, "trade.trader.last_open.opened")
    return v if isinstance(v, bool) else None


def _cook(before, now, a, r):
    w = now.get("welfare")
    if isinstance(w, dict) and w and "error" not in w:       # who the kitchens are kept for; no `cook`: nobody (lua/ai-welfare.lua)
        unit = (w.get("cook") or {}).get("unit")
        return unit is None if a.get("release") else unit is not None
    v = at(now, "supplies.cooks.staffed")
    return r.get("unit_id") in v if isinstance(v, list) and r.get("unit_id") is not None else None


def _stray(before, now, a, r):
    b, n = at(before, "military.gear.stray"), at(now, "military.gear.stray")
    if not isinstance(b, dict) or not isinstance(n, dict) or not isinstance(n.get("n"), int):
        return None
    # (0.113) of the kinds it put back: the shoes and gloves on no list are told, never moved, and hid the weapons
    kinds = r.get("by_kind") if isinstance(r.get("by_kind"), dict) else {}
    if not kinds:                   # it put nothing back (or does not say what): the whole heap has the word
        b, n = b.get("n"), n["n"]
        return None if not isinstance(b, int) else n == 0 or n < b
    b, n = [sum((at(x, f"orphan.{k}") or 0) + ((at(x, "unlisted.WEAPON") or 0) if k == "WEAPON" else 0) for k in kinds) for x in (b, n)]
    return n == 0 or n < b


def _down_again(before, now, a, r):
    rs = rows(now, "entrances.stranded")
    return None if rs is None else not any(a.get("unit_id") in (q.get("id"), q.get("unit_id")) for q in rs)


def _pile(before, now, a, r):
    b, n = num(before, "food_store.piles_total"), num(now, "food_store.piles_total")
    return True if row(now, "food_store.piles", "id", r.get("pile_id")) else None if b is None or n is None else n > b


PIECES = {"statue": "Statue", "coffin": "Coffin", "table": "Table", "chair": "Chair", "bed": "Bed", "chest": "Box", "box": "Box", "cabinet": "Cabinet",
          "bookcase": "Bookcase", "door": "Door", "chain": "Chain", "armorstand": "Armorstand", "weaponrack": "Weaponrack"}


def _piece(before, now, a, r):
    k = PIECES.get(str(a.get("what") or "").lower())
    b, n = (num(before, f"buildings.other.{k}"), num(now, f"buildings.other.{k}")) if k else (None, None)
    return None if n is None or book(at(before, "buildings.other")) is None else n > (b or 0)


def _office(before, now, a, r):
    q = at(now, f"offices.offices.{a.get('office')}")
    return bool(q.get("held")) if isinstance(q, dict) and isinstance(q.get("held"), (list, dict)) else None


def _narrow(before, now, a, r):
    v = book(at(now, "labor.narrowed"))
    return None if v is None else bool(v.get(a.get("job"))) == (not a.get("widen"))


def _staffed(before, now, a, r):
    q = row(now, "locations.list", "id", a.get("location_id"))
    n = num(q or {}, f"jobs.{a.get('post')}.filled")
    return None if n is None else n > 0


def _home(before, now, a, r):
    out = rows(now, "hunt.hunts")
    ids = set(r.get("recalled") or a.get("squad_ids") or [])
    return None if out is None or not ids else not any(ids & set(h.get("squads") or [h.get("squad_id")]) for h in out if isinstance(h.get("squads") or [], list))


def _standing(before, now, a, r):
    have, want = at(now, "dead.standing"), a.get("orders")
    keys = [k for k in want if k in have] if isinstance(have, dict) and isinstance(want, dict) else []
    return all(int(have[k] or 0) == int(want[k] or 0) for k in keys) if keys else None


def _parked(before, now, a, r):
    q = row(now, "projects.open", "id", a.get("project_id"))
    return None if q is None else True if not q else bool(q.get("parked"))


def _order_runs(before, now, a, r):
    orders = rows(now, "orders")
    return None if orders is None else any(q.get("active") for q in orders)


def _unforbidden(before, now, a, r):
    b, n = num(before, "cleanup.items.forbidden"), num(now, "cleanup.items.forbidden")
    return None if b is None or n is None else n < b or n == 0


def _shown(before, now, a, r):
    q = row(now, "artifacts.artifacts", "item_id", a.get("item_id"))
    return None if not q else q.get("state") == "displayed"


def _works(before, now, a, r):
    """The work stands in the book ({"moat": {...}, "magma:MagmaForge": {...}}), a step on if it did before. At the
    same step: None, a long dig is no failure."""
    got = []
    for s in (before, now):
        v = at(s, "waterworks.works")
        if not isinstance(v, (dict, list)):
            return None
        got.append(next((q for k, q in v.items() if k.split(":")[0] == a.get("kind") and isinstance(q, dict)), None) if isinstance(v, dict) else None)
    b, n = got
    return False if not n else True if not b or n.get("stage") != b.get("stage") else None


def _tool(before, now, a, r):
    v = at(now, f"tools.{a.get('name')}")
    return v == a["enabled"] if isinstance(v, bool) and isinstance(a.get("enabled"), bool) else None


def _trader(before, now, a, r):
    t = at(now, "trade.trader")
    return bool(t.get("at_depot") or t.get("coming") or t.get("job") or t.get("fresh")) if isinstance(t, dict) and "at_depot" in t else None


def _dig(before, now, a, r):
    b, n = row(before, "projects.open", "id", a.get("project_id")), row(now, "projects.open", "id", a.get("project_id"))
    if n is None or b is None:
        return None
    if not n or n.get("phase") != "dig":
        return True
    new = num(n, "dig.dug")
    return None if new is None else new > (num(b or {}, "dig.dug") or 0)


def _switches(before, now, a, r):
    """The World-screen sender's switches stand as asked (those the bridge knows)."""
    q = at(now, "missions.send")
    keys = [k for k, v in a.items() if isinstance(v, bool) and isinstance(q.get(k), bool)] if isinstance(q, dict) else []
    return all(q[k] == a[k] for k in keys) if keys else None


def _masons_stone(before, now, a, r):
    """(0.111) The masons have more stone they take (a vein of carnelian is none)."""
    b, n = num(before, "stone_use.usable"), num(now, "stone_use.usable")
    return None if b is None or n is None else n > b


def _butchered(before, now, a, r):
    b, n = num(before, "herd.tame"), num(now, "herd.tame")
    return None if b is None or n is None else n < b


def _said(key):
    """Worth watching only if the answer counts something under that word."""
    return lambda a, r: bool(r.get(key))


def _e(action, what, days, check, cls="works", **more):
    return {"action": action, "what": what, "within_days": days, "check": check, "class": cls, "hold_days": 0, **more}


def _room_polished(before, now, a, r):
    """(0.112) This room's: that somebody smooths somewhere was true every day, and the ask went on for ever."""
    def room(s):
        every = [q for n in rows(s, "noble_demands.nobles") or [] for q in n.get("rooms") or [] if isinstance(q, dict)]
        return next((q for q in every if q.get("zone_id") == a.get("zone_id")), None)
    was, q = room(before), room(now)
    if was is None or q is None:
        return None

    def left(x):
        return sum(x[k] for k in ("smooth_left", "engrave_left") if isinstance(x.get(k), int))
    return left(q) + (q.get("polish_pending") or 0) == 0 or left(q) < left(was) or (q.get("polish_pending") or 0) > (was.get("polish_pending") or 0) or (q.get("value") or 0) > (was.get("value") or 0)


EFFECTS = [
    _e("orders_first", "somebody is at an order put first, or it got smaller", 7, _first, when=_said("first")),
    _e("set_farm_crops", "the plots carry the crops they were set to", 2, _crops, when=_said("changed")),
    _e("paint_traffic", "that place no longer waits for its paint", 2, _painted),
    _e("break_fights", "nobody fights", 1, _quiet, "survival"),
    _e("seed_reserve", "the watch over seeds is on", 1, _true("tools.seedwatch"), "survival", when=_said("seedwatch")),
    _e("kitchen_cheap", "no cheap food left to ban", 2, _zero("farms_kitchen.cheap_new"),
       when=lambda a, r: not r.get("short") and not r.get("lifted")),      # (0.113) the bridge let some go: too little else to cook
    _e("kitchen_drinks", "no drink left to ban", 2, _zero("farms_kitchen.drinks_new")),
    _e("furnish_project", "another piece of the level stands", 28, _furnished),
    _e("relieve_haulers", "a cook is freed of hauling", 2, lambda b, n, a, r: None if num(n, "hauling.haulers.relieved") is None else num(n, "hauling.haulers.relieved") > 0,
       when=lambda a, r: bool(r.get("cooks")) and not r.get("back")),
    _e("unload_depot", "less lies at the depot", 7, _unloaded, when=_said("items")),
    _e("approve_orders", "the orders are approved", 1, _approved, "survival", when=_said("approved")),
    _e("polish", "somebody smooths or engraves", 14, _jobs(*LABOR_JOBS), when=_said("designated")),
    _e("polish_room", "the room's walls are marked, or its polish got further", 14, _room_polished, when=_said("designated")),
    _e("engrave_project", "somebody smooths or engraves", 14, _jobs(*LABOR_JOBS), when=_said("engraved")),
    _e("mood_rush", "a mood has more of what it waits for", 14, _mood_fed, "survival"),
    _e("order_instrument", "more instruments in the taverns and temples", 112, _instruments),
    _e("fell_near", "a tree was felled", 14, _felled, when=_said("marked")),
    _e("mood_fell", "a tree was felled", 14, _felled, "survival", when=_said("marked")),
    _e("answer_petition", "the petition is off the list", 2, _petition),
    _e("trade_terms", "the terms stand", 1, _terms),
    _e("refresh_shelter", "the shelter is ready", 1, _true("civ_alert_ready"), "survival"),
    _e("wood_focus", "the woodcutters are as asked", 2, _focus),
    _e("hospital_cap", "the hospital's new share is known", 2, lambda b, n, a, r: None if rows(n, "mood_help.hospital_cap.list") is None else bool(rows(n, "mood_help.hospital_cap.list"))),
    _e("gather_plants", "somebody gathers", 7, _jobs("GatherPlants"), "survival", when=_said("marked")),
    _e("alarm_watch", "the watch over the enemies stands", 1, lambda b, n, a, r: None if num(n, "alarm_foes.n") is None else num(n, "alarm_foes.n") > 0, "defence", when=_said("watching")),
    _e("open_trade", "the trade was opened", 1, _opened),
    _e("call_trader", "the trader comes", 2, _trader),
    _e("train_cook", "the cook has the kitchen", 3, _cook),
    _e("free_stray_gear", "less gear lies without an owner", 3, _stray, "defence", when=_said("freed")),
    _e("gates_fell_tree", "the dwarf is no longer cut off", 14, _down_again, "survival"),
    _e("food_pile", "the food pile is there", 2, _pile),
    _e("place_in_zone", "the piece stands", 56, _piece),
    _e("appoint", "the office is held", 2, _office),
    _e("narrow_detail", "the work list is as asked", 2, _narrow),
    _e("staff_location", "the post is filled", 3, _staffed),
    _e("cancel_project", "the level is off the list", 1, _off_list("projects.open", "id", "project_id")),
    _e("hunt_recall", "the squad hunts no more", 1, _home, "defence"),
    _e("set_standing_orders", "the standing orders are as asked", 1, _standing),
    _e("park_project", "the level is parked", 1, _parked),
    _e("bootstrap_chair", "an order of the fort has started", 14, _order_runs, "survival"),
    _e("unforbid_items", "less is forbidden", 2, _unforbidden, when=_said("unforbidden")),
    _e("show_artifact", "the artifact is on show", 28, _shown),
    _e("water_work", "the work is a step further", 28, _works, when=lambda a, r: not any(a.get(k) for k in ("shut", "retire", "recheck", "reopen")), hold_days=28),
    _e("tool", "the tool is as asked", 1, _tool),
    _e("mission_opts", "the sender's switches are as asked", 3, _switches, hold_days=3),
    _e("muster_stay", "the squad is kept at the muster", 1, lambda b, n, a, r: None if num(n, "muster.stay.given") is None else num(n, "muster.stay.given") > 0, "defence", when=_said("stay")),
    _e("quarry", "the masons have more stone they take", 28, _masons_stone, when=_said("tiles")),
    _e("slaughter_one", "a tame animal fewer", 14, _butchered),
    _e("renew_well_dig", "its tiles are being dug", 14, _dig, "survival"),
]
MEASURES = [{"name": "asks held because they never came", "read": lambda s: num(s, "_effect_held"), "good": "<= 40", "over": "last"}]
