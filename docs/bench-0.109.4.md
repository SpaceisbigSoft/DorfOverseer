# The bench of 0.109.4: what each scenario tells

Started by `Work\Start bench of 0.109.4.ps1`. Four test games on copies of saves. No tokens. Results: `Work\bench-0.109.4\<letter>\<date>-batch\batch.json`. How to read any result: `docs/bench-0.109.2.md`.

| Slot | Save | Scenarios | Asks |
| --- | --- | --- | --- |
| D | fort A's `region4` | `ruler_scripted` | Do his halls get a site the dwarves reach, miners, furniture, and end "met"? 0.109.3: one of three kept |
| C | fort B's `region4` | `siege`, `way=event,hold=inside`, three times | Is a breach seen by the watch and answered? A parley: is it told? |
| E | the early save (11 dwarves) | `berserk` three times, `way=set` | Do they arrive together? Does waking work: `wake`, `woke` or `sleeps on` in `hunt.log` |
| F | the early save | `berserk` three times, `way=set` | The same: six runs say more than three |

## What rests on the answers

| Answer | Then |
| --- | --- |
| `berserk` fails twice or more of six, or an error logged | Not released before it is understood |
| `ruler_scripted` pass with a hall met | The ruler may have his one live night, if the owner says yes |
| `siege` fail | The reason's part first |

## Results (24 Dec, 21:19 to 22:12; commit 106be723)

| Slot | Outcome | What was seen |
| --- | --- | --- |
| D `ruler_scripted` | fail | 200 days, nobody dead. Three leases met: bolts (by the everyday rules), a second forge, and the first hall, a library. Failed on one mark: the fort's own digs 0.8 tiles a day beside his, 1.7 without (under half). The mark compared unlike days: on most of his the fort had only a well shaft open (levels alone 2.1 against 3.6; corrected in 0.109.5) |
| C `siege` 1, 3 | void | the army asked for a parley and waited |
| C `siege` 2 | pass | first breach seen and answered: 50 invaders killed, nobody dead |
| E `berserk` | pass, fail, pass | two soldiers dead in the fail |
| F `berserk` | pass, fail, fail | two soldiers dead in each fail |

Berserk three fails of six: not released. Cause: they came at him one by one. Changed after this bench (they gather close by and go in together); benched again, berserk alone, twelve runs: `Work\bench-0.109.4b`.
