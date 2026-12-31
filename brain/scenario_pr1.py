"""P1 service continuity on a fresh B checkpoint for each trial."""

from scenario_probe_services import KINDS, scene


def trial(n, key, about, days, needs, **extra):
    return scene(f"P1.{n}", "p1", key, about, days, needs, **extra)


SCENARIOS = {
    "p1_landing": trial(1, "landing", "a lost bedroom landing route and a witnessed walk to its replacement shrine", 28,
                        {"home_project": 0, "shrine_zone": 0, "walker_id": 0, "walk_ticks": 1}),
    "p1_lockdown": trial(2, "lockdown", "a long active refuge closure with drink, brewing, care, slabs and return", 14,
                        {"bridge_id": 0, "shelter_ticks": 4800, "drink_jobs": 1, "brew_jobs": 1, "care_jobs": 1,
                         "slab_jobs": 1, "returns": 1, "drink_done": 1, "drink_item_id": 0, "slab_item_id": 0, "care_return_ticks": 1},
                        config={"safety_patient_water_on": False}),
    "p1_annex": trial(3, "annex", "an annex built and serving patients alongside the same hospital's original ward", 56,
                      {"project_id": 0, "ward_location": 0, "annex_zone": 0, "joined_zones": 2, "old_trip_ticks": 1, "annex_trip_ticks": 1},
                      config={"safety_patient_water_on": False}),
    "p1_handoff": trial(4, "handoff", "actual care at a separate upper ward before the old ward retires", 28,
                        {"origin_zone": 0, "target_zone": 0, "bed_id": 0, "chest_id": 0, "patient_id": 0,
                         "service_before_close": 1, "returned": 1}, config={"safety_patient_water_on": False}),
    "p1_recovery": trial(5, "recovery", "restart at the checkpoint and compare claims, caps and the order that service returns", 14,
                         {"checkpoint_tick": 0, "new_cycles": 2, "claims_equal": 1, "caps_equal": 1,
                          "service_order": 1, "stale_actions": None}),
    "p1_supplies": trial(6, "supplies", "same-ID partial soap, plaster and thread used by real care jobs", 28,
                         {"soap_id": 0, "soap_used": 1, "plaster_id": 0, "plaster_used": 1, "thread_id": 0, "thread_used": 1}),
    "p1_ruler": trial(7, "ruler", "scripted ruler compared across danger, missing fields and a checkpoint rewind", 14,
                      {"danger_rows": 1, "missing_rows": 1, "rewind_rows": 1, "paired": 1, "stale_actions": None},
                      ruler={"ruler_mode": "scripted", "ruler_on": True, "ruler_charter": "The Maker", "watch": True}),
}
