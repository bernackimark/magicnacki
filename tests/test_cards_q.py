import unittest

from tests.setup_helpers import TestGame


class TestCardsQ(unittest.TestCase):
    def setUp(self):
        self.g = TestGame()
        self.gs = self.g.gs

    def test_quagmire(self):
        """Creatures with swampwalk can be blocked as though they didn't have swampwalk."""
        card = self.g.battlefield('quagmire')
        swampwalker = self.g.battlefield('bog-wraith')
        blocker = self.g.battlefield('grizzly-bears', owner=1)
        self.g.mana('B', owner=1)

        can_block = self.gs.perm_querier.can_block
        self.assertTrue(can_block(blocker, swampwalker))

        self.gs.pile_mgr.destroy(card)
        self.assertFalse(can_block(blocker, swampwalker))

    def test_quarum_trench_gnomes(self):
        """{T}: If target Plains is tapped for mana, it produces colorless mana instead of white mana.
            (This effect lasts indefinitely.)"""
        card = self.g.battlefield('quarum-trench-gnomes')
        aa = card.activated_abilities[0]
        plains = self.g.battlefield('plains', owner=1)

        self.g.activate_ability(aa, plains)
        self.assertEqual(['C'], plains.mana_produced)

        self.gs.pile_mgr.destroy(card)
        self.assertEqual(['C'], plains.mana_produced)

        self.gs.pile_mgr.destroy(plains)
        self.assertEqual(['C'], plains.mana_produced)

        self.gs.pile_mgr.reanimate(plains)
        self.assertEqual(['C'], plains.mana_produced)


if __name__ == '__main__':
    unittest.main()
