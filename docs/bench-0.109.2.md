# The bench of 0.109.2: what each scenario tells, and how to read it

Started by `Work\Start bench of 0.109.2.ps1` (24 Dec 2026, code `a09c927a`): four test games on copies of saves. No tokens.
**Results: the last section.** Files: `Work\bench-0.109.2\<letter>\batch.json`, and one file for each run beside it.

| Slot | Save | Scenarios |
| --- | --- | --- |
| D | fort A's `region4` | `ruler_scripted`, `ruler_hang` |
| F | fort A's `region4` | `first_hospital`, `first_books`, `first_display` |
| E | the early save (11 dwarves) | `berserk` three times, `way=set` |
| C | fort B's `region4` | `siege` with `way=event`, then with `way=march` |

**C's two ways don't overwrite each other:** each batch writes into a dated folder of its own (`C\<date>-<time>-batch\`), with its own `batch.json` and `1-siege.json`. A result's `args` says which way it was.

## Reading any result

- **pass**: the thing was seen to work, once, in that save. **fail**: it was put to the test and did not. **void**: no evidence either way; never count it as a pass or as a fault of the AI.
- Read `outcome`, `reasons`, then `deaths_by_cause`, `other_dangers`, `trouble`. A "danger of the game's own" may be the real cause.
- `trouble` with a source save changed, a lost game or an unread log turns any verdict into void.
- `lua` must name the slot's own folder, or it tested other code.

## siege (140 days at most; the army has 56 to come)

DF's own army, not invaders set down by us. `event` asks DF for an attack by up to four civilisations in turn; `march` leads a goblin army that is already on the road to another site here. Both change the copy's difficulty and make war.

| Outcome | Means |
| --- | --- |
| pass | A real siege got inside; alarm within a day; the AI told the breach within a day and answered within three; a quarter dead at most; nobody left inside |
| fail | The reason names which of these broke: "the fort fell", "no alarm", a breach "did not see" or "not answered", still "inside at the deadline" |
| void, "the fort HELD" | Good news for the gates. The answer to a breach is still untested |
| void, no army | "DF sent no army", "no army reached the map": tells about DF and the distance, nothing about the AI. If the event does this and the march arrives, use the march from now on |
| void, others | Only a raid, or gone within half a day; for `march`, "no goblin army is on its way" when the world has none to lead |

Worth reading in every outcome, in `reasons` and `timeline`: how many came, of which races and roles, tiles dug, through what their paths led, and whether the gates stood shut at the breach. It is the first look at a real siege here. If the game crashes in `march`, that way is out; it is only a copy. `docs/sieges.md` has the rule in full.

## ruler_scripted (200 days, played whole)

The free chooser rules in place of a model: does a ruler's plan get built without harming the fort?

| Outcome | Means |
| --- | --- |
| pass | A lease opened, the game took its steps, at least one promise met or half met **by its own work**; nobody dead of hunger, thirst or neglect; 2 drinks and 2 meals a head at the end; no error logged; its digging did not halve the fort's own |
| fail | "no lease was opened"; "no step of theirs was taken" (the most frequent refusal is named); "no promise was kept"; "slowed the fort's"; a death of neglect, or an error |
| void | "no lease came to its own end" (it tells how far it got: a time too short, not a fault); the ruler did not run as `scripted`; a danger of the game's own and no lease |

- It says nothing about how well a **model** would choose, nor what it costs.
- "can't be told from this run alone" about the digging: not a flaw. `ruler_off` on the same save is the other half and is not in this bench, so "better or worse than without a ruler" stays open.

## ruler_hang (60 days)

A made-up model that never answers. Do the fort's cycles wait for it?

| Outcome | Means |
| --- | --- |
| pass | The call hung and was given up, and the cycles kept their pace meanwhile |
| fail | "a cycle waited" (60 s or more, and twice the longest without a call); "held the cycles up"; "came slower"; "never given up"; an error logged |
| void | The model was never asked, or fewer than 5 cycles with a call out or without: nothing compared |

A fail here forbids `ruler_mode: live` in any fort. A pass allows the next step only: a live trial, which the owner decides.

## first_hospital, first_books, first_display

Features built and never seen to work. One effect in the report is a pass; all three are played to the deadline before a fail. For all: a danger of the game's own turns a fail into void; `first.bundle` holds the rows and journal lines to read a fail by.

| Scenario | Staged, days | pass | fail tells |
| --- | --- | --- | --- |
| `first_hospital` | 6 bags and gypsum, 35 | Short of nothing by DF's count **and** none of its goods still waiting to be carried | "still short of ..." (not made), or "full by DF's count, and still to be carried in" (made, not brought) |
| `first_books` | 10 sheets, 56 | A work written or copied by a citizen since the sheets came; books that were there before don't count | Works, paper and posts as they stand: no scribe, no paper, or both there and nobody wrote |
| `first_display` | nothing, 28 | One artifact more on display than at the start | "no display was built", or one stands and the artifact did not come |

**`first_hospital` will most likely be void at once on this save:** "its hospital is short of nothing already". Fort A's last report (winter 257) says so by DF's count, though none of its 5 bags of plaster lay inside, and that check does not look at what is still to be carried. Such a void says nothing about the carrying; it needs a save whose hospital is short, or the check mended.

**What the carrying of 0.109.2 is worth** stands in the last words of a fail, and for all three in the bundle's `carry`: `came` of `tried` (jobs marked "do now") against `plain_came` of `plain` (those left alone). Marked ones come more often: it helps. Nine ended and none came: the AI stops asking by itself, and `carry_first_on` may go off. `tried` 0: not tested, whatever the verdict. A pass with `tried` 0 is the haulers' own doing.

## berserk, way=set, three times (14 days at most)

One of eleven made berserk by writing his mood, as the old bench did: quick, no real mood run out. It asks what the new rules do for the people round him (two died in each run of 24 Dec, 16:41 and 16:43).

| Outcome | Means |
| --- | --- |
| pass | He is dead, or out of everybody's reach; one other dead at most |
| fail | Two or more others dead; "still about"; "shut in, not killed" (safe, but not what was asked) |
| void | The madness did not hold or was never read back |

- Count all three; chance is large. The replay on guessed blows had 5 of 16 and 0 of 16 runs with two or more dead, so one fail of three is no surprise and three passes are no proof.
- Beside the verdict stands "loose N ticks: N with people near, N at somebody; the first soldiers sent after N". In the two old runs the order came after 305 and 361. Near 100 is what the change is for; the number tells more than the verdict.
- `hunt.log` has `at once` (who went and why) and `turned back` (a civilian sent the other way). `turned back` absent: that part was not tested.
- "no order seen" beside a pass: he died by other hands; the soldiers' part was not tested.

## What rests on the answers

| Answer | Then |
| --- | --- |
| `berserk` fails twice or more, or the ruler's runs log errors | not released before it is understood |
| `siege`: a fail | the reason's part first (alarm, telling, answer); a night may still go, as no siege has ever reached these forts |
| `ruler_*` | the ruler is off in every fort: a fail holds back the ruler, not the night |
| `first_*`: a fail | the feature stays unproven; no reason against a night |

Not played here: `goblins`, `were_inside`, `two`, `beast_gate`, `birds`, `leash` (their last results are 0.109.1's: `docs/bench-0.109.1.md`).

## Results (24 Dec 2026, 18:37 to about 19:40)

| Scenario | Verdict | What it showed |
| --- | --- | --- |
| `berserk` x3 | pass x3 | He was dead on day 0.14, 0.68, 0.06; one other dead in the first (a soldier sent at him). Soldiers sent after 53, 328, 3 ticks; the 328 were a wait with him shut in alone |
| `siege` event | void, the fort HELD | DF sent 50 (44 goblins, 6 dwarves of theirs) from 36 tiles, on the map on day 5.25. The squads went out at a judged 1.2x and killed 47 by the saga's lines (34 by the siege summary, written earlier); 0 dead; nobody got in |
| `siege` march | void | No goblin army was on its way to a site in that save |
| `first_hospital` | pass | All goods carried in by day 8.8; 22 of 23 jobs marked first came, 8 of 11 unmarked |
| `first_books` | void | Nothing written in 56 days with paper, scholars and a scribe there; the ravens make it void. Still unproven |
| `first_display` | pass | A fourth artifact on show on day 12.7 |
| `ruler_scripted` | **fail** | "no promise was kept": 30 of 30 building starts refused, "a danger is about", for five ravens at the map's edge that the brain rightly took for calm. Nothing was dug. The fort was well: 0 dead, 0 errors, 11.9 drinks and 49 meals a head. Mended in 0.109.3 |
| `ruler_hang` | pass | 3 calls hung, 2 given up; 13.7 s from cycle to cycle with a call out, 14.8 without, the longest 24.7 and 22.6 |
