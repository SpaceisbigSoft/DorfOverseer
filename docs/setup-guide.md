# Setup guide

How to set the AI Overseer up on a Windows PC that has never seen it: one fort first, then several side by side.
Budget about 30 minutes for the first fort, and a little more if you have never founded one.

**At any point, `python brain\setup_check.py` says in plain words what is still missing, in the order to do it.** Run it
after each step here. It changes nothing (with `--write` it does step 3 for you).

This is for your own use only. The strategist's Claude sign-in must not be shared in a program given to others.

## What you need

| What | Version | Notes |
| --- | --- | --- |
| Dwarf Fortress | 53.17 (Steam) | the game |
| DFHack | 53.17-r1, for the very same Dwarf Fortress version | On Steam it is a program of its own, "DFHack", free. Start the game from its entry. A newer pair of versions: [section 9](#9-a-new-version-of-the-game-or-dfhack) first |
| Python | 3.10 or newer | from python.org; tick "Add python.exe to PATH" in the installer |
| Free disk space | 10 GB, and about 4 GB more for each further fort | saves on a full disk are lost. Logs take up to 0.5 GB a fort, copies of the save up to 1 GB |

Nothing else. In Steam, set both programs to **Properties, Updates, "Only update this game when I launch it"**: an update
in the middle of a run can leave DFHack and the game not matching, and DFHack then switches itself off.

Optional, for later: `lupa` (`pip install lupa`: only for the Lua tests), `claude-agent-sdk` or `anthropic` (only for the AI
strategist, `--ai`; see [ai-setup.md](ai-setup.md)).

## 1. Put the project in place

Copy (or unpack, or clone) the project to `Documents\DF-AI` in your user folder. Unpacked rightly, `DF-AI` itself holds
`lua`, `brain`, `tests`, `docs` and `config.example.json`, not another folder that holds them. Any other place works too, but
the starters for several forts (section 6) look for the folders `DF-AI`, `DF-AI-B` ... beside themselves.

Open a PowerShell window (Start, type "powershell") and go there. **Every command in this guide is typed in this folder:**

```
cd $HOME\Documents\DF-AI
python --version
python brain\setup_check.py
```

(If Windows keeps your Documents in OneDrive, the folder is `$HOME\OneDrive\Documents\DF-AI`.)

`python --version` should print `Python 3.10` or later. If it opens the Microsoft Store instead, or says nothing,
re-run the Python installer, choose Modify, tick "Add python.exe to PATH", and open a new PowerShell window.

## 2. A fort to look after

The AI takes over a fort; it doesn't found the world. If you have none yet: start **DFHack** in Steam (it opens Dwarf
Fortress), choose "Create new world", then "Start playing", "Fortress", pick a place and "Embark". Once the dwarves
stand on the map, save and leave the game (Esc, "Save and return to title").

## 3. Tell the two sides of each other

```
python brain\setup_check.py --write
```

It finds Steam's game and DFHack, and
- makes `config.json` from `config.example.json` with their paths;
- adds one line, `+...\DF-AI\lua`, to the game's `dfhack-config\script-paths.txt`, so that DFHack finds the AI's scripts.

A game that isn't Steam's: `python brain\setup_check.py --game "D:\Games\Dwarf Fortress" --write`.

DFHack reads that file only as it starts, so **close Dwarf Fortress completely and start it again** from Steam's DFHack
entry, and load your fort.

<details><summary>The same by hand</summary>

1. `...\steamapps\common\Dwarf Fortress\dfhack-config\script-paths.txt` (in the **game's** folder; make the file if it isn't
   there): one line, with its leading `+`: `+C:\Users\<you>\Documents\DF-AI\lua`
2. Copy `config.example.json` to `config.json` and put in the two paths below.

</details>

**The two keys.** **Ctrl-Shift-O** opens the AI's window and **Ctrl-Shift-H** halts the AI. Add these two lines to the
game's `dfhack-config\init\dfhack.init` and restart the game:

```
keybinding add Ctrl-Shift-O@dwarfmode gui/ai-overseer
keybinding add Ctrl-Shift-H "ai-bridge halt"
```

(Without them: type `gui/ai-overseer` in DFHack's launcher, which opens with the backtick key.) The on-screen panel
(`ai-overlay`) comes up by itself. Hide it with `overlay disable ai-overlay.status`.

### What is in config.json

JSON allows no remarks, and backslashes are written twice. The file is not in git: it holds this PC's paths. An API key, if
you use one, goes into `.env`, never here.

| Key | Needed | What it is |
| --- | --- | --- |
| `dfhack_run` | **yes** | Full path to `dfhack-run.exe`, e.g. `C:\\Program Files (x86)\\Steam\\steamapps\\common\\DFHack\\hack\\dfhack-run.exe`. It must be the `.exe` itself, never a `.bat` wrapper. |
| `df_launch` | for `--revive` | How the keeper starts this game again when it closes: the path of that game's `Dwarf Fortress.exe`. Without it, `--revive` only says it can't. (A `steam://rungameid/...` link works too, for one game only.) |
| `timeout_s` | no (10) | Seconds a bridge call may take before it counts as failed (the full report has its own 30 s). |
| `dfhack_port` | no (5000) | The DFHack port of **this folder's** game. Set it when more than one game runs: 5001, 5002 and so on. |
| `df_save_dir` | no | The save folder, only when it is in an odd place. Left out or `""`: `%APPDATA%\Bay 12 Games\Dwarf Fortress\save`, then the game's own `save`; for a portable copy its own `save` alone. |
| `strategist_backend` | no (`auto`) | `subscription` (your Pro/Max sign-in), `api` (a key in `.env`) or `auto` (the key if there is one). The example sets `subscription`, so a key in Windows' environment never turns reviews into paid calls. |
| `strategist_model`, `strategist_model_events`, `strategist_model_top` | no | The models for routine reviews, event reviews and the longest thinking. The defaults are in `brain/backends.py`. |

The other keys in the example can stay as they are.

## 4. Check the connection

With the game running and a fort loaded:

```
python brain\setup_check.py
python brain\selftest.py
```

The first should end with "Nothing is missing". The second checks the bridge inside the game, changing nothing. It should
pass, with at most a few warnings, such as "no farm spot" on a crowded map. (`python brain\check_connection.py` prints the
versions, your citizen count and the round-trip time.)

## 5. First run

```
python brain\overseer.py
```

This is a dry run: each cycle it prints what it would do, and the window's
panel shows the same. Nothing in the game changes. When you're happy, let it
act:

```
python brain\overseer.py --autopilot
```

To leave it running unattended, use the keeper. The keeper:
- runs the overseer on autopilot and unpauses the game;
- saves each season and copies the save once a real day (`backups\`);
- takes popups off;
- restarts the overseer if it stops;
- runs the health check.

```
python brain\keeper.py --revive --preset "Garden fort"
```

Stop it with Ctrl-C in its window: the fort's gates are left open if no enemy is near.

`--revive` (with `df_launch` set) starts the game again if it closes, and
loads the fort's newest save from the title screen. `--preset` applies one of
the six built-in presets once, before the first cycle: War-hold, Monastery,
Merchant city, Hermit hold, Deep mine or Garden fort. It can also apply a
preset you saved with Shift-S. Leave `--preset` out to keep the window's
sliders. Add `--ai` only if tokens may be spent.

**So that nobody has to be there** (worth it with one fort too): copy all files of `tools\launch` to the folder that holds `DF-AI`
(`Documents`) and double-click `Install watchdog.bat` there, once. Every five minutes Windows then looks whether a keeper died, and
starts it as it ran (its preset too, never `--ai`). A keeper you stopped stays stopped, and no game is ever closed by it. To take it
out: `& ".\Install watchdog.bat" -Remove` in that folder. How long a fort is away:

| What died | Back in play after about |
| --- | --- |
| the overseer | a minute |
| the game, others running | 4 minutes |
| the only game on the PC | 8 minutes: for 5 of them the keeper waits, in case Windows is shutting down |
| the keeper | 5 minutes, with the watchdog |
| a game that hangs (runs, answers nothing) | 35 minutes: a long save looks the same for up to 10 |
| a game whose date stands still behind a window the AI doesn't know | an hour and a quarter |

(Calculated from the keeper's own waits and a fort's measured 2 minutes from start to first cycle.)

**For a run of days**, three things of Windows' own:
- **Windows Update:** Settings, Windows Update, Pause updates, for longer than the run. If Windows restarts all the
  same: with the watchdog installed the forts that were running go on, once you are signed in again within two hours; without it
  nothing starts by itself. That holds for a restart of your own too: stop the keepers first (S in their window, or close it) if
  they are not to come back. Off: `"long_restart_on": false` in `config.json`.
- **Sleep:** while a keeper runs it keeps the PC awake (the screen may go dark). Closing a laptop's lid, or the power button, still sends it to sleep.
- **A power cut or a blue screen:** the watchdog goes on only once Windows is signed in again, and only within two hours. With a password asked
  at the start, the fort waits for you.

Afterwards `python brain\soak_report.py --hours 72` tells the whole run; `logs\alerts.txt` holds what needed you.

Only one keeper runs per folder (`logs\keeper.lock`), and one per game: a second folder whose `config.json` names the same game is
refused, and its log says so. A hand-run `overseer.py --autopilot` refuses while a keeper runs in its folder.

Read `logs\unattended.log` (the keeper) and `logs\forts\<fort>\` (each fort's
journal, report and states). `python brain\soak_report.py` sums up the last
12 hours.

## 6. Several forts side by side (the six-preset layout)

Each fort needs its own copy of Dwarf Fortress, DFHack port, save folder and
DF-AI folder, and memory for one more game (watch the Task Manager as you add them). The drive and the folder names of the games are yours to choose; `D:\DF-B` is an
example. Two forts need only the lines A and B:

| Fort | Game folder | Port | Brain folder | Preset |
| --- | --- | --- | --- | --- |
| A | Steam's game (`...\steamapps\common\Dwarf Fortress`) | 5000 | `Documents\DF-AI` | War-hold |
| B | `D:\DF-B` | 5001 | `Documents\DF-AI-B` | Monastery |
| C | `D:\DF-C` | 5002 | `Documents\DF-AI-C` | Merchant city |
| D | `D:\DF-D` | 5003 | `Documents\DF-AI-D` | Hermit hold |
| E | `D:\DF-E` | 5004 | `Documents\DF-AI-E` | Deep mine |
| F | `D:\DF-F` | 5005 | `Documents\DF-AI-F` | Garden fort |

For each copy (B to F):

1. Copy the Steam game's folder to `D:\DF-x` (the game closed).
2. Make the copy portable: create an empty file `prefs\portable.txt`, so its saves go to `D:\DF-x\save`. Beside its `Dwarf Fortress.exe` there must be a file `steam_appid.txt` holding `975370` (make it if it's missing): without it a double-click starts Steam's game instead of the copy.
3. Give it its own DFHack port in `D:\DF-x\dfhack-config\remote-server.json`: `{"allow_remote": false, "port": 5001}`.
4. Copy `DF-AI` to `Documents\DF-AI-x`, take `config.json`, `logs` and `backups` out of the new one, and in
   `D:\DF-x\dfhack-config\script-paths.txt` replace the line of `DF-AI\lua` with `+C:\Users\<you>\Documents\DF-AI-x\lua`. Every game must use its own folder's scripts, and only those.
5. In `DF-AI-x`: `python brain\setup_check.py --game D:\DF-x --write`. It makes the `config.json` with that game's path and port and says what is still wrong.
6. Copy the same embark save into every game's save folder, if the forts are to start from one embark.

**The starters** are in `tools\launch`. Copy all its files to the folder that holds `DF-AI`, `DF-AI-B` ... (they look beside
themselves; the ones about a night, a rehearsal or probes are for testing and need the whole project beside them). `Start keepers.bat` runs the keepers in one window; `Start keeper B.bat` runs one. Which forts: one line with
their letters in `DF-AI\logs\forts-on.txt`, e.g. `A B` (no such file: all that are set up), the most
important first: with too little memory the last ones are not started. Which preset: `DF-AI\logs\fort-presets.txt`, a line
a fort (`B = Monastery`); without it `Start keepers.bat` and `Start keeper B.bat` give War-hold, so name yours there first. `Install watchdog.bat`, once: a keeper that died, or a PC that restarted
and is signed in again, is started again by itself.

With `--revive`, a keeper starts its own game about 15 seconds after it
finds nothing on its port. In a folder that has never run a fort it loads the game's one saved fort; with several saves it
can't tell which is meant: load yours in the game that first time. So either start all six games first and load
their forts, or let the keepers start them. Never both: two copies of one
game fight over the port, and the window you play in gets no bridge.

Each keeper keeps its own lock, pin (the world and site it started with),
logs and backups. `python brain\scorecard.py`, run from any of the folders,
compares the forts beside it at one game season. See
[two-forts.md](two-forts.md) for how the ports and revive keep the games
apart.

## 7. Updating the code

A new version goes into **every** DF-AI folder (A to F). Then touch the Lua
files, so the running games load them:

```
(Get-ChildItem lua\*.lua, lua\gui\*.lua) | ForEach-Object { $_.LastWriteTime = Get-Date }
```

DFHack reloads a script only when its own file changes. The bridge, builder,
military and society are hubs that load their parts, so a change to a part
alone wouldn't load until the game restarts. Lua changes take effect at the
next call. Python changes need the keepers restarted.

## 8. Tests (no game needed)

```
python tests\run_all.py
```

Every test runs in parallel, in a few minutes. The Lua tests need `lupa`.
`python tests\run_all.py builder` runs the files whose names match. More is
in [testing.md](testing.md).

## 9. A new version of the game or DFHack

The AI hangs on the names of DF's fields, on DFHack's scripts and on places on a few screens. Never let a running fort be
the first to meet a new version. Take the new DFHack zip (`dfhack-<version>-Windows-64bit.zip`, from DFHack's releases page on
GitHub, not the source code):

```
python brain\new_version.py look --dfhack "$HOME\Downloads\dfhack-53.18-r1-Windows-64bit.zip"
python brain\new_version.py try --from D:\DF-B --to D:\DF-New --dfhack "$HOME\Downloads\dfhack-53.18-r1-Windows-64bit.zip" --df "D:\...\Dwarf Fortress" --save region4
```

`look` reads files only: seconds. `try` makes a new game folder with one copied save (`--from` is only read, also while
its fort plays), starts it, runs the self-test and every dry run in it, plays two days, saves, loads that save again,
closes it, and ends with **YES** or **NO** and the reasons. `--df` is a folder that holds the new Dwarf Fortress; leave it out if only
DFHack is new. Delete `D:\DF-New` yourself afterwards.

A save once played in a newer Dwarf Fortress doesn't go back to the older one: keep a copy of a fort's save before it moves.

**A fort that no update can touch.** All copies use Steam's one DFHack, so its update meets every fort at once. This gives a
copy (not Steam's own game) a DFHack of its own, with its keeper stopped and its game closed:

```
python brain\new_version.py own --brain $HOME\Documents\DF-AI-B --dfhack "$HOME\Downloads\dfhack-53.17-r1-Windows-64bit.zip"
```

After any change of version: `python brain\selftest.py` with the fort loaded, before its keeper starts.

## Optional: editing the code

Open `DF-AI.code-workspace` in VS Code and install the recommended
extensions (Lua by sumneko, Python by Microsoft). `.luarc.json` tells the Lua
extension about DFHack's globals.
