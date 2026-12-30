# Watching and controlling the AI

## The on-screen panel

A small **AI Overseer** panel sits on the right side of the main fort screen
(a DFHack overlay; it's on by default). It shows:

- the mode (Advisor, Co-pilot, Autopilot) and whether the AI is acting,
  watching only, halted, or not running at all
- the building project under way, e.g. `#3 bedrooms level44 dig 40/99`
- the last 5 actions and why each was taken (in Advisor mode or a dry run:
  what it would do)
- up to 2 notes, e.g. "drink is low but there are no plants to brew"
- in Co-pilot mode, its questions, each with **[Yes]** and **[No]** to click
- a **[Halt]** / **[Resume]** button

Move it with `gui/overlay` (DFHack's overlay editor), or hide it with
`overlay disable ai-overlay.status` in the DFHack launcher.

## The kill switch: Ctrl-Shift-H

Press **Ctrl-Shift-H** (works on the main fort screen and while a DFHack
window is open), or click [Halt], and the AI stops changing anything, at once:

- the game side refuses every action that would change the fort, whatever
  the overseer sends (only the on-screen panel keeps updating), except the
  undoing steps: lowering its own alarm, letting dwarves out of its burrows,
  the way out's leave
- the AI stands down at once: its own civilian alert is lowered (never yours)
  and the dwarves in its own burrows (recreation, hospital, calm-down, the
  evil-weather keep-in) are let out; its timers stop acting (the shaft and
  well watches, the screen drivers), and the gate watcher only opens what it
  holds once no danger is near, never shuts
- (the same stand-down happens when the overseer has not checked in for two
  game days, except that its alarm is lowered only once no enemy is in sight,
  or after three days)
- the overseer keeps watching and planning, so you can see what it *would* do
- it's saved with the fort, so a halted AI stays halted after a reload

Press it again to resume. The STOP file in the project folder still works too.
The key is set up in `dfhack-config\init\dfhack.init`; it takes effect after
restarting Dwarf Fortress.

## Modes

Set on the panel's **AI & tokens** tab (Ctrl-Shift-O):

| Mode | What the AI does on its own | What it asks you first |
| --- | --- | --- |
| Advisor | nothing; it only suggests | (shows suggestions) |
| Co-pilot | routine work: orders, helper tools, the civilian alert, finishing levels it started | new levels, cancelling a level or order, switching a tool off |
| Autopilot | everything | nothing |

The overseer must still be started with `--autopilot` before it acts at all;
without it, every mode only watches.

Under the two sliders, **Design** (`design`) sets who designs how the fort
looks, apart from what the AI may do:

| Design | What it does |
| --- | --- |
| Scripts | the layout library builds as it always has |
| Guided | a design language for the fort: hall shapes, motifs, stone, names (from rules; with `--ai`, written by the strategist); every new level follows it, and one library landmark a season (`landmark_pace`) |
| Architect | Guided, plus a landmark now and then (library landmarks without `--ai`) |

Guided costs about 4k tokens an era, Architect about 5-15k a landmark, and
neither costs any without `--ai`. A new fort starts at Guided; a fort whose
settings were saved before the Design track reads Scripts; the keeper's
`--preset` takes such a fort to Guided once (0.105.47), and only its new
levels change. Switching up or down rebuilds and removes nothing already built.

In Co-pilot, answer in the panel: **Yes** and it acts within seconds (even
while paused); **No** and it won't ask about that again for 7 in-game days.
It also learns from the No: it holds back on that kind of thing for 4 weeks,
and after a second No it leaves it to you (see below).

## Needs you

Some things only you can do: answer a citizenship petition (DFHack 53.16-r3
can't), send a Make contact messenger while the trial switch is off, agree to
a residency on DF's petitions screen, answer a meeting the AI can't, give
a strange mood a material the fort can't make or buy... When the AI needs one
of these, it says so in three places:

- the on-screen panel: a purple "Needs you" line with the first one
- the panel's **Needs you** tab (Ctrl-Shift-O): the full list
- the overseer's window: lines starting `NEEDS YOU:`

An item disappears at the AI's next check once it's done.

## What the AI has learned

Ctrl-Shift-O, **Culture** tab, then **Shift-V**: what you don't want (from your
No answers, the AI pastures you removed, the AI orders you cancelled, tools you
switched off, sliders you moved right after it acted), the targets it tuned to
this fort, and how its decisions turned out. **Shift-W** wipes it, for this fort
or for all your forts; Shift-V again goes back to the culture. Details:
[learning.md](learning.md).

## The Rules tab

Ctrl-Shift-O, **Rules** tab: what the AI may build and do on its own. Point at
a line with the mouse and the foot of the window says in a few words what it
does (0.112; on the Army tab too). Every control is listed below in the window's order, with its default. Changes are
saved with the fort and apply at the AI's next check.

On/off switches can also be set from outside the game. Put
`logs\rules-request.json`, for example `{"rules": {"open_caverns": true}}`, in
the fort's DF-AI folder. The overseer applies it once, through the bridge's
`set_rules`, and renames it `rules-request.done.json` with the answer. Only
switches whose default is on or off can be set this way, and (0.105.27)
**Dispose**, as `{"rules": {"disposal": "dump"}}`
(`store`, `melt`, `dump` or `destroy`), and (v35) **Cavern well into an
unfound cavern**, as `{"rules": {"open_caverns": "never"}}` (`ai`, `always`
or `never`; `true` is `always`, and (0.105.36) `false` is `never`:
an off asked for is obeyed. A setting stored as `false` by an older version
reads as `ai`, its default then).

### The fort

- **The fort should:** *Expand toward the Growth target* (the default) or
  *Maintain: keep it as it is*. Expand digs bedrooms up to 20 ahead of the
  population, toward the target, and builds new halls. Maintain holds the
  population where it was when you chose it: no new migrants, and births only
  replace losses. It keeps everything running, and builds no new memorials,
  temples or libraries. Sending dwarves away (Extreme low Growth) is asked
  first in Co-pilot mode.
- **Memorial halls for slain beasts:** one for every beast, at most one per
  season (the default), at most one per year, or never. A memorial that has
  to wait is shown as a note.
- **Landmarks (Guided+)** (`landmark_pace`): one a season (the default), one
  a year, or never. A Guided or Architect fort starts landmarks (0.105.47);
  a Scripts fort never does. Guided builds only its language's own library
  landmarks (the preset's first), Architect any, with `--ai` its own drawings.
- **New levels:** (`floor_layout`) *along a main hall on each floor* (the
  default, `hallway`) or *each on its own (classic)* (`classic`). Along a
  main hall, each new level's rooms go beside a 3-wide hall that runs out
  from the main stair on that floor; classic places every level as 0.105.54
  did. The default holds for new and running forts alike: a save without the
  key reads `hallway`, and only its next levels change, never a standing
  one. From outside: `{"rules": {"floor_layout": "classic"}}`. No preset
  sets it. See [building.md](building.md), "Hallway-first floors".
- **Taverns:** (`taverns`, 0.110; beside the fort's goal) who may come in.
  *private* (the default): every tavern, temple, library and guildhall is for
  the citizens only; artifact hunters, spies and hidden weres come as visitors.
  *private and one public* (`public`): the taverns that stand stay private and
  the AI digs one more for visitors, by the way in and away from the bedrooms,
  tombs, cells and shown artifacts, with its own keeper, goblets and drink. No
  artifact is shown in it. It begins at 60 citizens, once the citizens have a
  tavern of their own; while it waits, a note says for what. *open to all
  visitors* (`open`; the Monastery preset brings it): taverns, temples and
  libraries let everybody in, guildhalls the residents; not in a fort that
  keeps to itself (Outsiders -50 or lower). In both, a danger, a werebeast
  known among the visitors, a heist or a visitor's killing shuts those doors
  to visitors for a while (residents may stay). A door you change yourself on
  DF's location screen is left so until this line is changed. From outside:
  `{"rules": {"taverns": "public"}}`.
- **DF pop cap from Growth/Maintain** (on): the AI sets DF's population cap,
  which decides how many migrants come, to the Growth target, or to the held
  size under Maintain. It lasts for the session; the AI sets it again after a
  restart.

The **Growth** slider (Society tab) sets the target population:

| Slider | What the AI does |
| --- | --- |
| Extreme on, below 0 | the fort shrinks: no newcomers, and one dwarf is sent away every 28 days at -100 (56 at -50...), never below 7. The least skilled adult who isn't a noble or a soldier leaves, the way DFHack's emigration tool sends dwarves off |
| -100 (low) | about 25 dwarves |
| 0 (average) | about 100 |
| +100 (high) | about 250 |
| Extreme on, above 0 | no population cap at all |

Without Extreme it goes in a straight line between those (-50 = 63,
+50 = 175). The window shows what the value you pick means. Maintain wins
over Growth: a fort set to Maintain never shrinks or grows.

### Levels the AI may build when needed

Tombs (coffins for the dead), Hospital, Tavern, Library, Barracks (militant
forts), Archery range (crossbow squads), Statue gardens (in good times), Jail
(cells for the sheriff) and Temple (devout forts) are all on by default.
Switch one off and the AI moves on to its next need. Bedrooms, the dining
hall, basic workshops and stockpiles are always built when missing.

### Burrows, the world outside and visitors (the right-hand column)

- **Keep the wounded in an "AI hospital" burrow** (on; beside the Hospital
  level, 0.104.168). The patients DF wants treated are kept in a burrow over
  the hospitals and the nearest drink and food, and let out when healed.
  A member who grows very thirsty or hungry is let out at once, and none such
  is moved in. A bedridden patient stays only where the burrow has a well
  (0.105.22). Off: everyone in it is let out at once.
- **Keep a dwarf in a tantrum in an "AI calm" burrow** (on; beside the Jail
  level, 0.104.169). The dwarf goes to a free bedroom away from the patients,
  with drink, until calm. The burrows retire themselves in a fort where
  dwarves in a tantrum are seen outside them 90% of 40+ times: DF doesn't
  hold them to a burrow (0.105.24).
- **Tribute a civilisation asks** (0.105.0): *always refuse* (the default)
  or *always pay*; the setting's old value `small` refuses too. It answers a
  meeting's tribute demand. The default was meant to pay a small tribute and
  refuse a large one, but the amount the AI read was a topic index, not a
  sum, so since 0.105.48 it refuses every tribute until the sum can be read.
- **Appoint a messenger, make contact** (on, 0.105.0): a Messenger is
  appointed and sent to make contact. From r10 every fort, the Hermit hold
  too, first makes initial contact with up to 4 of its nearest towns, forts
  and hamlets (one at a time, at least two weeks apart). After that the fort's
  character decides: a welcoming or trading fort (Outsiders 30+, Trade 50+)
  meets a new neighbour every 8 weeks, most forts one a year, a closed hold
  (Outsiders -100 or less) only when the situation calls for it (a war to
  end, an attack while short of friends, a trade it needs). Off: none.
- **Send the messenger by the World screen** (on from r10, 0.105.24): the AI
  drives DF's World screen to send the messenger itself, never under a
  window of yours. Off, the AI only names the site for you to send.
- **Shut to visitors a while after a theft** (on, 0.105.24): after an
  artifact heist, or a visitor killing a citizen, the tavern, temples and
  guildhalls are shut to visitors for 168 days. The library stays open
  (item6: visiting scholars come to write) and shuts only for a visitor's
  killing, for those 168 days. Residents are
  still welcome, and the hospital is never shut. Only the locations the AI
  shut reopen. Off: no lockout, and one under way is lifted.
- **Shut to visitors when mayor swamped** (on; the Merchant city preset turns
  it off; 0.105.24): the same locations (not the library) shut for 56 days when 5+ citizens
  can't complain and at least 3 of the mayor's meetings, half or more of
  them, are with visitors. Then they reopen and are looked at afresh. Never
  at Outsiders 100+. A location you shut is never reopened. A library the
  AI shut before item6 is opened again.
- **Stairs down through a cavern layer** (`deep_descent`, 0.105.48; on the
  Rules tab since 0.112): a closed stair through a cavern to the rock below,
  with workshops down there. *On*: this fort may build it. *Deep mines* (the
  default): only a fort with Depth and Mining ambition both 100 or more does.
- **Construct halls, gate wings, floors** (`construct`, on, 0.105.30): the
  AI builds above ground by its sliders: the surface hall (Garden fort,
  Merchant city), the wall arms at a gatehouse (War-hold), block floors over
  the soil of finished halls, and the stone blocks for them. Off: none of
  these is started or carried on; what is built stays. The keep (Surface
  50+) is not under this switch.
- **Invite a siege (test, once)** (`invite_siege`, Army page, off, R29): on,
  the AI has DFHack's `force` queue DF's own army event
  (`EvaluateAttackAndSendImmediateArmy` in DF 53) for a civ at war with the
  fort (TotalWar before Skirmishing, the most sites first; none: force's own
  event), never while enemies are on the map or in a crisis. It happens once
  per fort: the record is kept in the save (`ai-overseer/siege-invite`) and
  the switch turns itself off; on again, it is refused and turned off. From
  outside the game: `{"rules": {"invite_siege": true}}` in
  `logs\rules-request.json`. The journal says the invitation (kind `siege`),
  an army that never came (30 days), and at the end the siege summary
  (brain/planner_siege_watch.py: survived, deaths, kills, each gate's record,
  the alarm, the shelter, the squads, the field watch).
- **Hunt threats** (`hunt`, Military page, 0.105.45): squads sent out after a
  threat that can't reach the dwarves yet, when they clearly beat it
  (brain/planner_hunt.py): a reserve of at least 3 soldiers (a third of all,
  and one whole squad) stays home, the hunt is called back when a third of
  its soldiers are lost, half are wounded or it lasts over 3 days, and a
  fire breather or flier is hunted only with crossbows. Never in a siege, a
  crisis or with the alarm up.
  - *off*: no hunts (hunters out are called home).
  - *small*: thieves, ambushes near workers, the wounded visitor the
    dwarves drop their jobs for.
  - *ai* (the default): forgotten beasts, titans and megabeasts too, one at
    a time, unless Militarism is -100 or lower or Caution 150 or higher;
    Caution raises the bar the party must clear, Militarism lowers it.
- **World cleanup (speed)** (`world_cleanup`, 0.105.40): what slows the
  game over the years and no dwarf can clean up, taken off the map only past
  the AI's thresholds (lower while the game runs slowly), with a trial run
  first and a journal line before every deletion. Refuse, the dump, the dead
  and forbidden clutter stay the dwarves' (the disposal rules).
  - *off*: nothing.
  - *safe* (the default): spatter (blood, vomit) outside the fort's areas
    (mud and snow kept), long-dead creatures nobody refers to off the game's
    active list, and, of the items no citizen has reached for a year, only
    the low-value kinds, oldest first: remains, body parts, corpses of
    nobody named (no historical figure, not the fort's own), vermin,
    rotten food, and rags: cloth, thread and clothing of plant cloth, silk,
    leather or yarn, worn to tatters, under masterwork and undecorated.
    Lost goods of any other kind (stone, bars, weapons, furniture...) stay.
    A call that finds nothing to remove makes that kind wait a season.
  - *full*: and lost items of any kind, and hostile or wild creatures no
    citizen can reach for a season (never citizens, pets, tame animals,
    visitors, merchants, prisoners or historical figures).
  - At every level, never: artifacts (or what may hold one), named or
    written items, owned or stored items, items in a building, bin, cage,
    minecart or stockpile, containers with anything in them, your forbidden
    things, the fort's dead, anything a mood or a job needs, anything on a
    tile no dwarf has seen yet, and anything (item or creature) in a cavern
    the AI's own seal has shut off (that cavern layer and every one below
    it): it is cut off by the seal, not lost. At *off* the game refuses
    every cleanup call, and creatures only at *full*.

### Supplies, care and the fort's works

- **Order barrels, pots, bags, hospital supplies** (on). Off, the shortages
  are still reported.
- **Build the workshop a strange mood needs** (on). Off, the AI says which
  workshop to build instead. Either way, it frees, makes or asks for the
  mood's materials (0.105.24).
- **Memorial slabs for ghosts (autoslab)** (on): DFHack's autoslab, and blank
  slabs for it.
- **Smelt ore when metal runs low** (on): the AI's own smelting orders.
- **Set up an "AI shelter" for the alarm** (on): the burrow the civilian
  alert sends dwarves to. It is remade over the whole fort before each alarm,
  and since 0.105.23 it keeps away from entrances that aren't shut.
- **Put grazing animals in a pasture** (on).
- **Give trinkets to dwarves who want to own** (on): a free trinket for a
  dwarf who badly wants something of their own.
- **Build water works (a cistern, ...)** (on), with its own switches beside
  it (all on, 0.105.0):
  - **A moat from the river at the gate**, only where a river is found;
  - **Magma workshops** (forge, smelter, glass);
  - **Muddy a stone farm level with water**.
- **Cavern well into an unfound cavern** (AI decides, 0.105.4; 0.105.35;
  three-state since v35). A cavern well may break into a cavern layer the
  dwarves haven't found yet, and the first breach can bring forgotten beasts.
  "AI decides" (the default): the AI opens one only when the fort is short of
  water (the injured, the parched, or drink running low) and has armed
  soldiers for what comes out (3 in squads that can fight, +2 at Caution 50+,
  -1 at Militarism 50+); otherwise a cavern well goes only to a cavern
  already found. "Always": always allowed. "Never": never (a cavern well goes
  only to a cavern already found). An old save's on reads as Always, its off
  as AI decides.
- **Send away vampires found among the dwarves** (on): at most one dwarf a
  game week. One who has not left within about three days (or holds an office,
  or is only a resident, or comes back) is walled in for good: a cell of one
  tile in the rock, its doorway closed by a built wall. No job, office or squad;
  a vampire neither eats nor drinks. The cell is dug from the day the vampire
  is known; until it is ready, a room with a locked door. Let out only if they
  hunger or the curse is gone. **Off:** nobody is sent away; the vampire is
  kept, walled in at once. (0.115; `lurkers_wall_on` in config.json
  `switches_off`: a cell with a door, as before, a wall only where one is to spare.)
- **Let useful visitors stay (and become citizens)** (on): residency
  petitions are answered by the Outsiders slider. Citizenship petitions are
  shown as a Needs you line with counts; DFHack 53.16-r3 can't answer them.
- **Clear the alert icons:** *old ones; dangers kept a week* (the default),
  *all once a day old*, or *none (yours)*. These are the icons down the left
  of the screen.
- **Build the temples and guildhalls asked for** (on): petitions agreed by
  the fort's leanings, then built and dedicated.
- **Camera (when the keeper runs unattended):** *follows what happens*
  (the default; it tours between), *tours the fort only*, or *off (the view is
  yours)*. It runs only while the keeper runs unattended, and never moves
  while you are using the game.
  - **Camera pace:** *normal (20-40 s a place)*, *slow* or *fast*.

### Military

On its own tab, **Army**, next to Rules (0.105.33: on the Rules page these
rows fell past the window's bottom and could not be seen or clicked). The
forbidden items and junk and the caged invaders' switches below are there
too. The AI makes and sends squads itself (see [military.md](military.md)).

- **Send squads against:** *ordinary enemies, not great beasts* (the
  default), *everything that can reach us*, or *never (alert and gate only)*.
- **Raise and fill squads** (on): filling squads and making new ones.
- **Put idle squads on training** (on).
- **Close gates and link levers** (on): only closing and opening the
  entrances in danger, and linking the AI's gate levers.
- **Put doors on entrances that have none** (on).
- **Wall entrances, trap behind** (on): walling wide entrances down to a
  gate, and the traps behind each gate.
- **Make weapons, armour and helms** (on).
- **Appoint the six officials** (on): manager, bookkeeper, broker, chief
  medical dwarf, sheriff, captain of the guard.
- **When hiding, squads wait in the shelter** (on, 0.105.0): while the AI
  hides from a great danger, the squads wait with the civilians.
- **Weapon to make:** *battle axes* (the default), *spears* or *maces*.
- **Invaders caught in cages:** *keep them caged* (the default) or *put to
  death in the AI pit*. They can't be set free safely through DFHack, so
  that choice left the window in 0.112 (an old `release` keeps them caged).
- **Lock werebeasts in at the full moon** (on): a werebeast citizen is locked
  in a cell round the full moon.
- **Seal a cavern a beast is in** (on): the way down is locked while a beast
  the squads can't take is in a cavern.
- **Missions to send out** (`missions`, 0.105.39): which missions the AI
  may send squads on (see [military.md](military.md#missions-13b)). Each
  choice takes in the ones before it.
  - *none* (`off`): no missions (the messenger has its own switches).
  - *rescue and recover* (`rescue`): rescue a kidnapped citizen, recover a
    stolen artifact.
  - *rescue, recover, explore* (`explore`): those, and exploring ruins.
  - *all, raids too (war)* (`all`, the default from r10): those, and raids,
    pillage, demanding tribute and conquest, as the Raids choice allows.
    These can start a war.
  A reserve of soldiers always stays home (more with lower Militarism), one
  mission at a time, never with a threat near or during a siege.
- **Peace offered** (`peace`, Army tab, 0.105.41): what the AI answers when a
  civilisation's diplomat proposes peace (DF gives the fort no way to offer
  it; only their diplomat can). *AI decides* (`ai`, the default): yes from a
  civilisation that has besieged the fort twice or more and that the fort
  hasn't attacked (its own raids, pillage, tribute demands or conquest);
  Militarism asks one more siege per 50, Caution one fewer, and a civilisation
  the fort attacked gets peace only when Caution beats Militarism by 100.
  *always accept* (`accept`), *always refuse* (`refuse`). Until a diplomat
  comes the AI's notes say what it would answer; the defences stay as they are.
- **Send missions by the World screen** (`send_missions`, on from r10,
  0.105.39): the AI drives DF's World screen to send the mission itself, as
  with the messenger, for each goal whose button you have shown it once. It
  stops at the first step nobody has recorded yet, logs what it saw and shuts
  the screen. Off, the AI names the target and the squads and Needs you says
  what to send.
- **Raids** (`raid_policy`, Army tab, 0.105.47): whom a raid may go for,
  inside "Missions to send out: all". *AI decides* (`ai`, the default): by
  the sliders: Militarism 100 or more is aggressive, Militarism -50 or less
  strikes back only with a sure win, everyone else reacts. *aggressive*: any
  civilisation's reachable site but the fort's friends (its own civ, an
  ally, a peace pending, tribute agreed, a caravan here or one that traded,
  and at least two civs at peace kept); the weakest site the squads clearly
  beat first. *strike back only* (`reactive`): a civ that attacked the fort
  in the last 3 years (a siege, thieves, an ambush), at its nearest site,
  and a hostile camp or fort (or bandits) within 8 world tiles, or a new
  one within 16. *never* (`off`): no raid, pillage, tribute or conquest.
  One attack a season at most, a reserve always home. Every preset sends
  missions with raids at `all` and leaves this on *AI decides* (the default
  again from r10). An aggressive fort waits for its initial contact before
  raiding a civ that never attacked it.

### Forbidden items and junk (beside Military, 0.105.27)

The game forbids items itself (the lock symbol): used ammo, the dead's
belongings, and everything it dumps. These say what the AI does with them.
Nothing near danger, during a siege, in a sealed cavern, on the cistern's
tiles, an artifact or a living citizen's own is ever touched.

- **Dispose** (`disposal`): each choice does everything the ones
  above it do.
  - *store what is useful* (`store`): unforbids useful items (the dead's
    after burial, used ammo, enemy metal gear, cloth, leather, gems, coins)
    so the haulers store them.
  - *store, melt surplus metal* (`melt`): also marks metal clutter for
    melting at a smelter: forbidden worn or enemy weapons and armour lying
    about, and badly worn or foreign-made ones lying outside any stockpile
    (never stock in a pile or a bin, picks, axes or masterworks).
  - *store, melt, dump the junk* (`dump`): also marks junk (worn clothes,
    rags, rotten and non-metal enemy items) for a garbage dump, and makes a
    dump zone when there is none: outside, or in a small room dug near the
    entrance for a closed fort (Hermit hold, or Outsiders or Surface at -50
    or lower).
  - *all, and empty a full dump* (`destroy`, the default): also has DFHack
    remove what dumping left in the dump (the forbidden items there) past a
    limit; never a citizen's body or remains, nor anything owned.
- **Yours too** (`disposal_player_items`, off): an item
  forbidden for no reason the game gives is taken to be yours and left
  alone; on, the AI treats it like the rest.
- **Keep enemy gear** (`keep_enemy_gear`, off): enemy
  weapons and armour are stored, never melted. The War-hold preset turns it
  on.

## Token use

With `--ai`, the panel's AI & tokens tab shows tokens saved, used today and
used in total, and the on-screen panel shows the bank's balance.

## The AI's memory lives in the save

Everything the overseer remembers about a fort (cooldowns, culture history,
eras, the token bank, your No answers, its daily numbers, its map of what it
built and where things happened, the fort's story) is stored inside the game's
save, one key per kind of memory, with a copy in `logs\forts\<fort>\`. Load an
older save and the AI remembers exactly what it knew then. A dry run never
writes into the save.

## Save before each new level

Also on the AI & tokens tab: **Save the game before each new level**. With it
on, the overseer saves the game (like DFHack's `quicksave`), and starts the new
level once that save is on the disk. If anything goes wrong you can load
the save from just before.

## What the seven graded sliders do (0.96)

Each acts across its whole range (the numbers live in `PLANNER_CONFIG`,
`brain/planner_config.py`, and in helpers such as `stone_tidiness` in
`brain/planner_building.py` and `mining_plan` in `brain/planner_core.py`; the
window's "Now:" line shows them for your fort):

| Slider | Low end | 0 | High end |
| --- | --- | --- | --- |
| Mining | -100: only needed levels (no library, archery, garden, barracks, temple or jail level); -50: no ore veins (metal by trade) | veins while bars < 50, 40 tiles; quarries of 30 | +100: veins while bars < 100, 80 tiles; quarries of 60 |
| Surface | -50: 1 woodcutter, a gatherer fewer | 2 woodcutters, 3 gatherers | +50: one more of each; the keep from +50 |
| Justice | -100: no jail | a jail from 15 dwarves, a cell per 25 | +100: from 8 dwarves, a cell per 12 (up to 8, the bridge's limit) |
| Deference | -100: no rooms, mandates ignored; -50: a bedroom only | all four rooms | +50: suites dug early, even in a young fort |
| Greed | -100: gives 1.35x in trade | 1.2x | +100: 1.05x; from +50 gems and precious metal stay home |
| Engineering | -100: the cistern from 60 dwarves; -150: none | from 30 | +100: from 15; from +50, 2 spare mechanisms per 50 |
| Wonder | -40: straight halls, plain rooms, no landmark of its own | one landmark beside a daily way, once the essentials stand | +40: squares and bays in the streets, bold homes and big halls; past +100 every hall and home a shape of its own. Size, height and finish stay with their own sliders; it never changes which type a fort is |
| Outsiders | -30: guests asked about; -50: no residents, hunters, mercenaries or new citizens; tavern x0.71 at -100 | guests accepted | tavern x1.41 at +100 |

Outsiders also answers residency petitions (0.105.9: declined in batches when
closed, the visitors who left cleared, welcoming forts told to agree on DF's
petitions screen) and, at -50 or lower, shuts the tavern, temples, library and
guildhalls to visitors (0.105.12; the slider is the one thing besides a
visitor's killing that shuts the library, item6). (r10) DF's petition standing orders
themselves are set from it too: the bridge reaches them on Windows by DF's
own symbol names; citizenship petitions the fort won't take are declined. (0.118) A fort open to
visitors, or welcoming, takes performers and scholars in by them; the others ask and weigh each.

## What a mature fort keeps building, and which petitions it agrees (0.104.161)

A fort that already has its first tavern, library, hospital, barracks, temple
and jail keeps adding halls as it grows. A kind its sliders lean toward comes
in settled times (established, fed, watered, safe, not strained), at most one
of a kind a season and 6 in the fort's life; a kind they don't lean toward
waits for good times (which need Grandeur or Craft above 0). The level
switches on the Rules tab still hold.

| Kind | Wanted (capped at 4; jail cells at 24) | Only from |
| --- | --- | --- |
| Tavern, library, hospital, barracks | as before (by citizens, or soldiers for barracks) | |
| Archery range | one per 40 soldiers x 2^(Militarism/100) | Militarism +50, a crossbow squad |
| Temple (to all gods: grand from Piety +100) | one per 100 dwarves x 2^(Piety/100) | Piety +50 |
| Jail cells (a prison) | one per 25 dwarves x 2^(Justice/100) | Justice +50, a sheriff or captain of the guard |

Temple and guildhall petitions are declined when the fort's leaning for them is
-35 or lower: a temple's is Piety + Welfare/4; a guildhall's is Craft +
Industry + Trade/2 + Welfare/4, less half of Militarism above +50. War-hold
declines both, Monastery agrees to both. A declined petition makes no promise
(an agreed hall left unbuilt is what upsets the petitioners), and prayer is
still met by the temple to all gods the fort raises when many pray to gods no
temple serves.

## The Rules tab, untangled (0.97)

Each switch now does what its label says, and only that:

- **Raise and fill squads**: filling squads and making new ones (new squads used to follow "Appoint", which said nothing about them).
- **Close gates and link levers**: only closing and opening the entrances in danger, and linking the AI gate lever. Mapping the entrances, walls, doors and traps go on when it's off (they used to stop too).
- **Wall entrances, trap behind**: walling wide entrances to a gate, and the traps behind each gate.
- **Appoint the six officials**: manager, bookkeeper, broker, chief medical dwarf, sheriff, captain of the guard. Nothing else.
- **DF pop cap from Growth/Maintain**: Growth (or Maintain) is the one population target; this switch only says whether DF's own cap is set to it. Growth's "Now:" line says which.
- **Smelt ore when metal runs low**: the AI's own smelting orders (it used to be DFHack's smelting library, which current bridges no longer use, so it did nothing).
- **The Temple level** and **Maintain** now also cover temples asked for in petitions (left to you); guildhalls go on.
- The strategist's new levels obey the level switches, Maintain and Mining -100, as the planner's do (`planner.level_refused`).

## Presets (0.99)

Six ready-made fort characters, in opposite pairs, each with the Rules choices that go with it (anything a preset doesn't name stays as you had it). Loading one sets every slider; a saved preset now keeps its Rules choices too. How many fight, work and rest in each: `docs/fort-types.md`.

| Preset | Character | Rules it brings |
| --- | --- | --- |
| War-hold | Militarism (124: about 52 soldiers in 100 citizens; 150 before 0.109.1) and Fortification at Extreme, Caution, Engineering, Justice harsh, closed to outsiders, plain and cramped | squads attack all, raise, fill and train; close gates, wall entrances; no garden; invaders' gear kept |
| Monastery | Piety at Extreme, Welfare, Grandeur, open to guests; few soldiers, lenient, generous | squads never attack (but after a week shut in by the same enemy, or soon at a great beast or door-breaker, at 1.25x or better; set by hand on the Rules tab, never); no barracks, archery or jail |
| Merchant city | Trade at Extreme, Greed, Outsiders (welcoming), Craft, Growth, Surface; a paid guard (Militarism 25, 0.114) | visitors in; petition halls built |
| Hermit hold | Outsiders at Extreme closed, no trade, small, careful, underground, nobles ignored | no visitors; petition halls left to you; entrances walled |
| Deep mine | Mining and Depth at Extreme, all underground, Engineering, Industry, bold; armed for the caverns (Militarism 45, 0.114) | water works; no garden |
| Garden fort | Farming and Animals at Extreme, Surface, Welfare, Grandeur; shallow mining | pastures; no archery |

The exit test (`tests/test_strategist.py`, "opposite forts"): on the same fort, each pair differs in at least 3 style choices and 6 sliders' "Now:" lines, and in what it builds first or its Rules. The in-game version (two copies of one save, a game year each, `brain/scenario.py`) is for the next chat.
