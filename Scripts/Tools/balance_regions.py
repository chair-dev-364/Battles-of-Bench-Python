"""Fixed-level Steppe, Black Keep and Elder Ruins trials for the balance worker."""


def _battle(case, player, run, foe, chooser=None):
    result = case.fight(foe, run=run, chooser=chooser)
    if result.win:
        run.tally()
        if run.active:
            kept = max(0.0, min(1.0, result.hp_fraction))
            gold = round(max(0, int(run.fight.total("gold_reward"))) * kept ** .75)
            if "Deep Pockets" in getattr(player, "combat_traits", ()):
                gold = round(gold * 1.1)
            run.reward(gold)
        run.settled(player, result.hp_fraction)
    return result


def _steppe(case, factory):
    from Scripts.Steppe.run import FLAG, POTIONS, Run

    player = case.hero(potions=POTIONS)
    run = Run.start(player, seed=case.seed)
    turns = potions = 0
    while not run.over:
        wave = run.wave
        if wave > 1:
            for job in ("stew", "stone", "fence", "oil", "drum"):
                if not run.left(player):
                    break
                if job == "stew" and run.health > .75:
                    continue
                if not run.refusal(player, job):
                    run.work(player, job)
        result = _battle(case, player, run, run.foes(factory))
        turns += result.turns
        potions += result.potions
        total = result._replace(turns=turns, potions=potions)
        # Every starting hero contributes to both denominators, even on an early loss.
        if wave == FLAG or (wave < FLAG and not result.win):
            yield case.row("steppe", "flag", total, stages=wave)
        if not result.win or run.over:
            yield case.row("steppe", "final", total, stages=wave)
            return


def trials(case):
    from Scripts import keep
    from Scripts.functions import EnemyData
    from Scripts.Ruins.visit import Visit
    from Scripts.Steppe.run import Run

    player = case.hero()
    run = Run.start(player, seed=case.seed)
    yield case.row("steppe", "wave-1", _battle(case, player, run, run.foes(EnemyData)))
    if case.full:
        yield from _steppe(case, EnemyData)

    for label, vows in (("no-vows", ()), ("guard-ult-crit", ("guard", "ult", "crit")), ("all-vows", keep.VOWS)):
        player = case.hero()
        duel = keep.Duel(vows)
        yield case.row("keep", label, _battle(case, player, duel, duel.opponent(player, EnemyData)))

    player = case.hero()
    visit = Visit.start(player, seed=case.seed)
    yield case.row("ruins", "Stone Guardian", _battle(case, player, visit, visit.foes(EnemyData)))
