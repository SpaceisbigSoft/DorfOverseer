# Fortress culture

Every fort develops its own way of building. Your trait sliders set its
character, and what happens to the fort shifts it over time. The AI then digs,
furnishes and decorates every new level in that style. The panel's **Culture**
tab (Ctrl-Shift-O) shows the current style, its written guide, and the fort's
eras.

## From sliders to style: the weights engine

Each style choice is a **decision area** with a few options. Every option has an
affinity (-1 to +1) for some sliders, and an option's score is the sliders times
those affinities, plus the fort's history, plus its quirks. The best score wins.
The areas, options and numbers live in `brain/choices.json` (data, easy to tune);
the scoring is `brain/weights.py`.

| Area | Options | Sliders that weigh most |
| --- | --- | --- |
| Halls and rooms | square, rounded, pillared | Grandeur, Fortification, Welfare, Craftsmanship |
| Finish | rough, smoothed floors, floors and walls, engraved | Grandeur, Welfare, Craftsmanship |
| Statues | 0 to 4 per hall | Grandeur, Craftsmanship, Piety |
| Materials | plentiful, dark, pale, warm, cool, most valuable stone; stone by purpose (dark doors and racks, warm tables and chairs, pale coffins and statues, cool bookcases); wood where it will do (while the fort has wood to spare; beds and bins are always wood) | Greed, Hostility, Piety, Welfare, Craftsmanship, Surface, Agriculture |
| Defence | plain doorway, narrow door, two doors, gatehouse, grand doors | Fortification, Caution, Engineering, Grandeur |
| Level doors | open, a door on each level | Fortification, Caution, Hospitality |
| Worship | none, shrine, grand temple | Piety, Welfare, Hostility |
| Layout pattern | grid, rings, branching, stacked | Industriousness, Fortification, Mining, Verticality (used from milestone 4) |

Spacing and Room size act directly, not through the engine.

What you turn down also counts: a declined or undone gate style or temple
leans its area away from that option (0.15 per signal, at most 0.45), shown as
"leaning away from ... (you turned it down)". See [learning.md](learning.md).

Two things keep forts individual but steady:

- **Close calls in taste** use the fort's seed and the kinds and years of its
  lasting events. Halls and rooms, Finish, Statues, Materials, Worship and
  Layout pattern are taste. Defence, Level doors and Traps keep their existing
  rules. Choices within the active close-call band (normally 0.15 score points)
  enter the draw, with more weight for higher scores. A low-scoring option
  elsewhere in the area cannot widen the band.
- **Choices stick.** An age can reopen just one taste choice, at most once in
  five years and never in a Traditionalist fort. The closest call among the
  areas whose scores have moved since their draw gets that chance. A challenger
  can still win by clearing the stickiness margin and exceeding the gap the
  choice started with. Kept choices retain their original scores and explanation
  across reports and reloads. The last 64 events are kept individually, with
  older events folded into the fort's draw.
- `culture_lots_on` defaults to `true` in `config.json`. Set it to `false` to
  use the founding-seed rule. `fort_seed: 0` and histories without a seed
  also use that rule. Existing choices carry over when lots are enabled.

The **Culture** tab lists each area's choice and the two or three sliders (or
history) that pushed it most, e.g. "Defence: Two doors, one behind the other -
Fortification +80, 3 sieges". The AI strategist sees the same list and may
overrule a choice with a reason, shown as [AI] with its reason; that holds only
until you move the sliders behind it.

## How history shapes it

| What happens | Effect |
| --- | --- |
| A siege | pushes Defence toward two doors, Level doors toward doors, Materials toward dark stone (up to 4 sieges); -15 Spacing each (up to -45) |
| A great beast is slain | pushes Halls, Finish and Statues toward the grand options (up to 3), and a memorial hall named after it |
| Citizens die | pushes Worship slightly toward a shrine |

Since 0.95 these also push the sliders the engine reads (each capped): a siege
+20 Fortification (up to +60), a slain beast +10 Grandeur (up to +40), every 5
citizen deaths +5 Piety (up to +25). They show in a choice's "why" as "its
history (Piety +10)".

## The fort's own leanings and the site's (0.95, brain/leanings.py)

So that two forts with the same sliders still build differently:

- **Its own leaning**: when the AI first keeps a fort's memory, each trait gets
  a small offset (-15 to +15) drawn from the fort's seed, kept in the save.
  Militarism and Growth never lean: they are your targets.
- **The site's**: read from each full report: rich ore +10 Craft, precious
  metal +10 Greed, magma +5 Craft and +5 Engineering, running water +10
  Engineering, a cavern close below or already worked +10 Caution, goblins in
  the world +10 Fortification (+15 at war), the elves' tree quota +10 Mining
  (stone over wood), human traders +5 Outsiders. At most 20 on one trait.

Both lean **only the style engine** (the close calls above): your soldier
share, population target, reserves and every other direct effect stay what
you set. The window shows them under the selected slider ("This fort leans
+21: own +11, the caverns +10 (style only)"); the Culture tab names them in
each choice's why. At default sliders the top two options of every area now
sit within the close-call band (0.15; the defaults' head start cut to 0.1), so
the seed and the leanings decide: over 300 seeds a default fort takes 180 or
so different styles (one before 0.95), the plain default still the most common.

## Quirks (earned, never chosen)

A fort earns a quirk when its sliders lean far one way for a season and the
right things happen to it. Nothing is picked in the panel. Once earned, a quirk
stays until a much stronger opposite holds (usually for a year). At most 4 at
once, and at most one new one per season. Scripts check them every cycle (no
tokens); the AI never grants or removes one. The Culture tab shows each quirk,
when and why it was earned, what it does, and what would make it fade.

| Quirk | Earned when | Lost when | What it does |
| --- | --- | --- | --- |
| Stonebound | Craftsmanship 50+ and Greed 30+, with more stone than wood, for a season | wood 3x the stone, or Craftsmanship -50 or lower, for a year | rock pots instead of wooden barrels; never picks wooden furniture |
| Restless | 3 new styles (eras) in 2 years | no new style for 3 years | choices follow the sliders at once; close calls go either way |
| Traditionalist | no new style for 5 years and Caution 30+ (for a season) | 2 new styles in a year | choices change only when the sliders push hard the other way |

Restless and Traditionalist exclude each other. More quirks arrive with the
systems they bend (see the roadmap).

### After the first year (0.110, `saga_character_on`, brain/character.py)

- A quirk earned by the sliders alone (Warren, Trapsmiths) has places of its own (4); the 4 above are for what the fort lived through.
- When those are full, the oldest one held 2 years makes room for a new one, once a year at the most, and rests 4 years.
  One that guards the fort (soldiers, traps, stores of drink, the dead laid to rest) never makes room.
- No quirk is earned while what would end it holds.

## Customs (sliders, 0.105.29, brain/customs.py)

Customs are small fixed habits a fort keeps while its sliders hold them: no
earning, no fading, no AI. They are not quirks (above). Each preset meets two
of its own and no other preset's; at the default sliders none applies. A custom
only changes where a new level goes or how one room kind is laid out, so it
also works in forts whose plan is already drawn. The journal's `start_project`
actions carry `"customs"` (the ids that shaped that level), and the scorecard
counts them, one line per preset.

| Preset | Custom | Thresholds | What it does |
| --- | --- | --- | --- |
| Monastery | `cloister` | Piety 100+ and Welfare 40+ | temples ringed by a pillared walk, 1 tile in from the walls |
| Monastery | `cells` | Piety 100+ and Welfare 40+ | bedroom levels in the halls district, beside the temple |
| Merchant city | `wide_ways` | Trade 80+ and Outsiders 50+ | every level's approach corridor 3 wide |
| Merchant city | `market_gate` | Trade 80+ and Outsiders 50+ | the tavern level in the gate band (the 3 levels under the way in) |
| Hermit hold | `winding_ways` | Outsiders -120 or lower and Caution 30+ | approach corridors 1 wide and dog-legged, while 50 citizens or fewer (80 before 0.119) |
| Hermit hold | `hidden_hold` | Outsiders -120 or lower and Caution 30+ | no new level at or above the surface |
| War-hold | `gate_barracks` | Militarism 100+ | barracks and archery levels in the gate band, facing the way in |
| War-hold | `armoury` | Militarism 100+ | barracks get an alcove past the racks with a weapon and an armour pile |
| Deep mine | `deep_hall` | Mining 100+ and Verticality 60+ | the dining level in the industry district's band (the deepest) |
| Deep mine | `ore_piles` | Mining 100+ and Verticality 60+ | workshop levels get one 5x5 stone (and ore) stockpile room |
| Garden fort | `field_hall` | Agriculture 80+ | the dining level at the farms' elevation (3+ under the surface), or (0.105.47) just under the fields above ground (first, at Surface 50+) |
| Garden fort | `field_kitchens` | Agriculture 80+ | a workshop level of food shops only, placed as `field_hall` |

A mixed fort may meet both dining customs: `deep_hall` wins over `field_hall`.
(0.105.47) With `field_hall` the fort's statue gardens go in the soil band (the
farms district) too, and the garden court above ground (brain/planner_garden.py)
comes with Agriculture 100+, Grandeur 30+ and Surface 50+.
Earned quirks keep the last word on a level's ways (Narrow ways, Great shaft).

## Construction (sliders, 0.105.30)

The keeper builds as well as digs, from a small fixed vocabulary; grand
design (towers, storeys, a walled town) is left to the future AI agent. At the
default sliders nothing new is built. One surface project builds at a time (the
keep, a hall or the gate wings), one stage at a time, and never in a young fort
or while enemies can reach the dwarves. Every tile placed is recorded so it can
be taken down exactly.

| Piece | Sliders | What gets built |
| --- | --- | --- |
| Keep (since 0.103) | Surface 50+, or the Sky-reachers quirk | a walled ring with one door, roofed (`place_keep`) |
| Field hall | Surface 50+ (Garden fort) | a 9x7 walled dining hall by the fields, roofed; glass windows with Grandeur 40+; block floors over soil with Craftsmanship 40+ (`place_hall`) |
| Market hall | Surface 30+ and Trade 80+ (Merchant city) | the same hall 6-15 tiles from the depot, never on the wagon road |
| Gate wings | Fortification 100+ and Surface above -50 (War-hold) | two 5-tile wall arms from the gatehouse's front corners, never closing a courtyard (`build_wings`) |
| Soil floors | Grandeur 40+ or Craftsmanship 60+ | block floors on the soil tiles of a finished dining hall, tavern, temple, library or memorial (`floor_rooms`) |
| Sealed cavern openings | Fortification 80+, Surface -50 or lower, Outsiders -100 or lower (Hermit hold) | cavern openings 3 wide or less walled for good, no door, never with a citizen beyond or a cavern well on that layer |

The Deep mine and the Hermit hold (`underground_only`, `hidden_hold`) raise
nothing new above ground. Building stone is turned into blocks first (blocks
build faster, haul lighter and look finished), with any boulder or log as the
fallback. The scorecard has six lines for it (Surface, Fortification,
Craftsmanship, Grandeur); see [building.md](building.md#construction-010530).

## Eras

When the style changes, because you moved a slider or history pushed it, a new
era starts, e.g. "Dark Engraved Pillared era". Levels built in each era keep
that era's look, so an old fort shows its history. The last 12 eras are kept.

**Ages** (0.110): a great event begins an age, an era in the style the fort has: a monarch, a great beast slain, a siege,
5 dead in a year, the 50th, 100th, 150th and 200th dwarf, every 10th artifact, every 5th year, or two years without any change.
One a year at the most. The plan opens a new wing and the design language moves on, as with any era.

**Names** (0.110): each of the six forts has two words of its own for every kind of district and six for its library halls
("The Hollow Shield Hall"). Forts begun before keep theirs.

## What the AI builds with it

- **Rounded halls:** dining halls, temples, storage and workshop rooms lose
  their corners. Bedrooms stay square, since beds sit in the corners.
- **Pillared halls:** rock pillars left standing along the walkways of big halls.
- **Statues:** along the free row of dining halls, along the far wall of
  temples, and around the centre of memorials.
- **Smoothing** is designated as soon as a level is furnished. It covers only the
  level's own new floors and the rock walls around them, never your existing
  rooms and never floors where furniture or a workshop will stand.
- **Engraving** follows once smoothing is done (it needs smooth stone). A
  level waiting for engravers no longer takes up a building slot.
- **Temples:** a hall with a temple zone open to all gods.
- **Memorial halls:** a round 9x9 hall with a statue at its centre, always
  smoothed and engraved, with a meeting zone named "Hall of <beast>".
- **Furniture** that projects are waiting for is ordered in the signature stone
  (beds stay wooden).
- **Entrances** are walled down to a gate in the fort's own style (the first
  match wins):

  | Gate | When | What gets built |
  | --- | --- | --- |
  | Gatehouse | Fortification 100+ and Engineering 50+ | a 1-tile gap with a door, a second door behind it, up to 3 cage traps in the passage behind |
  | Fortified | Fortification 50+, or 2+ sieges in its history | a 1-tile gap with two doors in a row |
  | Grand | Grandeur 100+ | a 2-tile gap with 2 doors, statues flanking it on the inside |
  | Narrow | Caution 50+ | a 1-tile gap with one door |
  | Plain | otherwise | a 2-tile gap with doors (1 tile into a cavern) |

Walls go up first. DF only builds a door with a wall right beside it, so the
doors follow once the walls are built: the next entrance scans see a narrow
gap between built walls and put the doors in. A stockpile in the opening is
moved by the AI first: what's left of it clear of the opening keeps its
settings, or, if too little is left, the same stockpile goes on free floor
nearby.

  The style is picked when each entrance is built, so a fort that lives
  through sieges builds its later gates heavier than its first ones.

## The written style guide

The overseer writes a short guide from the style ("Grand pillared halls,
smoothed and richly engraved; 4 statues in every hall. Furniture in dark stone
(obsidian)..."). With `--ai`, the strategist may rewrite it and refine the
style (hall shape, finish, statues, stone, doors, temple), always within the
options above. It cannot dig anything just by changing the style.

## Where it's kept

- The overseer keeps the history with the fort's chronicle (the save's
  `ai-overseer/mem/chronicle`, copied to `logs\forts\<fort>\memory.json`).
- A copy goes into the save (display only) so the panel can show it, and is
  updated only when something changes, only in autopilot.

## Late years (0.111, `saga_late_on`, brain/late_years.py)

Ten quirks marked `late` in choices.json are earned by what only years give (the fort's age, marches home, treasures, births,
moons lived through, a long peace, the crown, many legends, a hundred citizens, five sieges); each has six names, one a fort.
A quirk that made room stays away eight years. Ages are named after the fort's newest treasure, its monarch or mayor, or the
site it marched on. A fort that has traded, with Trade focus 0 or more, is no Hermit Kingdom because no caravan came.
