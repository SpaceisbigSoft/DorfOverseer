"""(0.109.1) A fort's own off switches: config.json `"switches_off": ["wild_fliers_on", ...]`.

Read once, when the overseer starts (a change waits for its next start), and applied last: a name
here is off whatever else says. Only settings that exist, are true or false and end in `_on`: the
planner's, the features' and those of the modules in ELSEWHERE. Any other name is said and passed
over. What the game's side acts on reaches it as ever: the rules compare the bridge's modes with
the settings each cycle, and a feature's `off` runs while its own switch is off.
A name taken out of the list again: on, from the next start."""

from __future__ import annotations

KEY = "switches_off"
# switches read with their module's own default, not in PLANNER_CONFIG (the module is imported late)
ELSEWHERE = {"wild_fliers_on": "planner_fliers", "wild_fliers_gates_on": "planner_fliers", "urgent_pace_on": "urgent_pace",
             "siege_breach_on": "planner_siege_watch", "night_guard_on": "night_guard", "night_queue_on": "night_guard", "crash_drill_on": "night_guard", "effect_ledger_on": "effect_ledger", "effect_holds_on": "effect_ledger",
             "faster_report_on": "report_keep", "faster_turns_on": "report_keep", "gauntlet_on": "scenario_long", "siege_ground_on": "scenario_long"}
OWN_LINE = ("fresh_start_early_on", "restart_backup_on")      # the keeper's, read from config.json by their own names

APPLIED: list[str] = []
_ASKED: list | None = None


def _read(cfg: dict | None = None):
    if cfg is None:
        from dfhack import read_config
        cfg = read_config()
    return cfg.get(KEY) if isinstance(cfg, dict) else None


def asked(name: str) -> bool:
    """For the keeper's own process, which applies nothing (bridge_safety.on): is it in the list?"""
    global _ASKED
    if _ASKED is None:
        try:
            v = _read()
        except Exception:  # noqa: BLE001
            v = None
        _ASKED = v if isinstance(v, list) else []
    return name in _ASKED


def apply(cfg: dict | None = None) -> list[str]:
    """The listed switches off in PLANNER_CONFIG (the one dict every rule reads). The lines to say."""
    import features
    from planner_core import PLANNER_CONFIG
    APPLIED.clear()
    want = _read(cfg)
    if want is None:
        return []
    if not isinstance(want, list):
        return [f"Warning: config.json's {KEY} is no list of names: nothing is switched off by it."]
    features.load()
    unknown = []
    for name in want:
        known = isinstance(name, str) and name.endswith("_on") and (
            isinstance(PLANNER_CONFIG.get(name), bool) or name in ELSEWHERE)
        if not known:
            unknown.append(str(name)[:60] + (" (it has a line of its own in config.json)" if name in OWN_LINE else ""))
        elif name not in APPLIED:
            PLANNER_CONFIG[name] = False
            APPLIED.append(name)
    out = [line()] if APPLIED else []
    if unknown:
        out.append(f"Warning: config.json's {KEY} names no switch the AI has: {', '.join(unknown)}. Passed over.")
    return out


def line() -> str:
    return f"Switched off for this fort (config.json {KEY}): {', '.join(APPLIED)}." if APPLIED else ""
