"""Deterministic forge and market checks for the balance worker."""
from types import SimpleNamespace


def check_prices():
    """Check every equipment gate without changing the worker's hero or inventory."""
    from Scripts import encounters, functions as game, wares

    rarities = game.ITEM_RARITY_VALUES.keys() | game.ITEM_UPGRADE_BASE_COSTS.keys() | wares.SIMILAR.keys()
    for category in wares.CATEGORIES:
        maximum = game.get_item_max_level(category)
        for rarity in sorted(rarities):
            item = SimpleNamespace(level=0, rarity=rarity, level_power=.04)
            previous, _ = game.item_salvage_rewards(item, category)
            total = 0
            for target in range(1, maximum + 1):
                case = category, rarity, target
                first = max(1, game.required_player_level_for_item(target, category))
                raw = game.item_upgrade_cost_for_level(item, target, category)
                full = game.item_upgrade_cost(item, category, 1, hero_level=first)
                best = game.item_upgrade_cost(item, category, 1, hero_level=game.CHARACTER_MAX_LEVEL)
                if full != raw or best != (raw // 2 if maximum - target > 2 else raw):
                    raise AssertionError(('upgrade', case, raw, full, best))
                total += best
                item.level = target
                gold, _ = game.item_salvage_rewards(item, category)
                goblin = encounters.road_foe(0, first, SimpleNamespace)
                card = round(goblin.gold_reward * .5)
                if gold > card * 3 // 4 or not 0 <= gold - previous < raw // 2:
                    raise AssertionError(('salvage', case, previous, gold, card, raw))
                previous = gold
                if rarity in wares.RARITIES:
                    growth, critical, _ = wares.RARITIES[rarity]
                    kind, name, story = wares.GOODS[category][0]
                    parts = wares._fields(category, kind, rarity, name, target, 100, critical, story, 'None', growth)
                    asking = wares.price(category, parts, first)
                    if asking <= gold:
                        raise AssertionError(('market', case, asking, gold))
            item.level = 0
            if game.item_upgrade_cost(item, category, maximum, hero_level=game.CHARACTER_MAX_LEVEL) != total:
                raise AssertionError(('batch price', category, rarity))

    fragment = SimpleNamespace(level=1, slot='Ring')
    dust = sum(game.item_upgrade_cost_for_level(fragment, n, 'Fragments') for n in range(2, game.FRAGMENT_MAX_LEVEL + 1))
    if game.item_upgrade_cost(fragment, 'Fragments', game.FRAGMENT_MAX_LEVEL - 1) != dust:
        raise AssertionError('Fragment dust must be the full sum of individual levels')
