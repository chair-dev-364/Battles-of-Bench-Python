"""Read-only capsule and potion machines, and learning a skill star."""
from types import SimpleNamespace

from Scripts.Classes import roster
from Scripts.Screens import class_scene, shop_scene, shops
from Scripts.Screens.canvas import GOLD, clamp
from Scripts.Screens.class_screen import CLIMB
from Scripts.Tools.preview import Clip

STOPS = ((255, 224, 142), (238, 112, 88))


def _vend(kind, count):
    shop = shop_scene.SHOPS[kind]
    size = shop_scene.AMOUNTS.index(count)
    spot = shop_scene.SPOTS[kind][size + 1]
    if kind == "fragments":
        from Scripts.functions import FRAGMENT_SETS, FRAGMENT_SLOTS

        sets = tuple(FRAGMENT_SETS)
        stats = (("ATK", 20), ("DEF", 8), ("Crit Rate", 3), ("HP", 125))
        samples = (SimpleNamespace(set_name=sets[i % len(sets)], slot=FRAGMENT_SLOTS[i % len(FRAGMENT_SLOTS)],
                                   main_stat=stat, main_stat_value=value, level=1)
                   for i in range(count) for stat, value in (stats[i % len(stats)],))
        pieces = shops._shown(samples, hero_level=100)
    else:
        pieces = (None,) * count
    bought = dict(size=size, pieces=pieces)
    look = dict(stops=STOPS, hero=spot.stand, chosen=spot.name, left=False, walking=False, back="Esc",
                story=spot.label, facts=(("◈", "Gold", "2,500", GOLD),))
    cues = ((0, "scene_vend"), *((at, f"{name} {pitch:.3f}") for at, name, pitch in shop_scene.goods_cues(count, kind)))
    return Clip(f"{shop['title']} · {spot.label}", shop_scene.goods_time(count, kind),
                lambda t: shop_scene.shop_canvas(kind, look, t, bought, t), cues, still=.94)


def _skills():
    hero = roster.MAGE
    kind, level = hero.key, 24
    points = roster.points_earned(level)
    ranks = dict(attack_root=3, attack_left=2)
    powers = tuple(move.base + move.step * ranks.get(f"{key}_root", 0) for key, move in hero.moves.items())
    room = dict(kind=kind, focus=class_scene.KINDS.index(kind), level=level, stops=STOPS, hovered=None, message="",
                light=tuple(float(key == kind) for key in class_scene.KINDS), flare=.35, powers={kind: powers})
    climb = 1.8
    learn = climb + CLIMB + .6
    crown, descend = learn + 1.35, learn + 2.9

    def state(star, learned, pulses):
        left = dict.fromkeys(class_scene.KINDS, points)
        left[kind] -= roster.cost_of(kind, learned)
        full = learned[star] == hero.star(star).ranks
        return dict(room, ranks={kind: learned}, left=left, star=star, pulses=pulses, obstacle="Fully learned" if full else "")

    first = state("attack_left", ranks, {})
    star = state("attack_left", dict(ranks, attack_left=3), {"attack_left": learn})
    final = state("attack_crown", dict(ranks, attack_left=3, attack_crown=1), {"attack_crown": crown})

    def draw(t):
        current = first if t < learn else star if t < crown else final
        view = clamp((t - climb) / CLIMB) - clamp((t - descend) / CLIMB)
        since = t - descend - CLIMB if t >= descend else t - climb - CLIMB if t >= climb else t
        return class_scene.class_canvas(current, t, view, clamp(since / .35, .05, 1))

    cues = ((0, "scene_hall"), (.35, "scene_chosen"), (climb, "scene_sky"), (learn, "scene_learn 1.120"),
            (crown, "scene_crown"), (descend, "scene_sky .8"))
    return Clip("Skillie HQ · Ascent, stars and return", descend + CLIMB + .6, draw, cues, still=.64)


def groups():
    yield "Machines & skills", (*(_vend(kind, count) for kind in shop_scene.SHOPS for count in shop_scene.AMOUNTS), _skills())
