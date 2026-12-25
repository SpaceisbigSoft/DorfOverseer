# The bench of 0.109.3: what each scenario tells

Started by `Work\Start bench of 0.109.3.ps1`. Four test games on copies of saves. No tokens. **Results: the last section.** Files: `Work\bench-0.109.3\<letter>\<date>-batch\batch.json`. How to read any result, and each scenario's own table: `docs/bench-0.109.2.md`.

| Slot | Save | Scenarios | Asks |
| --- | --- | --- | --- |
| D | fort A's `region4` | `ruler_scripted` | Do the ruler's buildings start and get done, now that far ravens no longer stop them? The same save failed on 0.109.2 |
| E | fort A's `region4` | `ruler_off` | The same 200 days without a ruler: did his digging slow the fort's? |
| C | fort B's `region4` | `siege`, `way=event,hold=inside`, twice | Is a breach seen and answered? (`docs/sieges.md`, the variant) |
| F | the early save (11 dwarves) | `berserk` three times, `way=set` | Nothing broken by the new counts; the log now names each soldier's job |

## What rests on the answers

| Answer | Then |
| --- | --- |
| `ruler_scripted`: held back by danger again | No step is refused for it any more: the lease waits. `ruler.danger` in the result has the days, by reason (the game's side or the brain's), and a fail or void names the most. Far birds again: the ruler stays off |
| `ruler_scripted` pass | With `ruler_hang` (0.109.2's bench): the ruler may have his one live night, if the owner says yes |
| `siege`: a fail | The reason's part first. The fort was made to let them in: a fail is about the answer, not the gates |
| `berserk` fails twice or more, or an error logged | Not released before it is understood |

Not seen on any bench: weapons first for bare soldiers, `fight_record` lines in a long run, the four inbox mends, a hall dressed by the `build` stance. Look for them in a night (`docs/watch-in-game.md`).

## Results (24 Dec 2026, 19:48 to 20:32; code 2bfae619)

| Scenario | Verdict | What it showed |
| --- | --- | --- |
| `ruler_scripted` | **pass** | 200 days, 0 dead, 0 errors. A second forge kept; a library begun and lost (a site under the cavern way's shut hatch, 0 of 142 tiles in 57 days: mended in 0.109.4); a tavern 36 of 127 tiles dug at the end, no miner kept for it (mended in 0.109.4). No start refused |
| `ruler_off` | pass | The same 200 days without him: 0 dead, 0 errors. Dug 0.4 tiles a day against 1.7 with him, 3 rooms finished against 6. One run each: he does no harm, no more is shown |
| `siege`, `hold=inside`, 1 | void | 49 came "seeking a parley" and waited 14 days at the map's edge. Let go, the squads killed 41, none lost |
| `siege`, `hold=inside`, 2 | fail, unfairly | Three goblins inside on day 13.75, dead within 96 ticks, between two looks of the AI: "did not see". 2 of the fort dead in that siege |
| `berserk` x3 | pass, **fail**, pass | The fail: two soldiers dead, each there alone; one of the three sent was drinking, two slept. Mended in 0.109.4, not yet benched |
