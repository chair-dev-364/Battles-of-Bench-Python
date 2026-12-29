"""Paired dragon encounters and quietest-path climbs for the balance simulator."""
from Scripts import encounters
from Scripts.Classes import sparring
from Scripts.Classes.fight import forecast
from Scripts.Peak import climb, dragon
from Scripts.Tools.balance_regions import _battle


def _wings_first(player, state, fight):
    """Keep the tactical moves, but interrupt imminent heavies before grounding the dragon."""
    body = fight.body
    if body is None:
        return sparring.choose(player, state, fight)
    ultimate = state.available("ult")
    if ultimate or state.available("skill"):
        move = "ult" if ultimate else "skill"
        if not body.asleep:
            for foe in forecast(player, fight.alive, state):
                if foe is None:
                    break
                if foe.intent == "heavy" and encounters.plan_of(foe).fragile:
                    return foe, move
    else:
        _, move = sparring.choose(player, state, fight)
    return next(foe for foe in (body.wings, body.head, body.tail) if foe.hp > 0), move


def _route(case, factory, policy, chooser):
    player = case.hero(potions=climb.POTIONS)
    run = climb.Climb.start(player, seed=case.seed)
    turns = potions = stages = 0
    while not run.over:
        if run.resting:
            run.rest("heal" if run.health < .7 else "hum")
        elif run.spot.startswith("scene:"):
            answers = climb.SCENES[run.spot[6:]].answers
            run.answer(min(range(len(answers)), key=lambda index: answers[index].noise))
        elif not run.spot and run.ledge < climb.NEST:
            run.take(min(run.paths(), key=lambda path: path.noise))
        else:
            result = _battle(case, player, run, run.foes(factory), chooser)
            stages += 1
            turns += result.turns
            potions += result.potions
            if not result.win:
                break
    return case.row("peak-full", "Climb", result._replace(turns=turns, potions=potions), stages, policy)


def trials(case):
    from Scripts.functions import EnemyData

    pay = (climb.win_gold(case.level) * climb.HOARD, (12 + case.level * 3) * climb.WISDOM)
    for policy, chooser in (("tactical", None), ("wings-first", _wings_first)):
        for label, noise in (("quiet", 20), ("loud", 85)):
            for stock in (0, climb.POTIONS):
                player = case.hero(potions=stock)
                run = climb.Climb.start(player, seed=case.seed)
                run.ledge, run.spot, run.noise = climb.NEST, "dragon", noise
                foe = dragon.dragon(case.level, EnemyData, noise=noise, pay=pay)
                result = _battle(case, player, run, foe, chooser)
                yield case.row("peak", f"{label}-{stock}", result, policy=policy)
        if case.full:
            yield _route(case, EnemyData, policy, chooser)
