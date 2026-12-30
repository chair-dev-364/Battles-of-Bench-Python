from Scripts import potions, spoils
from Scripts.Classes.duel import DuelState, Guard
from Scripts.Classes.roster import bindings
from Scripts.audio_controls import apply_preset, effect, reset_effects
from Scripts.achievements import record_feat
from Scripts.functions import CHARACTER_MAX_LEVEL
from Scripts.Classes.companions import SORRY, assist, bleed, gift_of, thrown
from Scripts.Classes.fight import fight_of, next_turn, on_beat, title
from Scripts.battle import incoming_damage as attack_received
from Scripts.console_input import key
from Scripts.journeys import journey_of
import math
import random
from Scripts.encounters import (
    Expedition, brew, bubble, enter_phase, equipped_traits, finish_action, guard_key, healing_factor,
    interrupt, mend, mirror, next_phase, plan_of, potion_rules, road_foe, smoulder, store_gear, touch,
)
from Scripts.Screens.canvas import Canvas, Stage, ease_out, play_frames, span
import shutil
import sys
import time


def _silence_battle_music():
    from Scripts.functions import game, sound
    if not getattr(game, "battle_music_paused", False):
        sound("STOP MUSIC")
        sound("STOP AMBIENT")
        game.battle_music_paused = True
        game.duel_music_started = False


def battle():
    from Scripts.Screens.character_screen import character
    from Scripts.functions import cls, d, game


    _silence_battle_music()
    game.expedition = None
    d.frombattle = True
    d.first_turn = True
    d.latest_action = ""
    d.battle_action_history = []
    cls()
    game.goto = character # load stuff then immediately jump to battle2() from there
    return


def player_turn():
    from Scripts.Screens.battle_layout import command_target, foe_target
    from Scripts import functions as api
    from Scripts.functions import animations_enabled, bind, d, game, player, setting

    if not hasattr(player, "duel_state"):
        player.duel_state = DuelState(player)

    health = getattr(player, "hp", None), getattr(player, "total_hp", None)
    if None not in health and health != getattr(d, "audio_health", None):
        update_health_audio(player)
        d.audio_health = health
    keys = duel_keys(bind)
    moves = tuple(keys)
    commands = len(moves) - 1
    focus = None
    fight = fight_of(api.enemy)
    idle = IDLE_FRAME if animations_enabled() else None
    mouse = getattr(setting, "mouse_controls", False)

    def aim(foe):
        if foe is not api.enemy:
            api.enemy = foe
            _cue("duel_target")
            battle_show_data(True, focus=focus)

    battle_show_data(player_turn=True)
    kept = None
    while True:
        # An event that came while the heal key was watched counts here.
        pressed, kept = kept or key(timeout=idle, mouse=mouse, hover=True), None
        move, trigger = None, "mouse"
        if pressed == "TIMEOUT":
            if idle:
                _render_combat(True, focus=focus)
            continue
        if isinstance(pressed, dict):
            index = command_target(pressed)
            if pressed.get("event") == "move" and index != focus:
                focus = index
                battle_show_data(True, focus=focus)
            elif index is not None and index < commands and moves[index] == "heal" and _right_click(pressed):
                choose_potion()
                battle_show_data(True, focus=focus)
            elif _left_click(pressed) and index is not None:
                if index == 7:
                    if journey_of(getattr(game, "expedition", None)).bribe_price() is not None and bribe():
                        return
                    continue
                move = "pause" if index == commands else moves[index]
            elif _left_click(pressed) and fight.crowded:
                foe = foe_target(pressed, fight)
                if foe is not None and foe.hp > 0:
                    aim(foe)
        else:
            pressed = trigger = str(pressed).lower()
            move = next((name for name, binding in keys.items() if binding == pressed), None)
            if move is None and pressed in ("up", "down"):
                step = -1 if pressed == "up" else 1
                focus = (0 if step > 0 else commands - 1) if focus is None else (focus + step) % commands
                _cue("map_switch2", channel="sound")
                battle_show_data(True, focus=focus)
            elif move is None and pressed in ("left", "right", "tab", "shift/tab") and fight.crowded:
                aim(fight.after(api.enemy, 1 if pressed in ("right", "tab") else -1))
            elif move is None and pressed == "enter" and focus is not None:
                move = moves[focus]
            elif move is None and pressed == "b" and journey_of(getattr(game, "expedition", None)).bribe_price() is not None:
                if bribe():
                    return
            elif move is None and pressed in ("esc", str(getattr(bind, "back", "esc")).lower()):
                move = "pause"
            elif move is None and pressed in SECRET_KEYS:
                game.goto = lambda: secret_turn(pressed)
                return
        if move in ("pause", "forfeit"):
            choice = pause(asking=move == "forfeit")
            if choice == "leave":
                _leave_fight()
                return
            if choice == "settings":
                game.goto = _open_settings
                return
            battle_show_data(True, focus=focus)
        elif move == "heal":
            held, kept, ready = watch_heal(trigger)
            if held:
                if choose_potion(trigger):
                    held, ready = False, None
                battle_show_data(True, focus=focus)
            if not held and drink_potion(uncorked=bool(ready)):
                return
        elif move == "guard" and player.duel_state.available("guard"):
            game.goto = raise_guard
            return
        elif move and player.duel_state.forbidden(move):
            _cue("error2", channel="sound")
        elif move and player.duel_state.available(move):
            if move == "empower":
                player.duel_state.armed = not player.duel_state.armed
                _cue("duel_empower", 1 if player.duel_state.armed else .8)
                battle_show_data(True, focus=focus)
            else:
                game.goto = battle_attack if move == "attack" else lambda: battle_attack(move)
                return


def duel_keys(bind):
    """Every command and its key. Forfeit comes last, because only the pause menu shows it."""
    keys = dict(bindings(bind), heal=getattr(bind, "heal", "h").lower())
    forfeit = getattr(bind, "forfeit", "f").lower()
    return dict(keys, guard=guard_key({*keys.values(), forfeit}), forfeit=forfeit)


def pause(asking=False):
    """The pause menu of a fight, in front of the arena. asking goes straight to the question before giving up.

    Returns "settings", "leave", or None to go on fighting.
    """
    from Scripts.functions import animations_enabled, enemy, game, player, setting
    from Scripts.Screens import battle_motion as motion, cave_cards as cards
    from Scripts.Screens.canvas import INK
    from Scripts.Screens.cave_rooms import BAD, _esc, pick_card

    journey = journey_of(getattr(game, "expedition", None))
    top = motion.TOP if getattr(setting, "battle_log", True) else motion.LOW_TOP
    ground = motion.draw_arena(player, enemy, _clock() if animations_enabled() else 0.0, top=top, state=player.duel_state)
    red = (255, 150, 140)
    warning = tuple((line, INK) for line in journey.warning())
    options = [cards.Card("→", (150, 240, 170), "Continue", (("Back to the fight.", INK),), "it is your turn"),
               cards.Card("⚙", (190, 220, 255), "Settings", (("Sound, keys, colors and the rest.", INK),), "the fight waits"),
               cards.Card("⚑", red, journey.way_out, warning, "the fight ends")]
    # The safe answer comes first, so pressing Enter twice never ends a fight.
    answers = [cards.Card("⚔", (150, 240, 170), "Keep fighting", (("Nothing is lost yet.", INK),), "it is your turn"),
               cards.Card("⚑", red, journey.way_out, warning, "the fight ends")]
    keys = (("← →", "look"), ("Enter", "choose"), (_esc(), "keep fighting"))
    try:
        if not asking:
            picked = pick_card("Pause", options, ground, keys=keys, leads_on=(2,))
            if picked != 2:
                return "settings" if picked == 1 else None
        picked = pick_card(f"{journey.way_out}?", answers, ground, ink=red, words=[[(journey.question, BAD, True)]], keys=keys)
        return "leave" if picked == 1 else None
    finally:
        # The cards were drawn over everything the fight had on the screen.
        _stage.reset()


def _open_settings():
    from Scripts.Settings.screen import settings
    from Scripts.functions import game

    settings(player_turn, "Back to battle")
    # The page has covered the arena, and the health bars must not run again.
    _stage.reset()


def _leave_fight():
    """Give up. That is a defeat, with the same losses and partial XP, unless the journey knows a better way."""
    from Scripts.functions import game, player

    away = journey_of(getattr(game, "expedition", None)).step_out(player)
    reset_effects(name="low_health")
    reset_effects(name="boss")
    if away is None:
        animate("defeat", "finish")
    game.goto = away or battle_lose


# Seconds the heal key or button is held until the potions are shown. Held keys repeat a little sooner than that.
HOLD = .55
# A repeat that comes later than expected still means a held key, never a second potion.
LATE = 1.3
_heal_pressed = -LATE


def _right_click(event):
    return event.get("event") in ("down", "double") and event.get("button") == "right"


def _hand():
    """The potion at hand, and why it cannot be drunk right now."""
    from Scripts.functions import game, player

    journey = journey_of(getattr(game, "expedition", None))
    potion = potions.at_hand(player, journey)
    return potion, potions.obstacle(player, player.duel_state, potion.key, journey.potions_for(player, potion.key))


def watch_heal(trigger):
    """Tell a tap of the heal key or button from holding it. The bottle is already opened meanwhile.

    Returns (held, an event that belongs to somebody else, whether the bottle is open).
    """
    global _heal_pressed

    began, late = time.monotonic(), time.monotonic() - _heal_pressed < LATE
    _heal_pressed = began
    if late and trigger != "mouse":
        return True, None, False
    held, tapped, other = False, False, None
    potion, obstacle = _hand()

    def listen(wait):
        nonlocal held, tapped, other
        event = key(timeout=wait, mouse=trigger == "mouse")
        if event == "TIMEOUT":
            held = held or trigger == "mouse" and not tapped and time.monotonic() - began >= HOLD
        elif isinstance(event, dict):
            tapped = tapped or event.get("event") == "up"
        elif str(event).lower() == trigger:
            held = True
        else:
            other = event
        return held or other is not None

    if not obstacle:
        animate("heal", "windup", plan=potion.key, skip=listen)
    while not (held or tapped or other is not None) and time.monotonic() - began < HOLD:
        listen(.03)
    return held or trigger == "mouse" and not tapped and other is None, other, not obstacle


def choose_potion(use=None):
    """Show every potion in front of the arena. Returns whether the chosen one should be drunk right away."""
    from Scripts.functions import animations_enabled, enemy, game, player, setting
    from Scripts.Screens import battle_motion as motion
    from Scripts.Screens.canvas import GREEN, MUTED, PEACH
    from Scripts.Screens.cave_rooms import _esc
    from Scripts.Screens.potion_menu import pick_potion
    from Scripts.Settings.key_labels import settings_key_label
    from Scripts.functions import bind

    journey = journey_of(getattr(game, "expedition", None))
    ground = motion.draw_arena(player, enemy, _clock() if animations_enabled() else 0.0,
                               top=motion.TOP if getattr(setting, "battle_log", True) else motion.LOW_TOP, state=player.duel_state)
    entries = []
    for potion in potions.POTIONS.values():
        count = journey.potions_for(player, potion.key)
        if potion.key not in journey.potion_kinds:
            obstacle = "The caves only know healing potions"
        else:
            obstacle = potions.obstacle(player, player.duel_state, potion.key, count)
        words = (obstacle, PEACH) if obstacle else ("Free to drink this turn", GREEN) if _drinks_free(player) else ("Drinking it now ends your turn", MUTED)
        entries.append((potion, count, bool(count), (words,)))
    at_hand = potions.at_hand(player, journey).key
    label = settings_key_label(getattr(bind, "heal", "h"))
    try:
        picked = pick_potion(ground, "Potions", entries, at_hand, held=at_hand, use=use if use != "mouse" else str(getattr(bind, "heal", "h")).lower(),
                             keys=(("← →", "look"), ("Enter", "keep at hand"), (label, "drink it now"), (_esc(), "back")))
    finally:
        # The shelf was drawn over everything the fight had on the screen.
        _stage.reset()
    if picked is None:
        return False
    if picked[0] in journey.potion_kinds and picked[0] != at_hand:
        player.potion_choice = picked[0]
        player.save()
    return picked[1] and picked[0] in journey.potion_kinds


def _drinks_free(player):
    boons = getattr(player, "boons", None)
    return player.duel_turn >= player.next_free_drink or bool(boons and boons.best("snack"))


def drink_potion(uncorked=False):
    """Drink the potion at hand. Returns whether that ended the turn."""
    from Scripts.functions import player, enemy, game
    journey = journey_of(getattr(game, "expedition", None))
    if not hasattr(player, "duel_state"):
        player.duel_state = DuelState(player)
    potion, obstacle = _hand()
    if obstacle:
        _cue("error2", channel="sound")
        battle_show_data(True)
        return False
    boons = getattr(player, "boons", None)
    free = _drinks_free(player)
    percent, interval = potion_rules(player.level, getattr(game, "expedition", None))
    if "Second Wind" in player.combat_traits and player.hp * 2 < player.total_hp:
        percent += 8
    percent *= journey.potion_power
    whole = round(player.total_hp*percent/100*healing_factor(enemy, player)*player.healing_received_multiplier) if potion.key == "heal" else 0
    amount = min(player.total_hp-player.hp, whole)
    if not uncorked:
        animate("heal", "windup", plan=potion.key)
    journey.use_potion(player, potion.key)
    record_feat(player, potions_drunk=1)
    if potion.key == "heal":
        _restore(player, whole)
    else:
        charged = player.duel_state.ultimate >= player.duel_state.full
        potions.drink(player, player.duel_state, potion.key, free)
    if boons:
        boons.drank(player)
    player.next_free_drink = player.duel_turn + interval
    if not free and "Well Rested" not in player.combat_traits:
        player.potion_slow = 2
    player.save()
    _record_battle_action("player", f"Drank a potion. Recovered {amount} HP." if potion.key == "heal" else f"Drank a {potion.name}. {potion.effect}")
    animate("heal", "impact", amount=amount, plan=potion.key)
    if potion.key == "spark" and not charged and player.duel_state.ultimate >= player.duel_state.full:
        _cue("duel_ready")
    if free:
        battle_show_data(True)
    else:
        game.goto = battle_loop
    return not free


JOURNEYS = ["your progress to level", "your advancement to level", "your journey to level", "your path to level", "your quest to level"]


def _level_state(player):
    return (
        min(CHARACTER_MAX_LEVEL, max(1, int(getattr(player, "level", 1)))),
        max(0, int(getattr(player, "xp", 0))),
        max(1, int(getattr(player, "xpneeded", 1))),
    )


def settle_defeat():
    """Save the partial XP and the losses before anything is shown."""
    from Scripts.functions import enemy, game, player, record_lifetime
    from Scripts.Screens.defeat_scene import Defeat
    from Scripts.Screens.victory_scene import advance

    fight = fight_of(enemy)
    left, whole = fight.total("hp"), max(1, fight.total("max_hp"))
    base_xp = sum(getattr(foe, "loss_xp", foe.xp_reward) for foe in fight.foes)
    earned = round(base_xp * .5 * (1 - left / whole))
    start, balance = _level_state(player), int(getattr(player, "money", 0))
    (player.level, player.xp, player.xpneeded), spare = advance(start, earned, CHARACTER_MAX_LEVEL)
    gold = xp_conversion_gold(spare)
    player.money += gold
    journey = journey_of(getattr(game, "expedition", None))
    lost = journey.fall()
    record_lifetime(player, battles_lost=1, battle_xp_earned=earned)
    if journey.carried_home(player):
        game.expedition = None
    else:
        player.save()
        abandon_expedition()
    return Defeat(fight.name, left, whole, earned, gold, *lost, balance, start, random.choice(JOURNEYS), place=getattr(fight, "place", None) or fight.foes[0].name)


def battle_lose():
    from Scripts.functions import animation_rate, animations_enabled, format_number, game, player, setting
    from Scripts.Screens import defeat_scene as scene
    from Scripts.Screens.victory_scene import advance
    from Scripts.player_colors import color_stops

    reset_effects(name="low_health")
    journey = journey_of(getattr(game, "expedition", None))
    defeat = settle_defeat()
    animated = animations_enabled()
    timing = scene.TIMING if animated else scene.STILL
    last_level, leveled_at, last_xp, ticked = defeat.start[0], None, 0, -1.0
    cues = [(timing.stars[0], "duel_star_break")] if animated else []
    if animated and (defeat.lost_gold or defeat.lost_gear):
        cues.append((timing.gold[0], "duel_loss"))
    elif animated and defeat.gold:
        cues.append((timing.gold[0], "duel_coins"))

    def draw(t):
        nonlocal last_level, leveled_at, last_xp, ticked
        while cues and t >= cues[0][0]:
            _cue(cues.pop(0)[1])
        earned = scene.earned_xp(defeat, timing, t)
        level = advance(defeat.start, earned, CHARACTER_MAX_LEVEL)[0][0]
        if animated and level > last_level:
            last_level, leveled_at = level, t
            _cue("duel_level")
        elif animated and earned != last_xp and t - ticked >= .085 and t < timing.count[1]:
            # Quieter and lower than the victory count.
            _cue("duel_count", .75 + .2 * earned / max(1, defeat.xp))
            ticked = t
        last_xp = earned
        _stage.show(scene.defeat_canvas(
            defeat, lambda at: color_stops(player, level=at), CHARACTER_MAX_LEVEL, t, _clock(), timing,
            leveled=None if leveled_at is None else t - leveled_at, number=format_number))

    _stage.reset()
    _cue("duel_lose")
    if animated:
        rate = max(.1, animation_rate())
        play_frames(timing.end / rate, lambda part: draw(part * timing.end), skip=_skip_requested)
        cues.clear()
        ticked = timing.end
    settled = time.monotonic()
    while True:
        draw(timing.end + (time.monotonic() - settled if animated else 0))
        event = key(timeout=IDLE_FRAME if animated else None, mouse=getattr(setting, "mouse_controls", False))
        if _left_click(event) if isinstance(event, dict) else isinstance(event, str) and event != "TIMEOUT":
            break
    celebrate_color(defeat.start[0], player.level)
    away = journey.after_defeat()
    if away is None:
        return_from_adventure()
    else:
        reset_effects(name="death")
        game.goto = away


def battle_win_colors(level, colors):
    from Scripts.functions import player, rgb, rgback
    from Scripts.player_colors import color_values

    values = color_values(player, level)
    return rgb(*values), rgback(*values), rgback(*(max(0, round(value * 0.22)) for value in values))


def xp_conversion_gold(xp):
    xp = max(0, int(xp))
    if xp <= 200:
        return xp
    return round(200 + 200 * math.log1p((xp - 200) / 200))


PRAISE = ["Battle over!", "Well done!", "Nice work!", "You win!", "Victory!"]


def settle_victory():
    """Work out what the win earned, then save it before anything is shown."""
    from Scripts.functions import enemy, game, player, record_lifetime
    from Scripts.Screens.victory_scene import Victory, advance

    share = player.hp / player.total_hp
    if share >= .8:
        tier, text = 3, random.choice(["Excellent!", "Stellar performance!", "Outstanding!", "Perfect!", *PRAISE])
    elif share >= .5:
        tier, text = 2, random.choice(["Great job!", "Quick victory!", "Well played!", "Great performance!", *PRAISE])
    else:
        tier, text = 1, random.choice(PRAISE)

    # scale the xp reward from remaining health
    kept = max(0.0, min(1.0, share))
    level_progress = max(0.0, (float(player.level) - 1.0) / 89.0)
    full_health_bonus = 8.0 * (150.0 / 8.0) ** (level_progress ** 1.33)
    health_xp = round(full_health_bonus * kept ** 0.75)
    fight = fight_of(enemy)
    total_xp = round(fight.total("xp_reward") + health_xp)
    gold = max(0, round(max(0, int(fight.total("gold_reward"))) * kept ** 0.75))
    if "Deep Pockets" in getattr(player, "combat_traits", ()):
        gold = round(gold * 1.1)

    beaten = {f"foe:{name}": sum(foe.name == name for foe in fight.foes) for name in {foe.name for foe in fight.foes}}
    record_feat(player, **{**beaten, f"class:{getattr(player, 'player_class', 'warrior')}": 1},
                stars3=int(tier == 3), close_calls=int(share <= .1))
    start = _level_state(player)
    state, spare = advance(start, total_xp, CHARACTER_MAX_LEVEL)
    bonus = 0
    if tier > 1:
        if state[0] >= CHARACTER_MAX_LEVEL:
            bonus = 100 if tier == 3 else 50
        else:
            bonus = round(start[2] * (.1 if tier == 3 else .05))
    state, more = advance(state, bonus, CHARACTER_MAX_LEVEL)
    extra_gold = xp_conversion_gold(spare + more)

    run = getattr(game, "expedition", None)
    journey_of(run).tally()
    carried = run is not None and run.active
    balance = run.gold if carried else int(getattr(player, "money", 0))
    earned = total_xp + bonus
    player.level, player.xp, player.xpneeded = state
    player.color = battle_win_colors(state[0], ())[0]
    if carried:
        if run.reward(gold + extra_gold):
            record_lifetime(player, battles_won=1, battle_xp_earned=earned)
    else:
        player.money += gold + extra_gold
        record_lifetime(player, battles_won=1, battle_xp_earned=earned, battle_gold_earned=gold + extra_gold)
    journey_of(run).settled(player, share)
    player.save()
    game.battle_reward_offer = spoils.roll(player.level, fight.total("gold_reward"), carried, rarity=getattr(game, "next_chest", None))
    game.next_chest = None
    game.battle_reward_claimed = False
    return Victory(
        text, tier, fight.name, total_xp - health_xp, health_xp, bonus, gold, extra_gold, balance, start, carried,
        random.choice(JOURNEYS),
        "Excellent fight" if tier == 3 else "Great fight", place=getattr(fight, "place", None) or fight.foes[0].name)


def celebration_level():
    """0 minimal, 1 small, 2 normal, 3 extreme, or None when nothing may move."""
    from Scripts.functions import animations_enabled, setting

    level = getattr(setting, "victory_celebration", 2)
    effective_setting = getattr(setting, "effective_setting", None)
    if callable(effective_setting):
        level = effective_setting("victory_celebration")
    try:
        level = max(0, min(3, int(level)))
    except (TypeError, ValueError):
        level = 2
    return None if getattr(setting, "reduce_motion", False) or not animations_enabled() else level


def battle_win():
    from Scripts.functions import animation_rate, format_number, game, player, setting
    from Scripts.Screens import victory_scene as scene
    from Scripts.player_colors import color_stops

    reset_effects(name="low_health")
    victory = settle_victory()
    timing = scene.TIMINGS.get(celebration_level(), scene.STILL)
    animated, stars, everything = timing.lively > 0, timing.lively > 1, timing.lively > 2
    last_level, leveled_at, last_xp, ticked = victory.start[0], None, 0, -1.0
    cues = []
    if stars:
        cues += [(timing.stars[index] + .24, f"duel_star_{index + 1}") for index in range(victory.tier)]
        if victory.bonus_xp and timing.counts:
            cues.append((timing.bonus[0], "duel_bonus"))
        if everything:
            if victory.gold:
                cues.append((timing.gold[0], "duel_coins"))
            cues += [(timing.gold[0] + .4 + index * .5, "duel_firework") for index in range(4)]
    cues.sort()

    def draw(t):
        nonlocal last_level, leveled_at, last_xp, ticked
        while cues and t >= cues[0][0]:
            name = cues.pop(0)[1]
            _cue(name, vary=.08 if name == "duel_firework" else 0)
        earned = scene.earned_xp(victory, timing, t)
        level = scene.advance(victory.start, earned, CHARACTER_MAX_LEVEL)[0][0]
        if stars and level > last_level and t >= timing.cards[1]:
            last_level, leveled_at = level, t
            _cue("duel_level")
        elif stars and earned != last_xp and t - ticked >= .085 and t < timing.count[1]:
            # The count rises in pitch with the number.
            _cue("duel_count", 1 + .5 * earned / max(1, victory.xp))
            ticked = t
        last_xp = earned
        _stage.show(scene.victory_canvas(
            victory, lambda at: color_stops(player, level=at), CHARACTER_MAX_LEVEL, t, _clock(), timing,
            leveled=None if leveled_at is None else t - leveled_at, number=format_number))

    _stage.reset()
    _cue(f"duel_win_{victory.tier}")
    if animated:
        rate = max(.1, animation_rate())
        play_frames(timing.end / rate, lambda part: draw(part * timing.end), skip=_skip_requested)
        cues.clear()
        ticked = timing.end
    settled = time.monotonic()
    while True:
        draw(timing.end + (time.monotonic() - settled if animated else 0))
        event = key(timeout=IDLE_FRAME if animated else None, mouse=getattr(setting, "mouse_controls", False))
        if _left_click(event) if isinstance(event, dict) else isinstance(event, str) and event != "TIMEOUT":
            break
    celebrate_color(victory.start[0], player.level)
    game.goto = journey_of(getattr(game, "expedition", None)).onward() or battle_rewards


def celebrate_color(before, after):
    """Levels that unlock a color earn the full level-up scene."""
    from Scripts.Screens.levelup_scene import unlocks_color
    from Scripts.Screens.progression import show_level_up

    if unlocks_color(before, after):
        show_level_up(before, after)


def update_health_audio(player):
    fraction = player.hp / max(1, player.total_hp)
    if 0 < fraction < .3:
        apply_preset("low_health", intensity=1 - fraction / .3)
    else:
        reset_effects(name="low_health")


def _change_phases(fight):
    """Strong foes fight on differently from half of their health."""
    for foe, name, story in fight.body.changes(fight) if fight.body is not None else ():
        effect("speed", 1.08, bus="music", duration=1.6, layer="boss")
        _record_battle_action("enemy", story, foe)
        animate("phase", "finish", foe=foe, banner=name)
    for foe in fight.alive:
        phase = next_phase(foe)
        if phase is None:
            continue
        standing = len(fight.foes)
        enter_phase(foe)
        # The music rises a little for the rest of the fight.
        effect("speed", 1.08, bus="music", duration=1.6, layer="boss")
        _record_battle_action("enemy", phase.story, foe)
        animate("phase", "finish", foe=foe, before=standing, banner=phase.name)


def _restore(player, amount):
    """Heal the hero in a fight. Returns the health gained. What is too much may become a shield."""
    gained = max(0, min(player.total_hp - player.hp, round(amount)))
    player.hp += gained
    if getattr(player, "boons", None):
        player.boons.overflow(player, amount - gained)
    return gained


def _clear_fallen(fight):
    """Let beaten foes leave. Returns whether anyone is still standing."""
    from Scripts import functions as api

    for foe in fight.alive:
        # Raised skeletons fall apart together with their master.
        if getattr(foe, "summoner", None) is not None and foe.summoner.hp <= 0:
            foe.hp = 0
    if fight.body is not None:
        fight.body.settle(fight)
    fallen = [foe for foe in fight.foes if foe.hp <= 0 and id(foe) not in fight.gone]
    standing = bool(fight.alive or fight.waiting)
    boons = getattr(api.player, "boons", None)
    if fallen and boons and api.player.hp > 0:
        state = getattr(api.player, "duel_state", None)
        _restore(api.player, boons.felled(api.player, len(fallen), state))
        blast = boons.burst(api.player, state, fallen, fight.alive) if state is not None else []
        for foe, damage in blast:
            foe.hp -= min(foe.hp, damage)
        if blast:
            _record_battle_action("player", f"It exploded. The others took {sum(damage for _, damage in blast)}.")
            animate("burn", "impact", amount=blast[0][1], foe=blast[0][0])
            fight.gone.update(map(id, fallen))
            animate("fall", "finish", foe=fallen[0], falling=fallen[1:])
            return _clear_fallen(fight)
    if fallen and api.player.hp > 0 and any(getattr(foe, "personality", "") == "Bursting" for foe in fallen):
        api.player.embers, api.player.spores = 3, True
        _record_battle_action("player", "It bursts. You breathe in at exactly the wrong moment.")
    if fallen:
        animate("fall" if standing else "victory", "finish", foe=fallen[0], falling=fallen[1:])
    fight.gone.update(map(id, fallen))
    before = len(fight.foes)
    second = fight.relieve()
    if second is not None:
        api.enemy = second
        _record_battle_action("enemy", f"{title(second)} has been waiting behind the door.", second)
        animate("phase", "finish", foe=second, before=before, banner=title(second))
    if standing and api.enemy.hp <= 0:
        api.enemy = fight.after(api.enemy)
    return standing


def after_attack():
    from Scripts.functions import d, enemy, game, player

    update_health_audio(player)
    d.audio_health = player.hp, player.total_hp

    if player.hp <= 0:
        animate("defeat", "finish")
        reset_effects(name="boss")
        game.goto = battle_lose
    elif not _clear_fallen(fight_of(enemy)):
        reset_effects(name="boss")
        game.goto = battle_win
    else:
        _change_phases(fight_of(enemy))
        game.goto = battle_loop


IDLE_FRAME = .05
_stage = Stage()
# Health as last drawn, so a hit can drain from there to its new value.
_shown_health = {}


def _clock():
    """Drives idle motion. Reduced motion holds every scene still."""
    from Scripts.functions import animations_enabled
    return time.monotonic() % 3600 if animations_enabled() else 0.0


def _cue(name, pitch=1.0, *, channel="sfx", vary=0.0):
    from Scripts.functions import sound
    pitch *= random.uniform(1 - vary, 1 + vary)
    sound(name if pitch == 1 else f"{name} {pitch:.3f}", channel=channel)


def _skip_requested(wait):
    """Wait for one frame. A key press or a new click skips the motion."""
    from Scripts.functions import setting
    event = key(timeout=wait, mouse=getattr(setting, "mouse_controls", False))
    return _left_click(event) if isinstance(event, dict) else event != "TIMEOUT"


def _left_click(event):
    return event.get("event") == "down" and event.get("button") == "left"


MODES = ("single", "group", "expedition")


def battle_preparation():
    from Scripts import functions as api
    from Scripts.Screens.battle_layout import preparation_canvas, preparation_target
    from Scripts.Screens.main_menu import mainmenu
    from Scripts.functions import EnemyData, bind, d, game, player, setting

    _silence_battle_music()
    d.frombattle = False
    player.load()
    api.refresh_player_core_stats()
    player.hp = player.total_hp
    game.expedition = None
    alone, gangs = ([road_foe(index, player.level, EnemyData, setting.battle_difficulty, group=group)
                     for index in range(7)] for group in (False, True))
    enemies, mode = alone, "single"
    selected, previous, hovered = 0, None, None
    animated = api.animations_enabled()
    opened = changed = time.monotonic()
    _stage.reset()

    def switch(wanted):
        nonlocal mode, enemies
        if wanted != mode:
            _cue("map_switch2" if MODES.index(wanted) > MODES.index(mode) else "map_switch3", channel="sound")
            mode, enemies = wanted, gangs if wanted == "group" else alone

    def choose(index):
        nonlocal selected, previous, changed
        if index != selected:
            previous, selected, changed = selected, index, time.monotonic()

    while True:
        now = time.monotonic()
        _stage.show(preparation_canvas(
            player, enemies, enemies[selected].difficulty, bind.back, selected=selected, mode=mode,
            clock=_clock(), hovered=hovered, previous=previous if animated else None,
            appear=span(now, opened, opened + .75) if animated else 1.0,
            change=span(now, changed, changed + .32) if animated else 1.0,
        ))
        pressed = key(timeout=_stage.pace(True) if animated else None, mouse=getattr(setting, "mouse_controls", False), hover=True)
        if isinstance(pressed, dict):
            hovered = preparation_target(pressed, len(enemies))
            if pressed.get("event") == "wheel" and pressed.get("delta"):
                choose((selected + (-1 if pressed["delta"] > 0 else 1)) % len(enemies))
            if hovered is None or pressed.get("event") not in ("move", "down"):
                continue
            kind, index = hovered
            if kind == "enemy":
                choose(index)
            if not _left_click(pressed):
                continue
            if kind == "back":
                _cue("map_left", channel="sound")
                game.goto = mainmenu
                return
            if kind == "mode":
                switch(MODES[index])
                continue
            break
        if not isinstance(pressed, str) or pressed == "TIMEOUT":
            continue
        pressed = pressed.lower()
        if pressed in (bind.back.lower(), "esc"):
            _cue("map_left", channel="sound")
            game.goto = mainmenu
            return
        if pressed in ("e", "left", "right"):
            switch(MODES[(MODES.index(mode) + (-1 if pressed == "left" else 1)) % len(MODES)])
        elif pressed in ("up", "down"):
            choose((selected + (-1 if pressed == "up" else 1)) % len(enemies))
            _cue("map_switch3" if pressed == "up" else "map_switch2", channel="sound")
        elif pressed == "enter":
            break
        elif len(pressed) == 1 and "1" <= pressed <= str(len(enemies)):
            choose(int(pressed) - 1)
            break
    if mode == "expedition":
        game.expedition = Expedition.create(selected)
        game.expedition.conditions[0] = "Clear skies"
    api.enemy = enemies[selected]
    prepare_combat_state()
    encounter_arrival()
    game.goto = battle_loop


def encounter_arrival():
    from Scripts.functions import animation_rate, animations_enabled, enemy, game, player, setting, sound
    from Scripts.Screens.battle_motion import Actor, direct
    if not getattr(game, "duel_music_started", False):
        sound("battle_regular 0.35", channel="music")
        game.duel_music_started = True
    _stage.reset()
    fight = fight_of(enemy)
    _note_health(fight)
    if animations_enabled() and setting.effective_setting("menu_transitions"):
        _cue("duel_intro")

        def draw(t):
            shot = direct("enter", "finish", t, enemy.name)
            shot.also = {id(foe): Actor(x=shot.foe.x * (1 + .4 * index)) for index, foe in enumerate(fight.foes)}
            _render_combat(True, shot=shot, banner=max(t, .001))
        play_frames(2.1 / max(.1, animation_rate()), draw, skip=_skip_requested)


def _render_combat(player_turn=False, *, shot=None, view=None, focus=None, banner=0.0, heading=""):
    from Scripts.Screens.battle_layout import combat_canvas
    from Scripts.functions import bind, d, enemy, game, player, setting

    _stage.show(combat_canvas(
        player, enemy, setting, bind.attack, player_turn,
        getattr(d, "battle_action_history", ()), getattr(game, "expedition", None), duel_keys(bind),
        clock=_clock(), shot=shot, view=view, focus=focus, banner=banner, heading=heading,
    ))


def _health(fight):
    """What every health bar should show in the end. Foes are named by their id."""
    from Scripts.functions import player

    return {"hero": player.hp, **{id(foe): foe.hp for foe in fight.foes}}


def _note_health(fight):
    _shown_health.clear()
    _shown_health.update(_health(fight))


def battle_show_data(player_turn=False, focus=None):
    from Scripts.functions import enemy, player

    _silence_battle_music()
    _note_health(fight_of(enemy))
    _render_combat(player_turn, focus=focus)


# Seconds at the default turn delay, and the sound that opens each beat.
BEATS = {"windup": .5, "impact": .95, "finish": 1.25}
# Moves that take shorter or longer than their beat.
PACE = {"nap": 1.1, "shard": .7, "splinter": .7, "poison": .6, "burn": .6, "bleed": .6, "guard": .62, "staggered": .7, "foe_guard": .75, "mend": .85, "shark": .95, "pigeons": .95, "fall": .7, "phase": 1.7}
WINDUP_CUES = {"attack": "duel_swing", "skill": "duel_swing", "ult": "duel_charge", "riposte": "duel_swing", "heal": "duel_uncork"}
IMPACT_CUES = {"attack": "duel_hit", "skill": "duel_shatter", "ult": "duel_hammer", "riposte": "duel_hit", "heal": "duel_heal"}
# Classes that replace the Warrior's sounds: (windup, impact) for each move.
CLASS_CUES = {
    "ranger": {"attack": ("duel_draw", "duel_arrow"), "skill": ("duel_draw", "duel_venom"), "ult": ("duel_draw", "duel_volley")},
    "mage": {"attack": ("duel_cast", "duel_firebolt"), "skill": ("duel_cast", "duel_frost"), "ult": ("duel_charge", "duel_meteor"),
             "riposte": ("duel_cast", "duel_mirror")},
    "paladin": {"attack": ("duel_swing", "duel_smite"), "skill": ("duel_cast", "duel_judge"), "ult": ("duel_charge", "duel_dawn"),
                "riposte": ("duel_swing", "duel_smite")},
}
GUARD_CUES = {"ranger": "duel_dodge", "mage": "duel_ward", "paladin": "duel_ward"}
WOUND_CUES = {"poison": "duel_poison", "burn": "duel_burn", "rescue": "duel_rescue"}
PLAN_CUES = {"heavy": "duel_heavy", "counter": "duel_counter"}
QUIET_CUES = {"nap": "cave_spores", "shard": "cave_shard", "splinter": "cave_shard", "guard": "duel_guard", "mend": "duel_mend", "foe_guard": "duel_foe_guard", "staggered": "duel_stagger", "bleed": "duel_bleed", "shark": "duel_shark",
              "pigeons": "duel_pigeons", "phase": "duel_phase", "fall": "duel_crumble"}
GUARD_WORDS = {"slip": "You slipped away from", "fog": "The fog swallowed", "undo": "Undo! That never happened:", "moss": "Your shield soaked up", "cactus": "The cactus vest stopped", "guard": "Your guard blocked", "mat": "The welcome mat softened", "tent": "The tent held back", "warrior": "Brace blocked", "ranger": "Sidestep avoided", "mage": "The ward absorbed", "paladin": "Blessing blocked"}
FOE_CUES = {"fire": ("duel_inhale", "duel_fire"), "magic": ("duel_inhale", "duel_magic"), "gust": ("peak_wings", "peak_gust"), "sweep": ("duel_swing", "peak_tail")}


def _beat_cue(move, beat, name, critical, prevented, kind="warrior", plan="strike"):
    from Scripts.Screens.duel_art import foe
    own = CLASS_CUES.get(kind, {}).get(move)
    if move in QUIET_CUES:
        _cue(QUIET_CUES[move], vary=.04)
    elif beat == "finish":
        _cue("duel_vanish" if move == "victory" else "duel_fall")
    elif move == "enemy":
        opening, landing = FOE_CUES.get(foe(name)[4], ("duel_swing", "duel_hurt"))
        if beat == "windup":
            _cue(PLAN_CUES.get(plan, opening), .86 if plan not in PLAN_CUES else 1, vary=.05)
        else:
            if plan == "drain":
                _cue("duel_drain")
            _cue(GUARD_CUES.get(kind, "duel_block") if prevented else landing, vary=.05)
    elif move == "heal" and beat == "impact":
        _cue("duel_drink", vary=.05)
        _cue(potions.POTIONS.get(plan, potions.HEAL).sound, vary=.03)
    elif move in WOUND_CUES:
        _cue(WOUND_CUES[move], vary=.05)
    elif beat == "windup":
        _cue(own[0] if own else WINDUP_CUES[move], vary=.05 if move != "ult" else 0)
    elif own:
        _cue(own[1], 1.06 if critical else 1, vary=.04)
        if critical and move != "ult":
            _cue("duel_critical", vary=.04)
    else:
        _cue("duel_critical" if critical and move != "ult" else IMPACT_CUES[move], vary=.04)


def animate(move, beat, *, amount=0, critical=False, prevented=0, blows=1, foe=None, guard=None, plan="strike", splash=(), falling=(), before=0, banner="", skip=None):
    """Play one beat of a move, draining health bars as the hit lands.

    foe is the one that acts or suffers, usually the target. splash holds
    (foe, damage) for others an ultimate reached, and falling others that lost.
    """
    from Scripts.functions import animation_rate, animations_enabled, enemy, player, setting
    from Scripts.Classes.roster import class_of
    from Scripts.Screens.battle_motion import Actor, direct, float_number, lands_at, places, standing, FEET
    from Scripts.Screens import foe_moves
    from Scripts.Screens.duel_art import foe as portrait

    kind = class_of(player).key
    foe, fight = foe or enemy, fight_of(enemy)
    mine = move not in ("enemy", "poison", "burn", *foe_moves.QUIET)
    delay = getattr(setting, "battle_turn_delay", 0) or 0
    if not animations_enabled() or not delay:
        if delay:
            _beat_cue(move, beat, foe.name, critical, prevented, kind, plan)
        if beat == "impact":
            battle_show_data(mine)
        return
    _beat_cue(move, beat, foe.name, critical, prevented, kind, plan)
    seconds = BEATS[beat] * delay / max(.1, animation_rate()) * PACE.get(move, 1)
    if move == "ult":
        seconds *= 1.7 if beat == "windup" else 1.3
    after = _health(fight)
    old_health = {side: _shown_health.get(side, value) for side, value in after.items()}
    lands = .34 if move == "shark" else .16 if move in ("enemy", "ult") else lands_at(kind, move) + .02
    flashes = getattr(setting, "flash_effects", True)
    lefts = dict(zip(map(id, fight.foes), places([one.name for one in fight.foes])))

    def draw(t):
        with standing(lefts.get(id(foe)) if fight.crowded else None):
            shot = direct(move, beat, t, foe.name, amount=amount, critical=critical, prevented=prevented,
                          kind=kind, blows=blows, guard=guard or kind, plan=plan)
        shot.who, shot.before, shot.moved = foe, before, span(t, .35, .8)
        for order, (other, damage) in enumerate(splash):
            shot.also[id(other)] = foe_moves.struck(t, .05 * order)
            _, width, height, *_ = portrait(other.name)
            shot.over.append(lambda pixels, x=lefts[id(other)] + width / 2, y=FEET - min(height, 21) + 1 + 8 * (order % 2 == 0), damage=damage, order=order:
                             float_number(pixels, f"-{damage}", x, y, span(t, .14 + .05 * order, 1), (255, 236, 190)))
        for other in falling:
            shot.also[id(other)] = Actor(dissolve=shot.foe.dissolve, flash=shot.foe.flash)
        if not flashes:
            for actor in (shot.hero, shot.foe, *shot.also.values()):
                actor.flash = 0
            shot.shake, shot.light = (0, 0), 1
            shot.under.clear()
        drained, faded = ease_out(span(t, lands, lands + .2)), ease_out(span(t, lands + .25, .9))
        view = {}
        for side, old in old_health.items():
            if beat == "windup":
                view[side] = old
            else:
                view[side] = old + (after[side] - old) * drained
                view[side, "ghost"] = old + (after[side] - old) * faded
        _render_combat(mine, shot=shot, view=view, banner=max(t, .001) if banner else 0.0, heading=banner)

    play_frames(seconds, draw, skip=skip or _skip_requested)
    if beat != "windup":
        _shown_health.update(after)


def _record_battle_action(actor, detail, foe=None):
    """Add a line to the log. In a group, foes appear with their own name."""
    from Scripts.functions import d

    if foe is not None and fight_of(foe).crowded:
        actor = title(foe)
    d.battle_action_history = [*getattr(d, "battle_action_history", ()), (actor, detail)][-5:]


def _ailments_bite(state, foe):
    """Poison, burns and wounds hurt the foe before it acts. Returns whether it fell."""
    from Scripts.functions import player

    damage, kind = state.suffer(player, foe)
    for damage, kind, word in ((damage, kind, "Poison" if kind == "poison" else "Flames"), (bleed(state, foe), "bleed", "Bleeding")):
        damage = min(foe.hp, damage)
        if damage:
            foe.hp -= damage
            fed = _restore(player, state.boons.fed(player, kind, damage)) if state.boons else 0
            _record_battle_action("player", f"{word} dealt {damage} damage." + (f" Restored {fed} HP." if fed else ""))
            animate(kind, "impact", amount=damage, foe=foe)
    return foe.hp <= 0


def _ring_out(fight, hit=True):
    """In the Crystal Vaults, every fifth hit flies back at anyone."""
    from Scripts.functions import player

    if not hit or fight.ground is None or not fight.ground.rang() or player.hp <= 0 or not fight.alive:
        return
    foe, damage = fight.ground.shard(player, fight.alive)
    if not damage:
        return
    target = player if foe is None else foe
    target.hp -= damage
    _record_battle_action("enemy" if foe is None else "player", f"A crystal threw it back at {'you' if foe is None else title(foe)}: {damage} damage.")
    animate("shard" if foe is not None else "splinter", "impact", amount=damage, foe=foe or fight.alive[0])


def enemy_attack():
    """The foe whose turn it is carries out its plan."""
    from Scripts.functions import enemy, game, player
    state = getattr(player, "duel_state", None)
    fight = fight_of(enemy)
    foe = fight.actor if fight.actor is not None and fight.actor.hp > 0 else enemy
    game.goto = after_attack
    foe.guarding = False
    if state is not None and _ailments_bite(state, foe):
        return
    plan, intent = plan_of(foe), getattr(foe, "intent", "strike")
    if intent == "asleep":
        _record_battle_action("enemy", "Sleeps through its turn.", foe)
    elif intent == "staggered":
        _record_battle_action("enemy", "Too shaken to act!", foe)
        animate("staggered", "impact", foe=foe)
    elif intent == "guard":
        foe.guarding = True
        _record_battle_action("enemy", "Raises its guard and takes half damage.", foe)
        animate("foe_guard", "impact", foe=foe)
    elif intent == "brew":
        helped = brew(foe)
        best, gained = max(helped, key=lambda pair: pair[1])
        _record_battle_action("enemy", f"Handed out something hot. Restored {sum(amount for _, amount in helped)} HP.", foe)
        animate("mend", "impact", amount=gained, foe=best)
    elif intent == "bubble":
        covered = bubble(foe)
        _record_battle_action("enemy", "Blew bubbles. Whoever is inside one takes half damage.", foe)
        animate("foe_guard", "impact", foe=covered[0])
    elif intent == "mend":
        gained = mend(foe, foe.max_hp * .12)
        _record_battle_action("enemy", f"Restored {gained} HP.", foe)
        animate("mend", "impact", amount=gained, foe=foe)
    else:
        _strike_hero(state, foe, plan, intent)
    finish_action(foe)


def _strike_hero(state, foe, plan, intent):
    from Scripts.functions import d, game, player

    if foe.name == "Mossy" and intent == "heavy":
        _record_battle_action("enemy", "“So sorry about this.”", foe)
    animate("enemy", "windup", foe=foe, plan=intent)
    damage = attack_received(player, foe)
    counter = 0
    guard = Guard()
    if state is not None:
        damage, guard = state.endure(player, damage, foe)
        if player.hp > damage and (guard.counter or guard.returned):
            counter = max(1, round(state.reach(player, foe) * guard.counter / 100) + round(guard.returned * (100 - foe.defense) / 100))

    named = guard.kind in ("guard", "mat", "slip", "moss", "cactus", "tent")
    blocked = guard.prevented if guard.kind in ("brace", "ward") or named else 0
    damage = min(player.hp, damage)
    player.hp -= damage
    drained = mend(foe, damage * .5) if intent == "drain" else 0
    after = touch(player, foe, guard.blocked) if damage and player.hp > 0 else ""
    if damage:
        journey_of(getattr(game, "expedition", None)).hit(player, foe, damage)
    d.latest_action = f"{title(foe)} attacks for {damage} damage."
    d.last_battle_actor = "enemy"
    _record_battle_action("enemy", ("" if intent == "strike" else f"{plan.name}! ") + f"Dealt {damage} damage." + (f" Restored {drained} HP." if drained else "") + (f" {after}" if after else ""), foe)
    animate("enemy", "impact", amount=damage, prevented=blocked, foe=foe, plan=intent, guard="warrior" if guard.kind == "guard" else None)
    if guard.note:
        _record_battle_action("player", guard.note)
    if guard.saved:
        player.hp = max(1, round(player.total_hp * guard.rescue / 100))
        _record_battle_action("player", f"Not today! You rise again with {player.hp} HP.")
        animate("rescue", "impact", amount=player.hp)
    if counter:
        animate("riposte", "windup", foe=foe)
        counter = min(foe.hp, counter)
        foe.hp -= counter
    if blocked or counter:
        answer = f"{'Riposte' if state.kind == 'warrior' and guard.kind != 'cactus' else 'Your answer'} dealt {counter}." if counter else ""
        softened = f"{GUARD_WORDS[guard.kind if named else state.kind]} {blocked} damage." if blocked else ""
        _record_battle_action("player", " ".join(filter(None, (softened, answer))))
    if counter:
        animate("riposte", "impact", amount=counter, foe=foe)
    _ring_out(fight_of(foe), bool(damage))


def _note_move(fight, state, move):
    """Foes that plan a counter remember whether the hero repeats a move."""
    for foe in fight.alive:
        foe.repeated_action = state.previous == move


def bribe():
    """Pay the foe that is aimed at to leave. It works once per fight."""
    from Scripts.functions import enemy, game, player

    run = getattr(game, "expedition", None)
    price = journey_of(run).bribe(player, enemy)
    if price is None:
        _cue("error2", channel="sound")
        return False
    _record_battle_action("player", f"You pay {price:,} gold. {title(enemy)} remembers another appointment.")
    enemy.hp = 0
    _cue("scene_coins")
    game.goto = after_attack
    return True


def raise_guard():
    from Scripts.functions import d, enemy, game, player
    state = player.duel_state
    _note_move(fight_of(enemy), state, "guard")
    firm = on_beat(enemy)
    state.guard(player, firm)
    d.last_battle_actor = "player"
    d.latest_action = ("Raised your guard on the beat." if firm else "Raised your guard.") + (" Your next skill hits harder." if state.counterweight else "")
    _record_battle_action("player", d.latest_action)
    animate("guard", "impact")
    for foe in fight_of(enemy).alive:
        mirror(foe, "guard")
    game.goto = after_attack


def battle_attack(move="attack"):
    from Scripts.functions import d, enemy, game, player
    state = getattr(player, "duel_state", None)
    if state is None:
        state = player.duel_state = DuelState(player)
    if not state.available(move):
        game.goto = player_turn
        return
    fight = fight_of(enemy)
    animate(move, "windup")
    charged = state.ultimate >= state.full
    _note_move(fight, state, move)
    strike = state.strike(player, enemy, move, others=fight.others(enemy))
    if strike.critical:
        apply_preset("critical_hit")
        if "Quickening" in getattr(player, "combat_traits", ()):
            player.av = getattr(player, "av", 0) + 12
    actual_damage = min(enemy.hp, strike.damage)
    enemy.hp -= actual_damage
    enemy.av = getattr(enemy, "av", 0) - (fight.ground.push(strike.push) if fight.ground is not None else strike.push)
    splash = [(foe, min(foe.hp, damage)) for foe, damage in strike.splash]
    for foe, damage in splash:
        foe.hp -= damage
    hit = [foe for foe, _ in splash]
    shoe = thrown(state, move)
    stopped = [foe for foe in (enemy, *hit) if foe.hp > 0 and interrupt(foe, "skill" if shoe or state.boons and state.boons.skilled(move) else move)]
    # Halves that a Shieldbearer caught. They hurt him, but they do not stop his plan.
    bearer, caught = strike.caught or (None, 0)
    caught = min(bearer.hp, caught) if bearer else 0
    if caught:
        bearer.hp -= caught
        splash = [(foe, damage) for foe, damage in splash if foe is not bearer] + ([(bearer, caught + sum(damage for foe, damage in splash if foe is bearer))] if bearer is not enemy else [])
    if stopped and state.gift == "sorry":
        sorrier = state.edge is not None and state.edge.key == "sorrier"
        strike.healing += player.total_hp * SORRY / 100 * (1.6 if sorrier else 1)
        state.ultimate = min(state.full, state.ultimate + sorrier)
    if state.edge is not None and state.edge.key == "after":
        for foe in stopped:
            foe.tripped = True
    cow = state.boons.stopped(player, state, enemy) if stopped and state.boons and enemy in stopped else 0
    healing = round(strike.damage * max(0, getattr(player, "life_steal", 0)) / 100) + round(strike.healing)
    if move == "attack" and "Mending" in getattr(player, "combat_traits", ()):
        healing += max(1, round(player.total_hp * .02))
    healing = round(healing * healing_factor(enemy, player) * getattr(player, "healing_received_multiplier", 1))
    healing = _restore(player, healing)
    d.latest_action = f"{state.hero.moves[move].name} dealt {actual_damage} damage." + (" Critical hit!" if strike.critical else "")
    if caught:
        d.latest_action += f" {title(bearer)} caught {caught}."
    if hit:
        d.latest_action += f" The others took {sum(damage for _, damage in splash)}."
    if stopped:
        d.latest_action += " Stopped its plan!" if len(stopped) == 1 else f" Stopped {len(stopped)} plans!"
    if healing:
        d.latest_action += f" Recovered {healing} HP."
    if enemy.hp > 0 and strike.notes:
        d.latest_action += " " + " ".join(strike.notes)
    d.last_battle_actor = "player"
    _record_battle_action("player", d.latest_action)
    if stopped:
        _cue("duel_interrupt")
    animate(move, "impact", amount=actual_damage, critical=strike.critical, blows=len(strike.hits), splash=splash)
    if state.ultimate >= state.full and not charged and enemy.hp > 0:
        _cue("duel_ready")
    if cow and enemy.hp > 0:
        cow = min(enemy.hp, cow)
        enemy.hp -= cow
        _record_battle_action("player", f"Moo! The interruption dealt {cow} damage.")
        animate("attack", "impact", amount=cow)
    helped = assist(state, player, enemy) if enemy.hp > 0 else None
    if helped:
        bite = min(enemy.hp, helped.damage)
        enemy.hp -= bite
        _record_battle_action("player", helped.note)
        animate(helped.kind, "impact", amount=bite)
    for foe in fight.alive:
        mirror(foe, move)
    _ring_out(fight, bool(actual_damage))
    game.goto = after_attack


# Not shown anywhere. A key the player has bound to a move keeps that move.
SECRET_KEYS = ("0", "6", "2")


def secret_turn(pressed):
    """Spend the turn on a shortcut: 0 wins, 6 leaves a two-star health, 2 leaves the least a one-star win can have."""
    from Scripts.functions import d, enemy, game, player

    d.last_battle_actor = "player"
    if pressed == "0":
        dealt = enemy.hp
        for foe in fight_of(enemy).foes:
            foe.hp = 0
        d.latest_action = f"Finishing blow dealt {dealt} damage."
        _record_battle_action("player", d.latest_action)
        animate("attack", "impact", amount=dealt)
    else:
        player.hp = max(1, round(player.total_hp * 2 / 3)) if pressed == "6" else 1
        battle_show_data(True)
    game.goto = after_attack


def battle_loop():
    from Scripts.functions import game, player, enemy
    fight = fight_of(enemy)
    fight.actor = next_turn(player, fight.alive, getattr(player, "duel_state", None))
    hero = fight.actor is None
    if fight.ground is not None:
        boons = getattr(player, "boons", None)
        if fight.ground.step(fight.actor, hero and bool(boons) and boons.unstoppable and player.hp < player.total_hp * .5):
            if hero:
                player.duel_turn += 1
                _record_battle_action("player", "The spores make you sleepy. You nod off for a turn.")
                animate("nap", "impact")
            else:
                _record_battle_action("enemy", "Falls asleep in the spores.", fight.actor)
                animate("staggered", "impact", foe=fight.actor)
            game.goto = battle_loop
            return
    if fight.beat is not None:
        if fight.beat.step(fight.alive):
            _cue("steppe_beat")
        elif fight.beat.ahead(fight.alive, 1)[0]:
            # A light tap says that the next turn is the one.
            _cue("steppe_tap")
    if hero:
        player.duel_turn += 1
        player.potion_slow = max(0, player.potion_slow-1)
        renewed = potions.turn(player)
        if renewed:
            gained = _restore(player, player.total_hp * renewed / 100 * healing_factor(enemy, player) * getattr(player, "healing_received_multiplier", 1))
            if gained:
                _record_battle_action("player", f"The Renewal Potion restored {gained} HP.")
                _cue("duel_mend", 1.12)
        journey_of(getattr(game, "expedition", None)).turn(player)
        burned = smoulder(player)
        if burned:
            _record_battle_action("enemy", f"The {'spores' if getattr(player, 'spores', False) else 'embers'} dealt {burned} damage.")
            _cue("duel_burn", vary=.05)
    game.goto = player_turn if hero else enemy_attack


def prepare_combat_state(carry=False):
    from Scripts.functions import armor, d, enemy, game, head, item, player, refresh_player_core_stats
    journey = journey_of(getattr(game, "expedition", None))
    player.boons = journey.sight()
    player.gift = journey.gift(gift_of(item))
    player.awake = str(getattr(item, "awake", "") or "")
    player.duel_state = DuelState(player, getattr(player, "duel_state", None) if carry else None)
    previous_max, previous_hp = player.total_hp, player.hp
    refresh_player_core_stats()
    # level-ups grant the new maximum's extra hp; existing damage carries forward.
    player.hp = min(player.total_hp, previous_hp + max(0, player.total_hp - previous_max))
    player.combat_traits = equipped_traits(item, armor, head)
    player.duel_turn = player.potion_slow = 0
    player.tonics = {}
    player.next_free_drink = 1
    player.av = player.embers = 0
    player.spores = False
    if "Early Night" in player.combat_traits:
        player.av = 100
    if "Bright Idea" in player.combat_traits:
        player.duel_state.ultimate = max(2, player.duel_state.ultimate)
    if "Royal Decree" in player.combat_traits:
        fight_of(enemy).foes[0].intent = "staggered"
    journey.begin(player, fight_of(enemy))
    player.duel_state.pitch_tent(player)
    if player.duel_state.edge is not None:
        player.duel_state.edge.begin(player, player.duel_state)
    if "Cannot Hear You" in player.combat_traits:
        for foe in fight_of(enemy).foes:
            if getattr(foe, "condition", "") == "Crosswind":
                foe.speed = round(foe.speed / 1.12, 1)
    d.first_turn = True
    d.latest_action = ""
    d.battle_action_history = [(fight_of(enemy).name, "They strike one after another.")] if fight_of(enemy).together else []


def start_encounter(foes):
    """Begin a fight that belongs to a journey, against foes that were made for it."""
    from Scripts.functions import d, game
    import Scripts.functions as api

    api.enemy = foes
    d.frombattle, d.last_battle_actor = True, "player"
    game.battle_reward_claimed = False
    prepare_combat_state()
    encounter_arrival()
    game.goto = battle_loop


def abandon_expedition():
    from Scripts.functions import game
    run = getattr(game, "expedition", None)
    if run is not None:
        run.abandon()
    game.expedition = None


def bank_expedition():
    from Scripts.functions import PROJECT_ROOT, game, player, record_lifetime, setting
    from Scripts.save_backups import backup_transaction
    run = getattr(game, "expedition", None)
    if run is None or not run.active:
        return
    created = []
    previous_player = vars(player).copy()
    try:
        with backup_transaction(PROJECT_ROOT):
            allocation = {}
            for drop in run.gear:
                created.append(store_gear(PROJECT_ROOT, drop, getattr(setting, "backup_count", 3),
                                          allocation=allocation))
            player.money += run.gold
            record_lifetime(player, battle_gold_earned=run.gold)
            record_feat(player, expeditions=1)
            player.save()
    except OSError:
        # a failed bank can be retried without duplicating earlier item writes.
        vars(player).clear()
        vars(player).update(previous_player)
        for path in created:
            path.unlink(missing_ok=True)
        raise
    run.gold = 0
    run.gear.clear()
    run.active = False
    game.expedition = None


def battle_decision(title, lines, options, **scene):
    """Let the player choose at the camp, where potions are sold too. scene holds what the picture needs."""
    from Scripts.Screens.battle_layout import camp_canvas, decision_target
    from Scripts.functions import animations_enabled, game, player, setting

    selected, message, hovered = 0, "", None
    animated = animations_enabled()
    opened = time.monotonic()
    drawn = None
    _stage.reset()
    while True:
        current = (selected, message, hovered)
        if animated or drawn != current:
            _stage.show(camp_canvas(title, lines, options, selected, message=message, clock=_clock(), hovered=hovered,
                                    appear=span(time.monotonic(), opened, opened + .8) if animated else 1.0, **scene))
            drawn = current
        event = key(timeout=_stage.pace(True) if animated else None, mouse=getattr(setting, "mouse_controls", False), hover=True)
        if isinstance(event, dict):
            target = decision_target(event, len(options))
            clicked = _left_click(event)
            if not clicked and event.get("event") != "move":
                continue
            hovered = target if target == "shop" else None
            if target == "shop" and clicked:
                event = "p"
            else:
                if target is not None and target != "shop":
                    selected = target
                    if clicked:
                        return selected
                continue
        if not isinstance(event, str) or event == "TIMEOUT":
            continue
        event = event.lower()
        if event in ("up", "down", "left", "right"):
            back = event in ("up", "left")
            selected = (selected + (-1 if back else 1)) % len(options)
            _cue("map_switch3" if back else "map_switch2", channel="sound")
        elif event in ("enter", "space"):
            return selected
        elif len(event) == 1 and "1" <= event <= str(len(options)):
            return int(event) - 1
        elif event == "p":
            run = getattr(game, "expedition", None)
            price = 50 + 8 * player.level
            if run is not None and run.active and run.gold >= price:
                run.gold -= price
                player.healing_potions += 1
                player.save()
                _cue("payment_success", channel="sound")
                message = f"Bought one! You have {player.healing_potions} healing potions."
            else:
                _cue("payment_failed", channel="sound")
                message = f"You need {price} carried gold."


def pick_spoil(finds, facts, place):
    """The chest opens, and the hero takes one of the finds. Returns its number."""
    from Scripts.functions import animation_rate, animations_enabled, player, setting
    from Scripts.Screens import spoils_scene as scene
    from Scripts.player_colors import color_stops

    animated, chosen, drawn = animations_enabled(), 0, None
    ready, opening = scene.ready(finds), scene.opening_cue(finds)
    waiting = scene.cues(finds) if animated else []
    rate = max(.1, animation_rate())
    stops, opened = color_stops(player), time.monotonic()
    _stage.reset()

    def show(t, taken=None):
        _stage.show(scene.spoils_canvas(finds, chosen, _clock(), t, place=place, stops=stops, facts=facts, taken=taken))

    def browse(index):
        nonlocal chosen
        if index != chosen:
            chosen = index
            _cue("duel_spoils_hop", (.9, 1.0, 1.12)[index])

    if not animated:
        _cue(opening)
    while True:
        t = (time.monotonic() - opened) * rate if animated else 99.0
        while waiting and t >= waiting[0][0]:
            _, name, pitch = waiting.pop(0)
            _cue(name, pitch)
        if animated or drawn != chosen:
            show(t)
            drawn = chosen
        event = key(timeout=_stage.pace(True) if animated else None, mouse=getattr(setting, "mouse_controls", False), hover=True)
        if event == "TIMEOUT":
            continue
        taken = False
        if isinstance(event, dict):
            index = scene.spoils_target(event, len(finds))
            if event.get("event") == "wheel" and event.get("delta"):
                browse((chosen + (-1 if event["delta"] > 0 else 1)) % len(finds))
            elif index is not None and event.get("event") in ("move", "down") and t >= ready:
                browse(index)
                taken = _left_click(event)
            if not taken and not _left_click(event):
                continue
        elif isinstance(event, str):
            event = event.lower()
            if event in ("left", "up", "right", "down", "tab"):
                browse((chosen + (-1 if event in ("left", "up") else 1)) % len(finds))
            elif len(event) == 1 and "1" <= event <= str(len(finds)):
                browse(int(event) - 1)
                taken = True
            else:
                taken = event in ("enter", "space", " ")
        if t < ready:
            # Nobody should take something before seeing what it is. The key only opens the chest faster.
            if any(name == opening for _, name, _ in waiting):
                _cue(opening)
            waiting.clear()
            opened = time.monotonic() - ready / rate
            continue
        if taken:
            break
    waiting.clear()
    find = finds[chosen]
    if find.inside is None:
        _cue(TAKE_CUES[find.kind])
        if animated:
            play_frames(scene.TAKE / rate, lambda part: show(99.0, part * scene.TAKE), skip=_skip_requested)
        return chosen
    # The sack keeps its secret until it bursts, and what was in it stays until it was seen.
    _cue("duel_sack")
    burst = [(scene.BURST, "duel_sack_open"), (scene.BURST + .12, TAKE_CUES[find.inside.kind])]

    def reveal(part):
        taken = part * scene.REVEAL
        while burst and taken >= burst[0][0]:
            _cue(burst.pop(0)[1])
        show(99.0, taken)

    if animated:
        if play_frames(scene.REVEAL / rate, reveal, skip=_skip_requested) and burst:
            _cue(burst[-1][1])
            show(99.0, scene.REVEAL)
    # A surprise is worth a look. It stays until the player goes on.
    finished = time.monotonic()
    while True:
        show(99.0, scene.REVEAL + (time.monotonic() - finished if animated else 0))
        event = key(timeout=_stage.pace(True) if animated else None, mouse=getattr(setting, "mouse_controls", False))
        if _left_click(event) if isinstance(event, dict) else isinstance(event, str) and event.lower() in ("enter", "return", "space", " "):
            return chosen


TAKE_CUES = {"gold": "duel_coins", "dust": "duel_take_dust", "gem": "duel_take_gem", "potion": "duel_pocket", "supplies": "duel_pocket",
             "gear": "duel_take_gear", "fragment": "scene_shard"}


def grant_spoil(find, run=None):
    """Hand over a find. On an expedition, gold and gear are only carried. Returns the file of new gear, or None. The caller saves."""
    from Scripts.functions import PROJECT_ROOT, player, record_lifetime, setting

    find = find.inside or find
    if find.kind == "gold":
        if run is not None:
            run.gold += find.amount
        else:
            player.money += find.amount
            record_lifetime(player, battle_gold_earned=find.amount)
    elif find.kind == "dust":
        player.dust = getattr(player, "dust", 0) + find.amount
    elif find.kind == "gem":
        player.gems = getattr(player, "gems", 0) + find.amount
    elif find.kind == "potion":
        potions.add(player, find.detail, find.amount)
    elif find.kind == "supplies":
        player.hp = min(player.total_hp, player.hp + round(player.total_hp * find.amount / 100))
        potions.add(player, "heal", find.count)
    elif run is not None:
        run.gear.append(find.drop)
    else:
        return store_gear(PROJECT_ROOT, find.drop, getattr(setting, "backup_count", 3))
    return None


def battle_rewards():
    from Scripts.functions import PROJECT_ROOT, enemy, game, player
    from Scripts.save_backups import backup_transaction
    from Scripts.Screens.canvas import GOLD, INK

    run = getattr(game, "expedition", None)
    if run is not None and not run.active:
        run = None
    fight = fight_of(enemy)
    finds = getattr(game, "battle_reward_offer", None)
    if finds is None:
        finds = game.battle_reward_offer = spoils.roll(player.level, fight.total("gold_reward"), run is not None)
    if not getattr(game, "battle_reward_claimed", False):
        facts = ((f"♥ {player.hp:,} / {player.total_hp:,}", INK), ("   ", INK), (f"◈ {run.gold:,} carried", GOLD)) if run is not None else ()
        find = finds[pick_spoil(finds, facts, getattr(fight, "place", None) or getattr(fight.foes[0], "name", "Goblin"))]
        before, created = vars(player).copy(), None
        carried = (run.gold, list(run.gear)) if run is not None else None
        try:
            with backup_transaction(PROJECT_ROOT):
                created = grant_spoil(find, run)
                player.save()
        except Exception:
            vars(player).clear()
            vars(player).update(before)
            if run is not None:
                run.gold, run.gear[:] = carried
            if created is not None:
                created.unlink(missing_ok=True)
            raise
        game.battle_reward_claimed = True
    if run is not None:
        game.goto = expedition_camp
    else:
        return_from_adventure()


def _camp_decision(*lines, **scene):
    """Ask at the campfire. Ambience loops, so the fire is put out on every way out."""
    _cue("duel_camp", channel="ambient")
    try:
        return battle_decision(*lines, **scene)
    finally:
        _cue("STOP duel_camp", channel="sound")


def expedition_camp():
    from Scripts.functions import EnemyData, game, player, setting
    run = getattr(game, "expedition", None)
    if run is None or not run.active:
        return_from_adventure()
        return
    if run.complete:
        bank_expedition()
        return_from_adventure()
        return
    next_stage = run.stage + 1
    upcoming = run.foe(next_stage, player.level, EnemyData, setting.battle_difficulty)
    gang = fight_of(upcoming)
    choice = _camp_decision("CAMP · LEAVE OR PUSH ON?", [
        f"Cleared {run.stage + 1} / {run.length} encounters.",
        f"Health {player.hp} / {player.total_hp}; potions {potions.total(player)}.",
        f"At risk: {run.gold} gold and {len(run.gear)} pieces of gear.",
        "Defeat, forfeit or closing the game loses unbanked loot. XP stays.",
        f"NEXT: Lv{upcoming.level} {gang.name} · {upcoming.personality}",
        f"HP {gang.total('hp')} · ATK {upcoming.attack} · DEF {upcoming.defense}%",
        f"Encounter condition: {upcoming.condition}",
        f"Camp shop: Healing Potion for {50 + 8 * player.level} carried gold.",
    ], [("Continue", "Your health carries over. Risk and loot grow."),
        ("Cash out", "Bank your gold and gear, then head home.")],
        run=run, upcoming=upcoming, player=player, price=50 + 8 * player.level)
    if choice == 1:
        bank_expedition()
        return_from_adventure()
        return
    if not run.advance():
        return
    from Scripts import functions
    functions.enemy = upcoming
    prepare_combat_state(carry=True)
    game.battle_reward_claimed = False
    encounter_arrival()
    game.goto = battle_loop


def return_from_adventure():
    from Scripts.Screens.main_menu import mainmenu
    from Scripts.functions import game
    reset_effects(name="death")
    reset_effects(name="low_health")
    game.goto = mainmenu
