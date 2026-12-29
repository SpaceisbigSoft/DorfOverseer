# Research plan: the layout and rooms of our forts

29 Dec 2026, sixth version, **frozen 18:59: Codex, Agy and a fresh Claude each say READY to this text** (their words: `Work\plan-0.118\w168`). It took six rounds; all three had refused the first version, each alone and largely for the same reasons.

Asked by the owner (18:37 to 18:41): another round on "fort layout/room design/etc.", "not just in dwarf fortress for how things like this from outside sources could help us"; "a thorough and extensive plan"; "utilizing Agy and Codex as well, use them to get blind outside perspectives"; how fantastical a fort gets "maybe ... should be a separate slider".

## The plan in short


- **Nineteen tracks in five waves:** at home, foundations, models, methods, then decide. Every track reports; none is dropped on the way.
- **First what you said, the sliders and the ground** (tracks 3, 4 and 5, no waiting), then the reading, then the measures of our own forts when night 4 is over.
- **Codex and Agy answer blind in waves 2 to 5**, apart from each other and without seeing our design.
- **Every finding becomes a rule of the sliders,** not of a preset: "the higher Piety, the ...", so that mixtures work by themselves. The six types are only test points.
- **Forts are drawn by a script that follows the rules,** step by step on real ground, never by hand.
- **Nothing is built into the AI meanwhile.** Night 4, the test suite and night 5 go on untouched.

**The most fragile assumption:** that what works for people carries over to dwarves on a grid. Movement can be measured in the game; beauty and character need your eye. Each has its own test (wave 5).

## What we have, and won't do again

| We know | From |
| --- | --- |
| The means of your three forts; their main stairs are a plus of five stair tiles in a 3x3, over 50 levels deep | `docs/study-architecture.md`, `docs/study-site.md` |
| How players handle dust, sieges, depots, stress | `docs/community.md` |
| What the old df-ai project did | `docs/prior-art.md` |
| Codex's and Gemini's rounds on hallways, stairs, rooms, height, renewal | `docs/spaces-design.md` |

**Thin or missing:** castles, markets, mines and villas came from memory; widths and thresholds are guesses; no look at theory, methods, other games, how places grow, what the ground allows, or what you see on the screen.

## The questions it must answer

1. What is a good fort layout for us, and how is it scored?
2. Is the frame right: one stair, a hall on each level, rooms as slots?
3. Where do our dwarves really lose time?
4. At 20, 50, 100 and 200 dwarves: which hall widths, what beside what, how many separate stairs and how wide each, does the evidence support? What no test of ours has shown at a number of dwarves is marked as a guess for it.
5. What makes a kind of fort known at a glance, on several levels, and by which sliders?
6. How does a place grow for twenty years and look grown, not stamped and not messy? What is replaced, when and how?
7. Which methods give variety without nonsense, and mixtures without mush?
8. What makes a fort dwarven and fantastical, and how does a slider of its own (**Wonder**) set how much?
9. What of all this does one notice when watching, one level at a time?

## Wave 1: at home (no web)

| Track | Question | How | Ends with |
| --- | --- | --- | --- |
| **1. Our forts as they stand** | widths, dead ends, loops, depth from the stair, likeness of forts and levels | a read-only measure over saved test forts, age and number of dwarves noted with each; after night 4 | a page of numbers and pictures |
| **2. Where they lose time** | where dwarves stand together, where they wait, how long a haul or a walk to bed and meal takes | **First look what our reports hold.** Once a day shows where dwarves are, never how long a trip took. If more is needed: a small pilot of a read-only sampler on a copy of its own, outside nights 4 and 5, that must first prove it catches the start, end and delay of trips | the ten worst places; or, plainly, "crowding seen, delay not known" |
| **3. What the builder can do** | every place that takes the stair for one tile; shapes, heights, changes that exist and their cost; **all sliders and what each moves in a layout today; and how a test copy can be given a wide stair or a gallery without touching the AI's own code, and without its planner undoing it** | reading the code; then Codex and Agy each look for what was missed (they see code here: this is a check, no blind view) | a list with file and line; a table of sliders |
| **4. Your own words** | everything you said on looks, layout, halls, stairs, height, renewal | memory and old chats | a page by theme, with dates; contradictions marked |
| **5. The ground and the game's rules** | how often do aquifers, caverns, soil, water and slopes forbid a second stair or a tall room? What does the game itself do with stairs, crowding, room value, openings, falls, light? | our saved embarks counted; the wiki's mechanics pages, versions noted; what only a test can tell is listed | what is possible where; a list of facts, each marked known or to be tested |

## Wave 2: foundations

| Track | Question | Where |
| --- | --- | --- |
| **6. The basic idea** | what is a layout for? The frame of today against a clean sheet | wave 1 and three blind clean sheets |
| **7. Theory of space** | what makes a plan easy to grasp, private or public, good to go through? | space syntax, A Pattern Language, Lynch, corridor against courtyard plans |
| **8. Flow and nearness** | lanes for so many walkers; what near what; one core or several | crowd engineering, facility layout, warehouses, hospitals, stair cores, escape rules |
| **9. Growth and renewal** | how do places grow well, what is kept, what goes first? | medieval towns, How Buildings Learn, castles and monasteries rebuilt over centuries |
| **10. What the watcher sees** | what reads well on the screen, one level at a time? Does a tall hall show as one? Is change noticed? Where does the eye go? | level and camera design, cutaway drawing, city builders one likes to watch, your remarks from track 4 |

## Wave 3: models

| Track | Looks at |
| --- | --- |
| **11. War-hold and Hermit hold** | ring castles, Krak des Chevaliers, winding Japanese castle ways; hermitages, Cappadocia, Matera |
| **12. Monastery and Garden fort** | Cistercian plan, charterhouses, rock-cut monasteries; peristyle houses, Persian gardens, the Alhambra, terraces |
| **13. Merchant city and Deep mine** | caravanserais, bazaars, Hanseatic yards, arcades; Wieliczka, Falun, how mines lay out levels |
| **14. Built by nature, and modern underground** | ant and termite nests, mole-rat burrows; Montreal, Helsinki, Coober Pedy, bunkers |
| **15. The dwarven imagination, and Wonder** | what makes dwarf halls feel dwarven: scale, depth, light, bridges, stone. Traits only, never a copy. How it differs from Grandeur (how large and rich) and Craftsmanship (how fine) |

For each place: how one moves, what lies by what, how it uses height, how it grew, what makes it unmistakable, what does not carry over, **and which slider would call it up**.

## Wave 4: methods and other games

| Track | Question | Where |
| --- | --- | --- |
| **16. Ways to generate** | which simple method grows step by step on ground half built already, on several levels, and blends two characters? | shape and graph grammars, cyclic dungeons, growth models, floor-plan generators |
| **17. Telling variety from noise** | how is it measured that forts differ and still are what the sliders say? | expressive range, similarity measures, our own likeness check |
| **18. Dwarf Fortress players** | several levels, atria, renovated old forts, what looks machine-made | bay12, Reddit, write-ups, other fort programs |
| **19. Other base builders** | what their players learned the hard way | RimWorld, Oxygen Not Included, Going Medieval, Dungeon Keeper, Songs of Syx, Minecraft halls |

## Codex and Agy: blind outside views

Each blind job runs in a fresh session with only what it needs: not our design, not earlier answers, not what we hope for. Only when the blind answers are recorded do fresh critics get the proposal and its sources, as a job of its own. Each job is short and closed: a page of facts, one form, a set length, eight minutes at most, no web.

| When | Blind job for each | Good for |
| --- | --- | --- |
| Wave 2 | **A clean sheet:** 7 dwarves, then 100, on this ground: how would you lay it out, and why? | is our frame a habit or a choice? |
| Wave 2 | **The criteria:** ten measures of a good layout, ranked | the score is not only our taste |
| Wave 3 | **Six characters from one sentence each,** no preset named | what does an outsider take a "closed hold" for? |
| Wave 3 | **One character three times,** other ground, other history | what varies for others, what stays |
| Wave 4 | **Attack a method:** the two best, unnamed | weak points before we build |
| Wave 5 | **Which sliders?** drawn forts without labels | do they read as what they are? |
| Wave 5 | **Find the machine:** our forts among hand-made plans | what gives us away |
| Wave 5 | **Critic:** the proposal against its sources | overstretched claims |

Sixteen jobs, the guesses for the drawings of wave 5 besides, and two for the code check of track 3. A fresh Claude does the clean sheet as blind as they do. **When the three agree it is a lead, not proof:** they learned from much the same books. It counts as opinion until a source or a test bears it out.

## Wave 5: decide

**1. One list of findings,** all in one form: the rule, its number, when it holds, which slider moves it, source and date, evidence against, how the program would use it. Marked: measured, sourced twice, sourced once, opinion, guess.

**2. The score.** Drafted at the end of wave 2 from the criteria, at most ten measures, and frozen. Then tried: you put ten unlabelled plans in order (five minutes): test forts and hand-made ones in one drawing style, clearly different, used for nothing else afterwards. Ten plans in order make 45 pairs; the score should agree with you on at least 33 of them (by luck alone: 1 time in 28). Where it doesn't, we look why; nobody is right from the start, and your own forts get no bonus. A score changed after that needs ten fresh plans.

**3. Forts drawn by the rules.** A throwaway script, apart from the AI's own code, applies the found rules step by step on real saved ground. **Beside each stands what today's builder makes** on the same embark, at the same age and number of dwarves, scored alike: without that comparison any advice to keep or replace today's frame stays provisional. The same fort is shown at 1, 5 and 20 years, plan and side view, each grown from the one before, with something old replaced on the way. **Pairs that part by history alone** are among them: one early fort, the same ground, sliders, seed, age and number of dwarves, but other events; which traces of each story must still be seen at year 20 is written down before they are drawn, and looked for after. The rules are frozen before the drawings that count.
- **A pilot first:** one seed each of the six presets and three mixtures. What it changes in the rules is written down, the rules are frozen again, and **fresh** drawings are made for scoring: three seeds each, and for all six characters both ends of Wonder, Grandeur and Craftsmanship on the same ground and history, one slider at a time.
- Two rules that pull the same thing opposite ways are settled before the freeze: mixtures depend on it.
- All plans in one drawing style, ours and hand-made ones alike, as pictures and as text; the hand-made ones of the same age, size and kind of ground.

**4. Tests of the drawings,** marks set now:

| Test | Passes | Fails |
| --- | --- | --- |
| Which sliders? Codex and Agy each, six forts, the six descriptions given | each names 4 of 6 or more | under 4 for either |
| Mixtures: two parents, three forts | both guessers name both parents in 2 of 3, and point to a trait of each in one connected quarter | less |
| Find the machine: ten plans, five ours | each guesser marks all ten "machine" or "hand", not told how many are ours: 3 to 7 of 10 right (2 or fewer would mean they see a difference too, the wrong way round). What gave us away is written down. Ten plans are weak evidence, and that is said | 8 or more, 2 or fewer |
| History: a pair that parted by events alone | the traces written down beforehand are there at year 20, 2 of 3 or more in each | less |
| Two forts of the same sliders | the likeness check finds them apart, and guessers still give them the same description | either not |
| Wonder against Grandeur: eight pairs | the right end of the right slider in 7 of 8; the same against Craftsmanship | under 7: the rules of Wonder tried so far don't set it apart. You are told which, they are revised, and **you** decide what becomes of the slider |
| Your eye | you look at unlabelled forts one level at a time, as in the game, say which you would like to watch, and what you noticed of tall halls and of change over the years | - |

**5. Game tests,** for what drawings can't show. Each gets its own page before it runs: same save and dwarves for all arms, length, what is measured, what is done with a middling result. **First, unchanged copies of one save show how far two runs differ by luck alone.** No test runs that wave 1 or 2 gave no reason for.

| Test | Measured | Passes | Dropped | Between |
| --- | --- | --- | --- | --- |
| **Wide stair:** one tile, three in a row, a plus of five; 100 dwarves, the same fixed load to carry between the same levels | middle time of a trip between levels; dwarves slowed on the stair | trip 10 % shorter and by more than luck, in all three games; game speed at most 5 % down | gain within luck | three more games, then decided |
| **Kitchen by the dining hall** | steps from food to table | a quarter fewer, beyond luck | within luck | three more |
| **A hall with a gallery** | game speed, falls in a year | at most 5 % slower, no more hurt by falls than in the unchanged copies | over 10 % slower, or clearly more hurt | a year more |

## How it is done

- **Agents side by side,** one field each. Nobody sees another's notes before writing its own.
- **Sources:** the original before the retelling; two for anything that shapes the design; date and day read. Numbers taken from people stay a "guess" until a track or test of ours bears them out; what has no number, no range of dwarves and no slider is an "idea", not a rule. What every fort needs (safe ways, food, beds) stands apart and hangs on no slider. A site that refuses is named, not gone round.
- **Against us too:** each track looks for evidence against its best answer and says what it did not find.
- **A fresh reader,** who gathered and wrote nothing, checks the ten main claims against their sources before you see them.
- **All raw notes are kept** in a folder on your PC with an index, and joined in one file at the end.
- **Your forts, stories and other games give ideas, never models.**
- **Stopping:** every track reports once. Only *further* searching in a track stops when it brings nothing new. Game tests are never skipped because drawings look good.

## What goes into every brief (the reviewers' advice)

- **Readers of waves 2 to 4** get the list of sliders and what the ground allows, but are not told of today's one stair and slot halls as the frame: they might not look beyond it.
- **A finding names** slider, direction, number of dwarves, and a number or "guess"; whether the builder can do it today is added in wave 5 from track 3. Rules with a threshold, or of two sliders together, are welcome: not everything runs in a straight line.
- **Jobs without web are self-contained:** the clean sheet gets a real embark's ground and the game's basic rules; the critic gets the passages of the sources, not links.
- **The descriptions for guessers** hold no preset's name and no words from our rules. A new session for each guess. The split of their answers is reported.
- **Track 18** brings five players' forts of about the drawings' age and size, for "Find the machine".
- **Renewal** (track 9): what sets it off, where the displaced go meanwhile, which ways stay open.
- **The drawing script** must fit a whole fort in: beds, food, workshops, depot, stores, on the ground of track 5.
- **A game test's page** says: what luck alone does between copies; how trips are counted, hauls left unfinished among them, and what is measured instead if they can't be (time to finish the fixed load); that the planner leaves the change alone, or is paused in all arms; that dwarves use the new stair tiles; how many copies ran beside it.

## Order

1. **Now:** tracks 3, 4 and 5: sliders and what the builder can do; your words; the ground and the game's rules. Out of 5 comes a page (one real embark, the basic rules) that all clean-sheet jobs get alike. What the builder can and can't do today is kept back until wave 5.
2. **Then the reading, side by side:** 7 to 15, and the blind jobs of waves 2 and 3.
3. **When night 4 is over and the test suite has run:** tracks 1 and 2. Tracks 6 and 8 and the report on wave 2 are finished only with them.
4. **Wave 4,** with what waves 2 and 3 asked for.
5. **Wave 5.** Night 5 has gone before; the game tests get nights of their own.

| | Agents | Web lookups at most | Jobs for Codex and Agy |
| --- | --- | --- | --- |
| Wave 1 | 5 | 20 | 2 |
| Wave 2 | 5 | 80 | 4 |
| Wave 3 | 5 | 100 | 4 |
| Wave 4 | 4 | 80 | 2 |
| Wave 5 | 3 | 20 | some 60 small ones: a fresh session for each fort or pair guessed (the ten plans of "Find the machine" are one sheet), and two critics |

By today's pace (agents 1 to 11 minutes, jobs 1 to 5) the reading is an evening's work. The script and its drawings come after it, the game tests take two or three nights.

## What you get

1. **After wave 2:** what our forts look like, where time is lost, the draft score; two pages.
2. **After wave 3:** a page with pictures for each of the six characters: what it takes from where, on several levels, and by which sliders.
3. **After the drawings:** the drawn forts, to look through and choose from.
4. **At the end:** the spaces design, third version; the slider Wonder described, with what it was shown to do and what is still open; the game tests with their pages; the folder with everything.

## Decided by the owner, 29 Dec 18:41

1. **Wonder is to be a slider of its own** (working name). Low: sound, plain-spoken buildings. Middle: one wonder in an old fort. High: bold everywhere. The research settles what it moves that no other slider moves, what each end looks like for every kind of fort, and what it never touches (safety, food, beds).
2. **All tracks.** (Seventeen then; the reviewers' two are added: the ground with the game's rules, and what the watcher sees.)
3. **The wide stair waits** for the research.
