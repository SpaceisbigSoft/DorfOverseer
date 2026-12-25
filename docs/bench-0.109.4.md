# The bench of 0.109.4: what each scenario tells

Started by `Work\Start bench of 0.109.4.ps1`. Four test games on copies of saves. No tokens. **No result is written here yet.** Results: `Work\bench-0.109.4\<letter>\<date>-batch\batch.json`. How to read any result: `docs/bench-0.109.2.md`.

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
