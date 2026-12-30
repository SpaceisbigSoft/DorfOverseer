"""(0.120, wave 3) nofarm_last_on lets a smaller first field go down a hall on ground kept for a second staircase (lua/ai-builder-farmlast.lua).
nofarm_alarm_on turns on the alarm when the fort has gone too long without a farm."""

FEATURE = {
    "name": "nofarm",
    "config": {
        "nofarm_last_on": True,
        "nofarm_alarm_on": True,
        "nofarm_alarm_days": 40,
        "nofarm_retry_days": 7,
    },
}
