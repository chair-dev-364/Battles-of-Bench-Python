"""Walking through the Troll Caves: what every room does when it is touched."""

import time
from types import SimpleNamespace

from Scripts import functions as api
from Scripts.Caves import trip as rules
from Scripts.Caves.buffs import BEST, BUFFS, CARDS, DEALS, FUSIONS, LEVELS, RARITIES, TINTS
from Scripts.Caves.layout import KINDS, WAYS
from Scripts.Caves.occurrences import EVENTS, WELL
from Scripts.console_input import key
from Scripts.Screens import cave_cards as cards, cave_scene as scene
from Scripts.Screens.canvas import GOLD, INK, MUTED, Stage, ease_both, play_frames, span
from Scripts.Screens.room_scene import spot_target
from Scripts.Screens.rooms import explore

WHITE, GOOD, BAD, SOFT = (255, 255, 255), cards.GREEN, cards.RED, (196, 200, 214)
VERBS = {"combat": "fight", "elite": "fight", "boss": "fight", "event": "take a look", "reward": "open", "corrupted": "listen", "respite": "rest", "store": "trade",
         "crystals": "listen", "forge": "work", "well": "make a wish"}
THINGS = {"corrupted": "Something whispers", "store": "The mole", "crystals": "Touch a crystal", "forge": "The anvil", "well": "Make a wish"}
STORIES = {"corrupted": ("“Come closer. We only want the best for you.”", "It offers something. It also wants something."),
           "store": ("“Everything here fell down a hole. Finders keepers.”", "Paid with the gold of this trip."),
           "crystals": ("Five crystals hum the same song over and over.", "Repeat it, and the vault opens. Wrong notes only close it."),
           "forge": ("The fire is still burning. Nobody else is.", "Improve one buff, or melt two into a rarer one."),
           "well": ("“NO REFUNDS”, says the rim.", "Usually fair, sometimes wonderful, sometimes just a splash.")}
RESTS = (("Campfire", "The fire is warm, and nothing here wants to eat you."), ("Warm water", "The water is warm. Somebody left a towel. A large one."))
SPENT = {"start": "The ladder leads up to daylight.", "combat": "It is quiet here now.", "elite": "The guard is gone.", "boss": "The hall is yours.", "event": "Whatever that was, it is over.",
         "reward": "Two chests. One was yours.", "corrupted": "It got what it wanted. It is humming.", "respite": "The place is still warm.", "store": "The mole waves.",
         "crystals": "The crystals sleep.", "forge": "The fire has burned down.", "well": "The well has said all it wants to say."}
MOLE_SAYS = ("Fresh from the ground.", "No bargaining. I have claws.", "I dug this up myself.", "Smells like quality.", "Low prices. Low ceiling.")


def _cue(name, pitch=1.0):
    api.sound(name if pitch == 1 else f"{name} {pitch:.3f}", channel="sfx")


def _mouse():
    return getattr(api.setting, "mouse_controls", False)


def _clicked(event):
    return isinstance(event, dict) and event.get("event") in ("down", "double") and event.get("button") == "left"


def _skip(wait):
    event = key(timeout=wait, mouse=_mouse())
    return _clicked(event) if isinstance(event, dict) else event != "TIMEOUT"


def _back(event):
    return event in ("esc", "escape", str(api.bind.back).lower())


def _esc():
    from Scripts.Settings.key_labels import settings_key_label
    return "Esc" if api.bind.back == "esc" else f"{settings_key_label(api.bind.back)}/Esc"


def _stops():
    from Scripts.player_colors import color_stops
    return color_stops(api.player)


# --------------------------------------------------------- music and ambience

def cave_sounds(playing):
    """The caves drip and hum. Fights and the way home silence them."""
    game = api.game
    if playing == getattr(game, "cave_humming", False):
        return
    game.cave_humming = playing
    if playing:
        api.sound("STOP MUSIC")
        # The village starts its music again once the hero is back.
        game.battle_music_paused, game.duel_music_started = True, False
        api.sound("scene_cave", channel="ambient")
    else:
        api.sound("STOP scene_cave")


def leave_caves():
    """Forget everything a trip changed about the hero."""
    api.game.expedition = None
    api.player.boons = None
    api.refresh_player_core_stats()
    api.player.hp = api.player.total_hp


def keep(trip):
    """Save the trip. Returns a warning, or nothing when it worked."""
    try:
        trip.save()
    except OSError:
        return "Could not save. This step may be lost if you close the game now."
    return ""


# ------------------------------------------------------------- shared views

class _Look:
    """The clock and stage of one view."""

    def __init__(self):
        self.stage, self.began, self.animated = Stage(), time.monotonic(), api.animations_enabled()

    def clock(self):
        return time.monotonic() % 3600 if self.animated else 0.0

    def since(self):
        return time.monotonic() - self.began if self.animated else 99.0

    def read(self, busy=False):
        event = key(timeout=.035 if busy and self.animated else self.stage.pace() if self.animated else None, mouse=_mouse(), hover=True)
        return event.lower() if isinstance(event, str) and event != "TIMEOUT" else event


def pick_card(title, choices, ground, *, ink=GOLD, words=(), keys=(), extra=(), first=0, leave=True, refused=None, leads_on=()):
    """Lay cards out until one is taken. Returns its place, a key from extra, or None for leaving.

    refused(place) gives a reason why a card cannot be taken. words may be a function of the place.
    The places in leads_on open another question, so nothing is picked up yet.
    """
    look, chosen, note, shown = _Look(), first, "", None
    _cue("cave_cards")

    def show(**moment):
        lines = [[(note, BAD, True)]] if note else words(chosen) if callable(words) else words
        look.stage.show(cards.cards_canvas(ground, title, choices, chosen, look.clock(), ink=ink, words=lines, keys=keys, **moment))

    while True:
        risen = span(look.since(), 0, .75)
        if risen < 1 or look.stage.due() or shown != (chosen, note):
            show(appear=risen)
            shown = chosen, note
        event = look.read(risen < 1)
        taken = None
        if isinstance(event, dict):
            target = cards.cards_target(event, len(choices))
            if event.get("event") == "wheel":
                event = "left" if event.get("delta", 0) > 0 else "right"
            elif target is not None:
                if target != chosen:
                    chosen, note = target, ""
                    _cue("scene_hop", .94 + .05 * chosen)
                if _clicked(event):
                    taken = chosen
        if isinstance(event, str) and event != "TIMEOUT":
            if event in ("left", "right", "up", "down"):
                chosen, note = (chosen + (1 if event in ("right", "down") else -1)) % len(choices), ""
                _cue("scene_hop", .94 + .05 * chosen)
            elif event in ("enter", "space", " "):
                taken = chosen
            elif len(event) == 1 and "1" <= event <= str(len(choices)):
                chosen = taken = int(event) - 1
            elif event in extra:
                return event
            elif leave and _back(event):
                return None
        if taken is not None:
            reason = refused(taken) if refused else ""
            if reason:
                note = reason
                _cue("scene_refuse")
                continue
            if taken in leads_on:
                return taken
            _cue("cave_take")
            if look.animated:
                play_frames(.5 / max(.1, api.animation_rate()), lambda t: show(taken=t), skip=_skip, fps=40)
            return taken


def pick_buff(title, trip, *, usable=None, marked=(), words=(), verb="choose", ground=None):
    """Choose one of the owned buffs. Returns its key or None. Without usable the shelf is only looked at."""
    look, chosen, shown = _Look(), 0, None
    names = cards.by_family(trip.ranks)
    if usable:
        chosen = next((index for index, name in enumerate(names) if name in usable and name not in marked), 0)
    plain = ground or scene.cavern(scene.setting(trip), 0, "map", 0, ())
    keys = ((("← ↑ ↓ →", "look"),) + ((("Enter", verb),) if usable is not None else ()) if names else ()) + ((_esc(), "back"),)
    while True:
        if look.stage.due() or shown != chosen:
            look.stage.show(cards.shelf_canvas(plain, title, trip.ranks, chosen, look.clock(), marked=marked, usable=usable, words=words, keys=keys, names=names))
            shown = chosen
        event = look.read()
        if isinstance(event, dict):
            target = cards.shelf_target(event, len(names), chosen)
            if target is None:
                continue
            if target != chosen:
                chosen = target
                _cue("scene_hop")
            if not _clicked(event):
                continue
            event = "enter"
        if event == "TIMEOUT" or not isinstance(event, str):
            continue
        if _back(event) or event == "i":
            return None
        step = {"up": -1, "down": 1, "left": -cards.SHELF_ROWS, "right": cards.SHELF_ROWS}.get(event)
        if step and names:
            chosen = max(0, min(len(names) - 1, chosen + step))
            _cue("scene_hop", .94 + .01 * (chosen % 8))
        elif event in ("enter", "space", " ") and usable is not None and names:
            if names[chosen] in usable and names[chosen] not in marked:
                return names[chosen]
            _cue("scene_refuse")


def tell(room, title, words, notes=(), *, ink=GOLD, cue="cave_result"):
    """Say how something went, and wait."""
    look, stops, lines = _Look(), _stops(), [(note, BAD if note.startswith(("−", "Gone", "Poison")) else GOOD) for note in notes]
    ends = max(1.0, .6 + .22 * len(lines))
    _cue(cue)
    while True:
        t = look.since()
        look.stage.show(cards.told_canvas(room, title, words, lines, look.clock(), stops, ink=ink, t=t if t < ends else max(1.0, ends)))
        event = look.read(t < ends)
        if _clicked(event) if isinstance(event, dict) else isinstance(event, str) and event != "TIMEOUT":
            if t >= ends or not look.animated:
                return
            look.began -= 9


# ---------------------------------------------------------------- one room

def measure(trip):
    """Fill in the hero's stats as they are down here. Returns (health, maximum)."""
    player = api.player
    api.refresh_player_core_stats()
    trip.sight().dress(player)
    trip.boons = None
    player.hp = max(1, round(player.total_hp * trip.health))
    return player.hp, player.total_hp


def _describe(trip, foes):
    """Everything the picture of the current room needs."""
    place, done = trip.room, trip.is_done()
    kind = place.kind
    doors = {way: (f"{KINDS[trip.sign(cell)][0]} {KINDS[trip.sign(cell)][1]}", scene.INKS[trip.sign(cell)] if not trip.is_done(cell) else (150, 154, 166)) for way, cell in place.doors.items()}
    room = dict(kind=kind, look=place.look, depth=scene.setting(trip), seed=f"{trip.seed}|{trip.cell}", name=scene.NAMES[kind][min(place.look, len(scene.NAMES[kind]) - 1)], done=done,
                doors=tuple(doors), signs={way: ink for way, (_, ink) in doors.items()}, locked=trip.locked, foes=foes, down=trip.at_way_down, event="",
                icons={way: KINDS[trip.sign(cell)][0] for way, cell in place.doors.items()})
    ink, things = scene.INKS[kind], []
    if foes is not None:
        from Scripts.Classes.fight import fight_of
        name = foes.title if kind == "elite" else fight_of(foes).name
        things = [("thing", f"Face {name}" if kind == "boss" else f"Fight the {name}", scene.MIDDLE + 6, ink, scene.in_front(foes))]
    elif trip.at_way_down:
        things = [("down", "Climb down", 51, WHITE, 35), ("home", "Go home", 74, GOLD, 61)]
    elif kind == "event" and not done:
        event = trip.event()
        room.update(event=event.key)
        things = [("thing", event.title, scene.MIDDLE, ink, 28)]
    elif kind == "reward" and trip.prize != "chests":
        # They stand in a plain nook, so nothing else is in the way.
        room.update(prize=trip.prize, look=0, name=PRIZE_NAMES[trip.prize], left=1 - trip.taken / rules.HANDFULS)
        things = [] if done else [("thing", {"hoard": "A hill of gold", "armoury": "Look at the wall", "statues": "Three statues"}[trip.prize], scene.MIDDLE, ink, 28)]
    elif kind == "reward" and not done:
        first, second = (rules.CHESTS[chest] for chest in trip.chests())
        things = [("thing", first, 53, ink), ("other", second, 74, ink, 58)]
    elif kind == "respite" and not done:
        things = [("thing", RESTS[place.look][0], scene.MIDDLE, ink)]
    elif kind in THINGS and (not done or kind == "store"):
        things = [("thing", THINGS[kind], scene.MIDDLE if kind != "forge" else 56, ink)]
    room["spots"] = scene.spots_of(doors, things)
    return room


def _foe_words(foes, kind):
    from Scripts.Classes.fight import fight_of
    from Scripts.encounters import CONDITIONS, PERSONALITIES

    gang, number = fight_of(foes), api.format_number
    story = f"{gang.name}  ·  level {foes.level}  ·  ♥ {number(gang.total('hp'))}  ·  ⚔ {number(round(max(foe.attack for foe in gang.foes)))}"
    twist = " ".join(text for name, text in rules.TWISTS.items() if name in foes.title.split())
    weather = f"{foes.condition}: {CONDITIONS[foes.condition]}" if foes.condition != "Clear skies" else ""
    return story, "  ".join(filter(None, (twist or PERSONALITIES[foes.personality], weather)))


class _Visit:
    """One stay in a room, until the hero leaves it or something happens there."""

    def __init__(self, trip):
        self.trip, self.stops, self.notice, self.bad = trip, _stops(), "", False
        self.foes = None
        if trip.locked:
            from Scripts.functions import EnemyData
            self.foes = trip.foes(EnemyData, getattr(api.setting, "battle_difficulty", 1))
        self.room = _describe(trip, self.foes)
        self.at = None

    def facts(self):
        trip, number = self.trip, api.format_number
        floors = f"{trip.depth} of {trip.length}" if trip.depth <= trip.length else str(trip.depth)
        return [("♥", "Health", f"{number(api.player.hp)} / {number(api.player.total_hp)}", (255, 150, 160)), ("◈", "Gold", number(trip.gold), GOLD),
                ("✚", "Potions", str(trip.potions), (150, 240, 170)), ("★", "Buffs", str(len(trip.ranks)), (190, 176, 255)), ("▼", trip.region.name if trip.region.foes else "Floor", floors, scene.tone(scene.setting(trip))[3])]

    def words(self, name):
        """(story, detail) for whatever the hero looks at."""
        trip, kind = self.trip, self.room["kind"]
        if name in WAYS:
            cell = trip.room.doors[name]
            if trip.locked:
                return "The bars are down.", "Win the fight to open the doors."
            if trip.was_in(cell):
                return "You have been there.", "Nothing is left to do." if trip.is_done(cell) else "Something still waits there."
            sign = trip.sign(cell)
            guards = {"boss": "Something large is breathing behind this door.", "elite": "A strong foe. Better buffs, and always some equipment."}
            return f"Through the {'opening' if name in ('west', 'east') else 'arch'}: {KINDS[sign][1]}", {**HINTS, **guards}[sign]
        if name == "down":
            deeper = trip.depth >= trip.length
            detail = f"Rest on the stairs, then go on to floor {trip.depth + 1}."
            return ("Nobody has mapped what lies below. Foes only get stronger.", detail) if deeper else ("A ladder leads down.", detail)
        if name == "home":
            found = f"{api.format_number(trip.gold)} gold, {len(trip.gear)} find{'' if len(trip.gear) == 1 else 's'}"
            return f"A rope, and daylight. Take everything home: {found}.", "The trip ends here." if trip.beaten else "The trip ends here, without the boss and its gems."
        if self.foes is not None:
            return _foe_words(self.foes, kind)
        if kind == "event":
            return EVENTS[self.room["event"]].story[0], ""
        if kind == "reward" and self.trip.prize != "chests":
            return PRIZE_WORDS[self.trip.prize]
        if kind == "reward":
            return "Two chests. When one opens, the other one locks.", ""
        if kind == "respite":
            return RESTS[self.room["look"]][1], "Rest, or improve a buff."
        return STORIES[kind]

    def quiet(self):
        """What is said when there is nothing left to look at. The way in explains the region."""
        region = self.trip.region
        return (region.arrival, region.rule) if self.room["kind"] == "start" and region.foes else (SPENT[self.room["kind"]], "")

    def draw(self, state, clock):
        self.at = state["chosen"]
        walk, trip = state["walk"], self.trip
        story, detail = self.words(self.at) if self.at else self.quiet()
        ink = MUTED
        if self.notice:
            detail, ink = self.notice, BAD if self.bad else GOOD
        spot = next(spot for spot in self.room["spots"] if spot.name == self.at)
        verb = "go" if self.at in WAYS else {"down": "climb down", "home": "go home"}.get(self.at, "look" if self.room.get("prize") else VERBS.get(self.room["kind"], "look"))
        keys = [("← ↑ ↓ →", "walk"), ("Enter", verb), ("M", "map"), ("I", "buffs")]
        if trip.usable_potions and trip.health < 1:
            keys.append(("H", "drink a potion"))
        self.room["chosen"] = spot.name
        look = dict(stops=self.stops, hero=walk.place, left=walk.left, walking=walk.walking, chosen=self.at, trip=trip, story=story, detail=detail, detail_ink=ink, facts=self.facts(),
                    keys=(*keys, (_esc(), "take a break")))
        return scene.room_canvas(self.room, look, clock)

    def drink(self):
        gained = self.trip.drink(api.HEALING_POTION_HEAL_PERCENT)
        self.bad = gained is None
        if gained is None:
            self.notice = "Your deal does not allow potions." if "throat" in self.trip.deals else "No potions left." if not self.trip.potions else "Your health is full."
            _cue("scene_refuse")
            return
        measure(self.trip)
        self.notice = keep(self.trip) or f"You drink a potion: +{gained}% health."
        _cue("duel_heal")


PRIZE_NAMES = {"hoard": "Gold hoard", "armoury": "Troll armoury", "statues": "Hall of statues"}
PRIZE_WORDS = {"hoard": ("A hill of gold. It leans.", "Take as much as you dare."), "armoury": ("Three good things hang on a wall.", "You have one free hand."),
               "statues": ("Three small statues look at you.", "They would like a bow.")}
HINTS = {"combat": "Foes, and then a buff.", "event": "Something is going on in there.", "reward": "Something good is waiting in there.", "corrupted": "The air smells of plums and bad decisions.",
         "respite": "A quiet place to rest.", "store": "Somebody sells things down here.", "crystals": "A soft humming comes through the wall.", "forge": "It is warm behind this door.",
         "well": "You hear water, far below.", "start": "The way in."}


def _fade(canvas, closing):
    """Close or open the picture between two rooms."""
    if not api.animations_enabled():
        return
    stage = Stage()
    play_frames(.2 / max(.1, api.animation_rate()), lambda t: stage.show(canvas.fade(1 - ease_both(t) if closing else ease_both(t), (6, 7, 12))), fps=40)


def cave_room():
    """Run the current room of the trip once."""
    from Scripts.Screens.caves import caves

    game = api.game
    trip = getattr(game, "expedition", None)
    if not isinstance(trip, rules.Trip) or not trip.active:
        game.goto = caves
        return
    cave_sounds(True)
    measure(trip)
    if trip.pending:
        take_buffs(trip)
        return
    visit = _Visit(trip)
    news, game.cave_news = getattr(game, "cave_news", None), None
    if news:
        visit.notice, visit.bad = news
    spots = visit.room["spots"]
    names = [spot.name for spot in spots]
    came = getattr(game, "cave_came", None)
    start = came if came in names else names[0]
    fresh = [way for way, cell in trip.room.doors.items() if not trip.was_in(cell)]
    first = next((name for name in ("thing", "home" if trip.depth >= trip.length and trip.at_way_down else "down", *[name for name in names if name in fresh]) if name in names), start)
    if trip.is_done() and trip.room.kind == "store":
        first = fresh[0] if fresh else start
    game.cave_came = None

    def arrive(name):
        if name == "m":
            return False
        if name == "i":
            pick_buff("Your buffs", trip)
            return True
        if name == "h":
            visit.drink()
            return True
        if trip.locked and name in WAYS:
            _cue("scene_refuse")
            return True
        return False

    def read(**options):
        event = key(**options)
        if _clicked(event) and scene.over_map({"x": event.get("x"), "y": event.get("y")}):
            return "m"
        return event

    result = explore(read, visit.draw, spots, lambda event: spot_target(event, spots), start=start, first=first, extra=("m", "i", "h"), arrive=arrive, ways={"up": "north", "down": "south"})
    game.cave_came = visit.at
    if result == "back":
        take_break(trip, visit)
    elif result == "m":
        path = open_map(trip)
        if path:
            walk(trip, path)
    elif result in WAYS:
        _fade(visit.draw({"chosen": result, "walk": SimpleNamespace(place=scene.DOORS[result][1], left=result in ("west", "north"), walking=False)}, 0), True)
        walk(trip, [result])
    elif result == "down":
        gained = trip.descend()
        game.cave_news = keep(trip) or (f"You rest on the stairs: +{gained}% health." if gained else "You climb down."), False
        game.cave_came = None
        _cue("cave_ladder")
        _fade(visit.draw({"chosen": "down", "walk": SimpleNamespace(place=45, left=False, walking=False)}, 0), True)
        welcome_to(trip)
    elif result == "home":
        go_home(trip, visit.room)
    else:
        touch(trip, visit, result)


def walk(trip, path):
    """Go through one door after the other. New rooms can have surprises at the entrance."""
    from Scripts.Caves.layout import BACK

    notes = []
    for way in path:
        notes += trip.go(way)
    game = api.game
    warning = keep(trip)
    game.cave_came = BACK[path[-1]]
    if warning or notes:
        game.cave_news = warning or "  ·  ".join(notes), bool(warning) or any(note.startswith("Poison") for note in notes)
    _cue("cave_bars" if trip.locked else "cave_whisper" if trip.room.kind == "corrupted" and not trip.is_done() else "cave_steps")


def route(trip, target):
    """The doors to a known room, through rooms that were visited. Empty when there is no way."""
    before, line = {trip.cell: None}, [trip.cell]
    for cell in line:
        for way, other in trip.floor.rooms[cell].doors.items():
            if other not in before and (trip.was_in(cell) or cell == trip.cell):
                before[other] = cell, way
                if trip.was_in(other):
                    line.append(other)
    path, cell = [], target
    while before.get(cell):
        cell, way = before[cell]
        path.insert(0, way)
    return path


def open_map(trip):
    """Show the floor. Returns the doors to walk through, or nothing."""
    look, chosen, shown = _Look(), trip.cell, None
    known = trip.known()
    _cue("scene_page")
    while True:
        if look.stage.due() or shown != chosen:
            look.stage.show(scene.map_canvas(trip, chosen, look.clock(), _esc()))
            shown = chosen
        event = look.read()
        clicked = _clicked(event)
        if isinstance(event, dict):
            target = scene.map_target(event, trip)
            if target is None:
                continue
            if target != chosen:
                chosen = target
                _cue("scene_hop")
            if not clicked:
                continue
            event = "enter"
        if event == "TIMEOUT" or not isinstance(event, str):
            continue
        if _back(event) or event == "m":
            return []
        step = {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1)}.get(event)
        if step:
            ahead = [cell for cell in known if (cell[0] - chosen[0]) * step[0] + (cell[1] - chosen[1]) * step[1] > 0]
            if ahead:
                # The nearest one that way, and rather straight ahead than around a corner.
                chosen = min(ahead, key=lambda cell: (abs(cell[0] - chosen[0]) * (3 if step[1] else 1) + abs(cell[1] - chosen[1]) * (3 if step[0] else 1), cell))
                _cue("scene_hop")
        elif event in ("enter", "space", " "):
            if chosen == trip.cell:
                return []
            if trip.locked:
                _cue("scene_refuse")
                continue
            path = route(trip, chosen)
            if not path:
                # Seen on a finished map, but no known way leads there yet.
                _cue("scene_refuse")
                continue
            return path


# -------------------------------------------------------- what rooms do

def _ground(trip):
    """The room without doors and furniture that glows, as a background for cards."""
    place = trip.room
    room = dict(kind=place.kind, look=place.look, depth=scene.setting(trip), seed=f"{trip.seed}|{trip.cell}", doors=(), signs={}, locked=False, done=True, foes=None, down=False, event="")
    return scene.room_pixels(room, 0.0, ())


def welcome_to(trip):
    """The name of the region appears while the hero climbs down."""
    region, look = trip.region, _Look()
    if not region.foes:
        return
    place = trip.room
    room = dict(kind=place.kind, look=place.look, depth=scene.setting(trip), seed=f"{trip.seed}|{trip.cell}", doors=(), signs={}, locked=False, done=True, foes=None, down=False, event="")
    ground = scene.room_pixels(room, 0.0, ())
    _cue(f"cave_{region.key}")
    draw = lambda t: look.stage.show(cards.region_canvas(ground, region, scene.setting(trip), look.clock(), t))
    if look.animated:
        play_frames(3.4 / max(.1, api.animation_rate()), draw, skip=_skip, fps=30)
    else:
        draw(.5)
        key(timeout=2.5, mouse=_mouse())


def fuse(trip, name, before, ground):
    """Show how two buffs become one."""
    made = FUSIONS[name]
    parts = [cards.Card(BUFFS[part].icon, TINTS[BUFFS[part].rarity], BUFFS[part].name, ()) for part in made.parts]
    look, whole = _Look(), cards.buff_card(name, before)
    _cue("cave_fuse")
    draw = lambda t: look.stage.show(cards.fusing_canvas(ground, *parts, whole, look.clock(), t))
    if look.animated:
        play_frames(3.2 / max(.1, api.animation_rate()), draw, skip=_skip, fps=40)
    draw(1.0)
    key(timeout=1.4 if look.animated else 2.5, mouse=_mouse())


def take_buffs(trip):
    """Choose from the cards that wait. They stay in the file until something was taken."""
    from Scripts.achievements import record_feat

    asked, ground = False, _ground(trip)
    while trip.pending:
        offer = trip.pending
        names, many = offer["cards"], ("", "one", "two", "three")[offer["take"]]

        def words(place):
            first = [(f"Leave the rest for {trip.worth(rules.SKIPPED):,} gold? Press {_esc()} again.", BAD, True)] if asked else [(f"Take {many}. " + ("They last" if offer["take"] > 1 else "It lasts") + " for this trip.", INK, True)]
            return [first, *cards.card_words(names[place], trip.ranks)]

        keys = [("← →", "look"), ("Enter", "take it"), ("I", "your buffs")]
        if trip.rerolls:
            keys.append(("R", "new cards, once"))
        picked = pick_card("Choose a buff", [cards.buff_card(name, trip.ranks) for name in names], ground, words=words, keys=(*keys, (_esc(), f"leave them for {trip.worth(rules.SKIPPED):,} gold")), extra=("r", "i"),
                           first=next((place for place, name in enumerate(names) if name in FUSIONS), 0))
        if picked == "i":
            pick_buff("Your buffs", trip)
        elif picked == "r":
            if trip.reroll(api.player):
                _cue("cave_shuffle")
                keep(trip)
        elif picked is None:
            if asked:
                trip.pass_cards()
                _cue("scene_coins")
                keep(trip)
            asked = not asked
            continue
        else:
            name, before = names[picked], dict(trip.ranks)
            trip.take(name)
            if name in FUSIONS:
                record_feat(api.player, **{f"fused:{name}": 1})
                _remember()
            elif trip.ranks[name] >= BEST:
                record_feat(api.player, cave_third=1)
                _cue("cave_third")
                _remember()
            keep(trip)
            if name in FUSIONS:
                fuse(trip, name, before, ground)
        asked = False


def _remember():
    """Save what the hero has done. It is no reason to stop when that fails."""
    try:
        api.player.save()
    except OSError:
        pass


def touch(trip, visit, name):
    """Use whatever stands in the room."""
    kind = visit.room["kind"]
    if visit.foes is not None:
        begin_fight(trip, visit.foes)
        return
    action = {"event": occurrence, "reward": prize, "corrupted": whisper, "respite": respite, "store": store, "crystals": melody, "forge": forge, "well": well}[kind]
    action(trip, visit, name)


def begin_fight(trip, foes):
    from Scripts.Classes.fight import fight_of
    from Scripts.Screens import battle_screen as battle

    game, kind = api.game, trip.room.kind
    if kind != "boss":
        fight_of(foes).place = "Troll"
    if fight_of(foes).ground is not None:
        fight_of(foes).place = fight_of(foes).ground.key
    cave_sounds(False)
    battle.start_encounter(foes)
    if trip.instant and kind != "boss":
        trip.instant = False
        game.goto = lambda: battle.secret_turn("0")


def prize(trip, visit, name):
    """A Reward room, whatever kind it is."""
    {"chests": chest, "hoard": dig, "armoury": unhook, "statues": bow}[trip.prize](trip, visit, name)


def dig(trip, visit, name):
    """Take handfuls of gold until it is enough, or too much."""
    ink, first = scene.INKS["reward"], 0
    while True:
        here = trip.gathered()
        gain = trip.worth(rules.HANDFUL * (1 + .12 * trip.taken))
        options = [cards.Card("◈", (255, 214, 110), "One more handful" if trip.taken else "A handful", ((f"+{gain:,} gold.", GOOD), ("If the hill slides, you lose what you took here, and 12% health.", INK)), f"{trip.slide()}% it slides"),
                   cards.Card("→", (190, 220, 255), "Enough", ((f"Walk away with {here:,} gold." if here else "Leave the hill alone. For now.", INK),), "nothing can happen")]
        room = {**visit.room, "doors": (), "signs": {}, "left": 1 - trip.taken / rules.HANDFULS}
        picked = pick_card("A hill of gold", options, scene.room_pixels(room, 0.0, ()), ink=ink, first=first, keys=(("← →", "look"), ("Enter", "choose"), (_esc(), "enough" if trip.taken else "later")),
                           words=[[("It creaks.", BAD, True)] if trip.slide() > 35 else [("Listen to it. It creaks before it slides.", INK, True)]])
        if picked != 0:
            if not trip.taken:
                return
            trip.leave_hoard()
            warning = keep(trip)
            tell({**visit.room, "left": .4}, "A hill of gold", "You walk away. That is the hardest part.", [f"+{here:,} gold", *([warning] if warning else [])], ink=ink, cue="scene_coins")
            return
        _, slid = trip.grab()
        over, warning = trip.is_done(), keep(trip)
        if slid:
            tell({**visit.room, "left": .1}, "A hill of gold", "The hill sighs, and then it is everywhere.", ["−12% health", "−" + "What you took here", *([warning] if warning else [])], ink=ink, cue="cave_oops")
            return
        if over:
            tell({**visit.room, "left": .1}, "A hill of gold", "That was all of it. Nobody has ever taken all of it.", [f"+{trip.gold - before:,} gold", *([warning] if warning else [])], ink=ink, cue="scene_coins")
            return
        _cue("scene_coins", 1 + .05 * trip.taken)


def unhook(trip, visit, name):
    """Take one of three pieces of equipment."""
    from Scripts.Screens import markets

    choices, ink = trip.rack(api.player), scene.INKS["reward"]
    options = []
    for category, parts in choices:
        thing = SimpleNamespace(**vars(markets._shown(category, parts)))
        icon = {"Weapons": "⚔", "Bodywear": "◇", "Helmets": "◉"}[category]
        lines = tuple(("".join(part[0] for part in line).strip(), INK if index else SOFT) for index, line in enumerate(markets._stat_lines(thing, narrow=True)[1:4]))
        options.append(cards.Card(icon, thing.tint, parts[2], lines, f"level {parts[3]}"))
    picked = pick_card("Take one from the wall", options, _ground(trip), ink=ink, words=[[("The others belong to somebody. So does this one, but still.", INK, True)]], keys=(("← →", "look"), ("Enter", "take it"), (_esc(), "later")))
    if picked is None:
        return
    found = trip.unhook(api.player, picked)
    warning = keep(trip)
    tell(visit.room, "Armoury", "It fits as if it had waited for you.", [f"Found: {found}", *([warning] if warning else [])], ink=ink, cue="scene_chest")


def bow(trip, visit, name):
    """Bow to one of three statues."""
    looks = {"strong": ("⚔", (255, 150, 130), "The Strong One"), "whole": ("♥", (150, 232, 170), "The Gentle One"), "bright": ("★", (255, 214, 110), "The Clever One"),
             "thirsty": ("✚", (150, 220, 255), "The Thirsty One"), "odd": ("✦", (214, 170, 255), "The Odd One")}
    options = [cards.Card(looks[key][0], looks[key][1], looks[key][2], ((rules.STATUES[key], INK),), "bow") for key in trip.statues()]
    ink = scene.INKS["reward"]
    picked = pick_card("Three statues", options, _ground(trip), ink=ink, words=[[("Bow to one of them. The other two will pretend not to care.", INK, True)]], keys=(("← →", "look"), ("Enter", "bow"), (_esc(), "later")))
    if picked is None:
        return
    notes = trip.bow(api.player, picked)
    warning = keep(trip)
    tell(visit.room, "Three statues", "It bows back. Dust falls from its neck.", notes + ([warning] if warning else []), ink=ink)


def chest(trip, visit, name):
    index = int(name == "other")
    notes, bit = trip.open_chest(api.player, index)
    _cue("cave_bite" if bit else "scene_chest")
    warning = keep(trip)
    api.game.cave_opened = trip.cell, trip.depth, index
    if notes or bit:
        words = "The chest bites you. Then it coughs politely, and opens." if bit else "The lid creaks. The other chest locks itself, a little offended."
        room = {**visit.room, "opened": index, "event": ""}
        tell(room, "Treasure", words, notes + ([warning] if warning else []), ink=scene.INKS["reward"], cue="scene_coins" if notes and "gold" in notes[0] else "cave_result")


def whisper(trip, visit, name):
    offers = trip.deal_offers()
    picked = pick_card("A tempting offer", [cards.deal_card(DEALS[deal]) for deal in offers], _ground(trip), ink=scene.INKS["corrupted"],
                       words=[[("Both sides of a deal last for the whole trip. You may also just leave.", INK, True)]], keys=(("← →", "look"), ("Enter", "agree"), (_esc(), "walk away")))
    if picked is None:
        return
    deal, before = DEALS[offers[picked]], set(trip.ranks)
    trip.accept(deal.key)
    warning = keep(trip)
    new = [f"New buff: {CARDS[found].name}" for found in trip.ranks if found not in before]
    tell(visit.room, deal.name, "“A pleasure,” says nobody.", [deal.gain, "Price: " + deal.price, *new, *([warning] if warning else [])], ink=scene.INKS["corrupted"], cue="cave_deal")


def respite(trip, visit, name):
    percent = trip.comfort(api.player)
    options = [cards.Card("♥", (150, 232, 170), "Rest", ((f"Restore {percent}% health. Cures poison, too.", INK),), f"health {round(trip.health * 100)}%"),
               cards.Card("▲", (255, 208, 112), "Practice", (("Raise one of your buffs by one level.", INK),), f"{len(trip.upgradable())} could improve")]
    while True:
        picked = pick_card("Take a rest", options, _ground(trip), ink=scene.INKS["respite"], words=[[("There is time for one of these.", INK, True)]],
                           keys=(("← →", "look"), ("Enter", "choose"), (_esc(), "later")), first=int(trip.health > .85 and bool(trip.upgradable())),
                           refused=lambda index: "You have no buff to improve." if index and not trip.upgradable() else "You are already as healthy as can be." if not index and trip.health >= 1 and not trip.poison else "")
        if picked is None:
            return
        if picked:
            chosen = pick_buff("Practice", trip, usable=trip.upgradable(), verb="improve")
            if chosen is None:
                continue
            trip.upgrade(chosen)
            trip.finish_room()
            notes, words = [f"{trip.called(chosen)}: {BUFFS[chosen].words(trip.ranks[chosen])}"], "You practise until the shadows clap."
        else:
            notes, words = [f"+{trip.rest(api.player)}% health"], "You sleep for a while. Something covers you with moss. It means well."
        warning = keep(trip)
        tell(visit.room, "Camp", words, notes + ([warning] if warning else []), ink=scene.INKS["respite"], cue="duel_heal" if not picked else "cave_forge")
        return


def forge(trip, visit, name):
    ink = scene.INKS["forge"]
    options = [cards.Card("▲", (255, 208, 112), "Improve", (("Raise one buff by one level.", INK),), f"{len(trip.upgradable())} could improve"),
               cards.Card("✹", (255, 156, 92), "Melt", (("Melt two buffs into a rarer one.", INK),), f"you have {len(trip.loose)}")]
    while True:
        picked = pick_card("Troll forge", options, _ground(trip), ink=ink, words=[[("The fire lasts for one piece of work.", INK, True)]], keys=(("← →", "look"), ("Enter", "choose"), (_esc(), "later")),
                           refused=lambda index: "You need two buffs for that." if index and len(trip.loose) < 2 else "You have no buff to improve." if not index and not trip.upgradable() else "")
        if picked is None:
            return
        if picked:
            fire = []
            while len(fire) < 2:
                chosen = pick_buff("Melt two buffs", trip, usable=set(trip.loose), marked=fire, verb="into the fire", words=[[(f"{2 - len(fire)} more. They will be gone.", SOFT)]])
                if chosen is None:
                    break
                fire.append(chosen)
                _cue("cave_forge", 1.1)
            if len(fire) < 2:
                continue
            gone = [BUFFS[old].name for old in fire]
            made = trip.melt(*fire)
            words, notes = f"{gone[0]} and {gone[1]} become one.", [f"New buff: {trip.called(made)}  ·  {RARITIES[BUFFS[made].rarity]}", BUFFS[made].words(trip.ranks[made])]
        else:
            chosen = pick_buff("Improve a buff", trip, usable=trip.upgradable(), verb="improve")
            if chosen is None:
                continue
            trip.upgrade(chosen)
            words, notes = "Three good hits, and it fits better.", [f"{trip.called(chosen)}: {BUFFS[chosen].words(trip.ranks[chosen])}"]
        trip.finish_room()
        warning = keep(trip)
        tell(visit.room, "Troll forge", words, notes + ([warning] if warning else []), ink=ink, cue="cave_forge")
        return


def _question(trip, visit, event, title, ink):
    """Ask what the hero does. Returns the chosen answer or None for leaving."""
    options = [(option.label, option.hint + (f" ({trip.price(option.price):,} gold)" if option.price else "")) for option in event.options]
    return ask(title, event.story, options, ink=ink, room={**visit.room, "event": event.key}, refused=[trip.refusal(option) for option in event.options], leave=True,
               keys=(("↑ ↓", "choose"), ("Enter", "answer"), (_esc(), "not now")))


def ask(title, story, options, *, ink, keys, room=None, picture=None, refused=(), leave=False):
    """Tell a short story and offer answers as (label, hint). Returns the chosen one, or None for leaving.

    picture(clock) paints the scene of anything that does not happen in a cave room.
    """
    look, stops, chosen, shown = _Look(), _stops(), 0, None
    length = sum(map(len, story))
    while True:
        told = min(1.0, look.since() * 85 / length)
        if told < 1 or look.stage.due() or shown != chosen:
            clock = look.clock()
            look.stage.show(cards.event_canvas(room, title, story, options, chosen, clock, stops, ink=ink, refused=refused, told=told, keys=keys, picture=picture(clock) if picture else None))
            shown = chosen
        event = look.read(told < 1)
        answer = None
        if isinstance(event, dict):
            target = cards.event_target(event, len(options)) if told >= 1 else None
            if _clicked(event) and told < 1:
                look.began -= 99
            if target is not None:
                if target != chosen:
                    chosen = target
                    _cue("scene_hop", .94 + .05 * chosen)
                if _clicked(event):
                    answer = chosen
        elif event != "TIMEOUT" and isinstance(event, str):
            if leave and _back(event):
                return None
            if told < 1:
                look.began -= 99
            elif event in ("up", "down", "left", "right"):
                chosen = (chosen + (1 if event in ("down", "right") else -1)) % len(options)
                _cue("scene_hop", .94 + .05 * chosen)
            elif event in ("enter", "space", " "):
                answer = chosen
            elif len(event) == 1 and "1" <= event <= str(len(options)):
                chosen = answer = int(event) - 1
        if answer is not None:
            if refused and refused[answer]:
                _cue("scene_refuse")
                continue
            return answer


def _answered(trip, visit, event, ink):
    while event is not None:
        picked = _question(trip, visit, event, event.title, ink)
        if picked is None:
            # The second page of the contract has been paid for, so it has to be answered.
            if event.hidden:
                continue
            return
        shown = {**visit.room, "event": event.key}
        words, notes, page = trip.answer(api.player, event, picked)
        warning = keep(trip) if not page else ""
        bad = any(note.startswith(("−", "Poison", "Gone")) for note in notes) and not any(note.startswith(("+", "New", "Found", "All")) for note in notes)
        cue = "cave_splash" if event is WELL else "cave_oops" if bad else "scene_coins" if any("gold" in note and note.startswith("+") for note in notes) else "cave_result"
        tell(shown, event.title, words, notes + ([warning] if warning else []), ink=ink, cue=cue)
        event = EVENTS[page] if page else None


def occurrence(trip, visit, name):
    _answered(trip, visit, EVENTS[visit.room["event"]], scene.INKS["event"])


def well(trip, visit, name):
    _answered(trip, visit, WELL, scene.INKS["well"])


def store(trip, visit, name):
    from Scripts.Screens import markets

    look, stops, chosen, note, bad, shown = _Look(), _stops(), 0, "", False, None
    goods = trip.store(api.player)
    warning = keep(trip)
    items = [vars(markets._shown(ware["what"][0], ware["what"][1])) if ware["kind"] == "gear" else None for ware in goods]
    keys = (("← →", "look"), ("Enter", "buy"), ("I", "your buffs"), (_esc(), "step back"))
    greeting = rules.random.Random(trip.seed + trip.depth).randrange(len(MOLE_SAYS))

    def lines():
        ware = goods[chosen]
        if note:
            last = [(note, BAD if bad else GOOD, True)]
        else:
            last = [(warning, BAD)] if warning else []
        if ware["sold"]:
            return [[("Sold.", MUTED, True)], [], last]
        if ware["kind"] == "buff":
            buff = BUFFS[ware["what"]]
            rank = min(BEST, trip.ranks.get(ware["what"], 0) + 1)
            return [[(buff.name + LEVELS[rank], TINTS[buff.rarity], True), (f"  ·  {RARITIES[buff.rarity]} buff", MUTED)], [(buff.words(rank), INK)], *(cards.card_words(ware["what"], trip.ranks) if not note else ()), last]
        if ware["kind"] == "gear":
            thing = SimpleNamespace(**items[chosen])
            stats = markets._stat_lines(thing)
            return [*stats[:3], last]
        words = {"potion": ("Healing potion", f"Restores {round(api.HEALING_POTION_HEAL_PERCENT * trip.potion_power)}% health, in a fight or outside."), "soup": ("Root soup", "Eaten here, and hot. Restores 30% health.")}[ware["kind"]]
        return [[(words[0], (255, 190, 170), True)], [(words[1], INK)], last]

    while True:
        moment = (chosen, note)
        if look.stage.due() or shown != moment:
            says = markets._says(MOLE_SAYS[greeting % len(MOLE_SAYS)])
            look.stage.show(cards.store_canvas(visit.room, goods, items, chosen, look.clock(), stops, says=says, lines=lines(), facts=visit.facts(), keys=keys))
            shown = moment
        event = look.read()
        buying = False
        if isinstance(event, dict):
            target = cards.store_target(event, len(goods))
            if target is None:
                continue
            if target != chosen:
                chosen, note = target, ""
                _cue("scene_hop", .94 + .02 * chosen)
            buying = _clicked(event)
        elif isinstance(event, str) and event != "TIMEOUT":
            if _back(event):
                break
            if event in ("left", "right", "up", "down"):
                chosen, note = (chosen + (1 if event in ("right", "down") else -1)) % len(goods), ""
                _cue("scene_hop", .94 + .02 * chosen)
            elif event == "i":
                pick_buff("Your buffs", trip)
                look.stage.reset()
                shown = None
            elif event in ("enter", "space", " "):
                buying = True
            elif len(event) == 1 and "1" <= event <= str(len(goods)):
                chosen, note = int(event) - 1, ""
        if not buying:
            continue
        refused = trip.buy(api.player, chosen)
        bad = refused is not None
        if refused:
            missing = goods[chosen]["price"] - trip.gold
            note = {"sold": "The mole only had one.", "gold": f"You need {missing:,} more gold.", "full": "You are not hungry. Your health is full."}[refused]
            _cue("scene_refuse")
            continue
        warning = keep(trip)
        measure(trip)
        greeting += 1
        note = {"buff": "It is yours for this trip.", "potion": "Into the pocket.", "soup": "It tastes of roots. Good ones.", "gear": "It goes home with you."}[goods[chosen]["kind"]]
        _cue("scene_coins")
    trip.finish_room()
    keep(trip)


PITCHES = (.75, .84, 1.0, 1.125, 1.335)


def melody(trip, visit, name):
    """Listen to the crystals and repeat what they rang."""
    look, stops, song = _Look(), _stops(), trip.melody()
    played, chosen, lit, dark, replays = 0, 2, None, 0.0, 1
    words = "Listen first."

    def show():
        ring = lit if time.monotonic() < dark else None
        keys = (("1–5", "ring a crystal"), ("← → Enter", "choose"), *((("R", "listen again, once"),) if replays else ()), (_esc(), "later"))
        look.stage.show(cards.crystal_canvas(visit.room, look.clock(), stops, lit=ring, chosen=chosen, words=words, done=played, needed=len(song), keys=keys))

    def ring(index, seconds=.45):
        nonlocal lit, dark
        lit, dark = index, time.monotonic() + seconds
        _cue("cave_crystal", PITCHES[index])

    def listen():
        nonlocal words
        words = "Listen."
        time_each = .62 / max(.1, api.animation_rate())
        for index in song:
            ring(index, time_each * .75)
            ends = time.monotonic() + time_each
            while time.monotonic() < ends:
                show()
                # Keys pressed while it plays are not answers yet.
                key(timeout=.03, mouse=_mouse())
        words = "Now you."

    listen()
    while True:
        show()
        event = key(timeout=.04, mouse=_mouse(), hover=True)
        event = event.lower() if isinstance(event, str) and event != "TIMEOUT" else event
        struck = None
        if isinstance(event, dict):
            target = cards.crystal_target(event)
            if target is not None:
                chosen = target
                if _clicked(event):
                    struck = target
        elif isinstance(event, str) and event != "TIMEOUT":
            if _back(event):
                return
            if event in ("left", "right"):
                chosen = (chosen + (1 if event == "right" else -1)) % 5
            elif event == "r" and replays:
                replays, played = 0, 0
                listen()
            elif event in ("enter", "space", " "):
                struck = chosen
            elif len(event) == 1 and "1" <= event <= "5":
                chosen = struck = int(event) - 1
        if struck is None:
            continue
        ring(struck)
        solved = struck == song[played]
        played += solved
        if solved and played < len(song):
            continue
        ends = time.monotonic() + .6
        words = "The vault opens!" if solved else "That was not the song."
        while time.monotonic() < ends:
            show()
            key(timeout=.03, mouse=_mouse())
        notes = trip.vault(api.player, solved)
        warning = keep(trip)
        told = "The crystals bow. Something rare lies in the vault." if solved else "The crystals look at each other. The vault stays shut. Nobody is angry, just disappointed."
        tell(visit.room, "Crystals", told, notes + ([warning] if warning else []), ink=scene.INKS["crystals"], cue="cave_result" if solved else "cave_oops")
        return


# ----------------------------------------------------------------- the end

def take_break(trip, visit):
    """Stay, come back later, or give up."""
    from Scripts.Screens.caves import caves

    options = [cards.Card("→", (150, 240, 170), "Continue", (("Back to the room you were in.", INK),), "the trip goes on"),
               cards.Card("⌂", (190, 220, 255), "Take a break", (("Go home for now. The trip is saved and waits for you.", INK),), "nothing is lost"),
               cards.Card("⚑", (255, 150, 140), "Give up", (("End the trip. Half of the gold and one random find stay here.", INK),), "your XP stays")]
    first, words = 0, [[("Everything is saved after every step.", INK, True)]]
    while True:
        picked = pick_card("Pause", options, _ground(trip), ink=(190, 220, 255), words=words, keys=(("← →", "look"), ("Enter", "choose"), (_esc(), "keep going")), first=first)
        if not picked:
            return
        if picked == 1:
            warning = keep(trip)
            if warning:
                words = [[("Could not save. Please try again.", BAD, True)]]
                continue
            cave_sounds(False)
            leave_caves()
            api.game.goto = caves
            return
        if first == 2:
            break
        first, words = 2, [[("Really give up? Choose it once more.", BAD, True)]]
    state = trip.gold, list(trip.gear)
    lost, find = trip.lose()
    notes = [f"−{lost:,} gold"] * bool(lost) + ([f"−{find[1][2]}"] if find else [])
    if not _bank(trip, visit.room, home=False):
        trip.gold, trip.gear = state
        return
    tell(visit.room, "Another time", "You climb out. The cave waves, or that was a bat.", notes + _haul(trip), ink=(190, 220, 255), cue="scene_depart")
    _finish()


def _haul(trip):
    found = [f"+{trip.gold:,} gold"] * bool(trip.gold) + [f"+{trip.gems} gem{'s' if trip.gems > 1 else ''}"] * bool(trip.gems)
    potions = trip.potions - trip.brought
    found += [f"+{potions} potion{'s' if potions > 1 else ''}"] * (potions > 0)
    names = [parts[2] for _, parts in trip.gear]
    if names:
        found.append("Finds: " + ", ".join(names[:3]) + (f" and {len(names) - 3} more" if len(names) > 3 else ""))
    return found


def _bank(trip, room, *, home):
    try:
        trip.bank(api.player, home=home)
        return True
    except OSError:
        tell(room, "Wait", "Could not save. Nothing was lost. Please try again.", cue="scene_refuse")
        return False


def _finish():
    from Scripts.Screens.caves import caves

    cave_sounds(False)
    leave_caves()
    api.game.goto = caves


def go_home(trip, room):
    record = (getattr(api.player, "feats", None) or {}).get("cave_deepest", 0)
    balance = api.player.money
    if not _bank(trip, room, home=True):
        return
    from Scripts.Screens.homecoming import Return, finds_of, welcome

    potions = trip.potions - trip.brought
    treasure = (*((("◆", "Gem" if trip.gems == 1 else "Gems", trip.gems, (150, 220, 255)),) if trip.gems else ()),
                *((("✚", "Potion" if potions == 1 else "Potions", potions, (150, 240, 170)),) if potions > 0 else ()))
    cave_sounds(False)
    welcome(Return(
        "Home again!", "Daylight. It is brighter than you remember.", 1 + bool(trip.beaten) + (trip.depth > trip.length or trip.length == 3 and bool(trip.beaten)),
        trip.gold, balance, treasure,
        (("▼", "Floor reached", str(trip.depth), scene.tone(scene.setting(trip))[3]), ("⚔", "Fights won", str(trip.fights), (255, 170, 150)), ("★", "Buffs collected", str(len(trip.ranks)), (190, 176, 255))),
        finds_of(trip.gear), f"New record: floor {trip.depth}!" if trip.depth > record else ""))
    _finish()
