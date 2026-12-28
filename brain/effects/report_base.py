"""Survival and defence actions that no package speaks for: what must be true after each.
A package that names one of these actions takes its place (BASE)."""

from __future__ import annotations

from effects._ways import at, book, down, num, row, rows, share, since, up, no_goods

PACKAGE = "1.6"
SWITCH = None
BASE = True
TITLE = "Survival and defence, the actions no other package speaks for"


# --- squads ------------------------------------------------------------------------------------------------

def _squad(report, a):
    return row(report, "military.squads", "id", a.get("squad_id"))


def _members(report, a):
    r = _squad(report, a)
    return None if r is None else r.get("members") if r else 0


def _orders(before, now, a, r):
    """Cleared: no order of the AI's left. A kill order: the squad has it, or its foe is gone."""
    q = _squad(now, a)
    if not q:
        return None
    if a.get("clear"):
        return q.get("ai_orders") == 0 if "ai_orders" in q else None
    if q.get("ai_orders"):
        return True
    foes, gone = a.get("kill"), rows(now, "others_on_map.threats")
    foes = foes if isinstance(foes, list) else [foes]
    return None if gone is None else not any(f.get("id") in foes for f in gone)


def _filled(before, now, a, r):
    b, n = _members(before, a), _members(now, a)
    return None if b is None or n is None else n > b


def _trimmed(before, now, a, r):
    b, n = num(before, "dwarves.in_squads"), num(now, "dwarves.in_squads")
    return None if b is None or n is None else n < b


def _stationed(before, now, a, r):
    q = _squad(now, a)
    return bool(q.get("ai_orders") or q.get("orders")) if q else None


def _routine(before, now, a, r):
    q, want = _squad(now, a), str(a.get("routine") or "").lower()
    return want in str(q.get("routine") or "").lower() if q and want else None


def _barracks(before, now, a, r):
    """The squad stands on the room's list (28 of 28 refused or undone on 24 Dec, and nobody saw it)."""
    q = row(now, "military.barracks", "id", a.get("to") or a.get("zone_id") or r.get("zone_id"))
    return None if q is None else a.get("squad_id") in (q.get("squads") or [])


def _made(before, now, a, r):
    if rows(now, "military.squads") is None or r.get("squad_id") is None:
        return None
    return ((row(now, "military.squads", "id", r["squad_id"]) or {}).get("members") or 0) >= 2      # (r3) no such squad: not made


def _sheltered(before, now, a, r):
    if isinstance(a.get("station"), dict):                     # (0.113) posted between the danger and the shelter, not in it
        men = [row(now, "military.squads", "id", i) for i in a.get("squads") or []]
        if not men or not all(men):
            return None
        men = [q for q in men if q.get("members")]             # (the bridge calls one at such a post `sheltering` too; a hunt is no post)
        return all(q.get("stationed") or q.get("sheltering") for q in men) if men else None
    got = [row(now, "hunt.squads", "id", i) for i in a.get("squads") or []]
    return None if not got or None in got else all(q.get("sheltering") for q in got if q)


def _hunting(before, now, a, r):
    out, past = rows(now, "hunt.hunts"), rows(now, "hunt.history")
    if out is None:
        return None
    return any(h.get("target_id") == a.get("target_id") for h in out + (past or []))


# --- arms --------------------------------------------------------------------------------------------------

def _kit(before, now, a, r):
    b, n, men = at(before, "military.gear.held"), at(now, "military.gear.held"), num(now, "military.gear.on_duty")
    if not isinstance(b, dict) or not isinstance(n, dict):
        return None
    keys = ("armored", "helmed", "booted", "gloved", "legged", "shielded")
    have = [n[k] for k in keys if isinstance(n.get(k), int)]
    if men and have and min(have) >= men:
        return True
    return sum(have) > sum(b[k] for k in keys if isinstance(b.get(k), int))


def _gaps(before, now, a, r):
    e = [up("military.gear.held.armed", "military.gear.on_duty")(before, now, a, r),
         up("military.gear.held.shielded", "military.gear.on_duty")(before, now, a, r)]
    return True if True in e else None if None in e else False


def _bolts(before, now, a, r):
    b, n = [sum((q.get("ammo") or {}).get("units") or 0 for q in rs) if rs is not None else None
            for rs in (rows(before, "military.squads"), rows(now, "military.squads"))]
    return None if b is None or n is None else True if n > b else up("military.gear.ranged_armed", "military.gear.ranged_places")(before, now, a, r)


def _hurried(before, now, a, r):
    old, new = rows(before, "orders"), rows(now, "orders")
    if old is None or new is None:
        return None
    was = {o.get("id"): o.get("amount_left") for o in old}
    left = {o.get("id"): o.get("amount_left") for o in new}
    got = [i for i in a.get("orders") or [] if i in was]
    off = since(now, "cancelled")
    return None if not got else any((i not in left and i not in off) or (left.get(i, was[i]) or 0) < (was[i] or 0) for i in got)


# --- gates and walls ---------------------------------------------------------------------------------------

def _gate(report, a):
    """The entrance's row, by its spot (the numbers are given anew)."""
    rs, spot = rows(report, "entrances.entrances"), a.get("entrance_spot")
    if rs is None:
        return None
    if isinstance(spot, str):
        return next((q for q in rs if f"{q.get('x')},{q.get('y')},{q.get('z')}" == spot), {})
    return next((q for q in rs if q.get("id") == (a.get("entrance_id") or a.get("id"))), {})


def _loops(before, now, a, r):
    """Shooting slits stand behind this gate, more than before (1,202 times "ok" for three wall tiles on 24 Dec)."""
    got = []
    for s in (before, now):
        rs, spot = rows(s, "siege.entrances"), a.get("entrance_spot")
        q = None if rs is None else next((q for q in rs if f"{q.get('x')},{q.get('y')},{q.get('z')}" == spot), None) \
            if isinstance(spot, str) else next((q for q in rs if q.get("id") == a.get("entrance_id")), None)
        got.append(num(q, "fortifications") if q else None)
    return None if got[1] is None or got[0] is None else got[1] > got[0]


def _opened(before, now, a, r):
    rs = rows(now, "entrances.entrances")
    return None if rs is None else not any(q.get("closed") for q in rs)


def _opened_one(before, now, a, r):
    q = _gate(now, a)
    return None if not q or "closed" not in q else not q["closed"]


def _armed(before, now, a, r):
    v = at(now, "entrances.armed")
    return v if isinstance(v, bool) else None


def _linked(before, now, a, r):
    rs = at(now, "entrances.unlinked_levers")
    if not isinstance(rs, (list, dict)):
        return None
    ids = [q.get("id") if isinstance(q, dict) else q for q in (rs if isinstance(rs, list) else [])]
    return a.get("lever_id") not in ids


def _gate_piece(before, now, a, r):
    b, n = _gate(before, a), _gate(now, a)
    if not b or not n:
        return None
    if n.get("gatehouse") not in (None, "none") and n.get("gatehouse") != b.get("gatehouse"):
        return True
    return len(n.get("equipment") or []) > len(b.get("equipment") or [])


def _way_moves(before, now, a, r):
    """The cavern way is at another step than when this one was ordered, and stays past it
    (B raised its bridge, broke through and raised it again 39 times on 24 Dec)."""
    b, n = at(before, "cavern_way.state"), at(now, "cavern_way.state")
    return None if b is None or n is None else n != b


def _way_step(a, r):
    return r.get("stage") not in (None, "search")


def _on(way):
    def check(before, now, a, r):
        v = at(now, way)
        return None if v is None else bool(v) == bool(a.get("on"))
    return check


def _indoors(before, now, a, r):
    n = num(now, "society.weather_keep_in.members")
    return None if n is None else (n > 0) == bool(a.get("on"))


# --- the living and the dead ------------------------------------------------------------------------------

def _drank(before, now, a, r):
    """The dwarf is off the thirsty list, or his thirst is lower than it was (not by the AI's own reset, 0.111)."""
    ids = a.get("units") if isinstance(a.get("units"), list) else [a.get("unit_id")]
    if a.get("type") == "thirst_patient" and since(now, "reset") & set(ids):
        return False
    new, old = rows(now, "thirst.list"), rows(before, "thirst.list")
    if new is None:
        return None
    was, t = {q.get("id"): q.get("timer") for q in old or []}, {q.get("id"): q.get("timer") for q in new}
    return all(i not in t or (isinstance(was.get(i), (int, float)) and isinstance(t[i], (int, float)) and t[i] < was[i]) for i in ids)


def _patients(before, now, a, r):
    n = num(now, "society.hospital_burrow.members")
    return None if n is None else n > 0


def _abed(before, now, a, r):
    sent = [q.get("unit_id") if isinstance(q, dict) else q for q in r.get("sent") or []]
    who, n = at(now, "infection.bed.who"), num(now, "infection.bed.sleeping")
    if isinstance(who, list) and sent:
        ids = [q.get("id") if isinstance(q, dict) else q for q in who]
        if any(i in ids for i in sent):
            return True
    return None if n is None else n > 0


def _sent_to_bed(a, r):
    return bool(r.get("sent"))


def _lids(before, now, a, r):
    rs = rows(now, "projects.well_lids")
    states = [q.get("gate") for q in rs or [] if q.get("gate") in ("open", "closed")]
    return None if not states else (all if a.get("close") else any)(g == ("closed" if a.get("close") else "open") for g in states)


def _rot(before, now, a, r):
    """What was marked has been carried off: the heap of marked things is smaller than right after the marking."""
    b, n, k = num(before, "disposal.marked_dump"), num(now, "disposal.marked_dump"), r.get("marked")
    k = a["count"] if isinstance(k, int) and isinstance(a.get("count"), int) else k          # (0.113) all marked since, a body a day in B y257
    n = None if n is None else n + since(now, "crumbled")           # (0.111) crumbled or let off the list is not carried off
    return None if b is None or n is None or not isinstance(k, int) else n < b + k and n <= max(b, k)


def _marked(a, r):
    return bool(r.get("marked"))


def _shop(before, now, a, r):
    b, n, k = book(at(before, "buildings.workshops")), book(at(now, "buildings.workshops")), a.get("kind")
    bf, nf = at(before, "buildings.furnaces"), at(now, "buildings.furnaces")
    if n is None or b is None or not k:
        return None
    return (n.get(k) or (nf or {}).get(k) or 0) > (b.get(k) or (bf or {}).get(k) or 0)


def _fed_pile(before, now, a, r):
    q = row(now, "logistics.feeders", "id", a.get("building_id"))
    return None if not q else bool(q.get("has"))


def _hands(before, now, a, r):
    """More do it than when it was asked (0.111: "somebody does it" was true before; fishing was given five times in 9 days)."""
    b, n = at(before, "labor.jobs"), at(now, "labor.jobs")
    b, n = [(s or {}).get(a.get("job")) if isinstance(s, dict) else None for s in (b, n)]
    if not isinstance(n, dict) or not isinstance(n.get("doing"), int) or not isinstance(b, dict) or not isinstance(b.get("doing"), int):
        return None
    return n["doing"] > b["doing"]


def _dig_moves(before, now, a, r):
    """Tiles of this level were dug since, or it is past digging."""
    pid = a.get("project_id") or r.get("project_id")
    b, n = row(before, "projects.open", "id", pid), row(now, "projects.open", "id", pid)
    if n is None:
        return None
    if not n:
        return True                       # off the list of open ones: done, or given up (its own line says so)
    if n.get("phase") != "dig":
        return True
    old, new = num(b or {}, "dig.dug") or 0, num(n, "dig.dug")
    return None if new is None else new > old


def _finished(before, now, a, r):
    q = row(now, "registry", "id", a.get("project_id"))
    return None if not q else q.get("phase") in ("done", r.get("phase") or "done")       # (0.113) or engraved from now on, as the answer said


def _sent(before, now, a, r):
    """The mission went off (66 of 84 raids stopped at the World screen on 24 Dec)."""
    last = at(now, "missions.send.last")
    if isinstance(last, dict) and last.get("site_id") == a.get("site_id"):
        return last.get("result") == "sent"
    out = rows(now, "missions.controllers")
    return None if out is None else True if any(q.get("site_id") == a.get("site_id") for q in out) else None


def _capped(before, now, a, r):
    want = a.get("cap") if a.get("cap") is not None else a.get("population_cap")
    n = num(now, "society.pop_cap")
    return None if n is None or want is None else n == want


def _worked(before, now, a, r):
    """The order got smaller, or left the list (the order lines say when it was cancelled as stuck)."""
    rs, i = rows(now, "orders"), r.get("order_id")
    if rs is None or i is None:
        return None
    q = next((o for o in rs if o.get("id") == i), None)
    if q is None:
        return None if no_goods(now, None, i) else i not in since(now, "cancelled")      # (0.111) taken off by the AI itself: nothing came of it
    left, total = q.get("amount_left"), q.get("amount_total")
    got = (at(q, "jobs.working") or 0) > 0 or (isinstance(left, int) and isinstance(total, int) and left < total)
    return None if not got and no_goods(now, q, i) else got


def _e(action, what, days, check, cls, **more):
    return {"action": action, "what": what, "within_days": days, "check": check, "class": cls, **more}


S, D, W = "survival", "defence", "works"
EFFECTS = [
    _e("squad_orders", "the squad's order is as asked", 1, _orders, D, hold_days=0),
    _e("squad_fill", "the squad has more men", 3, _filled, D),
    _e("squad_trim", "fewer dwarves are soldiers", 3, _trimmed, D),
    _e("squad_release", "fewer dwarves are soldiers", 3, _trimmed, S),
    _e("squad_station", "the squad has its order", 1, _stationed, D, hold_days=0,
       when=lambda a, r: a.get("what") != "the muster"),        # (0.113) that one lasts 16 seconds: muster_111 has the word on it
    _e("squad_routine", "the squad keeps the routine", 2, _routine, D),
    _e("squad_barracks", "the squad has that room as its barracks", 3, _barracks, D),
    _e("gear_barracks_move", "the squad has that room as its barracks", 3, _barracks, D),
    _e("gear_drill_zone", "the squad has that room as its barracks", 3, _barracks, D),
    _e("make_squad", "the squad has two men or more", 14, _made, D),
    _e("shelter_squads", "the squads are inside, or at their post", 2, _sheltered, D, hold_days=0),
    _e("hunt_send", "the hunt is on", 2, _hunting, D, hold_days=0),
    _e("assign_kit", "more armour is worn", 14, _kit, D, hold_days=0),
    _e("assign_weapons", "more soldiers hold a weapon", 14, up("military.gear.held.armed", "military.gear.on_duty"), D, hold_days=0),
    _e("fix_gear_gaps", "more soldiers hold a weapon or shield", 14, _gaps, D),
    _e("assign_bolts", "the bowmen have more bolts", 14, _bolts, D),
    _e("assign_quivers", "more quivers are carried", 14, up("military.gear.quivers_carried", "military.gear.ranged_places"), D, hold_days=0),
    _e("gear_now", "the hurried orders got smaller", 7, _hurried, D, hold_days=0),
    _e("fortify_post", "another shooting slit is carved", 28, _loops, D),
    _e("place_traps", "more traps stand", 56, up("buildings.other.Trap", counts=True), D, hold_days=0),
    _e("place_gate_lever", "another lever stands", 28, up("buildings.trap_kinds.Lever", counts=True), D, hold_days=0),
    _e("link_lever", "the lever is linked", 14, _linked, D),
    _e("fortify_entrance", "the gate has a new piece", 28, _gate_piece, D, hold_days=0),
    _e("build_gatehouse", "the gatehouse stands", 84, _gate_piece, D, hold_days=0),
    _e("place_siege_shop", "the siege workshop stands", 56, up("siege.shops"), D, hold_days=14),
    _e("arm_gates", "the gates are armed", 1, _armed, D, hold_days=0),
    _e("open_gates", "no gate is shut", 2, _opened, S, hold_days=0),
    _e("open_entrance", "that gate is open", 2, _opened_one, S, hold_days=0),
    _e("cavern_way", "the cavern way is past that step", 28, _way_moves, W, when=_way_step),
    _e("civ_alert", "the alarm is as asked", 1, _on("civ_alert"), S, hold_days=0),
    _e("weather_burrow", "the burrow is as asked", 2, _indoors, S, hold_days=0),
    _e("fight_watch", "the watch over fights is as asked", 1, _on("fights.on"), S, hold_days=0),
    _e("thirst_patient", "the patient drank", 3, _drank, S, hold_days=0),
    _e("insane_water", "they drank", 2, _drank, S, hold_days=0),
    _e("hospital_burrow", "patients are in the burrow", 2, _patients, S, hold_days=0, when=lambda a, r: bool(r.get("members"))),
    _e("bed_rest", "the sick lie in bed", 3, _abed, S, hold_days=0, when=_sent_to_bed),
    _e("place_well", "another well stands", 84, up("buildings.other.Well", counts=True), S, hold_days=0),
    _e("well_shaft", "the lids are as asked", 7, _lids, S, hold_days=0),
    _e("water_zone", "a water zone is there", 2, lambda b, n, a, r: None if num(n, "thirst.water_zones") is None else num(n, "thirst.water_zones") > 0, S),
    _e("clear_miasma", "what was marked is carried off", 14, _rot, S, hold_days=0, when=_marked),
    _e("mark_dump", "what was marked is carried off", 14, _rot, S, hold_days=0, when=_marked, adds=True),
    _e("entomb_dead", "fewer dead lie unburied", 14, down("dead.unburied"), S, hold_days=0),
    _e("coffins_anywhere", "another coffin stands", 28, up("buildings.other.Coffin", counts=True), S, hold_days=0),
    _e("were_vault", "another vault stands", 56, up("threats.were.were_cells.built"), S, hold_days=0),
    _e("release_prisoners", "fewer sit in jail", 2, lambda b, n, a, r: None if rows(n, "justice.prisoners") is None or rows(b, "justice.prisoners") is None
       else len(rows(n, "justice.prisoners")) < max(1, len(rows(b, "justice.prisoners"))), S, hold_days=0),
    _e("house_dwarves", "fewer grown dwarves lack a room", 3, down("homes.adults_roomless"), S, hold_days=0),
    _e("make_pasture", "fewer grazers stand without grass", 7, down("society.grazers_unpastured"), S, hold_days=0),
    _e("pasture", "fewer grazers stand without grass", 7, down("society.grazers_unpastured"), S, hold_days=0),
    _e("farm_plots", "more plots are built", 56, up("farms.built"), S, hold_days=0),
    _e("place_mood_shop", "the workshop stands", 28, _shop, S, hold_days=0),
    _e("feeder_pile", "the workshop has its pile", 3, _fed_pile, W),
    _e("assign_labor", "more dwarves do that work, and keep it", 3, _hands, S, hold_days=7, when=lambda a, r: bool(r.get("assigned"))),
    _e("prioritize_dig", "its tiles are being dug", 14, _dig_moves, W, hold_days=0),
    _e("start_project", "its tiles are being dug", 28, _dig_moves, W, hold_days=0),
    _e("finish_project", "the level is built: done, or only engraved now", 3, _finished, W),
    _e("call_migrants", "more dwarves live here", 112, up("dwarves.total"), S, hold_days=0),
    _e("send_mission", "the mission went off", 2, _sent, W, hold_days=0),
    _e("set_population_cap", "the cap is as asked", 2, _capped, W, hold_days=0),
    _e("work_order", "the order is being worked", 14, _worked, W, hold_days=0,
       when=lambda a, r: a.get("recipe") != "encrust_goods"),   # (0.113) DF never counts such an order down: orders_3_1 reads the gems
]


def _workers(report):
    a, s = num(report, "dwarves.adults"), num(report, "dwarves.in_squads")
    return None if not a or s is None else round(100.0 * (a - s) / a, 1)


MEASURES = [
    {"name": "workers, % of the adults", "read": _workers, "good": ">= 45"},
    {"name": "soldiers with a weapon in hand, %", "read": share("military.gear.held.armed", "military.gear.on_duty"), "good": ">= 95"},
    {"name": "thirsty dwarves", "read": lambda s: num(s, "thirst.thirsty"), "good": "<= 2"},
    {"name": "things marked for the dump", "read": lambda s: num(s, "disposal.marked_dump"), "good": "<= 40"},
    {"name": "dead lying unburied", "read": lambda s: num(s, "dead.unburied"), "good": "<= 0"},
    {"name": "buildings and digs stuck", "read": lambda s: num(s, "stuck.total"), "good": "<= 10"},
]
DONE = "Every survival and defence action of a night has a verdict: seen, late, never or undone."
