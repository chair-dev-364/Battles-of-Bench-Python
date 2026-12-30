"""Workshop films, using local gear and only the painting side of the dialogs."""
from dataclasses import replace
from functools import cached_property, lru_cache
from types import SimpleNamespace

from Scripts import awakening, functions as game
from Scripts.Screens import awaken_scene as wake, batch_upgrade as batch, cave_cards
from Scripts.Screens import forge_scene as forge, gear_scene as gear
from Scripts.Screens.armoury import armoury_walls
from Scripts.Screens.canvas import GOLD, INK, MINT, MUTED, Canvas, draw_title, mix, span
from Scripts.Screens.gear_dialog import GearDialog, batch_cues
from Scripts.Screens.inventory_screen import inv_type_icon
from Scripts.Tools.preview import Clip


def _item(kind, name, rarity, level):
    item = SimpleNamespace(type_raw=kind, name=name, rarity=rarity, level=level,
                           atk=84, defense=48, level_power=.08, atkcrit=30)
    item.icon = inv_type_icon(item)
    if kind in ('ring', 'necklace', 'bracelet'):
        item.slot, item.main_stat, item.main_stat_value = kind.title(), 'HP', 120
    return item


def _notes(cues):
    return tuple((at, name if pitch == 1 else f'{name} {pitch:.3f}') for at, name, pitch in cues)


def _batch(category, items, rolls):
    maximum = game.get_item_max_level(category)
    limit = maximum - min(item.level for item in items)
    levels = min(10, limit)
    rows = batch.quote(((category, n, item, maximum - item.level) for n, item in enumerate(items, 1)), levels, hero_level=100)
    if category == 'Fragments':
        rows = [replace(row, rolled=rolls[:row.substats]) for row in rows]
    cost, added = batch.totals(rows)
    left = 4500 if category == 'Fragments' else 75000
    recap = dict(levels=added, cost=cost, left=left, power=sum(row.power for row in rows),
                 substats=sum(row.substats for row in rows), number=game.format_number)
    opening, gather = .6, 1.75
    cues = [(0, 'forge_open'), (opening, 'forge_gather')]
    blows = []
    bloom = opening + gather
    for index in range(3):
        hit = bloom + (.3 if index else .22)
        end = hit + (.34 if index < 2 else .5)
        blows.append((bloom, hit, end))
        cues.append((hit, f'forge_strike_{index + 1}'))
        bloom = end
    cues.append((bloom, 'forge_bloom'))
    count = min(len(rows), forge.RECAP_PAGE)
    cues.extend(_notes((bloom + 2.6 * forge.landing(i, count), 'forge_chime', batch.CHIMES[i % len(batch.CHIMES)])
                       for i in range(count)))

    @lru_cache(maxsize=1)
    def preview(t):
        return forge.preview_canvas(rows, category, levels, limit, 0, cost + left, clock=t,
                                    appear=t / opening, number=game.format_number)

    def draw(t):
        if t < opening:
            return preview(t)
        if t < opening + gather:
            return forge.gather_canvas(preview(opening), rows, category, 0, (t - opening) / gather, t)
        for index, (start, hit, end) in enumerate(blows):
            if t < hit:
                return forge.strike_canvas(rows, added, index, 'raise', span(t, start, hit), t)
            if t < end:
                return forge.strike_canvas(rows, added, index, 'hit', span(t, hit, end), t)
        if t < bloom + 2.6:
            return forge.bloom_canvas(rows, category, recap, (t - bloom) / 2.6, t)
        return forge.recap_canvas(rows, category, recap, 0, clock=t)

    return Clip('Upgrade all ' + forge.WORDS[category][0], bloom + 3.4, draw, tuple(cues), still=.95)


class _Panel(GearDialog):
    """Supply the fields read by GearDialog.canvas without opening a stage or inventory."""
    def __init__(self, category, items, action, **facts):
        self.category, self.items, self.item = category, items, items[0]
        self.action, self.effect = action, 'strike' if action == 'upgrade' else action
        self.selected, self.hovered = 1, None
        self.new, self.gained = 0, 1
        self.facts = self.previous = dict(category=category, tint=wake.tint_of(self.item.rarity),
                                         confirm='Enter', back='B', message='', number=game.format_number, **facts)

    @cached_property
    def room(self):
        return armoury_walls(self.category, plain=True)

    @cached_property
    def list(self):
        canvas = Canvas()
        canvas.pixels(1, 1, self.room)
        draw_title(canvas, 2, 3, forge.WORDS[self.category][0].title(), self.facts['tint'], right=124)
        for i, item in enumerate(self.items):
            forge._gear_card(canvas, forge.CARD_ROW + 3 * i, *forge.RIGHT, item, [(f'↑{item.level}', INK)],
                             room=34, edge=GOLD if not i else MUTED)
        return canvas


def _upgrade(category, items, gained, rolls=()):
    item = items[0]
    maximum = game.get_item_max_level(category)
    room = maximum - item.level
    stat, before = batch._stats(item, category, item.level, hero_level=100)
    after = batch._stats(item, category, min(maximum, item.level + 1), hero_level=100)[1]
    panel = _Panel(category, items, 'upgrade', maximum=maximum, levels=1, room=room, best=room, typed='',
                   stat=stat, before=before, after=after, owned_substats=rolls, substats=0,
                   cost=game.item_upgrade_cost(item, category, 1, hero_level=game.CHARACTER_MAX_LEVEL), wallet=75000)
    panel.gained, panel.new = gained, len(rolls)
    pitch = .88 + .3 * (item.level - 1) / (maximum - 1)
    cues = _notes(gear.strike_cues(gained, pitch))
    cues += tuple((gear.strike_length(gained) + gear.NEXT * i, f'forge_substat_{i + 1}') for i in range(panel.new))
    title = f'{item.name} +{gained}'
    if rolls:
        title = f'{item.slot}: {panel.new} new substat' + ('s' if panel.new > 1 else '')
    return Clip(title, panel.length, lambda t: panel.canvas(t, t), cues, still=.8 if rolls else .45)


def _refine(wand, others):
    panels, cues = [], []
    for stage in range(1, game.WEAPON_REFINEMENT_MAX + 1):
        previous = game.weapon_refinement_preview(wand)
        wand = SimpleNamespace(**{**vars(wand), 'refine': stage, 'atk': previous['target_base_atk'],
                                  'atkcrit': previous['target_crit_damage']})
        preview = game.weapon_refinement_preview(wand)
        extra = {}
        atk, crit = preview['target_actual_atk'], preview['target_crit_damage']
        if stage == game.WEAPON_REFINEMENT_MAX:
            rarity, base, crit = awakening.after(wand)
            atk = game.get_actual_atk(wand, base_atk=base)
            extra['awaken'] = dict(rarity=awakening.NAMES[rarity], waiting=False,
                                   price=((f'◆ {awakening.GEMS} gems', True), (f'◈ {awakening.GOLD:,} gold', True),
                                          (f'✦ {awakening.DUST:,} dust', True)))
        gains = (('ATK', f'{game.get_actual_atk(wand):,}', f'{atk:,}'), ('Crit DMG', f'{wand.atkcrit:g}%', f'{crit:g}%'))
        panels.append(_Panel('Weapons', (wand, *others), 'refine', stage=stage, maximum=game.WEAPON_REFINEMENT_MAX,
                             cost=preview['dust_cost'], wallet=8000, gains=gains, **extra))
        cues.append(((stage - 1) * gear.REFINE, f'forge_refine_{stage}'))

    def draw(t):
        index = min(int(t / gear.REFINE), len(panels) - 1)
        return panels[index].canvas(t, t - index * gear.REFINE)

    return Clip('Refinement: all five crystals', len(panels) * gear.REFINE + 1.2, draw, tuple(cues), still=.97)


def _salvage(category, items):
    gold, dust = game.item_salvage_rewards(items[0], category)
    panel = _Panel(category, items, 'delete', gold=gold, dust=dust, label=forge.WORDS[category][1],
                   gesture='Hold', owned=(75000 + gold, 4500 + dust))
    hold = 1.2
    cues = _notes((hold * i / 4, 'forge_crack', .92 + .1 * i) for i in range(1, 4)) + ((hold, 'forge_shatter'),)

    def draw(t):
        panel.shown_held = span(t, 0, hold)
        return panel.canvas(t, broken=t - hold if t >= hold else None)

    return Clip('Salvage: ' + ('gold and dust' if gold else 'dust only'), hold + gear.SALVAGE, draw, cues, still=.89)


def _mass_salvage(category, items):
    """Mark the gear piece by piece, hold, and break all of it."""
    items = dict(enumerate(items, 1))
    rewards = {n: game.item_salvage_rewards(item, category) for n, item in items.items()}
    gold, dust = map(sum, zip(*rewards.values()))
    large, length, sounds = batch_cues(len(items), gold)
    step = .16
    marking = .5 + step * len(items) + .3
    broken = marking + 1.2
    facts = dict(category=category, number=game.format_number, confirm='Enter', back='B', gesture='Hold',
                 label=forge.WORDS[category][1], owned=(75000 + gold, 4500 + dust))
    picker = SimpleNamespace(category=category, items=items, order=list(items), rewards=rewards, blocked={}, filters={},
                             icons={n: item.icon or '◆' for n, item in items.items()}, facts=facts, focus=None,
                             pending=False, changed=-9.0, room=armoury_walls(category, plain=True))

    def picture(t, broken=None):
        count = max(0, min(len(items), int((t - .5) / step) + 1)) if t >= .5 else 0
        picker.marked = dict.fromkeys(list(items)[:count])
        picker.selected, picker.shown_held = max(1, count), span(t, marking, marking + 1.2)
        facts.update(batch=[items[n] for n in picker.marked], gold=sum(rewards[n][0] for n in picker.marked),
                     dust=sum(rewards[n][1] for n in picker.marked))
        return gear.mass_salvage_canvas(picker, t, broken)

    def draw(t):
        if t < broken:
            return picture(t)
        backdrop = picture(broken, None if large else t - broken)
        return forge.salvage_storm(category, facts, t - broken, backdrop) if large else backdrop

    cues = [(.5 + step * i, 'forge_mark') for i in range(len(items))]
    cues += _notes((marking + .3 * i, 'forge_crack', .92 + .1 * i) for i in range(1, 4))
    if large:
        cues.append((broken, 'forge_storm'))
    cues += [(broken + at, name) for at, name in sounds]
    return Clip(f'Mass salvage: {len(items)} {forge.WORDS[category][0]}', broken + length, draw, tuple(cues), still=.97)


def _cards(wand):
    choices = [wake.effect_card(awakening.EFFECTS[key]) for key in ('pigeons', 'fog', 'static')]
    words = [[(wand.name, mix(wake.ULTRA, wake.WHITE, .3), True), (' keeps everything it can do, and gains one of these.', INK)],
             [('It becomes ', MUTED), (awakening.NAMES[awakening.ULTRA], wake.ULTRA, True),
              (', with 12% more attack and 20% more critical damage.', MUTED)]]

    def draw(t):
        return cave_cards.cards_canvas(wake._red_hall(), 'Choose its spirit', choices, int(t >= 1), t,
                                       ink=mix(wake.RED, wake.HOT, .4), words=words, appear=span(t, 0, .75),
                                       taken=span(t, 2, 2.5) if t >= 2 else None)

    return Clip('Spirit cards: House Fog', 2.5, draw, ((0, 'cave_cards'), (1, 'scene_hop'), (2, 'cave_take')))


def _awaken(item, effect):
    awake = SimpleNamespace(name=item.name, type_raw=item.type_raw, rarity=awakening.HIGHER[item.rarity])
    spirit = awakening.EFFECTS[effect]
    return Clip(f'{item.name.rstrip(".")}: {spirit.name}', wake.LENGTH,
                lambda t: wake.awaken_canvas(awake, item.rarity, spirit, t, t), ((0, 'forge_awaken'),), still=.95)


def groups():
    wand = _item('wand', 'Wand of Galanb III.', '0e', 25)
    sword = _item('sword', 'Unfinished Business', '0d', 21)
    bow = _item('bow', 'The En Passanter', '0e', 14)
    weapons = (sword, bow, _item('axe', "The Late Lumberjack's Axe", '03', 7), _item('hammer', 'Coffin Hammer', '02', 5),
               _item('dagger', 'Polite Dagger', '08', 4), _item('book', 'Diary of Inner Thoughts', '0d', 12))
    armor = (_item('bodywear', 'Quiet Mail', '03', 12), _item('bodywear', 'Rest in Plate', '02', 4))
    helmets = (_item('helmet', 'Crown of a Minor King', '0d', 7), _item('helmet', 'Flower Pot', '08', 3))
    fragments = tuple(_item(slot, slot.title(), '03', 1) for slot in ('ring', 'bracelet', 'necklace'))
    rolls = tuple(game.fragment_substat_labels(SimpleNamespace(substat1='DEF', substat1_value=6, substat2='Speed',
                                                             substat2_value=3, substat3='Crit Rate', substat3_value=4), hero_level=100))
    reveals = []
    for n, fragment in enumerate(fragments, 1):
        item = _item(fragment.type_raw, fragment.name, '03', n * 5)
        reveals.append(_upgrade('Fragments', (item,), item.level - 1, rolls[:n]))
    return (
        ('Gear upgrades', (_upgrade('Helmets', helmets, 1), _upgrade('Bodywear', armor, 3),
                           _upgrade('Weapons', (bow, sword), 8), _upgrade('Weapons', weapons, 20), *reveals)),
        ('Batch upgrades', tuple(_batch(category, items, rolls) for category, items in (
            ('Weapons', weapons), ('Bodywear', armor), ('Helmets', helmets), ('Fragments', fragments)))),
        ('Workshop', (_refine(wand, weapons), _salvage('Weapons', weapons), _salvage('Fragments', fragments),
                      _mass_salvage('Weapons', weapons[1:5]), _mass_salvage('Weapons', weapons * 3), _mass_salvage('Fragments', fragments * 4))),
        ('Awakening', (_cards(wand), _awaken(wand, 'fog'), _awaken(bow, 'promotion'), _awaken(sword, 'edge'))),
    )
