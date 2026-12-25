# The peaceful fort (0.110, packages 2.10 and 7.1)

Every fort watched since 5 December was the same War-hold, shut to visitors. The first of the six different
forts is the **Monastery**: guests welcome (Outsiders +60), Welfare +80, Piety +150, few soldiers (Militarism -60),
attack policy "never", ruler's charter "The Abbot", scripted (no tokens). It is founded once and goes on every night.

Its doors are open (the owner, 25 Dec): the preset sets the Rules line "Taverns" to *open to all visitors*, so its taverns,
temples and libraries let everybody in and its guildhalls the residents. There is no switch to remember. A heist shuts them
four weeks (the library stays open), a visitor's killing four weeks with the library, a danger or a known were until a week
after it was last seen, the mayor swamped by visitors eight weeks. No artifact is shown in a room visitors enter. The other
forts stay as they are, citizens only.

It is played in folder **D** (`DF-AI-D`, the game `D:\DF-D`), which has rested since 23 December, so A, B, C and F
keep their old forts. D's old fort is moved aside, not deleted. With another letter in place of D it goes the same way.

## Founding it (once, by day)

Before: this version is in `DF-AI-D`, the PC's clone of the repo is pulled to it, and D's game and keeper are closed.

1. In PowerShell: look, then write. Only D's `config.json` and D's line in `DF-AI\logs\fort-presets.txt` change.

```
$Tools = "$HOME\Documents\Claude Project Creation Logs\Dorf AI Overseer\Work\DorfOverseer\tools"
python "$Tools\six_forts.py" --only D --as B
python "$Tools\six_forts.py" --only D --as B --apply
```

   "WRONG" means nothing was written; the line says why.

2. To Claude: `Run fresh_fort for D from region4: preview, show it to me, then apply. Don't start the keeper.`
   (The helper `fresh_fort`: `fort "D"`, `region "region4"`; then the same with `apply` and the preview's `expect`.)

3. Ten minutes by itself, before its first night: `& "$HOME\Documents\Start keeper D.bat"`, and after the first cycles:

```
python "$Tools\six_forts.py" --only D --as B --check
```

   Right: `config.json ready`, `D = Monastery`, the keeper gave it `Monastery`. Seed, doors ("open"), charter and the report's preset
   show "none yet" until the first season is written. Then stop the keeper (S in its window) and close the game.

## Every night from then on

A slot in `night-plan.json` (tools/night_queue.py). The preset must stand in the job: without it the keeper gets none.

```
{"name": "D", "slot_dir": "C:\\Users\\<you>\\Documents\\DF-AI-D", "game_dir": "D:\\DF-D",
 "jobs": [{"kind": "fort", "preset": "Monastery"}]}
```

`fort` goes on with the folder's own fort until the night ends. `python tools\night_queue.py check night-plan.json`
says what is in the way and starts nothing.

## In the morning

- `six_forts.py --only D --as B --check`: every line `ok`. `WRONG` at the seed means `fort_seed` was still in the config
  when the fort was founded.
- `python "$Tools\fort_differences.py" --fort A="$HOME\Documents\DF-AI" --fort D="$HOME\Documents\DF-AI-D"`: each part
  should beat the twins' figure beside it.
- `its doors (Rules, "Taverns"): open`, and in the report `locations`: VISITORS_ALLOWED at each tavern, temple and library.
- What to look for, since no fort has shown it on this code: petitions answered or left lying; guests, performers and
  scholars coming; quarrels and thefts by guests; three guards and nobody attacking: what a siege does then.

## The other five

`python "$Tools\six_forts.py" --apply` writes all six at once (docs/two-forts.md, "Six forts that differ"). It would give D
back its own part, the Hermit hold; add `--only "A B C E F"` to leave the peaceful fort as it is, and `--only B --as D`
to put the Hermit hold into B.
