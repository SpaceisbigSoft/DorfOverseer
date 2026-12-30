"""Join fort habits, events, and wonder to planner hints and replies."""

from __future__ import annotations

from digest import _d

SENT: dict = {}                 # what the last hint said
TOLD: list = []                 # every hint of this cycle: the answers are recorded together at its end

_HALL_KEYS = (
    "run_max", "run_min", "arms_max", "sides", "stagger",
    "bay", "node", "grow", "turns", "balance",
)
_SITE_ERRORS = ("no place", "no site", "no room", "no hall", "refused")


def store(memory) -> dict:
    try:
        import habit_events
        import habits

        ext = getattr(memory, "ext", None)
        if not isinstance(ext, dict):
            ext = {}
            setattr(memory, "ext", ext)

        record = _d(ext.get("habits"))
        works = _d(record.get("works"))
        events = _d(record.get("events"))
        clean_works = habits.clean(works)
        clean_events = habit_events.clean(events)
        rooms = {
            kind: row
            for kind, row in _d(record.get("rooms")).items()
            if isinstance(kind, str)
            and isinstance(row, list)
            and len(row) == 3
            and all(value is None or isinstance(value, str) for value in row[:2])
            and isinstance(row[2], str)
        }
        record.update(
            works=works if clean_works is None else _d(clean_works),
            rooms=rooms,
            events=events if clean_events is None else _d(clean_events),
        )
        ext["habits"] = record
        return record
    except Exception:
        return {}


def on(cfg, key="habits_on") -> bool:
    try:
        if not isinstance(cfg, dict):
            from planner_config import PLANNER_CONFIG

            cfg = PLANNER_CONFIG
        return cfg.get(key) is True
    except Exception:
        return False


def seed_of(memory) -> str:
    try:
        seed = _d(getattr(memory, "culture", None)).get("seed")
        return seed if isinstance(seed, str) and seed else "fort"
    except Exception:
        return "fort"


def parts(traits, memory) -> list:
    try:
        import design_rules
        import habits

        culture = _d(getattr(memory, "culture", None))
        name, _ = design_rules._base_for(traits, culture, seed_of(memory))
        return habits.parts_of(design_rules.mix_of(traits), name)
    except Exception:
        return []


def manner(memory, action, traits, cfg, dirs, base) -> dict | None:
    global SENT
    try:
        SENT = {}
        use_habits = on(cfg)
        use_wonder = on(cfg, "wonder_on")
        if not use_habits and not use_wonder:
            return None

        seed = seed_of(memory)
        if use_habits:
            import habit_events
            import habits

            kind = action["kind"]
            record = store(memory)
            voice = habits.OF_TYPE.get(_d(action.get("style")).get("manner"))
            who = habits.turn(parts(traits, memory), record["works"], voice)
            if who is None:
                return None
            hint = habits.of(who, seed, dirs, traits, kind)
            event = habit_events.lean(record["events"], kind)
            more = hint.pop("lead_more", 0)
            if more:
                hint["lead"] = min(8, max(0, _d(base).get("lead") or 0) + more)
            if event is not None:
                hint = habit_events.bend(hint, event["hall"])
            SENT.update(kind=kind, who=who, event=event["id"] if event is not None else None)
            SENT["act"] = action
            if action.get("dry_run") is not True:
                TOLD.append(SENT)
            del TOLD[:-20]
            if use_wonder:
                import wonder

                hint = wonder.hall(hint, wonder.wonder_level(traits), seed)
            return hint

        import wonder

        level = wonder.wonder_level(traits)
        if level == 1:
            return None
        grammar = _d(base)
        hint = {key: grammar[key] for key in _HALL_KEYS if key in grammar}
        return wonder.hall(hint, level, seed)
    except Exception:
        SENT.clear()
        return None


def place(memory, action, traits, cfg) -> tuple[str | None, str | None]:
    try:
        if not on(cfg):
            return None, None

        import habit_events
        import habits

        kind = action["kind"]
        record = store(memory)
        event = habit_events.lean(record["events"], kind)
        if event is not None:
            return event.get("role"), event.get("zone")

        row = record["rooms"].get(kind)
        if row is not None:
            return row[0], row[1]

        who = SENT.get("who") if SENT.get("kind") == kind else None
        if who is not None:
            placement = habits.room(who, kind)
            if placement is not None:
                role, zone = placement
                SENT["room"] = [role, zone, who]
                return role, zone
    except Exception:
        return None, None
    return None, None


def beside(elevation=None) -> None:
    try:
        if isinstance(elevation, int) and not isinstance(elevation, bool):
            SENT["beside"] = elevation
    except Exception:
        return None


def _told(action) -> dict | None:
    """The hint this action went out with; one sent as a copy (planner_shopslots): the first of its kind without an answer."""
    kind = action["kind"]
    mine = [t for t in TOLD if t["act"] is action]
    if mine:
        return next((t for t in mine if not t.get("done")), mine[-1])
    return next((t for t in TOLD if t["kind"] == kind and not t.get("done")), None)


def went_beside(action, elevation) -> bool:
    try:
        return type(elevation) is int and (_told(action) or {}).get("beside") == elevation
    except Exception:
        return False


def answered(action, reply, memory) -> None:
    try:
        if action.get("type") != "start_project":
            return
        kind = action["kind"]
        told = _told(action)
        if told is None or told.get("done"):
            return
        reply = _d(reply)
        if action.get("dry_run") is True or reply.get("dry_run") is True:
            return

        try:
            ok = reply.get("ok")
            floor = reply.get("floor")
            error = reply.get("error")
            if ok is True and isinstance(floor, dict):
                import habit_events
                import habits

                record = store(memory)
                trait = floor.get("habit")
                if floor.get("new_floor") is True and isinstance(trait, str) and trait in habits.OF_TYPE.values():
                    habits.begun(record["works"], trait)
                if "room" in told:
                    record["rooms"].setdefault(kind, told["room"][:])
                if told.get("event") is not None:
                    habit_events.used(record["events"], told["event"])
            elif ok is True or (
                ok is False and isinstance(error, str) and any(phrase in error.casefold() for phrase in _SITE_ERRORS)
            ):
                import habits

                who = told.get("who")
                if who is not None:
                    habits.refused(store(memory)["works"], who)
        finally:
            told["done"] = True
    except Exception:
        return None


def look(s, memory) -> list[str]:
    try:
        import habit_events
        from planner_core_base import game_day

        TOLD.clear()
        events = store(memory)["events"]
        culture = _d(getattr(memory, "culture", None))
        notes = []
        for name in habit_events.look(events, s, culture, game_day(s)):
            kinds = _d(habit_events.EVENTS.get(name)).get("kinds")
            lean = _d(habit_events.lean(events, kinds[0])) if kinds else {}
            why = lean.get("why") if lean.get("event") == name else None
            notes.append("habits: " + (why if isinstance(why, str) and why else name))
        return notes
    except Exception:
        return []


def shapes(action, memory, traits, citizens, cfg=None) -> None:
    try:
        if not on(cfg, "wonder_on"):
            return
        style = action.get("style")
        if not isinstance(style, dict):
            return

        import wonder

        level = wonder.wonder_level(traits)
        if level == 1:
            return

        kind = action["kind"]
        seed = seed_of(memory)
        atlas = _d(getattr(memory, "atlas", None))
        registry = _d(atlas.get("registry"))
        n = sum(isinstance(row, dict) and row.get("kind") == kind for row in registry.values())
        if kind in wonder.HALLS:
            style["hall"] = wonder.outline(kind, style.get("hall"), level, seed, n)
        if level != 0 and kind == "bedrooms" and isinstance(citizens, int) and citizens >= 20 and "rooms" not in style:
            plan = wonder.homes(level, seed, n)
            if plan:
                style["rooms"] = plan
    except Exception:
        return None


def line(memory) -> str:
    try:
        works = store(memory)["works"]
        sections = []
        for label in ("begun", "refused"):
            counts = [
                (trait, count)
                for trait, count in _d(works.get(label)).items()
                if isinstance(trait, str) and type(count) is int and count > 0
            ]
            if counts:
                counts.sort(key=lambda entry: (-entry[1], entry[0]))
                sections.append(f"{label}: " + ", ".join(f"{trait} {count}" for trait, count in counts))
        return "habits " + "; ".join(sections) if sections else ""
    except Exception:
        return ""
