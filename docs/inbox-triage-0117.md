# The free detector's inbox, sorted by cause (0.117, 26 Dec 2026)

The inbox of 24 Dec 10:32: 215 open entries, made on 0.105.136 to 0.109.0. Checked against the journals and logs of the night of 24 Dec (0.109.0, forts A, B, C, F: 25.7 fort-years), the seventh game (0.115: 11 runs, 6.1 years of young forts and 0.7 of fort B), and 0.116 in `replay_answers.py` (10 states, 50 plays) and `loop_sim.py` (3 grown forts, a year each). "Mended" means the mend is named and the pattern did not come back there; no real grown fort has played 0.110 or later for long.

To close them on the PC: `python brain/suggest_inbox.py marks docs/inbox-marks-0117.json --inbox <the inbox folder>`. 11 stay open.

| Cause | Entries (seen / of it on 0.109.0) | Verdict | By what |
|---|---|---|---|
| `artifact_display` asked again and again | 1 (4845 / 0) | mended | 0.111, 37bb5484: the rule is gone, `f_artifacts` shows them |
| `threat_alert`: the alarm flips | 1 (819 / 30) | noise now | another band each time, down when it is gone, 1 to 10 days each. The true loop (one beast, every 8 days) was mended with `test_inbox2_military` |
| `threat_alert`: evil weather flips | 1 (241 / 39) | **alive on 0.115, mended in 0.117** | the bridge let everybody out after one day without a call, and a look takes 1.1 days: 8 of 11 clouds. Now two days |
| `mood_reserve`: holds, weaving, spinning | 8 (1589 / 119) | orders mended, words noise | `_weave_ok` (0.109), `_yarn_ok`, `_process_ok` (0.105.151): in vain three times, then a rest. "which can't wait for it" read as a warning |
| `siege_shop`: the search for 5x5 | 2 (523 / 42) | mended | 0.109: the search rests, a room is dug. All four forts report a siege workshop in 257 |
| Never built: "carve/smooth/engrave" | 15 (344 / 344) | mended | 0.109.1 `f_marks`; game 7: B's coffins (600 days) and statues placed again |
| Never built, all others | 51 (451 / 451) | noise of the split | one entry a kind and blocker from day 28; of 141 such lines in game 7 one was older than 56 days |
| ...told as built too early, or never | (found here) | **alive, mended in 0.117** | pieces placed again read as "built" a day later; a late piece with a builder at it was never told as built. The seen ledger reads those lines |
| Building slots full | 6 (113 / 88) | mended | 0.109.2, 34c10a44, 58c7f0e5 |
| `arrivals_leash`: burrow.lua fails | 1 (99 / 99) | mended | 0.109.1, c0c77379; game 7: 61 done, 0 refused |
| `wood_focus` on and off | 1 (148 / 148) | noise | spells of 5 to 15 days, until no tree is marked |
| `water` survey never settles | 1 (9746 / 707) | noise | a slice each cycle by design |
| Squads, gear, bolts asked in vain | 10 (348 / 198) | mended | 0.109.3, effect ledger (0.110), known before asked (0.112) |
| Leatherworks waits | 1 (51 / 51) | mended | 0.116, 156f000f: a room is dug after three refusals |
| Wells | 2 (272 / 21) | mended, unplayed | 0.116, 156f000f |
| Orders for nothing (bucket, bolts, cheese, flour) | 5 (140 / 108) | mended | 0.109.2, 0.110, 0.113 (f7736545, 6dd674e7) |
| Refused and asked again | 10 (525 / 228) | backed off | refusal streaks, effect ledger, `idle_loops_on` (0.111) |
| Same step every cycle (`fortify_post`, `cavern_way_build`, `recreation`, `food_store`) | 5 (2470 / 1310) | rests | d354e43f (0.110), `idle_loops_on`; `fortify_post` 11 times in 11 runs of game 7 |
| Bolts and books missing | 2 (95 / 43) | mended | bc461d6e (0.114); 754deed0 (0.109.4), e4438107 (0.113) |
| Seen on 0.105 only | 81 (7199 / 0) | stale | not once in the 25.7 fort-years on 0.109.0; the detector's own line is 3, for deaths 6 |
| Barefoot | 1 (19 / 19) | **open** | on 0.115 too: B, 7 to 10 of 90 for a month, four rules quiet |
| A first workshop does not stand | 7 (23 / 23) | **open** | on 0.115 too: forge, smelter, wood furnace of young forts, their level over 56 days in digging |
| Deaths: other enemy, were, thirst inside | 3 (136 / 19) | open | judged in the games |

**Rules that undo each other** (loop_sim, 0.116): 15 pairs. None is a quarrel of two rules in a real game: raids, sized digging crews (down only after 7 days), a hall crew changing halls or sent home by an alarm. `dig_crew` 0 and back up after 2 to 3 days: twice in 6.1 years.

**New from game 7, not in the old inbox:** pieces of the refuge vanish unbuilt 1 to 7 days after they are placed: 13 beds in two runs, and its lever twice; each is ordered anew. The cause is not known (no builder's message, no rule's action beside it). The journal's "gone" line now says how the piece stood at the last look.

**The detector (0.117):** refusals count when three fall within 10 game days, orders within 84 (a quick game runs a year in the hour it measured); a state that ends because its cause is gone is no flip unless it is back within 3 days; "can't wait" and counts that move are no warning; looks by design are left out; never built is one entry a blocker, from day 56, or three pieces gone. Game 7: 52 entries before, 10 now; the last three hours of 24 Dec: 14.
