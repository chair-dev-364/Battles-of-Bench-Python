"""What a battle asks about the journey it belongs to.

A journey is anything that holds more than one lone fight: an expedition, a trip
into the Troll Caves, the orc camp or the duel at the Black Keep. The defaults
here describe an ordinary battle. No screen code.
"""
from Scripts.potions import POTIONS, add, owned


class Journey:
    # The potions that can be used here.
    potion_kinds = tuple(POTIONS)
    # What is counted between the two health bars.
    word = "Stage"
    # How the way out of a fight is called, and the question that comes first.
    way_out, question = "Forfeit", "Forfeit the battle?"
    # What a potion heals, compared to one at home.
    potion_power = 1
    # A line the opponent says instead of the weather report.
    speech = ""

    def counted(self):
        """How far the hero is, for the field between the health bars."""
        return f"{self.stage + 1}/{self.length}" if self.stage < self.length else str(self.stage + 1)

    def announced(self):
        """The words below the name of the opponent when a fight begins."""
        return f"{self.word} {self.stage + 1} of {self.length}"

    def warning(self):
        """What leaving the fight costs, in two short lines."""
        return "This counts as a defeat.", "You still earn partial XP for the damage you dealt."

    def potions_for(self, player, kind="heal"):
        """How many potions of a kind can be used in this fight."""
        return owned(player, kind)

    def use_potion(self, player, kind="heal"):
        add(player, kind, -1)

    def bribe_price(self):
        """What a foe would take to leave right now, or None."""
        return None

    def bribe(self, player, foe):
        """Pay a foe to leave. Returns the price, or None when that is not possible."""
        return None

    def sight(self):
        """Buffs that last for this fight, or None."""
        return None

    def gift(self, gift):
        """The gift of the hero's weapon as it works here."""
        return gift

    def begin(self, player, fight):
        """Change the fighters after they were prepared and before the first turn."""

    def turn(self, player):
        """The hero's turn begins."""

    def hit(self, player, foe, damage):
        """A foe has hurt the hero."""

    def step_out(self, player):
        """Leave a fight without losing it. Returns the next screen, or None when leaving is a defeat."""
        return None

    def fall(self):
        """The hero lost. Returns the gold and the number of finds that are gone."""
        return 0, 0

    def carried_home(self, player):
        """Save what is left after a defeat. Returns whether that was done here."""
        return False

    def abandon(self):
        """Drop whatever was not brought home."""

    def tally(self):
        """Settle anything the fight changed about the purse, before the win is shown."""

    def settled(self, player, share):
        """A won fight was paid. share is the health that is left. The caller saves the player."""

    def after_defeat(self):
        """The screen after a lost fight, or None for the way back to the village."""
        return None

    def onward(self):
        """The screen after the result, or None for the usual choice of rewards."""
        return None


LONE = Journey()


def journey_of(run):
    """The journey a fight belongs to. A lone fight has the plain one."""
    return run if isinstance(run, Journey) else LONE
