# The spaces of our forts: hallways, stairs and rooms, for each type

29 Dec 2026, first version after two rounds: a proposal. **Built so far: section 1 (mixed forts) and one line of section 7.** Codex and Gemini designed blind, then each judged or attacked the other's work; every plan was walked by a script (all joined to its stair, tiles counted). The owner's words it answers to: "give all the different "spaces" in the forts the same review/update as we did for defenses for each of the different fort types/styles, including hallway(s) and stairwell(s) structure"; "when the sliders mix and match between for styles the actual fort style follows the mix not just one or the other"; forts "should be unique and formed organically alongside the forts growing history and the slider positions".

Marks: **[game]** the wiki's word; **[ours]** read in our code or counted; **[players]** a player's opinion; **[real]** a real building; **[guess]** to be tried first.

## What is weak today

- **Every stairwell is one tile wide**, at 100 dwarves as at 7. [ours] Two dwarves in one tile crawl past each other, much slower; lone stairs, doors and corridors are the wiki's first causes of slow ways. [game]
- **Every main hall is 3 wide and bare**, whoever walks in it; the types differ in length and turns, hardly in shape. [ours]
- **A level can be shut off only in a strong fort** (Fortification 70+), and then by one door that everybody squeezes through. [ours]
- **The Hermit hold's winding ways stay 1 wide up to 80 dwarves.** [ours] (50 since this version.)
- **A fort between two types was a copy of the nearer one** (section 1).

## 1. A mixed fort is a mix (built)

Fifteen pairs of types, five mixtures each: 75 forts. [ours]

| | Before | Now |
| --- | --- | --- |
| Favoured rooms taken whole from one type | 75 of 75 | 0; every fort favours rooms of both |
| No custom of either type left | 57 of 75 | 0 |
| No first level of its own | 38 of 75 | 1 (a mostly peaceful mix, rightly without a barracks) |

How: `brain/blend.py` works out how much of each type the sliders hold (60 % of one and 40 % of another gives just that). Then:

- **Rooms are shared out by it.** A type's own rooms are always in its manner (the War-hold's barracks, the Monastery's temple); the others are dealt so that the whole fort keeps the shares. The next level of the same kind may be the other type's.
- **What can be measured is weighed:** size, smoothing, statues.
- **Lists take turns:** customs, favoured rooms, words for names, landmarks.
- **One thing stays the larger type's:** main stone, tone of the names, gate. A fort needs one face.
- **A pure type is written exactly as before.** A type under a fifth has no say.

![From War-hold to Monastery](img/spaces-mix.png)

**Not mixed yet:** what still hangs on one slider passing a line: the garden court, the market hall, gate and traps, some of the Monastery's temple rules. Gates and traps stay so on purpose.

## 2. The laws all spaces keep

1. Two closings on every way from outside to the living fort; every level can be shut off at its stair.
2. A way that 50 dwarves use is 3 wide. One wide is for doors, quiet side ways and forts under 20.
3. **A 3-wide way is closed by a raising bridge.** Three doors in a row can't be built: a door needs a wall beside it. [ours]
4. The stair's width is planned on all its levels before their rooms: an up stair can't be cut into a tile already dug. [game]
5. Each first form works alone; more is added; nothing standing is torn down but once in many years, for a reason.
6. A shop and its pile lie together: a workshop picks material by straight distance and does not see walls. [game]
7. Personal rooms never overlap (they then count for nothing); a tavern or temple keeps one clear floor of 5 by 5 for dancing. [game]
8. Wagons take no stairs: ramps or level ground to the depot, 3 wide. [game]

## 3. Hallways

![Hallways](img/spaces-hallways.png)

| Type | Idea | Width at 20 / 50 / 100 | Grows by |
| --- | --- | --- | --- |
| War-hold | a guarded neck, a bare cross with one bent arm: no long line of sight | 3 / 3 / 3 | an arm a guard room |
| Monastery | a walk round a block of rock, cells on its outer side | 3 / 3 / 3 | one side first, closed to a ring when both ends stand |
| Merchant city | a street with pillars and squares, side ways to shops | 3 / 5 / 5, side ways 3 | the bare shoulders dug out once trade grows |
| Hermit hold | turns twice before the first door, doors never face each other | 3, quiet spurs 2 | short spurs |
| Deep mine | one straight haul, open bays on both sides | 3 / 3 / 3 | a pair of bays at a time, then the next level |
| Garden fort | short arms from a planted court with a well | arms 3, court 3 / 5 / 7 | an arm towards each field |

The War-hold and the Hermit hold are drawn with a door at the stair, as strong forts have today; from 50 dwarves on a bridge takes its place.

**From real places:** the Monastery's walk gives each side one job and keeps guests apart, as the plan of St Gall does; the Hermit's ways grow narrower with depth, as in Derinkuyu. [real]

## 4. Stairwells

![Stair landings](img/spaces-stairs.png)

| Type | Landing | Stairs at 20 / 50 / 100 | Second stair |
| --- | --- | --- | --- |
| War-hold | a guard post: bridge on each side, racks behind doors | 3 / 3+3 / 3+3 | to the barracks at the gate |
| Monastery | a walk round a stone screen, up on one side, down on the other | 3 / 3+3 / 3+3+3 | from the cells to the temple |
| Merchant city | a pillared square, guests on one side, goods on the other | 3 / 6 / 9 | from the tavern to the stores |
| Hermit hold | two turns before the stair is seen | 3 / 3 / 3+3 | hidden, to the reserve store |
| Deep mine | least digging; each flight set off from the last | 3 / 3+3 / 3+3+3 | for ore |
| Garden fort | a terrace with planting, benches, a well | 2+2 / 2+2 / 3+3 | to fields and kitchens |

- **Falls:** something falling may stop at each level or be hurt badly; hatches stop it. [game] Whether our dwarves fall at all without a fight players dispute. Flights set off from each other cure it, where the plan is new.
- **Wide or many?** Two stairs far apart beat one very wide one: shorter ways, and one may be lost. [guess]
- **Standing forts** keep their stair. A second, 3 wide, is dug beside it when it is crowded.

## 5. The rooms

| Space | Worth doing | Parts the types |
| --- | --- | --- |
| **Homes** | the first dormitory is kept for migrants; no more than 50 dwarves to one stair; suites never overlap | War-hold short wings; Monastery cells on the walk by the temple; Merchant 4x4 rooms on a street; Hermit one row; Deep mine many small levels; Garden rooms facing a garden |
| **Eating and drinking** | **kitchen, still and food pile on the dining level** (today only the Garden fort); a dance floor of 5x5 in every tavern | War-hold bare mess in a cross; Monastery long tables in a nave, guests apart; Merchant two halls, citizens and guests; Hermit a nook with a second pantry; Deep mine eats in shifts at the shaft; Garden a ring round planting |
| **Worship, memory, leisure** | tombs on their own level; room kept from the start for the next god | War-hold altar at the end of its axis; Monastery cloister; Merchant statue square and public library; Hermit one small shrine; Deep mine altar beside an open seam; Garden altar inside a statue garden |
| **Work and stores** | a slot for the pile is kept when the shop is planned; a second closing before the reserve | War-hold short forge wings by the armoury; Monastery bench and pile face to face; Merchant sorting bays at the depot; Hermit reserve behind the bend; Deep mine ore, forge, craft one below the other; Garden kitchens to the fields |
| **Guard and care** | hospital near the gate stair and the well, away from range and forges | War-hold watch room at the gate; Monastery a large ward on a quiet hall; Merchant guard and care on opposite arms; Hermit behind two turns; Deep mine a small post every few levels; Garden round the court |

Which nobody can promise: that squads or guests sit where we mean them to.

## 6. What makes two forts of one type differ

As with the defences: ground first, then history, then sliders; lots only between answers about equally good.

| It happened | It leaves |
| --- | --- |
| A wave of migrants | the old dormitory opened again, a dining bay more |
| A god gains many followers | a chapel at the next free place on the way |
| Defenders fall | a memorial bay by the barracks' landing |
| A long siege | a ration room inside the inner closing |
| Many wounded | a recovery ward by the well |
| A vein runs out | the old forge level turns into a store, a new one opens deeper |
| A rich caravan year | a sorting bay at the depot, the street smoothed |
| Wet rock or a cave-in | the hall turns there, a statue at the bend |

This is one table with the chooser's (`brain/planner_war_works.py`): the same engine can hand out these works.

## 7. In which order

| | Build | Needs | It stays if |
| --- | --- | --- | --- |
| 1 | Mixed forts (**built**); winding ways 3 wide from 50 dwarves (**built**) | - | two mixed forts on the bench: rooms of both types stand |
| 2 | **Stairs 3 wide**, planned before the rooms; a second one beside an old one | new game code | the same fort with 1 and 3 wide, 100 dwarves: more hauled a day |
| 3 | Kitchen and still on the dining level | a placing rule | less walked for a meal |
| 4 | The six hallway shapes, 5-wide street, furniture in squares and bays | new layouts | no slower way, the types told apart in pictures |
| 5 | A bridge at each level's stair | new layouts, levers | a staged breach stays on its level |
| 6 | The six landings, with step 2's stairs | new layouts | as 4 |
| 7 | Rooms by section 5; works by history | layouts, one table | two forts of one type differ in three rooms after three years |
| 8 | Flights set off from each other (new forts only) | new game code | fewer hurt by falls |

**Tests that change most.** A: does a 3-wide stair carry more at 100 dwarves, and how much? B: where do they queue, at doors, stairs or bridges? C: do bridges on every level cost more mechanisms than a young fort has?

**Not known.** No source gives widths by number of dwarves: ours are guesses. What a wide hall costs in speed of the game. Whether plain halls trouble anybody. Two wiki pages on fort design and bedrooms could not be read.

## 8. Left out, and why

Three doors in a row (can't be built). One door at the stair of a busy level. Closed stockpile links (a shop beside its pile needs none). Lamps and light under ground. Seats by rank or squad. A stair widened in place under standing rooms.

## What it stands on

Wiki: [Path](https://dwarffortresswiki.org/Path), [Stair](https://dwarffortresswiki.org/index.php/Stair), [Zone](https://dwarffortresswiki.org/index.php/Zone), [Location](https://dwarffortresswiki.org/index.php/Location), [Temple](https://dwarffortresswiki.org/Temple). Players: [stair width](https://steamcommunity.com/app/975370/discussions/0/5792223132448833383), [falls](https://steamcommunity.com/app/975370/discussions/0/4300445619234430950), [fort designs](https://steamcommunity.com/app/975370/discussions/0/4040357419302932008). Real: [St Gall](https://en.wikipedia.org/wiki/Plan_of_Saint_Gall), [Derinkuyu](https://www.ancient-history-sites.com/sites/derinkuyu-underground-city/). No page was confirmed for 53.17. The designs and reviews in full: `Work\plan-0.118\w159` and `w160`; ours: `docs/building.md`, `docs/culture.md`.
