# What can go: the old AI and the rules that never act (plan only, package 10.2)
Written 25 Dec 2026 on branch r2-ruler (0.110). Read from the code's imports and from last night's journals (0.109.0, six years in four forts, all War-hold; 200 days of 0.109.4). Line counts are of today.

## When
Not before both have happened:
1. The live ruler has had its first night (4.6), or he has decided against it. Until then the old strategist is the only other road to a model.
2. A long run of 0.110 has been read: many of the rules below were given what they lacked by its other packages. The list must be made again from that run.

**On 25 Dec, for 0.112, condition 1 is not met** (no live ruler has played yet), so of part A only step 1 is done: it changes nothing. Steps 2 to 6 take away the only other road to a model and wait for that night, or for his word.

## Part A: the old AI (about 2,400 lines)

| File | Lines | What it is | Who still needs something of it |
|---|---|---|---|
| `strategist.py` | 883 | the reviews' instructions, message and answer check | `check_ai` (`check_answer`), `planner_cycle` (`BUILD_HOLD_MAX_DAYS`, `HOLD_PROTECTED`, `RAISE_FORBIDDEN`), `steer_guard`, `review` |
| `review.py` | 654 | when to ask, the call, what to do with the answer | `overseer_cycle` (`note_events`, `maybe_review`, `hold_review_proposals`, `shadow_on`), `overseer`, `overseer_loop` (`SHADOW_WORDS`, `shadow_on`), `storyteller` (`backoff_active`, `note_failure`, `_scrub`), `ai_window` |
| `ai_window.py` | 534 | the paid window and its spend | `overseer_cycle` (one place), `review` |
| `steer_guard.py` | 356 | which rules a review may hold or raise | `planner_cycle`, `planner_select`, `planner` (import only), `strategist` |

**Stays:** `backends`, `tokens`, `hold_classes`, `season` (used by growth, rooms and season places with no AI at all), and every `ruler_*`.

**Order, each step a commit that can stand alone:**
1. **Done in 0.112.** (`safe_error` is the old `_scrub`; `check_ai.answered` reads its own answer.) **Take out what others borrow.** `backoff_active`, `note_failure`, `note_success`, `backoff_state` and `_scrub` go to `backends.py`; the storyteller imports them there. `check_ai` gets its own five lines instead of `check_answer`. No behaviour changes.
2. **Ask first who draws landmarks at Architect.** `planner_design` can wait for a drawing by the AI, made in a review (`_apply_design`). With the reviews gone that road never answers, and each drawing falls back to the library after its grace. Cleaner: `ai_draws()` always False, the "drawing" state and `design_brief` removed.
3. **The reviews out of the cycle.** `overseer_cycle`: the `note_events` step, the `maybe_review` block, `hold_review_proposals`, the `ai_window` backend. `overseer_loop`: the shadow's words. Check that `memory.steering` is then never written.
4. **The steering out of the planner.** `planner_cycle` (the filter of old steering) and `planner_select` (two tests). An old save may still hold steering: drop it once at load, or it would hold a rule for ever.
5. **The files, their tests, their settings** (`strategist_shadow`, `strategist_model_top`, `strategist_model_events`, the review clocks). **`strategist_backend` stays: the ruler reads it.** So does `strategist_model` as `ruler_call`'s last resort, or give that a default of its own.
6. The panel's AI tab: its switch and the review counters. The ruler's card takes their place.

**Tests:** some 50 test files name `strategist`, some 100 name `review` (most only as a word), 4 `steer_guard`, 2 `ai_window`. Whole files that go: `test_strategist`, `test_strategist_sections`, `test_fix26_strategist`, `test_r4_k1`, most of `test_r4_k5` and `test_r29_w9`. The rest lose single cases.

**Proof:** replay of the 41 saved reports, plans the same byte for byte before and after (the strategist is off as shipped); then `ruler_scripted` on the bench.

**Parked, not part of this:** `rule_writer.py` (214, never run) and `experiment.py` (782). `experiment` is used by nine others for its time reader and tables, so it stays.

## Part B: rules that never acted (207 of 526)
Never acting is no reason by itself: 63 had no occasion (no siege, no vampire), 35 found all as wanted, 23 belong to another character than War-hold, 16 to another map. **None of these 137 may go.**

**Gone in 0.111** (branch t11-rules; plans of saved reports the same):

| Rule | What came in its place |
|---|---|
| `smelting` | the AI's own smelting orders |
| `webs` | `remove_webs` |
| old `artifact_display` and its holds, some 260 lines | `artifact_show`. With `artifacts_on` off nothing is put on display any more; the old way had shown none of 27 |
| `kit` | `arms`, `arms_kit` |
| bridge action `spare_insane` | the sweep runs by itself |

**Gone in 0.112** (branch t12-clearout, a commit for each; found by a search of brain, lua, tools, tests and docs for a caller):

| What | Why |
|---|---|
| bridge actions `clear_webs`, `reset_cage_traps`, `display_artifact` | nothing sent them. The second only counted: DF empties its cage traps itself |
| 12 brain helpers, 7 Lua ones, 22 constants, an unused error class | no caller, or none but their own test |
| settings `webs_clear_min`, `way_in_max_refusals`, `r2h7_residency_neutral_days` | no code read them |

`tests/test_112_clearout_unsent.py` fails when the bridge offers an action that nothing sends, or the waiting table names a rule no planner asks.

**The waiting list** is `brain/planner_waits.py`: `WAITS` 193 rules (what each waits for, and the test that makes it act), `ACTED` ten that acted in the games of 0.110 and 0.111 (`arms_near`, `cave_in_dig_out`, `envoy`, `farms_field`, `fire_guard`, `mission_opts`, `near_gates_refresh`, `patient_water`, `petition_build`, `redig`), `GONE` four.

**Kept though nothing calls them:** `planner_cavern_ways.bridge_can_move` (a drawbridge under a huge beast: a safety rule nobody asks yet), `ruler_catalog.decree_seen` (the ruler's), `ai-health.rediagnose` (a design with its probe), the looks by hand `wagon_fits_at` and `wagon_lookup`.

**One of two, made one:** `ice_traffic` and `water_traffic` share one rest of 28 days, which no longer ends when the fort's middle drifts by a tile. `gems` digs a level only where `mood_reserve` places no jeweller's (moods' workshops off, or under 20 dwarves). One garbage dump a cycle, whoever asks.

**Stays:** `cavern_garden_plan` is a dry look used by hand (docs/study-site.md). `gate` waits for a lever that the player named "AI gate". 

**Wait for the long run of 0.110** (each was given its missing step, or something close, by another package): the cavern way's six rules, `beast_hunt` and the lure's three, the siege engine's four, `disposal_empty` and `disposal_melt_order`, the waterworks' six. **If one has still not acted after that run, it goes together with the thing it serves**, not alone.

**The traps for one beast** (`ambush`, `bait`, `drop`: 9 rules, all switched off): the drop alone is to be finished. The other two are on the ruler's menu as great works. They go only if the drop has caught a beast and his menu has no use for them.

**Made anew in 0.118** (`tools/idle_rules.py`, table: `docs/idle-rules-0118.md`): 649 rules, 245 never acted in a game up to 26 Dec, each with its reason, all but the 12 only ever refused with a test; 23 of the old list woke in the seventh and eighth game. One slept by a fault: `wells_two_layers` waited for the word of the water reserve, which is switched off (`water_layers_alone_on`, on trial). The rules proposed for deletion stand there as a list; nothing went.

**Done when** the list "waits for" is empty or each on it has a test that makes it act; one road to a model is left in the code; no plan of the 41 reports has changed.
