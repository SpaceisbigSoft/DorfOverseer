"""(0.109.1) A fort's own off switches: config.json `"switches_off": ["wild_fliers_on", ...]`.

Read once, when the overseer starts (a change waits for its next start), and applied last: a name
here is off whatever else says. Only settings that exist, are true or false and end in `_on`: the
planner's, the features' and those of the modules in ELSEWHERE. Any other name is said and passed
over. What the game's side acts on reaches it as ever: the rules compare the bridge's modes with
the settings each cycle, and a feature's `off` runs while its own switch is off.
A name taken out of the list again: on, from the next start.

(0.110) `"switches_on": [...]` for a test fort: a package that is off as shipped till a game has shown it, on in this
fort alone. Only the names in TRIAL; a name in both lists is off."""

from __future__ import annotations

import json
import time

KEY = "switches_off"
# switches read with their module's own default, not in PLANNER_CONFIG (the module is imported late)
ELSEWHERE = {"stair_wall_on": "planner_stair_wall", "army_round_on": "planner_army_round", "shut_in_on": "planner_shut_in", "jail_small_on": "planner_jail_small", "wild_fliers_on": "planner_fliers", "wild_fliers_gates_on": "planner_fliers", "wild_fliers_watch_on": "planner_fliers", "wild_fliers_in_on": "planner_fliers", "wild_fliers_mounts_on": "planner_fliers", "urgent_pace_on": "urgent_pace",
             "siege_breach_on": "planner_siege_watch", "night_guard_on": "night_guard", "night_queue_on": "night_guard", "crash_drill_on": "night_guard", "long_awake_on": "night_guard", "long_restart_on": "night_guard", "long_still_on": "night_guard", "long_one_game_on": "night_guard", "effect_ledger_on": "effect_ledger", "effect_holds_on": "effect_ledger",
             "loops_rest_on": "effect_ledger", "gate_reinforcement_on": "planner_gates", "ready_bolts_on": "planner_ready_bolts",
             "trade_siege_lane_on": "planner_trade_siege_lane",
             "faster_report_on": "report_keep", "faster_turns_on": "report_keep", "gauntlet_on": "scenario_long", "siege_ground_on": "scenario_long",
             "glass_uses_on": "planner_glass", "obsidian_on": "planner_glass", "bush_thresh_on": "planner_bushes", "urgent_vital_on": "urgent_pace",
             "call_batch_on": "cycle_calls", "early_report_on": "report_keep", "keeper_quick_on": "keeper", "memory_check_on": "fort_memory", "direct_line_on": "direct_line", "save_wait_on": "save_wait"}
ELSEWHERE["winter_wells_roads_on"] = "planner_receiving"
ELSEWHERE["deep_depot_bays_on"] = "planner_receiving"
OWN_LINE = ("fresh_start_early_on", "restart_backup_on")      # the keeper's, read from config.json by their own names

KEY_ON = "switches_on"
# built and tested, shut off as shipped until a game has shown them (the owner's word is asked elsewhere: not here)
# gates_call_soldier_on (0.118): seen are a soldier's own move order before his squad's move order (bench own_order, 24 Dec) and soldiers
# with their squad's kill order coming in on one (muster_call came_in, 26-27 Dec). To be seen: journal (gates) call_soldier "to the gate at", he
# stands there also under his squad's shelter or gate order; the gate's pulse line names him; call_soldier "in through the open
# gate" and he is in before it shuts ("1 came in"), given before DF's walk map joins the two sides; his order gone after, his mates' as they were.
TRIAL = ("seal_round_on", "gates_call_back_on", "gates_call_soldier_on", "lurkers_no_civ_on", "water_shaft_spell_on", "water_brook_on", "water_pool_cistern_on", "water_swim_hold_on", "defence_refuge_on", "defence_line_on", "caverns_choke_on", "drop_on",
         "caverns_apart_on", "caverns_plug_wells_on", "caverns_cut_on", "caverns_lost_on", "caverns_far_rescue_on", "caverns_cut_lids_on", "caverns_lids_stair_on", "beast_waves_on", "magma_pit_on", "magma_forge_on", "mist_on", "grandplan_on", "grandplan_spec_on", "orders_turns_work_on", "dryland_small_on", "pump_stack_on", "lone_builder_on", "gates_tree_stair_on", "defence_siegeway_on", "upgrade_ease_copies_on", "memory_close_on",
         "water_layers_alone_on", "cartline_on", "bees_on", "gear_life_share_on", "gear_bolts_stock_on", "tradefeel_home_envoy_on",
         "beastgate_lure_on", "trade_mixed_bin_on", "counter_kit_fit_on")      # (0.111: docs/unseen.md says what shows each)

APPLIED: list[str] = []
TRIED: list[str] = []
_ASKED: list | None = None


def config(tries: int = 5, sleep=None) -> dict | None:
    """(0.118) config.json, asked a few times: caught while a program replaces it, it read as {} and every switch the
    player had set off was on until the next start. None: it is there and can't be read."""
    import dfhack
    for i in range(tries):
        cfg = dfhack.read_config()
        if cfg:
            return cfg
        try:
            cfg = json.loads(dfhack.CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(cfg, dict):
                return cfg                    # (0.118p: it was read whole here and an empty one given back)
        except FileNotFoundError:
            return {}
        except (OSError, ValueError):
            pass
        if i + 1 < tries:
            (sleep or time.sleep)(0.2)
    return None


def _read(cfg: dict | None = None, key: str = KEY):
    if cfg is None:
        cfg = config()
    return cfg.get(key) if isinstance(cfg, dict) else None


def asked(name: str) -> bool:
    """For the keeper's own process, which applies nothing (bridge_safety.on): is it in the list?"""
    global _ASKED
    if _ASKED is None:
        try:
            cfg = config(tries=2)
        except Exception:  # noqa: BLE001
            cfg = None
        if cfg is None:
            return False                  # (0.118) not known: asked again the next time, never kept as "none"
        v = cfg.get(KEY)
        _ASKED = v if isinstance(v, list) else []
    return name in _ASKED


def apply(cfg: dict | None = None) -> list[str]:
    """The listed switches off in PLANNER_CONFIG (the one dict every rule reads). The lines to say."""
    import features
    from planner_core import PLANNER_CONFIG
    APPLIED.clear()
    TRIED.clear()
    if cfg is None:
        cfg = config()
        if cfg is None:
            return [f"Warning: config.json can't be read: which switches the player set off ({KEY}) is not known, and all stand as shipped. "
                    "Mend the file, then start again."]
    want, trial = _read(cfg), _read(cfg, KEY_ON)
    if want is None and trial is None:
        return []
    features.load()
    said = []
    if trial is not None and not isinstance(trial, list):
        said.append(f"Warning: config.json's {KEY_ON} is no list of names: nothing is switched on by it.")
        trial = None
    for name in trial or []:
        if name in TRIAL and isinstance(PLANNER_CONFIG.get(name), bool):
            if name not in TRIED and name not in (want if isinstance(want, list) else []):
                PLANNER_CONFIG[name] = True
                TRIED.append(name)
        else:
            said.append(f"Warning: config.json's {KEY_ON} names {str(name)[:60]}, which is no package on trial. Passed over.")
    if TRIED:
        said.append(f"On trial in this fort (config.json {KEY_ON}): {', '.join(TRIED)}.")
    if want is None:
        return said
    if not isinstance(want, list):
        return said + [f"Warning: config.json's {KEY} is no list of names: nothing is switched off by it."]
    unknown = []
    for name in want:
        known = isinstance(name, str) and name.endswith("_on") and (
            isinstance(PLANNER_CONFIG.get(name), bool) or name in ELSEWHERE)
        if not known:
            unknown.append(str(name)[:60] + (" (it has a line of its own in config.json)" if name in OWN_LINE else ""))
        elif name not in APPLIED:
            PLANNER_CONFIG[name] = False
            APPLIED.append(name)
    out = said + ([line()] if APPLIED else [])
    if unknown:
        out.append(f"Warning: config.json's {KEY} names no switch the AI has: {', '.join(unknown)}. Passed over.")
    return out


def line() -> str:
    return f"Switched off for this fort (config.json {KEY}): {', '.join(APPLIED)}." if APPLIED else ""
