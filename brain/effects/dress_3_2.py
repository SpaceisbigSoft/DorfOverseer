"""3.2 A flask made is a flask carried: brain/planner_gear_flasks.py, lua/ai-military-gear-ammo.lua assign_flasks."""
from effects._ways import num, up

PACKAGE = "3.2"
SWITCH = "gear_flasks_on"
TITLE = "Flasks and waterskins on the soldiers"
DONE = "No soldier without a flask or waterskin while a free one lies in his reach for 7 days"
EFFECTS = [{"action": "gear_flasks", "what": "more flasks and waterskins are carried", "within_days": 7,
            "check": up("military.gear.flasks_carried", "military.gear.flask_places")}]
MEASURES = [{"name": "free flasks in reach of soldiers without", "read": lambda r: num(r, "military.gear.flasks_fillable"), "good": "== 0"}]
