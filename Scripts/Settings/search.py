from functools import lru_cache
import difflib
import re

from Scripts.Settings.schema import SETTINGS_PAGES, CATEGORY_NAMES, SOUND_CATEGORY

# names aren't always what you remember, so try these too
SEARCH_TERMS = {
    # battles
    "battle_difficulty": "easy normal hard extreme enemy strength challenge combat difficulty enemies",
    "battle_turn_delay": "wait pause delay time seconds battle turn pacing combat speed",
    "player_health_display": "my hp player health hit points number bar healthbar life",
    "battle_details": "basic detailed battle info information stats damage combat details",
    "battle_log": "hide turn off remove battle combat action log messages text space bigger view arena",
    "battle_short_action_log": "shorten compact battle messages combat log action text",
    "victory_celebration": "win winning victory reward stars celebration animation level small normal regular extreme minimal end battle",
    # look and feel
    "number_format": "numbers commas digits thousand million billion compact full k m b rounding",
    "battle_health_display": "enemy hp health hit points healthbar bar number monster life",
    "rainbow_text": "rainbow colorful colourful colours colors spectrum multicolor text letters",
    "text_shine": "shine shining glow shimmer sparkle sweep highlight bright text letters",
    "max_fps": "max fps frame rate framerate frames per second smooth smoothness performance lag stutter limit cap speed test benchmark hz",
    "animation_speed": "animation animations speed fast faster slow slower multiplier playback timing 0.5x 1x 2x",
    "menu_transitions": "transition transitions screen wipe fade menu switching movement",
    "disable_startup_animation": "skip profile selection load active latest current save profile launch menu",
    # sound and music
    "master": "master volume loudness all overall audio sound quiet louder softer",
    "disable_audio_completely": "mute silent silence disable audio off all sound",
    "music": "music songs soundtrack bgm volume background tunes",
    "sound": "ui menu interface sound effects reward volume clicks buttons",
    "menu_feedback_sounds": "click clicks navigation buttons menu feedback sound toggle beep",
    "sfx": "sfx effects combat battle attack hit hits damage sound volume",
    "ambient": "ambient ambience atmosphere environmental background sound volume",
    "test_audio": "test audio sound speaker speakers headphones check preview beep play",
    # keys
    "back": "back return exit leave menu key keyboard binding shortcut",
    "confirm": "confirm accept enter submit yes key keyboard binding shortcut",
    "deny": "cancel deny reject escape esc no key keyboard binding shortcut",
    "attack": "attack hit normal strike damage battle key keyboard binding shortcut",
    "skill": "skill ability special battle key keyboard binding shortcut",
    "ult": "ultimate ult super special ability battle key keyboard binding shortcut",
    "heal": "heal healing potion restore hp health battle key keyboard binding shortcut",
    "forfeit": "forfeit surrender give up quit flee escape battle key keyboard shortcut",
    # accessibility
    "high_contrast_colors": "high contrast visibility readable legibility bright palette colorblind colours colors",
    "simplify_tutorials": "simple simplify tutorials help easy explanations instructions tips",
    "reduce_motion": "reduce motion accessibility disable animations static movement stop animation",
    "flash_effects": "flash flashes flashing flicker bright screen effects accessibility",
    "confirmation_method": "single double tap press once twice confirmation hold safety delete salvage",
    "confirmation_hold_duration": "hold duration confirmation time seconds long press delete upgrade",
    "auto_advance_dialogue": "auto advance dialogue dialog continue text speech talking automatically",
    # inventory
    "sort_items_automatically": "sort sorting auto automatically organize organise inventory bag equipment items",
    "inventory_sorting": "sort by criteria order inventory bag rarity name level sorting",
    "inventory_sort_order": "ascending descending 1 to 100 100 to 1 a z alphabetical rarity levels",
    "remember_last_inventory_selection": "remember last selected selection item inventory bag position cursor session",
    "compare_equipped_item": "compare comparison equipped wearing gear better worse upgrade equipment inventory",
    "weapon_comparison_metric": "weapon compare comparison metric damage average critical crit normal dps",
    "item_level_up_mode": "upgrade upgrading level up equipment item one all bulk multiple levels",
    # controls
    "scroll_sensitivity": "mouse wheel scroll speed sensitivity slow scrolling rate multiplier",
    "mouse_controls": "mouse pointer clicking clicks cursor wheel scroll touchpad trackpad controls",
    "menu_up": "up arrow navigation menu movement key keyboard binding",
    "menu_down": "down arrow navigation menu movement key keyboard binding",
    "menu_left": "left arrow navigation menu movement key keyboard binding",
    "menu_right": "right arrow navigation menu movement key keyboard binding",
    # saves and developer tools
    "browse_backups": "backup backups count retention automatic autosave manual create delete recover restore preview deleted profiles snapshot archive",
    "clear_screen_setup": "clear screen setup screensetup speed test benchmark fps window check size frame first start again",
    "clear_setup": "clear setup welcome first start intro dialogue new save again",
    "reset_daily": "reset daily day countdown countdowns timer cooldown charges covered trade goblin goods knight gem again",
    "reset_item_levels": "reset item items weapon weapons gear level levels refinement refine 1 one back",
    "export_save": "export save bench file transfer move copy sync website browser web another computer",
    "import_save": "import save bench file transfer move copy sync website browser web load another computer",
    "debug_shortcuts": "developer extra shortcuts debug cheats console terminal data editor modify test testing menu duplicate item erase delete ctrl x d t k",
    "reset_settings": "reset settings default defaults factory restore preferences options keybinds start over",
}


def search_words(text):
    text = str(text).casefold().replace('_', ' ')
    return ' '.join(re.findall(r'\w+', text))


@lru_cache(maxsize=1)
def _search_index():
    index_rows = []
    for category, page in enumerate(SETTINGS_PAGES):
        items = list(page)
        if CATEGORY_NAMES[category] == "Save & data":
            from Scripts.Settings.save_data import BACKUP_COUNT
            items.append(BACKUP_COUNT)
        if category == SOUND_CATEGORY - 1:
            items.append({
                'name': 'Test audio', 'attr': 'test_audio', 'type': 'action',
                'description': 'Play the configured audio test sound.',
                'accepted': ['Enter', 'Click'],
            })
        for index, item in enumerate(items):
            name = search_words(item['name'])
            aliases = search_words(SEARCH_TERMS.get(item['attr'], ''))
            description = search_words(item.get('description', ''))
            category_name = search_words(CATEGORY_NAMES[category])
            attr = search_words(item['attr'])
            choices = search_words(' '.join(str(choice) for choice in item.get('choices', [])))
            fields = ((name, 20), (aliases, 12), (attr, 8), (description, 4), (category_name, 3), (choices, 3))
            index_rows.append((category, index, item, name, fields))
    return tuple(index_rows)


def clear_search_cache():
    """Call after changing schema text, aliases or localization at runtime."""
    _search_index.cache_clear()
    _find_settings.cache_clear()


def find_settings(query):
    # Return a fresh list so navigation code cannot mutate cached rankings.
    return list(_find_settings(search_words(query)))


@lru_cache(maxsize=64)
def _find_settings(query):
    if not query:
        return ()
    words = query.split()
    matches = []
    for category, index, item, name, fields in _search_index():
        score = 0
        found = True
        for word in words:
            word_score = 0
            for text, weight in fields:
                if word in text:
                    word_score = max(word_score, weight)
            if word_score == 0:
                # allow a small typo too
                for text, weight in fields[:2]:
                    for candidate in text.split():
                        if len(word) >= 4 and difflib.SequenceMatcher(None, word, candidate).ratio() >= 0.8:
                            word_score = max(word_score, weight // 2)
            if word_score == 0:
                found = False
                break
            score += word_score
        if not found:
            continue
        if query == name:
            score += 100
        elif name.startswith(query):
            score += 60
        elif query in name:
            score += 40
        matches.append((score, category, index, item))

    matches.sort(key=lambda result: (-result[0], result[1], result[2]))
    return tuple(matches)
