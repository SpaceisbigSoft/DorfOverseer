"""Occupied civic circuit on separate copies of the same source save."""

from scenario_probe import entry

# Each observation window is a guess. The long pasture window gives grass time to return.
_TRIALS = (
    ("finish_noise", "finishing near an occupied bed and a quiet comparison bed", 2,
     {"finish_samples": 1, "near_bed_samples": 1, "far_bed_samples": 1, "noise_thoughts": 1, "near_wakes": 1}),
    ("palette", "two installed local colors on a fixed native room mask", 1,
     {"local_colors": 2, "same_ground": 1, "plans": 2}),
    ("map_markers", "a probe marker read from the native map buffer at two zooms and withheld on the wrong level", 1,
     {"aligned_zooms": 2, "hidden_wrong_z": 1, "normal_zoom": 1}),
    ("meals", "a citizen eats a real meal in a fitted dining hall", 7,
     {"built_pairs": 1, "eat_jobs": 1, "meals": 1}),
    ("dance", "a live dance on a clear five-by-five tavern floor", 14,
     {"dance_floor": 25, "dances": 1, "dancers": 1}),
    ("guild", "a live guild demonstration with a teacher or student present", 14,
     {"guild_value": 1, "demonstrations": 1, "participants": 1}),
    ("rooms", "an assigned room stays fitted and is visited by its occupant", 7,
     {"room_value": 1, "fittings": 2, "visits": 1}),
    ("cells", "the assigned prisoner occupies a fitted three-by-three cell with a clear care approach", 7,
     {"cell_tiles": 9, "occupied": 1, "fittings": 1, "care_approach": 1}),
    ("deliveries", "a shop and a yard receive real loads with empty and loaded steps sampled", 7,
     {"shop_deliveries": 1, "yard_deliveries": 1, "empty_steps": 1, "loaded_steps": 1}),
    ("grove", "same native fungus grows in an enclosed reachable cavern patch", 28,
     {"protected_tiles": 1, "grew": 1, "visits": 1}),
    ("pasture", "assigned grazers move to rested grass, then grass returns to the vacant source pen", 56,
     {"moved_all": 1, "vacant": 1, "grass_returned": 1, "hunger_reads": 1}),
    ("roof_crops", "a live surface crop is harvested under a completed roof with daylight flags", 28,
     {"roofed_tiles": 1, "daylight_tiles": 1, "harvests": 1}),
)

SCENARIOS = {
    f"p7_{name}": entry(f"P7.{i}", name, about, days, needs)
    for i, (name, about, days, needs) in enumerate(_TRIALS, 1)
}
