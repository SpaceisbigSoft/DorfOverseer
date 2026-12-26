# An old fort takes the new version (0.114)

Forts A, B, C and F run 0.109.3 and will take 0.114 in one step, unattended. What happens was replayed from their real memory and last
reports (`python tools/upgrade_replay.py --state <report> --memory <memory.json> --days 60`; `--tree`/`--json`/`--against` compare
with an older checkout) and read in the four games of 25 Dec, which all began on a copy of B with its old memory.

**What is carried over.** Everything. The Python memory only gains fields. The ledger is the same. 46 new keys in the save, none renamed or
dropped: each begins empty, and what counts days (bodies, bare grazers, digging nobody touches) counts from the first look, not from year 0.
Long waits after refusals begin anew with the new version. An old `config.json` lacks every new key: the ruler stays off, nothing on trial
is switched on. Three defaults did change: the work leash is on (outdoor work within 40 tiles of the gates), fewer trees are felled
on angry land, and rubbish outside is looked at every 2 days, not 28.

**The first hour** is some 200 game days (32 in ten minutes in one game, 279 in 69 minutes in another). Its first day has 32 to 53 actions, against 18 to 39 with the old version. Most only switch things on:
the watchers for wells, seal, fights and arrivals, the defence's switches, cavern rules, hospital doors, squad names. A few orders of 1 to 20
pieces (flasks, bags, cheese). No drafts, no expulsions, no seal opened, no level torn down. Militarism of a War-hold falls once from 150 to 124.

**The army.** All four forts are short of workers: 22 to 32 in 82 to 101 adults, with 66 to 73 soldiers. So soldiers go home first: at most 6 a
week from day 0, and on day 2 one green squad whole, if the AI made it. A, B and C reach the number they want (51 to 55) in about 16 days.
The old version sent up to 14 a week. (0.115) So does F (57 by day 16): its "berserk dwarf" was a werellama walled in for the full moon, who holds nothing any more. The number wanted is the army rules' affair; if it changes, this pace holds.

**Too much at once, mended.** In the games the first five days brought crews for digging, halls and benches out of 29 free hands, all fields
planned anew, an archers' room and larger homes. In a fort over a year old these now begin one after another, two days apart at least, none
while the alarm is up (but never more than 42 days late). Until its day a rule is switched off, which is exactly the old behaviour:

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

**Not shown by this.** Reports of A, C and F lack the new sections (only the new Lua writes them), and nothing in a replay answers back. A
game should show it once: `long` on a copy of B, 60 days, with `"switches_on": ["upgrade_ease_copies_on"]`. Upgrade one fort first and
read its log for a day; back the save up before.
