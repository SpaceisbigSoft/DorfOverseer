# Three embark saves, made by hand (0.118, package 4.9)

For you, the owner. The bench can play a fort from its first day, but it cannot found one. All real forts so far stood on
one map (`region4`). Three saves from other ground show what no drawn map can. You need about half an hour, most of it the
making of the world.

In short: make one world, copy it three times, embark once in each copy, save at the very first pause, put the three
folders where the bench finds them.

## Before you start

- Use one of your games that stands idle, with its **keeper stopped**. No keeper, no overseer while you do this: it would
  dig the first staircase at once, and the bench refuses a save that has one.
- The game must be the bench's version or an older one (Dwarf Fortress 53.17 with DFHack 53.17-r1), never a newer one.
- Where its saves lie: `D:\DF-B\save` for a game with `prefs\portable.txt`, else `%APPDATA%\Bay 12 Games\Dwarf Fortress\save`.
- `region4` itself will not do: a fort lives there already.

## Step 1: one world, three copies

1. Create a new world. The usual settings are right; **Small** or **Medium** is large enough, with the usual number of
   civilizations and the usual minerals. Don't make a pocket world: it may have no volcano and no goblins.
2. When it is done, go back to the title without embarking, then close the game.
3. In the save folder, copy the new world's folder (`region5` or so) three times and name the copies
   `brook1`, `volcano1` and `goblins1`. Keep the original: a bad embark then costs you a copy, no more.
4. If the world lacks one of the three places, make a second world for that one.

## Step 2: the same for all three

- **Whom to take: "Play now!"** Don't prepare carefully. The seven of `region4` had the ordinary wagon too: 60 drink, 15 meat,
  15 fish, 30 plump helmets, five seeds of six plants, a few animals. With the same wagon only the ground differs, and the
  bench's goals (they come from those forts) stay fair.
- **Size: 4 x 4.** Larger maps make every survey slower and show nothing more.
- **Your civilization: a living dwarven one.** "Choose origin civilization" shows its people and sites. A dying one sends no
  caravan, and the depot and the goods are among the bench's goals.
- **Take no place** with a heavy aquifer, a necromancer's tower near by, or surroundings called sinister, haunted or
  terrifying. Each of these is a test of its own and would hide the others.
- The finder ("Find embark location") knows rivers, magma pools and pipes, soil, clay, sand, and light and heavy aquifers.
  Set only what the site needs. The more you ask, the fewer places it finds.

## Step 3: the three places

### `brook1`: a brook, and sand

| Look for | Why |
|---|---|
| River: yes. A **brook** or a small river **through the middle** of the square, not along its edge | on `region4` the brook is 94 tiles away and the AI finds no way through whole rock to it |
| Sand: yes | no fort has ever had any: no glass was ever made |
| Aquifer: **none**, not even a light one | an aquifer beside the brook forbids every channel, and the save would only prove a no |
| Little soil, rock soon below | the mist hall and the wheel's channel are dug in rock |
| Temperate or warm, some trees | a brook that is frozen for months shows less; without wood no beds |
| Ground that falls away beside the brook, if you can choose | the waterfall needs a hall 2 to 40 levels under the water |

It is for: a first year by a brook, a well on its bank, watered fields, the moat, a water wheel, the mist hall (`works_mist`
waits for exactly this save), glass.

### `volcano1`: magma open to the sky

| Look for | Why |
|---|---|
| Finder: magma pipe, yes. The map shows volcanoes in the mountains | magma that must not be dug for: no cavern has to be opened first |
| The crater **inside the square, off to one side**, some 40 tiles or more from the middle | the wagon stands near the middle; the AI wants its stairs away from the heat |
| One part of the square **not mountain**: grass, soil and trees | on bare rock everywhere nothing grows, and hunger would be the test, not the magma |
| Aquifer: none | as above |
| Metal: shallow metals of any kind | a forge without charcoal wants something to melt |

It is for: the forge hall over magma, smelting without charcoal, obsidian, and whether the AI keeps its people off the crater.

### `goblins1`: goblins next door

| Look for | Why |
|---|---|
| Open the list of **neighbours** for the square: **goblins** in it, marked hostile or at war | only those listed can reach you |
| A goblin site (a dark fortress or dark pits) as near as you find, a few squares of the world map away | the nearer, the sooner the thieves and the first army |
| Also dwarves in the list, and humans or elves if you can | caravans still come |
| **Flat, open, wooded grassland**, some soil, no river across the middle | armies then come from any side, and nothing else is on trial |
| No tower in the list | the undead are another test |

Leave the game's enemies at the usual difficulty and invasions on. It is for: a first year with thieves about, the first
real attack nobody staged, and later the rows of armies on a second kind of ground.

## Step 4: save, at the first pause

1. Embark. The game shows the wagon and **stands paused. Don't unpause it, don't dig, don't change a setting.**
2. Save from the menu and go back to the title. If the game asks for a name, give the folder's name (`brook1`).
   Don't save over anything called `autosave`.
3. Look in the save folder: the folder holds a file `world.sav` of today. That is the sign that a fort was saved.
4. The next copy.

One day too late does no harm. A first staircase, or more than ten dwarves, does: the bench then says "it is not a fort's
first day" and stops.

## Step 5: where to put them

Copy the three folders (copy, don't move) beside the one the bench already plays:

    D:\DF-B\first-save\region4        (there already)
    D:\DF-B\first-save\brook1
    D:\DF-B\first-save\volcano1
    D:\DF-B\first-save\goblins1

The bench only ever plays a copy. Then tell Claude: *the three embark saves are in D:\DF-B\first-save*, with one line on each:
what you saw on the embark screen (aquifer, soil, neighbours). Claude does the rest.

## What the bench does with them (for Claude)

    python "$slot\brain\scenario_bench.py" run --scenario found --slot-dir $slot --game-dir 'D:\DF-Bench' --save 'D:\DF-B\first-save\brook1' --out "$out\found-brook1.json"

- First with `--days 20` for each: is it taken, does a staircase stand within a fortnight, what does the first `survey_water` say.
- Then the whole year (340 days, 70 to 100 minutes), brook first. No type set, so that it compares with `region4`.
- The works' scenes (`works_mist`, `works_power`, `works_forge`, `works_goods`) want a **grown** fort: give one night slot the save
  with `fresh_fort` (`region`: `brook1`), let it play two years, and keep that save as `brook1-grown`. The same with `volcano1`.
- `goblins1` goes to a night slot at once, and as a grown fort to `ground --armies 8`.
- What to compare with: `python tools/ground_years.py brook_sand volcano`, the same year without the game.

## If you have ten minutes more: a fourth

A **glacier**, or bare rock with neither soil nor open water (`ice1`). Without the game this is the ground on which a fort
comes closest to dying: nothing grows, so it lives on its wagon, its animals and one caravan. 0.118 changed the most there,
and only a game can say whether it is enough. Make sure the caravan can come: dwarves in the list of neighbours.
