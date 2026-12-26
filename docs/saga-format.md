# The saga: `saga.jsonl` (format 1)

What happened to whom in a fort, with cause and consequence, kept for as long as the fort's logs are.
Written by `brain/saga.py` (feature `saga`, config `saga_on`) once a cycle; prose by `brain/saga_words.py`. No tokens.
Decoration only: nothing in the planner reads it.

| File (in `logs/forts/<fort>/`) | What |
|---|---|
| `saga.jsonl` | one event a line, UTF-8 JSON, roughly in order of time |
| `saga.md` | the same as a book: each year's and season's story, the cast, the best moments. Made anew each season |
| `saga-state.json` | the writer's own bookkeeping. Do not read it |

## Reading it
```python
import saga
rows = saga.read(folder)                      # Path or str; [] when there is no file; a torn or strange line is skipped
saga.highlights(rows, year=252, season="winter", n=5)   # the top moments, best first; year/season may be None
saga.heroes(rows, n=8)                        # the cast: [{"name", "call", "role", "unit", "alive", "score", "deeds", "line"}]
saga.known_for(rows, unit_id)                 # ["killed the cyclops ... (252)", ...]; [] when nothing is known
saga.latest(rows)                             # the newest row worth a line (score 20 or more), or None
saga.story(rows, year=252, season="winter")   # the text told; season None = the year's; "" when not told yet
```
Without Python: read line by line, skip what doesn't parse, skip a `kind` you don't know, take any field as possibly missing.
**The whole file is written again at each change** (whole or not at all; a row can gain a consequence, a late event can come into
the middle, an older save drops rows): follow the file by reading it again when its time or size changes, not by its end.
All names are game text: escape them in HTML.

## A row
```json
{"v": 1, "id": "slaying:16456", "t": 101934345, "y": 252, "tick": 327945, "date": "22 Moonstone 252", "season": "winter",
 "kind": "slaying", "score": 95, "thread": "beast:16456", "tags": ["great"],
 "people": [
   {"part": "killer", "name": "Mörul Shagogèrith \"Staticlabor\"", "call": "Mörul \"Staticlabor\"",
    "role": "militia commander", "unit": 16786, "side": "ours", "known": []},
   {"part": "dead", "name": "Èto Venevutaveve Itheÿi \"Carminewandered the Prestigious\"",
    "call": "the cyclops Carminewandered the Prestigious", "role": "cyclops", "unit": 16456, "side": "enemy", "known": []}],
 "place": {"x": 87, "y": 74, "z": 162},
 "what": "Mörul \"Staticlabor\" the militia commander killed the cyclops Carminewandered the Prestigious",
 "came": [{"t": 101934345, "text": "it had killed Doren, Oddom, Tobul and Moldath", "id": "death:17019"}]}
```
| Field | Meaning |
|---|---|
| `id` | unique in the file and the same if the same event is read again |
| `t` | absolute tick: `y * 403200 + tick`. Sort by it |
| `date`, `season` | in words; `season` is spring, summer, autumn or winter |
| `kind` | see below |
| `score` | how much of a moment it is, 0-100 (under 10: only of use on a quiet day) |
| `thread` | rows of one story share it: a beast and its dead, a curse, a person's own end |
| `people` | who; `part` says as what. The first one is the row's subject |
| `place` | tile of the event, for "go there"; missing when not known. `in`: words for it, only when known |
| `what` | one plain sentence without date or full stop, up to 140 characters, fit for a list or caption |
| `came` | what came of it, or what it settled; grows later. `id` is the row it points to, when there is one |
| `tags` | `great`, `curse`, `own_hand` (killed by one of ours), `mad`, `first` |
| `cause` | of a death: the game's word in lower case (`bleed`, `struck down`, `thirst`, ...) |

A person: `name` as the game gives it without the role; `call` the short form used in prose; `role` in lower case; `unit` the unit id, missing
when the game's text gave only a name; `side`: `ours` (of the fort's civilisation: a guest of it counts too, the game does not tell them
apart at death), `enemy`, `stranger`, `beast` (an animal); `known`: deeds before this one, at most 3; `sex` `he`/`she` only when the game said it.

## Kinds
| kind | people (parts) | extra fields |
|---|---|---|
| `death` | dead (ours), killer | `cause` |
| `slaying` | killer (ours), dead (an enemy) | `cause` |
| `killing` | killer (ours), dead (a stranger not known as an enemy) | `cause` |
| `other_death` | dead (a named stranger or great beast that others or nobody killed), killer | `cause` |
| `artifact` | maker | `item` ("chalk earring"), `title` (its name), `english` (its name in translation, once known), `given` ("offered to ...") |
| `mood_failed` | dwarf | the strange mood that ended in madness or death |
| `madness` | dwarf | `how` |
| `curse` | beast: a were-creature or the like showed itself | |
| `turned` | dwarf | `into` |
| `ghost`, `rest` | dead | a ghost seen; one laid to rest |
| `beast` | beast: a named great beast seen for the first time | |
| `wedding` | dwarf, dwarf | |
| `birth` | mother | `child` ("boy", "girl") |
| `migrants`, `notable` | -; dwarf (a migrant who came legendary at something) | `skill` |
| `legend` | dwarf (first legendary skill) | `skill` |
| `office` | dwarf | `office` |
| `siege` | - | `n`, `days` when known |
| `thief`, `caravan` | - | |
| `quirk`, `era`, `work`, `aim` | - | the fort itself: a quirk, a style, a finished landmark, the season's push (`choice`) |
| `ruler` | - | an undertaking of the ruler begun, or ended without its doing (`result`); one it carried out is a `work` |
| `raid` | - | `site`, `goal`, `items` brought home, `days`, `squads` (0.110) |
| `level` | - | `level`: the kind of level finished (0.110) |
| `exile` | dwarf | a vampire found among ours and sent away (0.112, `saga_news_on`) |
| `breach` | - | enemies within the walls: `n`, `shut` when every gate was shut (0.112) |
| `heir` | - | `trade`, `step`: `taught` (pupils beside its last master), `lost` (nobody left who can) (0.112) |
| `contact` | - | `site` a messenger was at for the first time, `days` (0.112) |
| `walled` | dwarf | (0.118) a vampire walled in for good (the cells' line); told in place of its `exile` when it did not go |
| `story` | - | `span` (`season` or `year`), `text`, `top` (ids of the best moments), `pop` when known (0.110: with those on the road), `away` how many of them are out (-1: some, not counted), `chapter` the year's name |

New kinds may come; the version `v` changes only if a field changes its meaning.

## What it does not know
Fights nobody died in, who bit whom (a curse's rows say only who fought and killed whom before), and anything the overseer was not running for.
Weddings, legends, notable migrants, offices and landmarks are dated by the report that first showed them. They need the game's own report: they are not in rows made from old journals.
