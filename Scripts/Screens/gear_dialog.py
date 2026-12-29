"""The live upgrade, refinement and salvage panel beside the gear list."""
from contextlib import redirect_stdout
from copy import copy
import io
import random
import re
import time

from Scripts import awakening, functions as game
from Scripts.console_input import key
from Scripts.Screens import gear_scene as scene
from Scripts.Screens.armoury import armoury, armoury_walls
from Scripts.Screens.canvas import GOLD, MINT, ROSE, Canvas, Stage, ease_both, mix, play_frames, read_text, span
from Scripts.Screens.level_slider import Slide
from Scripts.Screens.living import pictured
from Scripts.Settings.key_labels import settings_key_label

_CODES = re.compile(r"\x1b\[[0-9;]*m")
RELEASED = .55
GESTURES = {"Single-tap": "Press", "Double-tap": "Press twice", "Hold": "Hold"}


def _cue(name, pitch=1.0):
    game.sound(name if pitch == 1 else f"{name} {pitch:.3f}", channel="sfx")


def _clicked(event):
    return event.get("event") == "down" and event.get("button") == "left"


def _skip_once_released():
    """Skip on a new key or click. The key still held to confirm does not count."""
    heard = time.monotonic()
    free = False

    def skip(wait):
        nonlocal heard, free
        event = key(timeout=wait, mouse=getattr(game.setting, "mouse_controls", False))
        now = time.monotonic()
        # Held keys repeat, so only a pause shows that the player let go.
        free = free or now - heard > RELEASED
        if isinstance(event, dict):
            return _clicked(event)
        if event == "TIMEOUT":
            return False
        heard = now
        return free
    return skip


class GearDialog:
    """Draws one open dialog and turns input into the keys its caller expects."""

    def __init__(self, items, selected, category, title="", told=None):
        # told describes the armoury behind the list, when there is one.
        self.told = told
        self.items, self.selected, self.category, self.title = items, selected, category, title
        self.stage = Stage()
        self.action, self.item, self.facts = "upgrade", None, {}
        self.hovered = None
        self.typed, self.slide = "", Slide(scene.TRACK)
        self.held = self.shown_held = 0.0
        self.gained, self.new = 1, 0
        self.effect, self.began, self.cues, self.previous = None, 0.0, [], None
        self.refresh()
        if told is None:
            self.stage.cover(7, 1, 35, 126)

    @property
    def animated(self):
        return game.animations_enabled()

    def refresh(self):
        """Redraw the gear list that stays visible on the right."""
        from Scripts.Screens.inventory_screen import draw_weapons_menu

        output = io.StringIO()
        with redirect_stdout(output):
            draw_weapons_menu(self.items, self.selected)
        self.list = read_text(output.getvalue()) if self.told is None else pictured(armoury, self.told, output.getvalue())
        self.room = None if self.told is None else armoury_walls(self.category, plain=True)

    def reopen(self):
        """Show the dialog again after another screen covered it."""
        self.refresh()
        if self.told is not None:
            self.stage.reset()
            return
        print(self.title, end="", flush=True)
        self.stage.cover(7, 1, 35, 126)

    def update(self, item, action, levels=1, message=""):
        from Scripts.Screens.inventory_screen import INVENTORY_RARITY_STYLES, inv_type_icon

        self.items[self.selected] = item = copy(item)
        item.icon = inv_type_icon(item) or "◆"
        message = _CODES.sub("", message).replace("🚫", "").strip()
        rarity = getattr(item, "rarity", None) or ("03" if self.category == "Fragments" else "08")
        confirm = game.bind.confirm.lower()
        tone = MINT if message.startswith("New substat") else GOLD if message.lower().startswith(("this item is already", "maximum")) else ROSE
        facts = {
            "category": self.category, "tint": INVENTORY_RARITY_STYLES.get(rarity, INVENTORY_RARITY_STYLES["08"])[1],
            "message": message, "tone": tone, "number": game.format_number,
            "confirm": "Enter" if confirm == "enter" else f"Enter/{settings_key_label(confirm)}", "back": settings_key_label(game.bind.back),
        }
        facts.update(getattr(self, "_" + action)(item, levels))
        self.action, self.item, self.facts = action, item, facts

    def _upgrade(self, item, levels):
        category, maximum = self.category, game.get_item_max_level(self.category)
        room = max(0, min(maximum, game.max_item_level_for_player(category, game.player.level)) - item.level)
        after = min(maximum, item.level + levels)
        values = [game.item_stat_preview(item, category, level) for level in (item.level, after)]
        fragments = category == "Fragments"
        if fragments:
            values = [game.format_fragment_stat(item.main_stat, value, signed=True) for value in values]
        else:
            values = [game.format_number(value) for value in values]
        wallet = game.player.dust if fragments else game.player.money
        return {
            "levels": levels, "room": room, "typed": self.typed, "best": game.max_affordable_upgrade_levels(item, category, room, wallet),
            "owned_substats": game.fragment_substat_labels(item, game.player.level) if fragments else (), "maximum": maximum, "before": values[0], "after": values[1],
            "stat": {"Weapons": "ATK", "Fragments": "Main stat"}.get(category, "DEF"),
            "substats": max(0, min(3, after // 5) - len(game.get_fragment_substats(item))) if fragments and levels else 0,
            "cost": game.item_upgrade_cost(item, category, levels) if levels else 0,
            "wallet": wallet,
        }

    def _refine(self, item, _levels):
        preview = game.weapon_refinement_preview(item)
        return {
            "stage": preview["current_stage"], "maximum": game.WEAPON_REFINEMENT_MAX, "cost": preview["dust_cost"], "wallet": game.player.dust,
            "gains": (("ATK", game.format_number(game.get_actual_atk(item)), game.format_number(preview["target_actual_atk"])),
                      self._crit_gain(item, preview["target_crit_damage"])),
            **self._awaken(item),
        }

    @staticmethod
    def _crit_gain(item, stored):
        before = game.weapon_crit_damage(item)
        after = game.weapon_crit_damage(item, stored=stored)
        return "Crit DMG", f"{game.compact_number(before)}%", f"{game.compact_number(after)}%"

    def _awaken(self, item):
        """What a finished weapon can still become."""
        effect = awakening.effect_of(item)
        if effect is not None:
            return {"awake": effect}
        if not awakening.ready(item):
            return {}
        rarity, atk, critical = awakening.after(item)
        player, number = game.player, game.format_number
        return {
            "awaken": {
                "rarity": awakening.NAMES[rarity], "waiting": bool(awakening.waiting(item)),
                "price": ((f"◆ {awakening.GEMS} gems", player.gems >= awakening.GEMS), (f"◈ {number(awakening.GOLD)} gold", player.money >= awakening.GOLD),
                          (f"✦ {number(awakening.DUST)} dust", player.dust >= awakening.DUST)),
            },
            "gains": (("ATK", number(game.get_actual_atk(item)), number(game.get_actual_atk(item, base_atk=atk))),
                      self._crit_gain(item, critical)),
        }

    def _delete(self, item, _levels):
        from Scripts.Screens.inventory_screen import ITEM_LABELS

        gold, dust = game.item_salvage_rewards(item, self.category)
        return {"gold": gold, "dust": dust, "label": ITEM_LABELS.get(self.category, "item"),
                "gesture": GESTURES[getattr(game.setting, "confirmation_method", "Hold")]}

    # ------------------------------------------------------------- effects

    def start(self, kind, gained, cues, new=0):
        """Begin a short effect. Input stays live while it plays.

        new counts the substats that an upgrade has just added to a fragment.
        """
        self.flush()
        self.refresh()
        self.previous = self.facts
        self.effect, self.gained, self.new = kind, gained, new
        self.began, self.cues = time.monotonic(), list(cues)
        if not self.animated:
            self.flush()
        self._play(0)

    @property
    def length(self):
        if self.effect == "strike":
            return scene.strike_length(self.gained) + (scene.reveal_length(self.new) if self.new else 0)
        return scene.REFINE

    def _play(self, t):
        while self.cues and t >= self.cues[0][0]:
            _cue(*self.cues.pop(0)[1:])

    def flush(self):
        """End the running effect. Of the sounds it still owes, only the most important one plays."""
        owed = [cue for cue in self.cues if cue[1] != "forge_chime"]
        self.cues, self.effect = [], None
        if owed:
            _cue(*owed[-1][1:])

    def _progress(self):
        """Seconds into the running effect, or None when nothing plays."""
        if self.effect is None:
            return None
        t = (time.monotonic() - self.began) * max(.1, game.animation_rate())
        self._play(t)
        if t >= self.length:
            self.effect = None
            return None
        return t

    # ------------------------------------------------------------- drawing

    def canvas(self, clock, t=None, broken=None):
        action, facts = self.action, self.facts
        canvas = Canvas(self.list)
        if action == "delete":
            picture = scene.salvage_scene(self.category, facts["tint"], clock, self.shown_held, broken, self.item)
            scene.draw_frame(canvas, picture, (23, 31, 33) if broken is None else (23, 31), room=self.room)
            if broken is not None:
                self._drop_card(canvas, broken)
                canvas.pixels(1, 1, scene.treasure(self.category, facts["tint"], broken, facts["gold"], self.item))
            scene.salvage_words(canvas, self.item, facts, clock, self.hovered, self.shown_held, broken)
            return canvas
        # New substats follow the blow of an upgrade.
        reveal = None if t is None or self.effect != "strike" or not self.new else t - scene.strike_length(self.gained)
        if action == "refine" and self.effect != "strike":
            picture = scene.refine_scene(self.category, facts["tint"], facts["stage"], clock, t, self.item, red="awaken" in facts or "awake" in facts)
        else:
            # The blow that reached the last level still finishes in the forge.
            before = self.previous if self.effect == "strike" else facts
            heat = .45 + .5 * (facts["levels"] - 1) / max(1, facts["room"] - 1) if facts.get("room") else .3
            picture = scene.upgrade_scene(self.category, before["tint"], clock, min(1, heat), t, self.gained, self.item)
            if reveal is not None and reveal > 0:
                ends = scene.reveal_length(self.new)
                shown = min(span(reveal, 0, scene.BLEND), 1 - span(reveal, ends - scene.BLEND, ends))
                chamber = scene.substat_scene(self.category, before["tint"], facts["owned_substats"], self.new, clock, reveal, self.item)
                if shown < 1:
                    chamber.rows = [[mix(old, new, shown) for old, new in zip(*rows)] for rows in zip(picture.rows, chamber.rows)]
                picture = chamber
        scene.draw_frame(canvas, picture, room=self.room)
        if reveal is not None and reveal > 0:
            scene.substat_name(canvas, facts["owned_substats"], self.new, reveal)
        if action == "refine":
            scene.refine_words(canvas, self.item, facts, clock, self.hovered)
        else:
            hidden = 0 if reveal is None else self.new - scene.revealed(self.new, reveal)
            scene.upgrade_words(canvas, self.item, facts, clock, self.hovered, hidden)
        if t is not None:
            moment = scene.HIT if self.effect == "strike" else scene.LOCKED
            self._tint_card(canvas, (255, 255, 255), 0 if t < moment else 1 - span(t, moment, moment + .6))
        return canvas

    def _tint_card(self, canvas, color, amount):
        """Blend the selected card in the list toward one color."""
        if amount <= 0:
            return
        from Scripts.Screens.inventory_screen import WEAPONS_PER_PAGE

        row = 8 + (self.selected - 1) % WEAPONS_PER_PAGE * 3
        for cells in canvas.rows[row - 1:row + 2]:
            for index in range(73, 126):
                glyph, ink, back, bold = cells[index]
                # Half blocks are the wall behind the card, not part of it.
                if glyph.strip() and glyph not in "▀▄":
                    cells[index] = glyph, mix(ink or color, color, amount), back, bold

    def _drop_card(self, canvas, t):
        """The salvaged card falls apart, then the cards below move up into its place."""
        from Scripts.Screens.inventory_screen import WEAPONS_PER_PAGE

        row = 8 + (self.selected - 1) % WEAPONS_PER_PAGE * 3
        last = 8 + WEAPONS_PER_PAGE * 3
        gone, rise = span(t, .08, .6), round(3 * ease_both(span(t, .75, 1.15)))
        for line in range(row, row + 3):
            cells = canvas.rows[line - 1]
            for index in range(73, 125):
                glyph, ink, back, bold = cells[index]
                # Every letter leaves at its own moment, from the panel's side outward.
                leaves = (index - 73) / 52 * .55 + (index * 37 + line * 11) % 17 / 17 * .45
                if glyph and glyph in "▀▄":
                    continue
                if gone > leaves:
                    cells[index] = " ", None, back, False
                elif glyph.strip():
                    cells[index] = glyph, mix(ink or scene.HOT, scene.HOT, min(1, gone * 3)), back, bold
        if rise:
            for line in range(row, last):
                for index in range(73, 125):
                    here, source = canvas.rows[line - 1][index], line + rise
                    glyph, ink, _, bold = canvas.rows[source - 1][index] if source < last else (" ", None, None, False)
                    if glyph not in (" ", "▀", "▄"):
                        canvas.rows[line - 1][index] = glyph, ink, here[2], bold
                    elif here[0] not in ("▀", "▄"):
                        canvas.rows[line - 1][index] = " ", None, here[2], False

    def draw(self):
        clock = time.monotonic() % 3600 if self.animated else 0.0
        t = self._progress()
        # Levels and prices change at once, so dragging the slider stays light.
        close = not self.animated or abs(self.held - self.shown_held) < .01
        self.shown_held = self.held if close else self.shown_held + (self.held - self.shown_held) * .34
        self.stage.show(self.canvas(clock, t))

    # --------------------------------------------------------------- input

    def read(self, timeout=None, **_options):
        """Keep the picture moving until something is pressed.

        Returns a key name, or a whole number for a spot picked on the track.
        """
        back = ("esc", game.bind.back.lower())
        still = False
        while True:
            if not still:
                self.draw()
            still = False
            wait = .035 if self.animated else None
            if timeout is not None:
                wait = min(timeout, wait or timeout)
            event = key(timeout=wait, mouse=getattr(game.setting, "mouse_controls", False), hover=True)
            if event in (None, "TIMEOUT"):
                if timeout is not None:
                    return "TIMEOUT"
                continue
            if isinstance(event, dict):
                spot = scene.target(event, self.action)
                self.hovered = spot if isinstance(spot, str) else None
                if self.action == "delete":
                    return event
                if self.action == "upgrade" and self.facts["room"] > 0:
                    pressed = _clicked(event) or event.get("event") == "double"
                    part = self.slide.part(event, pressed and isinstance(spot, tuple))
                    if part is not None:
                        wanted = 1 + round(part * (self.facts["room"] - 1))
                        if wanted != self.facts["levels"] or self.typed:
                            return wanted
                        # The pointer moved within the same level, so nothing needs drawing.
                        still = True
                        continue
                if event.get("event") == "wheel" and event.get("delta") and spot is not None:
                    event = "+" if event["delta"] > 0 else "-"
                elif event.get("event") not in ("down", "double") or event.get("button") != "left":
                    continue
                else:
                    event = {"less": "-", "more": "+", "most": "m", "confirm": "enter", "batch": "u", "back": "esc"}.get(spot if isinstance(spot, str) else None)
                    if event is None:
                        continue
            watching = self.effect == "refine" or self.effect == "strike" and self.new and self._progress() is not None and (
                (time.monotonic() - self.began) * max(.1, game.animation_rate()) > scene.strike_length(self.gained))
            if watching and str(event).lower() not in back:
                # A refinement or a new substat is worth watching, so the first key only ends it.
                self.flush()
                continue
            return event

    def confirm_salvage(self, hold_for_confirmation):
        """Run the player's confirmation method with the gear cracking as they hold."""
        cracked = 0

        def progress(filled, _action):
            nonlocal cracked
            self.held = filled / 43
            reached = int(self.held * 4) if self.held < 1 else cracked
            if reached > cracked and self.animated:
                _cue("forge_crack", .92 + .1 * reached)
            cracked = reached

        def hit(x, y):
            spot = scene.target({"x": x, "y": y}, "delete")
            return {"confirm": "confirm", "back": "cancel"}.get(spot)
        return hold_for_confirmation("delete", read_input=self.read, draw_progress=progress, mouse_hit=hit)

    def shatter(self):
        """Break the salvaged gear. Everything is already saved when this plays."""
        self.facts["owned"] = game.player.money, game.player.dust
        _cue("forge_shatter", random.uniform(.97, 1.03))
        if self.animated:
            self.held = self.shown_held = 1.0
            rate = max(.1, game.animation_rate())
            play_frames(scene.SALVAGE / rate, lambda part: self.stage.show(self.canvas(time.monotonic() % 3600, broken=part * scene.SALVAGE)), skip=_skip_once_released(), fps=40)
