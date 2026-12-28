import unittest

from models.actions.ability_pipeline import AbilityPipeline
from models.actions.cast import CastPermanentAction, CastWithNoSpellEffect
from models.actions.advance_phase import PassTheTurn
from models.actions.stack_accept_counter import PassPriority
from models.constants import KW, Zone
from models.cost import SacCardCost
from models.game_card.counter_tokens import PLUS_ONE
from models.effects.resolvers_generic import RevealHands, Steal
from models.effects.resolvers_p_to_z import Sindbad
from models.events_all import StateBasedEvent, EndStepEvent, UpkeepEvent, BlockEvent
from models.systems.phase import Phase
from tests.setup_helpers import TestGame


class TestCardsQRS(unittest.TestCase):
    def setUp(self):
        self.g = TestGame()
        self.gs = self.g.gs

    def test_quagmire(self):
        """Creatures with swampwalk can be blocked as though they didn't have swampwalk."""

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
