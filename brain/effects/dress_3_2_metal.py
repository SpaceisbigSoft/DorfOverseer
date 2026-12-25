"""3.2 The metal a new soldier waits for: brain/planner_dress.py, counted by brain/dress_book.py."""
from effects._ways import num

PACKAGE = "3.2"
SWITCH = "gear_metal_on"
TITLE = "Ore, bars and orders for bare soldiers"
DONE = "Half of the soldiers have all seven pieces on within 56 days of joining (0.109: 285 to 570 days, 2 to 5% in time)"
EFFECTS = []             # (a vein mined and an order made have their checks elsewhere)
MEASURES = [{"name": "days until a new soldier wears all of it (middle one)", "read": lambda r: num(r, "arms_ledger.dress.days"), "good": "<= 56"},
            {"name": "soldiers waiting over 56 days for a piece", "read": lambda r: num(r, "arms_ledger.dress.over"), "good": "<= 3"}]
