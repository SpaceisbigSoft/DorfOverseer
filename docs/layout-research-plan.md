# Research plan: the layout and rooms of our forts

29 Dec 2026, 18:45. A plan only: nothing of it has been started. Asked by the owner (18:37 to 18:38): another round on "fort layout/room design/etc.", "not just in dwarf fortress for how things like this from outside sources could help us"; "a thorough and extensive plan"; "utilizing Agy and Codex as well, use them to get blind outside perspectives".

## The plan in short

- **Five waves:** look at home, foundations, models, methods, then decide. Seventeen tracks. Pictures for you after waves 2 and 4.
- **The first wave needs no web at all.** We have never measured how our own forts are laid out or where dwarves crowd.
- **Codex and Agy answer blind in every wave**, each apart from the other and without seeing our design. Where three independent views meet, we trust it more; where they part, that is a question to test.
- **Every finding must end in something a program can use:** a number, a rule, a shape or a test. What can't is left out.
- **Nothing is built meanwhile.** Night 4, the test suite and night 5 go on as planned.

**The most fragile assumption:** that what makes places work and look good for people carries over to dwarves on a grid. Movement may (it can be measured in a game). Beauty and character can't be measured: that needs your eye. So both have their own test (wave 5).

**What would change the plan:** if wave 1 shows that dwarves don't crowd where we think, the flow track shrinks. If the drawn forts of wave 5 already look distinct and alive, we stop early.

## What we have, and won't do again

| We know | From |
| --- | --- |
| The means of your three forts: axes through all floors, rooms round openings, one module turned, stores round the work | `docs/study-architecture.md`, `docs/study-site.md` |
| **Your main stairs: five stair tiles as a plus in a 3x3, over 50 levels deep, in all three forts** | the same. My design of today missed this: it drew three in a row from guesses |
| How players handle dust, sieges, depots, stress | `docs/community.md` |
| What the old df-ai project did, and that its layouts were fixed blueprints | `docs/prior-art.md` |
| Two rounds by Codex and Gemini on hallways and stairs, one on height and renewal | `docs/spaces-design.md` |

**Thin or missing:** castles, markets, mines and villas came from memory, not sources. Widths and thresholds are guesses. No track ever looked at theory, methods, other games, or how places grow.

## The questions it must answer

1. What is a *good* fort layout for us? How do we score one, so that "better" means something?
2. Is the frame right: one stair, a hall on each level, rooms as slots? Or would a fresh start look different?
3. Where do our dwarves really lose time?
4. How wide, how near, how many stairs, at 20, 50, 100 and 200 dwarves?
5. What makes each type known at a glance, inside, on several levels?
6. How does a place grow for twenty years and look grown, not stamped and not messy?
7. When and how is the old replaced?
8. Which methods give variety without nonsense, and mixtures without mush?
9. What makes a fort *dwarven* and fantastical, not only a sound building?

## Wave 1: at home (no web)

| Track | Question | How | Done when |
| --- | --- | --- | --- |
| **1. Our forts as they stand** | widths, dead ends, loops, depth from the stair, how alike are two forts, two levels? | a read-only measure over saved test forts of all six types, on your PC, after night 4 | one page of numbers a type, with pictures |
| **2. Where they crowd** | which tiles hold many dwarves, how long is a haul, how long a walk to bed and meal? | first the saved reports; if positions are too rare there, a read-only sampler in the next night | the ten worst places in three forts |
| **3. What the builder can do** | every place that takes the stair for one tile; what shapes, heights and changes exist; what each costs | reading the code; then Codex and Agy each look for what was missed | a list with file and line |
| **4. Your own words** | everything you ever said on looks, layout, halls, stairs, height, renewal | the memory and old chats | one page, by theme, with dates; contradictions marked |

## Wave 2: foundations

| Track | Question | Where |
| --- | --- | --- |
| **5. The basic idea** | what is a fort's layout *for*? The frame of today against a clean sheet | first principles, wave 1, and three blind clean sheets (below) |
| **6. Theory of space** | what makes a plan easy to grasp, private or public, pleasant to go through? | space syntax, A Pattern Language, Lynch on paths and landmarks, corridor against courtyard plans |
| **7. Flow and nearness** | lanes for so many walkers; what must be near what; one core or several | crowd engineering (Fruin), facility layout, warehouses, hospitals, stair cores in towers, escape rules |
| **8. Growth and renewal** | how do places grow well, what is kept, what goes first? | medieval towns, How Buildings Learn (layers that age at different speeds), monasteries and castles rebuilt over centuries |

## Wave 3: models

| Track | Looks at |
| --- | --- |
| **9. War-hold and Hermit hold** | ring castles, Krak des Chevaliers, winding Japanese castle ways; hermitages, Cappadocia, Matera |
| **10. Monastery and Garden fort** | Cistercian plan, charterhouses, rock-cut monasteries; peristyle houses, Persian gardens, the Alhambra, terraces |
| **11. Merchant city and Deep mine** | caravanserais, covered bazaars, Hanseatic yards, arcades; Wieliczka, Falun, how mines lay out levels |
| **12. Built by nature, and modern underground** | ant and termite nests (they grow without a plan and still work), mole-rat burrows; Montreal's and Helsinki's undergrounds, Coober Pedy, bunkers |
| **13. The dwarven imagination** | what makes dwarf halls in stories and games feel dwarven: scale, depth, light, bridges, stone. **Traits only, never a copy** of a known place |

For each place: how one moves, what lies by what, how it uses height, how it grew, what makes it unmistakable, and what does not carry over.

## Wave 4: methods and other games

| Track | Question | Where |
| --- | --- | --- |
| **14. Ways to generate** | which simple method grows step by step on ground already half built, on several levels? | shape and graph grammars, cyclic dungeons, growth models, floor-plan generators |
| **15. Telling variety from noise** | how do we measure that forts differ and still are their type? | expressive range, "10,000 bowls of oatmeal", similarity measures; our own likeness check |
| **16. Dwarf Fortress players** | several levels, atria, renovated old forts, what looks machine-made | bay12, Reddit, videos' write-ups, other fort programs (what df-ai's forts were criticised for) |
| **17. Other base builders** | what their players learned the hard way | RimWorld, Oxygen Not Included, Going Medieval, Dungeon Keeper, Songs of Syx, Minecraft halls |

## Codex and Agy: blind outside views

They never see our design, each other's answer, or which answer we hope for. Each job is short and closed: one page of facts about the game, one form, a set length, eight minutes at most.

| When | Blind job for each of them | What it is good for |
| --- | --- | --- |
| Wave 2 | **A clean sheet:** "You have 7 dwarves, then 100, on this ground. How would you lay out the place, and by what would you judge it?" | is our frame a habit or a choice? |
| Wave 2 | **Name the criteria:** ten measures of a good layout, ranked | our score is not only our own taste |
| Wave 3 | **Six types from one sentence each,** no presets named | what does an outsider think a "Hermit hold" is? |
| Wave 3 | **The same type three times,** other ground and other history | what varies for others, what stays |
| Wave 4 | **Attack a method:** each gets the two best methods without names, and says how they fail | weak points before we build |
| Wave 5 | **Guess the type:** drawn forts without labels | do they read as what they are? |
| Wave 5 | **Find the machine:** our drawings among plans of hand-built kind | what gives us away |
| Wave 5 | **Critic:** the final proposal against its sources | wrong or overstretched claims |

A Claude agent answers the clean sheet too, as blind as they are. Then the three are laid side by side. About sixteen short jobs in all. Neither can search the web in these jobs, so web work stays with Claude's agents.

## Wave 5: decide

1. **One list of findings,** each marked: measured by us, sourced twice, sourced once, opinion, guess. What contradicts what, and which wins.
2. **The score:** at most ten measures from question 1, tried on our old forts and your three. If it does not rank yours above ours on plan, the score is wrong, not your forts.
3. **Drawn forts before built ones:** six types and three mixtures, three seeds each, at 1, 5 and 20 years, with side views. Drawing is cheap.
4. **Tests of them:** the two blind guesses above; the likeness check; your eye.
5. **Then games:** only for what drawings can't show.

| Game test | Passes if (set now) | Dropped if |
| --- | --- | --- |
| Wide stair: one tile, three in a row, your plus of five; one fort, 100 dwarves, three games each | goods hauled up by 10 % or more in all three | under 5 % |
| Kitchen beside the dining hall | the walk to a meal a quarter shorter | no change |
| A hall with a gallery on two levels | game speed down by less than 5 %, nobody hurt by a fall in a year | worse |
| Two mixed forts | 9 of 10 levels in the style the shares ask for | 7 or fewer |

## How it is done

- **Agents side by side:** four in wave 1, then up to five a wave, one field each. Each reads and searches alone; nobody sees another's notes before writing its own.
- **Sources:** the original before the retelling; two for anything that shapes the design; each with its date and the day it was read. Facts, opinions and memory marked as such. A site that refuses is named, not gone round.
- **Against us too:** each track must look for evidence against its best answer, and say what it did not find.
- **A fresh reader** checks the ten main claims against their sources before you see them.
- **All raw notes are kept** in one file on your PC, not only the summary.
- **Your forts give ideas, never models.** Nothing is copied from them, from stories or from other games.
- **It stops** when a wave brings fewer than three new usable rules. I'll say so plainly.

## What you get

1. **After wave 2:** the measures and what our own forts look like, on two pages.
2. **After wave 3:** a picture page for each type: what it takes from where, plan and side view.
3. **At the end:** the spaces design, third version; the drawn forts; the list of game tests; the file with everything.

## Order and size

| | Agents | Web lookups at most | Blind jobs | Needs |
| --- | --- | --- | --- | --- |
| Wave 1 | 4 | 0 | 2 | night 4 over, for tracks 1 and 2 |
| Wave 2 | 4 | 60 | 4 | - |
| Wave 3 | 5 | 100 | 4 | - |
| Wave 4 | 4 | 80 | 2 | - |
| Wave 5 | 3 | 20 | 6 | your eye |

Waves 2 and 3 don't wait for wave 1 and can run at once. By today's pace (agents took 2 to 11 minutes, blind jobs 1 to 5) the reading of waves 2 to 4 is an evening's work. Wave 5's drawings come after; its games are two or three nights.

**If it is to be smaller:** drop 12 and 17 first, then 15. Never 1, 2, 4 and 5: they decide what all the rest is for.

## For you to decide

1. **How fantastical?** (a) sound buildings with character, (b) those, and one wonder in every old fort, (c) bold everywhere. The plan assumes (b).
2. **All seventeen tracks, or the smaller set?** The plan assumes all.
3. **The stair:** wait for the research, or build it beside it? The plan assumes it waits: tracks 2 and 3 may change its shape.
