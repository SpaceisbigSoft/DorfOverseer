# How the fort should defend itself: the entrance, the ambush, the inside

29 Dec 2026, a proposal for the owner; nothing of it is built as a whole. From the wiki, the release notes, players' threads, our own battles, and two designs made blind by Codex and Gemini. Marks: **[game]** the wiki's or the release notes' word on DF 53; **[ours]** counted in our games; **[guess]** to be tried first.

## What the design has to answer

1. **Our fort wins or loses hand to hand in the open.** Of 4,747 enemies killed in the army games of 28 and 29 Dec (all goes, whole or not) 73 % fell in the field and 21 % at a gate, 4 % inside; cages caught 1 %, archers at their posts killed 25 (0.5 %), traps 7, bridges 2. [ours]
2. **It loses men in lumps:** 25 on their own rising drawbridge, 19 when 141 came in by a gate held open for the test. [ours]
3. **A shut fort is no safe fort any more.** An army weighs its ways: a step 1, building a floor or stair 5, breaking a built wall or a building 20, cutting rock 50 a tile, digging down 1,000 a level and not in the first 84 days. [game] With every gate shut they go for the cheapest thing to break.
4. **A killing ground wears out.** Up to 4 dead at a place cost nothing, 9 cost 20, 10 or more cost 100: then rock is cheaper. [game] Traps they saw spring are avoided too, and those who get away remember them.
5. **Windows have rules.** A crossbowman shoots through one only from right beside it, until he is very good; an enemy beside it shoots in; good enemy archers shoot back; soldiers climb out over a wall without a roof. [game, players]

## The idea

**One way in stays open, on purpose, and it leads into a closed box beside our soldiers.** The open road is the bait: no dwarf has to stand there. A part of the army walks in, the bridge rises behind them, archers and bolt throwers shoot, and when few enough are left the squads come in from the side. Then the road opens for the next part. An army of 150 is fought as five to ten small fights that we win, not as one.

![The gate from above](img/defence-gate-plan.png)

One square is one tile; the plan is checked by `tools/defence_gate_plan.py`: a wagon gets to the depot, the invaders reach only the lane while the inner bridges are up, every archer has his own window.

| Part | Size | Why so |
| --- | --- | --- |
| Outer bridge | 3 by 1 | wagons need 3 |
| The lane | 3 wide, 27 long, a bend at its end | long enough that nobody is through it in the time a bridge takes to rise (about 100 ticks; a goblin does 12 to 16 steps); no traps on it, or wagons don't come |
| Archers' walk | one tile deep, 10 windows | each man right beside his window: a whole squad shoots (now 4 windows at one gate, none at the other) |
| Dry trench under the windows | 2 wide | nobody can stand beside a window and shoot in |
| Two bolt throwers | at the end, looking down the whole lane | they reach about 60 tiles and never have our squads behind the enemy before them |
| Ambush hall | 15 by 6, three squads | out by two side bridges, each 3 wide, into the flank of those in the lane |
| The cup | 7 by 7 | if the inner bridge falls they come out of a hole 3 wide and we stand round it |
| Roof over all of it | | no climbing, no flyers, none of ours jumping out |

**Walls round it: 3 thick where built (60 to break), 3 tiles of rock where dug (150).** Then the open lane stays the cheapest way, even with 9 dead at one place. Every other gate: shut by two things, one behind the other, and a 3 thick wall beside it.

**It is built, not carved.** Today the AI looks for solid rock beside the gate, finds none (1,888 places looked at) and gives up. This one is a stone box that stands on flat ground, or on a shelf cut in the slope.

## The ambush, step by step

| Step | What the fort does | On to the next when |
| --- | --- | --- |
| Quiet | all bridges down but the side ones; trade and work | an army is seen: alarm, everybody in |
| Shut | inner and last bridge up, squads into the ambush hall, archers to their windows | nobody of ours outside, both bridges seen up |
| Open | the outer bridge down, all else up: the bait | the third invader is 6 tiles inside |
| Closed | the outer bridge up behind them. A dense army gets up to 40 in before it is up | the bridge is seen up |
| Shoot | archers and bolt throwers, at least 300 ticks | those left are so few that the squads in the hall beat them 1.5 to 1 |
| Strike | shooting stops, the side bridges down, three squads in | nobody left alive in the lane |
| Clear | wounded out, side bridges up | open again; after 4 dead at one place the next part is shot at farther along |

**What ends it:** a bridge that does not move within 150 ticks; one of ours in the lane at the wrong time; a great beast or a flyer; they begin to cut rock somewhere else; nobody comes for a day. Then everything shuts and the fort holds as it does now. An army that wants to talk is not lured.

**Why our men can't run out early:** the side bridges are walls until the step "Strike". Not an order that can be missed: stone. No squad stands behind the outer bridge at all, so nobody runs onto it.

**Rams** (4 in the one army we have a full list of) are let in like the rest and are the archers' first target.

## Inside

![The fort from the side](img/defence-section.png)

1. **The lane** and 2. **the cup with the ambush hall**, as above.
3. **Workshops and homes.** One stair goes down, with a bridge across it. No bedroom or workshop within 3 tiles of the hillside on the upper levels. Each level can be shut off by itself, so a hole in one is not a hole in all.
4. **The refuge,** deep, behind its own bridge: a well, food and drink for a month, beds, and one squad that never goes to the front.

**When they cut in from the side:** the watcher sees rock being cut; the people of that level go down, two squads wait 3 tiles behind the place (not in the hole), the level is shut off, and a plain wall closes the hole when it is over.

## Other enemies, other forts

| | |
| --- | --- |
| Great beasts | never let in. A chained animal behind three cage traps, away from the gate: that caught a Cyclops once [ours]. Those that avoid traps: shut, archers, one squad at a time |
| Flyers | roof everything; the lane stays shut |
| Thieves, ambushers | a chained dog at the mouth of the lane; one squad |
| 20 invaders / 60 / 150 | out at them as now when the odds are good / the ambush / the ambush, never the open field |
| 20 dwarves / 50 / 100 | one bridge, the refuge, one thrower / the lane with one row of windows and one squad in the hall / all of it |
| War-hold | all of it at both gates. **Merchant city:** the same lane, wide and handsome. **Hermit hold:** the lane stays shut, walls doubled. **Garden fort:** one bridge, dogs, the refuge |

## In which order, and how each is judged

Much of it stands in the code already, switched off because no game had shown it: a second line behind the gate (`defence_line_on`), the open way up to a raised bridge (`defence_siegeway_on`), the refuge (`defence_refuge_on`), firing (`defence_fire_on`).

| | Build | It stays if | It goes if |
| --- | --- | --- | --- |
| 1 | The bolt throwers fire while enemies are outside, gates shut, none of ours out there | enemies die by it, no man of ours does | an operator or soldier of ours is hit |
| 2 | **The question that decides the rest** (below), with what is built already | the army takes the open lane | it doesn't: then the box is built shut, as a strong gate with windows |
| 3 | The box: lane, windows, trench, roof, throwers | archers and throwers kill 1 in 5 of an army (now 1 in 200) | a new way in beside it, or wagons stay away |
| 4 | The ambush hall with its side bridges, and the steps above | three pairs of army games: fewer of ours dead in each pair, by 15 or more in all | a squad is shut in with too many, or bridges hit our own |
| 5 | The stair's bridge, the refuge, the levels shut off | a staged hole costs no civilian | people are shut out of food or drink |

## Not known, and the one test for it

**Will DF's army walk into an open lane that ends at a raised bridge?** By its own prices yes, if every other way costs more; we have never seen it. Unknown too: what counts as "a place" for the dead. If it is one tile, the lane can take hundreds; if it is the whole lane, it is spent after ten dead, and we need two lanes in turns. The test: the same army twice on copies of fort B, the lane open and shut; where they go first, what they break or cut, and every death's tile. Half a day of play beside other games.

## Left out, and why

- **A long corridor of traps:** they learn the traps, and ten dead in a narrow place turn them to the rock.
- **A dwarf as bait:** the open road does it, and nobody has to die for it.
- **A water moat:** their engineers bridge it, and it freezes.
- **Crushing them with the bridge:** 2 kills in 4,747, and it is as dangerous to us.
- **Catapults and ballistae:** 3 by 3, a fixed arc, their own shot. Perhaps later at the lane's end.
- **Drowning or burning the lane:** strong, but one fault floods the fort.

## Where the two outside designs differed

Codex wants no closing behind them and no more than 12 inside; Gemini closes the box and shoots only. Neither sends squads in from the side: that is ours, because hand to hand is where this fort wins. From Codex: the trench, the price check before the lane opens, the reserve that never leaves. From Gemini: the closed box in parts, the faster watcher. Both in full: `Work\plan-0.118\defdesign`.

## Sources

Wiki: [Difficulty](https://dwarffortresswiki.org/index.php/Difficulty) (all prices), [Siege](https://dwarffortresswiki.org/index.php/Siege), [Siege engine](https://dwarffortresswiki.org/index.php/Siege_engine), [Fortification](https://dwarffortresswiki.org/Fortification), [53.01](https://dwarffortresswiki.org/index.php/Release_information/53.01). Release notes: [siege update](https://kitfoxgames.itch.io/dwarf-fortress/devlog/1102917/the-siege-update-is-out-now), [archers, 51.12](https://kitfoxgames.itch.io/dwarf-fortress/devlog/974321/patch-5112). Players: [how invaders dig](https://steamcommunity.com/app/975370/discussions/0/686367559407178863/), [bolt throwers and too few bolts](https://steamcommunity.com/app/975370/discussions/0/680733951028038422/), [archers jumping off towers](https://steamcommunity.com/app/975370/discussions/0/3806154368643603182). Ours: `docs/sieges.md`, `docs/beasts.md`, `credit` in the army games' results.
