# The night queue: one start in the evening, a report in the morning

`tools/night_queue.py` plays a list of jobs in up to four games side by side, watches them, ends what hangs and closes everything at a set time. It spends no tokens. Example plan: `docs/night-plan-example.json`.

## First: a rehearsal
Double-click `tools\launch\Rehearse the night.bat` in the clone (`Work\DorfOverseer`). It looks what is in the way and says in plain words what to close; plays about an hour in the bench's own game, on copies: some dangers, the way back, then a fort until the time is over; saves, closes, and opens one page. Stopped, or the PC went down: the same double-click goes on with what is left. `--check` only looks, `--new` begins again. Everything lies in `Work\night-rehearsal`; its state is its own, so the watchdog never takes it for a real night.

## An evening
1. Write `night-plan.json` in Documents, beside "Start the night.bat" (copy the example, change the folders).
2. In the clone's folder (`Dorf AI Overseer\Work\DorfOverseer` in the log folder, never a fort's: a delivery brings no tools there): `python tools\night_queue.py check night-plan.json`: what it would play and what is in the way. It starts nothing.
3. Close every game, keeper and bench, then "Start the night.bat". It refuses while one of them runs, or a test suite, or with too little memory (what each slot's games were measured to take, 5 GB where none was, and 2 spare; the plan's `memory_gb_per_game` beats both) or disk (10 GB).
4. To end early: Ctrl+C once in its window, or `python tools\night_queue.py stop`. Every game is saved and closed; that takes some minutes, with a slow save up to half an hour.

In the morning the folder `out\<date>-night` holds `summary.md`, `morning.html` (tools/morning.py), `night.log` and a folder for each job.

## Kinds of job
| Kind | Plays | Its own keys |
|---|---|---|
| `long` | a copy of a save, for years or until the night ends | `save`, `years`, `preset`, `config` |
| `drill` | the same, with five crashes made on purpose | `faults` (`["all"]`) |
| `fort` | the folder's own fort goes on by its own keeper | `years`, `preset` |
| `batch` | scenarios of the bench | `scenarios`, `days`, `args` |
| `gauntlet`, `ground` | the bench's long games; refused by `check` while their switch is off in that slot | `args` |
| `command` | anything that ends by itself | `command`; `{python}`, `{slot_dir}`, `{game_dir}`, `{save}`, `{out_dir}`, `{minutes}` are filled in |

`save` is a folder name in the game's saves, a full path, or `point:<name>`. It may stand in the slot, for all its jobs. `config` takes only: `switches_off`, `switches_on` (packages on trial, in that copy alone), `ruler_mode` (off or scripted), `ruler_charter`, `game_speed_cap`, `fresh_start_hours`, `fresh_start_max_wait_hours`, `fort_seed`, `restart_backup_on`.

## Starting points
Saves of several ages, kept whole and never written again: `python tools\starting_points.py add --store D:\DF-starting-points --name year6 --from "D:\DF-F\save\region4" --year 6` (its game closed). `check` looks whether each is still as it was.

## What it does with your saves and games
- A source save is only read. Copies are played.
- DF writes "autosave 1..3" whatever is loaded. While a copy plays in a fort's game, that fort's own autosaves lie in `<game>\ai-night-aside`, and are put back afterwards. What the run saved goes to `<game>\old-saves\<run>`.
- If the night broke off, the fort's own keeper puts them back before it starts anything. It waits while the game still runs, or while it can't be told whether it does (`unattended.log` says "needs you").
- It closes only games it started itself. A game that already runs in a slot is left alone, and that job isn't played.
- **A real fort that can't be saved is not closed.** Its keeper goes back to work, that slot plays nothing more, and the summary says THE FORT STILL RUNS. Save and close it by hand.

## If something breaks
- A job gives no sign of life for 75 minutes: asked to end, then ended by force (a real fort: only its watcher is; the fort is then saved and closed by another).
- The PC went down: with the watchdog installed the night is taken up again within 5 minutes of logging on. By hand: `python tools\night_queue.py resume`. A copy goes on where its last save was. Nothing runs until Windows is logged on.
- Three starts in a row without a load, eight loads without an hour of play after one, or no save left to load: nothing more is tried, `logs\revive-gave-up.json` says why.
- The watchdog starts a dead keeper three times at most until it has lived for an hour or you start it; a night 3 times an hour and 8 times in all. After that `DF-AI\logs\watchdog.log` says so. While a night that broke off is not cleared up, no fort is started: `python tools\night_queue.py resume`.
- "Can't be told" (Windows doesn't say which game runs) always means: nothing is started, closed or moved; it is asked again.
- Lines that need you are in each run's `logs\alerts.txt` and in `summary.md`.

## Switches (config.json, `"night_queue_on": false` or in `switches_off`)
`night_queue_on`: the queue refuses to start; a night that broke off is only cleared up. `night_guard_on`: markers, the three tries, the disk alarm (a real fort in a queue needs it on). `crash_drill_on`: drills are refused.
