# DF AI Overseer: Handoff

27 Dec 2026 (18:00), 0.118 plays its games, several side by side · @Scott · the one doc to carry between chats: what this is, the plan, how to work, where things live and where to start. History and long lists live in local files (see "Files kept outside this note").

## Standing instructions

Every chat follows the project doc **"DF AI Overseer Standing Instructions"**: read this handoff first and follow its plan and working rules; ask for access to the local log folder at the start (or ask for the files a task needs); read the local files when a task needs them; at the end of every version or milestone, update the changelog, the plan, the start notes, the local files, save this handoff back to the project and send it. Keep this note small: history goes to the archive file.

## What this is
The AI Overseer runs a Dwarf Fortress fort through DFHack while the player watches. A Python brain reads the fort through a Lua bridge, plans with a free local planner (and an optional AI strategist that spends tokens), and acts in the game. The player steers it with sliders, a Rules tab and a Needs you tab in the in-game window. It's for the player's own use only.

**AI module work (Phase 14.3, 14a-14d) has its own note: `handoff-ai.md` (project doc "DF AI Overseer AI Module Handoff"), rewritten 29 Nov for the offline rule-writer; read it with this one.**

**Where it stands (27 Dec, 18:00):** **0.109.3 is installed in all six folders** and has never run in a real fort. On the bench (copies of fort B): 0.110 two games, 0.111, 0.112, 0.114 and 0.115 one each; **0.116 (the eighth), 0.117 (the ninth) and 0.118 (the night of 27 Dec) one each; since 26 Dec 21:20 up to four games side by side. What is next: START HERE.** The real forts last ran the night of 24 Dec on 0.109.0.

**The PC:** the blue screen of 23 Dec 03:42 came seconds after a 28-worker suite was started on top of six games. Undervolt since then -0.160 V (RAM 7000), not proven stable; his words: "will be dealt with later" (30 Nov): don't press it.

**The branches:** **`main` = 0.109.3 (6b0f949a).** `dev-0.110` to `dev-0.116`: the builds before (0.113 never played alone); **`tonight-0.116` (54e7d10b) = what the eighth game played: 0.116 with its scenes, judging and launcher mended, the AI itself unchanged; `dev-0.117` = the ninth game's code, `dev-0.118` = the newest.** All pushed. (The version mark still says 0.110.0: bump at release.) Off as shipped: the list `TRIAL` in `brain/switches_off.py`, each row explained in `docs/unseen.md`. One fort's own: config.json `"switches_off"` and `"switches_on"`, then its keeper restarted.

## Current plan and checklist

**The order of work is the "DF AI Overseer Release Plan"** (project doc, log folder, `docs/release-plan.md`): 80 packages in releases 0.110 to 0.120, each with sub-tasks and a milestone a log can show. **The owner, 24 Dec 22:24-22:56:** no small steps, nothing retested for hours, no talk of 1.0 before everything works, **all tracks built at once and many things tested in one night**. **27 Dec: builds 0.110 to 0.118 stand; the games of 26-27 Dec played 0.116, 0.117 and 0.118. The owner, 25 Dec 16:28: tokens are fine for the ruler's first live night, but develop on first; the night test comes later.** His PC is free any night. Yes to: a floor of workers (45% on 24 Dec; since 25 Dec 20:21 by fort type, below); the night queue starts and closes games by itself; the watchdog. The phase list below is history and detail.

The road to completion: each phase a few rounds, each checked against the live keeper log; what can lose the fort first, the agent last. Open gaps per phase: the Gap Checklist file. **The full text of every phase below (dates, the history of each decision, what each round built): the archive, "Moved out 22 Nov 2026 (12:00)"; read it before changing a phase.** The 26 Nov audit notes on phases 11-13e: the Gap Checklist, and the archive 30 Nov 00:30. Order (agreed 21 Nov 11:20, the audit): survival before features; then make built things run; then the agent. 

- [ ] **THE MASSIVE UPDATE (23 Dec, his "yes start"; the full plan: `DF AI Overseer Massive Update Plan 2026-12-23.md`).** Every part has an off switch `<name>_on`.
  - [x] 0.106 stop the dying, 0.107 grow, 0.108 watch and explore: built and in 0.108.1.
  - [x] 0.109.0 the ruler (off), stair, depot, renewal, bait, styles; 0.109.1 from the night; 0.109.3 installed; 0.109.4 built. The studies of the owner's forts: `docs/study-*.md` (ideas only, never copies).
- [ ] **The token AI, "the ruler" (23 Dec 19:01; the project doc "DF AI Overseer Token AI Plan", merged from blind plans by Codex, Gemini and Claude).** The LLM picks undertakings from a menu the code makes; survival and defence stay with the rules. `ruler_mode` off (default) / scripted / frozen / live, its own process, the subscription only.
- [ ] **The reset round (30 Nov):** what is left: the archive, 24 Dec 23:30.
- [ ] **The suggestion inbox (in full: the archive, 24 Dec 18:41).** The free detector runs hourly beside the status (`DF-AI\logs\suggest-inbox`); since 0.109.2 it closes stale entries. The token AI's suggestions (`rule_writer.py`, the player's token switch): after the A/A run.
- [ ] **The foundation round F (built 27 Nov):** what is left: the archive, 24 Dec 23:30, and the Gap Checklist.
- [ ] **The improvement plan (14 Nov; Gap Checklist):** R1-R2b, layout option B built; later: minecarts, beekeeping, dyes and ceramics, a zoo, toys.
- [ ] **Phase 11 - Combat, enemies on.** The "fight back" brief built (0.105.45): threats judged against the squads, hunts when clearly beatable, kill zones, the civilians' shelter, the stuck sweep; E's stuck hatch (0.105.32). Exit: the fort survives a siege on its own and the per-gate records fill in.
- [ ] **Phase 11b - The Siege Update.** Exit: a real DF siege with diggers or engineers survived, a breach detected and answered. **24 Dec: the first real sieges, on the bench** (DF's own army of ~50 from 36 tiles; held, 41-47 killed, 0-2 lost); a breach of three goblins, dead in 96 ticks; one army came for a parley. `docs/sieges.md`. In full: the archive, 24 Dec 18:41.
- [ ] **Phase 12 - A fort that lasts.** Built (1 Nov); left: seen in game. Exit: a multi-year soak with stable FPS, unhappy under 10%. Open: **12i tantrum spirals**, the library, 12n training and friends, bridge timeouts. In full: the archive, 24 Dec 18:41.
- [ ] **Phase 12b - The world outside.** Exit: good relations with the neighbours for years, every petition answered. Open: liaison meetings from a real one; agreements and requested goods. In full: the archive, 24 Dec 18:41.
- [ ] **Phase 13 - Water and industry.** W3-W7 (cistern, moat, irrigation, pumps, power) and the magma works built, most never run. Exit: each work built once on a real map, its emergency gate shown to work. In full: the archive, 24 Dec 18:41.
- [ ] **Phase 13b - Offence and the world map.** Seen in the night of 24 Dec: first contact in 4 of 4 forts, 55 pillage missions out and back. Left: rescues and artifacts; 53.13's messenger goals. In full: the archive, 24 Dec 18:41.
- [ ] **Phase 13c - Code health.** Done in code; what is left: the archive, 24 Dec 23:30.
- [x] **Phase 13d - The camera director** (0.104.88-0.104.93; hand checks in the Gap Checklist).
- [ ] **Phase 13e - Performance.** The perf section, batch, shared walks, world cleanup (0.105.39). Exit: a multi-year soak within ~20% of the first year's FPS at the same population, the AI's own share measured and small. New: units per fort (citizens, visitors, animals) in `perf.jsonl` (units' turns are most of DF's cost: the lever is head-count; C first).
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
- **Spacing and Room size stay separate sliders (11 Nov):** Room size is how large rooms are; Spacing is how far apart they are.
- **Needs you.** When something missing in the game world blocks the AI (like the old "no civilian-alert burrow" warning), it shows a note on the Needs you tab. Only things the AI truly can't do go there.
- **Taste goes on the Rules tab.** Options like memorial pace are switches the player can change there. Example: one memorial per season is the default.
- **Workers by fort type (25 Dec 20:21, changing the flat 45% of 24 Dec):** "if rules need to be adjusted i'll allow it, we just need to make sure the fort types stay differentiated". 0.114: at least 36% at work in a War-hold, up to 57% in a Garden fort, never under 30% (`docs/fort-types.md`); a test fails if two types come out nearly alike.
- **A type's rule may bend (27 Dec 13:34):** "when things like this need to bend the strict rules to make it work properly that is fine", the intent is "to make the forts feel different but it doesnt need to be totally strict": as little as the fort needs, no question each time (the Deep mine's field outside when no soil is in reach below stays on).
- **Ask the players early (25 Dec 19:13):** when a game problem survives a second mend, search forums, wiki, bug tracker and DFHack first (`docs/community.md` holds the first round).
- **A guard in every fort.** Every fort of 15+ adults keeps at least 3 soldiers, whatever the Militarism slider or preset (2 Nov); since 0.115 two from 10 adults on.
- **Of the insane only the berserk are killed (23 Dec 21:39, changing 24 Nov 22:36).** "it sounds like he should just be killed": a citizen gone berserk is killed at once by every armed soldier in reach (`safety_berserk_kill`); melancholy, stark raving, catatonic and tantruming dwarves are never killed by any switch or rule.
- **Vampires (25 Dec 21:57):** sent away first; one who won't leave is walled in for good, alone, no job, no office, no soldiers at him: the one exception to "never sealed in".
- **A Merchant city sells its cut gems and precious goods (26 Dec 13:48),** however greedy, and buys none back; six cut gems stay for moods; Gem-mad forts keep theirs.
- **The raving mad (26 Dec 13:48):** a locked room with food and drink only "if that is what the community seems to think is the best solution": it isn't (they can't eat or drink; `docs/community.md`), so none is built; thirst and hunger are set back as before (`insane_water`).
- **Wood for practice bolts (25 Dec 21:53):** a military fort (Militarism 50+) may use more wood when it is plentiful (on over 120 logs, off under 60).
- **Four forts for now (23 Dec 23:12, his word, for the RAM):** A, B, C, F run (F and C had the most deaths on 5 Dec, A is the healthy one); D and E rest. `DF-AI\logs\forts-on.txt` holds the letters, read by "Start keepers" and the watchdog; without the file all six run.
- **Gates close late.** Only when danger is within 12 tiles, or coming and every citizen is inside. **Great beasts (26 Nov 20:32):** for a megabeast, titan or forgotten beast the gates shut when it arrives on the map (a bridge won't move under so large a creature). **Squads out fighting: the gates stay open behind them (24 Dec 17:32).**
- **Berserks, parleys, bad odds (24 Dec evening):** soldiers may be woken for a berserk dwarf; a parley: tell him what it wants, poor odds stay in and rest, good odds attack, never give an artifact away; a siege at bad odds: hold the gate until supplies or mood fail.
- **The siege test (25 Nov 21:30, 22:45):** a forced siege only through the Rules/Army switch "Invite a siege (test)", fort A (the warhold) approved; DF's own army event first, then, once a fort, a war party placed at the map edge if DF sends none.
- **Folders and GitHub (25 Nov 23:21):** standing permission for every chat to ask for the folders its work needs (log folder, `Documents\DF-AI`, `DF-AI-B`..`F`) and to attach `SpaceisbigSoft/DorfOverseer` with push access (memory `permission:df-folders-and-github`).
- **Engineering rules (26 Nov, from the plan review):** (1) no chattering: every on/off decision has separate on and off thresholds and a minimum hold, with a test; (2) anything that must answer within a game hour lives in a Lua watcher (as the fight watcher), not the day-paced planner; (3) an action that can fail part-way dry-runs every cell and books the refusal where the search reads it; (4) after a few rounds of building, a verification sweep before the next build; (5) each live death or loop becomes a test. (6) the cures live in the core once, not in each rule: one switch for on/off decisions (two thresholds, a minimum hold in real time and cycles, set-state not toggle), one attempt ledger, one owner per squad, lever, gate and burrow, one final gate for the "never" list (F2); (7) "seen" is an effect in the fort shown by a later report, not the bridge's ok; (8) speed is game ticks per real second; (9) a fact about the game from the wiki alone gets one live check before anything is built on it; (10) a round's order follows the death ledger.
- **Updates:** no DF or DFHack update during a soak; both Steam apps "Only update this game when I launch it"; no fort started through Steam; after any update selftest and the first reports first (more: the archive, 30 Nov 00:30).
- **Tokens (25 Nov 21:27, 22:04):** one game year of `--ai` on fort A approved ("i approve an entire year of AI token usage"), within the caps, through the subscription only (no API, no extra usage), **advice only** for now.
- **Who may enter the taverns (25 Dec 02:14):** private is the default (citizens only: questers, spies and weres come as visitors); a peaceful fort may be open; the Rules line "Taverns:" chooses private, private and one public, or open (`docs/controls.md`; one owner of the doors: `brain/planner_taverns.py`).
- **No idle bar (26 Nov 20:32):** idle is a reported number, no goal; the bar is dwarves distracted by unmet needs.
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
| Claude Helper extension (DF part) | Claude Helper 0.2.18+ (`project: "df"`): **`start_here`** (`chat`) opens every chat; **`release`** (version, head) delivers; `run_tests` (`name`, `tar_md5`; a `run-<name>.tar` in `_stage\testrunner\inbox-ext`), `install`/`verify` (the manual way), `summary` (the forts' digest), `keepers`, `fort_state` (a JSON path into a fort's live state.json, UTF-8), `journal` (filters), `probe` (`source` = read-only Lua inline), `job_result` (`id`), `edit_file` (`tools:digest.py`, `Documents\start-keepers.ps1`), `handoff_sync` then `wrap_up` after a handoff edit, `git` pull (`expect`), `status`, `running`, `tidy`. Waits are `wait_s` (~70 s at most). Drop files into `inbox-ext` (never `inbox`), the .json last. Changes to the helper itself: `Claude Helper\Requests.md`; the runner's own Python (`_stage\testrunner`) is the DF chat's. |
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
**START HERE (27 Dec, 18:00): the games of `Work\Start the next games.bat` (0.118 at b484f1a2) play since 16:37, 18 jobs, up to four side by side, until about 20:00** (a first go, 13:42 to 16:19, was stopped for a restart of the PC; the .bat plays only what is not finished, so after a stop start it again). Results: `Work\many-games\20261227-134241-many-0118` and `-163713-` (`many.log`, a folder a job, `game-read.txt`); the runs' logs in `Documents\DFBench-0.110` (place 1) and `DFBench-2` to `-4` (ask for the folders), a crash's trace in the run's `game-crash` folder. He writes "next games done". While tests run: no `close_game`, no fort started, no suite on his PC; offload is fine (#28101).

**Read already, and mended in `dev-0.118` (de52cc3f, newer than what plays):** War-hold and Garden fort two years PASS, the chooser of two caravans was clicked and both traded (the crash is cured); thrower, archers (10.9 points a man a day in training), the pump, seal_round, cavern_lost, tree_stair, beast_inside, cavern_open PASS; armies 683 killed for 41 of ours (the brain saw only 50 of 160: mended); a beast does go for living prey but took dwarves and other animals first (scenes now alone with the bait); `works_moat*` can't be placed on fort B (another save: fort C); cistern_brook's fail was the scene's own error; beast_choke and beast_drop mended, not played again. **Still to read: Deep mine and Merchant city two years, reserve_beasts, works_power and the works after it.** The next round needs a new `code-0.118-*.zip` of `dev-0.118` in `Work` and a list of what was mended: beast_bait, beast_prey, beast_drop, beast_choke, cistern_brook, armies, a War-hold's two years.

1. **Read them** (`python tools\read_game.py`, from `dev-0.118`), an agent on each failure, mend into `dev-0.118`, then Codex and Gemini on the mends (`/tmp/packs.py` of the chat: topic packs; one mender a topic: #28108).
2. **What the games of 26-27 Dec showed** (each lane's report: `Work\plan-0.118\reports-0.118.tgz`, `rep118/g-*`, `h-*`, `i-*`, `o2-*`):
   - *Eighth (0.116):* six dangers, War-hold, Deep mine, Garden fort, Monastery PASS; Merchant city late beds; Hermit hold two dead of thirst, no field (cured in 0.118).
   - *Ninth (0.117, 15 jobs):* the water reserve (three scenes) and obsidian goods PASS; levers' jobs lay untaken for weeks (mended: first), beasts don't come for furniture or hidden animals (new: living bait in sight), six scenes found no place on B (searches mended).
   - *The night (0.118, nine jobs):* Hermit hold and Monastery two years PASS (42 and 53 dwarves), Merchant city PASS; Deep mine drink 0.4 (no field in two years; mended: a field under the sky as the last way); five goblin armies 503 killed for 8 soldiers; **War-hold and Garden fort: the game crashed on `trade_deal` with two caravans at the depot, our own read of freed goods (#28115; traces confirm). 0.109.3 has the same fault: the forts stay off or get this first (`live_mer`, f94754c1).**
3. **0.118 before a release:** the full cloud suite of 808b5883 is through (1,288 files passed; eight red, all snapshots of one meant change, renewed), the next games read, then `release` (bump the version), one fort alone for ten minutes, then the others; `docs/upgrade.md`; `ai-bridge modules` once; `python brain\setup_check.py`. `docs/plan-state-0118.md`: the 80 packages against code and logs (26 Dec; the games since are not in it).
4. Then `docs/unseen.md` in its order, the night (`docs/night-check.md`), long runs, the ruler's live night. `run_tests` `branch` on his PC only when he says it is free.

**What 0.117 holds:** the cistern search reads 0.9 instead of 52.6 million tiles (it halved the game's speed for 10 to 12 days in both long refuge runs); 22 of the 25 dead of 24 Dec closed on replay, glass moods partly (glassmakers drafted first), silk open; quarry bushes threshed, more kinds of drink; no more forge orders than fuel; halls dug to the end after smoothing; each type's own work earlier; bone bolts; a noble's bans remembered; paper; the jump from 0.109.3 and the way back proven by replay for A, B, C, F (D, E unread: `docs/upgrade.md`); the ruler's cap holds for real calls; the night queue mended (**before 0.117 its recovery could close a game it had not started: don't use the old one**), plan `docs/night-plan-0117.json`; cavern, water and works scenes ready. The inbox: 204 of 215 entries stale (`docs/inbox-triage-0117.md`; to close them on the PC: `python brain/suggest_inbox.py marks docs/inbox-marks-0117.json --inbox <dir>`).

**Reports, read the lane's before touching its files:** `Work\plan-0.117\reports-0.117.tgz` (lanes, joined checks, briefs, both outside readers), `Work\plan-0.116\reports-0.116.tgz`, `-0.115`, `-0.114` (and `-mends`), `-0.113`; older: `Work\plan-0.112`, `-0.111`, `-0.110`.

**Off as shipped (built, tested on drawn maps only):**

| Switch | Before it goes on |
| --- | --- |
| `defence_refuge_on`, `defence_line_on` | the 0.116 game's part 2 (B has no place for a line: another save) |
| `caverns_far_rescue_on` (0.115: fetches the lost out of the caverns) | **ask him first**: a destroyed hatch traps whoever is in the lock |
| `gates_call_back_on`, `seal_round_on`, `memory_close_on` (0.115), `water_swim_hold_on` (0.116) | `docs/unseen.md` |
| `caverns_cut_on`, `lurkers_no_civ_on`, `lone_builder_on`, `beast_waves_on` (0.113) | `long` on B's copy; `vampire` with and without; `long`; never yet staged |
| `defence_siegeway_on`, `defence_fire_on`, `gates_tree_stair_on`, `caverns_lost_on`, `upgrade_ease_copies_on` (0.114) | `docs/unseen.md` |
| `water_reserve_on`, `water_brook_on`, `works_step_on`, `moat_banks_on` | scenes `reserve*`, `works_*` |
| `magma_forge_on`, `magma_pit_on` (the old one-pit shop: Claude shut it off) | scene `works_forge` |
| `caverns_choke_on`, `drop_on`, `caverns_apart_on` | `beast_choke`, `beast_drop`; rock parting beasts seen once |
| `pump_stack_on`, `dryland_small_on` | `works_pump`, `works_power`; a small fort without open water |
| `grandplan_on`, `mist_on`, `bees_on`, `cartline_on`, `orders_turns_work_on` | a `long` run |
| `gear_life_share_on`, `gear_life_clothes_on` | fort B's copy, 14 days: in `soldiers.doing` idle falls, work rises |
| `ruler_mode` | his yes (tokens) |

Irrigation and the moat stay on by the player's Rules, as before; new: a watcher shuts the gate of a leaking work (`works_watch_on`).

**Open for the owner:** (0b) the AI accepts a noble title by itself (`mandates_on`): tell us if you would rather decide; (1) answered 27 Dec; (2) should the public tavern stay shut in a fort that keeps to itself (Outsiders at -50 or lower)? Now the Rules line wins; (3) three embark saves by hand (brook and sand, volcano, goblins near); (4) tokens for the ruler's first live night: allowed 25 Dec 16:28 (150,000 in any 20 hours); (5) `docs/sliders-hollow.md`: slider merges (Spacing and Room size stay apart); (6) the watchdog, not before a night on a copy went well; (7) 79 memory claims of all projects wait for `/confirmall`; the two of this chat (vampires #28058, wood #28056) for his approval of request c36bd7365a5d (asked 26 Dec 14:00; if it ran out, ask again); (8) the Google Drive backup is three weeks old.

**Known and left:** an elected or inherited office stays with a walled-in vampire (DF's own); the other five fort types were played for one year only (26 Dec), War-holds alone longer; six forts want about 32 GB free, about 27 were: four fit; titans get the whole army; forts under about 17 adults with 3-4 soldiers can't relieve a miserable captain (the floor of workers); the cause of 42 drinks gone from the refuge in a day and of DF's own "no empty barrel" is not proven (both measured now); the old strategist goes after the ruler's first live night (`docs/clear-out-plan.md`).

**Leftovers, for his OK (the list: the archive, 26 Dec 16:00):** old review folders and packs in `Work\plan-0.111` to `plan-0.117`, the zips `code-0.110-*` to `code-0.115-*` and the first two of 0.116 (all on GitHub), "AI Run ..." save copies in `D:\DF-Bench` (`scenario_bench.py clean`).

**Offload idea for him to pick (#28085):** the bench launcher itself writes the one-page reading and one evidence pack when a game ends (the ninth's launcher writes the reading; the pack is open).

**Before a long game (#28094):** agents and both outside readers trace its scenes WHOLE, launcher to verdict, against the last game's logs: it found what three readings of the diff had missed.

**CPU-heavy work goes to his PC (#27841), not the 2-core cloud:** one suite at a time, by the main chat only (START HERE 1); agents run filtered tests (`args`) on `t-<name>` branches. Never beside running forts.

**Offload:** Claude Helper `run_command` `offload` with `--model=auto:<task>` picks the model since 1.5 (memory #24287); **Codex works again (his word, 25 Dec 20:15):** let Gemini read first, mend, then Codex with "find what that reader missed" (#28034: about 65 of 70 real). Codex gets only .py, .md and .txt files (rename .lua and .diff), under 400,000 characters a job. Check Gemini's findings against the callers: about 1 in 4 is wrong (#27984).

`DWARF_SIZE` 60000 is on the wrong scale on purpose (a calibration test says why).

**How a chat works now:** builders in their own copies, one per group, in parallel (scratch only in `/tmp/<lane>/`, #28035; new work as a feature file: `docs/code-map.md` first row of 0.106); the replay gate (`tools/replay_states.py`) at every merge; an outside review (Gemini, then Codex) of each part, the merged whole by topic, then the mends; `tools/merge_up.py --merge` joins branches, lists, pins and marks, `tools/release_prep.py` sets a version; `tools/replay_answers.py` finds rules that ask for ever; an old red test is first judged "fault or meant change"; named tests in the cloud (`pip install lupa --break-system-packages` runs the Lua tests there too; `texluac -p` compiles Lua); merge on `merge<version>` (bump the quoted version, single and double quotes, in `lua/*.lua`, `lua/gui/*.lua`, `tests/test_bridge_memory.py`, `brain/expected_bridge.py`; re-pin `test_r7_d5`/`d6`/`d4` when several builders touched them: run the test, take its `got`), **push the branch and `run_tests` `branch`** , then `record: true` with a `name` for the snapshots that move (take them from `results\rec\<name>\`, CR stripped); old Lua tests' fakes have no `plotinfo`, no `isDead`: new unit reads must fail open there; then squash to `main` (the version in the title, the trailers), push, **`release`** (version, head; base remembered). Every release needs the keepers restarted (S then R) since 0.105.135 (the bridge version check stops planning on a mismatch); Lua reloads itself. A planner test whose state has no `wall_time` runs in zero real time: the Switch's hold blocks reversals (give the later state `wall_time` + 3600). `planner_core`, `planner` and `overseer` pin their names (`test_r7_d1`-`d3`): new modules are imported inside functions or pinned; helpers like `_int`, `_d`, `_num` come from `util` (`test_r6_c2`). Read the forts with `keepers`, `summary` (`deaths`: citizens only), `fort_state`, `journal` (`older: 5` reaches the night), `probe` (read-only Lua `source`). The siege test: `DF-AI\logs\rules-request.json` `{"rules": {"invite_siege": true}}`, only with the player's yes. After each handoff edit: the project, the log folder, `DF-AI\handoff.md`, the repo, then `handoff_sync` and `wrap_up` (don't run the copy and the write in the same parallel batch).

**Restarting one fort fresh:** Claude Helper `fresh_fort`: stop its keeper (`keepers` `action: stop`), `close_game`, `fresh_fort` preview, then `apply` with its `expect`; start the keeper with `--preset`. The rest: the archive.

## Changelog
One line per version, newest first. Older rows: the archive (search the version number; the index of headings: "Moved out 26 Dec 2026 (14:02)"). "In game" = seen working live; "built" = tested, not yet seen.

| Version | Date | What changed | Status |
| --- | --- | --- | --- |
| 0.118 | Dec 26 | All that was left of the release plan's packages: siege lane, weres, moods, care, ledger, long runs, other lands, a pool-fed cistern (off) | `dev-0.118` (b484f1a2), read by Gemini and Codex twice, one night of games, not installed |
| 0.117 | Dec 26 | See "What 0.117 holds" above | `dev-0.117` (a6ce3780), played 26 Dec (15 jobs), not installed; 0.118 holds all of it |
| 0.116 | Dec 26 | Haulers sent to the load itself, a refuge for those who are in, swimming beasts, meals before they rot, deep wells, each type's own first level (in full: the archive, "Moved out 26 Dec 2026 (16:00)") | played 26 Dec (8 of 10 parts passed); not installed |
