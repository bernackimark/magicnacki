import unittest

from models.constants import KW
from tests.setup_helpers import TestGame


class TestCardsZ(unittest.TestCase):
    def setUp(self):
        self.g = TestGame()
        self.gs = self.g.gs

    def test_zombie_master(self):
        """Other Zombie creatures have swampwalk.  Other Zombies have '{B}: Regenerate this permanent.'"""
        card = self.g.battlefield('zombie-master')
        zombie = self.g.battlefield('scathe-zombies')  # vanilla card w no abilities
        self.assertIn(KW.SWAMPWALK, zombie.keyword_abilities)
        self.assertNotEqual([], zombie.activated_abilities)

        self.gs.pile_mgr.destroy(card)
        self.assertNotIn(KW.SWAMPWALK, zombie.keyword_abilities)
        self.assertEqual([], zombie.activated_abilities)


if __name__ == '__main__':
    unittest.main()
