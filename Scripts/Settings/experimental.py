"""Options for trying things again, and settings for unfinished features."""


def _action(name, attr, description):
    return {"name": name, "attr": attr, "type": "action", "default": "", "persistent": False, "description": description, "accepted": ["Enter", "Click"]}


SETTINGS = [
    _action("Clear the window check", "clear_screen_setup", "Shows the window check and the speed test again the next time you start the game."),
    _action("Clear the first setup", "clear_setup", "Shows the welcome again the next time you start the game. It begins a new save on the first free shelf and leaves your other saves alone."),
    _action("Reset all item levels", "reset_item_levels", "Puts every item of the current save back to level 1, and weapons to refinement 1. Awakenings are undone. Nothing is refunded. A backup is made first."),
    _action("Reset all daily countdowns", "reset_daily", "Gives back every daily charge at once: covered trades, goblin deliveries and the knight's gems. The goblins also bring new goods."),
]


def clear_setup_file(name):
    """Forget one finished setup step. Returns whether it had been finished."""
    from Scripts.functions import PROJECT_ROOT

    path = PROJECT_ROOT / "General" / f"{name}.txt"
    done = path.exists()
    path.unlink(missing_ok=True)
    return done


def reset_daily():
    """Give the current save all of its daily charges back. Returns how many events had been used."""
    from Scripts import daily, functions as api
    from Scripts.wares import today

    player = api.player
    player.load()
    before = dict(getattr(player, "feats", None) or {})
    count = daily.reset(player, today())
    if count:
        try:
            player.save()
        except OSError:
            player.feats = before
            raise
    return count


def _before_refining(weapon):
    """Undo one refinement of a weapon's base attack and critical damage."""
    from Scripts import functions as api

    rate, atk = 1 + api.WEAPON_REFINEMENT_ATK_RATE, int(weapon.atk)
    guess = round(atk / rate)
    weapon.atk = next((base for base in (guess, guess - 1, guess + 1) if base > 0 and max(base + 1, round(base * rate)) == atk), max(1, guess))
    weapon.atkcrit = round(weapon.atkcrit - api.WEAPON_REFINEMENT_CRIT_DAMAGE, 6)
    weapon.refine -= 1


def reset_item_levels():
    """Put the current save's items back to level 1. Returns (changed, unreadable)."""
    from Scripts import awakening, functions as api
    from Scripts.save_backups import backup_transaction, create_backup

    changes, unreadable = [], 0
    for category in ("Weapons", "Bodywear", "Helmets", "Fragments"):
        for path in sorted((api.PROJECT_ROOT / "Items" / category).glob("item*.txt")):
            try:
                line, identity = api.read_item_record(path)
                loaded = api.read_inventory_item(path.stem[4:], category)
            except (OSError, ValueError, TypeError, IndexError):
                unreadable += 1
                continue
            before = line.strip()
            loaded.level = min(1, loaded.level)
            if category == "Weapons":
                awakened = awakening.effect_of(loaded) is not None
                awakening.undo(loaded)
                while loaded.refine > 1:
                    _before_refining(loaded)
                parts = before.split(";;")
                parts[3:6] = str(loaded.level), str(loaded.atk), str(loaded.atkcrit)
                if awakened:
                    # Cards that are paid for but not chosen yet stay where they are.
                    parts[1] = loaded.rarity
                    del parts[13:]
                if len(parts) > 12:
                    parts[12] = str(loaded.refine)
            elif category == "Fragments":
                # Substats come with every fifth level, so level 1 has none.
                for name in [name for name in vars(loaded) if name.startswith("substat")]:
                    delattr(loaded, name)
                parts = api.fragment_item_parts(loaded)
            else:
                parts = api._armor_item_parts(loaded, category)
            after = ";;".join(parts)
            if after != before:
                changes.append((path, after + (f"\ngear-id={identity}" if identity else "")))
    if changes:
        create_backup(api.PROJECT_ROOT, "Before resetting item levels", manual=True)
        with backup_transaction(api.PROJECT_ROOT):
            for path, text in changes:
                api.write_file(str(path), text)
        api.refresh_player_core_stats(reload_equipment=True)
    return len(changes), unreadable
