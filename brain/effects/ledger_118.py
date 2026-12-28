"""3.9, 0.118: the ledger's largest gaps of 26 Dec (fourteen runs of 0.110 to 0.116: 88.6% of what was done had a verdict).
Two kinds: actions without a check though the report has the word, and actions whose own package's check speaks of
another variant only, so that they ended "unknown" every time (court_furnish 33 of 33, give_room 13 of 13).
Not judged, for want of a word in the report: restrict_water, join_levels, furnish_liked, unstick_uniforms, alarm_work_in,
explore_dig, mine_ore for gems, landmark_step. Another package's check goes before these (BASE)."""

from __future__ import annotations

from effects._ways import at, book, count, num, row, rows

PACKAGE = "3.9.2"
SWITCH = None
BASE = True
TITLE = "The ledger's largest gaps closed"
DONE = "90% of a night's actions judged by their effect"

LOCATIONS = {"tavern": "INN_TAVERN", "temple": "TEMPLE", "library": "LIBRARY", "hospital": "HOSPITAL"}
FURNITURE = {"Armorstand": "stands", "Weaponrack": "racks", "Cabinet": "cabinets", "Box": "boxes", "Chest": "boxes"}


def _set(way):
    """A switch of the bridge stands as sent."""
    def check(before, now, a, r):
        v = at(now, way)
        return v is a["on"] if isinstance(v, bool) and isinstance(a.get("on"), bool) else None
    return check


def _more(way):
    def check(before, now, a, r):
        b, n = num(before, way), num(now, way)
        return None if b is None or n is None else n > b
    return check


def _fewer(way):
    def check(before, now, a, r):
        b, n = num(before, way), num(now, way)
        return None if n is None else True if n == 0 else None if b is None else n < b
    return check


# --- rooms and works ---------------------------------------------------------------------------------------

def _in_room(before, now, a, r):
    """The noble has one more of that piece in his rooms (the package asks a titled noble's room for its worth; every one
    asked for on 26 Dec was a sheriff's or a captain's)."""
    k = FURNITURE.get(a.get("what"))
    b, n = (row(x, "court.pieces.have", "unit_id", a.get("unit_id")) for x in (before, now))
    if not k or not n:
        return None
    return (n.get(k) or 0) > ((b or {}).get(k) or 0)


def _room_given(before, now, a, r):
    """He no longer waits for that room. Only for one who stood on the list with it."""
    b, n = (row(x, "noble_rooms.nobles", "unit_id", a.get("unit_id")) for x in (before, now))
    if n is None or a.get("kind") not in ((b or {}).get("needs") or []):
        return None
    return a["kind"] not in (n.get("needs") or [])


# next_step's own order (lua/ai-feat-depot.lua)
DEPOT_STEPS = ("plan", "dig", "depot", "bridge", "lever", "gate", "link", "raise", "passage", "door", "open", "scan", "lower", "move", "done")


def _depot_step(before, now, a, r):
    """The inner depot is past the step asked for (its package looks at the digging alone); thrown back is not past it."""
    was, step = r.get("step"), at(now, "inner_depot.step")
    if was in ("dig", "depot", "scan") or was not in DEPOT_STEPS or step not in DEPOT_STEPS:
        return None
    return DEPOT_STEPS.index(step) > DEPOT_STEPS.index(was)


def _lane(before, now, a, r):
    q, part = row(now, "siege_lane.lanes", "id", a.get("entrance_id")), a.get("step")
    if q is None:
        return None
    b, p = num(q, f"{part}.built"), num(q, f"{part}.planned")
    return False if not q else None if b is None or not p else b >= p


def _shops(before, now, a, r):
    kinds = [q.get("kind") for q in r.get("placed") or [] if isinstance(q, dict)]
    have = [sum((count(x, f"buildings.workshops.{k}") or 0) + (count(x, f"buildings.furnaces.{k}") or 0) for k in kinds) for x in (before, now)]
    return None if not kinds or book(at(now, "buildings.workshops")) is None or book(at(before, "buildings.workshops")) is None else have[1] > have[0]


def _place(before, now, a, r):
    k = LOCATIONS.get(a.get("kind"))
    b, n = (count(x, f"locations.count.{k}") for x in (before, now))
    return None if not k or b is None or n is None else n > b


def _access(before, now, a, r):
    """The flags of those changed stand as asked."""
    ids, got = r.get("changed"), []
    for i in ids if isinstance(ids, list) else []:
        q = row(now, "locations.list", "id", i)
        if q and isinstance(q.get("flags"), (list, dict)):
            got.append(("VISITORS_ALLOWED" in q["flags"]) == a.get("visitors")
                       and (a.get("non_citizens") is None or ("NON_CITIZENS_ALLOWED" in q["flags"]) == a["non_citizens"]))
    return all(got) if got else None


def _finished(before, now, a, r):
    q = row(now, "registry", "id", a.get("project_id"))
    return None if not q else q.get("phase") == "done"


def _smoothed(before, now, a, r):
    """Its walls were marked first (step "smooth"). None: they may all be done already."""
    v = at(now, "jobs.by_type")
    return True if isinstance(v, dict) and (v.get("SmoothWall") or v.get("SmoothFloor")) else None


def _built(before, now, a, r):
    """None of the pieces put first still waits (the list is cut at its longest waiting: gone from a cut list says nothing)."""
    ids, q, n = r.get("moved"), rows(now, "built_watch.list"), num(now, "built_watch.n")
    if q is None or not isinstance(ids, list) or not ids:
        return None
    return False if {x.get("id") for x in q} & set(ids) else True if n is not None and n <= len(q) else None


def _barrels(before, now, a, r):
    q = row(now, "food_store.piles", "id", a.get("pile_id"))
    return None if not q or "barrels" not in q else q["barrels"] == a.get("barrels")


# --- hands -------------------------------------------------------------------------------------------------

def _shop_hands(before, now, a, r):
    """A labour of the benches (report_base reads miners, woodcutters, planters, fishers, gatherers): the jobs that waited for
    it are gone or fewer, or more dwarves have it."""
    job = a.get("job")
    if at(now, f"labor.jobs.{job}") is not None:
        return None
    b, n = (row(x, "labor.waiting", "labor", job) for x in (before, now))
    if not b or n is None:
        return None                                       # nothing waited, or not told
    return not n or (n.get("holders") or 0) > (b.get("holders") or 0) or (n.get("jobs") or 0) < (b.get("jobs") or 0)


def _relieved(before, now, a, r):
    b, n = num(before, "hauling.haulers.relieved"), num(now, "hauling.haulers.relieved")
    if n is None:
        return None
    return n < (b or 0) or n == 0 if a.get("back") else n >= max(1, min(b or 0, 1)) and (b is None or n > b or n >= len(r["relieved"]))


def _cutters(before, now, a, r):
    n = num(now, "labor.jobs.woodcutting.doing")
    return None if n is None else n >= min(a.get("want") or 1, r.get("fit") or 1)


def _calm(before, now, a, r):
    """Nobody is left on free days."""
    out = rows(now, "freetime.out")
    return None if out is None else not out


def _lighter(before, now, a, r):
    q = row(now, "minds.list", "id", a.get("unit_id"))
    return None if q is None else bool(q)


def _tended(before, now, a, r):
    """None waits, or a hospital has taken one in since; not if one more has died waiting. Its package follows the bleeding."""
    w, d = num(now, "wounded.waiting"), [num(x, "wounded.died") or 0 for x in (before, now)]
    if w is None:
        return None
    from effects import health_wounded as EW
    if d[1] > d[0] and not EW.another_died(before, now, EW._asked(r)):       # (0.118q: another's death says nothing of this order)
        return False
    old, new = ({(q.get("id"), q.get("at")) for q in rows(x, "wounded.waits") or []} for x in (before, now))
    return w == 0 or bool(new - old)


# --- land, herd, water -------------------------------------------------------------------------------------

def _fruit(before, now, a, r):
    n, p = num(now, "provisions.fruit.ai_zones"), num(now, "provisions.fruit.paused")
    if n is None:
        return None
    if isinstance(a.get("pause"), bool):
        return None if p is None else (p > 0) == a["pause"]
    b = num(before, "provisions.fruit.ai_zones")
    return None if b is None else n > b


def _grove(before, now, a, r):
    q = at(now, "forestry.grove")
    return None if num(now, "forestry.surface.trees") is None else isinstance(q, dict) and q.get("x1") is not None and not q.get("marked")


def _zone(before, now, a, r):
    """The AI's own water zone stands in its list (the thirst report counts zones only while somebody is thirsty)."""
    q = rows(now, "env_hazards.frost.zones")
    return None if q is None or r.get("x") is None else any((z.get("x"), z.get("y")) == (r["x"], r.get("y")) for z in q)


def _zones_gone(before, now, a, r):
    q, gone = rows(now, "env_hazards.frost.zones"), {(z.get("x"), z.get("y"), z.get("z")) for z in r.get("removed") or [] if isinstance(z, dict)}
    return None if q is None or not gone else not any((z.get("x"), z.get("y"), z.get("z")) in gone for z in q)


def _kept(way):
    def check(before, now, a, r):
        n = num(now, way)
        return None if n is None or not isinstance(r.get("kept"), int) else n >= r["kept"]
    return check


def _trained(before, now, a, r):
    """One more is in training, or was trained since."""
    b, n = ([num(x, "herd.in_training"), num(x, "herd.war"), num(x, "herd.hunters") or 0] for x in (before, now))
    return None if None in b + n else sum(n) > sum(b)


def _drink(before, now, a, r):
    """The brewing put first keeps up: what lies in store has not fallen."""
    b, n = num(before, "stocks.drink"), num(now, "stocks.drink")
    return None if b is None or n is None else n >= b


def _some(key):
    return lambda a, r: bool(r.get(key))


def _e(action, what, days, check, cls="works", **more):
    return {"action": action, "what": what, "within_days": days, "check": check, "class": cls, "hold_days": 0, **more}


EFFECTS = [
    # the bridge's own switches, read back
    _e("works_mode", "the bridge puts works first as asked", 1, _set("works_finish.mode")),
    _e("bodies_mode", "the bridge clears bodies as asked", 1, _set("bodies.on")),
    _e("reuse_mode", "the bridge gives old rooms a new use as asked", 1, _set("reuse.mode")),
    _e("speed_tuning", "the bridge's pace is as asked", 1, _set("speed.on")),
    _e("wood_opts", "the bridge's woodcutting is as asked", 1, _set("wood.on")),
    _e("seal_keep", "the keeping of the seal is as asked", 1, _set("seal_walls.on"), "defence"),
    _e("alarm_watch", "no enemy is watched any more", 1, lambda b, n, a, r: None if num(n, "alarm_foes.n") is None else num(n, "alarm_foes.n") == 0,
       "defence", when=lambda a, r: a.get("ids") == []),
    _e("setup_shelter", "the shelter is ready", 1, lambda b, n, a, r: at(n, "civ_alert_ready") if isinstance(at(n, "civ_alert_ready"), bool) else None, "survival"),
    _e("well_safety", "the wells are watched", 1, lambda b, n, a, r: at(n, "well_safety.watching") if isinstance(at(n, "well_safety.watching"), bool) else None,
       "survival", when=_some("watch_started")),
    # rooms and works
    _e("court_furnish", "one more such piece is in the noble's rooms", 14, _in_room),
    _e("give_room", "he no longer waits for that room", 3, _room_given),
    _e("inner_depot", "the depot inside is past that step", 28, _depot_step),
    _e("siege_lane", "that part of the lane stands", 28, _lane, "defence"),
    _e("shop_in_hall", "the workshop stands or is begun", 14, _shops, when=_some("placed")),
    _e("quick_location", "the place is there", 2, _place),
    _e("location_access", "the doors are open to those asked", 1, _access),
    _e("engrave_project", "the level is done", 3, _finished, when=lambda a, r: r.get("engraved") == 0 and not r.get("left") and not r.get("designated")),
    _e("engrave_project", "somebody smooths", 14, _smoothed, when=_some("designated")),
    _e("built_first", "none of the pieces put first still waits", 28, _built),
    _e("repair_rooms", "fewer gaps in the rooms' walls", 28, _fewer("room_gaps.gaps"), when=_some("walls")),
    _e("food_barrels", "the pile takes so many barrels", 1, _barrels),
    _e("clear_orphan_jobs", "no job without an order is left", 1, _fewer("order_desk.orphan_jobs"), when=_some("removed")),
    # hands
    _e("assign_labor", "the jobs that waited for it are fewer, or more dwarves have it", 3, _shop_hands, "survival", when=_some("assigned")),
    _e("relieve_haulers", "as many are freed of hauling", 2, _relieved, when=lambda a, r: bool(r.get("relieved")) and not a.get("cooks")),
    _e("wood_crew", "so many have the axe", 2, _cutters),
    _e("free_days", "nobody is left on free days", 2, _calm, when=lambda a, r: bool(a.get("release")) and a.get("unit_id") is None),
    _e("mind_quiet", "his lighter days have begun", 1, _lighter, when=lambda a, r: not a.get("release") and a.get("unit_id") is not None),
    _e("wounded_first", "no wounded dwarf waits, or a hospital has taken one in", 2, _tended, "survival", when=lambda a, r: bool(r.get("first") or r.get("already"))),
    # land, herd, water
    _e("farms_brew_now", "no less drink in store", 7, _drink, "survival", when=_some("first")),
    _e("fruit_zone", "one more fruit zone, or paused as asked", 2, _fruit),
    _e("keep_grove", "the grove is kept, no tree of it marked", 2, _grove),
    _e("water_zone", "the water zone is there", 2, _zone, "survival"),
    _e("retire_water_zones", "the zones taken down are gone", 2, _zones_gone, "survival", when=_some("removed")),
    _e("keep_mousers", "so many cats are kept", 2, _kept("needs.vermin_hunters.kept")),
    _e("herd_breeders", "so many breeders are kept", 2, _kept("herd.breeders")),
    _e("train_war", "one more animal is trained or in training", 14, _trained, when=_some("assigned")),
    _e("train_hunt", "one more animal is trained or in training", 14, _trained, when=_some("assigned")),
    _e("scrub_dead_units", "fewer dead on the game's list", 3, _fewer("cleanup.units.dead_active"), when=_some("removed")),
    _e("potash_feed", "one more field is fed", 14, _more("potash_watch.fed")),
]
MEASURES = []
