# An old fort takes the new version (0.114, read again for 0.118 on 27 Dec 2026)

**The owner's page for the day itself: `docs/install-0118.md`.** This file: what is known and why.

All six forts have 0.109.3 installed and take 0.118 in one step, **one fort alone first, B**; the saves of A, B, C and F were last played by 0.109.0. What happens was replayed from their real memory and last
reports (`python tools/upgrade_replay.py --state <report> --memory <memory.json> --days 60`; `--tree`/`--json`/`--against` compare
with an older checkout), and it was seen: **40 test games of 26 and 27 Dec (0.117 and 0.118) began on a copy of B's last save with its old memory**, on the very day the real B stopped (21 Malachite 257).
None had a `Traceback`, a failed cycle or a part not loaded.

**What is carried over.** Everything. The Python memory only gains fields: 216 to 219 working ones, none lost in A, B, C or F (60 days replayed, `tests/test_118_release_step.py`). The ledger is the same.
**The rules and sliders:** of B's 109 settings the new Lua read 108 as they were; Militarism went from 150 to 124, and one is new (`taverns`: private, as it was).
59 new keys in the save; one is left behind (0.118: `ai-overseer/bait`, the old bait room's place; none of the four forts had one). Each begins empty, and what counts days (bodies, bare grazers, digging nobody touches) counts from the first look, not from year 0.
Long waits after refusals begin anew with the new version. (0.117) So do the attempt
ledger's, which until 0.116 stayed: the work leash, refused for a fault mended since, rested for 265 to 337 more days, the inner depot 337, cheese 75 to 318. Each (3 to 6 a fort) is
tried once more, one a day, the longest first; refused again it rests as long as before. Log: "Upgrade: 5 step(s) the version before gave up for a time are tried once more". Off: `upgrade_ask_again_on`. An old `config.json` lacks every new key: the ruler stays off, nothing on trial
is switched on. Three defaults did change: the work leash is on (outdoor work within 40 tiles of the gates), fewer trees are felled
on angry land, and rubbish outside is looked at every 2 days, not 28.

**The first day.** By replay (four cycles; a third are the same few asked again, as a replay answers nothing back):

| Fort | Actions, old version | 0.118 | What stands out |
|---|---|---|---|
| A | 12 | 33 | a fourth barracks begun (the old one asks it too); a moat asked for, which the river's level forbids (the game says no); one possessed dwarf is served |
| B | 26 | 44, by the new Lua's own report 48; in the 40 games 30 to 32 | some 3,000 smoothing marks set aside, a storage level (day 0 to 8), three orders that stood for 50 days cancelled, a raid of ten on day 1 |
| C | 44 | 57 | eight stuck orders cancelled (most stood for 76 days or more), a field of 30 tiles outside, steel axes and iron mail for 5; 22 soldiers were away on a raid |
| F | 13 | 31 | joins corridors on its levels, 3 trees marked |

The first 40 of each fort, one by one: made with `tools/upgrade_replay.py`. **Nothing drastic in any of them** (the test above holds it for three days): nobody drafted or sent away, no gate shut, no seal opened,
no level given up, no building taken down. The old Lua's reports lack some 45 sections, so in A, C and F about twenty more switches of day 0 come on top, as in B's games:
the watchers for wells, seal, fights and arrivals, the defence's switches, bodies, children's chores, fields, bins. An hour is some 200 game days (32 in ten minutes in one game, 279 in 69 minutes in another).
Levels half dug go on: what 0.109.3 gives up after 56 days (A's storage, F's tombs) has its jobs renewed. What the game refused as a fact of the map is no longer asked for each day.
In one game (B's copy, 609 days on 0.118, armies sent at it on purpose; 99 dwarves became 86) the gates were armed when 32 enemies came on day 9 and opened again after; the alarm fell on day 19.

**The army.** All four forts are short of workers: 22 to 32 in 82 to 101 adults, with 66 to 73 soldiers. So soldiers go home first: at most 6 a week from day 0, and on day 2 **one green squad of up to ten whole**, if the AI made it
(seen in B's games: squad 201, mean skill 1.5; the replay of an old report can't show it, for the report doesn't say who made a squad). By the replay A stands at 55 on day 14, B at 51 and C at 55 on day 15, F at 52 on day 22.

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

**Not shown by this.** Reports of A, C and F lack the new sections (only the new Lua writes them), and nothing in a replay answers back. No copy of A, C or F was ever played, and no game was eased: B's copies began
all steps of the table on their first day, which is more at once than the real B will meet. Of D and E, which rest, no memory or report was read: start them last, one at a time. A
game should show it once: `long` on a copy of B, 60 days, with `"switches_on": ["upgrade_ease_copies_on"]`.

**Which fort first: B.** Its very save has been read by the new Lua 40 times; for the others that is still to be seen. Nothing threatened it when it stopped. Against it: the test games copy `D:\DF-B\save\region4`, which moves on
once B plays: they need the copy of step 6 as their source, or a stop. **Then A** (no danger near, 1,408 drink; two insane, a mood on), **C** (three squads, 22 soldiers, were coming home from a raid), **F last** (22 workers in 96 adults, drink 743, a great danger on the map when it stopped, a werellama among its own).

## The release, step by step

"Claude" and "you" say who does it. Stop at the first step that doesn't end as written.

1. Claude: the last bench game is read, and nothing in it speaks against the release. All lanes merged, nothing uncommitted.
2. Claude: `python tools/release_prep.py 0.118.0 --changelog "..."` on the merged branch. It ends with "0 broken, 0 red: ready to commit". (Tried dry on 27 Dec: so it ends, in two minutes.) It sets the number in
   `brain/expected_bridge.py` and every Lua file (they say 0.110.0 until then), makes `docs/bench-0.118.0.md`, turns `docs/overnight.md` and the changelog over.
3. Claude, by hand: the "TO DO BY HAND" lines it prints. In `docs/overnight.md` the way back goes to **0.109.3** (`6b0f949a`), and its table names what the new version holds in a fort.
4. Claude: the whole suite in the cloud, then on the PC (`run_tests`, `branch`) when it is free. Commit; one squashed commit on `main`, the version in its title; push.
5. You: every keeper stopped (S, then Y), every game saved and closed. No bench, no test run.
   Stopping a keeper opens the AI's gates, unless an enemy is in reach: a fort left alone is never shut in (0.109.3 does it too).
6. You: back up, the block in `docs/install-0118.md` (B's saves without the bench's copies, `config.json`, `logs\forts`, `logs\last-fort.json`). The same for each fort before its own first start. **The way back begins with these.**
7. Claude: `release` (version, head). It ends with six lines `md5 all match`, `EXIT 0`, and in the verify six lines `0 differ`. No file of 0.109.3 is gone in the new version, so nothing old is left behind. The files go into all six folders; then `DF-AI\logs\forts-on.txt` says `B`, so that neither the window nor the watchdog starts another fort.
8. You: `docs/overnight.md` of the new version, block 1 (the check: the version twice in each folder), then block 2 (the launchers: a delivery doesn't bring them).
9. `config.json` needs nothing. A key it lacks has its default; the ruler stays off; nothing on trial is switched on. `python brain\setup_check.py` in a fort's folder says what is missing
   (with the game closed only that the game is not running).
   Memory (0.115): a fort nobody has measured counts as 5 GB, and 2 stay free. Four forts need 22 GB free, all six 32. What doesn't fit is not started, and the window says
   which and why; the first in `DF-AI\logs\forts-on.txt` go first. After an hour of play the measured figure counts: press R then. Off: `"switches_off": ["memory_check_on"]` in DF-AI's `config.json`.
10. You: **one fort alone, B**, block 3, for ten minutes at least. Right: `Connected: bridge 0.118.0`; `Upgrade: new to this fort, begun one after another over 45 days`; `Upgrade: 5 step(s) ... tried once more`;
    `Preset: War-hold's Militarism 150 -> 124`; proposals. Wrong: `Traceback`, `nothing is acted on` (the game or the keeper still runs the old files: close and start both), `feature ... not loaded`, `holds no run id`.
11. Claude reads B's log. In DFHack's console, once: `ai-bridge modules`. After a day of play without a fault A, then C, then F, one at a time.
12. After a day of play: a quarter of an hour covers all the steps of the table above; read `python tools\morning.py <folder>`.

## The way back to 0.109.3

`docs/overnight.md`, "Back to 0.109.3", step by step: keepers stopped, games open, `way_back.py --go`, save, close, deliver 0.109.3, move the new files aside. Or, simpler and surer in the first days: 0.109.3
delivered and the backup of step 6 put back; what the fort lived since is lost (`docs/install-0118.md` has the steps).
**0.109.3 has a fault of its own that 0.118 mended:** with two caravans at the depot a trade can crash the game (the night of 27 Dec showed it on a new fort). Go back for something worse than that.

The AI's memory goes back without loss: 0.109.3 reads what 0.115, 0.116 and (four replayed ones, 30 days) 0.118 wrote, keeps the fields it doesn't know, and plays on for 20 to 30 days without a fault.
In the fort itself the new version holds things the old one never lets go; `way_back.py` does. (0.117) It now also lets go what came after 0.110: soldiers on free days (all labours off), soldiers with an order of their own at a gate,
squads of which a part trains, a barracks lent for the month of work, children let off chores. (0.118) New since: diggers who mend in the crew and "only farmers harvest" go with the digging crew;
an order given to one magma shop, a stack of bolts kept for the bolt thrower and an animal chained in the bait room stay and do no harm. **No game has gone back yet.**
