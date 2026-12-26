# Two forts side by side (0.105.1)

Two copies of Dwarf Fortress run at once, each with its own DFHack port, save
folder and DF-AI folder, so two forts with different sliders play from the same
embark overnight.

| | Game A (Steam) | Game B (a copy) |
| --- | --- | --- |
| Game folder | `D:\SteamLibrary\steamapps\common\Dwarf Fortress` | `D:\DF-B` |
| Saves | `%APPDATA%\Bay 12 Games\Dwarf Fortress\save` | `D:\DF-B\save` (`prefs\portable.txt`) |
| DFHack port | 5000 | 5001 (`dfhack-config\remote-server.json`) |
| Brain | `Documents\DF-AI` | `Documents\DF-AI-B` |
| config.json | as before | `"dfhack_port": 5001`, `"df_launch": "D:\\DF-B\\Dwarf Fortress.exe"`, `"df_save_dir": "D:\\DF-B\\save"` |
| Started by | Steam (DFHack) | double-click `D:\DF-B\Dwarf Fortress.exe` (`steam_appid.txt` beside it) |

- Game B's DFHack is the same Steam DFHack (`dfhooks_dfhack.ini`); its
  `dfhack-config\script-paths.txt` points at `DF-AI-B\lua`.
- dfhack-run and DFHack's server both take the port from `DFHACK_PORT` first,
  then `dfhack-config\remote-server.json` in the game's folder. The brain sets
  `DFHACK_PORT` from config's `dfhack_port` for every dfhack-run call and for
  a game revive starts.
- Revive closes a hung game by the process listening on its port, never the
  other game; it starts game B's `.exe` in its own folder.
- Each keeper keeps its own pin, lock, logs and backups (its DF-AI folder).
- Code changes go to both DF-AI folders.

## N forts, one preset each (0.105.4)

The same way scales past two: each fort gets its own copy of Dwarf Fortress
(its own game folder, `prefs\portable.txt` and save folder), its own DF-AI
folder (`DF-AI-C`, `DF-AI-D`... with that game's `script-paths.txt` pointing at
its `lua`), its own DFHack port (5002, 5003... in the game's
`remote-server.json` and the folder's `config.json` `"dfhack_port"`) and its
own preset. Copy the same embark save into every game, then start one keeper
per DF-AI folder with `python brain\keeper.py --revive --preset "War-hold"`
(then `"Monastery"`, `"Merchant city"`, `"Hermit hold"`, `"Deep mine"`,
`"Garden fort"`). Before the fort's first cycle the overseer applies the preset
exactly as the window's Load preset does (sliders with Extreme, and the Rules
it carries; the bridge's `apply_preset` action), saves it in the fort's site
data, logs `Preset: NAME applied (...)` and records it in
`logs\keeper-preset.json`. A restart or a revive doesn't apply it again over
changes made in the window afterwards, unless the loaded save shows no preset
at all. An unknown name is refused, and the log names the valid ones.

## Six forts that differ (0.109)

What made six forts from `region4` alike, and what parts them now:

| Alike | Now |
| --- | --- |
| One culture seed, `world#site`: the same leanings, design language, names, turn of the levels | `brain/fort_seed.py`: `world~folder.port~run#site`, drawn once and saved with the fort. A fort already begun keeps its old one. `config.json` `"fort_seed": 0`: the old seed, for twins |
| The first stair | drawn with the fort's seed, from squares of the map dealt out by port, so no two of the six share a place (unless a fort's own squares hold nothing within 30 points of the best) |
| One preset (`aa-preset.txt`) | `DF-AI\logs\fort-presets.txt`, a line a fort (`C = Merchant city`), read by `keepers-common.ps1`; none: the shared one |
| No charter | `"ruler_mode": "scripted"` with `"ruler_charter": "The Host"` (one of `ruler_charter.EXAMPLES`; no tokens) |

The founders, the site and the caravans of the first year stay the same: they are in the save. Lessons in
`logs\player-memory.json` stay in each folder through a fresh start.

**Before:** this version in all six folders, and the PC's clone of the repo pulled to it: a delivery
brings `lua`, `brain`, `tests` and `docs` only, so `tools\` is in the clone, not in `DF-AI`.
Keepers stopped (S in their window) and the six games closed.

1. In PowerShell. The launcher's new file, a look, then the writing:

```
$Tools = "$HOME\Documents\Claude Project Creation Logs\Dorf AI Overseer\Work\DorfOverseer\tools"
Copy-Item "$Tools\launch\keepers-common.ps1" "$HOME\Documents"
python "$Tools\six_forts.py"
python "$Tools\six_forts.py" --apply
```

2. To Claude: `Run fresh_fort for A to F from region4, preview then apply; don't start the keepers.`
3. `& "$HOME\Documents\Start keepers.bat"`
4. After a game year or more, the report and the picture (`DF-AI\logs\differences`):

```
python "$Tools\fort_differences.py"
```

(`$Tools` as in step 1.) Back to twins (A/A, A/B): `python "$Tools\six_forts.py" --twins --apply`, then fresh forts.

**Several sites.** `region4` holds one fort already begun, so by itself it gives one site. Another site needs a save of
its own, made once by hand: on a copy of the save, embark somewhere else (retire the fort first, or use a world saved
before any embark), save at the first pause, and put that folder into the game's `first-save` under its own name.
`fresh_fort` takes the name as `region`, a fort at a time. Not tried yet. Step by step: [embark-saves-0118.md](embark-saves-0118.md).
