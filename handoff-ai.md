# DF AI Overseer: AI Module Handoff

Rewritten 29 Nov 2026 (code 0.105.140) for the **offline rule-writer**; §5b (the suggestion inbox) added 30 Nov (0.105.147). It replaces the 11 Nov and 21 Nov versions, which planned a live Director/Agent loop and a seventh fort: both overtaken. It covers the token-using AI: the strategist (14a), its token budget (14.3) and the rule-writer (what 14b-14d became). The main handoff (`DF-AI\handoff.md`, project doc "DF AI Overseer Handoff") holds everything else: the forts, the way a round is built and delivered, the changelog. Read both.

## 1. The decision (26 Nov 20:40, the player chose "Offline rule-writer")

The LLM does not run the fort. The scripts run every fort; the LLM reads finished runs (death ledger, journals, scorecard), **proposes changes to the rules and their numbers**, and each change is **A/B tested on forked saves** before it is kept. 14b-14c as live deciders (Director, Agent) are **shelved**. The live strategist stays **advice only** (`"strategist_shadow"` true).

Why (the 26 Nov audit, Gap Checklist "The agent and the LLM (Phase 14)"): LLM-written code policies with no LLM at decision time beat a top model playing live in published comparisons; no LLM DF project reports a multi-year fort with numbers; published long runs need 4-8 runs a side and still vary widely, so one run proves nothing; "success" must be a later observation in the game, not a command's ok.

## 2. Where it stands (29 Nov)

| Part | State |
|---|---|
| Strategist (`strategist.py`, `review.py`, `backends.py`, `tokens.py`, `season.py`) | built; **ran once live**: A's advice-only year |
| Subscription route | works: Claude Code 2.1.332 + `claude-agent-sdk` on the PC, `check_ai.py` passes (25 Nov 22:04) |
| A's AI year | 25 Nov 22:04 - 26 Nov 01:15, 236,566 of 240,000 tokens, reviews ~8k each, mostly cache writes; judged 29 Nov: §3 |
| Fork-and-compare harness (`brain/experiment.py`) | delivered in 0.105.141 (29 Nov 20:27), never run live: §4 |
| Rule-writer loop | not built: §5 |
| F6, the A/A noise run | not read (five releases went into it): the player (29 Nov 19:20) wants a clean A/A run once the beast round is in; its spread is the harness's noise floor |

**Constraints that shape everything:**
- The PC holds **six forts at most** (five blue screens since 22 Nov under the six-fort load): no seventh fort. Experiments reuse the six slots once F6 is read.
- **Throughput:** one change judged 3 against 3 at ~24 real hours a run is one change a PC-day. The rule-writer must propose few, high-leverage changes.
- **Tokens:** subscription only, no API, no extra usage; the Agent SDK draws on the plan's limits (the weekly limits matter for anything run often). Offline proposals are a few calls per finished run, far cheaper than live reviews.
- These chats already do the rule-writer's job by hand (investigate the death ledger, write rules). The automated loop must show it adds something (unattended, or finds what the chats miss) before more is built on it.

## 3. A's AI year, judged (29 Nov)

The full table: `Work\ai-year-A-judgement.md` in the log folder. **Mostly redundant: 3 real findings for 236,566 tokens (~79k each).**
- 25 reviews (12 routine, 3 season, 10 event), all shadow; ~9.5k tokens each; haiku 15 (~145k), sonnet 10 (~92k); 125 skipped by the bank and cooldowns (as designed).
- 41 pieces of advice: 14 the planner did within ±2 game days anyway; 9 it did later (7 of them the bolts); 6 it never did while the problem stayed (3 distinct findings); 2 would have hurt (suspendmanager off; the civilian alert kept on after the threat); 10 can't be judged. 4 of the 10 event reviews proposed nothing (~37k tokens for "the planner handles it").
- **The three the scripts missed** were all one kind of gap, **a rule gone quiet while its target stayed unmet**: bolts 0 at war (`arms` quiet 43 game days; fixed by hand in 0.105.124), 26-30 dwarves barefoot (`comfort` quiet ~150 days), 0 codices bound (the library). A free script check, "target unmet and its rule hasn't acted for N days", would have caught all three: a candidate watchdog, no tokens.
- Cache: ~92% of input was cache writes; only the ~3.1k fixed instructions read back; the 7-11k digest changes every call; switching haiku/sonnet lost the cached read 4 times. `want` was nearly always `military` + `threats` (21 of 25).
- The year was quiet (0-1 deaths a season), so it says nothing about the forgotten-beast bursts.

**What it means:** per-season live advice isn't worth ~70k tokens a season in a healthy fort. One read of the finished run would have found the same three at about a tenth of the cost: this backs the offline rule-writer, aimed at finished runs (death ledger, unmet targets, quiet rules) and proposing rule-logic fixes, not work orders, each still A/B tested (its proposals can be wrong). If live reviews ever run again: drop event reviews the planner covers, one model for a warm cache, `military`/`threats` in the default digest, refuse a review whose note promises an action it doesn't send.

## 4. The harness

`brain/experiment.py` (29 Nov, delivered in 0.105.141; never run live). `python brain/experiment.py check|plan|noise|read <spec> [A=<logdir> ...]`.
- **The spec** (JSON, written before the run): id, date written, base save, preset, two arms (one `control`), slots (fixed, or 3 and 3 shuffled by a seed), hours, the primary measure with its mark and direction and minimum effect, guard measures (must not get worse), and the F6 noise file. `check` refuses numbers outside `ADJUST_BOUNDS`, holds on `STEER_PROTECTED`, and an arm changing both numbers and code.
- **`plan`:** the per-slot steps as data and a DRY RUN printout: keeper stop, `close_game`, `fresh_fort` from the base, the arm's `config.json` `experiment_adjust` write, keeper start with the preset, no `--ai`. A rule-code arm is BLOCKED (`release` delivers to all six at once).
- **The reader:** from a fort's log folder (all journals, `perf.jsonl`, `timeline.csv`) at real-hour marks: citizen deaths by class (thirst, great beast, were, insane/brawl, other; each unit once, so the double thirst rows are gone), population, mean unhappy and idle %, game ticks per real second (forward steps only), coverage (a fort whose series stops early is left out).
- **`noise`:** F6's spread per measure and mark: the largest gap between two three-fort means over the 10 splits (the Gap Checklist's F6 rule). **`read`:** arm against control, exact permutation p over the 20 ordered splits; a difference counts only outside the F6 range and above the minimum effect; a worse guard rejects; no F6 range → no verdict.
- **The live hook:** `overseer_cycle` reads `config.json` `experiment_adjust` each cycle; its numbers win over the strategist's, still clamped by `effective_config`; no key, no change. Delivered in 0.105.141.

**Limits found while building:**
- 3 against 3 can never give p below 0.1, so the F6 range decides everything; with forgotten-beast bursts of 17-30 deaths a fort, most single runs will read "no effect seen". Longer runs, repeated pairs, or measures less bursty than deaths (deaths per class, guard lines) are the way out.
- **F6 is not read** (0.105.136-140 were released into it): the player chose a clean A/A run after the beast round (29 Nov 19:20).
- Only the five `ADJUST_BOUNDS` numbers can be tested today; none touches forgotten beasts. Rule-code arms need a per-slot delivery.
- Hold arms are refused until a step applies them; `experiment_adjust` is removed after the last mark. Claude Helper lacks a per-fort `config.json` write and a per-fort keeper start with `--preset` (both for `Requests.md`); keepers stop, `close_game` and `fresh_fort` exist.
- Real-hour marks only (no game-year marks); the scorecard's lines aren't read. The death classes match killer/victim names: check them against `summary`'s.

## 5. The rule-writer: the plan

0. **The quiet-rule check, no tokens** (from §3; built: `brain/planner_quiet.py`, delivered in 0.105.147, its lines in the hourly status's alerts): a target unmet while the rule that owns it hasn't acted for N game days → a journal line and an hourly-status alert; feeds the rule-writer's input. Belongs with the outcome watchdogs ("Watching and testing").
1. **Numbers first.** Point the existing strategist at a *finished* run (death ledger, journals, scorecard, the run's digest) instead of a live fort, in a new offline mode: it proposes overrides only within `ADJUST_BOUNDS` and the never list, written as an experiment spec (§4) with its reading rule, never applied directly.
2. **Each proposal runs as an experiment** on the six slots: arms 3 vs 3, the reading rule written before the run, verdicts against F6's noise floor; kept only on a pass, with the result and an expiry recorded as a lesson.
3. **Rule code later.** Once numbers-only experiments work end to end, proposals may be rule-code patches (a git commit per arm), built and tested like any round, then run as an experiment.
4. **Targets by the death ledger.** First: forgotten beasts (most F6 deaths: ~120 of 197 in 11.5 h on 29 Nov; 0.105.141 closed the main stair, recalls cavern workers and keeps melee out of a beast's line; the killing ground is round 2, after live checks in fort F). The player (29 Nov 19:07): forgotten beasts "sometimes require complex lures and traps or ambushes": and (19:16) "they can be lured into them". The shape: **lure the beast onto prepared tiles, then spring devices there, with squads in ambush behind fortifications**. Lever-fired devices (bridges raised or dropped, floodgates, magma, cave-ins, pits) work whatever its trap avoidance; whether self-triggered traps (cage, weapon, perhaps pressure plates) fire on a trap-avoiding beast lured over them is the first live check. What draws it (dwarves in sight, buildings to smash, a path left open on purpose) is the other half to research. Rule code, not number tweaks; tested on the reports kept before each beast death and by forked runs. Then the insane and failed moods, then weres.
5. **Guardrails kept from 26 Nov:** no cheat-capable tools (unit spawning, the thirst reset, raw Lua, probes); the written never list as the shield; lessons need a measured result and an expiry; a few scorecard lines the rule-writer never sees, and deaths as the measure that can't be redefined; one domain at a time.

**Phase 14's exit (rewritten):** k of n forked-pair experiments pass after the A/A pair (F6), with rules the rule-writer proposed, each kept change shown better than the scripts it replaced and none worse on the guard measures.

## 5b. The suggestion inbox (30 Nov 00:21, the player)

The player: the token AI should "make suggestions back to this chat project" for what to improve or add to the local AI instead of doing it itself, or a tool "that will fill the same purpose without the token AI": "both have their advantages". So: **one inbox, two writers, the chat the only builder.**

- **(a) The free detector, no tokens: built** (`brain/suggest_inbox.py`, 0.105.147). It reads the journals and keeper logs (`scan --fort-root X=<DF-AI folder> ... --inbox <dir> --hours 24`) and writes `suggestions.json` and `Suggestions.md`: repeats that create something new each time (a fresh job or order id) and ask again, rules that never settle (120 in 3 h, ranked last), flips (a state put back within 5 min, or 3+ changes in 15), the same warning cycle after cycle, refusal streaks, quiet rules, a rising death class. One entry per problem across forts (numbers and DF names stripped from the key), with evidence, first/last seen and a state: open, built or rejected with the reason (`mark <id> built|rejected --why ...`); a rejected entry reopens only at 3x its threshold, a built one when it recurs. Tuned on C's real journal (29 Nov 21:00-01:00: 41 entries before, 13 after). **Next:** run it over all six forts' old journals, each entry tagged with its bridge version, agents triaging real / already fixed / noise; then hourly beside the status (`DF-AI\logs\suggest-inbox`) and a `start_here` line for the open ones (`Requests.md`).
- **(b) The token AI's suggestions** (`rule_writer.py`, only with `config.json` `"rule_writer_tokens": true` and `--spend-tokens`): what the detector can't judge (strategy gaps, why the deaths, what a fort lacks), each as evidence + the proposed change + how to test it, written into the same inbox, never applied by itself. After the A/A run; the free detector's open entries go into its prompt so it doesn't spend tokens on what is already found.

## 6. The strategist (kept, advice only)

- What a review can do, all through `strategist.check_answer`: 5 planner keys within `ADJUST_BOUNDS` (drink, meals, blocks, wood per dwarf, idle share); up to 3 actions (`work_order`, `tool`, `civ_alert`, `start_project`, `cancel_project`, `cancel_work_order`, `set_style`); up to 4 raises or holds (never survival/defence classes, never rules that kill, expel, open gates or seals, link levers, trade, butcher, convict, lure or hunt); `want` up to 3 sections (cut at 2,500 characters); the season choice; a note.
- **Safety bounds (keep):** no tools for the model (`tools=[]`, `disallowed_tools=["*"]`, `mcp_servers={}`, `strict_mcp_config`, `setting_sources=[]`, `max_turns=1`, empty sandbox cwd); everything through `check_answer`; game text quoted as data; no coordinates out; the halt, Co-pilot and Rules tab apply.
- **Tokens:** `TokenBank` per fort from the two sliders; the PC-wide daily cap `pc_token_cap` (default 250,000) in `%LOCALAPPDATA%\DF-AI\tokens-today.json`, with the panel's own `real_day_token_cap` (the smaller holds); `bank.plan_ratio` learns the real cost for `ai_plan`; back-off 2-28 game days, 7+ on a rate limit; extra usage seen → every AI call waits 28 days.
- **Connecting a folder** (done for `DF-AI`, 25 Nov): `claude auth status` shows the claude.ai sign-in; `pip install claude-agent-sdk`; `config.json` `"strategist_backend": "subscription"`; `python brain\check_ai.py` passes. Advice only while `"strategist_shadow"` isn't `false`.
- **Open:** the prompt's changing front (twelve cache writes, no reads: batch or stabilise the front, check `usage.cache_creation`); a thief counted as a siege in `strategist.detect`; the 2,500-character cut (`needs` cut to 29%).

## 7. Files

| File | What |
|---|---|
| `brain/strategist.py` | `INSTRUCTIONS`, `review_message`, `check_answer`, steering, `SECTIONS` / `WANTABLE`, `cut_json`, `detect` |
| `brain/review.py` | `maybe_review`, `shadow_on`, `token_ratio`, `apply_steer` |
| `brain/backends.py` | `SubscriptionBackend` (Agent SDK), `ApiBackend` |
| `brain/tokens.py` | the bank, the daily cap, `ai_plan` |
| `brain/hold_classes.py`, `planner_core.steer_protected` | what may never be held |
| `brain/experiment.py` | the fork-and-compare harness (§4) |
| `brain/check_ai.py` | the connection test |
| Design Notes, "Design: full token-based AI agent control (phase 14)" | the old live-agent design: history, shelved |
