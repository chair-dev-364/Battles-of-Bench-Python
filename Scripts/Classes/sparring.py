"""A fight that nobody sees: plays both sides with a simple plan and says how it went.

The knight of the Black Keep uses it to take the measure of a hero, whatever
their class, level or equipment. No screen code, and nothing outside is changed.
"""
from copy import copy
from types import SimpleNamespace

from Scripts.Classes.duel import DuelState
from Scripts.Classes.fight import Fight, fight_of, forecast, next_turn, on_beat
from Scripts import encounters as rules
from Scripts.battle import incoming_damage

LIMIT = 120  # turns after which a fight counts as even


def choose(player, state, fight, roll=None, slips=0.0):
    """A sensible (foe, move) for the hero. slips is the chance of just any move instead."""
    moves = [move for move in ("ult", "skill", "attack", "guard") if state.available(move)]
    fragile = [foe for foe in fight.alive if rules.plan_of(foe).fragile]
    safe = fight.body.shelter if fight.body is not None else lambda foe: 1
    aim = min(fragile or fight.alive, key=lambda foe: (-safe(foe), getattr(foe, "personality", "") != "Shieldbearer", foe.hp))
    if slips and roll() < slips:
        return aim, moves[int(roll() * len(moves))]
    order = forecast(player, fight.alive, state, 6)
    beats = fight.beat.ahead(fight.alive, 6) if fight.beat is not None else [False] * 6
    soon = order.index(None) if None in order else len(order)
    danger = any(rules.plan_of(foe).hits and (foe.intent == "heavy" or beat) for foe, beat in zip(order[:soon], beats))
    if moves[0] == "attack" and danger and not state.guarding and "guard" in moves:
        return aim, "guard"
    return aim, moves[0]


def play(player, leader, roll, *, slips=0.0, turn=None, potions=None):
    """Fight to the end with fighters that are ready. Returns the shares of health left (hero, foes) and the hero's turns."""
    fight, state, turns, free = fight_of(leader), player.duel_state, 0, 1
    whole = sum(foe.max_hp for foe in fight.foes)

    def hurt(foe, damage):
        foe.hp = max(0, foe.hp - round(damage))

    def over():
        return max(0, player.hp) / player.total_hp, sum(foe.hp for foe in fight.foes) / whole, turns

    while turns < LIMIT:
        actor = fight.actor = next_turn(player, fight.alive, state)
        if fight.beat is not None:
            fight.beat.step(fight.alive)
        if actor is None:
            turns += 1
            player.potion_slow = max(0, player.potion_slow - 1)
            rules.smoulder(player)
            if turn is not None:
                turn(player)
            if potions and potions[0] and turns >= free and player.hp < player.total_hp * .42:
                potions[0] -= 1
                free, player.hp = turns + 2, min(player.total_hp, player.hp + round(player.total_hp * .24))
            state.armed = state.armed or state.available("empower")
            aim, move = choose(player, state, fight, roll, slips)
            for foe in fight.alive:
                foe.repeated_action = state.previous == move
            if move == "guard":
                state.guard(player, on_beat(aim))
            else:
                strike = state.strike(player, aim, move, roll, fight.others(aim))
                hurt(aim, strike.damage)
                aim.av -= strike.push
                rules.interrupt(aim, move)
                for foe, damage in strike.splash:
                    hurt(foe, damage)
                    rules.interrupt(foe, move)
                if strike.caught:
                    hurt(*strike.caught)
                steal = strike.damage * getattr(player, "life_steal", 0) / 100
                player.hp = min(player.total_hp, player.hp + round((strike.healing + steal) * getattr(player, "healing_received_multiplier", 1)))
        else:
            hurt(actor, state.suffer(player, actor)[0])
            if actor.hp > 0:
                intent, actor.guarding = actor.intent, actor.intent == "guard"
                if intent == "mend":
                    rules.mend(actor, actor.max_hp * .12)
                elif intent == "brew":
                    rules.brew(actor)
                elif rules.plan_of(actor).hits and intent != "staggered":
                    left, guard = state.endure(player, incoming_damage(player, actor), actor)
                    player.hp = round(player.total_hp * guard.rescue / 100) if guard.saved else player.hp - left
                    if player.hp <= 0:
                        return over()
                    if guard.counter:
                        hurt(actor, max(1, state.reach(player, actor) * guard.counter / 100))
                    rules.touch(player, actor, guard.blocked)
                    if intent == "drain":
                        rules.mend(actor, left * .5)
                rules.finish_action(actor)
        if fight.body is not None:
            fight.body.settle(fight)
            fight.body.changes(fight)
        for foe in fight.alive:
            if rules.next_phase(foe) is not None:
                rules.enter_phase(foe)
            if getattr(foe, "summoner", None) is not None and foe.summoner.hp <= 0:
                foe.hp = 0
        if not fight.alive:
            break
    return over()


def bout(player, foe, roll, *, prepare=None, turn=None):
    """Copies of both fight once. prepare(hero, foe) changes them first. Returns what play returns."""
    hero, other = SimpleNamespace(**vars(player)), copy(foe)
    other.hp, other.av = other.max_hp, 0
    Fight([other])
    hero.boons, hero.hp, hero.av, hero.potion_slow, hero.tonics = None, hero.total_hp, 0, 0, {}
    hero.duel_state = DuelState(hero)
    hero.duel_state.pitch_tent(hero)
    if hero.duel_state.edge is not None:
        hero.duel_state.edge.begin(hero, hero.duel_state)
    if prepare is not None:
        prepare(hero, other)
    return play(hero, other, roll, turn=turn)
