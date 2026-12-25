# DF AI Overseer: Release Plan (24 Dec 2026)

The order of work for the whole project, in place of the old phase list. Made from 16 area reviews (last night's four forts, a 200-day run, all the code, the 534 open checklist items) and two blind plans by Codex and Gemini, then attacked by Codex, Gemini and a fresh Claude. **No 1.0 is planned.** It is talked about only when every line of section 3 holds.

## 1. Why it went slowly

1. **Proving, not building, is the limit.** The best days merged about 57 parts. In the last 18 days the real forts had one full night.
2. **Nobody checked the effect.** The bridge says "ok" and the rule moves on. Of 526 rules, 207 did nothing in five long runs. Six squads had no barracks for years; 66 raids were sent to a site that can't be raided; all 66 gem-setting orders came to nothing.
3. **Causes were closed one door at a time.** Thirst came back at least seven times, werebeasts six, great beasts six.
4. **One map, one preset.** All four forts are the same War-hold, closed to visitors.
5. **Too few hands in the forts.** In fort A 69 of 101 adults are soldiers, about 31 do all the work. Digging, orders, hauling and halls starve from that.
6. **Deaths have not clearly fallen:** 1.1 a fort-year on 15 Nov, 1.1 on 5 Dec, 0.94 on 24 Dec, and 2 to 15 in the older forts of 26-29 Nov.

## 2. How each release runs

| Step | What |
|---|---|
| 1 | Read the last night's report: deaths, "ordered, never happened", stalls |
| 2 | Wave 1: 8 to 12 packages at once, each owning its files |
| 3 | Wave 2: packages that need wave 1; 3 or 4 reviewers of the whole; Codex and Gemini review |
| 4 | Gate, once: full suite, replay, the way back tried on a copy, one combined test (the bench until the gauntlet of 2.5 exists), no traceback |
| 5 | The owner's yes. One fort for ten minutes, then **one frozen night**: nothing is changed while it runs |
| 6 | One repair wave of at most 8 fixes. A second night if a milestone was missed |

**Rules of work**
1. Done means the effect stands in a log, not "ok" and not "merged".
2. A staged danger runs once per release. A crash, a damaged save, a dying fort or a survival step that never takes effect blocks the release; one lost fight doesn't.
3. After two failed fixes of one thing: a new design, or it waits.
4. One owner closes a cause with all its doors.
5. At most five new behaviours a release. The rest makes existing things work.
6. Every night mixes old and young forts; from Release 2 also another preset, and another map once a save exists.
7. What a map can't do is said once, then rests.
8. No night goes unused. If a release isn't ready, the last one plays.

## 3. The working state

| Area | Now | Working when |
|---|---|---|
| Deaths | 0.94 a fort-year | under 0.3 over 24 fort-years, none from a closed cause; forts reach year 12 |
| Water | wells shut for months to years | a well that gives water, or stored water, on 95% of days from the second winter; nobody dies of thirst |
| Food and drink | plenty; 98% one wine; 0-12% good meals | no drink over 60%, half the meals good |
| Mood | 7-16% unhappy at the end, one peak of 92% | under 10% in every fort, no jump after a fight |
| Work | about 31 workers in 100; 10% of orders cancelled as stuck | the worker floor holds; under 3% stuck |
| Digging | from 1,600-2,000 tiles a year down to 290-1,070 | over 1,000 a year while there is something to dig |
| Army | 29 of A's 69 soldiers never trained | every squad trains; soldiers within 5 of the wanted number |
| Defence | armies beaten in the open; no refuge, second line or engine | eight staged armies beaten, nobody lost in a refuge, a hole in the wall answered |
| World | mandates end in jail, the barony unanswered, trade feeling "terrible" | 90% of makeable mandates met, every meeting ended, own people never "terrible" |
| Big works | cavern wells only | each done once on a map that allows it, its gate seen shut |
| Variety | one fort four times | six forts that differ on five measures; every slider kept shows |
| Ruler | scripted; three promises met, one of them unfinished | a live ruler finishes works under the cap, visible in the game |
| Running | nine hours without a crash | 72 hours unattended; back within 10 minutes after a fault |
| Code | 207 of 526 rules idle | every switched-on rule has acted, or a test shows it does |

## 4. The releases

Size: S one agent, M one or two, L three or four. "After" names what is merged first; everything else runs side by side.

### Night 0: what is already built (0.109.5)
Forts A, B, C, F go on from year 7, an age no current version has seen.
**Must show:** birds kill far fewer than 17; squads without barracks train again; surplus recruits go home; masons get stone; meetings and restarts lose less time. It is the baseline for forts of that age.

### Release 1, 0.110: Eyes and hands
*See every silent failure by breakfast, give the forts their workers back, and stop the cheapest deaths.*

| # | Package | Sub-tasks | Size | After | Milestone |
|---|---|---|---|---|---|
| 1.1 | Room to build side by side | version in one file; pins and shared lists written by a script; settings pinned by file | M | first, alone | two branches merge without a pin renewed by hand |
| 1.2 | Morning report | one page from any run: tracebacks, per rule ordered / ok / refused / again, deaths by cause, stalls by blocker, change against the last run; ranked by harm; the 215 open inbox entries sorted into it | M | 1.1 | run on last night, it names the barracks, the wall tiles and B's cavern way in its top ten |
| 1.3 | Night queue | a job list per slot: start, watch, end what hangs, report, close; saves of several ages kept as starting points; fixed saves for comparison | M | - | four slots work 8 hours on one start |
| 1.4 | Speed measured | caps 100, 200, 300 alone and beside three games, with memory and looks a day; one pair of identical forts for the noise | S | - | the fastest safe cap named |
| 1.5 | Never a lost night | watchdog; keepers told apart by path; free-space alarm; stop after three failed revives | M | - | a killed game is back within 10 minutes |
| 1.6 | Effect ledger, first half | each survival and defence action says what must be true later, and is checked: seen, late, never, undone | L | 1.2 | the night's survival actions all have a verdict |
| 1.7 | Every squad trains | walks to its barracks; empty ranges used; skill gained per squad reported | S | - | no squad 28 days without; 5 skill a year |
| 1.8 | An army the fort can afford | to the wanted number in one season; green squads disbanded whole; worker floor; last smiths and miners never drafted | M | 1.7 | within 5 of the wanted number; workers over the floor |
| 1.9 | A digging crew | 3-6 miners with no other work, counted truly; a stalled dig gets a cause; five rules become one; without a miner the site is kept and nothing new begun | M | 1.8 | miners digging in 60% of looks (now 7%); under 5% of levels cancelled undug |
| 1.10 | The game's word on stock | first a look into the save: why ore, gems and stone are refused; then one shared count of goods the game takes; a refused heap written off, the next tried | M | - | fort A smelts its other ore |
| 1.11 | Birds answered | leash on; children, idle and off-duty soldiers near; posts and escorts for hunts; bone and metal bolts, practice capped; tree budget from year one | L | 1.8, 1.10 | at most 2 bird deaths in the night |
| 1.12 | Cheap deaths | recruits never sent at a were; silk, green glass, bone and shell kept in store; an unconscious patient staged and saved | M | - | none dead of these |
| 1.13 | Small cures | public dining halls not given away; squads away are not lost people; raid sites given up; gem setting and extra bins stopped until cured; sown fields count as fields; "a well" means one that gives water | M | - | each shown on replay |

**Milestone:** the night's report names no silent failure we already knew. Three of four forts dig over 1,000 tiles a year. Under 10 dead.

### Release 2, 0.111: The old killers
*Each cause of death closed with all its doors.*

| # | Package | Sub-tasks | Size | After | Milestone |
|---|---|---|---|---|---|
| 2.1 | Water that stays | a reserve filled before the first winter; a sealed cistern by the cavern lake or the brook; the hatch judged by reach and closing time, tried on a staged beast first; bucket tanks out once it is full | L | - | water on 95% of days from the second winter |
| 2.2 | One were system | the rock vault only (209 stays, no breakout); three others removed; the insane kept in when a were comes | M | - | nobody killed in 8 visits |
| 2.3 | The seal and the gates | walls and raised bridges instead of doors; an ettin kept out; who opens A's door | M | 2.2 | a staged beast that breaks doors gets nowhere |
| 2.4 | Bodies and rot gone | why marked things stay (1,158 marked, dump empty); bodies hauled at death; useful bones kept; butchers for a full yard | M | - | no body indoors over 3 days, no mark over 14 |
| 2.5 | Gauntlet | one game, twelve dangers in a row, vampire, undead, fire and thief among them; saved before each, each judged | L | 1.3 | twelve valid verdicts without a hand on it |
| 2.6 | A replay that answers back | orders that do nothing or are undone; every death a test; fresh fort reports | M | 1.2 | finds the barracks fault in old code by itself |
| 2.7 | A faster game | full reports every second calm day; slow parts first; the cap from 1.4 | L | 1.4 | the AI under 450 seconds a game year in a grown fort (now 780-980) |
| 2.8 | Honest ruler | "met" only with the furniture standing; decrees read back from the game; exceptions told; a stop on deaths | M | 1.13 | every "met" hall complete, scripted ruler in one night fort |
| 2.9 | The wounded | the bleeding first; wound-to-bed time; food; old infections decided; rescue under fire | M | 1.12 | no patient lost for want of care |
| 2.10 | Another kind of fort | one welcoming, peaceful fort founded and played every night from here | S | - | its report shows what breaks |
| 2.11 | Crash drills | overseer, keeper and game killed on purpose; torn save; one fort takes a release first | M | 1.5 | five of five back in play |

**Milestone:** nobody dead of thirst, a were or a missing mood good, in forts of year 7 and more too.

### Release 3, 0.112: Work gets finished

| # | Package | Sub-tasks | Size | After | Milestone |
|---|---|---|---|---|---|
| 3.1 | Orders that end | one record from placed to finished; worker, shop and material checked first; alarm at "none of three ever"; gem setting cured | L | - | under 3% stuck; 10 gems set a fort |
| 3.2 | From ore to soldier | one ledger from ore to worn piece; spare arms melted; flasks, leather | L | 3.1 | a new soldier dressed in 56 days |
| 3.3 | Hands for the work | orders capped by free hands; fixed smiths, masons, cooks, weavers; off-duty soldiers at the benches | L | 3.2 | under 10% of jobs untaken for 5 days |
| 3.4 | Finished means finished | one truth a level; unbuilt pieces get an owner and an age; the heap of 2,902 smoothing marks dropped | M | - | nothing waits 60 days without a cause |
| 3.5 | Works that finish | their tiles reserved; a crew; stage, days and blocker on one line | M | 3.4 | no work stands 28 days |
| 3.6 | Stores and clothes | why trousers aren't worn; bins that fill; goods out of the shops; cloth ahead of migrants; pastures or a cull | M | - | nobody bare while 20 pairs lie |
| 3.7 | Farms and table | fields by need; two or three drinks; cheese, flour and eggs; poor cooking stopped | M | - | no drink over 60%, half the meals good |
| 3.8 | Defence audit | every gate piece, lever, bridge, engine and trap: ordered, standing, reachable, days waiting | S | - | A's bridge (1,810 days) stands or is given up |
| 3.9 | Effect ledger, second half | the other actions | M | - | 90% of a night's actions judged |
| 3.10 | Idle and quarrelling rules | the 207 sorted: wake, waits for, delete; rules that undo each other get one switch with a gap | L | - | under 5 flips an object a year; no idle rule without a test |
| 3.11 | What kills old forts | forts of years 8 to 12 played on; each cause found and closed | L | 1.3 | deaths no higher than in young forts |

**Milestone:** nothing ordered over a year ago still waits without a named reason.

### Release 4, 0.113: The world outside, and a live ruler

| # | Package | Sub-tasks | Size | After | Milestone |
|---|---|---|---|---|---|
| 4.1 | Mandates and barony | followed to the end; missing recipes; leather and bars kept back; the barony accepted | M | - | no jail for a makeable mandate, no liaison leaves unhappy |
| 4.2 | Trade that matters | the first caravan; stock toward agreements; feelings read and answered; late caravans freed; A's inner depot | L | 4.1 | five times the bought value, never "terrible" |
| 4.3 | Errands beyond pillage | explore, rescue, artifacts, tribute, peace, trade; the big file split first | M | - | each sent and back once |
| 4.4 | The open fort | visitors, residents, performers, guildhalls, a jail with water | M | 2.10 | every petition kind answered |
| 4.5 | A saga worth reading, quiet notes | people counted once; one line for a curse; one line a standing matter; Needs you only for what he can do | M | - | no subject over 15% of a year; under 300 notes a year |
| 4.6 | First live ruler | sign-in and model check, one fort, the cap, a morning page | S | 2.8 seen | six councils, 90% valid answers, two works finished, no survival step touched. **Needs his yes to tokens** |
| 4.7 | Camera and ruler in view | whole stories instead of a tour; his names on halls, his works on camera | M | 2.8 | tour under 30%; each work with a name and a shot |
| 4.8 | Honest bridge | same count on both sides; version checked before writes; no order sent twice | M | - | refused under 1.5% (now 4%) |
| 4.9 | Other ground | maps with brook, sand, volcano, goblins near; every planner run on them without the game | M | his embark saves | six works on three maps: a plan or a proven no |

**Milestone:** the live ruler has finished two works under the cap, and no fort's own people feel "terrible".

### Release 5, 0.114: A fort that can be attacked
*Two proof nights: one of armies, one of caverns.*

| # | Package | Sub-tasks | Size | After | Milestone |
|---|---|---|---|---|---|
| 5.1 | Siege proving ground | army after army on one copy; kills credited to trap, post and gate | M | 2.5 | eight armies a night, none void |
| 5.2 | A refuge that holds | one level chosen in peace, stocked, watered, one door | L | 2.1 | in ten dangers, everybody inside nine times |
| 5.3 | A second line | bridge and traps behind every way in; one way kept open | L | 2.3 | a beast breaks the hatch and gets no further |
| 5.4 | The archers' room | openings, posts, bolts, one ballista, dug as one room | M | 5.3 | a kill from the posts, a ballista armed |
| 5.5 | The dug breach | a new hole noticed, squads there, refuge away, wall mended; reinforced walls and bolt throwers if DFHack can place them (looked up in Release 2) | M | 5.1, 5.2 | a staged hole answered within a day |
| 5.6 | Cage traps, dogs, thieves | at both gates; sieges counted honestly | M | 5.4 | a cage has held something |
| 5.7 | Odds that learn | fight records feed the odds | M | 5.1 | over 30 fights, 2 to 1 won nine times in ten |
| 5.8 | Caverns opened for good | why the last mark vanishes; the bridge; other ways; by year two | L | 3.8 | three of four forts fetch silk and shut in time |
| 5.9 | Cavern beasts killed | the Drop; crossbows at the choke | M | 5.8 | two of three staged beasts die, nobody lost |

**Milestone:** eight armies in one night, no fort falls, under one dead an army.

### Release 6, 0.115: A fort worth living in

| # | Package | Sub-tasks | Size | After | Milestone |
|---|---|---|---|---|---|
| 6.1 | Care judged by its effect | each need before and 28 days after; what fails twice stops; the unexplained "Syndrome" comfort named | M | - | every rule for people says helped or not |
| 6.2 | Soldiers live too | rest by worst need; one owner of who is off duty | L | 6.1 | no need badly unmet for over 20% |
| 6.3 | Halls worth visiting | a finishing crew; tavern, temple, dining hall first; temples not refused; artifacts that stay shown | M | - | five halls finished; tavern and temple worth 2,000 |
| 6.4 | Floors that last | the next floor before the last is full; empty rooms used again | M | - | 80% of levels on a floor every year |
| 6.5 | A royal court | a suite planned as one work, fine furniture | M | 6.3 | four rooms at 10,000 |
| 6.6 | Craft for its own sake | benches for free time; masterpieces counted; a library that writes | M | - | craft need under 40%; a copy and two works |

**Milestone:** under 10% unhappy in every fort for its last two years.

### Release 7, 0.116: Six different forts
*Two nights: three new forts and an old one each.*

| # | Package | Sub-tasks | Size | After | Milestone |
|---|---|---|---|---|---|
| 7.1 | Six forts founded | six presets, seeds, charters; one agent a fort mends what its preset breaks | L | - | all six reach year 3 |
| 7.2 | Every slider shows | something added and something withheld in a grown fort; hollow ones merged with his yes | L | - | each acts at both ends in a third of the reports |
| 7.3 | Character that goes on | quirks and eras after year one; names of their own | M | - | a change every two years |
| 7.4 | Stances and squads with character | build, craft, arm; weapons by culture | M | - | each stance finishes 5 orders a season |
| 7.5 | One look at the window | every tab, caption and the watch page, in pictures | S | a fort running | no cut text |

**Milestone:** at year 3 no two forts share hall order and hall shape; each preset wins most of its own lines.

### Release 8, 0.117: Water, power, magma

| # | Package | Sub-tasks | Size | After | Milestone |
|---|---|---|---|---|---|
| 8.1 | Works bench | water or magma set beside rock on a copy; a leak forced | L | 3.5, 4.9 | each gate seen shut, nobody hurt |
| 8.2 | Brook works | irrigation, moat | M | 8.1 | each done once |
| 8.3 | Pumps and power | pump stack, wheels, windmills | L | 8.1 | power over need for a year |
| 8.4 | Magma and mist | forge hall, mist | M | 8.1 | a forge without charcoal; mist on passers-by |
| 8.5 | Glass and obsidian | on the maps that allow it | M | 4.9 | each made |
| 8.6 | The ruler's bigger menu | landmark, hall, mist, missions | L | works seen once | three new kinds finished |

**Milestone:** a table of works by map, each done or proven impossible.

### Release 9, 0.118: Showpieces, crafts, animals

| # | Package | Sub-tasks | Size | After | Milestone |
|---|---|---|---|---|---|
| 9.1 | Showpieces | the two-level landmark to the end; openings; garden court; renewal | L | - | one in every fort |
| 9.2 | Mansions and whole-fort plans | joined rooms; the grand plan in one fort | L | 6.4 | one mansion lived in; a plan followed five years |
| 9.3 | New crafts | porcelain, dyes, toys, potash, bees | M | - | each made and used once |
| 9.4 | Zoo and taming | catches tamed or shown; a training zone for war animals | S | 5.6 | one tame, one on show |
| 9.5 | One cart line | stone from a deep level | M | - | 100 stones moved |

**Milestone:** each fort has one thing worth showing a friend.

### Release 10, 0.119: Long life

| # | Package | Sub-tasks | Size | After | Milestone |
|---|---|---|---|---|---|
| 10.1 | Forts to year 20 | speed within 20% of the first years at equal numbers; what fails late, closed | L | - | two forts past year 15 |
| 10.2 | Idle rules out | what still never acted is removed; the old strategist and its window too | L | 3.10 | the "waits for" list is empty or tested |
| 10.3 | Does the live ruler earn its keep | scripted, frozen and live from the same saves, twelve pairs, judged unnamed | L | 4.6 | he decides: keep, cut, drop |
| 10.4 | The newest game | DF and DFHack updated on a copy first; game folders of their own | M | - | suite and one night green |
| 10.5 | Set up from nothing | the guide followed on a clean folder | S | - | a fort runs from it |

**Milestone:** 72 hours without a hand on it.

### Release 11, 0.120: Everything green
No new parts, the code frozen. Every line of section 3 is ticked from logs over several nights with ages, presets and maps mixed; then 72 hours without a break. What is red is mended and its proof repeated. **Then, and not before, 1.0 may be talked about.**

## 5. How many nights

Night 0, about two nights for each of ten releases, and about four at the end: **some 25 nights if it goes well, up to 35 if not.** Codex guessed 20-30, Gemini 10-14. It is an estimate: no past plan ever finished its proving half.

## 6. Decisions only the owner can make

| # | Decision | Proposed | Needed for |
|---|---|---|---|
| 1 | A floor of workers that holds against Extreme Militarism | 45% of adults | 1.8 |
| 2 | Old forts' angry wildlife: reset it, lower the game's setting, or leave it | leave it, and see whether 1.11 is enough | 1.11 |
| 3 | The night queue may start and close games by itself | yes | 1.3 |
| 4 | The watchdog on his PC | yes | 1.5 |
| 5 | One new peaceful fort | yes | 2.10 |
| 6 | Three embark saves made by hand: brook and sand; volcano; goblins near | before Release 4 | 4.9 |
| 7 | Tokens for one live-ruler night | cap 150,000, no great works | 4.6 |
| 8 | Merging sliders that show nothing | decide on the list | 7.2 |

## 7. Parked, and why (nothing is deleted)

| Parked | Why |
|---|---|
| Berserk bench | three cases in 24 fort-years; nobody else died of them |
| Bait room, ambush, lure pocket | three traps for one job; the Drop is finished instead |
| Catapults | one ballista first |
| Offline rule-writer, forked-pair verdicts | reading logs finds more; 10.3 settles the rest |
| Moat, magma and glass on the present map | the map can't: other maps in Release 8 |
| DFHack's own test harness | the bench does the job |
| Tantrum and justice work | none seen in 24 fort-years; opened again at the first killing |
| Conquest, alliances | need years and a monarch |
| Comparison with the speed of 15 Nov | that save is gone |

## 8. Which files clash

One owner after the other: 1.8, 1.9, 1.11 (squads and draft); 1.10, 1.11, 1.13 (order holds); 2.2, 2.3 (threats); 3.1, 3.2, 3.3 (orders); 3.4, 3.5 (projects); 5.3, 5.4, 5.6 (gates); 5.2, 5.5 (shelter); 5.8, 5.9 (cavern way); 6.3, 6.5 and 9.1 (hall polish); 8.1 to 8.4 (waterworks). Files at the size limit are split one release earlier: `ai-feat-arrivals` before 1.11, `planner_missions` before 4.3, `ai-cavern-way` before 5.8.

The evidence, package by package: `Work\plan-0.110\areas\*.md` in the log folder.
