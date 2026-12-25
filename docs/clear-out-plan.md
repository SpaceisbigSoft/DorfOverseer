# What can go: the old AI and the rules that never act (plan only, package 10.2)
Written 25 Dec 2026 on branch r2-ruler (0.110). **Nothing has been deleted.** Read from the code's imports and from last night's journals (0.109.0, six years in four forts, all War-hold; 200 days of 0.109.4). Line counts are of today.

## When
Not before both have happened:
1. The live ruler has had its first night (4.6), or he has decided against it. Until then the old strategist is the only other road to a model.
2. A long run of 0.110 has been read: many of the rules below were given what they lacked by its other packages. The list must be made again from that run.

## Part A: the old AI (about 2,400 lines)

| File | Lines | What it is | Who still needs something of it |
|---|---|---|---|
| `strategist.py` | 883 | the reviews' instructions, message and answer check | `check_ai` (`check_answer`), `planner_cycle` (`BUILD_HOLD_MAX_DAYS`, `HOLD_PROTECTED`, `RAISE_FORBIDDEN`), `steer_guard`, `review` |
| `review.py` | 654 | when to ask, the call, what to do with the answer | `overseer_cycle` (`note_events`, `maybe_review`, `hold_review_proposals`, `shadow_on`), `overseer`, `overseer_loop` (`SHADOW_WORDS`, `shadow_on`), `storyteller` (`backoff_active`, `note_failure`, `_scrub`), `ai_window` |
| `ai_window.py` | 534 | the paid window and its spend | `overseer_cycle` (one place), `review` |
| `steer_guard.py` | 356 | which rules a review may hold or raise | `planner_cycle`, `planner_select`, `planner` (import only), `strategist` |

**Stays:** `backends`, `tokens`, `hold_classes`, `season` (used by growth, rooms and season places with no AI at all), and every `ruler_*`.

**Order, each step a commit that can stand alone:**
1. **Take out what others borrow.** `backoff_active`, `note_failure`, `note_success`, `backoff_state` and `_scrub` go to `backends.py`; the storyteller imports them there. `check_ai` gets its own five lines instead of `check_answer`. No behaviour changes.
2. **Ask first who draws landmarks at Architect.** `planner_design` can wait for a drawing by the AI, made in a review (`_apply_design`). With the reviews gone that road never answers, and each drawing falls back to the library after its grace. Cleaner: `ai_draws()` always False, the "drawing" state and `design_brief` removed.
3. **The reviews out of the cycle.** `overseer_cycle`: the `note_events` step, the `maybe_review` block, `hold_review_proposals`, the `ai_window` backend. `overseer_loop`: the shadow's words. Check that `memory.steering` is then never written.
4. **The steering out of the planner.** `planner_cycle` (the filter of old steering) and `planner_select` (two tests). An old save may still hold steering: drop it once at load, or it would hold a rule for ever.
5. **The files, their tests, their settings** (`strategist_shadow`, `strategist_model_top`, `strategist_model_events`, the review clocks). **`strategist_backend` stays: the ruler reads it.** So does `strategist_model` as `ruler_call`'s last resort, or give that a default of its own.
6. The panel's AI tab: its switch and the review counters. The ruler's card takes their place.

**Tests:** 48 test files name `strategist`, some 100 name `review` (most only as a word), 4 `steer_guard`, 2 `ai_window`. Whole files that go: `test_strategist`, `test_strategist_sections`, `test_fix26_strategist`, `test_r4_k1`, most of `test_r4_k5` and `test_r29_w9`. The rest lose single cases.

**Proof:** replay of the 41 saved reports, plans the same byte for byte before and after (the strategist was off in every one of them); then `ruler_scripted` on the bench.

**Parked, not part of this:** `rule_writer.py` (214, never run) and `experiment.py` (782). `experiment` is used by nine others for its time reader and tables, so it stays.

## Part B: rules that never acted (207 of 526)
Never acting is no reason by itself: 63 had no occasion (no siege, no vampire), 35 found all as wanted, 23 belong to another character than War-hold, 16 to another map. **None of these 137 may go.**

**Can go now, once each is looked at again:**

| Rule | Why | Risk |
|---|---|---|
| `smelting` (`planner_industry_stone`) | returns whenever `industry.ore_stock_by` is in the report: this bridge always sends it | none, if no older bridge is meant to work with this brain |
| `webs` (`planner_industry_disposal`) | the same with `census.webs_removable`; `remove_webs` does it | none |
| old `artifact_display` (`planner_artifacts`) | returns while `artifacts_on`; `artifact_show` does it (34 done) | only with `artifacts_on` off: take that switch away with it |
| bridge actions `spare_insane`, `cavern_garden_plan` | nothing in the brain sends them, only the dry-run test | none |

**Not dead after all:** `gate` waits for a lever that the player named "AI gate": a road for a player's fort, so it stays while such forts are played. Of the five bridge actions the audit called unsent, `farms_free_hands`, `drop_disarm` and `reset_cage_traps` are named in the brain's own files today: look again before touching them.

**One of two:**

| Pair | Proposal |
|---|---|
| `ice_traffic`, `water_traffic` (333 of 357 acts changed nothing) | one rule that reads the tiles before it asks |
| `kit` beside `arms`, `arms_kit` | drop `kit` |
| `gems` beside `mood_reserve` (which built the shop in all four forts) | drop `gems`, or let it speak first |
| `disposal_place_dump` beside `miasma_dump` | one rule |

**Wait for the long run of 0.110** (each was given its missing step, or something close, by another package): the cavern way's six rules, `beast_hunt` and the lure's three, the siege engine's four, `disposal_empty` and `disposal_melt_order`, the waterworks' six. **If one has still not acted after that run, it goes together with the thing it serves**, not alone.

**The traps for one beast** (`ambush`, `bait`, `drop`: 9 rules, all switched off): the drop alone is to be finished. The other two are on the ruler's menu as great works. They go only if the drop has caught a beast and his menu has no use for them.

**Done when** the list "waits for" is empty or each on it has a test that makes it act; one road to a model is left in the code; no plan of the 41 reports has changed.
