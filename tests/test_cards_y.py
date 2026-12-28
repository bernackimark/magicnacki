import unittest

from models.constants import KW
from models.events_all import BlockEvent
from models.systems.phase import Phase
from tests.setup_helpers import TestGame


class TestCardsWXYZ(unittest.TestCase):
    def setUp(self):
        self.g = TestGame()
        self.gs = self.g.gs

    def test_yawgmoth_demon(self):
        """At your upkeep, you may sac an artifact, else tap this creature & it deals 2 damage to you."""

    def test_ydwen_efreet(self):
        """Whenever YE blocks, flip a coin.
        If you lose the flip, remove YE from combat & it can't block this turn.
        Creatures it was blocking that had become blocked by only YE this combat become unblocked."""


if __name__ == '__main__':
    unittest.main()
