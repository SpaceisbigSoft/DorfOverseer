# What no game has shown yet, and the cheapest scene for each (0.111)

Each game costs about 80 seconds to load, whatever it proves. So: one game, many scenes. Rows come out of this list when a result file
shows them. All commands below are the bench's `gauntlet` (docs/gauntlet.md); only the switches of that one game are changed
(`--switches-on`, or the scene's own), never a fort's `config.json`.

Seen on 25 Dec 2026 (four games, copies of fort B): goblins, two shut out, the walking dead, a surface fire, the snatcher, the patient, a soldier
wounded outside, bodies, the killed overseer, the killed keeper: passed. The vampire: failed in both its games, and alone (sent away, never went; then taken back for a cell). `breach`
and `thief_night`: void twice each by their staging, mended in 0.112: the scene shuts the gates itself once the fort's watch has the goblins, and
brings others if the first are dead; the night is made (six in ten made drowsy, the thief comes when 15% sleep: a fort's own share is about 5%, never 10%).
`refuge` and `line` were being played as this was written.

Seen in the fourth game (0.112, evening of 25 Dec, fort B): the thief at night, an ambush, a beast before the gate, a raid of twenty, the killed
keeper: passed. The hole: found and walled in both goes, but 14 to 23 days after the wall was ordered in the first, 5 at most in the second. The
vampire's cell and the birds: only when played alone. The refuge: built in about 100 days of ordinary play, up to 45 of 48 inside; its bridge never judged
(four times the Minotaur was dead first; since 0.113 it is kept out of the soldiers' reach). World screen: a raid home with 9 things, one exploration,
one first contact. `stranded`, `beast_cavern`: void (staging, mended in 0.113). Row 1's `breach vampire birds stranded beast_cavern` are to be played again.

## The games, in this order

| Game | `--dangers` | Shows | About |
| --- | --- | --- | --- |
| 1 | `breach thief_night stranded ambush beast_surface beast_cavern birds raid20 vampire keeper_killed way_back` | a hole found and closed; a thief at night; six dangers no gauntlet has played; the vampire's cell; the way back | 45-60 min |
| 2 | `cavern_open beast_choke beast_bait` (0.117: the Drop never with the gallery: a way's one tunnel takes one of them) | the cavern way finished and shut; the archers' gallery; the bait room (all hurried on by the scene, the squads kept in) | 20-35 min |
| 3 | `refuge refuge_stocked line --together` | the refuge filled by the haulers, filled by hand, the second line; all dug and built at once by the scene | 25 min |
| 4 | `reserve reserve_destroyer reserve_low`, then `reserve_beasts` in a game of its own (Rules "open caverns" not "never") | the water reserve | 60 min, 35 min |
| 5 | `beast_drop beast_ambush` (0.117: one game; never the bait room with the ambush: both draw the same beast) | the falling slab in the cavern way; the fall in the pit outside | 20-35 min |
| 6 | `caravan mood were_inside thirst siege` | what takes a season | 75 min |
| 7 | `ground --armies 8` | DF's own armies, a save and a load in the middle | a night |
| 8 | `tools\launch\Start a night of tests.bat` (0.117, docs/night-plan-0117.json): thirteen `long` jobs in four games, copies of fort B | what a `long` can show of the tables below: as shipped for a year; thirteen switches on trial; five fort types. The replay of B's reports of 26 Dec says the grand plan, the mist and the water reserve are asked for there; the drop, the choke, the magma and the pump are not | a night |

Game 1, whole (no switch is changed in it). Its first danger is never played again alone: a fail of `breach` stands. Leave `vampire` out if the cell is not mended yet:

```powershell
$slot = "$HOME\Documents\DFBench-0.110"
$out = "$HOME\Documents\Claude Project Creation Logs\Dorf AI Overseer\Work\gauntlet-0.110"
python "$slot\brain\scenario_bench.py" gauntlet --slot-dir $slot --game-dir 'D:\DF-Bench' --save 'D:\DF-B\save\region4' --out "$out\next.json" --dangers breach thief_night stranded ambush beast_surface beast_cavern birds raid20 vampire keeper_killed way_back
```

Read in it: `breach`: `pulls`, `bands` and `why` in its scene; `thief_night`: `staged.night` (how many were made drowsy) and `staged.asleep`. In the log: no "rule select failed";
`carry_first` with `"shops": true`; the alarm down sooner after the last enemy is dead (it took 1.2 to 1.8 days).

"About" is calculated from 0.2 real minutes a game day and a minute between two dangers, not measured. The `works_*` scenes need forts of their own (a brook,
magma): lanes brook, magma and power say which.

A new fort (0.113): none has been founded since 23 December. The bench can't embark, but it can play a copy of the untouched embark each game
keeps in `first-save` (what `fresh_fort` puts back). 340 game days, about 70 to 100 minutes, a game of its own:

```powershell
python "$slot\brain\scenario_bench.py" run --scenario found --slot-dir $slot --game-dir 'D:\DF-Bench' --save 'D:\DF-B\first-save\region4' --out "$out\found.json"
```

It passes when stairs, still and kitchen, a depot, goods and beds came no later than in forts A, B, C and F, nobody went hungry, thirsty or away
while they were under ten, and one died at most; a fail names each goal missed with its day. Other ground: give it a save made by hand right after the
embark. Without a game: `python tools\first_years.py --state <first report> --base <older checkout>`.

The same year as one of the six fort types (0.115): the untouched embark has no type at all, and so had the first `found` of 25 December. Set
`$env:DFAI_BENCH_PRESET='Monastery'` (or `Garden fort`, `Merchant city`, `Hermit hold`, `Deep mine`, `War-hold`) before the command above; it works for
every scene. `$env:DFAI_BENCH_KEEP_VAMPIRE='1'` with the scene `vampire`: none is sent away, so his walled cell is seen. To look at: a Monastery's shrine before its spare tombs, a guard of two from ten adults on, a Garden fort's herd and fields. None has been played.

## What one long game on fort B would show, at best (0.114)

From a replay of 34 saved reports (games 1 to 4, A, B, C, F), the journals and the effect ledgers: of 635 rules 220 have never acted in any log
kept. Most need nothing mended: a danger that never came, a setting already as wanted, a switch that is off, ground that is not there.

(0.116) Those 220 held against the bridge by `tools/dead_rules.py`: every report field, action and parameter they wait for exists, and all 15 switches
sent to the game come back as sent. One could not come true: a chair for a chronic tantrum over merriment (DF's need is `MakeMerry`), mended.

**Every fort so far had the same character** (the War-hold: Militarism 124 to 150, Outsiders -80, Welfare -40, Grandeur -40, Piety -30). What hangs on
another slider can't show in any of them, however long the game. So: B as shipped for the first table, then B once more with a preset.

`long` on a copy of B, as shipped, 60 days (the lane and the free time: 120). The most likely first; "likely" is a judgement, not a measure:

| # | What | Asked in the replay | What stood in its way | Seen when | Chance |
| --- | --- | --- | --- | --- | --- |
| 1 | A bench order spread over the shops (`bench_spread`) | the first day | new in 0.113 | `bench_spread` done, the order's jobs at two shops | near sure |
| 2 | Crossbows at the range alone (`gear_bow`) | the first day, every report | new in 0.113 | `power.bow` rises, bolts are used up faster | near sure asked; the gain unknown |
| 3 | Free days, free time by group (`free_days`) | no: the reading is new in 0.113 | no old report has it | journal `freetime`, once a week | likely |
| 4 | A larger home (`mansions_begin`) | parts asked | 46 tables and chairs ordered in games 3 and 4, not one counted: they lay in the shop. Mended in 0.113 | `mansions_begin` ok, `mansions.list` not empty | likely, within weeks |
| 5 | A captain relieved (`captain_relief`) | in some reports | new in 0.113 | decision `captain_relief` | likely |
| 6 | The lane before the gatehouse, six more cage traps (`siege_lane`, `siege_traps`) | yes, once the ground allows it | **wrong, mended in 0.114**: refused in every report of every fort for one ramp (x113 y150) where a WALL was to go; DF builds walls on ramps | `siege_lane.lanes[].state` standing, `cages.traps` over 0 | even: only the first obstacle was ever named, another may lie behind it |
| 7 | Something caught in a cage trap; then prisoners, a full cage's pile | no | no cage trap stood in any fort before the end of game 4 (three were seen standing there) | `hazards.caged` over 0 | small; needs 6 and a visitor |
| 8 | A quern of its own (`farms_quern`) | yes | last in line: 33 of 63 asks lost to the action limit | the quern stands | small in 60 days |

Never on B as it is, and what would show it:

| What | Why not | Which fort |
| --- | --- | --- |
| Guest rooms, tavern doors, drink and goblets for guests, residents, citizenship, petitions of strangers | condition right, no need: 0 residents, Outsiders -80 | B with preset Monastery (tavern doors asked the first day; the rooms only once somebody stays) |
| Spare arms melted for bars (`melt_spare`) | condition right, no need: 51 to 68 bars of weapon metal in games 1 to 4, the line is 10 (the older run of 0.109.4 on B had 3 to 6: it can come there too, late) | a copy of A, year 254: 2 bars, 9 spare weapons, soldiers without boots: asked in the replay |
| Grandeur's halls, the saga's seat and cell | slider | Monastery, asked in the replay |
| Surface hall, reserve store, the saga's coffer | slider | Merchant city, asked in the replay |
| Garden court, keep, breeding herd; then taming | slider; for taming also a caught animal (6, 7) | Garden fort, asked in the replay |
| Gold veins for the saga | slider | Deep mine, asked in the replay |
| Training squad of volunteers | Welfare under 50, though 23 want it | Monastery (Welfare 80) |
| Second line, kill zone, archers' room | the ground: stairs behind the hatch, no rock beside the gates | a way in that is a level passage of three tiles or more in rock: a cliff embark |
| Glass, moat crossings, cistern | no sand, no stream across the site, no still water within reach | an embark that has them |
| Bees, the stone line, the lone builder and what else is in "Switches that are off" | off | their scenes above |

So the second long game, 120 days: B with preset Monastery (guests, grandeur, volunteers at once). Garden fort third.

## Switches that are off

| Switch | Danger if it is wrong | Scene | On when |
| --- | --- | --- | --- |
| (0.117) bushes threshed (`bush_thresh_on`, on: no danger, a new job at the farmer's workshop) | bags tied up, the bench kept from thread | any played part of fort B, 60 days (it holds 218 bushes and no nut); `found` has none | `supplies.bush`: plants fall, seeds and leaves rise; no "cancels Process Plant To Bag"; `good_meals` over 35 |
| (0.117) brews named for a week (`farms_kinds_stand_on`, on) | a brew for a plant that is gone: cancelled, made again | the same | `farms_watch.named_standing` over 0; the commonest drink under 85% after 100 days (B stood at 91 to 95%) |
| `defence_refuge_on` | people shut in or out | `refuge` | all in, the bridge up within 1.6 days, four in five drink and eat from its piles in four days, down within a day after, nobody cut off, twice |
| the refuge's haul jobs (0.112) | piles that stay empty: 14 days, then a fail that names them | `refuge`; the bridge alone: `refuge_stocked`, its piles filled by hand | 2 drinks and a meal a head within a few days of `defence_refill`; (0.114) the log's daily line `AI refuge drink: 136 to 94 ...` and `defence.stores` say which loads came, why the others did not, and who took what out. (0.115) `given` and `came by loads ordered`: a hauler the AI put on it brought it; `taken`, `posted` above 0: DF's job board gives ours out after all; no load come after 12: `linked to n of the fort's piles`, and `came by the game's own hauling` is that way's. A load lost from a hand is told with DF's word and the job's flags the tick before |
| (0.116) the refuge's links and loads under the alarm (no switch: it only undoes) | links not put back: the piles fill no more | `refuge`: after 12 loads in vain, or any load on its way when the alarm goes up | the log's `the alarm: n link(s) ... taken off and k load(s) ... cancelled`; `defence.stores.alarm.back` a day after the alarm; no `lost: alarm` with a carrier outside the shelter. Also: `its pile is full ...: a with drink (the least b), c empty barrel(s)` says what stops the refilling (163 of 208 and no free tile for two days in game 6) |
| `defence_line_on` | the same | `line`, but **not on B**: refused 3 of 3 times in game 3 (the narrow place behind its one bare way in is a stair). Since 0.114 a long stair no longer uses up the looks at the passage under it; since 0.115 every way in is asked: B has none (game 7: at 133,127 a stair, a ramp or something built over; at 108,149 no cut of 5 tiles or fewer in the first 16 of the way in; its third way in, 137,123, stands from autumn on and is the depot's wagon road, where the rule never builds a line). As the rule is, B can not show it: void there says nothing of the bridge. What would: a save whose surface way in is a level passage, five wide at most, 2 to 16 tiles behind its gate, no stair in it: a cliff embark. No save at hand is known to have one; the staging check says so in a run's first minute | the same |
| (0.116) a hauler given a refuge load is sent to it (no switch: game 7 brought next to none without; DF's own code is not to be read, so whether it helps is not known) | as before: loads dropped, the pile linked after twelve | `refuge` | the log's `the refuge's loads by the way the hauler was sent: 'fetch' n of m came; 'store' ...` (`defence.stores.ways`). Both 0 of 6: read a lost load's `came within a of it, ended b from its place in the pile`. a over 1 and b 0: he walked to the pile empty-handed, never sent. a 0 or 1: he stood by it and DF would not let him take it, so our job itself is wrong: drop loads by hand, keep the links (they brought 33 drink in 7 days, 53 in 9) |
| `defence_line_on` | the same | `line`, but **not on B**: refused 3 of 3 times in game 3 (the narrow place behind its one bare way in is a stair). Since 0.114 a long stair no longer uses up the looks at the passage under it; whether B has a place below is not known | the same |
| `defence_siegeway_on` (0.114; with `defence_line_on`) | the outer gate stands open in a siege: only a raised bridge between them and the fort | `siege_way`, on a fort whose hatch gate has room for a second line (B's has none: its stair is in the way) | the way opened only with the bridge up, no enemy past the bridge, shut again before the bridge came down, nobody of ours before it; and more of them in the traps than in `line` |
| `defence_fire_on` (0.114) | a civilian stands at the bolt thrower while enemies are near; our squads outside stand in its way | first `long` on a copy of B as shipped (`siege.engines[]`: `use` KeepLoaded, `loaded` over 0); then `ambush` with `--switches-on defence_fire_on` | its bolts go down, enemies hurt by it, no soldier of ours and no operator hurt |
| `water_reserve_on` | flood, a beast up the well | `reserve` (built, then a breaker of buildings in its lake, then let down to 2/7), `reserve_beasts` | `reserve`, `reserve_beasts` and `reserve_destroyer` passed |
| `caverns_choke_on` | a squad beside a beast | `beast_choke` | the beast shot, nobody lost |
| `drop_on` | the slab on dwarves | `beast_drop` | the beast killed by the fall |
| `caverns_apart_on` | a beast up a stair or a well thought parted from it by rock ((0.112) it also walls a rescue stair's foot and lets our own out of a sealed well) | `long` on a copy of B (Alu in Cavern2) with `--switches-on caverns_apart_on` | the report's `cavern_way.apart` names Alu's layer as parted, the stair's foot walled, nothing came up |
| `caverns_plug_wells_on` | a dying dwarf's water waits till the wall is down | `long` on a copy of B with `--switches-on caverns_plug_wells_on`, a forgotten beast in Cavern1 | the gallery of well 18 walled while its shaft is kept shut, nobody beyond, open again within two days of the beast's death |
| `caverns_cut_lids_on` (0.113) | the hatch over a well's stairs is off for a day or so before the floor stands | first `long` on a copy of B as shipped with `--switches-on caverns_cut_on` (well 18, a bare top step); then a copy of F with a well given up in a hall, `--switches-on caverns_cut_lids_on` | `caverns.feet` shows the row `top` closed, nobody below, nothing came up meanwhile |
| `lurkers_no_civ_on` (0.113) | one sent away has no civilisation for half a day: do soldiers beside him leave him be, does he walk off? | scene `vampire` alone, `--switches-on lurkers_no_civ_on`, once with and once without | `killers.sent.list[].by` says `no_civ` or `edge_no_civ`, no citizen fights another |
| `beast_waves_on` | a squad at a time spent on a beast whose breath kills, inside the fort | `beast_inside` on a copy of B, with the switch and once without | the beast dead within four days, fifteen lost at most, no second squad sent before half of the first is down |
| `bait_on`, `ambush_on` | a beast let in | `beast_bait`, `beast_ambush` | caught, or killed by the fall |
| `grandplan_on` | digging for nothing, a level opened wrongly | `long`, two years | its marks on the map stand (`tools/grandplan_marks.py`) |
| `mist_on` | flood in the dining hall | `long`, on a map with a brook | lane brook's scene |
| `missions_peace_envoy` | the envoy does not come back | (0.112) `scenario_bench.py run --scenario first_peace` on fort B (Amusedtalk is at war with it, in reach) | he is home again, once; whether the standing changed |
| `pump_stack_on` | nobody; labour spent, the lowest hall wet at worst | `works_pump`, `works_power` (0.112) | the old layout could not lift a drop |
| `arrivals_breach_send_on` | a squad drawn away | `breach --switches-on arrivals_breach_send_on` | the squad meets them, the gates still held |
| `orders_first_rivals_on` | other work held up | `shop_front` (group `orders`) | its own verdict says whether it is needed |
| `dryland_small_on` | a cavern opened with no soldier in the fort | a fort of seven on an embark without open water (glacier, rock), its drink run down | the well stands, its hatch shut at the first danger, nobody lost to what came up |
| `upgrade_ease_copies_on` (0.114) | none for a fort: only makes a scenario copy ease the new rules in as a real old fort does (docs/upgrade.md) | `long` on a copy of B, 60 days, `--switches-on upgrade_ease_copies_on` | never, for copies; it is right when the log says "Upgrade: new to this fort, from today" about every second day or later and soldiers fall by 6 a week at most beside one whole squad |
| `lone_builder_on` (0.113) | one dwarf keeps to a burrow of a building site for two days at most; let out at any alarm, danger in sight or shut gate, but he may be outside just then | `long` on a copy of B, 60 days, `--switches-on lone_builder_on` (its shore well, or any well, lever or shop unbuilt for 21 days) | journal `lone_builder`: "built" in 8 of 10, nobody hurt while called, `now` never over 2400 ticks |
| `gates_call_back_on` (0.115) | a gate that stays open when it should have shut: never tried with an enemy within 12 tiles | `stranded --switches-on gates_call_back_on` | journal `bridge_moved`: "called back", then "stayed as it was"; "moved all the same" means DF doesn't mind the flags: take it out |
| `gates_tree_stair_on` (0.114) | a builder or two outside beside a tree for a day or so (no enemy in 30 tiles, the unbuilt step taken back when one comes) | none stages it yet; `long` with `--switches-on gates_tree_stair_on` waits for a dwarf cut off in a crown 3 levels up, or a marked tree nobody cuts: one true case in 24 fort years | log `tree_stair`, then `tree_stair_over ... is down again`; the row out of `entrances.stranded`, nobody hurt; and whether a down stair next to a branch joins its walk group |
| `convict_on` | beatings kill | none cheap | the owner's word, not a scene |
| `feeder_links_on`, `ruler_stores_on`, `magma_forge_on` | goods stuck; a promise not kept; magma | `long`; `ruler_scripted`; lane magma's | - |

`homes_open_fort_on` is on since 25 Dec (the owner's word); a `long` job with the preset Monastery shows it.

## Built and on, never seen

| What | Cheapest look |
| --- | --- |
| (0.116c) A cavern well from a fort 31 to 60 levels over the water (the gallery search, lua/ai-builder-wells.lua): shaft and stairs of 40 levels and more. Good: `place_well` `cavern` answered ok in the first winter, the well drawing (frost `wells[]` depth 7) before spring. Deep mine's, 28 levels, took 36 days | `found` as War-hold |
| `defence_craft_on` (diggers waited for behind the rock) | `ground --armies 8`: an army with trolls and picks; region4 was made on 53.16 |
| A squad called back or sent out while gates are shut | `shut_out` |
| (0.114) Two or three squads at one big beast, the rest at home (`muster_enough_on`). No fort ever sent fewer than three at one. Good: the beast dead, no soldier dead (journal `fight_record`: `est.squads`, `lost`, `hurt`), the second wave seen once | `refuge` on a copy of B (a Minotaur); `beast_surface` (a Cyclops) |
| Kill orders on birds, the leash, escorts | `birds leash` |
| Dig crew, halls crew, bench crew, zones asleep, mood goods let go | `way_back`: it reads who is still held |
| A cell for a vampire; an expelled vampire who stays | `vampire` |
| (0.115) A walled cell of his own (`lurkers_wall_on`): dug from the day he is known, he behind it the day he is taken back, still there at the end. Good: journal `weres`, "a vampire, for good into vault:..."; `killers.cells[]` `kind` vault, `shut` true; `werewatch.vampires` 0 again; `dwarves.walled_in` 1; his office held by another. And does DF count hunger for a vampire (`hungered` in `killers.list` after a month: then a wall never holds one, and the rule must change). In game 6 both vampires had in truth left by day 2, so the scene may now pass on day 3 with no wall seen: then once more with "Send away vampires" off on the Rules tab | `vampire`; for the hunger a `long` of 60 days after it |
| (0.113) A dwarf sent away held to it (`lurkers_sent_on`): `killers.leaving[].trace` says each 10 ticks' change of DF's station, goal and company, and what was done; `killers.sent` counts who went, `list[].by` which of the seven tries was at work then. Good: `went` 1 within three days | `vampire` |
| (0.113) The Growth slider's own expulsion: no log has one | `long` with Growth at -100, two months |
| (0.114) A dwarf lost on a sealed cavern's floor makes it read open no more (`caverns_lost_on`, on trial: off as shipped) | `long` on a copy of B, `--switches-on caverns_lost_on` (climbers get down its wells): `deep.caverns` has `lost` over 0 and `open` false, and no "Cavern1 newly open". Fail: `lost` there while a way into it stands open |
| (0.115) Somebody lost on a cavern's floor far from any well let up behind two barriers (`caverns_far_rescue_on`, on trial: off as shipped). No log has one truly lost; the one case was a messenger who walked out by the caverns | `long` on a copy of B with `--switches-on caverns_far_rescue_on caverns_apart_on` (Alu lives in Cavern2: without the second it waits for ever). Within the first day, in DFHack's console: `teleport --unit <an idle dwarf's id> -x 180 -y 60 -z 137`, or any floor tile of Cavern1 more than 15 tiles from both wells; then two days' wait. Good: `well_safety.far.stage` goes dig, hatch, break, open, over; `both` never true; he and the miner are inside; `well_safety.feet` has the `plug` closed within three days. Look at two things: whether DF walks them up into the burrow "AI cavern lock" while the well's door is locked (it ends after two days with "0 of 2 came up" if not), and that the door is locked and closed before more than one step below the hatch is ordered. Known limits: a beast that breaks buildings can break the hatch, then the door; with the hatch gone the door stays locked for good, whoever is in the lock |
| (0.115) A door of the cavern seal with a way of the fort's own round it is let go: it parts nothing, dwarves were met in it 16 times and their work stopped (`seal_round_on`, on trial: off as shipped, for it loosens a lock) | `long` on a copy of B with `--switches-on seal_round_on`, a forgotten beast below: `seal_walls.rows` shows a door `round` for a day, then `let_go`; good: no `seal_door_open` at it afterwards, `seal_walls.leak` stays empty |
| (0.113) Whether a beast breaks a locked hatch from below: every well's shaft and rescue stair hangs on it (`caverns_lids_on`, on: it may; the AI's cavern way then waits at its last tile where a well opens on that cavern) | `hatch`, then `hatch_stair`, then `hatch_grate`: seven game days each, no overseer, any grown fort. Fail (broken) in either of the first two: the switch stays. Both held: it may go off. (0.116) Games 6 and 7 gave no answer: the hatch was not finished, then the save stood paused with no overseer to set it going; the bench's looks do that now |
| (0.113) A well's top stair step channelled and floored over; a stair down again for somebody stranded (`caverns_cut_on`, on trial: off as shipped) | `long` on a copy of B, `--switches-on caverns_cut_on`: the row `top` of well 18; then a dwarf put under the well |
| (0.114) Fruit pickers on a branch and a messenger climbing to the map's edge are no longer "cut off" (`gates_perch_on`, on): no `gates_fell_tree` for a dwarf whose job is Gather plants | `long`, fort B, one autumn: `gates_tree` lines, each with the dwarf's job |
| Statues, beds, new wings, court rooms, mansions, a small hall worth 2000 | `long`, the morning page's packages |
| Melting, flasks, rivals at the benches, refusals under 1.5% | `long`, the morning page's "ordered, never happened" |
| Court rooms, a larger home, a small hall worth 2000 | `long`, the morning page's packages (statues, beds, guildhalls, flasks: seen in game 3) |
| Spare arms melted for lack of bars (worn ones: seen in game 3), rivals at the benches, refusals under 1.5% | the arms: a copy of A, not B (below); the rest `long`, the morning page's "ordered, never happened" |
| Guest rooms a resident takes, a quester refused, a vampire among the guests (0.112) | `long`, preset Monastery: the morning page's package 4.4, "guest rooms a resident holds" over 0 |
| Who died for want of care, and why (0.112, `wounded.lost`) | any night with a fight |
| (0.112) A stair through a glacier's ice; a stair of 1-3 levels over an aquifer under the whole embark | found a fort there by hand and let it run a season |
| (0.114) Bolts: does DF leave metal on the reserve once `gear_bolts_sort` has put it there, and does `needs.bone_units` fall by one a lot of bone bolts (0.117: an order of 10 to 20 now goes through in one; `needs.bones` must not fall under 5 by it)? Journal `bolts_season` (shot at the range, made, `metal_at_range_most`, `bow_gain`), once a season | `long`, fort B, 90 days or more; sound: at most one `gear_bolts_sort` a lot of metal, `military.squads[].ammo.train_metal` 0 a day after it |
| (0.113) Friends' stays in the tavern's corner and in the whole hall, `friends.stays`; free time by group; a captain relieved | `long`, fort B, 60 days: journal `friends`, once a week; decision `captain_relief` |
| (0.113) Soldiers off duty on free days: do they pray, or drill, or stand about? `freetime.tally` by need, `freetime.week.leave`; what keeps the workers busy, `week.worker` | `long`, fort B, 60 days: journal `freetime`, once a week; decision `free_days` |
| (0.114) Do soldiers pray: in training, resting, on free days? `freetime.week.prayer` {men, bad, prayed} for each group; `week.leave.drill`: over a tenth, and their barracks must be lent out meanwhile (`bench_free`, built, off) | `long`, fort B, 60 days: journal `freetime`, once a week |
| (0.116) Do the friends' places and the free days do more than a week left alone? `friends.stays` beside `friends.others`, `freetime.tally` beside `freetime.others` {n, met, need}; what a soldier with no labour on is at, `freetime.week.jobs.leave`; a squad resting while prayer is missed thinly over the army. Hall stays 1 of 64 (game 6), 20 of 638 before: expect both given up. Known bias: the loneliest and those with friends are asked in first | `long`, fort B, 60 days or more: journal `friends` and `freetime`, once a week; decision `war_leisure` with "in training nobody prays" after 17 Limestone |
| (0.114) Those off work against the army: `dwarves.off_work` (who lies in hospital), a draft that waits for friends' stays, soldiers sent home for a cure that lasts a month; no term of study while the army is at its cap (`gear_workforce_on`) | `long`, fort B, 60 days: the season report's line "At work"; measure "adults at work, those off work counted" |
| (0.114) Marked digging nobody touches: the refuge begun within a week (28 days in 0.112), `works_finish.stale` by cause, exploratory tunnels at level 6 dug last | `long`, fort B, 60 days, `--switches-on defence_refuge_on`: decision `dig_stale`; days from the first `defence_refuge` to under 147 tiles |
| (0.116) A dig that found no place among the first gets a turn a day later (`turn`): is its tile dug before the three days are over? In game 7, 91 of 104 left without a place were untouched 6 days on | the scene `found`, any fort: decision `dig_stale` with `turn`, its answer's `on`, and whether the same `at` comes back |
| (0.116) No messenger sent from 1 Obsidian to the new year: the post still held in spring, nobody of the fort named diplomat, general or baron of the civilisation on 1 Granite | the scene `found`, all five forts: "has been appointed to the position", the timeline's `pop` |
| (0.114) What makes dwarves unhappy: who rose or fell within a week and what he felt, `minds_moves` (weekly), `minds_why.relived`; whether thoughts from memory carry a strength DF counts (`s` 0 but `r` or `sev` not), whether DF keeps its own sums (`df`) | `long`, fort B, 60 days: journal `mind_move`, the note "what made dwarves unhappier" |
| (0.115) The children's chores (`health_children_on`, on): whether DF had bodies and refuse on their list at all (`children.on` in the first report), whether one let off (`let_off`) stops hauling, how often one is met outside on a chore (`seen.errands_out`), what the unhappy babies carry | `long`, fort F or A, 60 days: section `children`, decision `child_chores`, the note "unhappy of ... children and babies" |
| (0.115) Rotten food indoors gone after a day (`health_bodies_food_days`, two in a War-hold; it lay 4 to 7) | `long`, fort B, 60 days: `bodies.food_days`, days between the notes "miasma ... rotten food"; share of `mind_move` rises caused by Miasma under 16 of 116 |
| (0.116) One of ours lying on the drawbridge an enemy comes to (`gates_lying_on`, on): a sleeper woken, or, where nothing else shuts that gate, set down inside by DFHack. No log had one | none stages it; any run with sieges (`long`, `siege`): the log of `entrances.gates_watch`, `bridge_lying`: "woken", then gone from the bridge by the next look; "carried in", then the bridge up and no DRAWBRIDGE death; "no free floor" should never stand there |
| (0.116) One of ours lying on the refuge's own bridge or the cavern way's while a danger is inside or near (`gates_lying_on`, on): set down in the hall, or on the floor round the way's hatch | none stages it; `refuge`, `refuge_stocked`, `beast_cavern`: `bridge_lying` "lay on the refuge's bridge" / "the cavern way's bridge", then that bridge up at the next look, he up and about later, nobody shut in with a beast, nobody carried and the bridge still down |
| (0.116) One of ours lying on the refuge's own bridge or the cavern way's while a danger is inside or near (`gates_lying_on`, on): set down in the hall, or on the floor round the way's hatch | none stages it; `refuge`, `refuge_stocked`, `beast_cavern`: `bridge_lying` "lay on the refuge's bridge" / "the cavern way's bridge", then that bridge up at the next look, he up and about later, nobody shut in with a beast |
| (0.116) The same on the second line's bridge: set down behind the line. And one who lies BESIDE a gate's bridge keeps it open no more (`gates_lying_on`, on) | none stages it; `line`, `siege`: `bridge_lying` "lay on the second line's bridge", then that bridge up |
| (0.116) A small War-hold's guard trains before the fort has 15 (`war_drill_on`, on), and its barracks comes with beds still under way | `found` with `DFAI_BENCH_PRESET=War-hold`: a `gear_drill` or `barracks_assign`, then `train` "a fort of soldiers drills while it is small", before day 196; drink and food a dwarf no lower than in run 062648 |
| (0.117) What a type is for in its first two years (`type_work_on`, `type_fuel_on`, on): milk and cheese in a young Garden fort, a loom in a Hermit hold, a Monastery's library before day 334, no Deep mine without fuel while coal lies there | `found` with `DFAI_BENCH_PRESET=` each type: orders `milk_creature`, `make_cheese`; `start_project` "Farmers, Loom", "a library"; `supplies.fuel` seldom 0 while `stone_use.economic` has coal, bars over 50 in the Deep mine. Drink, food and beds no later than in game 7's runs |
| (0.115) A winter cistern filled before the frost: its buckets go before other work (`ai-feat-water ponds_first`). In game 6 two stood at 0/7 after 98 and 83 days | `found` (340 days): `projects.open[].filling.depth` rising within two weeks of the digging, `do_now.classes.ponds`; a well with water on 1 Moonstone. Still 0/7 with the job taken again and again: the water dries up faster than one dwarf brings it |
| (0.116) Meals gone by the stack: found in game 7: left in the kitchen, or beside full piles, they rot whole 16 to 18 days after cooking (a few after 27 to 35: unread). Now a meal two days there is hauled before other work (`carry_first` `meals`), and two stacks with the piles full bring another pile. A fishery in the first year for the raw fish; meals ordered by `farms_kitchen.cook_stacks` | `found` (340 days): decision `carry_first` with `meals`, `carry.shop.meals.waiting` back to 0 in a day or two; drink never falling by what the meals rise; seldom the note "meals gone since the last look" and what it names; decision `fishery` once 14 raw fish lie there, `stocks.raw_fish` falling after; no note "haven't moved: prepare_..." while `cook_stacks` is 0 |
| (0.114) The floor of workers by the fort's type (`gear_floor_by_type_on`, on; docs/fort-types.md): a War-hold at 36% keeps its hauls moving, an old army comes down to about 52 in 100 | `long`, forts A and F, 60 days: report line "At work"; measure "adults at work over the floor of this fort's type" at 0 or more; the oldest haul under 60 days |
| (0.117) A messenger who leaves from a list with no other mission on it is booked `sent` (0.115: 22 of 22 were booked "stopped" and went) | `found`, any type: `mission` rows `send make_contact` read `sent`, none "led to world/NORMAL" |
| (0.117) The library's paper: made with 16 or more plants for it while drink is short (`paper_plants_plenty`; 0 as before), quern and screw press in one level | `long`, two years or more: `paper` rows (`make_slurry`, then `make_quire`), `locations` LIBRARY `have.paper` over 0 within a year of the library |
| (0.117) What a noble forbade within a year isn't sold (`mandates_ban_memory_on`, on) | `long` with a mayor who has a ban: `trade.terms.ban_kinds`; `justice.crimes.kinds.ExportViolation` stays |
| Visitors, a found site, tribute, trade envoy, barony screen | `long`, preset Monastery; seasons |
| (0.115) What a fort takes of the memory and what it grows with (`memory_check_on`, on): no log had a figure. `logs/memory.jsonl`, the soak report's "memory:" | any run of 3 hours by a keeper with `--revive`; then `python brain\fort_memory.py`. Good: a figure "measured", and growth an hour near 0 or going with units or Lua |
| (0.115) Memory short: the least important calm fort saved and closed, and it stays closed (`memory_close_on`, on trial: off as shipped; until then its keeper only says so in `alerts.txt`) | two forts by their keepers, the last letter of `forts-on.txt` with `"switches_on": ["memory_close_on"]` and `"memory_low_gb": 60` in its config.json (so it is always short): within about 8 minutes of play in calm it saves and closes, the other plays on, nothing starts it again, and its next start loads that save. Fail: the other closes too, or it closes with an enemy on the map |
| (0.116) A great beast in the lake is one that can come ashore (lua/ai-swim.lua, on); a flooded tunnel or an open drop between cavern and fort counts as a way in | `beast_cavern`: the beast's row in the pulse reads `can_reach_dwarves` true while it swims by a shore of the dwarves' walk, never flapping between nothing and true; `staged[].by_water` in the watch: false (all its ways seen) once in the last two days, or the verdict is void, "whether the danger can swim into the fort is not known" |
| (0.116) A great beast in the lake is one that can come ashore (lua/ai-swim.lua, on); a flooded tunnel or an open drop between cavern and fort counts as a way in | `beast_cavern`: the beast's row in the pulse reads `can_reach_dwarves` true while it swims by a shore of the dwarves' walk, never flapping between nothing and true; `staged[].by_water` in the watch |
| (0.116) An ordinary cistern's floodgate shut while a danger swims near it (`water_swim_on`, on: 3 days at most, never while short of water). No log has a cistern being filled at all | any fort with `water.cistern_status.stage` `filling` or `done` and its gate open, a great beast set in its lake: `swim.held` names it within 100 ticks, the gate reads shut, no beast on the cistern's stair; `held` gone after 3 days, the depth rises again, one shut and one opening a visit. Fail: `swim.days` over 3, or the gate moving again and again |
| (0.116) The same for as long as it swims there, and the cistern's plug not dug meanwhile (`water_swim_hold_on`, on trial: off as shipped, for it keeps a cistern from being filled) | as above with `--switches-on water_swim_hold_on`: the gate shut till the beast has gone, open at once when the fort is short of water (`swim.dry`), nobody parched. Fail: a dwarf dead of thirst with `held` there |
| (0.116) Ways in that are swum, not walked (`entrances.wet_ways`: told only, no wall is built there) | any grown fort: is `n` ever over 0, of which `kind`, and does a beast come in there? Never: the scan may stay as it is. `bank`: whether a beast climbs a sheer bank out of 7/7 |
| (0.117) Glassmakers drafted first on a map without sand (`moods_glass_draft_on`, on): does DF's mood pass a trained soldier by, as DFHack's own strangemood has it and 61 of 62 moods say | any fort of four years and more: `squad_fill` with `glass_first` and `glass` 1 or more in its answer; no mood row of skill GLASSMAKER for one of them once he has a soldier's trade. Fail: such a mood |
| (0.118, 9.3) Potash on a field (`potash_next_season_on`, on). Games 7 and 8 made it and asked, no field ever got it: DF feeds a field when a season begins, the flag came off before | `long` on a copy of B, 120 days or more from any day; look `potash_fed` | `potash_fed` once, `potash_watch.fed` 1. Fail: `potash_done` with `fed` false: its `tried`, `crop` and `potash` say why |
| (0.118, 9.3) Porcelain: no log has a piece. B has one boulder of kaolinite; every founding gave its own to the masons in its first two months | `long`, 60 days, on a copy of **A** (112 kept, two kilns, 57 fuel); look `crafts_porcelain` | `crafts_watch.porcelain` over 0, then `porcelain_used`. (Dyed cloth and toys: seen in game 7) |
| (0.118, 9.3) `bees_on` (on trial): a dwarf or two at the hives outside, by the way in | `long` with `--switches-on bees_on` on a fort with `bees_watch.wild_near` over 0: found as Monastery had 1 from its first autumn, B none (10 wild ones, all too far); look `bees_place`, `bees_order`. A comb takes half a year | `bees_watch.colonies` 1, then `honey`, `mead` |
| (0.118, 9.4) War and hunting dogs: trained within weeks in five games. The finished order comes off the list now | `long` on a copy of B, 30 days; look `zoo_trained` | `zoo_trained` once, then `society.animals.in_training` 0. On show: no beast was ever caught (`zoo_watch.beasts` 0 in every report, 3 to 5 cage traps standing): waits for one |
| (0.118, 9.5) `cartline_on` (on trial): a tunnel of ramps up through rock, a cart guided through it | `long`, a year, with `--switches-on cartline_on`, on a grown fort with 30 loose stones 8 levels below the masons (B in game 8, once its refuge was dug: 38, eight below, on the first days of autumn 257; a Deep mine had 63, 16 below, after a year, but 16 dwarves of the 60 wanted); look `cartline`, `cartline_moved` | `cart_watch.stage` runs, `moved` rising; `cartline_moved` at 100. Stuck at `dig` with `left` unchanged: the miners do not climb the ramps they dig |
| (0.118, 8.5) Glass and obsidian: no map played has sand (`supplies.sand_layers` empty in every report) or a boulder of obsidian | a fort founded on sand; look `glass`. First read `supplies.sand_elsewhere` of the forts there are: sand in another biome of their map | a sand zone, `sand_bags`, then `green_glass` made |
| (0.118) DF's own account of the stress (lua/ai-minds-ledger.lua, reads only): do its two arrays add up to the week's `moved`, what weighs on soldiers and what on workers, what it costs (`ledger_ms`) | any grown fort, 15 days: `minds_moves.up[].sums` adds up to `moved`, but for those cut off after eight; `groups.soldier.by` beside `groups.worker.by`; `ledger_ms` under 100. All empty: the flag counts only the totals |
| (0.118) The very unhappy in the digging crew (`health_pick_on`, on): does one who is no miner by trade ease by digging | `long`, fort B, 60 days: decision `minds_pick`, `dig_crew.mend` and `mended`, journal `person: digging with the crew`; wanted 5,000 less in 28 days, against some 600 to 2,000 a season at their work. Fail: `no help` for two of three |
| 1.3, 1.5 on Windows: the queue's start, end, a real save, taskkill | "Rehearse the night.bat" |
| The watchdog's own starts (0.118: as the dead keeper ran, at normal priority) | only once it is installed: end one fort's `python.exe` that runs `keeper.py` in the Task Manager; `DF-AI\logs\watchdog.log` says "started again" within 5 minutes, and that fort's `unattended.log` names its old preset |
| (0.118) The only game of a PC, killed: back within 10 minutes (held 300 s, was 600: no drill could pass before) | a `drill` job with `["all"]` (docs/night-queue.md), its five `back_s`; `game` and `torn_save` should read 400 to 550 |

## One fault as a scene: `shut_out`

The first game's fault (25 Dec): two soldiers shut out beside five goblins, a squad with orders behind the shut gates. The scene makes just that and
counts the ticks soldiers with kill orders stand behind the fort's own shut gates while one of the two is alive out there. Over 1,500 it fails.
With `--switches-off alarm_relief_on` it must fail: that is its own proof, worth doing once.
