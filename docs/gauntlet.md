# The gauntlet and the siege ground (0.110, packages 2.5 and 5.1)

Two long games of the bench, each one command, no question asked, no tokens. Both switches are ON
(`gauntlet_on`, `siege_ground_on` in `brain/scenario_long.py`; off by name in config.json's `switches_off`: the
command then refuses with exit code 3).

**The first short game ran on 25 Dec 2026** (a copy of fort B, 14 minutes): the patient, the bodies (second go) and the
killed overseer passed; the goblins failed first and passed alone. Its three faults are mended (`tests/test_110_first_game.py`).
The other dangers and the siege ground no game has played yet: a first "fail" of a new danger may be the staging's fault
(see "What only a game shows").

| Command | What it plays | Result |
| --- | --- | --- |
| `gauntlet` | 19 dangers and two crash drills, one after another in one game, a quiet fort and a save before each | pass: no fail stands and twelve verdicts are valid |
| `ground` | DF's own armies, a season apart; plain, held in until a breach, and a gate shut over a save and a load | pass: `--armies` armies that count and no fail |

Exit code: 0 pass, 1 fail, 2 void, 3 refused or wrong use. The JSON of `--out` is rewritten after every part.

## Once: a game of the bench's own

In a fort's game nothing is saved as it goes (DF's quicksave writes over "autosave N", whosever they are): the parts
are played without a copy before each, a failed one is not played again alone, the reload variant tries nothing.
So make a game folder that holds no fort. The fort's game is only read; close it first, with its keeper.
Port 5090 must be no other game's (the forts have 5000 to 5005).

```powershell
& {
  $slot = "$HOME\Documents\DFBench-0.110"           # not a name that begins with DF-AI
  if (Test-Path $slot) { Write-Host "$slot is there already: stop here"; return }
  git clone --branch dev-0.110 --single-branch https://github.com/SpaceisbigSoft/DorfOverseer.git $slot
  if ($LASTEXITCODE) { Write-Host 'The clone failed: stop here'; return }
  python "$slot\brain\scenario_bench.py" make-game --from "$HOME\Documents\DF-AI-D" --to 'D:\DF-Bench' --port 5090
}
```

It writes `D:\DF-Bench` and the checkout's own `config.json` and `logs\`, and refuses if either is there already. The
source save is named by its full path, from a fort of 60 citizens or more (the siege asks for that) with more than
two drinks a head.

## 1. The first short game

Four dangers, the new stagings first, and one drill. About 15 to 25 real minutes (calculated: 0.2 a game day, at the deadlines' lengths).

```powershell
$slot = "$HOME\Documents\DFBench-0.110"
$save = 'D:\DF-B\save\region4'
$out = "$HOME\Documents\Claude Project Creation Logs\Dorf AI Overseer\Work\gauntlet-0.110"
python "$slot\brain\scenario_bench.py" gauntlet --slot-dir $slot --game-dir 'D:\DF-Bench' --save $save --out "$out\short.json" --dangers goblins patient bodies overseer_killed
```

Read in `short.json`:

| Look at | Good | Else |
| --- | --- | --- |
| `saves` | "one before each part" | The reason stands there. No copies: the rest still counts |
| `not_saved`, `autosaves_left`, `trouble` | not there | See below |
| `parts[].how` | filled: `contact`, `ends`, `ticks` | Empty: the count in the game broke; `how.error` says how |
| `patient` | a verdict with "in a bed on day N" | "never in a bed": did DF ever make a job to carry him in? If not, the staging is at fault, not the fort |
| `bodies` | `laid` 5 | "no corpse was ever seen": the killing leaves none; void, no fault of the fort |
| `overseer_killed` | "at work again after N s" | The keeper's console in the run's `logs` folder |

Then the other new stagings, about 20 to 40 minutes (the vampire has 20 game days, the thief 12):

```powershell
python "$slot\brain\scenario_bench.py" gauntlet --slot-dir $slot --game-dir 'D:\DF-Bench' --save $save --out "$out\new.json" --dangers walking_dead surface_fire thief keeper_killed vampire
```

## 2. The whole list

Without `--dangers`. By its estimate about two hours, up to twice that with the waiting between two and the second goes.
`--minutes N` begins nothing that would end after N real minutes and tells what was left out. A part that was void
gets a second go at the end; a failed one is played again alone from the save made just before it: passed there, the
fort was worn by what came before, which is told and is no fail (`--no-repeat` leaves that out). Not so the very first
danger: nothing wore the fort before it, so its fail stands.

```powershell
python "$slot\brain\scenario_bench.py" gauntlet --slot-dir $slot --game-dir 'D:\DF-Bench' --save $save --out "$out\full.json" --minutes 420
```

## New in 0.111

What is still to be shown, game by game: `docs/unseen.md`.

- **Scenes** (`--dangers scenes`): `shut_out`, `wounded_out`, `thief_night`, `breach`; `walls`: `refuge`, `line`. Other sets: `short`, `new`, `cavern`, `water`, `morning`.
- **A run's own switches**: `--switches-on NAME ...`, `--switches-off NAME ...` for `run`, `batch`, `gauntlet`, `ground`. For the overseer of that run
  alone; a name nobody knows ends it before the save is copied. The result's `switches` says what it played with.
- **One load for more**: `goblins goblins:2 goblins:3` plays one danger three times in one game. Dangers with settings of their own come last, in one
  group: only the overseer starts again. `--together`: those settings from the first danger on (what has to be built is built meanwhile). The first
  danger is not saved before (the copy the game was loaded from is that save), and none waits a day more once the fort is quiet.
- **`way_back`**, always the last: the overseer stopped, `brain/way_back.py` lets go, and the game's own fields say whether anybody is still held.
  `--older FOLDER`: that older version's bench then plays `smoke` on the save that is left. The folder: a checkout of the older version, made a test
  slot once with its own `scenario_bench.py make-slot --from "$HOME\Documents\DFBench-0.110"` (the rehearsal does this by itself).
- A fire that still burns at the end is judged by whom it cost, and put out before the next danger.

## One lost in the caverns, fetched through the lock (0.118y)

`caverns_far_rescue_on` for these copies alone; it stays off as shipped. Not staged yet by any game (29 Dec: void three times on B).

```powershell
python "$slot\brain\scenario_bench.py" gauntlet --slot-dir $slot --game-dir 'D:\DF-Bench' --save $save --out "$out\fetch.json" --dangers cavern_fetch cavern_fetch_one cavern_fetch_both
```

| Scene | Staged | Pass | Game days at most |
| --- | --- | --- | --- |
| `cavern_fetch` | a civilian set on a seen cavern floor more than 15 tiles from every cavern well | he and the miner home within 10 days, never both sides of the lock open, the corridor tile walled within 3 days after | 14 |
| `cavern_fetch_one` | the same; the lower hatch gone at stage `open`, once somebody is in the lock | all in the lock out within a day, the upper hatch shut | 14 |
| `cavern_fetch_both` | the same; both hatches gone | the well's door stays locked, the lock told as `damaged`, another well's rescue begun within 3 days | 16 |

- (0.119 n5) No finished well with cavern floor beside its stairs (B, 29 Dec): the scene leads an arm of the floor to one through whole rock and is asked
  again (`an arm of N tiles led to well W`). A well that can hold no lock is left; the refusal says for each well why. `cavern_fetch_both` needs two
  that can: play it on old fort A's save (three finished wells with doors), not on B's (two). The cavern way's last tile stays undug meanwhile.
- Great beasts about are taken off the copy first. If the seal held the well's door for one, the staging is asked again for up to 14 days.
- Void: he died where the scene had put him, he came home another way, a danger held the rescue up for a day or more, or (the last two) it never came to `open`.
- `cavern_fetch_both` last: that well's door stays locked for good.
- The proof: `run --scenario cavern_fetch --switches-off caverns_far_rescue_on --args off=true` has to fail. `run --scenario cavern_fetch_one --args take=top` takes the upper hatch.

## 3. The siege ground

First two armies, one of them the reload variant; then the eight.

```powershell
python "$slot\brain\scenario_bench.py" ground --slot-dir $slot --game-dir 'D:\DF-Bench' --save $save --out "$out\ground-2.json" --armies 2 --gap 20 --variants plain reload
python "$slot\brain\scenario_bench.py" ground --slot-dir $slot --game-dir 'D:\DF-Bench' --save $save --out "$out\ground.json" --armies 8 --minutes 480
```

(0.118h) Only foes are asked: goblins, then who is at war with the fort in the save. The night of 27 Dec asked fort B's three
human neighbours too, at peace till the staging declared the war: 12 parleys, 2 never came, 5 fights in 193 minutes. With the
goblins alone eight fights take about 200 (6 to 10 minutes an army, 17 the season after it).

A line is `held` (nobody got in), `breached` (somebody did, and the fort dealt with it) or `fail`. `parley`, `raid`,
`no army` and `void` do not count: the next army is asked for at once. `void` too when it cannot be known: a citizen's
fate not read, days without facts, the inside not read, the army gone after the load, a stay of under half a day.

As jobs of a night queue: kinds `gauntlet` and `ground` (`tools/night_queue.py`), the options above as `args`.

## To read it (0.115)

One page and a JSON (`game-read.txt`, `game-read.json`, beside the results): each verdict with its reason, the dead and where, what was refused and why,
promises not kept, errors, speed, the rows of `docs/unseen.md` it showed. Reads only; a stopped game too, and it says what is missing.

```powershell
python "$slot\tools\read_game.py" "$out\<time>-sixth" "$slot\logs\scenario-runs"
```

It knows a run folder of this game by its time and by the results' `run_id`. In `beast_cavern` read `shut_out_days`: "AT MOST" where the file has no count
(a gauntlet's part has one since 0.115).

## To stop it, and what stays behind

- Ctrl+C once: the overseer is stopped, the game closed, what was played is written.
- The copy before a failed danger stays (`parts[].save`), for a look or another try with
  `run --scenario <name> --how --save "<that path>"`. The first copy stays too. `clean --game-dir 'D:\DF-Bench'` lists them, `--delete` deletes them.
- `autosaves_left`: an autosave without the run's own mark, or changed since. It is never deleted, and while it is there the
  next run saves nothing. Look at it, then move it out of `D:\DF-Bench\save` by hand.
- "the game or the overseer may still run": nothing was deleted and nothing played again. Close both by hand, then `clean`.

## Between two dangers

What the last one left is taken off the map without a corpse (`taken_off`, `cleared`). Then the fort has to be quiet for
half a day: nothing loose, no alarm, the surface gates that stood open when the game began open again, two drinks a head.
A gate still shut after a quiet day is opened by the bench (`opened`); one that sticks for three days is told (`gates_shut`)
and the next part is played if another way in is open. After 14 days without quiet that part is void; three such in a
row end the game.

## What only a game shows

- Does DF carry a dwarf to bed who was struck down by hand (unconscious, dry, the care flags set)?
- Do the walking dead stay now (0.111: the goblins' flags and civilisation, and set back when they turn for the edge)?
- Does the hole of `breach` count as a way in for DF's paths, and does the fort's own watch find it? (0.112: the scene keeps the gates shut until then, a day at most.)
- Do the drowsy of `thief_night` go to bed within two days, so that 15% sleep at once?
- Does a siege go on after a save and a load?

## What each scene of ai-scenario-scenes stages

(moved out of the head of `lua/ai-scenario-scenes.lua` in 0.117, for its size)

```text
stage(op, args, dry, T):
  shut_out  {count = 5, out = 2}   the first game's fault (25 Dec) as a scene: every surface gate shut, `out` soldiers
                of one squad outside, `count` goblins FOE_MIN-FOE_MAX tiles from them, the rest of the army inside
  breach    {count = 5}   goblins at the map's edge; once the fort's own watch has them, every surface gate is shut (by the
                scene, where the fort leaves them open for its squads) and a hole is opened beside none of them; the gates are
                the fort's again when it is found, or after HOLE_HOLD. Goblins dead before the hole: others come
  refuge    {race}        a beast that breaks buildings, near an open gate; once those who hide are in the refuge (or after
                HIDE_MAX) it is set down inside the fort; KEEP ticks after the bridge is up it is taken off the map. (0.113)
                It is kept out of the soldiers' reach: the refuge decides, not they
  line      {count = 5}   goblins at the map's edge; taken off once the second line's bridge has been up for HOLD ticks
  reserve   {beasts = {'filling', 'wall'}}   nothing at first: the AI builds its water reserve (ai-lake-cistern), written down;
                beasts: at the beginning of each of these stages a forgotten beast near the lake, coming on
  reserve_after {what = 'destroyer' | 'low'}   the reserve stands: a breaker of buildings in its lake; or the room let down to 2/7
  held      {}            read only: what is held in this fort, by the game's own fields alone (the way back's judge)

(0.113) THE DANGER THAT LASTS. Four games gave no verdict: soldiers killed the staged minotaur in 0.2-1.1 days, before
the bridge or the stores were needed. So this beast is kept out of everybody's reach and whole: with one of the fort's
own within OFF_MIN tiles it is set down elsewhere (outside first, inside the fort once those who hide are in), its
wounds are healed, one killed all the same is followed by another. What is left to decide is the refuge: its bridge up
for KEEP ticks, and everybody in it, made thirsty and hungry as they came, drinks and eats from its own piles.

(0.115) The refuge's bridge has two reasons to go up: all who hide are in, or a danger is close (ai-defence-works,
NEAR_BRIDGE). The beast was kept FAR_MIN away until it was up, so with three of 47 still out it had neither. After PRESS
ticks it is set down as near as the second asks, and again when it walks off or nearer than PRESS_MIN.
(0.115 review) Never within OFF_MIN of one of the fort's own still on the way: then it waits (`waited`, at most WAIT_MAX),
and that time is not the bridge's (scenario_scenes _bridge). near_ticks: how long the bridge had its reason.
(0.116) The squads stand before that very bridge while the refuge is in use (planner_shelter _refuge_choke), so a place 12
tiles from every one of them may never come: after EASE_AFTER ticks of waiting a soldier may be MEN_MIN near, a civilian never.
```

```text
(0.117) The breach over and its hole still open: the ground as it was, or the next scenes would be played in a fort anybody can
walk into. Only a tile that is still what the scene made of it; the AI's own wall not built yet comes off; then the ways in anew

(0.117) what came of the loads ordered into the refuge's piles, on the whole (ai-store-watch): {ways = {fetch = {n, came}, store = ...},
piles = {{pile, have, asked, arrived, given, taken, came, lost}}}; nil: it has no pile yet, or its books can't be read

(own people cut off) those in no box who do not stand in the walk area of most of them, the sky's own aside
near: only those by that box (0.117: the refuge's bridge parts nobody from the fort who is not in or before its hall; one behind a gate shut
for the beast is the gate's affair, and read as cut off by the refuge)

HIDE_MAX (0.117: 1800 until then): the seventh game had 25 of 47 in after a day, 37 to 41 of 46 after two: the beast came in before the
eight in ten the rule asks for
UP_MAX (0.115: 1800 until then, less than the 1.6 days the rule waits before it says "not up"): the scene took its own beast off first, and
a bridge that never came up was void, "the danger was gone before the bridge could be up": both goes of the sixth game, 26 Dec, where
DF's own word for the minotaur's death is VANISH, the scene's killing

(0.118) reserve_beasts: the reserve's room of 25 tiles is full before a beast set down 45 tiles off is at the lake. While the one of the
filling is on its way the room is kept at 2/7 (LET_DOWN), till the gate is shut to it, two days at most. Its gate, the gate's watcher and
the beast's way are the AI's and DF's own. A beast the gate was shut to by name ("held") counts as met, however far it still was.
```
