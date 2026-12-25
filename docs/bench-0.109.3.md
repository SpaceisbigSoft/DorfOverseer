# The bench of 0.109.3: what each scenario tells

Started by `Work\Start bench of 0.109.3.ps1`. Four test games on copies of saves. No tokens. **No result is written here yet.** Results: `Work\bench-0.109.3\<letter>\<date>-batch\batch.json`. How to read any result, and each scenario's own table: `docs/bench-0.109.2.md`.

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
