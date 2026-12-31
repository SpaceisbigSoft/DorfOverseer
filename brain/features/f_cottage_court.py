"""Hermit cottages use the ordinary bedroom project and housing owners."""

import planner_cottage_court as cottage

FEATURE = {
    "name": "cottage_court",
    "config": cottage.CONFIG,
    "rules": [("works", cottage.rule)],
    "sections": {"cottage_court": {}},
    "classes": {"cottage_court": "survival"},
    "themes": {"cottage_court": "a quiet cottage court"},
}
