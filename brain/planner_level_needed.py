"""(0.112) The level the fort needs to live: workshops, storage, a fishery, bedrooms, dining, tombs, a hospital.
Split out of planner_building._project_rules (moved unchanged), which calls it once a cycle when a new
level may begin; the optional levels are weighed there after it."""

from __future__ import annotations

import math

from digest import _d
from planner_building_rooms import room_size, tombs_short
from planner_building_stores import BASIC_STOCKPILES, full_stores
from planner_core import TICKS_PER_DAY, _office_held, abs_tick, care_waiting, factor, growth_target
from planner_growth import BASIC_WORKSHOPS
from quirks import has_rule


def level_needed(s: dict, traits: dict, cfg: dict, memory, proposals: list, allow: dict, kinds_open: set, b: dict,
                 shops: dict, zones: dict, locations: dict, citizens: int, young: bool, beds: int, planned_beds: int,
                 want_beds: int) -> tuple:
    """(the start_project action or None, why)."""
    from planner_stores import storage_gap, storage_piles, storage_rows
    action, reason = None, ""
    fresh_shops = not any(shops.get(w) for w in BASIC_WORKSHOPS) and beds == 0   # (a new fort: nothing built yet)
    if fresh_shops and "workshops" not in kinds_open:
        # a new fort: workshops first (beds, tables and doors all come from them)
        action = {"type": "start_project", "kind": "workshops", "shops": list(BASIC_WORKSHOPS)}
        reason = "a new fort with no workshops: dig the basic ones first (the furniture comes from them)"
    elif fresh_shops and b.get("stockpiles", 0) == 0 and "storage" not in kinds_open:
        small = memory is not None and (has_rule(memory.culture, "small_rooms") or has_rule(memory.culture, "small_storage"))
        action = {"type": "start_project", "kind": "storage", "piles": BASIC_STOCKPILES, "room_size": 5 if small else 7}
        reason = "a new fort with no stockpiles: dig a storage level for the wagon's goods"
    elif (young and _d(s.get("labor")).get("fish_water") and not shops.get("Fishery")
          and "workshops" not in kinds_open):
        # fish are caught raw: a fishery cleans them for the kitchen
        action = {"type": "start_project", "kind": "workshops", "shops": ["Fishery", "Butchers"]}
        reason = "water to fish in and no fishery: dig one (with a butcher's shop) so the catch can be eaten"
    elif beds + planned_beds < want_beds and "bedrooms" not in kinds_open:
        rooms = min(32, want_beds - beds - planned_beds)
        size = room_size(traits)
        if memory is not None and has_rule(memory.culture, "small_rooms"):
            size = max(2, size - 1)                  # Warren: small rooms
        if young:
            size = 2                                 # a young fort: a bed and a door, quick to dig
        action = {"type": "start_project", "kind": "bedrooms", "rooms": rooms, "room_size": size}
        reason = f"{beds} beds for {citizens} dwarves: dig {rooms} bedrooms"
        if memory is not None and has_rule(memory.culture, "dormitories"):
            # (0.103.11) Communal: one hall of beds, a chest by each
            rooms = max(4, min(20, rooms))
            action = {"type": "start_project", "kind": "bedrooms", "rooms": rooms, "room_size": 2,
                      "dormitory": True}
            reason = f"{beds} beds for {citizens} dwarves: dig a dormitory of {rooms} beds (a communal fort)"
    elif (zones.get("DiningHall", 0) == 0 and citizens >= cfg["min_dwarves_for_dining"]
          and "dining" not in kinds_open):
        tables = max(4, min(90, math.ceil(citizens / cfg["dwarves_per_table"])))
        # (0.118y) for the fort it is in a year: four tables were dug for seven dwarves, and the day after that hall stood
        # a second one was asked for, urgent, 110 to 180 tiles more (18 of 20 first years, 26 and 27 Dec)
        ahead = min(growth_target(s, cfg), citizens + cfg["beds_ahead"])
        tables = max(tables, min(cfg["dining_first_tables"], math.ceil(ahead * cfg["dining_seat_share"])))
        action = {"type": "start_project", "kind": "dining", "tables": tables}
        reason = f"no dining hall for {citizens} dwarves: dig one with {tables} tables"
    elif "workshops" not in kinds_open and [w for w in BASIC_WORKSHOPS if not shops.get(w)]:
        missing = [w for w in BASIC_WORKSHOPS if not shops.get(w)]
        action = {"type": "start_project", "kind": "workshops", "shops": missing}
        reason = "missing basic workshops: " + ", ".join(missing)
    elif (allow["tombs"] and tombs_short(s, citizens, cfg, memory) > 0 and "tombs" not in kinds_open
          # (0.104.37) not beside the urgent tomb level of this same cycle
          # (Enxah, 02:13: both went through, two tomb levels at once)
          and not any(x.action.get("kind") == "tombs" and x.action.get("urgent") for x in proposals)):
        short = tombs_short(s, citizens, cfg, memory)
        coffins = max(4, min(30, short * 2))
        action = {"type": "start_project", "kind": "tombs", "coffins": coffins}
        reason = (f"{_d(s.get('dead')).get('free_tombs', 0)} free tombs"
                  + (f" and {_d(s.get('dead')).get('unburied')} bodies to bury" if _d(s.get('dead')).get('unburied') else "")
                  + f": dig a tomb level with {coffins} coffins (unburied dead come back as ghosts)")
    elif b.get("stockpiles", 0) == 0 and "storage" not in kinds_open:
        small = memory is not None and (has_rule(memory.culture, "small_rooms") or has_rule(memory.culture, "small_storage"))
        action = {"type": "start_project", "kind": "storage", "piles": BASIC_STOCKPILES, "room_size": 5 if small else 7}
        reason = "no stockpiles: dig a storage level"
    elif ("storage" not in kinds_open and full_stores(s, cfg)
          # (0.104.38) one storage level for full piles a season and a half
          # at most: Enxah's overnight run dug 35 in six game years, the
          # crafts and quarried stone filling each as it was finished
          and not (memory is not None and isinstance(memory.storage_started, int)
                   and 0 <= abs_tick(s) - memory.storage_started < storage_gap(s, cfg) * TICKS_PER_DAY)):
        kinds = full_stores(s, cfg)
        small = memory is not None and (has_rule(memory.culture, "small_rooms") or has_rule(memory.culture, "small_storage"))
        action = {"type": "start_project", "kind": "storage", "piles": storage_piles(s, cfg, kinds, 5 if small else 7),
                  "room_size": 5 if small else 7}
        st = storage_rows(s, cfg)
        reason = ("stockpiles full, things lying about: " + "; ".join(
            f"{k.replace('_', ' ')} {_d(st.get(k)).get('used')}/{_d(st.get(k)).get('tiles')} tiles used, "
            f"{_d(st.get(k)).get('loose')} loose" for k in kinds[:4]) + ": dig more storage for them")
    elif (allow["hospital"] and "hospital" not in kinds_open
          and (citizens >= cfg["min_dwarves_for_hospital"]
               or (not young and citizens >= cfg["min_dwarves_for_small_hospital"] and _office_held(s, "CHIEF_MEDICAL_DWARF"))
               # (0.102.3) dwarves waiting for care, young fort or not (Enxah:
               # 4 infected wounds, no hospital, the doctor himself a patient)
               or (citizens >= cfg["min_dwarves_for_small_hospital"] and care_waiting(s) >= 2))
          and "locations" not in s["_errors"] and not locations.get("HOSPITAL")):
        beds = max(4, min(20, math.ceil(citizens / 20 * factor(traits, "welfare")) + 2))
        action = {"type": "start_project", "kind": "hospital", "beds": beds}
        reason = f"no hospital for {citizens} dwarves: build one with {beds} beds"
    return action, reason
