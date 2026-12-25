"""(0.110) The health package's switches as the base rules read them.

The switches stand in features/f_health.py's CONFIG, which the loader merges into PLANNER_CONFIG. The base rules must
run without any feature file (tests/test_106_safety), so nothing is imported here: a key that isn't there means the
file isn't loaded, and the base does as it did before it."""

from __future__ import annotations


def health_on(cfg, name: str) -> bool:
    return isinstance(cfg, dict) and bool(cfg.get("health_on", False) and cfg.get(name, False))
