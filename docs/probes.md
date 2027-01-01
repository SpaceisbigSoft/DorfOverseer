# The probes: questions to copies of forts A and B

Six read-only scripts (`tools/probes/*.lua`) ask a loaded save what no log says. `tools/probe_copies.py` copies each fort's newest whole save, starts its game, loads the copy, keeps it paused, asks, lets half a game day pass, asks two of them again, closes the game without saving and deletes the copy. No keeper and no overseer runs, no tokens are spent. **Not yet run on a real game:** only over made-up ones.

## Before the first time (the main chat does this)
1. Push the branch, or merge it.
2. Put the code on the PC: an unpacked copy of the branch in the log folder's `Work\DorfOverseer-0.110` (25 Dec: done), so that the clone `Work\DorfOverseer` stays on `main` for releases. The launcher takes the code of the folder it lies in. The forts' own folders need nothing: no delivery, no install.
3. In that folder, if wanted: `python tools\probe_copies.py --check`. It changes nothing and says which saves it would copy and what is in the way.

## The run (the owner)
1. End the recording and close OBS. Stop the keepers and close every Dwarf Fortress.
2. Open `Dorf AI Overseer\Work\DorfOverseer-0.110\tools\launch` in the log folder and double-click **Run the probes.bat**.
3. Leave the game's window alone. About 5 to 20 minutes a fort (an estimate, never timed). A opens and closes first, then B.
4. At the end the window names the folder: `Work\probes-<date>\`. Open `summary.md` there.

To stop: Ctrl+C once, then wait until it says it has ended. If the window is closed, the fort at work is still asked to its end and its game closed; the next fort isn't begun.

| Option | Does |
| --- | --- |
| `--check` | Only looks |
| `--forts B` | Only these forts |
| `--even-if-recording` | Goes on although `obs64.exe` runs |
| `--keep-copies` | Leaves the copies in the games' `save` folders (`scenario_bench.py clean` lists and deletes them) |
| `--dry-run` | The whole run over made-up games; Linux only |

## What lies in the folder
`summary.md` (short answers), `<fort>-<probe>.json` (all of each answer; `-1` and `-2`: before and after the half day), `<fort>.log`, `<fort>-result.json`. A folder `work` is left only when something went wrong.

| Probe | Settles |
| --- | --- |
| `probe-encrust` | Do the gem orders work, and only never count down? |
| `probe-refused-heaps` | What bars the boulders, magnetite and jaspers that every job turns down? |
| `probe-rot-haul` | Why does what is marked for the dump stay? (twice) |
| `stores-shops` | Why do finished goods lie in the workshops? |
| `stores-trousers` | Is it the uniforms that leave citizens bare? What keeps the trainers idle? |
| `soldier-work` | What keeps the soldiers from civil work: the month's order to train, a drill, a burrow, their labours? What are the flasks filled with? |
| `cavern_way` | Are the bridge's builders cut off? Where does the last tile's dig mark go? (twice) |

A part a probe could not read costs only that part: `errors` in its file, "Not read" in the summary.

## Which code the game loads
The forts have 0.109.3 installed and keep it. The probes call no module of the AI's, only DFHack; `cavern_way` reads the AI's record out of the save itself. For the copy's mark and for switching autosave off, the running game is pointed at the run's own copy of this code, in its memory only (`brain/scenario_slot.py`). The game's next start reads its untouched files.

## What guards the saves
- It refuses to start beside any game, keeper, bench or night, with OBS open, with too little memory (7 GB) or disk (10 GB and the copies), or when a broken-off night still holds autosaves aside. While it runs it holds the fort's keeper lock.
- The fort's save is only read, and compared afterwards by the size and time of every file. The copy has a name of its own ("AI Run probes ...").
- The autosaves are not moved. Moving them aside, as the night queue does, would be worse here: a fort with 0.109.3 has no keeper that puts them back after a power cut. They are copied first; DF's autosave is switched off before any time passes; without that no time passes. Should one have changed all the same, it is put back from the copy, and what the game wrote goes to `<game>\old-saves\<run>`.
- `last-fort.json` is compared and put back the same way. The run writes its own elsewhere.
- Only the process it started is closed.

If the summary says **LOOK AT THE FORT'S SAVES**, start no keeper: the copies made before are under the run's `work\<fort>\logs\scenario-runs\<run>\keep`.

If the PC goes down in the middle: no fort save has been moved. What may be left is a copy named "AI Run probes ..." in the game's `save` folder. `python brain\scenario_bench.py clean --game-dir <game>` lists it, `--delete` deletes it.

## P5 ground and defence bench trials

The `p5_*` scenarios use the ordinary bench launcher. Each trial starts from its own marked copy. The live stage records the native witness present at the start. Supply the surveyed coordinates and IDs for the selected trial. A missing witness gives a numbered `VOID` with the reason. List the wanted names explicitly in a batch. To supply different survey arguments, give each scene its own `run` command.

```powershell
python brain\scenario_bench.py dry-run --scenario p5_bearing --play pass
```

A bearing run takes `--args 'tile=90.80.125,face=89.80.125'` with coordinates from the tested save. The face must have an assigned miner and another bearing must already stand. For keyed coordinates a JSON object can also use `x:y:z` strings. `home` optionally selects a surveyed point inside the gate map. `p5_cut_reload` needs a game directory owned by the bench, where it can save and reload a marked pending-cut checkpoint.

The JSON result contains `probe_code`, `probe_line`, `checkpoint` and `probe_facts`. Offline runs also carry `dry_run` and label the line as a fixture. Enemy work provenance, same-bolt recovery, and watchdog attribution currently yield `VOID` even when related native facts can be read.

## Round 3 probe nights

List the first night's trials and the special-fort trials without opening a save.

```powershell
python tools/probe_game.py --list --group needs-nothing
python tools/probe_game.py --list --group special-fort
```

Use the portable bench checkout with this launcher and its Lua probes. Start the first group from a staffed save with active work and established services.

```powershell
python tools/probe_game.py --group needs-nothing --slot-dir SLOT --game-dir GAME --save SAVE --out-dir RESULTS --start
```

Omit `--start` to check the paths and see the queue. With no group selected the queue includes all 65 trials. Add `--trial P5.1` to select a specific trial and repeat it to select several. The bench plays in numbered order on a fresh marked save copy for each trial. P1.5 uses the checkpoint gauntlet. P5.3 saves and reloads its pending-cut checkpoint in the bench's own game directory. Before restarting the overseer, it records the same pending job, miner and tile on the paused checkpoint. If that read cannot verify the cut, the trial returns `VOID`.

The first group takes no coordinates or IDs. On the marked copy, P5.1 looks for an assigned miner cutting a bearing face with a second bearing still standing, P5.2 looks for a pending roof floor with an assigned roofer, and P5.3 looks for a supported dry channel with an assigned miner. The worker must stand in the same walk group as the fort's home, and P5.1 also checks the bearing witness tile's group. The survey limits its native job and farm searches to 0.4 seconds of Lua clock time. In the special-fort group, P5.17 can survey a roofed, sunlit farm plot as well.

Special-fort trials depend on prerequisites such as a prepared refuge, reanimating ground, pack-only trade, a glacier seam, two dry returns around a magma margin, or a private vault. Use the list to choose trials that fit the checkpoint. P5.9, P5.15 and P5.16 still lack exact native provenance for their verdicts.

P4.1 needs a wagon-eligible checkpoint with a qualifying resident land title or a present wagon. P1.7 needs a driver that supplies rewind, paired observations, missing-field evidence and the stale-action check.

Use `--trial-args trials.json` to supply surveyed tiles or native IDs yourself. The file maps numbered trial IDs to their staging arguments. A `P5.1` row can use `{"tile":"90.80.125","face":"89.80.125"}` with positions from the chosen save. An entry overrides automatic survey for that trial.

A missing or unreadable witness produces a numbered `VOID` and the next trial runs. Open the printed `probes.txt` path for verdicts and the neighboring JSON files for details. A successful auto-survey records the chosen coordinates in its staging result.
