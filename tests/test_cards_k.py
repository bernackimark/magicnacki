import unittest

from models.actions.ability_pipeline import AbilityPipeline
from models.systems.phase import Phase
from tests.setup_helpers import TestGame

class TestCardsK(unittest.TestCase):
    def setUp(self):
        self.g = TestGame()
        self.gs = self.g.gs

    def test_karakas(self):
        """{T}: Add {W}. {T}: Return target legendary creature to its owner's hand."""

    def test_karma(self):
        """At each player's upkeep, this enchantment deals damage to that player = number of Swamps they control."""
        self.g.battlefield('karma')
        self.g.mana('BB', owner=1)

        self.g.next_turn(True)
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual(18, self.gs.life[1])

        self.g.next_turn(True)
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual(20, self.gs.life[0])

    def test_kei_takahashi(self):
        """{T}: Prevent the next 2 damage that would be dealt to target creature this turn."""

    def test_keldon_warlord(self):
        """Keldon Warlord's power and toughness are each equal to the number of non-Wall creatures you control."""

    def test_khabal_ghoul(self):
        """At each end step, put a +1/+1 counter on this creature for each creature that died this turn."""

    def test_killer_bees(self):
        """Flying {G}: This creature gets +1/+1 until end of turn."""
        card = self.g.battlefield('killer-bees')
        self.g.mana('GG')
        self.g.activate_ability(card.activated_abilities[0])
        self.g.activate_ability(card.activated_abilities[0])
        self.assertEqual((card.props.power + 2, card.props.toughness + 2), (card.power, card.toughness))

        self.g.next_turn()
        self.assertEqual((card.props.power, card.props.toughness), (card.power, card.toughness))

    def test_king_suleiman(self):
        """{T}: Destroy target Djinn or Efreet."""

    def test_kird_ape(self):
        """This creature gets +1/+2 as long as you control a Forest."""

    def test_kismet(self):
        """Artifacts, creatures, and lands your opponents control enter tapped"""
        self.g.battlefield('kismet')

        artifact = self.g.hand('sol-ring', owner=1)
        self.g.cast_and_accept(artifact, eff_spec=artifact.abilities[0], owner=1)
        self.assertTrue(artifact.is_tapped)

        your_card = self.g.hand('prodigal-sorcerer')
        self.gs.pile_mgr.cast(your_card)
        self.assertIn(your_card, self.gs.boards[0])
        self.assertFalse(your_card.is_tapped)

    def test_kobold_drill_sergeant(self):
        """Other Kobold creatures you control get +0/+1 and have trample."""

    def test_kobold_overlord(self):
        """First strike Other Kobold creatures you control have first strike."""

    def test_kobold_taskmaster(self):
        """Other Kobold creatures you control get +1/+0."""

    def test_kormus_bell(self):
        """All Swamps are 1/1 black creatures that are still lands."""

    def test_kry_shield(self):
        """{2}, {T}: Prevent all damage that would be dealt EOT by target creature you control.
        That creature gets +0/+X until end of turn, where X is its mana value."""

    def test_kudzu(self):
        """When host becomes tapped, destroy it. Host may attach this Aura to a land of their choice."""
        # TODO: aura is already sent to graveyard upon its host being destroyed, just like creature-bond
        card = self.g.hand('kudzu')
        target = self.g.battlefield('island', owner=1)
        other_target_1 = self.g.battlefield('swamp', owner=1)
        other_target_2 = self.g.battlefield('plains', owner=1)
        self.g.cast_and_accept(card, target, card.abilities[1])
        target.tap()
        self.assertIn(target, self.g.gy[1])
        print(self.gs.pending_choice)


if __name__ == '__main__':
    unittest.main()
