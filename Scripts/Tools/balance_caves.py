"""Fixed-level Troll Caves clears along the shortest route on each floor."""


def _occurrence(trip, player):
    from Scripts.Caves.occurrences import EVENTS

    event = trip.event()
    while True:
        index = next(i for i, option in enumerate(event.options) if not trip.refusal(option))
        _, _, page = trip.answer(player, event, index)
        if not page:
            return
        event = EVENTS[page]


def _route(case, length, label):
    from Scripts.Caves.trip import Trip
    from Scripts.Classes.fight import fight_of
    from Scripts.functions import EnemyData

    player = case.hero()
    trip = Trip.start(player, length, seed=case.seed, step=0)
    turns = potions = stages = 0
    while True:
        floor = trip.floor
        distance = floor.steps(floor.way_down)
        while not trip.at_way_down:
            doors = trip.room.doors
            trip.go(min(doors, key=lambda way: distance[doors[way]]))
            if trip.locked:
                foe = trip.foes(EnemyData)
                result = case.fight(foe, run=trip)
                stages += 1
                turns += result.turns
                potions += result.potions
                if not result.win:
                    break
                trip.tally()
                kept = max(0.0, min(1.0, result.hp_fraction))
                gold = round(max(0, int(fight_of(foe).total("gold_reward"))) * kept ** .75)
                if "Deep Pockets" in getattr(player, "combat_traits", ()):
                    gold = round(gold * 1.1)
                trip.reward(gold)
                trip.settled(player, result.hp_fraction)
            elif trip.room.kind == "respite":
                trip.rest(player)
            elif trip.room.kind == "event":
                _occurrence(trip, player)
            while trip.pending:
                trip.take(trip.pending["cards"][0])
        if not result.win or trip.boss_floor:
            return case.row("caves", label, result._replace(turns=turns, potions=potions), stages=stages)
        trip.descend()


def trials(case):
    if case.full:
        from Scripts.Caves.trip import LENGTHS

        for length, label in LENGTHS.items():
            yield _route(case, length, label.lower())
