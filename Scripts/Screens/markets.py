"""Visiting the goblin market and the barrow market."""
from textwrap import wrap
import time
from types import SimpleNamespace

from Scripts import functions as api
from Scripts import daily, wares
from Scripts.console_input import key
from Scripts.Screens import barrow_scene as barrow, woods_scene as woods
from Scripts.Screens.canvas import GOLD, INK, MUTED, Stage, play_frames
from Scripts.Screens.rooms import Replay, explore

GOOD, BAD, SOFT, WHITE = (150, 232, 170), (255, 150, 150), (204, 208, 220), (255, 255, 255)
GREETING = "Nothing here is stolen! Look around."
GOODBYE = "Leaving? Check your shoes on the way out."
SOLD = "Sold! To you. Do you not remember?"
THANKS = ("No refunds. We do not know that word.", "A pleasure! Do not wear it near its owner.", "Good choice. It was my cousin's. It was!",
          "Wrapped it in a letter for you. Not your letter.")
KEEPER = ("Good evening. What may I look after for you?", "Take your time. Everybody here does.")
UNDER = "I could not say what it is. I am bound by politeness."
AGREED = ("A pleasure. It will be well looked after.", "Thank you. I shall dust it on Sundays.", "Splendid. The previous owner would nod, if they could.")


def _says(text):
    return wrap(text, 28)


def _keys():
    from Scripts.Screens.travel import _labels
    from Scripts.Settings.key_labels import settings_key_label

    back = settings_key_label(api.bind.back)
    return dict(keys=_labels()["confirm"], back="Esc" if api.bind.back == "esc" else f"{back}/Esc")


def _tint(rarity):
    from Scripts.Screens.inventory_screen import INVENTORY_RARITY_STYLES
    return INVENTORY_RARITY_STYLES.get(wares.SIMILAR.get(rarity, rarity) if rarity not in INVENTORY_RARITY_STYLES else rarity, (None, INK))[1]


def _worn(category):
    """The item worn now, or None."""
    number = str(api.read(api.inv_active_path(category), default="none")).strip()
    try:
        return api.read_inventory_item(int(number), category) if number.isdigit() else None
    except (OSError, ValueError, TypeError, IndexError):
        return None


def _power(item, category):
    return api.get_actual_atk(item) if category == "Weapons" else api.get_actual_defense(item)


def _amount(value):
    return api.format_number(round(value) if abs(value) >= 100 or float(value).is_integer() else round(value, 1))


def _value(item, category):
    return [(f"{'ATK' if category == 'Weapons' else 'DEF'} ", MUTED), (_amount(_power(item, category)), WHITE, True)]


def _compared(item, category, worn):
    """How much stronger or weaker an item is than the one that is worn."""
    if worn is None:
        return []
    change = float(_power(item, category)) - float(_power(worn, category))
    if abs(change) < .05:
        return [("  same as yours", MUTED)]
    return [(f"  {'▲' if change > 0 else '▼'} {_amount(abs(change))} {'more' if change > 0 else 'less'} than yours", GOOD if change > 0 else BAD)]


def _critical(item, category):
    return [("  ·  crit DMG ", MUTED), (f"{api.weapon_crit_damage(item):g}%", WHITE)] if category == "Weapons" else []


def _effect(item):
    from Scripts.encounters import TRAIT_DESCRIPTIONS

    ability = str(getattr(item, "ability", "") or "")
    return TRAIT_DESCRIPTIONS.get(ability, "" if ability.lower() == "none" else ability)


def _shown(category, parts, **more):
    item = wares.item_of(category, parts)
    return SimpleNamespace(category=category, item=item, tint=_tint(parts[1]), covered=False, name=parts[2], **more)


def _pressed(wait):
    event = key(timeout=wait, mouse=getattr(api.setting, "mouse_controls", False))
    if isinstance(event, dict):
        return event.get("event") == "down" and event.get("button") == "left"
    return isinstance(event, str) and event != "TIMEOUT"


def _play(length, moment, cues, stage, read, target, name=None):
    """Show something once, with its sounds. The end stays in view until the player goes on."""
    from Scripts.Screens.travel import _cue

    animated, cues = api.animations_enabled(), list(cues)

    def step(part):
        while cues and part * length >= cues[0][0]:
            _cue(*cues.pop(0)[1:])
        moment(part * length)

    if animated:
        play_frames(length / max(.1, api.animation_rate()), step, skip=_pressed, fps=30)
    if cues:
        # The last sound says how it ended, also after skipping.
        _cue(*cues[-1][1:])
    read.linger(lambda: moment(length + 9), stage.pace, target, name, animated=animated, mouse=getattr(api.setting, "mouse_controls", False))


def _home(name):
    """Look at the map, to choose where the train goes from here."""
    from Scripts.Screens.travel import depart

    depart(name)


def goblin_woods():
    from Scripts.player_colors import color_stops
    from Scripts.Screens.talk_scene import tell
    from Scripts.Screens.travel import _cue

    player = api.player
    player.load()
    _cue("scene_woods")
    tell("Goblin Woods")
    day, animated = wares.today(), api.animations_enabled()
    goods = []

    def restock():
        goods[:] = [_shown(ware.category, ware.parts, slot=ware.slot, price=ware.price, odd=ware.odd, sold=ware.sold, story=ware.parts[8 if ware.category == "Weapons" else 5])
                    for ware in wares.stock(player, day)]

    restock()
    worn = {category: _worn(category) for category in wares.CATEGORIES}
    look = dict(stops=color_stops(player), wares=goods, number=api.format_number, **_keys())
    seen, stage, began, notice = {"name": None}, Stage(), time.monotonic(), ""
    read, target = Replay(key), lambda event: woods.woods_target(event, goods, api.format_number)

    def dress(name, walk):
        ware = None if name == "back" else goods[int(name) - 1]
        look.update(chosen=name, hero=walk.place, left=walk.left, walking=walk.walking, title=(), detail=(), verb="buy",
                    money=[("◈ Gold ", GOLD), (api.format_number(player.money), WHITE, True)])
        if ware is None:
            look.update(says=_says(GOODBYE if seen["name"] else GREETING), verb="go home", title=[("Back to the platform.", INK, True)])
        elif ware.sold:
            look.update(says=_says(SOLD), title=[("An empty spot.", INK, True)])
        else:
            item = ware.item
            look.update(says=_says(ware.story), title=[(ware.name, ware.tint, True), (f"  ·  level {item.level}  ·  ", MUTED), *_value(item, ware.category),
                                                       *_critical(item, ware.category), *_compared(item, ware.category, worn[ware.category])],
                        detail=[(_effect(item), GOLD if ware.odd else SOFT)])
            left = player.money - ware.price
            look["money"] = [("◈ Price ", GOLD), (api.format_number(ware.price), WHITE, True),
                             (f"  ·  {api.format_number(abs(left))} {'left' if left >= 0 else 'short'}", MUTED if left >= 0 else BAD)]
        look["fresh"] = wares.deliveries(player, day)
        if notice:
            look["detail"] = [(notice, BAD, True)]

    def draw(state, clock):
        nonlocal notice
        if state["chosen"] != seen["name"]:
            notice = ""
        dress(state["chosen"], state["walk"])
        seen.update(name=state["chosen"], walk=state["walk"])
        return woods.woods_canvas(look, clock)

    def arrive(name):
        nonlocal notice
        if name == "back":
            return False
        if name == "r":
            try:
                fetched = wares.fetch(player, day)
            except OSError:
                fetched, notice = False, "Could not save. The goods stay as they are."
            else:
                notice = "" if fetched else "The goblins are out of breath. New goods arrive at midnight."
            _cue("scene_stall" if fetched else "scene_refuse")
            restock()
            return True
        if seen["name"] != name:
            # A number key goes there first, so nothing is bought unseen.
            return True
        ware, walk = goods[int(name) - 1], seen["walk"]
        if ware.sold:
            _cue("scene_edge")
            return True
        try:
            refused = wares.buy(player, ware.slot, day)
        except OSError:
            notice = "Could not save. Nothing was bought and nothing was paid."
            _cue("scene_refuse")
            return True
        if refused:
            notice = f"You need {api.format_number(ware.price - player.money)} more gold."
            api.sound("payment_failed", channel="sfx")
            return True
        spot = next(spot for spot in woods.SPOTS if spot.name == name)
        walk.place, walk.left, walk.walking = spot.stand, spot.left, False
        dress(name, walk)
        look.update(says=_says(THANKS[(day + ware.slot) % len(THANKS)]), detail=[("It is in your storeroom.", SOFT)],
                    money=[("◈ Gold ", GOLD), (api.format_number(player.money), WHITE, True)])
        stage.reset()
        _play(woods.RECEIPT, lambda t: stage.show(woods.woods_canvas(look, time.monotonic() - began if animated else 0.0, ware, t)),
              ((0, "scene_coins"), (.95, "scene_stall")), stage, read, target, name)
        restock()
        return True

    explore(read, draw, woods.SPOTS, target, start="back", first="1", extra=("r",), arrive=arrive)
    _home("Goblin Woods")


def _stat_lines(thing, narrow=False):
    """Name, level and value, bonus and effect. narrow keeps the bonus on its own line."""
    item, category = thing.item, thing.category
    lines = [[(thing.name, thing.tint, True)], [(f"level {item.level}  ·  ", MUTED), *_value(item, category), *_critical(item, category)]]
    if category == "Weapons" and str(item.substat or "None") != "None":
        bonus = f"{item.substat} {item.substat_value}"
        if narrow:
            lines.append([(bonus, MUTED)])
        else:
            lines[1].append((f"  ·  {bonus}", MUTED))
    effect = wrap(_effect(item), 44 if narrow else 90)
    return lines + [[(line, SOFT)] for line in effect[:2]]


class _Trader:
    """What lies on the stone table."""

    def __init__(self):
        from Scripts.player_colors import color_stops

        self.player, self.day, self.animated = api.player, wares.today(), api.animations_enabled()
        self.stage, self.began, self.hello, self.read = Stage(), time.monotonic(), 0, Replay(key)
        self.mode, self.category, self.places, self.focus, self.notice = "pick", "Weapons", dict.fromkeys(wares.CATEGORIES, 0), 1, ""
        self.look = dict(stops=color_stops(self.player), cloth=False, **_keys())
        self.held = {category: wares.holdings(self.player, category) for category in wares.CATEGORIES}
        self.offers = []

    @property
    def given(self):
        held = self.held[self.category]
        return held[self.places[self.category]] if held else None

    def dress(self):
        look, held, given = self.look, self.held[self.category], self.given
        look.update(category=self.category, focus=2, lines=((),) * 4, says=())
        if self.mode == "pick":
            place = self.places[self.category]
            look["things"] = [_shown(self.category, held[index].parts) if 0 <= index < len(held) else None for index in range(place - 2, place + 3)]
            look["says"] = _says(KEEPER[self.hello % len(KEEPER)])
            if given is None:
                look["lines"] = ([("Nothing of this kind in your storeroom.", INK, True)],)
                return
            lines = _stat_lines(look["things"][2])
            count = [(f"{place + 1} of {len(held)}", MUTED)]
            reason = self.notice or given.reason
            look["lines"] = (*lines[:2], [(reason, BAD, True)] if reason else lines[2] if len(lines) > 2 else (), count)
        elif self.mode == "offers":
            things = [_shown(self.category, given.parts)] + [_shown(self.category, ware.parts) for ware in self.offers]
            things[4].covered, things[4].tint = True, (190, 140, 220)
            look.update(things=things, focus=self.focus)
            if self.focus == 4:
                left = wares.cloths(self.player, self.day)
                look.update(says=_says(UNDER), lines=(
                    [("Something under a cloth", (222, 184, 246), True)], [("Usually just as good. Sometimes better, sometimes worse.", SOFT)],
                    [(f"Covered trades left today: {left} of {daily.CHARGES}.", MUTED)] if left else [("No covered trades left. Come back tomorrow.", BAD, True)]))
            else:
                ware = self.offers[self.focus - 1]
                look.update(says=_says(ware.parts[8 if self.category == "Weapons" else 5]), lines=tuple(_stat_lines(things[self.focus])))
            if self.notice:
                look["lines"] = (*look["lines"][:2], [(self.notice, BAD, True)])
        else:
            mine, other = _shown(self.category, given.parts), _shown(self.category, self.offers[self.focus - 1].parts)
            hidden = self.focus == 4
            other.covered = hidden
            sides = _stat_lines(mine, True), [[("Something under a cloth", (222, 184, 246), True)], [("You will see it when it is yours.", SOFT)]] if hidden else _stat_lines(other, True)
            look.update(things=[mine, other], focus=1, sides=sides, cloth=hidden, says=_says("Shall we? There is no trading back."))

    def draw(self, t=0.0, mode=None):
        clock = time.monotonic() - self.began if self.animated else 0.0
        self.stage.show(barrow.barrow_canvas(mode or self.mode, self.look, clock, t))

    def move(self, direction):
        from Scripts.Screens.travel import _cue

        self.notice = ""
        if self.mode == "pick":
            if direction in ("up", "down"):
                names = wares.CATEGORIES
                self.category = names[(names.index(self.category) + (1 if direction == "down" else -1)) % len(names)]
            elif self.held[self.category]:
                step = 1 if direction == "right" else -1
                self.places[self.category] = (self.places[self.category] + step) % len(self.held[self.category])
        elif self.mode == "offers":
            self.focus = (self.focus - 1 + (1 if direction in ("right", "down") else -1)) % 4 + 1
        else:
            return
        _cue("scene_hop", .94 + .03 * self.focus)

    def confirm(self):
        from Scripts.Screens.travel import _cue

        if self.mode == "pick":
            if self.given is None or self.given.reason:
                _cue("scene_refuse")
                return
            self.offers, self.mode, self.focus = wares.offers(self.player, self.given, self.day), "offers", 1
            _cue("scene_shelve")
        elif self.mode == "offers":
            if self.focus == 4 and not wares.cloths(self.player, self.day):
                _cue("scene_refuse")
                return
            self.mode = "ask"
            _cue("scene_page")
        else:
            self.trade()

    def trade(self):
        from Scripts.Screens.travel import _cue

        given, covered = self.given, self.focus == 4
        self.dress()
        try:
            result = wares.trade(self.player, self.category, given.number, self.focus - 1, given.parts, self.day)
        except OSError:
            result = "Could not save. You keep your item."
        if isinstance(result, str):
            self.mode, self.notice = "offers", result
            _cue("scene_refuse")
            return
        got = _shown(self.category, result.parts)
        change = wares.ORDER.index(result.rarity) - wares.ORDER.index(wares.SIMILAR.get(given.parts[1], given.parts[1])) if covered and result.rarity in wares.ORDER else 0
        words = "Oh. A better one. How lovely for you." if change > 0 else "Ah. A little plainer. It has a good heart." if change < 0 else AGREED[self.hello % len(AGREED)]
        self.look.update(things=[_shown(self.category, given.parts), got], lines=tuple(_stat_lines(got)), says=_says(words))
        cues = ((0, "scene_cloth") if covered else (0, "scene_slide"), (.45, "scene_slide", .9), (1.15, "scene_bell"))
        _play(barrow.SWAP, lambda t: self.draw(t, "done"), cues, self.stage, self.read, lambda event: None)
        self.held[self.category] = wares.holdings(self.player, self.category)
        self.mode, self.focus, self.hello = "pick", 1, self.hello + 1

    def back(self):
        """One step back. Returns whether that leaves the market."""
        from Scripts.Screens.travel import _cue

        if self.mode == "pick":
            return True
        self.mode, self.notice = {"offers": "pick", "ask": "offers"}[self.mode], ""
        _cue("scene_edge")
        return False

    def point(self, event):
        """The mouse chooses what it touches; a click on the chosen thing opens it."""
        clicked = event.get("event") in ("down", "double") and event.get("button") == "left"
        target = barrow.barrow_target(event, self.mode)
        if event.get("event") == "wheel":
            self.move("left" if event.get("delta", 0) > 0 else "right")
        elif target is None:
            pass
        elif isinstance(target, str):
            if clicked and target != self.category:
                self.move("down" if (wares.CATEGORIES.index(target) - wares.CATEGORIES.index(self.category)) % 3 == 1 else "up")
        elif self.mode == "pick":
            if clicked and target == 2:
                self.confirm()
            elif clicked and self.look["things"][target] is not None:
                for _ in range(abs(target - 2)):
                    self.move("right" if target > 2 else "left")
        elif self.mode == "offers" and target > 0:
            if target != self.focus:
                self.focus = target - 1 or 4
                self.move("right")
            elif clicked:
                self.confirm()
        elif self.mode == "ask" and clicked:
            self.confirm() if target == 1 else self.back()


def barrow_field():
    from Scripts.Screens.talk_scene import tell
    from Scripts.Screens.travel import ARROWS, _cue, _is_back, _is_confirm

    api.player.load()
    _cue("scene_barrow")
    tell("Barrow Field")
    trader, fresh = _Trader(), True
    while True:
        if fresh:
            trader.dress()
        if fresh or trader.stage.due():
            trader.draw()
        event = trader.read(timeout=trader.stage.pace() if trader.animated else None, mouse=getattr(api.setting, "mouse_controls", False), hover=True)
        fresh = event != "TIMEOUT"
        if isinstance(event, dict):
            trader.point(event)
            continue
        if not isinstance(event, str) or event == "TIMEOUT":
            continue
        event = event.lower()
        direction = ARROWS.get(event, event)
        if direction in ("left", "right", "up", "down"):
            trader.move(direction)
        elif _is_back(event):
            if trader.back():
                _home("Barrow Field")
                return
        elif _is_confirm(event):
            trader.confirm()
