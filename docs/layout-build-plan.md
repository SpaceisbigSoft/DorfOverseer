# The layout update: build plan

29 Dec 2026, 21:10, **second version, after two attacks** (Agy on its logic: `Work\layout-join\attack`; a fresh Claude against the code of `dev-0.119-mix`; both: ready after changes, and the changes are in here). **Waves 0 (0, 2a), 1 (1, 2b, 3, 4; 29 Dec 23:58) and 2 (6; 30 Dec 12:45) are built on `dev-0.119-mix`, no game yet; the rest is a proposal.** His word, 20:32: first the build is updated from the research, then everything is tested at once. Merged by Claude from two drafts Codex made apart from each other (`Work\layout-join\plan-sol`, `plan-astra`), from `DF AI Overseer Layout Rules.md` (version 2: A, B and N numbers below) and `DF AI Overseer Spaces Design.md`.

## What the research changes in the Spaces Design

| Section | Change |
| --- | --- |
| 1, mixed forts | stays; now also check that both characters survive when places are refused |
| 2, laws | added: every stage of a work is checked for support, ways, water and open air; the new serves before the old closes |
| 3, hallways | the six forms stay as patterns, not stamps; width by how many walk at once, not by the number of dwarves; areas of one level joined on that level |
| 4, stairwells | **the table 3 / 6 / 9 stairs goes.** One shaft at first, room for a second kept from the founding day; doors and landings are cleared first, then a wider stair or a second one is tried |
| 5, rooms | shop, store and kitchen placed by real walks, the way back and refilling counted; a way round the dining hall; the old dormitory gets a new use |
| 6, going up | Wonder decides unusual form, Verticality height, Grandeur size; start with 2 to 3 levels; the step of 800 to 900 tiles is over today's limit of 700 |
| 7, second lives | stays: a review a year from year 3, at most one small work a year and one large in three. "Built walls can't be engraved" is doubted: one check in the game |
| 9, order | replaced by the packages below |

## The packages

Each has its own switch. Off stops new work and leaves what stands, so a fault is played again from a save before the work was dug.

| | Package | Rules | What is built | Size |
| --- | --- | --- | --- | --- |
| 0 | **The offline bench** | A10 | the maps of `region4`, `brook1`, `goblins1`, `volcano1` and old fort B read into the offline tests; a fort drawn on to 5 years and 100 dwarves (today 120 days on made-up land); the painter for the ten plans. The brook land that already fails offline is mended | L |
| 2a | **The shaft's record** | A1, B1, N2 | one saved record for each shaft (anchor tile, all its tiles, levels, state) that founding, extension and second stair all write; stairs side by side read as one; one footprint for hub, claims and depth check; **the reserved second shaft kept free of halls, landmarks, farms and quarries**. Old saves load as stairs of one tile with their old hub | L |
| 2b | **Wide and second stairs** | A5, B4 | **new forts** may found 3 wide below the gate; **a standing stair is never widened, it gets a second shaft**; closing, walling and shelter know all its tiles; the trigger: landings clear and dwarves still crawl | L |
| 1 | **Safe stages, reload** | A2, N2, N3 | before each cut: support (the check for drawings exists, used for all), ways from every occupied tile, water, open air; after loading, the record against what is dug; each work's reason written down | L |
| 3 | **Character, history, Wonder** | A10, B13, B15, N7 | habits of a fort that repeat, events and seed for close choices, new settings for new works only; **the slider Wonder**; checked that it doesn't change a standing fort's type | M |
| 4 | **Quiet beds, a budget of work** | A4, B3, N8 | places near beds cost points, **no ban**; stairs, shafts and urgent levels are free of it; beds go to a side wing first, nearby digging is done before they move in | M |
| 6 | **Halls, links, landings** | A5, A6, B1, N9 | the six hall forms and landings; links on the level; a way round the meeting hall. **With it the shared part others need: a bridge inside the fort, its lever on the safe side, mechanisms set aside for it** | L |
| 5 | **Work and meals** | B2, A6, N11 | shop, store and kitchen by loads and real steps, a level up or down counted dearer; no strange pile nearer through a wall; a chair to each table; one library zone | M |
| 7 | **Water that can't flood** | A7, B16 | pressure break, shut-offs on the dry side, overflow before water comes in; a drain on the same level where rock is shallow | L |
| 8 | **Gate, court, guests, inner core** | A1, A3, B5, B6 | wagon way of 3 clear tiles; receiving court; guests' way apart; food, drink, beds, prayer, field and water inside the last bridge | L |
| 9 | **Homes and institutions** | B11, N4, N6, N12 | quarters, wards, shrine and temple, named memorials; **Justice shows: no cells at -100, a block of cells at +100 however small the fort**, also at Mining -100 (two places in the code block it today) | M |
| 10 | **Above ground** | B7, B10, B12 | firing deck with its own stair, walled fields and pens, flush roof; then the tower over the shaft | L |
| 11 | **Mines** | A8, B9 | side branches behind a bridge, following the ore; recall and sealing at a breach | M |
| 12 | **Tall halls** | B14, B13 | drawings of 2 and 3 levels with used galleries and a rock bridge, dug from the top; several drawings to a kind (today only the first is read) | M |
| 13 | **Renewal, recovery** | A9, B8, N7 | on top of what exists (`planner_renewal`, `planner_recovery`, `ai-feat-reuse`): four kinds this round: dormitory, first dining room, depot, a second stair for the old one; quarters closed after a disaster and opened again | L |

**Waves for the builders:** 0 and 2a. Then 1, 2b, 3, 4. Then 6. Then 5, 7, 8. Then 9 to 12 side by side (10 after 8). Last 13. Each wave: near tests, one full suite.

**If time runs short, drop first:** the tower, the ceremonial temple of its own, renewal beyond the four kinds.

**When safety rules refuse every place** (shallow rock): first the bed buffer gives way, then the size, then the form; never support, water or the way out. Each giving way is logged.

**The new before the old:** a delivery there and back must be seen before the old one closes. If none comes in a season, the old one is shut to new goods and watched; the work never waits for ever. After a disaster, and in forts under 20 dwarves, it isn't asked.

**Already there, not built again:** the founding place by ground and seed (`stair_site`), a second one-tile stair (`dig_stairwell`), the two-level hall with a railed gallery (`chronicle_hall.json`), new use of empty rooms, ages and habits (`character.py`), mixing (`blend.py`).

**Not now:** stairs of five and more, flights set off from each other, halls of four or five levels, magma forges deep down, liquid mist, a hearing room (no known use in the game), families moved by work, a burial shaft of its own, grazing underground.

## The one test round

| Game | Shows |
| --- | --- |
| New fort, dry hill, 5 years, high Trade and Growth | 1 to 6, 8, 9 |
| New fort, `brook1`, 5 years, high Animals, Surface, Caution, low Wonder | 1 to 10 |
| New fort, `volcano1`, 5 years, high Mining, Verticality, Wonder, Militarism | 1 to 4, 6, 8, 10 to 12 |
| Old fort B, copy, 3 years, middle Wonder | 1 to 6, 9, 12, 13 |
| Offline, no game: Justice -100 and +100 at Mining -100; a fort of high Militarism and Fortification; guests with the inner bridge up; two sliders changed at year 1; steps per load before and after | 3, 5, 8, 9, 10 |
| Short scenes: one for each of the four kinds of renewal at a quicker pace; reload in mid-work, one landing lost, water let out, a breach in the mine, a crash of the population, bed noise at 7, 8 and 9 tiles | 1, 2, 4, 7, 11, 13 |
| First of all, minutes each: his three saves loaded once (first day, no stair, aquifer), and one try to engrave a built wall | the saves, section 7 |
| Night 5's eleven jobs and the scenes of `dev-0.119-mix` | the defence work, chooser, hidden were, mixed forts |

- By night 4's pace (3 to 4 years in 4.8 hours, four games at once) five years take 6 to 8 hours: one long night, perhaps two, with everything above.
- **Offline first, no game:** drawings of all sliders, mixtures and seeds on the same ground, and the reload and route checks. What fails there is mended before the round.
- **Pinning a fault:** every decision is logged with its package; the failing save is played again from before the fault with that one switch off.
- **The danger of testing all at once:** thirteen packages in one game hide each other's faults, and one bad stair voids a night. So the offline checks are a gate: no round before they are green.

## Decided by him, 29 Dec 20:41 (#28498)

1. **Wonder at the high end:** bold streets and homes and big halls, "both".
2. **Hermit forts:** corridors one tile wide, "yes": at private doors and quiet dead ends; where many walk they stay 3 wide (that limit was the advice he said yes to).
3. **The old one-tile stair:** "as suggested": kept as a back stair where it shortens a way or is an escape, else walled up.
4. **Ten unlabelled plans** for him to put in order before the test round: "yes".
5. **Embark saves: made by him, 29 Dec 21:02.** `brook1` (Keycross), `goblins1` (Figureshot), `volcano1` (Praiseshot), one Small or Medium world, DF 53.17, copied and checked in `D:\DF-B\first-save`. Read by the bench 29 Dec 21:33: first days, 7 dwarves, no stair, nothing dug.

## What may go wrong

- A wide stair turns into several stairs for the code (some twenty files take it for one tile; the list: `Work\layout-join\stair-one-tile.md`). Warning: found one 3 wide, cancel, reload, once offline, and count.
- A replacement looks finished while haulers still use the old way. Warning: one delivery there and back before the old one closes.
- Safety zones leave no room to grow. Warning: refused places counted by reason each season.
