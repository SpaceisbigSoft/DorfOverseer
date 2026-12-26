# An old fort takes the new version (0.114, read again for 0.117)

All six forts have 0.109.3 installed and will take the next release (0.116 or 0.117) in one step, unattended; the saves of A, B, C and F were last played by 0.109.0. What happens was replayed from their real memory and last
reports (`python tools/upgrade_replay.py --state <report> --memory <memory.json> --days 60`; `--tree`/`--json`/`--against` compare
with an older checkout) and read in the four games of 25 Dec, which all began on a copy of B with its old memory.

**What is carried over.** Everything. The Python memory only gains fields (read and written by 0.116, not one value of the four memories differs). The ledger is the same.
52 new keys in the save, none renamed or dropped: each begins empty, and what counts days (bodies, bare grazers, digging nobody touches) counts from the first look, not from year 0.
Long waits after refusals begin anew with the new version. (0.117) So do the attempt
ledger's, which until 0.116 stayed: the work leash, refused for a fault mended since, rested for 265 to 337 more days, the inner depot 337, cheese 75 to 318. Each (3 to 6 a fort) is
tried once more, one a day, the longest first; refused again it rests as long as before. Log: "Upgrade: 5 step(s) the version before gave up for a time are tried once more". Off: `upgrade_ask_again_on`. An old `config.json` lacks every new key: the ruler stays off, nothing on trial
is switched on. Three defaults did change: the work leash is on (outdoor work within 40 tiles of the gates), fewer trees are felled
on angry land, and rubbish outside is looked at every 2 days, not 28.

**The first hour** is some 200 game days (32 in ten minutes in one game, 279 in 69 minutes in another). Its first day has 30 to 56 actions, against 12 to 44 with the old version (four cycles; a third or more are the same few asked again, as a replay answers nothing back). Most only switch things on:
the watchers for wells, seal, fights and arrivals, the defence's switches, cavern rules, hospital doors, squad names. A few orders of 1 to 20
pieces (flasks, bags, cheese). No drafts, no expulsions, no seal opened, no level torn down. Levels half dug go on: what 0.109.3 gave up after 56 days (A's storage, F's tombs)
now has its jobs renewed and miners kept for it. The magma workshop, moat and irrigation the game had refused are no longer asked for each day. Militarism of a War-hold falls once from 150 to 124.

**The army.** All four forts are short of workers: 22 to 32 in 82 to 101 adults, with 66 to 73 soldiers. So soldiers go home first: at most 6 a
week from day 0, and on day 2 one green squad whole, if the AI made it. A, B and C reach the number they want (51 to 55) in about 16 days.
The old version sent up to 14 a week. (0.115) So does F (57 by day 16): its "berserk dwarf" was a werellama walled in for the full moon, who holds nothing any more. The number wanted is the army rules' affair; if it changes, this pace holds.

**Too much at once, mended.** In the games the first five days brought crews for digging, halls and benches out of 29 free hands, all fields
planned anew, an archers' room and larger homes. In a fort over a year old these now begin one after another, two days apart at least, none
while the alarm is up (one 42 days late begins all the same, still two days after the last). Thirst is the exception: the fields begin at once. Until its day a rule is switched off, which is exactly the old behaviour:

| Day | Begins | Day | Begins |
|---|---|---|---|
| 2 | a green squad sent home whole | 14 | archers' rooms, bolt throwers |
| 4 | unhappy captains relieved | 20 | free days for resting squads |
| 6 | a digging crew | 23 | a crew that finishes halls |
| 8 | the season's fields as a whole (at once when drink is short) | 28 | larger homes, the court's rooms |
| 10 | tiny squads joined | 35 | wood from the caverns |
| 12 | a crew for the benches | 42, 45 | given-up landmarks; the zoo |

All of it is over in about a quarter of an hour of real time. Never eased: whatever answers danger, thirst, hunger, wounds, moods, a hole in the wall. The log says "Upgrade: new to this fort, from today: ...".
Off: `"switches_off": ["upgrade_ease_on"]`, then all at once. Fresh forts and scenario copies are not eased. A later release adds a line to
`STEPS` in `brain/planner_ease.py`; an old fort then eases that line alone.

**The first month and after.** Rooms, a well, a storage level, a small quarry, a shrine: two to four works in the first month, as before.

**Not shown by this.** Reports of A, C and F lack the new sections (only the new Lua writes them), and nothing in a replay answers back. The
games since 25 Dec began on copies of B, whose save the new Lua read without a fault; no copy of A, C or F was ever played, and no game was eased. Of D and E, which rest, no memory or report was read: start them last, one at a time. A
game should show it once: `long` on a copy of B, 60 days, with `"switches_on": ["upgrade_ease_copies_on"]`.

## The release, step by step

"Claude" and "you" say who does it. Stop at the first step that doesn't end as written.

1. Claude: the last bench game is read, and nothing in it speaks against the release. All lanes merged, nothing uncommitted.
2. Claude: `python tools/release_prep.py 0.117.0 --changelog "..."` on the merged branch. It ends with "0 broken, 0 red: ready to commit". It sets the number in
   `brain/expected_bridge.py` and every Lua file (they say 0.110.0 until then), makes `docs/bench-0.117.0.md`, turns `docs/overnight.md` and the changelog over.
3. Claude, by hand: the "TO DO BY HAND" lines it prints. In `docs/overnight.md` the way back goes to **0.109.3** (`6b0f949a`), and its table names what the new version holds in a fort.
4. Claude: the whole suite in the cloud, then on the PC (`run_tests`, `branch`) when it is free. Commit; one squashed commit on `main`, the version in its title; push.
5. You: every keeper stopped (S, then Y), every game saved and closed. No bench, no test run.
   Stopping a keeper opens the AI's gates, unless an enemy is in reach: a fort left alone is never shut in (0.109.3 does it too).
6. You: back up. For each fort that plays: the game's whole `save` folder, and of its folder in Documents `config.json` and `logs\forts`. **The way back begins with these.**
7. Claude: `release` (version, head). It ends with six lines `md5 all match`, `EXIT 0`, and in the verify six lines `0 differ`. No file of 0.109.3 is gone in the new version, so nothing old is left behind.
8. You: `docs/overnight.md` of the new version, block 1 (the check: the version twice in each folder), then block 2 (the launchers: a delivery doesn't bring them).
9. `config.json` needs nothing. A key it lacks has its default; the ruler stays off; nothing on trial is switched on. `python brain\setup_check.py` in a fort's folder says what is missing
   (with the game closed only that the game is not running).
   Memory (0.115): a fort nobody has measured counts as 5 GB, and 2 stay free. Four forts need 22 GB free, all six 32. What doesn't fit is not started, and the window says
   which and why; the first in `DF-AI\logs\forts-on.txt` go first. After an hour of play the measured figure counts: press R then. Off: `"switches_off": ["memory_check_on"]` in DF-AI's `config.json`.
10. You: **one fort alone, F**, block 3, for ten minutes at least. Right: `Connected: bridge 0.117.0`; `Upgrade: new to this fort, begun one after another over 45 days`; `Upgrade: 3 step(s) ... tried once more`;
    `Preset: War-hold's Militarism 150 -> 124`; proposals. Wrong: `Traceback`, `nothing is acted on` (the game or the keeper still runs the old files: close and start both), `feature ... not loaded`, `holds no run id`.
11. Claude reads F's log. In DFHack's console, once: `ai-bridge modules`. Then A, B and C.
12. After a day of play: a quarter of an hour covers all the steps of the table above; read `python tools\morning.py <folder>`.

## The way back to 0.109.3

`docs/overnight.md`, "Back to 0.109.3", step by step: keepers stopped, games open, `way_back.py --go`, save, close, deliver 0.109.3, move the new files aside. Or, simpler and surer in the first days: 0.109.3
delivered and the backup of step 6 put back; what the fort lived since is lost.

The AI's memory goes back without loss: 0.109.3 reads what 0.115 and 0.116 wrote (eleven memories of the bench games, four replayed ones), keeps the fields it doesn't know, and plays on for 20 to 30 days without a fault.
In the fort itself the new version holds things the old one never lets go; `way_back.py` does. (0.117) It now also lets go what came after 0.110: soldiers on free days (all labours off), soldiers with an order of their own at a gate,
squads of which a part trains, a barracks lent for the month of work, children let off chores. **No game has gone back yet.**
