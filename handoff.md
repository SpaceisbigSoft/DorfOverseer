# DF AI Overseer: Handoff

23 Dec 2026 (22:30) · @Scott · the one doc to carry between chats: what this is, the plan, how to work, where things live and where to start. History and long lists live in local files (see "Files kept outside this note").

## Standing instructions

Every chat follows the project doc **"DF AI Overseer Standing Instructions"**: read this handoff first and follow its plan and working rules; ask for access to the local log folder at the start (or ask for the files a task needs); read the local files when a task needs them; at the end of every version or milestone, update the changelog, the plan, the start notes, the local files, save this handoff back to the project and send it. Keep this note small: history goes to the archive file.

## How this document is organised

- **What this is**: the project and where it stands now (the latest version).
- **Current plan and checklist**: the road to completion, phase by phase, ticked as done. Updated whenever the plan changes.
- **How to work**: the agreed working rules (standing decisions, key and cost rules, how changes are tested and shipped).
- **Where things live**: folders, the game and DFHack, commands, and what each code file does.
- **Files kept outside this note**: the local reference files and when to read or update each.
- **Starting the next step**: notes for the next chat only. When they're done, they move to the archive file.
- **Changelog**: one line per version, newest first.

## What this is
The AI Overseer runs a Dwarf Fortress fort through DFHack while the player watches. A Python brain reads the fort through a Lua bridge, plans with a free local planner (and an optional AI strategist that spends tokens), and acts in the game. The player steers it with sliders, a Rules tab and a Needs you tab in the in-game window. It's for the player's own use only.

**AI module work (Phase 14.3, 14a-14d) has its own note: `handoff-ai.md` (project doc "DF AI Overseer AI Module Handoff"), rewritten 29 Nov for the offline rule-writer; read it with this one.**

**Where it stands (23 Dec, 22:30):** no fort runs. **0.108.1 is the version to run** (it holds 0.107.0 and 0.108.0). 0.107.0's bench on B's `autosave 3` copy (`Work\bench-0.107.0`, 20:05): 6 of 10 pass (smoke, beast_surface, raid20, thirst, caravan, grow 120 days); goblins (2 recruits dead, the hatch opened again), were_inside (3 dead), berserk (five killed) and two (the alarm held back after marmots) failed; all four are fixed in 0.108.1, **not yet seen in a game**. A messenger was sent live for the first time (4 of 4). No version since 0.105.152 has run in the six real forts.

**The PC is the main risk:** a blue screen after 57 minutes last night, 19 since 22 Nov (CPU undervolt -0.180 V, RAM at 7000). The AI can't fix that; easing the undervolt is his call.

**The branches:** `main` = 0.108.1; `dev-0.109` = the ruler (token AI, off), a chosen stair site, the depot inside, renewal, the bait and ambush for great beasts, hall styles, six different forts, eight first-time checks: built and tested, never run in a game.

## Current plan and checklist

The road to completion: each phase a few rounds, each checked against the live keeper log; what can lose the fort first, the agent last. Open gaps per phase: the Gap Checklist file. **The full text of every phase below (dates, the history of each decision, what each round built): the archive, "Moved out 22 Nov 2026 (12:00)"; read it before changing a phase.** Order (agreed 21 Nov 11:20, the audit): survival before features; then make built things run; then the agent. **Order from 26 Nov 20:17 (the player: "update the plan with everything new learned as you suggested"): the verification sweep (W2), then the foundation round F, then R37 by the death ledger; siege work waits until a siege can be provoked.**

- [ ] **THE MASSIVE UPDATE (23 Dec, his "yes start"; the full plan: `DF AI Overseer Massive Update Plan 2026-12-23.md`).** Every part has an off switch `<name>_on`.
  - [x] 0.106 stop the dying, 0.107 grow, 0.108 watch and explore: built and in 0.108.1.
  - [ ] **0.108.1 seen:** the bench (goblins, were_inside, berserk, two, beast_gate), then fort F alone ~10 minutes, then the four overnight (`docs/overnight.md`).
  - [ ] **0.109** (branch `dev-0.109`): the ruler, stair, depot, renewal, bait, styles, the owner's-forts studies (`docs/study-*.md`: ideas only, never copies). Then the `firsts` bench (~84 min), six different forts (`tools/six_forts.py`), then one live fort with the ruler, **only with his yes to spend tokens**.
- [ ] **The token AI, "the ruler" (23 Dec 19:01; the project doc "DF AI Overseer Token AI Plan", merged from blind plans by Codex, Gemini and Claude).** The LLM picks undertakings from a menu the code makes; survival and defence stay with the rules. `ruler_mode` off (default) / scripted / frozen / live, its own process, the subscription only.
- [ ] **The reset round (30 Nov; items 1-7 in 0.105.147, the triage's fixes in 0.105.148; in full: the archive, "Moved out 19 Dec 2026").** Left, in order: (8) `tools/refresh_real_fixtures.py` on the fresh forts' first reports, then `test_f10_rule_properties`/`test_d0_merge` recorded; (9) the keepers' watchdog installed (the player's); the six reset on one preset and the clean A/A run (~24 h; both 5 Dec runs stopped early), nothing released during it; then the first rule-writer question (the player's token yes; `config.json` `"rule_writer_tokens"`) and round 2 (the killing ground) as the first 3-vs-3 test; then the insane and failed moods (split them first). R37 (weres) is built (0.105.151), to be seen. For round 2: soldiers who brawl a poisonous beast, cavern workers who go back down after 3 days of the alarm, traps on every cavern way's tiles.
- [ ] **The suggestion inbox (30 Nov; in full: the archive, "Moved out 19 Dec 2026").** (a) The free detector is done (0.105.147-148) and runs hourly beside the status; its inbox `DF-AI\logs\suggest-inbox` had 108 open of 164 on 5 Dec; `start_here` lists the top five. (b) The token AI's suggestions (`rule_writer.py`, the player's token switch): after the A/A run.
- [x] **Done and older see-in-game lists moved out (30 Nov 00:30):** the siege at A, A's AI year, T1, R31-R32, the 21/24 Nov audits, Before the road, and the see-in-game lists of 0.105.122-132: the archive, "Moved out 30 Nov 2026 (00:30)". Their unseen checks fold into the A/A run's watch list.
- [ ] **The plan review and its audit (26 Nov; the Gap Checklist's first two sections: read both before planning a round).** No real siege has ever come (DF's invasion lists empty; the goblins' fortress out of reach); the deaths are the insane, great beasts and weres; six foundation weaknesses (F, next line). Kept: the watchdogs, the engineering rules, the agent's guardrails, a verification sweep before any build.
- [ ] **The foundation round F (built 27 Nov as 0.105.135: F1a, F1b code, F2a-d, F3a, F4, F5a).** Left: F5a's install (the watchdog, at the reset: the reset round's item 9), F1b's in-game harness, "seen" = an effect, the canary fort, F6 (the A/A run after the reset), each group's further items (the Gap Checklist, "The foundation round (F)").
- [ ] **The improvement plan (14 Nov; Gap Checklist, "Improvement plan 14 Nov"):** R1-R2b and layout option B built; **R3 in game** = this run (also 14.1 step 5's exit test); later: minecarts, beekeeping, dyes and ceramics, a zoo, toys.
- [ ] **Phase 11 - Combat, enemies on.** The "fight back" brief built (0.105.45): threats judged against the squads, hunts when clearly beatable, kill zones, the civilians' shelter, the stuck sweep; E's stuck hatch (0.105.32). Exit: the fort survives a siege on its own and the per-gate records fill in. (26 Nov audit notes: the Gap Checklist, and the archive 30 Nov 00:30.)
- [ ] **Phase 11b - The Siege Update.** Invaders choose their way by cost and avoid where they died: one open, defended way; siege engines actually built; difficulty read; breach detection; an inner line behind each gate. Test bed: a fort copy with custom difficulty. Exit: a real DF siege with diggers or engineers survived, a breach detected and answered. **Waits until a siege can be provoked.** (Full text: the archive, 30 Nov 00:30; the Gap Checklist's plan review.)
- [ ] **Watching and testing (new, 26 Nov).** Outcome watchdogs independent of the rules (a hostile inside with no squad ordered; one rule's same error 5+ times an hour, also an hourly alert; bodies rotting; an action reversed 3 times); the game slowed while an enemy is inside; the report kept before and after every citizen death as a replay fixture; fault injection on a copy of a fort with a written prediction first; the "never" list written down and tested; Needs you notes per hour measured. (26 Nov audit notes: the Gap Checklist, and the archive 30 Nov 00:30.)
- [ ] **Phase 12 - A fort that lasts.** Every code item built (1 Nov); left: seen in game. Exit: a multi-year soak with stable FPS, unhappy under 10% (the idle bar of 25% dropped 26 Nov; idle is still reported; a bar on dwarves distracted by unmet needs to be set from T1). 26 Nov 18:23, not passable yet: unhappy B 12%, C 16%; idle D 27%, E 48%. Open: **12i tantrum spirals** (the main problem; hospitals, fisherdwarves, drink as a lever, calm-down burrows built), the library (0 books), 12n training and friends, bridge timeouts, "unable to complain". (26 Nov audit notes: the Gap Checklist, and the archive 30 Nov 00:30.)
- [ ] **Phase 12b - The world outside.** Exit: good relations with the neighbours for years, every petition answered. Built: temple/guildhall petitions, meetings answered, trade agreements, tribute, war and peace, troublesome visitors, the heist lockout; petitions to stay and citizenship by DF's own orders (0.105.66, seen set live; whether DF takes the ones already waiting: `swept`). Open: liaison meetings from a real one; agreements and requested goods.
- [ ] **Phase 13 - Water and industry.** region4 has a river (~x184 y64 z160; the survey's kind fixed 0.105.57; `probe-river` on C still to run); W3-W7 (cistern, moat, irrigation, pumps, power) and the magma works built, never run (the moat counts for less as a defence since 53.01: engineers bridge it, ice carries them). Exit: each work built once on a real map, its emergency gate shown to work.
- [ ] **Phase 13b - Offence and the world map.** Targets, the sender for every goal, the planner with its reserve, the Army tab; Make contact's steps recorded 14 Nov (the player's clicks); the AI's own run reaches the World screen (0.105.68) but not yet past the site's click. Exit: a messenger appointed, sent (Make contact) and back. Left: rescues and artifacts; 53.13's messenger goals (peace, early trade with humans and elves, alliances with a monarch).
- [ ] **Phase 13c - Code health.** Done in code (0.105.62-0.105.65: helpers merged, no Lua file over 60 KB, the audits' findings). Exit left: an FPS / cycle comparison on one save against the 15-16 Nov run, once the PC is quiet. New: `dfhack.getConfigPath()` for the hardcoded `dfhack-config` (8 Lua, 4 Python files; DFHack is moving the folder).
- [x] **Phase 13d - The camera director** (0.104.88-0.104.93; hand checks in the Gap Checklist).
- [ ] **Phase 13e - Performance.** The perf section, batch, shared walks, world cleanup (0.105.39). Exit: a multi-year soak within ~20% of the first year's FPS at the same population, the AI's own share measured and small. New: units per fort (citizens, visitors, animals) in `perf.jsonl` (units' turns are most of DF's cost: the lever is head-count; C first). (26 Nov audit notes: the Gap Checklist, and the archive 30 Nov 00:30.)
- [ ] **Phase 14 - The thinking AI** (design: the Design Notes file; AI module work: `handoff-ai.md`).
  - [x] 14.0 fort identity, the full detailing · 14.2 quirks (36, built)
  - [ ] **14.1 sliders:** the scorecard, signatures, the character slot, preset signatures built; **5. the exit test** = this run (six from `region4`, the scorecard every couple of game years; passed when each preset wins its own lines; sliders that still show nothing: merge or drop, the player's call). 26 Nov, A against B: 32 pass, 10 fail, 6 flat, 30 no data of 78; ten sliders win no line; one fort a preset can't separate preset from luck (forked pairs, F6).
  - [ ] 14.3 token use · 14e the design track (D0 built) · 14a-14d the agent: **the player chose the offline rule-writer (26 Nov 20:40): the LLM proposes rule and number changes, each A/B tested on forked saves; 14b-14c as live deciders shelved, the strategist advice only.** Built on `ai-quiet`: the quiet-rule check, `run_digest.py`, `rule_writer.py`; `brain/experiment.py` the harness. Guardrails, the exit as k of n forked pairs, the subscription caveats: `handoff-ai.md` and the archive, 30 Nov 00:30.
- [ ] **Phase 15 - Final tests and completion:** the distinctiveness run, the fault-injection suite in full, a long soak with the agent on, a performance pass, a crash and relaunch on purpose, packaging and the docs.

## How to work

### Standing decisions

These are the player's rules for all future work.

- **Work in parallel (the player's rule, 7 Nov 19:46).** Every task is split into small, separate groups that each touch their own part of the code, and each group goes to its own builder agent running at the same time, each in its own copy of the repo on its own branch (`cp -r` the clone to `work<n>`, `git checkout -b item<n>`). More, smaller groups beat fewer, bigger ones; one builder per group, no helpers inside a group (they would share one copy). Each brief says: work only in its copy, don't bump `BRIDGE_VERSION` or edit the handoff, don't push, commit when all tests pass, and report what changed, the tests, what needs an in-game look and the risks. Claude merges the branches (a `merge<version>` branch, conflicts resolved by hand), runs every test and the Lua compile check, bumps the version once, delivers to all six folders with the hash check, and updates the handoff. Investigations (log forensics) are split the same way, one agent per question. Only a step that truly depends on another's result waits for it.
- **Context warning.** Tell the player when the conversation's context reaches 60% of its limit, so the work can move to a new chat with this handoff.
- **One handoff, small.** This handoff and the standing-instructions doc are the only project docs. Any roadmap, design, plan or notes doc that turns up is folded into the handoff (if it's needed every chat) or into one of the local files (see "Files kept outside this note"), and deleted. Keep the handoff under about 70 KB: history and long lists go into the local files, never into a new project doc. (Set up 23 Oct 2026, replacing "one document only".)
- **Keep the changelog.** Every new version gets a line in the Changelog section (what changed, in game or built), and its "Status" is updated once it's seen in the game.
- **Keep the plan current.** Whenever the plan changes (a step done, added, moved or dropped), update "Current plan and checklist" and "Starting the next step" in the same round. At the end of a version, the old start notes move to the archive file.
- **Use helper agents.** Start more agents (sub-agents) whenever it would speed the work up, for example to read several parts of the code at once, check work independently, or build separate pieces in parallel.
- **The AI does it itself.** If something can be decided or set up in the game, the AI does it rather than asking. Examples: picking the entrance, placing and naming levers and doors, making the shelter burrow.
- **Placement follows the fort's character.** The AI places all buildings and objects where the fort's history and personality say they belong.
- **Nothing waits for the player (11 Nov).** The AI decides every case itself, even in a siege or a crisis; it never leaves something for the player to choose or do when it can act. A Needs you note is only for what the game truly won't let the AI do, and says what the AI does meanwhile. Old "open it yourself" or "put to the player" paths are to be turned into the AI's own choice as they're found.
- **Thirst before forbids (14 Nov):** a dwarf whose only drink is forbidden gets it let go, the player's forbid included (not with the gates armed or an enemy within 15 tiles).
- **Training for the keen in peaceful forts (14 Nov):** high Welfare allows a small training-only squad for civilians who badly want to fight, whatever the Militarism.
- **Raids by character (14 Nov; 22 Nov 00:51):** aggressive forts (high Militarism) may raid any reachable civ but keep their friends; the rest only retaliate or clear hostile sites nearby; very peaceful forts only clear wins close by. Every fort makes some initial contact with nearby towns and forts, then the AI decides how much (the Hermit hold only when the situation calls for it). On by default; the Rules/Army switches override (off = never).
- **Never sealed in (14 Nov):** the AI opens its gates by their levers; the fort must always reach the map edge unless a live danger holds it shut; a keeper stopping leaves the fort open.
- **Office holders (22 Nov 01:43):** a tiny fort lets an office holder double as messenger, replaced once a suitable free dwarf exists; any office holder is replaced when a far better-suited dwarf is available (0.105.67).
- **Spacing and Room size stay separate sliders (11 Nov):** Room size is how large rooms are; Spacing is how far apart they are.
- **Needs you.** When something missing in the game world blocks the AI (like the old "no civilian-alert burrow" warning), it shows a note on the Needs you tab. Only things the AI truly can't do go there.
- **Taste goes on the Rules tab.** Options like memorial pace are switches the player can change there. Example: one memorial per season is the default.
- **A guard in every fort.** Every fort of 15+ adults keeps at least 3 soldiers, whatever the Militarism slider or preset (2 Nov).
- **Of the insane only the berserk are killed (23 Dec 21:39, changing 24 Nov 22:36).** "it sounds like he should just be killed": a citizen gone berserk is killed at once by every armed soldier in reach (`safety_berserk_kill`); melancholy, stark raving, catatonic and tantruming dwarves are never killed by any switch or rule.
- **Four forts for now (23 Dec 23:12, his word, for the RAM):** A, B, C, F run (F and C had the most deaths on 5 Dec, A is the healthy one); D and E rest. `DF-AI\logs\forts-on.txt` holds the letters, read by "Start keepers" and the watchdog; without the file all six run.
- **Gates close late.** Gates close only when danger is near (within 12 tiles), or when it's coming and every citizen is inside, so dwarves have time to get back. **Great beasts (26 Nov 20:32, the player's ok):** for a megabeast, titan or forgotten beast the gates shut when it arrives on the map, not at 12 tiles (a bridge acts 100 ticks after the pull and won't move under so large a creature); to build (Phase 11).
- **The siege test (25 Nov 21:30, 22:45):** a forced siege only through the Rules/Army switch "Invite a siege (test)", fort A (the warhold) approved; DF's own army event first, then, once a fort, a war party placed at the map edge if DF sends none.
- **Folders and GitHub (25 Nov 23:21):** every chat may ask for the folders its work needs (the log folder, `Documents\DF-AI`, `DF-AI-B`..`F`) and attach `SpaceisbigSoft/DorfOverseer` with push access, at the start, without asking: the player's standing permission ("these both consistently happen and need to be fixed, add it to the memory that i give permission"; memory `permission:df-folders-and-github`). A first refusal is often cleared by asking again after the player's yes is in the chat.
- **Engineering rules (26 Nov, from the plan review):** (1) no chattering: every on/off decision has separate on and off thresholds and a minimum hold, with a test; (2) anything that must answer within a game hour lives in a Lua watcher (as the fight watcher), not the day-paced planner; (3) an action that can fail part-way dry-runs every cell and books the refusal where the search reads it; (4) after a few rounds of building, a verification sweep before the next build; (5) each live death or loop becomes a test. (6) the cures live in the core once, not in each rule: one switch for on/off decisions (two thresholds, a minimum hold in real time and cycles, set-state not toggle), one attempt ledger, one owner per squad, lever, gate and burrow, one final gate for the "never" list (F2); (7) "seen" is an effect in the fort shown by a later report, not the bridge's ok; (8) speed is game ticks per real second; (9) a fact about the game from the wiki alone gets one live check before anything is built on it; (10) a round's order follows the death ledger.
- **Updates:** no DF or DFHack update during a soak; both Steam apps "Only update this game when I launch it" (the player, 27 Nov); no fort started through Steam (all six `df_launch` name the game's exe); a bridge that never answers after a relaunch is a stop (DFHack off on a mismatch), not a retry; after any update: selftest and the first reports first. The stronger fix, a DFHack zip per fort folder: the archive, 30 Nov 00:30.
- **Tokens (25 Nov 21:27, 22:04):** one game year of `--ai` on fort A approved ("i approve an entire year of AI token usage"), within the caps, through the subscription only (no API, no extra usage), **advice only** for now.
- **Locations are citizens-only (26 Nov 20:32, the player's ok; replaces "libraries open" of 26 Nov 00:02).** Taverns, temples and libraries are closed to visitors by default in every fort: artifact questers, spies and hidden weres come in as visitors. To build (R37); the Outsiders slider's visitor lines on the scorecard need rethinking with it.
- **No idle bar (26 Nov 20:32, the player: "drop if it makes sense").** Phase 12's exit no longer asks for idle under 25% (no source backs a healthy idle share, idle time is how tavern and temple needs are met, and chasing the bar had already changed what counts as idle). Idle stays a reported number; the bar becomes dwarves distracted by unmet needs, its level set once T1 gives the noise floor.
- **The agent writes rules offline (26 Nov 20:40, the player chose "Offline rule-writer").** The LLM proposes rule and number changes, each tested on forked saves before it is kept; the scripts keep running the fort. 14b-14c as live deciders (Director, Agent) are shelved; the strategist stays advice only.
- **A setting is judged on identical forts (26 Nov 20:32, the player).** Three forts with it against three without, all from one save and one preset, a rule for reading it written beforehand (T1 is the first).

| Slider | -100 | 0 | +100 | With Extreme |
| --- | --- | --- | --- | --- |
| Militarism (share of citizens who are soldiers) | 5% | 10% | 40% | positive: 50% to 90%; negative: from 5% down to none |
| Growth (population target) | 25 | 100 | 250 | negative: the fort slowly sends dwarves away; positive: no cap |

The fort goal on the Rules tab is Expand or Maintain. Maintain skips the library, memorial and temple and keeps the population where it is.

### Key and cost

**Rules for the key and cost:** never paste the API key into chat, print it or log it. Spend no extra money: no purchased credits, no auto-reload. The subscription is for personal use only and must not be distributed.

### How changes are tested and delivered

**Delivery is one call: Claude Helper's `release` (version, head; the base is the last verified delivery):** the PC clone's pull, the full tests on that commit, the delivery json, `install` to the six folders, `verify` (md5 of every file, CR removed) and the code zip. The manual way (bundles when GitHub is out of reach, `run-<name>.tar` in `inbox-ext`, `deliver-<v>.json` base/new md5s, the version bump's files, the Windows-only test failures): the archive, "Moved out 30 Nov 2026 (00:30)", "How to work: the manual delivery". Version bump: the quoted version in `lua/*.lua`, `lua/gui/*.lua`, `tests/test_bridge_memory.py`, `brain/expected_bridge.py`. Known Windows-only failures: test_builder "band pass", test_fix26_bridge "compiled once", test_r33_keeper "autosave 2", test_r38_water, test_revive "game closed" (DF running).
4. See the result in the game: read the live report (`state.json`) and the keeper log from the PC (the player restarts the keeper for Python changes; the self-test when the bridge's checks changed).
5. Commit the round to the GitHub repo (`SpaceisbigSoft/DorfOverseer`, private, branch `main`: one commit per round, the version in its title, pushed), and at the end of a version save a zip of it (`git archive`) to `DF-AI\backups\code\DF-Overseer-<date>-<commit>.zip` on the PC.
6. Note what changed: a line in the Changelog; the plan and checklist; new start notes (the old ones, and the version's long notes, into the archive file); the Gap Checklist and the other local files; then save the handoff to the project and send it to the player.

When a report section is added, wrap it in `safe()` in the bridge and give it a default in `digest.py`. A new bridge action needs an entry in the action table, a short label in `overseer.py`, and a planner rule with tests.

## Where things live

| What | Where or which |
| --- | --- |
| Game | Dwarf Fortress 53.17 (Steam, updated 9 Nov; B-F copies brought to 53.17 on 11 Nov, the 53.16 files kept in each `D:\DF-x\old-df-53.16`) |
| DFHack | 53.17-r1 (Steam's shared `D:\SteamLibrary\steamapps\common\DFHack`, used by all six copies; the code was built and tested against 53.16-r3: run `selftest.py` and read the first reports after any DFHack update) |
| Project folder | `C:\Users\skulr\Documents\DF-AI` |
| Save folder | (14 Nov) every game portable: A's in `D:\SteamLibrary\steamapps\common\Dwarf Fortress\save`, B-F in `D:\DF-x\save`; the AppData `save` is kept empty (its old saves: zips in `E:\Claude Project Backup Files\DF AI Overseer`, 19 Dec), A's 2023 ones in the game folder's `old-saves-2023`) |
| DFHack config | `D:\SteamLibrary\steamapps\common\Dwarf Fortress\dfhack-config` (its `script-paths.txt` points DFHack at `DF-AI\lua`) |
| API key | `DF-AI\.env` only (gitignored) |
| Local log folder | `C:\Users\skulr\Documents\Claude Project Creation Logs\Dorf AI Overseer` (the reference files below, and `DF AI Overseer Handoff.md`: a copy of this handoff that `start_here`/`wrap_up` read; saved there with every version) |
| PC runner and window | `DF-AI\_stage\testrunner` (PC only): `ext_jobs.py` runs Claude Helper's jobs (tests on its own Python 3.13 `py313` with lupa; deliveries; probes); `watch_tests.py --status-once` the hourly status (`results\status\status-latest.txt`, `alerts.txt`: a fort fallen, 3+ deaths or 2+ thirst deaths an hour, time stood still 3+, 2+ revives, keeper Tracebacks, a keeper silent 10+ min); `dashboard.py` the view. All run from `Documents\Start keepers.bat` (23 Nov); `start-test-runner.bat` retired. |
| Claude Helper extension (DF part) | Claude Helper 0.2.18+ (`project: "df"`): **`start_here`** (`chat`) opens every chat; **`release`** (version, head) delivers; `run_tests` (`name`, `tar_md5`; a `run-<name>.tar` in `_stage\testrunner\inbox-ext`), `install`/`verify` (the manual way), `summary` (the forts' digest), `keepers`, `fort_state` (a JSON path into a fort's live state.json, UTF-8), `journal` (filters), `probe` (`source` = read-only Lua inline), `job_result` (`id`), `edit_file` (`tools:digest.py`, `Documents\start-keepers.ps1`), `handoff_sync` then `wrap_up` after a handoff edit, `git` pull (`expect`), `status`, `running`, `tidy`. Waits are `wait_s` (~70 s at most). Drop files into `inbox-ext` (never `inbox`), the .json last. Changes to the helper itself: `Claude Helper\Requests.md`; the runner's own Python (`_stage\testrunner`) is the DF chat's. |
| Live report | `D:\SteamLibrary\steamapps\common\Dwarf Fortress\dfhack-config\ai-overseer\state.json` (the bridge writes each full report there; read only) |
| Game raws | `D:\SteamLibrary\steamapps\common\Dwarf Fortress\data\vanilla` (read only, for recipes and reactions) |
| Keeper log | `DF-AI\logs\unattended.log`; each fort's journal, memory copy, season report and states in `DF-AI\logs\forts\<fort>\` |
| This handoff | the project doc "DF AI Overseer Handoff", mirrored as `DF-AI\handoff.md` (and in the repo) |
| Code home | GitHub `SpaceisbigSoft/DF-Overseer`, renamed `SpaceisbigSoft/DorfOverseer` (the old address forwards) (private, `main`; first commit `ec4dab5`, 26 Oct 02:13: lua, brain, tests, docs, the handoff). Not in it: `.env`, `config.json`, `logs/`, `backups/`, `saves/`. The PC's `DF-AI` folder stays the copy the game runs; zips of the repo in `DF-AI\backups\code\` |

### Commands

From the DF-AI folder with the game running:

- `python brain\overseer.py`: dry run, shows what it would do (each fort's journal and memory copy: `logs\forts\<fort>\`)
- `python brain\overseer.py --autopilot`: does it (add `--ai` for the strategist)
- `Documents\Start keepers.bat` (22 Nov): the six keepers in one window (above); `Documents\start-keepers.bat`: the old six windows
- `python brain\keeper.py`: the long unattended run (autopilot, unpauses, saves each season, restarts the overseer if it stops; add `--ai` only if tokens may be spent). Read `logs\forts\<fort>\report.md` afterwards. `--revive` relaunches DF through Steam and loads the fort's newest save if the game closes
- `python brain\selftest.py`: checks the bridge inside the game (the health check runs it daily; 15 Nov on 0.105.54: 59-65 pass, 0 failed)
- `python brain\health_check.py`: the run check by hand (self-test, log review, speed, housekeeping; `--hours N`, `--no-selftest`); the keeper runs it daily
- `python tests\run_all.py`: every test, no game needed (Lua tests need `pip install lupa`)
- `python brain\scenario.py` and `python brain\replay.py`: test runs on a copy of a fort, and stepping through a run

### How it fits together

Each cycle the brain calls `dfhack-run ai-bridge <cmd>`, which answers with one JSON line (bulky data goes through files in `dfhack-config/ai-overseer`). The brain turns the report into a digest, the planner proposes actions, limits and cooldowns are applied, and the chosen actions go back through the bridge. Per-fort settings live in the save's persistent site data. Once per in-game day the full report is read; cycles in between (after an event or an answer) read the small pulse report over it. The AI's own memory goes into the save as five kinds of text (`ai-overseer/mem/...`), with a copy in `logs\forts\<fort>\`.

What each code file does: `docs/code-map.md` (the file table, moved out of this note at 0.105.64 for size; add new files there).

Design notes for each area are in `docs/` (building, military, culture, controls, testing, local-planner); `docs/setup-guide.md` sets up a fresh install; `docs/watch-in-game.md` is the in-game watch list.

## Files kept outside this note

In the local log folder (`C:\Users\skulr\Documents\Claude Project Creation Logs\Dorf AI Overseer`). Read them when a task needs them, without being asked; update them at the end of each version or milestone.

| File | What it holds | Read it when | Update it when |
| --- | --- | --- | --- |
| `DF AI Overseer Handoff Archive.md` | the full version-by-version notes with every live run, test and probe (the old "Where it stands"); old plans and reviews; every chat's old start notes; what moved and why | you need how something was found or decided, the details of a version, or what a live run showed | each version: the old start notes move in (newest first), with the version's long notes |
| `DF AI Overseer Audit 2026-11-24.md` | the 24 Nov audit: the survival bars, tonight's findings (pets in the fight watcher, E's killers free, moods' cloth), the plan against the truth, the nine-group plan | planning 0.105.112-113 | a group's finding changes the picture |
| `DF AI Overseer Gap Checklist.md` | **the 26 Nov audit of the plan and the foundation (first section: the death ledger, corrections, defence, sieges, the foundation round F) and the plan review (second section: Phase 11b, watchdogs, updates, the agent's guardrails, with the evidence)**; open gaps by phase (the Oct 23 holes, the addendum of game systems left out), the in-game check lists, known issues | planning a phase or step, picking what to build next, before phase 15's final tests | a gap is closed or found, an in-game check is seen, a new known issue |
| `DF AI Overseer Suggestion Triage 2026-11-30.md` | the detector's first run over the six forts, triaged: each real cause with file:line, what was fixed, what is noise | judging a reopened inbox entry or building on one | a later triage |
| `DF AI Overseer Design Notes.md` | the brain design (who decides, weights, quirks, memory and learning), the milestone roadmap, the world-data and building designs, the phase 14 agent design, the water engineering roadmap | changing how the brain decides, remembers or builds; starting phase 13 or 14 | a design changes or a new one is agreed |

Inside the project folder: `DF-AI\docs\` (code-level design notes: building, military, culture, controls, testing, local-planner) and `DF-AI\logs\` (run logs, season reports, soak report).

## Starting the next step
**START HERE (23 Dec, 23:20).** Nothing is installed while forts or a bench run. The 0.108.1 bench (22:33, `Work\bench-0.108.1`): goblins, were_inside, two, beast_gate pass, berserk fails (two killed); the fixes are for 0.109.

**In order:**
1. **The bench on 0.108.1** (the owner pastes it; one game, B's slot, copies only): `batch --scenarios goblins were_inside berserk two beast_gate`, out `Work\bench-0.108.1`; beast_cavern can't on B; `clean --game-dir D:\DF-B` lists the copies left behind, `--delete` on his word; the keepers never load them. **Look in `Work\bench-*` and `DF-AI-B\logs\scenario-runs` before saying it hasn't run.**
2. **The overnight run:** `docs/overnight.md` (checks, launchers, start, morning look, stopping with S, after a blue screen).
3. Its reading: deaths by cause (`summary`, `journal`), against 32 on 5 Dec (0.105.150, ~6.4 h: A 0, B 4, C 9, D 2, E 1, F 16; weres, great beasts, shut out, failed moods).
4. **0.109:** merge what is left, full suite, Codex and Gemini on the new parts, release, the `firsts` bench.
5. **Live checks nobody could do on fakes:** the Ready routine keeps gear on; the vault's teleport and wall; a trade counter-offer; an artifact hauled from its bin; the speed cap over 100 (`tools/measure_speed.py`); the berserk killed (`insane_spared.berserk`); the gate bridge counted up only when fully up.

**The full suite takes ~80 s on the PC** when no game runs: push the branch, `run_tests` `branch`. Never beside running forts. In the cloud ~25 minutes.

**Offload:** Codex and Agy through Claude Helper `run_command` `offload` (memory: "offload"); Codex gets only .py, .md and .txt files (rename .lua and .diff), under 400,000 characters a job.

**Waiting on the owner:** the CPU undervolt; watering the catatonic (`safety_catatonic_on`); the watch page on the home network (`--lan`); deleting the "AI Run ..." copies in `D:\DF-B\save`; the keepers' watchdog; `Copy archive to Google Drive.bat`; SpaceBench and UltraCorps closed during runs.

**Known and left:** `DWARF_SIZE` 60000 is on the wrong scale on purpose (a calibration test says why); a report takes longer than the 600 ms goal.

**How a chat works now:** builders in their own copies, one per group, in parallel (private temp folders; new work as a feature file: `docs/code-map.md` first row of 0.106); the replay gate (`tools/replay_states.py`) at every merge; Codex reviews each part, then the merged whole by topic; an old red test is first judged "fault or meant change"; named tests in the cloud (`pip install lupa --break-system-packages` runs the Lua tests there too; `texluac -p` compiles Lua); merge on `merge<version>` (bump the quoted version, single and double quotes, in `lua/*.lua`, `lua/gui/*.lua`, `tests/test_bridge_memory.py`, `brain/expected_bridge.py`; re-pin `test_r7_d5`/`d6`/`d4` when several builders touched them: run the test, take its `got`), **push the branch and `run_tests` `branch`** (~38 s), then `record: true` with a `name` for the snapshots that move (take them from `results\rec\<name>\`, CR stripped); old Lua tests' fakes have no `plotinfo`, no `isDead`: new unit reads must fail open there; then squash to `main` (the version in the title, the trailers), push, **`release`** (version, head; base remembered). Every release needs the keepers restarted (S then R) since 0.105.135 (the bridge version check stops planning on a mismatch); Lua reloads itself. A planner test whose state has no `wall_time` runs in zero real time: the Switch's hold blocks reversals (give the later state `wall_time` + 3600). `planner_core`, `planner` and `overseer` pin their names (`test_r7_d1`-`d3`): new modules are imported inside functions or pinned; helpers like `_int`, `_d`, `_num` come from `util` (`test_r6_c2`). Read the forts with `keepers`, `summary` (`deaths`: citizens only), `fort_state`, `journal` (`older: 5` reaches the night), `probe` (read-only Lua `source`). The siege test: `DF-AI\logs\rules-request.json` `{"rules": {"invite_siege": true}}`, only with the player's yes. After each handoff edit: the project, the log folder, `DF-AI\handoff.md`, the repo, then `handoff_sync` and `wrap_up` (don't run the copy and the write in the same parallel batch).

**Restarting one fort fresh:** Claude Helper `fresh_fort` (safe since 0.2.41: keeps `screen-buttons.json`, writes `last-fort.json` `{df_path, save_dir: region4}`, touches `lua\gui` too): stop its keeper (`keepers` `action: stop`), `close_game`, then `fresh_fort` preview and `apply` with its `expect`; start the keeper with `--preset`. The manual steps: the archive.

## Changelog
One line per version, newest first (0.106.1: a bench start fix; 0.105.151 and older: the archive file, "Moved out 23 Dec 2026", "Moved out 19 Dec 2026", "Moved out 5 Dec 2026 (20:47)", "Moved out 30 Nov 2026 (00:50)", "Moved out 30 Nov 2026 (00:30)", "Moved out 26 Nov 2026 (20:30)", "Moved out 26 Nov 2026 (14:20)", "Changelog rows moved out", "Moved out 25 Nov 2026 (21:25)" and "(22:55)"): what changed, and whether it has run in the game ("in game" = seen working live; "built" = tested, not yet seen). The details of each are in the archive file ("Version-by-version notes"). **Add a line here with every new version.**

| Version | Date | What changed | Status |
| --- | --- | --- | --- |
| 0.108.1 | Dec 23 | 0.108 (the six-fort page, the saga, artifacts on display, the speed cap, the Drop off) and the fixes from 0.107.0's bench: gate bridges up only when fully up, the hatch kept shut, the alarm after a harmless animal, were cells dug first, **the berserk killed**; the season's place, hospital, clothes, calm slots and build time; cups kept at home, a missing weapon forged first; memory files safe from a crash | in game on the bench: 4 of 5 pass (berserk: two killed; two shut out with the Cyclops died) |
| 0.107.0 | Dec 23 | "Grow", and a second round by 17 builders from the night and 5 Dec logs, reviewed by Codex. First year: workshops, then beds, then halls; winter water from a small cistern begun in spring; a first hospital. Soldiers: any usable weapon, Ready instead of off duty, 1-2 hold a choke, guards go in for enemies inside. Siege lane with cage traps, the alarm up while 8+ are in reach. Survival and defence before chores in every cycle, settings slot-free; cycles about 4 s apart in danger (`urgent_pace_on`); long holds capped in game days. Stairs dug first, one order per part, clothes, slabs, mandates. Direct messenger data writing off (`missions_data`) | in game on the bench: 6 of 10 pass, a messenger sent |
| 0.106.5 | Dec 23 | Bench: `grow` (health score, `compare`), thirst, berserk, raid20, caravan, two; a staged beast made to stay (`ai-beast-stay.lua`); gates: the bridge up at once against door breakers, no opening with a semi-megabeast near | never run (0.107 followed the same evening) |
| 0.106.0-4 | Dec 23 | "Stop the dying" and what four bench rounds found (each row: the archive, 23 Dec 19:10) | in game on the bench: goblins, ambush, were_inside, mood, stranded pass |
