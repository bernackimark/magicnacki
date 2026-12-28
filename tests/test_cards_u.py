import unittest

from models.systems.phase import Phase
from tests.setup_helpers import TestGame


class TestCardsU(unittest.TestCase):
    def setUp(self):
        self.g = TestGame()
        self.gs = self.g.gs

    def test_uncle_istvan(self):
        """Prevent all damage that would be dealt to this creature by creatures."""

    def test_undertow(self):
        """Creatures with islandwalk can be blocked as though they didn't have islandwalk."""

    def test_underground_sea(self):
        """u003ciu003e({T}: Add {U} or {B}.)u003c/iu003e"""

    def test_underworld_dreams(self):
        """Whenever an opponent draws a card, this enchantment deals 1 damage to that player."""

    def test_unholy_strength(self):
        """Enchant creature Enchanted creature gets +2/+1."""

    def test_unstable_mutation(self):
        """Host gets +3/+3. At host's upkeep, put a -1/-1 counter on host."""
        card = self.g.battlefield('unstable-mutation')
        host = self.g.battlefield('merfolk-of-the-pearl-trident')  # 1/1
        self.g.attach(card, host)
        card.abilities[1].effect.resolve(self.gs, card, host)
        self.assertEqual(4, host.power)

        self.g.next_turn()
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual(3, host.power)

    def test_unsummon(self):
        """Return target creature to its owner's hand."""

    def test_ur_drago(self):
        """First strike Creatures with swampwalk can be blocked as though they didn't have swampwalk."""

    def test_urborg(self):
        """{T}: Add {B}. {T}: Target creature loses first strike or swampwalk until end of turn."""

    def test_untamed_wilds(self):
        """Search your library for a basic land card, put that card onto the battlefield, then shuffle."""

    def test_urzas_avenger(self):
        """{0}: UA gets -1/-1 and gains your choice of flying, first strike, or trample EOT (Banding not an option)"""

    def test_urzas_chalice(self):
        """Whenever a player casts an artifact spell, you may pay {1}. If you do, you gain 1 life."""

    def test_urzas_mine(self):
        """{T}: Add {C}. If you control an Urza's Power-Plant and an Urza's Tower, add {CC} instead."""

    def test_urzas_miter(self):
        """Whenever an artifact you control is put into a graveyard from the battlefield,
        if it wasn't sacrificed, you may pay {3} to draw a card"""
        card = self.g.battlefield('urzas-miter')
        self.gs.event_mgr.register(card.abilities[0].effect, card)
        artifact = self.g.battlefield('sol-ring')
        self.gs.pile_mgr.destroy(artifact)
        self.assertTrue(any(a.description.startswith('Pay ') for a in self.gs.pending_choice.get_actions()))

    def test_urzas_power_plant(self):
        """{T}: Add {C}. If you control an Urza's Mine and an Urza's Tower, add {CC} instead."""

    def test_urzas_tower(self):
        """{T}: Add {C}. If you control an Urza's Mine and an Urza's Power-Plant, add {CCC} instead."""

    def test_uthden_troll(self):
        """{R}: Regenerate this creature."""


if __name__ == '__main__':
    unittest.main()
