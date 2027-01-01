"""Haunted supply and moon recall trials for the Round 3 bench."""

from scenario_probe import entry

# Observation windows are guesses, with a lunar cycle for the raw-part witness.
SCENARIOS = {
    "p2_haunted_jobs": entry("P2.1", "haunted_jobs", "a native raw part rises and the queued unsafe jobs are cancelled", 28,
                             {"raw_raised": 1, "cancelled": 1, "queue_clear": 1}),
    "p2_plant_supply": entry("P2.2", "plant_supply", "native local production of plant clothing and plant or egg meals on reanimating ground", 28,
                              {"plant_clothes": 1, "safe_food": 1}),
    "p2_moon_recall": entry("P2.3", "moon_recall", "a known exposed hauler leaves remote work and is read in their own vault before sealing", 28,
                             {"native_recall": 1, "early": 1, "inside": 1, "before_seal": 1, "sealed": 1}),
}
SCENARIOS["p2_plant_supply"]["rule"]["void_unless"] = ("garment_witness", "meal_witness")
SCENARIOS["p2_moon_recall"]["when"] = {"phase": (23, 25)}
