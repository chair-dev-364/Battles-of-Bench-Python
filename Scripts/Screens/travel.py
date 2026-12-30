"""The watchtower map, new stations, the train ride and Evergreen City."""
import time

from Scripts import functions as game_api
from Scripts import railway, story
from Scripts.achievements import record_feat
from Scripts.console_input import key
from Scripts.Screens import city_scene as city
from Scripts.Screens import lookout_scene as lookout
from Scripts.Screens import ride_scene as ride
from Scripts.Screens import station_scene as station
from Scripts.Screens.canvas import Stage, play_frames
from Scripts.Settings.key_labels import settings_key_label

# Seconds T is held, the longest pause between two repeats of a held key, and how long the first may take.
HOLD, GAP, PATIENCE = .9, .3, 1.2
RELEASE = 2.0  # how long the teleport waits for T to be let go, in seconds
ARROWS = {"a": "left", "d": "right", "w": "up", "s": "down"}


def _cue(name, pitch=1.0):
    game_api.sound(name if pitch == 1 else f"{name} {pitch:.3f}", channel="sfx")


def _mouse():
    return getattr(game_api.setting, "mouse_controls", False)


def _clicked(event):
    return event.get("event") in ("down", "double") and event.get("button") == "left"


def _skip(wait):
    event = key(timeout=wait, mouse=_mouse())
    if isinstance(event, dict):
        return event.get("event") == "down" and event.get("button") == "left"
    return event != "TIMEOUT"


def _is_back(pressed):
    # A back key bound to the left arrow must not leave the map while looking around.
    return pressed not in ("left", "arrowleft") and pressed in ("b", "esc", "escape", "backspace", str(game_api.bind.back).lower())


def _is_confirm(pressed):
    return pressed not in ("left", "arrowleft") and pressed in ("enter", "return", "space", " ", str(game_api.bind.confirm).lower())


def _labels():
    confirm, back = str(game_api.bind.confirm).lower(), str(game_api.bind.back).lower()
    return {
        "confirm": "Enter" if confirm in ("enter", "return", "left", "arrowleft") else f"Enter/{settings_key_label(confirm)}",
        "back": "B" if back in ("left", "arrowleft") else settings_key_label(back),
    }


def _facts(index, here="Newfair"):
    """Short true details about a place on the map."""
    from Scripts.encounters import ROSTER

    place = lookout.PLACES[index]
    if place.name == here:
        return ("You are here",)
    if index == lookout.HOME:
        return ("The train home is waiting",)
    if index == lookout.CITY:
        return ("The evening express is waiting",)
    if railway.is_open(game_api.player, place.name):
        return OPEN_FACTS[place.name]
    style = next(row[5] for row in ROSTER if row[0] == place.foe)
    return (place.foe, style, f"Station ◈ {game_api.format_number(railway.price(game_api.player, place.name))}")


OPEN_FACTS = {"Goblin Woods": ("Goblin stalls", "New goods every day"), "Barrow Field": ("The barrow market", "Trade old for new"), "Troll Caves": ("New rooms on every trip", "Bosses carry gems"),
              "Orc Steppe": ("Ten waves, one camp", "Orcs pay in drumsticks"), "Black Keep": ("A duel at equal strength", "Vows raise the reward"),
              "Dragon Peak": ("A very quiet climb", "Everything makes noise"), "Elder Ruins": ("Six old machines", "Think first, then turn")}


def _entry(index, here="Newfair"):
    """What the last line of the map offers for a place."""
    if lookout.PLACES[index].name == here:
        return None
    return "train" if railway.is_open(game_api.player, lookout.PLACES[index].name) else "permit"


def _stops():
    from Scripts.player_colors import color_stops
    return color_stops(game_api.player)


class _Map:
    """What the watchtower currently shows."""

    def __init__(self, here="Newfair"):
        self.here = here
        self.stage, self.chosen, self.hovered, self.notice, self.cheerful = Stage(), lookout.HOME, None, "", False
        self.animated = game_api.animations_enabled()
        self.began = self.moved = time.monotonic()

    def clock(self):
        return time.monotonic() - self.began if self.animated else 2.0

    def look(self):
        moved = min(1.0, (time.monotonic() - self.moved) / .35) if self.animated else 1.0
        return {"moved": moved, "hovered": self.hovered, "notice": self.notice, "cheerful": self.cheerful, "mark": story.next_place(game_api.player), "facts": _facts(self.chosen, self.here), "here": self.here,
                "stations": railway.opened(game_api.player), "entry": _entry(self.chosen, self.here), **_labels()}

    def draw(self, opened=1.0):
        self.stage.show(lookout.lookout_canvas(self.chosen, self.clock(), opened=opened, **self.look()))

    def choose(self, index):
        if index == self.chosen:
            return
        steps = lookout.PLACES[index].x - lookout.PLACES[self.chosen].x
        self.chosen, self.notice, self.cheerful, self.moved = index, "", False, time.monotonic()
        # Places further east sound a little higher.
        self.stage.hurry()
        _cue("scene_hop", (.94 if steps < 0 else 1.0) + .12 * lookout.PLACES[index].x / 126)

    def read(self):
        return key(timeout=self.stage.pace(self.look()["moved"] < 1) if self.animated else None, mouse=_mouse(), hover=True)


def depart(name):
    """Leave a place for the map, where the train to anywhere else waits."""
    game_api.game.travel_from = name
    game_api.game.goto = travel_map


def _teleport(view):
    """Whether T was held long enough. Letting go early changes nothing."""
    began = last = time.monotonic()
    repeats, steps = 0, 0
    if getattr(game_api.setting, "confirmation_method", "Hold") != "Hold":
        return True
    while True:
        now = time.monotonic()
        part = min(1.0, (now - began) / HOLD)
        if now - last > (GAP if repeats else PATIENCE):
            view.cheerful, view.notice = False, "Hold T a little longer to teleport."
            return False
        if part >= 1 and repeats:
            return True
        if int(part * 5) > steps:
            steps = int(part * 5)
            _cue("scene_hop", .9 + .08 * steps)
        filled = round(part * 20)
        view.cheerful, view.notice = True, "━" * filled + "┈" * (20 - filled)
        view.draw()
        event = key(timeout=.03, mouse=False)
        if isinstance(event, str) and event != "TIMEOUT":
            if event.lower() != "t":
                view.notice = ""
                return False
            last, repeats = time.monotonic(), repeats + 1


def _let_go():
    """Swallow the repeats of a held T, so the place it leads to does not take them as its own keys."""
    began = last = time.monotonic()
    while last - began < RELEASE and time.monotonic() - last < GAP:
        if str(key(timeout=.03, mouse=False)).lower() == "t":
            last = time.monotonic()


def _vanish(view):
    """Gone from here in a blink, and there without a train."""
    view.notice = ""
    _cue("scene_opened", 1.2)
    if view.animated:
        def blink(part):
            view.stage.show(lookout.lookout_canvas(view.chosen, view.clock(), **view.look()).fade(1 - part, (226, 240, 255) if part < .5 else (12, 12, 17)))
        play_frames(.4 / max(.1, game_api.animation_rate()), blink)


def travel_map():
    game = game_api.game
    here, game.travel_from = getattr(game, "travel_from", None) or "Newfair", None
    view = _Map(here)
    _cue("scene_lookout")
    if view.animated:
        play_frames(.95 / max(.1, game_api.animation_rate()), view.draw, skip=_skip)
    while True:
        if view.stage.due(view.look()["moved"] < 1):
            view.draw()
        pressed = view.read()
        if isinstance(pressed, dict):
            spot = lookout.map_target(pressed, view.chosen, entry=_entry(view.chosen, here), here=here, **_labels())
            view.hovered = spot if isinstance(spot, int) else None
            if not _clicked(pressed):
                continue
            if spot == "back":
                pressed = "esc"
            elif spot == "teleport":
                pressed = "teleport"
            elif spot == "panel" or spot == view.chosen:
                pressed = "enter"
            else:
                if spot is not None:
                    view.choose(spot)
                continue
        if not isinstance(pressed, str) or pressed == "TIMEOUT":
            continue
        pressed = pressed.lower()
        direction = ARROWS.get(pressed, pressed)
        if direction in ("left", "right", "up", "down"):
            following = lookout.step_toward(view.chosen, direction)
            if following == view.chosen:
                _cue("scene_edge")
            view.choose(following)
        elif _is_back(pressed):
            _cue("scene_climb")
            game.goto = _arrival(here)
            return
        elif pressed in ("t", "teleport"):
            if _entry(view.chosen, here) != "train":
                _cue("scene_edge")
                view.cheerful, view.notice = False, "You are already here." if lookout.PLACES[view.chosen].name == here else "You can only teleport to a station that is open."
            elif pressed == "teleport" or _teleport(view):
                _vanish(view)
                if pressed == "t":
                    _let_go()
                    game.held_t = True
                game.goto = _arrival(lookout.PLACES[view.chosen].name)
                return
        elif _is_confirm(pressed):
            offer = _entry(view.chosen, here)
            if offer is None:
                _cue("scene_edge")
                view.cheerful, view.notice = False, "You are already here. No train runs for 0 meters."
            elif offer == "permit":
                _plan_station(view)
            elif _buy_ticket(view):
                record_feat(game_api.player, train_rides=1)
                game_api.player.save()
                name = lookout.PLACES[view.chosen].name
                ride_train(name, here)
                game.goto = _arrival(name)
                return


def _arrival(name):
    from Scripts.Screens.caves import caves
    from Scripts.Screens.keep import black_keep
    from Scripts.Screens.main_menu import mainmenu
    from Scripts.Screens.markets import barrow_field, goblin_woods
    from Scripts.Screens.peak import dragon_peak
    from Scripts.Screens.ruins import elder_ruins
    from Scripts.Screens.steppe import orc_steppe

    return {"Dragon Peak": dragon_peak, "Elder Ruins": elder_ruins, "Newfair": mainmenu, "Orc Steppe": orc_steppe, "Black Keep": black_keep, "Troll Caves": caves, "Goblin Woods": goblin_woods, "Barrow Field": barrow_field}.get(name, evergreen_city)


def _plan_station(view):
    """Offer the building permit. A signed one pays for the station and lays the track."""
    player, name = game_api.player, lookout.PLACES[view.chosen].name
    line, reason, friendly = railway.LINES[name], railway.refusal(player, name), railway.is_friendly(player, name)
    # What the permit says stays the same while it is stamped and slides away.
    words = dict(price=railway.price(player, name), usual=line.price if friendly else 0, reason=line.thanks if friendly else line.tip, gold=player.money, refused=reason, number=len(railway.opened(player)) + 1, money=game_api.format_number)

    def permit(chosen, clock, age, **look):
        return lookout.permit_canvas(chosen, clock, age, **words, **{**look, "stations": before, "entry": "permit", "facts": facts})

    before, facts = railway.opened(player), _facts(view.chosen, view.here)

    def pay():
        try:
            return railway.build(player, name) is None
        except OSError:
            view.cheerful, view.notice = False, "Could not save. Nothing was built and nothing was paid."
            return False

    if not _signed(view, permit, pay if reason is None else None):
        return
    view.moved = time.monotonic()
    if view.animated:
        _cue("scene_build")

        def lay_track(part):
            look = {**view.look(), "stations": before, "facts": ("Building the station",), "entry": None}
            view.stage.show(lookout.lookout_canvas(view.chosen, view.clock(), laying=(name, part), **look))
        play_frames(3.2 / max(.1, game_api.animation_rate()), lay_track, skip=_skip)
    _cue("scene_opened")
    view.cheerful, view.notice = True, "The station is open. The first train is waiting!"


def _buy_ticket(view):
    """Show the ticket. Returns True once it is stamped, or False to stay."""
    return _signed(view, lookout.ticket_canvas, lambda: True)


def _signed(view, paper, agree):
    """Lay a paper on the map until it is stamped (True) or put away (False). Without agree it can only be put away."""
    _cue("scene_ticket")
    opened, hovered = time.monotonic(), None
    name = str(getattr(game_api.player, "name", "") or "Traveller")

    def show(stamped=None):
        age = time.monotonic() - opened if view.animated else 9
        look = view.look()
        look["hovered"] = hovered
        view.stage.show(paper(view.chosen, view.clock(), age, stamped=stamped, name=name, **look))

    while True:
        show()
        pressed = view.read()
        if isinstance(pressed, dict):
            hovered = lookout.ticket_target(pressed)
            if not _clicked(pressed):
                continue
            pressed = {"go": "enter", "stay": "esc"}.get(hovered)
        if not isinstance(pressed, str) or pressed == "TIMEOUT":
            continue
        pressed = pressed.lower()
        if _is_back(pressed):
            _cue("scene_edge")
            return False
        if _is_confirm(pressed):
            if agree is None:
                _cue("scene_refuse")
                continue
            if not agree():
                _cue("scene_refuse")
                return False
            _cue("scene_stamp")
            if view.animated:
                play_frames(.9 / max(.1, game_api.animation_rate()), lambda part: show(part * .9), skip=_skip)
            return True


def _board_train(stage, stops, goal, origin):
    """Watch the express roll in and get on. Returns whether it was heard leaving."""
    waiting, began = station.cues(), time.monotonic()

    def draw(part):
        t = part * station.SECONDS
        while waiting and t >= waiting[0][0]:
            _cue(*waiting.pop(0)[1:])
        stage.show(station.station_canvas(t, time.monotonic() - began, stops, goal, origin))

    play_frames(station.SECONDS / max(.1, game_api.animation_rate()), draw, skip=_skip)
    return not waiting


def ride_train(goal="Evergreen City", origin="Newfair"):
    """Board at one station, then ride to another. Any key skips the platform, and another naps until the train arrives."""
    if not game_api.animations_enabled():
        _cue("scene_arrive")
        return
    stage, stops = Stage(), _stops()
    left = _board_train(stage, stops, goal, origin)
    begin, end = railway.stop(origin), railway.stop(goal)
    tone = next(place.ink for place in lookout.PLACES if place.name == goal)
    waiting, began = ride.cues(end, begin)[int(left):], time.monotonic()

    def draw(part):
        while waiting and part >= waiting[0][0]:
            _cue(*waiting.pop(0)[1:])
        stage.show(ride.ride_canvas(part, time.monotonic() - began, stops, end=end, goal=goal, tone=tone, begin=begin, origin=origin))

    if play_frames(ride.seconds(end, begin) / max(.1, game_api.animation_rate()), draw, skip=_skip):
        # The brakes are heard even after a nap, unless they already were.
        if any(name == "scene_arrive" for _, name, _ in waiting):
            _cue("scene_arrive")


def evergreen_city():
    from Scripts.Screens.class_screen import skillie_hq
    from Scripts.Screens.shops import bighard_tech, fragment_corp

    game = game_api.game
    animated, began = game_api.animations_enabled(), time.monotonic()
    stage, stops, back = Stage(), _stops(), _labels()["back"]
    # Coming out of a building keeps the city as it was.
    chosen, game.city_from = getattr(game, "city_from", None), None
    if chosen is None:
        game_api.sound("CROSSFADE night_3 0.9")
        _cue("scene_city")
    returning = chosen is not None

    def draw(appear=1.0):
        clock = time.monotonic() - began if animated else 3.0
        stage.show(city.city_canvas(clock, chosen=chosen, appear=appear, stops=stops, back=back))

    if animated:
        play_frames((.35 if returning else .7) / max(.1, game_api.animation_rate()), draw, skip=_skip)
    while True:
        if stage.due():
            draw()
        pressed = key(timeout=stage.pace() if animated else None, mouse=_mouse(), hover=True)
        if isinstance(pressed, dict):
            spot = city.city_target(pressed)
            if isinstance(spot, int) and spot != chosen:
                chosen = spot
                _cue("scene_hop", (1.0, .92, 1.1)[spot])
                stage.hurry()
            if not _clicked(pressed) or spot is None:
                continue
            pressed = "esc" if spot == "back" else str(spot + 1)
        if not isinstance(pressed, str) or pressed == "TIMEOUT":
            continue
        pressed = pressed.lower()
        if _is_back(pressed):
            _cue("scene_climb")
            game_api.sound(f"CROSSFADE {getattr(game, 'house_music', 'night_3')} 0.8")
            depart("Evergreen City")
            return
        if pressed in ("left", "right"):
            step = -1 if pressed == "left" else 1
            chosen = max(0, min(2, (chosen + step) if chosen is not None else 1 + step // 2))
            _cue("scene_hop", (1.0, .92, 1.1)[chosen])
            stage.hurry()
            continue
        if _is_confirm(pressed) and chosen is not None:
            pressed = str(chosen + 1)
        if pressed in ("1", "2", "3"):
            chosen = int(pressed) - 1
            _cue("scene_door", (1.0, .92, 1.1)[chosen])
            game.goto = (fragment_corp, skillie_hq, bighard_tech)[chosen]
            return
