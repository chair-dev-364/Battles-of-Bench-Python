"""Village 5: replay pictures and sounds, never gameplay actions."""
from Scripts import functions as api
from Scripts.console_input import key
from Scripts.Screens.canvas import GOLD, INK, MINT, MUTED, WIDTH, Canvas, Stage, draw_title, hint, play_frames

TOP, ROWS = 10, 21
PAPER, SELECTED = (18, 21, 34), (55, 49, 44)


def catalog():
    # Keep the optional scenes out of village startup.
    from Scripts.Tools import combat_previews, forge_previews, result_previews, town_previews

    return [(name, tuple(clips)) for module in (result_previews, forge_previews, combat_previews, town_previews)
            for name, clips in module.groups()]


def _first(index, count):
    return max(0, min(index - ROWS // 2, count - ROWS))


def _menu(background, groups, group, chosen):
    canvas = Canvas(background)
    name, clips = groups[group]
    canvas.box(8, 15, 32, 48, MUTED, "Categories", MINT, back=PAPER)
    canvas.box(8, 50, 32, 112, MUTED, name, GOLD, back=PAPER)
    start = _first(group, len(groups))
    for index in range(start, min(start + ROWS, len(groups))):
        label, entries = groups[index]
        row = TOP + index - start
        if index == group:
            canvas.clear(row, 16, row, 47, (30, 59, 62))
            canvas.put(row, 17, "›", MINT, True)
        canvas.put(row, 19, label, MINT if index == group else INK, index == group)
        canvas.right(row, 45, str(len(entries)), MUTED)
    start = _first(chosen, len(clips))
    for index in range(start, min(start + ROWS, len(clips))):
        clip, row = clips[index], TOP + index - start
        if index == chosen:
            canvas.clear(row, 51, row, 111, SELECTED)
            canvas.put(row, 52, "›", GOLD, True)
        canvas.put(row, 54, str(index + 1).rjust(2), MUTED)
        canvas.put(row, 58, clip.title, GOLD if index == chosen else INK, index == chosen)
        canvas.right(row, 109, f"{clip.seconds:.1f} s", MUTED)
    canvas.right(32, 109, f" {chosen + 1} / {len(clips)} ", GOLD)
    keys = [("← →", "category"), ("↑ ↓", "scene"), ("Enter", "play"), ("1–9", "play by number"), ("P", "play category")]
    if group == 0:
        keys.append(("C", "custom level up"))
    hint(canvas, 35, 1, WIDTH, [*keys, ("Esc", "village")])
    return canvas


def _play(stage, clip, *, playlist=False):
    """Return False to stop a playlist. Never dispatch keys to the depicted screen."""
    animated = api.animations_enabled()
    cue = 0
    stopped = False

    def draw(part):
        nonlocal cue
        t = clip.seconds * part
        while animated and cue < len(clip.cues) and clip.cues[cue][0] <= t:
            api.sound(clip.cues[cue][1], channel="sfx")
            cue += 1
        stage.show(clip.draw(t))

    def pressed(wait):
        nonlocal stopped
        event = key(timeout=wait, mouse=api.setting.mouse_controls)
        if isinstance(event, dict):
            return event.get("event") == "down" and event.get("button") == "left"
        if not isinstance(event, str) or event == "TIMEOUT":
            return False
        stopped = event.lower() in ("esc", api.bind.back.lower())
        return True

    if animated:
        if play_frames(clip.seconds / max(.1, api.animation_rate()), draw, skip=pressed) or playlist:
            return not stopped
    else:
        draw(clip.still)
    while not pressed(None):
        pass
    return not stopped


def _custom_level():
    from Scripts.Tools.result_previews import level_up

    def number(prompt, low, high):
        api.cls()
        return api.read_terminal_input(3, 1, prompt=f"Preview only · {prompt} ({low}–{high}, Esc cancels): ",
                                       expect="int", min_val=low, max_val=high, max_len=len(str(high)), cancelable=True)

    before = number("Level before", 1, api.CHARACTER_MAX_LEVEL - 1)
    if before is not None:
        after = number("Level after", before + 1, api.CHARACTER_MAX_LEVEL)
        if after is not None:
            return level_up(before, after)


def test_menu():
    from Scripts.Screens.main_menu import mainmenu
    from Scripts.Screens.village_scene import village_canvas

    groups = catalog()
    stage = Stage(popups=False)
    background = village_canvas(2, "night", labels=False).fade(.55)
    draw_title(background, 2, 1, "Test menu", GOLD, right=WIDTH)
    background.center(6, 1, WIDTH, f"{sum(len(clips) for _, clips in groups)} previews  ·  Nothing here changes your game.", INK, True)
    background.clear(34, 1, 36, WIDTH, PAPER)
    group, chosen, shown = 0, 0, None
    while True:
        if shown != (group, chosen):
            stage.show(_menu(background, groups, group, chosen))
            shown = group, chosen
        clips = groups[group][1]
        event = key(mouse=api.setting.mouse_controls, hover=True)
        if isinstance(event, dict):
            x, row = event.get("x", -1) + 1, event.get("y", -1) + 1 - TOP
            clicked = event.get("event") == "down" and event.get("button") == "left"
            if event.get("event") == "wheel":
                delta = -1 if event["delta"] > 0 else 1
                event = ("left", "right")[delta > 0] if x <= 48 else ("up", "down")[delta > 0]
            elif clicked and 16 <= x <= 47 and 0 <= row < ROWS:
                index = _first(group, len(groups)) + row
                if index < len(groups) and group != index:
                    group, chosen = index, 0
                continue
            elif (clicked or event.get("event") == "move") and 51 <= x <= 111 and 0 <= row < ROWS:
                index = _first(chosen, len(clips)) + row
                if index < len(clips):
                    chosen = index
                    if clicked:
                        event = "enter"
        if not isinstance(event, str) or event == "TIMEOUT":
            continue
        event = event.lower()
        if event in ("left", "right", "tab"):
            group, chosen = (group + (-1 if event == "left" else 1)) % len(groups), 0
        elif event in ("up", "down"):
            chosen = (chosen + (-1 if event == "up" else 1)) % len(clips)
        elif event in ("esc", api.bind.back.lower()):
            api.game.goto = mainmenu
            return
        elif event == "p":
            for chosen, clip in enumerate(clips):
                if not _play(stage, clip, playlist=True):
                    break
            shown = None
        elif event == "c" and group == 0:
            clip = _custom_level()
            stage.reset()
            if clip:
                _play(stage, clip)
            shown = None
        else:
            if len(event) == 1 and "1" <= event <= "9" and int(event) <= len(clips):
                chosen = int(event) - 1
            elif event not in ("enter", "return", "space", " ", api.bind.confirm.lower()):
                continue
            _play(stage, clips[chosen])
            shown = None
