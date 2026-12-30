"""(r7 d6) brain/planner_config.py split into themed parts (planner_config_base,
_society, _works, _features, _rounds), applied in their old order. This proves:

- PLANNER_CONFIG is the dict it was at 6298b4a: the same keys, values (and
  their types) and key order (a digest of the dump taken there);
- planner_config's names (dir()) are the same as at 6298b4a;
- each part's keys come in PLANNER_CONFIG in the part's order, the parts in
  the order planner_config applies them, and each final value is the last
  part's that sets it (or the layout B block's);
- the (layout B) block is still the last thing in planner_config.py, the
  applying lines just above it (where a new block goes);
- every file is under the size limit, and the modules import cleanly in a
  fresh interpreter in any order.

The feature files' keys (brain/features) are no part of the pin: only importing
planner merges them, and tests/test_features.py checks them (each new, none over a
base key).

    python tests/test_r7_d6.py
"""

from __future__ import annotations

import ast
import hashlib
import importlib
import itertools
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish  # noqa: E402
from py_parts import py_parts  # noqa: E402
sys.path.insert(0, str(ROOT / "brain"))

import planner_config  # noqa: E402
from planner_config import PLANNER_CONFIG  # noqa: E402

BRAIN = ROOT / "brain"
PARTS = ["planner_config_base", "planner_config_society", "planner_config_works",
         "planner_config_features", "planner_config_rounds"]
LIMIT = 60 * 1024

# dir(planner_config) at 6298b4a
NAMES_6298B4A = ['DISPOSAL_ACTION_MAX', 'PLANNER_CONFIG', '__all__', '__builtins__', '__cached__', '__doc__',
                 '__file__', '__loader__', '__name__', '__package__', '__spec__']
# sha256 of repr(list(PLANNER_CONFIG.items())) and of repr(list(PLANNER_CONFIG)) at 6298b4a
# (r9 c1) re-pinned after the garden court's two keys (garden_court_lift_ticks,
# court_meeting_cooldown_ticks); (r10) re-pinned after r10 p1's three petition keys and p3's
# eleven contact_* keys, (r10 p3 fixes) and three more contact_* keys, (r11 n1) and the six interim
# messenger / office swap keys (n1_*, office_swap_cooldown_ticks), (r14 m1) and the two stale-holder
# keys (m1_free_stale, m1_messenger_reappoint_days), (r14 m1 fixes) and m1_stale_confirm_days, no existing key changed or moved; the split itself was proven against 6298b4a in 0.105.63
# (0.105.93) re-pinned after one deliberate value change: hospital_guard_hold_ticks 1200 -> 3600
# (B: a one-day hold ran out every cycle); keys and order unchanged
# (0.105.97) re-pinned after eight deliberate keys (h9_caravan_edge_max, h9_caravan_dismiss_max,
# h9_caravan_step_days; floor_max_share_peaceful, floor_keep_days, floor_fade_half_life_days,
# floor_forget_share, floor_days_per_year) and two values (h9_caravan_cooldown_ticks 28 -> 14 days,
# squad_trim_cooldown_ticks 3 -> 1 day): B, 23 Nov
# (0.105.99) re-pinned after five deliberate keys: tantrum_soldier_release, tantrum_soldier_cooldown_ticks
# (E's soldier in a tantrum), law_killer_kills, law_swap_cooldown_ticks (B's officers),
# disposal_outside_cooldown_ticks (B's dump): 24 Nov
# (0.105.101) re-pinned after two deliberate keys: disposal_outside_danger_tiles,
# disposal_outside_rearm_ticks (B's dump order kept off by far dangers): 24 Nov
# (0.105.109) re-pinned after two deliberate keys: g2_thirst_patient_step, g2_thirst_getup_tries
# (B's patients dying of thirst after three tries in two days): 24 Nov
# (0.105.110) re-pinned after deliberate keys: bed_rest_* (6, B's untreated wounded), fruit_pause_*/fruit_resume_* (4,
# B's gatherers), insane_kin_care, insane_kin_longterm, disposal_near_*, disposal_dump_near_cooldown_ticks,
# dump_move_ramp_edge, disposal_move_dump_cooldown_ticks (B's dump by the ramps): 24 Nov
# (0.105.111) re-pinned after three deliberate keys: caravan_goods_days, caravan_goods_max,
# caravan_goods_cooldown_ticks (B's and C's long-gone caravans' goods): 24 Nov
# (0.105.112 item4) re-pinned after four deliberate keys: hospital_stock_base, hospital_stock_per_patient,
# hospital_stock_max, hospital_stock_cooldown_ticks (B's hospitals holding the fort's thread): 25 Nov
# (0.105.112 item2) re-pinned after three deliberate keys: killer_hold_days, chronic_hold_attack_days,
# chronic_convict_refused_days (E's killers let out, its chronic attackers free): 24 Nov
# (0.105.112 item8) re-pinned after three deliberate keys: burial_assign_days, burial_assign_cooldown_ticks,
# order_remake_days (B's coffin order in unreachable bauxite, Dodok unburied): 25 Nov
# (0.105.122 W5) re-pinned after three deliberate keys: library_scholar_min_citizens, library_scholar_per,
# library_scholars_max (a library's scholars writing the fort's own books): 25 Nov
# (item2 war bolts) re-pinned after three deliberate keys: bolts_order_max, bolts_stall_days,
# bolts_reserve_per_soldier (A's bolts orders piled up and stalled, the range shot the war stock away): 25 Nov
# (item4 idle miners) re-pinned after ten deliberate keys (ore_days, vein_when_dig_below, vein_dig_per_miner,
# prospect_cooldown_ticks, prospect_days, prospect_dig_per_miner, prospect_gems_below, prospect_tiles,
# deep_descent_by_character, deep_descent_character_mining) and one value (ore_cooldown_ticks 7 -> 2 days,
# the floor under ore_days / factor(Mining)): D's idle miners, E's ore and depth, 26 Nov
# (item7 insane water) re-pinned after four deliberate keys: insane_water, insane_water_thirst,
# insane_water_hunger, insane_water_retry_ticks (D's 12 insane dead of thirst overnight): 26 Nov
# (item8 trim to the slider) re-pinned after five deliberate keys: floor_quiet_half_life_days,
# trim_week_max, trim_season_max, trim_season_days, trim_continue_days (E's 39 soldiers at Militarism 0): 26 Nov
# (0.105.129) re-pinned after one value: trim_season_max 10 -> 4 (the player: trims slower in every fort): 26 Nov
# (r33c idle hands) re-pinned after two deliberate keys: free_time_widen_idle, free_time_wait_per_holder
# (A's narrowed gatherers with 16 jobs waiting; farming and gathering narrowed at 25-48% idle): 26 Nov
# (r34a idle miners) re-pinned after six deliberate keys: quarry_tiles_per_boulder, quarry_max_tiles
# (E's quarries of 1-5 tiles, a boulder for ~1 tile in 4), explore_cooldown_ticks, explore_days,
# explore_tiles, explore_per_tunnel_miners (E's 27 miners with nothing to dig): 26 Nov
# (r36c explore wait) re-pinned after one deliberate key: explore_pending_wait_days (B, D, E: a 0-tile
# "done" each day while every tunnel was still being dug): 26 Nov
# (F2c actuator claims) re-pinned after three deliberate keys: claim_expiry_cycles,
# claim_expiry_seconds, claim_persist_kinds (planner_config_rounds): 27 Nov
# (0.107.2 y2) re-pinned after eleven deliberate keys: water_early_on ... water_no_shore_well (9), first_hospital_on,
# first_hospital_pop (the small winter cistern of the first spring, the first hospital): 23 Dec
# (0.109) re-pinned after two deliberate keys: hospital_whole_on (s2), feeder_links_on (s3); without
# them the dump, the keys and the count are the ones pinned before (checked): 23 Dec
# (0.109 x3) and one more: dig_keep_miners; without it all three pins are the ones before (checked): 23 Dec
# (0.109.2 water) re-pinned after 17 deliberate keys: cistern_relink_done_on (planner_config_works) and sixteen that
# were merged in by their modules or read past the config (the end of planner_config_rounds), no value changed: 24 Dec
# (0.111, merge_up) added: disposal_again_on, disposal_again_days, carry_shops_on; changed:
# disposal_outside_cooldown_ticks
# (0.111, merge_up) added: disposal_again_on, disposal_again_days, gate_plain_dogs_on, gate_plain_dogs,
# works_watch_on, works_trial_on, works_step_on, moat_banks_on, irrigation_short_only_on, carry_shops_on; changed:
# disposal_outside_cooldown_ticks
# (0.112, merge_up) added: free_time_again_on, free_time_again_days; removed: webs_clear_min, way_in_max_refusals,
# r2h7_residency_neutral_days
# (0.112, merge_up) added: free_time_again_on, free_time_again_days, pump_stack_on; removed: webs_clear_min,
# way_in_max_refusals, r2h7_residency_neutral_days
# (0.112, merge_up) added: free_time_again_on, free_time_again_days, pump_stack_on, post_off_breath_on; removed:
# webs_clear_min, way_in_max_refusals, r2h7_residency_neutral_days
# (0.113, merge_up) added: beast_short_shelter_on, beast_waves_on, contact_from_dwarves
# (0.114, merge_up) added: upgrade_ease_on, upgrade_ease_copies_on
# (0.115, merge_up) added: memory_close_on, trim_stood_on, trim_stood_days, trim_stood_invaders
# (0.116, merge_up) added: food_store_shop_meals
# (0.116, merge_up) added: food_store_shop_meals, type_first_on, type_first_slider, type_first_tombs_days
# (0.116, merge_up) added: food_store_shop_meals, type_first_on, type_first_slider, type_first_tombs_days,
# war_drill_on, war_drill_workers, war_drill_workers_keep
# (0.110.0, merge_up) added: picks_by_hands_on, paper_plants_plenty, upgrade_ask_again_on, type_work_on,
# type_beds_spare, type_fuel_on, type_metal_fuel_keep, type_charcoal_logs, type_charcoal_keep
# (0.110.0, merge_up) added: farm_first_on; changed: g9_all_closed_hold_s
# (0.110.0, merge_up) added: farm_sky_last_on, farm_first_on, gather_wild_brew_on; changed: g9_all_closed_hold_s
# (0.110.0, merge_up) added: magma_orders_on, farm_sky_last_on, farm_first_on, gather_wild_brew_on; changed:
# g9_all_closed_hold_s
# (0.110.0, merge_up) added: meal_orders_open, idle_blocks_once, magma_orders_on, farm_sky_last_on, farm_first_on,
# gather_wild_brew_on; changed: g9_all_closed_hold_s
# (0.110.0, merge_up) added: meal_orders_open, idle_blocks_once, magma_orders_on, burial_lying_slab_on,
# farm_sky_last_on, farm_first_on, gather_wild_brew_on; changed: g9_all_closed_hold_s
# (0.110.0, merge_up) added: meal_orders_open, idle_blocks_once, disposal_field_on, disposal_field_min,
# disposal_field_max, disposal_field_cooldown_ticks, industry_farmless_on, shops_early_on, magma_orders_on,
# burial_lying_slab_on, farm_sky_last_on, farm_first_on, gather_wild_brew_on; changed: g9_all_closed_hold_s
# (0.118y) re-pinned, new: dining_short_min, dining_first_tables
# (0.120 B3) floor_gaps_on is stored with the round switches, before the floor grammar.
# B6 and B7 added the default-on drain and second gate switches.
DUMP_6298B4A = "96ff2dfcb382bfdc6e99d381dbda846a998be92294cd13a2fe9acdb926455c59"
KEYS_6298B4A = "37e48187375446bea3bf6673de54c5db5a2a137efe0f1f371d56083c49cf20fd"
# (0.105.151) re-pinned: gate_stuck_rescue_gate_tiles and the round's other new keys
# (0.119) one deliberate key: all_out_any_odds_on (the owner, 28 Dec 19:33); (n4) cell_sure_on, caravan_shut_in_on, caravan_lift_days, caravan_lift_max
COUNT_6298B4A = 1504
LAYOUT_B = ("# (layout B) hallway-first floors (brain/floor_grammar.py, brain/masterplan_floors.py, "
            "brain/planner_floor_notes.py; lua/ai-floorplan.lua)\nPLANNER_CONFIG.update({\n")


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


@test("PLANNER_CONFIG is the 6298b4a dict: the same keys, values, types and key order")
def _():
    assert len(PLANNER_CONFIG) == COUNT_6298B4A, len(PLANNER_CONFIG)
    assert _sha(repr(list(PLANNER_CONFIG))) == KEYS_6298B4A, "key order changed"
    assert _sha(repr(list(PLANNER_CONFIG.items()))) == DUMP_6298B4A, "a value changed"
    assert list(PLANNER_CONFIG)[0] == "drink_per_dwarf" and list(PLANNER_CONFIG)[-1] == "floor_note_days"


@test("planner_config's names are the same as at 6298b4a")
def _():
    assert sorted(dir(planner_config)) == NAMES_6298B4A, sorted(dir(planner_config))
    assert planner_config.__all__ == ["PLANNER_CONFIG", "DISPOSAL_ACTION_MAX"]
    assert planner_config.DISPOSAL_ACTION_MAX == 500
    import planner_core
    assert planner_core.PLANNER_CONFIG is PLANNER_CONFIG
    assert planner_core.DISPOSAL_ACTION_MAX is planner_config.DISPOSAL_ACTION_MAX


@test("the parts apply in order: each part's keys in its order, the last setter's value wins")
def _():
    assert py_parts("planner_config") == PARTS
    mods = [importlib.import_module(p) for p in PARTS]
    for m in mods:
        assert m.__all__ == ["PART"] and isinstance(m.PART, dict) and m.PART, m.__name__
    order = list(PLANNER_CONFIG)
    rebuilt = {}
    for m in mods:
        rebuilt.update(m.PART)
    # the parts' keys are PLANNER_CONFIG's, in its order, before the blocks in planner_config.py itself
    assert order[:len(rebuilt)] == list(rebuilt)
    tail = ast.literal_eval("{" + (BRAIN / "planner_config.py").read_text(encoding="utf-8")
                            .split(LAYOUT_B)[1].rstrip().removesuffix("})") + "}")
    rebuilt.update(tail)
    assert list(rebuilt) == order and rebuilt == PLANNER_CONFIG
    for k in PLANNER_CONFIG:
        last = [m.PART[k] for m in mods if k in m.PART] + ([tail[k]] if k in tail else [])
        assert last[-1] is PLANNER_CONFIG[k] or last[-1] == PLANNER_CONFIG[k], k


@test("planner_config.py keeps the parts' applying lines and the (layout B) block last")
def _():
    src = (BRAIN / "planner_config.py").read_text(encoding="utf-8")
    assert src.count(LAYOUT_B) == 1
    above, block = src.split(LAYOUT_B)
    assert block.rstrip().endswith("})") and "PLANNER_CONFIG" not in block
    lines = [ln for ln in above.splitlines() if ln.startswith("PLANNER_CONFIG")]
    assert lines == ([f'PLANNER_CONFIG = dict(__import__("{PARTS[0]}").PART)']
                     + [f'PLANNER_CONFIG.update(__import__("{p}").PART)' for p in PARTS[1:]]), lines
    assert above.endswith(lines[-1] + "\n\n\n")
    for p in PARTS:
        psrc = (BRAIN / f"{p}.py").read_text(encoding="utf-8")
        assert "PLANNER_CONFIG" not in psrc.split('"""', 2)[2], p
        assert not any(isinstance(n, (ast.Import, ast.ImportFrom)) for n in ast.walk(ast.parse(psrc))), p


@test("every file under the size limit")
def _():
    for p in ["planner_config"] + PARTS:
        n = (BRAIN / f"{p}.py").stat().st_size
        assert n < LIMIT, (p, n)


@test("the modules import cleanly in a fresh interpreter in any order")
def _():
    mods = ["planner_config"] + PARTS
    orders = [mods, mods[::-1]] + [list(o) for o in itertools.islice(itertools.permutations(mods), 1, 720, 97)]
    code = ("import sys, hashlib; sys.path.insert(0, sys.argv[1])\n"
            "for m in sys.argv[2:]: __import__(m)\n"
            "import planner_config as p\n"
            "print(hashlib.sha256(repr(list(p.PLANNER_CONFIG.items())).encode()).hexdigest())\n")
    for o in orders:
        r = subprocess.run([sys.executable, "-c", code, str(BRAIN)] + o, capture_output=True, text=True, timeout=60)
        assert r.returncode == 0, (o, r.stderr[-400:])
        assert r.stdout.strip() == DUMP_6298B4A, o


if __name__ == "__main__":
    finish()
