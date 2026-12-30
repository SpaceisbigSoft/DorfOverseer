"""(0.120, wave 3) farm_last_on lets a smaller first field go down a hall on ground kept for a second staircase (lua/ai-builder-farmlast.lua).
farm_alarm_on turns on the alarm when the fort has gone too long without a farm."""

FEATURE = {
    "name": "nofarm",
    "config": {
        "farm_last_on": True,
        "farm_alarm_on": True,
        "farm_alarm_days": 40,
        "farm_alarm_retry_days": 7,
    },
}
