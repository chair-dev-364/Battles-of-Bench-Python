"""Buying fragments at Fragment™ Corp. and potions at BigHardⓇ Tech."""
import random
import time

from Scripts import potions
from Scripts.console_input import key
from Scripts.Screens import shop_scene as scene
from Scripts.Screens.canvas import Stage, play_frames
from Scripts.Screens.potion_menu import pick_potion
from Scripts.Screens.rooms import Replay, explore

STORIES = {
    "fragments": {"back": "Back out to the promenade.", "1": "One random piece. What it is, only the machine knows.",
                  "5": "Five random pieces. The machine hums a little louder.", "10": "Ten random pieces. The lights flicker when you press this one."},
    "potions": {"back": "Back out to the promenade.", "1": "One potion, still cold.", "5": "A handy box of five.",
                "10": "Ten potions. The helper calls this the adventurer's breakfast.", "menu": "The helper knows seven recipes, and is proud of six."},
}


def price_of(kind, amount, level, brew="heal"):
    """Gold for an order. Potions cost less than at a camp, and a box a little less again."""
    if kind == "fragments":
        return (150 + 12 * level) * amount
    return round((40 + 6 * level) * potions.POTIONS[brew].worth * amount * {1: 1, 5: .95, 10: .9}[amount])


def buy(kind, amount, brew="heal"):
    """Pay and store the goods in one save. Returns the pieces, or None when gold is short."""
    from Scripts import functions as api
    from Scripts.achievements import record_feat
    from Scripts.save_backups import backup_transaction

    player = api.player
    price = price_of(kind, amount, player.level, brew)
    if player.money < price:
        return None
    before, created = vars(player).copy(), []
    pieces = [api.create_fragment() for _ in range(amount)] if kind == "fragments" else [None] * amount
    try:
        with backup_transaction(api.PROJECT_ROOT):
            if kind == "fragments":
                for piece in pieces:
                    created.append(api.PROJECT_ROOT / "Items" / "Fragments" / f"item{api.spawn_fragment(piece)}.txt")
                record_feat(player, fragments_bought=amount)
            else:
                potions.add(player, brew, amount)
            player.money -= price
            player.save()
    except OSError:
        # Nothing is paid unless everything arrived.
        vars(player).clear()
        vars(player).update(before)
        for path in created:
            path.unlink(missing_ok=True)
        raise
    return pieces


def _shown(pieces, hero_level):
    from Scripts.functions import FRAGMENT_SETS, format_fragment_stat, item_stat_preview

    result = []
    for piece in pieces:
        if piece is None:
            result.append(None)
            continue
        tint = scene.TINTS[list(FRAGMENT_SETS).index(piece.set_name) % len(scene.TINTS)]
        value = item_stat_preview(piece, "Fragments", piece.level, hero_level=hero_level)
        result.append(dict(set=piece.set_name, slot=piece.slot, tint=tint, stat=format_fragment_stat(piece.main_stat, value, signed=True).replace("Crit Damage", "Crit DMG")))
    return result


def _shop(kind):
    from Scripts.functions import animation_rate, animations_enabled, bind, format_number, game, player, setting, sound
    from Scripts.player_colors import color_stops
    from Scripts.Screens.inventory_screen import inventory_item_count
    from Scripts.Screens.travel import evergreen_city
    from Scripts.Settings.key_labels import settings_key_label

    player.load()
    shop, animated, back = scene.SHOPS[kind], animations_enabled(), settings_key_label(bind.back)
    stories, opened, last, stage = STORIES[kind], time.monotonic(), {}, Stage()
    look = dict(stops=color_stops(player), back="Esc" if bind.back == "esc" else f"{back}/Esc")
    refused, read = "", Replay(key)
    # What the machines pour. It starts with the potion the hero has at hand.
    brew = potions.POTIONS.get(getattr(player, "potion_choice", "heal"), potions.HEAL) if kind == "potions" else None
    order = lambda amount: (kind, amount, brew.key) if brew else (kind, amount)
    price = lambda amount: price_of(kind, amount, player.level, brew.key if brew else "heal")
    target = lambda event: scene.shop_target(kind, event)

    def dress(name, walk):
        owned = inventory_owned()
        look.update(chosen=name, hero=walk.place, left=walk.left, walking=walk.walking, story=stories[name], facts=(
            ("◈", "Gold", format_number(player.money), (255, 207, 112)), (*owned, shop["tone"])))
        look["detail"], look["brew"] = (), brew
        if name == "menu":
            look["detail"] = (("The machines pour whatever you pick.", (174, 180, 196)),)
        elif name != "back":
            look["detail"] = scene.price_words(price(int(name)), player.money, format_number, shop["tone"])
        if refused:
            look["detail"] = ((refused, (255, 150, 150), True),)

    stock = [inventory_item_count("Fragments")]

    def inventory_owned():
        if kind == "fragments":
            return "◇", "Your fragments", format_number(stock[0])
        return brew.icon, f"Your {brew.short.lower()} potions", format_number(potions.owned(player, brew.key))

    def draw(state, clock):
        nonlocal refused
        if state["chosen"] != last.get("name"):
            refused = ""
        last.update(name=state["chosen"], walk=state["walk"])
        dress(state["chosen"], state["walk"])
        return scene.shop_canvas(kind, look, clock)

    def pressed(wait):
        event = key(timeout=wait, mouse=getattr(setting, "mouse_controls", False))
        if isinstance(event, dict):
            return event.get("event") == "down" and event.get("button") == "left"
        return isinstance(event, str) and event != "TIMEOUT"

    def recipes():
        """Let the helper show every recipe."""
        nonlocal brew, refused
        now = time.monotonic() - opened if animated else 0.0
        dress("menu", last["walk"])
        entries = []
        for potion in potions.POTIONS.values():
            one = price_of(kind, 1, player.level, potion.key)
            entries.append((potion, potions.owned(player, potion.key), True, (("One for ", (174, 180, 196)), (f"◈ {format_number(one)} gold", (255, 207, 112), True),
                                                                            (", less in a box", (174, 180, 196)))))
        picked = pick_potion(scene.shop_pixels(kind, look, now), "Recipes", entries, brew.key, held=brew.key,
                             keys=(("← →", "look"), ("Enter", "fill the machines"), ("Esc", "back")))
        if picked:
            if picked[0] != brew.key:
                sound("scene_vend", channel="sfx")
            brew, refused = potions.POTIONS[picked[0]], ""

    def arrive(name):
        nonlocal refused
        if name == "back":
            return False
        if name == "menu":
            last.setdefault("walk", None)
            recipes()
            return True
        amount = int(name)
        last.setdefault("walk", None)
        try:
            pieces = buy(*order(amount))
        except OSError:
            refused = "Could not save the purchase. Nothing was paid."
            sound("scene_refuse", channel="sfx")
            return True
        if pieces is None:
            refused = f"You need {format_number(price(amount) - player.money)} more gold."
            sound("payment_failed", channel="sfx")
            return True
        stock[0] = inventory_item_count("Fragments")
        refused = ""
        walk = last["walk"]
        walk.place, walk.left, walk.walking = next(spot.stand for spot in scene.SPOTS[kind] if spot.name == name), False, False
        bought = dict(size=scene.AMOUNTS.index(amount), pieces=_shown(pieces, player.level))
        dress(name, walk)
        look["story"] = f"{amount} new {brew.name if brew else shop['thing']}{'' if amount == 1 else 's'}!"
        look["detail"] = (("They are waiting in your storeroom." if amount > 1 else "It is waiting in your storeroom.", (174, 180, 196)),)
        length = scene.goods_time(amount, kind)
        stage.reset()
        sound("scene_vend", channel="sfx")
        chimes = scene.goods_cues(amount, kind) if animated else []

        def moment(t):
            while chimes and t >= chimes[0][0]:
                _, name, pitch = chimes.pop(0)
                sound(f"{name} {pitch:.3f}", channel="sfx")
            stage.show(scene.shop_canvas(kind, look, time.monotonic() - opened if animated else 0.0, bought, t))

        if animated:
            play_frames(length / max(.1, animation_rate()), lambda part: moment(part * length), skip=pressed)
        chimes.clear()
        read.linger(lambda: moment(length + 9), stage.pace, target, str(amount), animated=animated, mouse=getattr(setting, "mouse_controls", False))
        random.shuffle(PRAISE)
        stories[name] = PRAISE[0]
        return True

    praise_kept = dict(stories)
    try:
        explore(read, draw, scene.SPOTS[kind], target, start="1", arrive=arrive)
    finally:
        stories.clear()
        stories.update(praise_kept)
    sound("scene_door", channel="sfx")
    game.city_from = {"fragments": 0, "potions": 2}[kind]
    game.goto = evergreen_city


PRAISE = ["A pleasure doing business. Another?", "The helper gives you a small salute.", "Your receipt is longer than your sword."]


def fragment_corp():
    _shop("fragments")


def bighard_tech():
    _shop("potions")
