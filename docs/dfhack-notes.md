# DFHack reference notes

What we learned from DFHack's own docs and source, limited to what this project uses.
Checked against the DFHack `develop` branch on 2026-10-19; installed version is 53.16-r3.
Anything marked **(verify in-game)** may differ slightly in the released version.

## 1. Talking to the game from outside

There are two ways for the Python brain to reach the game. Both use DFHack's
remote server: protobuf messages over TCP on `127.0.0.1:5000`.

| Route | How | Good for |
| --- | --- | --- |
| `dfhack-run` | Run `dfhack-run.exe <command> <args>` as a subprocess; it prints the command's output | Prototyping. Any DFHack command or script works, including ours |
| Remote RPC client | Connect to port 5000 directly (Python lib: dfhack-client-python) | Later, when we need speed: no process start-up per call |

**Where dfhack-run lives (Steam build):** `steamapps\common\DFHack\hack\dfhack-run.exe`.
It connects over the network, so it works from any folder.

**Server settings:** `dfhack-config/remote-server.json`
- `port` (default 5000). The `DFHACK_PORT` environment variable overrides it.
- `allow_remote` (default false). Keep it false: only programs on your own PC can connect.

**Built-in RPC methods** (from `library/RemoteTools.cpp`): `RunCommand` (what dfhack-run uses),
`RunLua`, `GetVersion`, `GetDFVersion`, `GetWorldInfo`, `ListUnits`, `ListSquads`,
`SetUnitLabors`, `ListMaterials`, `ListEnums`, `ListJobSkills`.

**RunLua catch:** it only calls functions in Lua *modules* named `rpc.*` (or `*-rpc`), and
modules are looked up in `hack/lua/` inside the DFHack install. That folder belongs to Steam
and may be overwritten by updates. **Decision for now:** call our own *scripts* through
`RunCommand` / `dfhack-run` and have them print one line of JSON. Revisit RunLua later.

**No push notifications.** The remote API can't notify us of changes; the brain must poll.
In-game events (deaths, new units, job completion) can be caught by our Lua side with
`eventful` and queued until the brain asks.

## 2. Where our scripts live

DFHack searches these folders for scripts, in order:

1. `dfhack-config/scripts`
2. `save/<world>/scripts` (only when that save is loaded)
3. `hack/scripts`
4. scripts folders inside installed mods

**Custom paths:** `dfhack-config/script-paths.txt`. A line starting with `+` adds a folder that
is searched *before* the defaults. DFHack's docs recommend this for development: point it at
the project's `lua` folder and edits take effect immediately, with no copying.
The file is read only at startup, so restart DF after changing it.

```
+C:\Users\<you>\Documents\DF-AI\lua
```

**For release (Phase 7):** package as a mod with a `scripts_modactive/` folder. DFHack adds it
to the search path automatically when the mod is active in the loaded world.

**Script header:** DFHack scripts start with `--@ module = true` when other scripts may
`reqscript()` them. Scripts are run by name: `ai-ping.lua` runs as `ai-ping`.

## 3. Lua API we will use

| Need | API |
| --- | --- |
| Versions | `dfhack.getDFHackVersion()`, `dfhack.getDFVersion()` |
| Is a game loaded? | `dfhack.isWorldLoaded()`, `dfhack.isMapLoaded()` |
| Citizens | `dfhack.units.getCitizens([exclude_residents[, include_insane]])` |
| Date | `df.global.cur_year`, `df.global.cur_year_tick` |
| JSON | `local json = require('json')`; `json.encode(data, {pretty=false})`, `json.decode(text)`, `json.encode_file` / `json.decode_file` |
| Save AI state in the fort's save | `dfhack.persistent.saveSiteData(key, table)` / `getSiteData(key, default)` (written when the game saves; survives retire/unretire) |
| World-wide state | `dfhack.persistent.saveWorldData` / `getWorldData` |
| Global config (not per-save) | a JSON file under `dfhack-config/` |
| Run other DFHack commands | `dfhack.run_command(...)` |
| Repeat every N ticks | `repeat-util` module |
| Game events | `eventful` plugin (unit death, new unit, job completed, invasion, ...) |

## 4. In-game UI (for the trait panel, Phase 4b)

From `gui.widgets` in the Lua API docs:

- **`Slider`**: mouse-draggable; `num_stops` sets how many notch positions it has,
  `get_idx_fn` reads the current notch, `on_change` fires when the handle moves.
  The parent owns the value.
- **`RangeSlider`**: two handles (min and max). Not needed for our traits.
- **`ToggleHotkeyLabel`**: On/Off toggle, On shown in green. Use for the Extreme checkbox.
- **`EditField`**: text entry with an `on_char` validator, so we can accept only digits and `-`.
- **`ZScreen`**: the window class DFHack tools use; it lets the game keep running behind it.

Plan: `Slider` with 21 stops (-100 to +100 in steps of 10), plus an `EditField` for exact values.
DFHack maintainers note sliders feel best with few stops, so 201 stops is a bad idea.

## 5. DFHack tools the AI can drive

All of these exist in current DFHack and carry the `fort` tag. **(verify in-game with `help <name>`)**

| Area | Tools |
| --- | --- |
| Layout and building | `quickfort` (dig/build/place/zone blueprints, ships with the Dreamfort set), `buildingplan`, `stockpiles` |
| Production | `workorder`, `orders` (import/export manager orders as JSON) |
| Labor | `autolabor`: three modes. `legacy` writes labors directly; `modern` (the `labormanager` command) works through DF's work details; `monitor` only warns about starved tasks. Switch with `autolabor mode [legacy\|modern\|monitor]` |
| Food and animals | `autofarm`, `seedwatch`, `autobutcher`, `nestboxes` |
| Wood and clothing | `autochop`, `tailor`, `autoclothing` |
| Jobs | `suspendmanager` (unsuspends jobs that can actually be done) |

Tools marked unavailable in this version include `workflow`, `zone`, `stocks`, `dwarfmonitor`,
`manipulator` and `siege-engine`, so we don't plan on them.

## 6. Open items to check in-game

- [ ] `dfhack-config/script-paths.txt` exists in the DF folder (or create it) and the `+` path loads our scripts
- [ ] `help autolabor` shows the three modes in 53.16-r3
- [ ] Speed of `dfhack-run` round trips (target: under 200 ms for a state snapshot)
- [ ] Where saves live on this PC (see setup guide)

## The messenger (r10)

Round 10 p2 (Phase 13b). No fort had a messenger, so the sender always stopped at "the fort has no
messenger's post" (`lua/ai-mission-send-run.lua` `messenger_home`) and Mission details said "No
messengers available". These notes cover what the DFHack repos show (cloned 22 Nov: df-structures,
dfhack, scripts) and what they don't. DF's own raws are not in those repos and could not be found
online, so the `[POSITION:MESSENGER]` tokens themselves are **not confirmed**. The probe below reads
them in game.

**What the structures show (df-structures):**

- The duty: `entity_position_responsibility` has `DELIVER_MESSAGES` (`df.d_basics.xml`, the last
  item of the enum, after `MAINTAIN_TUNNELS`). A messenger's post is found by that duty, or by the
  code `MESSENGER`.
- Where posts live (`df.entity.xml`, `historical_entity.positions`): `own` (`position`, the
  entity's posts), `site` (`site_position_template`), `conquered_site`, `assignments`
  (`position_profile`, the slots), `next_assignment_id`, plus the `possible_appointable` /
  `possible_elected` / ... evaluation lists. A civilisation therefore keeps **templates** for its
  sites' posts, and a site government (the fort, `plotinfo.group_id`) has its own posts in `own`.
- A post (`entity_position`): `requires_population` (`population_requirement`), `number`
  (`init-value 1`), `appointed_by` / `appointed_by_civ`, `responsibilities`, and flags
  (`entity_position_flags`) including **`HAS_MET_POP_REQ`**, `HAS_BEEN_REPLACED`,
  `HAS_RECEIVED_POSITIONS`, `ACTIVE`.
- The raws (`entity_position_raw`, `historical_entity.entity_raw.positions`): `code`, flags
  (`entity_position_raw_flags`: `SITE`, `ELECTED`, `DUTY_BOUND`, ...), `number`,
  `requires_population`, `appointed_by_str`, `responsibilities`. The entity raw also has
  `variable_positions` and `site_variable_positions` (indexed by responsibility). This is where
  `[POSITION:MESSENGER]` with `[SITE]`, `[REQUIRES_POPULATION]` and `[APPOINTED_BY]` can be read in
  game: the probe does that.
- A slot (`entity_position_assignment`, bay12 `entity_position_profilest`): `id`, `histfig`
  (holder), `histfig2` (last holder), `position_id`, `position_vector_idx`, `flags`, `squad_id`,
  `assigned_army_controller_id`. The holder's side is `histfig_entity_link_positionst`
  (`df.history_figure.xml`: `entity_id`, `assignment_id`, `assignment_vector_idx`, `start_year`).
- The Nobles screen (`df.d_interface.xml` `administrators_interfacest`): rows are `noblelistst`
  (`un`, `nem`, `ep`, `epp`, `enid`), so it lists posts of more than one entity. The candidate
  list is `candidate` (`appointment_candidatest`: `un`, `value`), with `choosing_candidate` and
  `candidate_noblelist_ind`. Nothing shows what DF writes on a click beyond those two records.
- The World screen (`viewscreen_worldst`): `messenger_epp` (slots), `messenger_ent` (their
  entities), `messenger_flag` (`civlist_messenger_flag.LOCKED_IN`),
  `focus_site_messenger_candidate`. The messengers on offer are slots, possibly of more than one
  entity.

**What DFHack does:**

- `Units::getNoblePositions` (`library/modules/Units.cpp`) walks the figure's
  `histfig_entity_link_positionst` links to the entity's assignment and position. That is the
  read-back `ai-nobles.write_appointment` checks.
- `getUnitsByNobleRole(code)` looks at **both** `plotinfo.civ_id` and `plotinfo.group_id`.
  `scripts/fix/stuck-squad.lua` calls it with `'Messenger'`, so DFHack expects a messenger as a
  post of one of those two entities.
- `scripts/make-monarch.lua` is the only DFHack script that writes an appointment: the same two
  records (`assignment.histfig` and a position link). `scripts/internal/emigration/unit-link-utils.lua`
  does the reverse for an emigrating mayor: `histfig`/`histfig2` set to -1, the position link
  erased and replaced by a `histfig_entity_link_former_positionst`. No DFHack code creates a post (an
  `entity_position` in `own`) or copies a civilisation's site template into a site government.
  `Military::makeSquad` creates squads only for an assignment that already exists.

**What the wiki says** (dwarffortresswiki.org, *Advanced entity position mechanics*; not code):
posts with `[REQUIRES_POPULATION]` of 7 or less are open at embark. Above that, DF "does not
continuously check whether positions should become available" and only evaluates them at certain
events (deaths, Election Day, manual (re)assignment, ...). `AS_NEEDED` posts can be made by the
player at will, and the only AS_NEEDED post made in worldgen is the site-level DELIVER_MESSAGES
one. The *Messenger* page says messengers are appointed on the Nobles screen and sent from the
World screen. It gives no population.

**The rule the AI follows** (`lua/ai-nobles.lua` `messenger_status`, `pop_gate`):

- **The post is in the fort's `own`** (by code or duty), open (no `requires_population`, or
  `HAS_MET_POP_REQ` set, or that flag unreadable and the citizens counted at least that many):
  appointed by the existing mechanism (r2 h9: `add_slot` adds the AS_NEEDED slot as the screen
  does, then `write_appointment` writes the slot's holder and the figure's position link, reads it
  back through `getNoblePositions`, and undoes both if DFHack doesn't see it). This is the same
  path as the manager, bookkeeper, broker and chief medical dwarf. It works for any post once its
  slot exists and its appointer (`appointed_by`, an office of the fort's own government) is held.
  The holder is the best talker who is not a soldier, holds no other office, is not hospital or
  location staff, a patient, wounded, a mother of a baby, a child or in a mood.
- **The post is in `own` but not open** (needs N, `HAS_MET_POP_REQ` false): never filled. The why
  is "no post until population N (now M)" or "post listed but not open yet".
- **Not in `own`, only a civilisation template** (`positions.site`) **or only in the raws**: the AI
  **does not write a post**. No code or evidence shows how DF copies a template, which ids and
  indices it gives the post (`next_position_id`, `position_vector_idx`, the possible_* lists) or
  what else it sets. The why: "no post until population N (now M)", or "no post yet: ... DF has
  not given it to this fort".
- **Only a post of the civilisation itself**: "not this fort's to fill".
- **Nowhere**: "no post: this civilisation has no messenger position".

The why is in `offices.messenger.why` and `missions.messenger.why`, and the planner turns it into
a note (`brain/planner_world.py` `_messenger_rule`). It is also part of the sender's stop reason.
Sending stays behind `send_messenger` (off by default).

**Open, for the probe** (`lua/probes/probe-messenger.lua`, read only, one JSON object): which of
the cases above a real fort is in. It prints the fort's posts (flags, duties, requires_population,
number, appointers), slots and holders; the civilisation's site templates, its own messenger post
and its raw positions (`SITE`, `REQUIRES_POPULATION`, `APPOINTED_BY`, `NUMBER`); the citizens
counted; and `ai.why`. If a fort with enough dwarves still has only a template, the next step is
the Nobles screen (word-found buttons, as trade does), not a data write.

## Petitions (r10)

(r10 p1, Phase 12b, 22 Nov.) Evidence from `git clone --depth 1` of DFHack/df-structures
(611369f), DFHack/dfhack (master; tag `53.17-r1` fetched: its `library/xml` submodule is the
same df-structures commit 611369f) and DFHack/scripts. File references are to those repos.

**Where pending petitions live.** `df.global.plotinfo.petitions`: a vector of agreement ids,
DF's `unapproved_agreement_id` (df.plotinfo.xml:1027, "unapproved agreements"). Each is a
`df.agreement` (df.agreement.xml:225, instance vector `world.agreements.all`): `parties`
(`agreement_party`: `id`, `histfig_ids`, `entity_ids`), `details[0]` with `type`
(`agreement_details_type`: `Residency` = BECOME_RESIDENT, `Citizenship` = BECOME_CITIZEN,
`Location` = BUILD_LOCATION) and `data.Residency` {`reason`, `applicant`, `government`, `site`,
`end_year`, `end_season_tick`} or `data.Citizenship` {the same without `reason`}
(df.agreement.xml:46-62); `applicant` and `government` are party ids. `flags`: only
`petition_not_accepted` (NOT_APPROVED, "this gets unset by accepting a petition") and
`convicted_accepted` (CONCLUDED) (df.agreement.xml:220-223).

**What approval and denial change.** Not in the repos beyond that flag. scripts/list-agreements.lua
`is_resolved` (temple/guildhall agreements only) reads an agreement off the list with
`petition_not_accepted` still set as "denied", which fits the AI's decline (take it off the
list, the flag left). DF gives the applicant a thought either way (df.personality.xml:984-998:
`BecomeResident`/`BecomeCitizen` = RESIDENCY/CITIZENSHIP_PETITION_ACCEPTED, `DenyResident`/`DenyCitizen`),
so DF's own approval does more than clear the flag; what (unit flags2.resident CURRENT_RESIDENT
df.unit.xml:1390, histfig entity links, the thought) is not documented anywhere in the three repos.
0.105.11 saw it live: clearing the flag left B's visitor a guest. So route (a), setting the data
DF sets on approval, has no evidence and is not taken.

**makeown.** `dfhack.units.makeown` calls DF's own `unitst::make_own` (dfhack
library/modules/Units.cpp:1126, global `unitst_make_own` in every 53.17 symbol table); the
`makeown` script (scripts/makeown.lua) adds an armok fix-up: clears merchant/visitor/resident/guest
flags, sets the unit's and histfig's civ, makes them former members of other civs and members of
the fort's civ and site government, history events, clothing ownership. That is citizenship by
force, not DF's answer to a petition (no agreement touched, no thought, no event of the
petition), and nothing makes a *resident*. Route (c) is not taken.

**The Petitions screen.** `game.main_interface.petitions` is `petitions_interfacest`
(df.d_interface.xml:854): `open`, `have_responsible_person`, `agreement_id` (the list shown),
`selected_agreement_id`, `scroll_position`, `scrolling`. DFHack's focus string is
`dwarfmode/Petitions` (library/modules/Gui.cpp:691). There is no interface key for it or for
approve/deny (df.g_src.keybindings.xml has none), and the buttons' words are not in any repo, so
word-found buttons (lua/ai-screen-buttons.lua) would need the player to show them once. Route (b)
is left for if the route below proves not enough.

**The real cause, and the route taken: DF's own standing orders.** df.game_v.xml:218-223 declares
`standing_orders_petition_resident_{monster_hunter,performer,mercenary,scholar,sanctuary}` and
`standing_orders_petition_citizenship` (uint8, original-name `standingorder_petition_*`). DFHack
binds a global by its `name` only (library/DataStatics.cpp `INIT_GLOBAL_FUNCTION_ITEM`:
`getAddress(#name)`; VersionInfo.h:134 a plain map lookup). symbols.xml's win64 tables (STEAM
:274-279, ITCH :1388-1393, CLASSIC :2502-2507) list the six under DF's names
`standingorder_petition_*` (as some other orders: `standingorder_ignore_damp_stone`,
`standingorder_forbid_*`); the linux64 tables use DFHack's names (:3586-3591, ...). So on Windows
DFHack 53.17-r1 has no address for `df.global.standing_orders_petition_*` ("global address not
known", LuaTypes.cpp:1132): the report's `orders: []` in all six forts. Not a DFHack version
problem (the setup guide's "needs a DFHack newer than 53.16-r3" was wrong).

The bridge now (lua/ai-bridge-report-fort.lua `petition_orders_bind`) asks
`dfhack.internal.getAddress` for DF's names and, when DFHack's name has none, binds it with
`dfhack.internal.setAddress(name, addr)` (LuaApi.cpp:4086: sets the VersionInfo entry and the
global's pointer, so `df.global.<name>` reads and writes the byte, LuaTypes.cpp:1125-1150).
Guards: every address within 128 bytes of `standing_orders_auto_collect_webs` (bound by DFHack's
name on every platform; the petition bytes sit 2-7 bytes from it on win64, 16-21 on linux64),
six different addresses, every byte 0 or 1 once bound (else all six unbound again: address 0),
tried once a session; the report says `orders_via` (`names`, `symbols`) or `orders_why`. Then the
existing `petition_orders` action (0.87) and `_petition_rules` set DF's orders from the weighing
(performers, scholars, sanctuary by Outsiders; hunters and mercenaries by Militarism; citizenship
under the population target) and DF itself answers the petitions.

Not known from the repos (the probe and the planner's memory will show): whether DF applies an
order to petitions already waiting when it is switched on, or only to new ones. The planner
records it (`memory.petition_orders.swept[kind]`, r10p1_orders_sweep_days after the order was
set) and keeps the Needs you for the old ones when DF leaves them.

**(0.118) 1 is "ask", not "accept".** DF 53.12's own words: standing orders "to automatically accept or reject" petitions,
so three answers. Every new fort reads 1 for all six before the AI writes (11 of 11 first reports), and in game 7's Monastery
performer stood at 1 for a year while seven petitions waited 28 days each and nobody became a resident. Which of 0 and 2
accepts is in no source: `brain/planner_petition_code.py` tries 2, then 0, and reads the outcome from DF's agreements
(`petitions.answered`, lua/ai-guests.lua: `petition_not_accepted` gone or still on) and the residents.

**Safety.** Nothing about petitions changes while DF's petitions screen or the standing orders'
Petitions tab (`.../STANDING_ORDERS/PETITIONS`, Gui.cpp:403) is open (`waiting`, no back-off) or
while threats can reach the dwarves; a refusal goes through the general back-off; an order you
change after the AI set it is left alone a year; the Rules switch "accept visitors" off puts only
the AI's accepts back to ask. Citizenship is declined (off the list, as residency since 0.105.9)
for a visitor who left or died, a vampire, a closed fort, or after 28 days when not wanted; it is
agreed only by DF's order or by you. Risk: a standing order set to accept lets DF take a vampire
the AI would have declined (the orders are by kind, not by person).

**The probe.** `lua/probes/probe-petitions.lua` (read only, one line of JSON): both names'
addresses and values of the six orders, the waiting petitions with their agreement and applicant
(histfig entity links, whereabouts, unit flags, DFHack's citizen/resident tests), the newest 40
residency/citizenship agreements of the site no longer waiting (an approved one against a denied
one shows what DF changes), and the petitions screen. Run it on a fort or two (runner `probe`,
`probe-petitions`) before trusting the fix: `orders.*.df_name` set and `dfhack_name` nil on a
fort the bridge hasn't reported from yet; after a report, `dfhack_name` = `df_name` and a value.

**(r10 p3) Sending by default.** From r10 the switches are on by default (`send_messenger`,
`send_missions`, `missions` `all`, `raid_policy` `ai`): every fort makes initial contact once a messenger
holds the post, then the planner decides (`brain/planner_contact.py`). The sender's guards are
unchanged. Saved settings hold the full sanitized table, so a stored `false` can't be told from the old
default: a save without `contact_rev` reads those old defaults as the new ones once.

## Taking a dwarf off an office (r11 n1)

No DFHack call removes a noble; `lua/ai-nobles-swap.lua` does what DFHack's own code does when it
takes an officer or a mayor off (cloned 22 Nov: `dfhack/library/modules/Military.cpp`
`remove_officer_entity_link`, `scripts/internal/emigration/unit-link-utils.lua` `unassignMayor`):
the slot's `histfig` set to -1, the figure's `histfig_entity_link_positionst` for that assignment
erased, then a `histfig_entity_link_former_positionst` (assignment, entity, start and end year) and a
`history_event_remove_hf_entity_linkst` (civ, histfig, POSITION, position id). The AI adds the last two
only after the new holder's appointment reads back through `getNoblePositions`; if it doesn't, the old
holder's link is put back as it was (start year kept) and nothing else is left behind.

**DF's reaction.** df-structures' `unit_thought_type` has `Elected`, `Reelected`, `NoblePromotion`,
`BecomeNoble` and `MilitaryRemoved` ("after being removed from a military group", squads only), but
nothing for losing an office: no evidence of an unhappy thought. Not confirmed in game; the margin is
kept high (twice the skill score and 10 more) and one swap a season per office, because the post's
rooms, demands and work in hand go with it. A tiny fort's interim messenger is simply a second
position link on an office holder (DF lets one figure hold several posts, as the expedition leader
and a broker often are at embark).

**(r11 n1 fixes).** The position link is matched by entity too (`l.entity_id == ent.id`, as
unit-link-utils does): assignment ids are per entity, so a civilisation's or religion's post with the
same id is left alone (`undo_appointment` too). DFHack's `getNoblePositions` (Units.cpp) does not
check the slot's holder, only the link, the entity, the assignment by id and the post. A failed or
raising write re-inserts the very link objects at their old indexes. The captain of the guard's
post leads the fortress guard squad (`assignment.squad_id`), so it and the sheriff are not swapped.

## A holder who left the fort (r14 m1)

Live (22 Nov 20:58, `lua/probes/probe-messenger-where.lua`, `probe-citizen-armies.lua`): in A, C and F the
messenger's one slot named a figure with no unit in `world.units.all` (neither `df.unit.find(hf.unit_id)` nor
any unit with that `hist_figure_id`), `hf.info.whereabouts` `{state = army_died (DFHack's name), army_id = N}`,
and that army's controller goal `CAMP`, `entity_id` 3160 ("The Torments of Tattooing", a NomadicGroup of the
fort's civ 300; the fort's government 3169), controller year 250. No mission of the fort's was out and no citizen
was tied to an army. How the figure got there is not known (DF's nomad camps take figures of the civ; the AI's
earlier repeated appointments on 0.105.66-67 may have picked one): each messenger appointment now logs the
figure and its whereabouts.

**The rule** (`lua/ai-nobles-swap.lua` `stale_holder`): a holder is stale when the figure has no living unit
(none in `world.units.all`, `flags2.killed`, `isDead`, or `hf.died_year` >= 0) and is not on an army whose
controller's `entity_id` is the fort's government or civilisation with a mission goal (`DIPLOMACY`,
`SITE_INVASION`, `RECOVER_ARTIFACT`, `RESCUE_HF`, `MAKE_REQUEST`). Another entity's army, a `CAMP`, a missing
army or controller, or no army at all: stale. Not judged while a Make contact run is under way (except by the
sender's own check). **Freeing** (`free_stale`, `appoint` with `replace_stale`) is the r11 n1 removal (the slot's
holder cleared, this entity's position link erased; then the former-position link and
`history_event_remove_hf_entity_linkst`) and `write_appointment` for the new holder, all-or-nothing. Never the
expedition leader, the mayor, the militia, an elected/inherited/replaced post, or a slot leading a squad.
**(0.116) DF does clear the slot.** Game 7, Monastery: the messenger, off the map since 27 Obsidian, was named diplomat, general and baron
of the civilisation by 1 Granite 251, tick 1034; in the same report the post's slot had `histfig` -1 and nobody of ours had freed it.
The 19 others so named in six springs were off the map too (12 merchants, 6 liaisons, one expelled).
**Open:** whether a fort's own Diplomacy messenger's
whereabouts is always its army (assumed: the controller the fort made is of `plotinfo.group_id`).

**(r14 m1 fixes, the verifier).** `army_died` is DF's IN_ARMY (df-structures 53.17-r1): a messenger truly on the
fort's own mission reads the same, so only the controller decides. Stale now needs positive evidence: dead, or no
living unit and the army's controller is another entity's (not the fort's government or civilisation) or a CAMP.
An army or controller not found, the fort's own controller with another goal, or no army at all (a visitor at a
site, `army_id` -1) is `unknown` (`offices.messenger.unknown`, with `reason`): kept, never freed. `free_stale`
also refuses the messenger while any DIPLOMACY controller of the fort or its civilisation is in
`world.army_controllers.all`, and the planner frees only once the same reading has held `m1_stale_confirm_days`
(3; `memory.world_seen.stale_seen`, kept by `note_world`).

## "Do now" (job.flags.do_now, DO_ME_NOW)

One bit on a job, no rank (df.job.xml). DFHack's `prioritize` only sets it, and its docs warn that too many such jobs leave the
others lying; it never watches dig and smooth jobs, as that "will overwhelm the DF job scheduler". How DF weighs it is
in no source we have, nor proven in a run of ours. What orders work (after 0.109.1; read 24 Dec):
- the board (seen in the refs): `world.jobs.postings`, a heap of applications {applicant, posting, value}; the auction runs
  at tick 35 of every 100, building updates at 20, new jobs at 99 (timestream.cpp). labormanager.rst: it prefers skilled dwarves.
- shop jobs (seen on the bench, two runs, 16 takers): only the FIRST job of a shop's `building.jobs` was ever taken, and the
  nearer shop in 14 of 16. Those runs flagged the third job, so they say nothing of the flag on a first job. Inferred: a shop
  puts only its first job that is not suspended on the board. `shop_front` on the bench tells both, and what was posted.
- also bound: the shop's `profile` (permitted_workers, min_level, max_level) and the labour details. No source says that a
  manager order's place in the list weighs once its jobs stand in a shop (untested).
- hauling, construction, dig, levers: a job each, with no list before it, so the flag may work there; DFHack's `prioritize`,
  quickfort and buildingplan rest on it ("playtested by the community"). Never measured by us.
- goods for a location (0.109.2; night of 24 Dec, four forts). `count_*` of abstract_building_contents rises when DF MAKES the
  carrying job (StoreItemInLocation), not when the thing arrives: A read 750 of 750 plaster from 255 to 257 with 0 of 5 bags in
  the hospital, and each new tavern's 15 goods were counted the season its 15 jobs began to wait. Those jobs carry no hauling
  labour (autolabor: jlf_no_labor). They were done only while almost nothing else waited to be hauled (B, winter 250: 2 jobs in
  all) and seldom beside 50-180 others; B's plaster came in after two years, so the jobs are sound. Inferred: DF gives them out
  last. `supplies.hospital` counts what really lies in the hospital; `carry` (lua/ai-carry.lua) what is still to come.
- PutItemOnDisplay waits the same way (C, 257). `job.expire_timer`: DF deletes an untaken stockpile haul after 20 x 50 ticks
  (df.job.xml); whether a display's job goes that way too isn't known.
So a flagged shop job is also moved to the front of its list (`lua/ai-shop-first.lua`, `orders_first_place_on`).
 Only `lua/ai-feat-donow.lua` may set it (a test checks): ask with `want(class, jobs)`.
(0.109.2) How far a hall is: `tiletype.special == SMOOTH` and `world.event.engravings`, never the marks. DFHack 53.17 has no
call for a room's value (`getRoomValue` stands only in a commented block of Buildings.cpp).
(0.112) `contents.location_value` (and the tier by it) is an old number: in the 30 saved reports of 250 to 254 it stands still for
years while halls are furnished and smoothed, and on 25 Dec B's tavern read 996 with 0 and with 82 smooth tiles, 74 engraved, while
the temple in the same room went 1122 -> 1727. When DF reckons it anew is not known. `show_halls` takes our own count where it is larger.
(0.109.1) DF clears a tile's smooth mark (`designation.smooth`) once it has made the job (dig.cpp reads the jobs for it), so
"no mark" is not "not asked for": look at the job on the tile. suspendmanager suspends a building over a SmoothFloor or
DetailFloor job as over a mark. `flags4.only_do_assigned_jobs` ends only the "everybody does this" details.
A dig priority (d1..d7) is another thing: it orders the designations.

## A squad's kill order and the job in hand (0.109.4; one bench run, 24 Dec 19:52)

MakeWeapon and MakeBarrel were gone from the `men` line 50 ticks after the order; DrinkItem, begun before it, went on for some 700 ticks
more. Whether ending a drink by hand is safe is in no source we have.

## Asleep (0.109.4; read 24 Dec)

A sleeper has job Sleep (`flags.special`, so `removeWorker` refuses it) and `counters.unconscious` above 0 (DF's `ko`), the counter of one
knocked out as well: the job tells them apart (one bench run, 24 Dec 19:51; how high it stands isn't known). `job.flags.noise`
(SLEEP_DISTURBED) only gives thoughts. To wake: DFHack's `siren.lua` sets `completion_timer` 0 and the counter 0, but is tagged
unavailable for DF 50+; `full-heal.lua` ends a Rest job by the timer alone. Six runs of 24 Dec 21:21: the timer woke four of eight within 25 ticks
(three slept again soon, one at once with a new Sleep job); the counter to 0 woke none of three. A sleeper reads timer 1, unconscious 2 at
every look, so neither is a countdown. See `lua/ai-berserk-wake.lua`.

**A squad out of a barracks (0.109.5).** `dfhack.military.updateRoomAssignments(squad, zone, 0)` deletes the room from
`squad.rooms` but leaves the squad's row in `zone.squad_room_info`, its `mode` 0. A row alone doesn't mean the squad
uses the zone: read `info.mode.whole` (0 = not used).

- **A pile or workshop with one take-from link takes everything from its links alone** (players, Dec 2022: steamcommunity.com/app/975370/discussions/0/3716062978734628507): a food pile its empty barrels too, a pile of bins its bins, a still or kitchen each other input; a furniture pile with barrels linked as well mends it. Seen here: two refuge piles, four links each, max_barrels 0, got nothing in 27 days (25 Dec); that full barrels did not come over the links either is not explained by it. Bug 0011862: drink in barrels goes to the OLDEST pile that takes it, so a new pile gets none. The AI links no food pile (0.113) and orders `StoreItemInStockpile` jobs (`pos` the tile, `item_subtype` the labour, the item as `Hauled`). (0.115) In the game of 25 Dec all 24 booked stood 1,000 ticks and nobody took one. Field by field the job is DF's; what it lacks is a posting (`posting_index`, `world.jobs.postings`): `linkIntoWorld` makes none, and only jobs in a building's own list seem to get one afterwards (inferred). No job in DFHack 53.17-r1 is made with neither a building nor a worker; `store-owned.lua`, a haul to a bare tile, calls `addWorker`. So a free hauler is given each (`ai-defence-audit` `hand_out`). And `max_barrels` 0 keeps full food barrels out too (bug 0012750, note 42135; seen by a player, not by us), which may be why the refuge's drink links brought nothing: links are the second way, with barrels let in.
- **"Needs empty food storage item" with barrels standing empty: the piles' claims** (0.117; the bridge's count at each cancel, seventh game). A food pile keeps an empty barrel or pot on its own list, and brewers leave those alone: of some 800 brews that took a vessel 2 took a claimed one. In fort B all of the 24 to 28 empty ones were claimed at the one cancel of each run; after `farms_reserve` 9 (DF's reserved barrels) none came in the next 40. In the new forts (45 cancels in six first years, none in one of them) 31 times only claimed ones were left (1 to 4), 11 times none, 3 times a free one stood there (once under an alarm, else counted 18 and 48 ticks late). The reserve holds piles back, it makes no barrel.
- **People shut in drink and eat once, at once** (0.117; the refuge's books, `ai-store-watch`): the first whole day of an alarm 32, 32 and 32 drinks and 39 to 57 meals went for 44 to 47 people inside, "drunk there", each drinker seen; the next days 8, 2, 0. So the 42 of the fourth game (48 inside) was a drink a head, no loss. A stock is a head's first day and little a day after.
- **A food pile through Quickfort stops the game for 1.4 to 4.9 s** (0.114; read in 53.17-r1, unchanged in 53.18-r1): `plugins/stockpiles/OrganicMatLookup.cpp` copies the whole `raws.mat_table` for every entry of the food lists, and `library/cat_food` switches all of them on (14,800 meats alone in fort B). `ai-builder.fill_food` writes the lists itself. The same cost, smaller, is in `cat_leather`, `cat_cloth`, `cat_sheets`, and in exporting or importing a pile that takes food (a pile moved out of a gate).
- **Quickfort's `it` wants nine tiles** (0.112): its build.lua takes every siege engine without a size for 3x3, so a bolt thrower (1x1) is refused with `build_unsuitable 6`. It is placed with `constructBuilding`.
- **A siege engine is built "not in use"** (0.114, read in df-structures 53.17-r1, not yet seen in a fort): `building_siegeenginest.action` is NotInUse, KeepLoaded, PrepareToFire, FireAtWill or PracticeFire; ours never set it, so our bolt throwers were never loaded. It keeps many ordinary bolts inside (wiki); the report's `siege.engines[]` now has `use`, `loaded`, `loading`.
- **Quickfort can place a bolt thrower and a reinforced wall** (0.110, read in 53.17-r1's scripts, not yet placed in a fort): `it` in build mode is a bolt thrower (1x1; its part, a bin, a chain, a mechanism; it shoots the fort's ordinary bolts), `CW` a reinforced wall (2 stones and a metal bar; `Cw` is the plain one). The part's job is `ConstructBoltThrowerParts`. A ballista takes three ballista parts, not one.

## DFHack's own repairs (read 25 Dec 2026, scripts at tag 53.17-r1)

The control panel starts these by itself in every fort, through `repeat-util` as `control-panel/<command>`, unless the player's
`dfhack-config/control-panel.json` or the fort's own save says no: `fix/dead-units --burrow` and `fix/dry-buckets` weekly;
`fix/empty-wheelbarrows`, `engravings`, `general-strike`, `ownership`, `stuck-instruments`, `stuck-squad`, `stuck-worship`,
`stuck-written-materials` daily; `noexert-exhaustion` every 439 ticks. (`fix/wildlife` is off by default; `archery-practice` is gone since 53.01.)

- Beside our rules: we run `fix/dead-units --active`, they `--burrow`: two different jobs. `ownership` gives a room back to the owner
  DF has for it, never to another. `dry-buckets` leaves any bucket in a job and any well being drawn from: the winter cistern's
  carriers are safe. `stuck-worship` moves prayer needs about: our count of who misses prayer is after that. No clash found.
- `fix/stuck-squad` throws when nobody is on the way home; `reqscript` it for `scan_fort_armies()` (stuck, outbound, returning).
- What runs in a fort: report section `repairs`.
