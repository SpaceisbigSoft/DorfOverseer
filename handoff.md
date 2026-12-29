# DF AI Overseer: Handoff

v0.119 (built), 29 Dec 2026 (14:00), night 4 made · @Scott · the one doc to carry between chats: what this is, the plan, how to work, where things live and where to start. History and long lists live in local files (see "Files kept outside this note").

## Standing instructions

Every chat follows **`STANDING-INSTRUCTIONS.md`** (log folder; project doc "DF AI Overseer Standing Instructions"): read this handoff first, ask for the folders at the start, read the local files when a task needs them, update everything at the end of a version. Keep this note small: history goes to the archive.

## What this is
The AI Overseer runs a Dwarf Fortress fort through DFHack while the player watches. A Python brain reads the fort through a Lua bridge, plans with a free local planner (and an optional AI strategist that spends tokens), and acts in the game. The player steers it with sliders, a Rules tab and a Needs you tab in the in-game window. It's for the player's own use only.

**AI module work (Phase 14.3, 14a-14d) has its own note: `handoff-ai.md` (project doc "DF AI Overseer AI Module Handoff"), rewritten 29 Nov for the offline rule-writer; read it with this one.**

**Where it stands (29 Dec, 14:00):** **0.109.3 is installed in all six folders** and has never run in a real fort; it can crash DF with two caravans at the depot, so the forts stay off until the new build is on them. The night of 28 Dec (13 games on 6de5493b): three types through four full years without a citizen's death on record. **`dev-0.119` on GitHub: night 3 (29 Dec) played 80fe7eaa, 14 of 21 passed; its faults are mended since, unplayed.** What is next: START HERE. The real forts last ran on 24 Dec (0.109.0).

**The PC:** corrected processor errors (internal parity) came inside three of the four full suites of 27-28 Dec (23:20, 23:49, 00:18), none seen outside them (#28209); nine from 27 Dec 21:05 to 28 Dec 00:18, none after it up to 18:30 (told him); his call. The blue screen of 23 Dec 03:42 came seconds after a 28-worker suite was started on top of six games. Undervolt since then -0.160 V (RAM 7000), not proven stable; his words: "will be dealt with later" (30 Nov): don't press it.

**The branches (GitHub):** **`main` = 0.109.3 (6b0f949a).** **`dev-0.119`: played as 80935ea4 (28 Dec) and 80fe7eaa (night 3); its head is for night 4.** `dev-0.118` = 6de5493b, what the night of 28 Dec played. `lane-feelings` (fe7e4cb1): not joined, see START HERE 6. (The version mark still says 0.110.0: bump at release.) Off as shipped: the list `TRIAL` in `brain/switches_off.py`, each row explained in `docs/unseen.md`. One fort's own: config.json `"switches_off"` and `"switches_on"`, then its keeper restarted.

## Current plan and checklist

**The order of work is the "DF AI Overseer Release Plan"** (project doc, log folder, `docs/release-plan.md`): 80 packages in releases 0.110 to 0.120, each with sub-tasks and a milestone a log can show. **The owner, 24 Dec 22:24-22:56:** no small steps, nothing retested for hours, no talk of 1.0 before everything works, **all tracks built at once and many things tested in one night**. **27 Dec: builds 0.110 to 0.118 stand and have played; the 80 packages against code and logs: `docs/plan-state-0118.md` (27 Dec 19:30: 27 seen, 30 built and unseen, 9 off, 8 open, 6 the owner's). The owner, 25 Dec 16:28: tokens are fine for the ruler's first live night, but develop on first; the night test comes later.** His PC is free any night. Yes to: a floor of workers (45% on 24 Dec; since 25 Dec 20:21 by fort type, below); the night queue starts and closes games by itself; the watchdog. The phase list below is history and detail.

What can lose the fort first, the agent last; each phase checked against the live keeper log. Open gaps: the Gap Checklist file. **The full text of every phase below: the archive, "Moved out 22 Nov 2026 (12:00)" (the 26 Nov audit notes: 30 Nov 00:30); read it before changing a phase.**

- [ ] **The token AI, "the ruler" (23 Dec 19:01; the project doc "DF AI Overseer Token AI Plan", merged from blind plans by Codex, Gemini and Claude).** The LLM picks undertakings from a menu the code makes; survival and defence stay with the rules. `ruler_mode` off (default) / scripted / frozen / live, its own process, the subscription only.
- [ ] **The suggestion inbox (in full: the archive, 24 Dec 18:41).** The free detector runs hourly beside the status (`DF-AI\logs\suggest-inbox`); since 0.109.2 it closes stale entries. The token AI's suggestions (`rule_writer.py`, the player's token switch): after the A/A run.
- [ ] **Phase 11 - Combat, enemies on.** The "fight back" brief built (0.105.45): threats judged against the squads, hunts when clearly beatable, kill zones, the civilians' shelter, the stuck sweep; E's stuck hatch (0.105.32). Exit: the fort survives a siege on its own and the per-gate records fill in.
- [ ] **Phase 11b - The Siege Update.** Exit: a real DF siege with diggers or engineers survived, a breach detected and answered. **The first real sieges held on the bench, 24 Dec:** `docs/sieges.md`. In full: the archive, 24 Dec 18:41.
- [ ] **Phase 12 - A fort that lasts.** Built (1 Nov); left: seen in game. Exit: a multi-year soak with stable FPS, unhappy under 10%. Open: **12i tantrum spirals**, the library, 12n training and friends, bridge timeouts. In full: the archive, 24 Dec 18:41.
- [ ] **Phase 12b - The world outside.** Exit: good relations with the neighbours for years, every petition answered. Open: liaison meetings from a real one; agreements and requested goods. In full: the archive, 24 Dec 18:41.
- [ ] **Phase 13 - Water and industry.** W3-W7 (cistern, moat, irrigation, pumps, power) and the magma works built, most never run. Exit: each work built once on a real map, its emergency gate shown to work. In full: the archive, 24 Dec 18:41.
- [ ] **Phase 13b - Offence and the world map.** Seen in the night of 24 Dec: first contact in 4 of 4 forts, 55 pillage missions out and back. Left: rescues and artifacts; 53.13's messenger goals. In full: the archive, 24 Dec 18:41.
- [ ] **Phase 13e - Performance.** The perf section, batch, shared walks, world cleanup (0.105.39). Exit: a multi-year soak within ~20% of the first year's FPS at the same population, the AI's own share measured and small.
- [ ] **Phase 14 - The thinking AI** (design: the Design Notes file; AI module work: `handoff-ai.md`).
  - [x] 14.0 fort identity, the full detailing · 14.2 quirks (36, built)
  - [ ] **14.1 sliders:** built; left: the exit test (six from `region4`, each preset wins its own lines; sliders that show nothing: merge or drop, the player's call). Ten sliders won no line on 26 Nov. In full: the archive, 24 Dec 18:41.
  - [ ] 14.3 token use · 14e the design track (D0 built) · 14a-14d the agent: the offline rule-writer (26 Nov 20:40: each proposal A/B tested on forked saves; the strategist advice only) and, since 23 Dec, the ruler. Guardrails: `handoff-ai.md`; in full: the archive, 24 Dec 18:41 and 30 Nov 00:30.
- [ ] **Phase 15 - Final tests and completion:** the distinctiveness run, the fault-injection suite in full, a long soak with the agent on, a performance pass, a crash and relaunch on purpose, packaging and the docs.

## How to work

### Standing decisions

These are the player's rules for all future work.

- **Work in parallel (the player's rule, 7 Nov 19:46; 25 Dec 20:02: "make sure you are utilizing as many agents as possible for speed").** Many small groups, one builder each, own copy and branch, up to 20 at once, a new batch as soon as one ends. A brief says: work only in your copy, don't bump `BRIDGE_VERSION`, edit the handoff or push; commit when your tests pass; report what changed, tests, what needs a game, risks. Claude merges, tests, delivers.
- **Context warning.** Tell the player when the conversation's context reaches 60% of its limit, so the work can move to a new chat with this handoff.
- **One handoff, small.** This handoff and the standing instructions are the only project docs; roadmaps, designs and history go into the local files.
- **Keep the changelog.** Every new version gets a line in the Changelog section (what changed, in game or built), and its "Status" is updated once it's seen in the game.
- **Keep the plan current.** Whenever the plan changes (a step done, added, moved or dropped), update "Current plan and checklist" and "Starting the next step" in the same round. At the end of a version, the old start notes move to the archive file.
- **The AI does it itself.** If something can be decided or set up in the game, the AI does it rather than asking. Examples: picking the entrance, placing and naming levers and doors, making the shelter burrow.
- **Placement follows the fort's character.** The AI places all buildings and objects where the fort's history and personality say they belong.
- **Nothing waits for the player (11 Nov).** The AI decides every case itself, even in a siege or a crisis; it never leaves something for the player to choose or do when it can act. A Needs you note is only for what the game truly won't let the AI do, and says what the AI does meanwhile. Old "open it yourself" or "put to the player" paths are to be turned into the AI's own choice as they're found.
- **Thirst before forbids (14 Nov):** a dwarf whose only drink is forbidden gets it let go, the player's forbid included (not with the gates armed or an enemy within 15 tiles).
- **Training for the keen in peaceful forts (14 Nov):** high Welfare allows a small training-only squad for civilians who badly want to fight, whatever the Militarism.
- **Raids by character (14 Nov; 22 Nov 00:51):** aggressive forts (high Militarism) may raid any reachable civ but keep their friends; the rest only retaliate or clear hostile sites nearby; very peaceful forts only clear wins close by. Every fort makes some initial contact with nearby towns and forts, then the AI decides how much (the Hermit hold only when the situation calls for it). On by default; the Rules/Army switches override (off = never).
- **Never sealed in (14 Nov):** the AI opens its gates by their levers; the fort must always reach the map edge unless a live danger holds it shut; a keeper stopping leaves the fort open.
- **Office holders (22 Nov 01:43):** a tiny fort lets an office holder double as messenger, replaced once a suitable free dwarf exists; any office holder is replaced when a far better-suited dwarf is available (0.105.67).
- **Unique forts, grown not stamped (29 Dec 16:16, 16:24):** "they can have similiar features but they should be unique and formed organically alongside the forts growing history and the slider positions", in all aspects of a fort; and even the same settings give "slightly different results" by the save's history and the overseer's "randomness", while forts "retain the same basic concepts". A design is a box of parts with reasons to choose, never one plan for all; lots are drawn only between answers about equally good, never on safety (`docs/defence-design.md`).
- **Spacing and Room size stay separate sliders (11 Nov):** Room size is how large rooms are; Spacing is how far apart they are.
- **Needs you.** When something missing in the game world blocks the AI (like the old "no civilian-alert burrow" warning), it shows a note on the Needs you tab. Only things the AI truly can't do go there.
- **Taste goes on the Rules tab.** Options like memorial pace are switches the player can change there. Example: one memorial per season is the default.
- **Workers by fort type (25 Dec 20:21):** at least 36% at work in a War-hold, up to 57% in a Garden fort, never under 30% (`docs/fort-types.md`); types must stay apart, a test checks it.
- **A type's rule may bend (27 Dec 13:34):** "when things like this need to bend the strict rules to make it work properly that is fine", the intent is "to make the forts feel different but it doesnt need to be totally strict": as little as the fort needs, no question each time (the Deep mine's field outside when no soil is in reach below stays on).
- **Ask the players early (25 Dec 19:13):** a problem that survives a second mend: forums, wiki, bug tracker, DFHack first (`docs/community.md`).
- **A guard in every fort.** Every fort of 15+ adults keeps at least 3 soldiers, whatever the Militarism slider or preset (2 Nov); since 0.115 two from 10 adults on.
- **Of the insane only the berserk are killed (23 Dec 21:39, changing 24 Nov 22:36).** "it sounds like he should just be killed": a citizen gone berserk is killed at once by every armed soldier in reach (`safety_berserk_kill`); melancholy, stark raving, catatonic and tantruming dwarves are never killed by any switch or rule.
- **Vampires (25 Dec 21:57):** sent away first; one who won't leave is walled in for good, alone, no job, no office, no soldiers at him: the one exception to "never sealed in".
- **A Merchant city sells its cut gems and precious goods (26 Dec 13:48),** however greedy, and buys none back; six cut gems stay for moods; Gem-mad forts keep theirs.
- **The raving mad (26 Dec 13:48):** a locked room with food and drink only "if that is what the community seems to think is the best solution": it isn't (they can't eat or drink; `docs/community.md`), so none is built; thirst and hunger are set back as before (`insane_water`).
- **Wood for practice bolts (25 Dec 21:53):** a military fort (Militarism 50+) may use more wood when it is plentiful (on over 120 logs, off under 60).
- **Four forts for now (23 Dec 23:12, his word, for the RAM):** A, B, C, F run (F and C had the most deaths on 5 Dec, A is the healthy one); D and E rest. `DF-AI\logs\forts-on.txt` holds the letters, read by "Start keepers" and the watchdog; without the file all six run.
- **Gates close late.** Only when danger is within 12 tiles, or coming and every citizen is inside. **Great beasts (26 Nov 20:32):** for a megabeast, titan or forgotten beast the gates shut when it arrives on the map (a bridge won't move under so large a creature). **Squads out fighting: the gates stay open behind them (24 Dec 17:32).**
- **Berserks, parleys, bad odds (24 Dec evening):** soldiers may be woken for a berserk dwarf; a parley: tell him what it wants, poor odds stay in and rest, good odds attack, never give an artifact away; a siege at bad odds: hold the gate until supplies or mood fail. **Whether squads go out is judged by the whole army outside, never by the 50 names a kill order holds (27 Dec 21:49, his yes; #28181).**
- **The siege test (25 Nov 21:30, 22:45):** a forced siege only through the Rules/Army switch "Invite a siege (test)", fort A (the warhold) approved; DF's own army event first, then, once a fort, a war party placed at the map edge if DF sends none.
- **Folders and GitHub (25 Nov 23:21):** standing permission for every chat to ask for the folders its work needs (log folder, `Documents\DF-AI`, `DF-AI-B`..`F`) and to attach `SpaceisbigSoft/DorfOverseer` with push access (memory `permission:df-folders-and-github`).
- **Engineering rules (26 Nov, from the plan review):** (1) no chattering: every on/off decision has separate on and off thresholds and a minimum hold, with a test; (2) anything that must answer within a game hour lives in a Lua watcher (as the fight watcher), not the day-paced planner; (3) an action that can fail part-way dry-runs every cell and books the refusal where the search reads it; (4) after a few rounds of building, a verification sweep before the next build; (5) each live death or loop becomes a test. (6) the cures live in the core once, not in each rule: one switch for on/off decisions (two thresholds, a minimum hold in real time and cycles, set-state not toggle), one attempt ledger, one owner per squad, lever, gate and burrow, one final gate for the "never" list (F2); (7) "seen" is an effect in the fort shown by a later report, not the bridge's ok; (8) speed is game ticks per real second; (9) a fact about the game from the wiki alone gets one live check before anything is built on it; (10) a round's order follows the death ledger.
- **Updates:** no DF or DFHack update during a soak; both Steam apps "Only update this game when I launch it"; no fort started through Steam; after any update selftest and the first reports first (more: the archive, 30 Nov 00:30).
- **Tokens (25 Nov 21:27, 22:04):** one game year of `--ai` on fort A approved ("i approve an entire year of AI token usage"), within the caps, through the subscription only (no API, no extra usage), **advice only** for now.
- **Who may enter the taverns (25 Dec 02:14):** private is the default (citizens only: questers, spies and weres come as visitors); a peaceful fort may be open; the Rules line "Taverns:" chooses private, private and one public, or open (`docs/controls.md`; one owner of the doors: `brain/planner_taverns.py`).
- **No idle bar (26 Nov 20:32):** idle is a reported number, no goal; the bar is dwarves distracted by unmet needs.
- **The agent writes rules offline (26 Nov 20:40, the player chose "Offline rule-writer").** The LLM proposes rule and number changes, each tested on forked saves before it is kept; the scripts keep running the fort. 14b-14c as live deciders (Director, Agent) are shelved; the strategist stays advice only.
- **A setting is judged on identical forts (26 Nov 20:32):** three with it, three without, one save, one preset, the reading rule written beforehand.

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
5. Commit the round to the GitHub repo (`SpaceisbigSoft/DorfOverseer`, public: no secrets, branch `main`: one commit per round, the version in its title, pushed), and at the end of a version save a zip of it (`git archive`) to `DF-AI\backups\code\DF-Overseer-<date>-<commit>.zip` on the PC.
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
| Claude Helper extension (DF part) | `project: "df"`: `start_here` opens a chat; `release` (version, head) delivers; `run_tests` with `branch`; `summary`, `keepers`, `fort_state`, `journal`, `probe` (read-only Lua) read the forts; `offload` through `run_command`; `handoff_sync` then `wrap_up` after a handoff edit. The full list: the standing instructions, point 6. Changes to the helper itself: `Claude Helper\Requests.md`. |
| Live report | `D:\SteamLibrary\steamapps\common\Dwarf Fortress\dfhack-config\ai-overseer\state.json` (the bridge writes each full report there; read only) |
| Game raws | `D:\SteamLibrary\steamapps\common\Dwarf Fortress\data\vanilla` (read only, for recipes and reactions) |
| Keeper log | `DF-AI\logs\unattended.log`; each fort's journal, memory copy, season report and states in `DF-AI\logs\forts\<fort>\` |
| This handoff | the project doc "DF AI Overseer Handoff", mirrored as `DF-AI\handoff.md` (and in the repo) |
| Code home | GitHub `SpaceisbigSoft/DF-Overseer`, renamed `SpaceisbigSoft/DorfOverseer` (the old address forwards) (**public**, the owner 1 Dec; `main`; first commit `ec4dab5`, 26 Oct 02:13: lua, brain, tests, docs, the handoff). Not in it: `.env`, `config.json`, `logs/`, `backups/`, `saves/`. The PC's `DF-AI` folder stays the copy the game runs; zips of the repo in `DF-AI\backups\code\` |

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

Each cycle the brain calls `dfhack-run ai-bridge <cmd>` (one JSON line; bulky data in files in `dfhack-config/ai-overseer`), turns the report into a digest, the planner proposes, limits and cooldowns are applied, and the chosen actions go back. Settings live in the save's persistent site data; the full report is read once a game day, the small pulse report in between; the AI's memory goes into the save (`ai-overseer/mem/...`) with a copy in `logs\forts\<fort>\`.

What each code file does: `docs/code-map.md` (the file table, moved out of this note at 0.105.64 for size; add new files there).

Design notes for each area are in `docs/` (building, military, culture, controls, testing, local-planner); `docs/setup-guide.md` sets up a fresh install; `docs/watch-in-game.md` is the in-game watch list.

## Files kept outside this note

In the local log folder (`C:\Users\skulr\Documents\Claude Project Creation Logs\Dorf AI Overseer`). Read them when a task needs them, without being asked; update them at the end of each version or milestone.

| File | What it holds | Read it when | Update it when |
| --- | --- | --- | --- |
| `DF AI Overseer Handoff Archive.md` | the full version-by-version notes with every live run, test and probe (the old "Where it stands"); old plans and reviews; every chat's old start notes; what moved and why | you need how something was found or decided, the details of a version, or what a live run showed | each version: the old start notes move in (newest first), with the version's long notes |
| `DF AI Overseer Gap Checklist.md` | **the 26 Nov audit of the plan and the foundation (first section: the death ledger, corrections, defence, sieges, the foundation round F) and the plan review (second section: Phase 11b, watchdogs, updates, the agent's guardrails, with the evidence)**; open gaps by phase (the Oct 23 holes, the addendum of game systems left out), the in-game check lists, known issues | planning a phase or step, picking what to build next, before phase 15's final tests | a gap is closed or found, an in-game check is seen, a new known issue |
| `DF AI Overseer Design Notes.md` | the brain design (who decides, weights, quirks, memory and learning), the milestone roadmap, the world-data and building designs, the phase 14 agent design, the water engineering roadmap | changing how the brain decides, remembers or builds; starting phase 13 or 14 | a design changes or a new one is agreed |

Inside the project folder: `DF-AI\docs\` (code-level design notes: building, military, culture, controls, testing, local-planner) and `DF-AI\logs\` (run logs, season reports, soak report).

## Starting the next step
**START HERE (29 Dec, 14:00). Night 4 is made: `Work\Start night 4.bat` (`next_night4_0119.py`; 13 jobs, 5.5 to 6.5 h, up to seven at once) with the newest `code-0.119-*.zip` in `Work`.** He was asked to start it 29 Dec, about 14:00: not seen started. The full suite on his PC, 29 Dec 13:50: all green (1,497 files). **The mines are settled: KEEP `metal_later_on`** (dwarves on 1 Granite 252: 38, 42, 54 with rooms and goods first; 33, 33, 34 without; all guards of `x-yearone.md` held: a forge by the first autumn, no fort lost, no citizen dead, drink never under 5 a head). While games play: no suite, `close_game`, restart or fort; offload is fine.

1. **Read night 4** (`after.txt` beside its page): `long-A` (does the alarm come down with the titan far off and go up in time; nobody dead of thirst; the killer stays in his cell), the armies' third pair (by ARMY_RULE: two of three with one sign and none against settle it), the new War-hold (`migrant_word` in its journal, population past 100), `short_siege` and `without_any_odds` (the shelter's food read right now), `cavern_fetch*_A` (then `caverns_far_rescue_on`, #28278), `brook_edge`.
2. **Mended 29 Dec, unplayed** (lanes n5, three outside readings; what each file does: `docs/code-map.md`, "0.119 n5"): a dwarf held by an endless meeting is let go from thirst 35,000, the timer set back at 50,000 (`safety_held_thirst_on`: a cheat, said each time; he asked for a safeguard for any dwarf dying of thirst); the killer held in his cell, fed and given drink there by hand (`cell_hold_on`); the alarm down while a great beast outside is far from every way it could harm, the gates shut, the game's own watch armed BEFORE it goes down (`alarm_shutin_on`; on old fort A's log 870 alarm days became 46 with the first version; stricter since, not replayed); the guard 15 steps behind its bridge, the bridge not raised under soldiers at grips (`gates_guard_back_on`), squads at the way in that has no gate (`siege_open_way_on`). On since its four scenes passed: `water_reserve_on`.
3. **Night 3 (29 Dec, 21 jobs on 80fe7eaa: 14 passed, 2 failed, 5 void; `Work\many-games\20261229-004222-many-0119`):** all five drill crashes recovered; `gate_beast`, `dry_gate`, `stair_trolls`, `reserve_beasts`, `beast_choke`, `works_step`, `works_forge_leak` passed; the War-hold's four years without a drought of migrants; long-A 13 dead (4 of thirst); armies: the second pair AGAINST the whole-army weighing (25 of its 91 dead ran onto their own rising bridge). A stuck merchant was lifted.
4. **Not mended:** (a) the year without migrants: wealth per head at the first home caravan fits 5 of 5 forts (1,388 and more: people came; 791 to 891: nobody), a guess; (b) messenger missions that never set out for weeks; (c) ghosts and the unburied; (d) soldiers on duty with no free time at all; (e) the War-hold stopped at 100 dwarves (a cap?); (f) one squad sent alone at raiders, and raiders coming home to a beast; (g) what unlocks the killer's door; (h) `water_shaft_spell_on` still off; (i) 48 % of the Monastery miss friends.
5. **May go on next:** `magma_forge_on` (its three scenes passed; ten tests and the ruler's lease of magma take it as off) and `works_step_on` (passed twice).
6. **`lane-feelings`:** may be joined: the trade probe answered without killing its game (#28201).
7. **Install on ONE fort first, B** (`docs/install-0118.md`, the why `docs/upgrade.md`; backup of the whole `save` AND the whole `logs` together; `forts-on.txt` = B; bump by `release_prep.py`), then A, C, F. Only after a good night and his yes. Once B plays for real, point the bench at the backup: the games copy `D:\DF-B\save\region4`.
8. Then `docs/unseen.md` in its order, long runs, the ruler's live night.
9. **The PC:** page file 12.8 GB on C: and on D: (#28300); the launcher's limits relaxed, seven games ran at once (#28373).

**The defence work, 29 Dec 16:33, his yes ("make sure to use Agy and Codex as much as possible"); in full `docs/defence-design.md`. Written by Codex, read and mended by Agy, joined by Claude, all pushed; NO full suite and no game yet:** `defence_fire_on` (on: the bolt throwers fire with every gate shut and nobody of ours outside), `gates_first_on` (3 or more invaders within 60 tiles: the gate shuts first; this changes "Gates close late" for armies), `gear_bolt_store_on` (a siege store of bolts), `culture_lots_on` (close calls of taste by seed and history), the scenes `open_lane` (test A) and `thrower_fire`. Next: once night 4 is over the full suite on `dev-0.119`, the zip into `Work`, then `Work\\Start night 5.bat` (`next_night5_0119.py`, 11 jobs, 3 to 5 h; it refuses an older zip). A Codex job that shows nothing for ten minutes hangs (#28437): `--timeout=600`, the same job to Agy.

**His next tasks, 29 Dec 16:59 (after the defence work):** (A) "give all the different "spaces" in the forts the same review/update as we did for defenses for each of the different fort types/styles, including hallway(s) and stairwell(s) structure": thinking and research with Codex and Gemini, two rounds, a design doc with pictures, as `docs/defence-design.md`; (B) "make sure that when the sliders mix and match between for styles the actual fort style follows the mix not just one or the other": a fort between two types is to be a blend, tested on mixed sliders.

**His word, 29 Dec 11:29: Codex and Gemini as much as possible, to save Claude tokens.** So: Codex reviews and writes exact edits, Gemini the second opinion, Claude joins, checks and tests (today: 17 + 9 findings of Codex, one of them no fault; Gemini 6 more or the same).

**Built the evening of 28 Dec, played in night 3:** the archive, 28 Dec 21:30 and 29 Dec; reports `reports-0.119-evening.tgz`, `reports-0.119-night.tgz`.

**True and not mended:** why a messenger waits past day 14 and why guildhall petitions come 85 to 102 times (new readings `ctl`, `squad`, `acts`, `members`); a fort with fewer than 3 soldiers in a squad never goes out; an old stair opened again can't be closed twice; a guard on the way to his gate is judged by where he stands; one guard walked 113 tiles alone (groups 9, rule not found); 80 of 95 War-hold adults miss friends; `unload_depot` 20 days for 434 goods; the longest calls and `shelter_plan`. Files near the size limit: ai-gates-watch (214 bytes left), ai-trade (428), ai-defence-works, ai-scenario-scenes, ai-threats-seal. From before: with squads out for want of food civilians could die of thirst; `gates_call_soldier_on` can call unarmed men; `many_games.py` and `watch_tests.py`: the archive, 28 Dec 01:05.

**Reports, read the lane's before touching its files:** `Work\plan-0.118\reports-0.119*.tgz` (four), `reports-0.118*.tgz`; older: `Work\plan-0.117` to `-0.110`. Evidence packed: `night28.tgz`, `evening28.tgz`, `evening28b.tgz` there.

**Off as shipped (built, tested on drawn maps only):**

| Switch | Before it goes on |
| --- | --- |
| `defence_refuge_on`, `defence_line_on` | the 0.116 game's part 2 (B has no place for a line: another save) |
| `caverns_far_rescue_on` (fetches the lost out of the caverns) | on after the scenes `cavern_fetch*` (his yes, #28278) unless they show it: with the two-hatch lock both hatches destroyed shut in whoever is inside; if the second breaks while the door is open, something may get through for a moment |
| `gates_call_soldier_on` (next build) | keep unarmed men out of it, then `shut_out` |
| `gates_call_back_on`, `seal_round_on`, `memory_close_on` (0.115), `water_swim_hold_on` (0.116) | `docs/unseen.md` |
| `caverns_cut_on`, `lurkers_no_civ_on`, `lone_builder_on`, `beast_waves_on` (0.113) | `long` on B's copy; `vampire` with and without; `long`; never yet staged |
| `defence_siegeway_on`, `defence_fire_on`, `gates_tree_stair_on`, `caverns_lost_on`, `upgrade_ease_copies_on` (0.114) | `docs/unseen.md` |
| `water_brook_on`, `moat_banks_on` | scenes `works_*` |
| `magma_forge_on`, `magma_pit_on` (the old one-pit shop: Claude shut it off) | forge: all three scenes passed, START HERE 5 |
| `caverns_choke_on`, `drop_on`, `caverns_apart_on` | `beast_choke`, `beast_drop`; rock parting beasts seen once |
| `army_round_on` is ON: its third pair is START HERE 1 | |
| `pump_stack_on`, `dryland_small_on` | `works_pump`, `works_power`; a small fort without open water |
| `grandplan_on`, `mist_on`, `bees_on`, `cartline_on`, `orders_turns_work_on` | a `long` run |
| `gear_life_share_on`, `gear_life_clothes_on` | fort B's copy, 14 days: in `soldiers.doing` idle falls, work rises |
| `tradefeel_home_envoy_on` (an envoy to our own halls) | whether DF offers it is unknown |
| `water_shaft_spell_on` (a cavern well opened two days for a thirsty patient, a beast 65+ tiles off) | a scene of its own |
| `ruler_mode` | his yes (tokens) |

**Decided 27 Dec 23:25** (#28210, #28211; `lastout_on`, `metal_later_on`, an unhappy fort shut to newcomers): the archive, 28 Dec 21:30.

**Decided 28 Dec 14:55:** (1) "yes walling stairs is fine" (#28247): the old stair is closed for good once two other gates with bridges stand (`stair_wall_on`; `x-stair.md`, `g-works.md`); (2) squads at the gate: "wait for 1.25" (#28248; `parley_go_ratio`; other bars on purpose: `x-army.md`).

**His decisions of 28 Dec 19:33, built the same evening, unplayed (`reports-0.119-late.tgz`, read by Codex and Gemini twice):** (1) shelter short, thirst deaths or mood bad in a siege: all armed squads out at any odds, not called back for losses (#28277; `all_out_any_odds_on`, `odds.md`); (2) `caverns_far_rescue_on` on once `cavern_fetch*` have been played (#28278): still off; (3) a wagon on a gate's bridge or coming over it holds it until an enemy is within 12 tiles, a day each at most, never with a great beast about (#28279; `wagon.md`); (4) the well shafts' hatches are locked for the cavern way's last tile and let go after: no rule ever locked one (#28280; `caverns_breach_lids_on`, `hatch.md`; that DF takes a lock on a lever's hatch is a guess); (5) War-holds not nearer to goblins (#28281). With them: a broken gate no longer reads as "nobody inside" for the AI and the bench.

**Open for the owner:** (0b) the AI accepts a noble title by itself (`mandates_on`): tell us if you would rather decide; (2) should the public tavern stay shut in a fort that keeps to itself (Outsiders at -50 or lower)? Now the Rules line wins; (3) three embark saves by hand (brook and sand, volcano, goblins near); (4) tokens for the ruler's first live night: allowed 25 Dec 16:28 (150,000 in any 20 hours); (5) `docs/sliders-hollow.md`: slider merges (Spacing and Room size stay apart); (6) the watchdog, not before a night on a copy went well; (7) memory claims of all projects wait for `/confirmall`, among them #28181 (the whole army); (8) the Google Drive backup is three weeks old; (9) from s-hands: a bench crew only from 14 hands on, he may want it for smaller forts; (10) trade caps of 4,500 and 8,000 a deal hold rich forts back (t-trade): his numbers. New: (11) should halting the AI take its own ticks off a mission it is just filling (now they stay, a smaller party could march)? (12) War-hold and Monastery now differ in 5 things at the first winter, not 6: the test was loosened for it; (13) known artifact plotters among the guests are watched, never sent away; (14) a status page of the test games, no Claude needed (#28301).

**Known and left:** the archive, 27 Dec 23:15 and 28 Dec 19:35, 21:30.

**Leftovers, for his OK (older: the archive, 26 and 28 Dec):** new on 28 Dec: `w132` to `w137` with `-agy` and .tgz, `night28.tgz`, `evening28.tgz`, `evening28b.tgz` (238 MB, once the games are read), `after_games_0118 before 28 Dec 1230.py.bak`, `night3\next_night_0119 before 28 Dec 2030.py.bak`; places 5 to 7 (`D:\DF-Bench5` to `7`, 8 GB each) stay.

**Outside readers get whole files of one theme with what goes wrong in play (#28166),** under 380,000 characters, at most `--par=6`; before a long game they and the agents trace its scenes WHOLE, launcher to verdict (#28094).

**CPU-heavy work goes to his PC (#27841, said again #28162), not the 2-core cloud:** one suite at a time, by the main chat only (START HERE 1); agents run their own new test and at most ten near files in the cloud. Never beside a running game or fort.

**Offload:** Claude Helper `run_command` `offload` with `--model=auto:<task>` picks the model since 1.5 (memory #24287); **Codex works again (his word, 25 Dec 20:15):** let Gemini read first, mend, then Codex with "find what that reader missed" (#28034: about 65 of 70 real). Codex gets only .py, .md and .txt files (rename .lua and .diff), under 400,000 characters a job. Check Gemini's findings against the callers: about 1 in 4 is wrong (#27984). **Gemini needs a line `Files: ...` in prompt.md, or it answers empty with status ok; `auto:code-review` goes to Codex, so name `--backend=agy` for it (#28199).**

**How a chat works now (in full, with the test and planner traps: the archive, 27 Dec 23:15):** builders in their own worktrees, one per theme (scratch only in `/tmp/<lane>/`, #28035; new work as a feature file: `docs/code-map.md`), briefed with one open question from play; the main chat merges on one branch, runs near tests, then the full suite on his PC; reds go back to the lane that knows the code; an old red test is first judged "fault or meant change"; `tools/replay_states.py` old against new code at every big merge; new config keys: re-pin `test_r7_d6`; last a cross-check of the joined whole by topic. Tools: `tools/merge_up.py --merge`, `tools/release_prep.py`, `tools/replay_answers.py`. Then squash to `main`, push, **`release`** (version, head). Every release needs the keepers restarted (S then R); Lua reloads itself. Forts are read with `keepers`, `summary`, `fort_state`, `journal`, `probe`. The siege test: `DF-AI\logs\rules-request.json` `{"rules": {"invite_siege": true}}`, only with the player's yes. After each handoff edit: the project, the log folder, `DF-AI\handoff.md`, the repo, then `handoff_sync` and `wrap_up`.

**Restarting one fort fresh:** Claude Helper `fresh_fort`: stop its keeper (`keepers` `action: stop`), `close_game`, `fresh_fort` preview, then `apply` with its `expect`; start the keeper with `--preset`. The rest: the archive.

## Changelog
One line per version, newest first. Older rows: the archive (search the version number). "In game" = seen working live; "built" = tested, not yet seen.

| Version | Date | What changed | Status |
| --- | --- | --- | --- |
| 0.119 | Dec 28 | What the night of 28 Dec showed, 26 lanes; the evening's 13 (beasts at the gate, squads in the field, the old stair walled, a way to new rock), two outside reviews mended; his five answers of 19:33 | `dev-0.119`: 80935ea4 and 80fe7eaa played; the mends of 29 Dec built, for night 4 |
| 0.118 | Dec 26-27 | All that was left of the release plan's packages; the rest: the archive | `dev-0.118` (6de5493b): played: all six types two years, three of them four, eight armies; not installed |
