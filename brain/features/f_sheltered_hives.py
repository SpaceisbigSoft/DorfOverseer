"""Sheltered siting and recall checks for the bee feature."""

from planner_sheltered_hives import CONFIG

FEATURE = {
    "name": "sheltered_hives",
    "config": CONFIG,
    "sections": {"sheltered_hives": {}},
    "classes": {"sheltered_hives_recall": "defence"},
    "emergency": ["sheltered_hives_recall"],
    "no_cooldown": ["sheltered_hives_recall"],
}
