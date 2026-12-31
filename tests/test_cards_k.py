import unittest

from models.actions.ability_pipeline import AbilityPipeline
from models.constants import KW
from models.game_card.counter_tokens import PLUS_ONE
from models.systems.phase import Phase
from tests.setup_helpers import TestGame

class TestCardsK(unittest.TestCase):
    def setUp(self):
        self.g = TestGame()
        self.gs = self.g.gs

    def test_karakas(self):
        """{T}: Add {W}. {T}: Return target legendary creature to its owner's hand."""
        card = self.g.battlefield('karakas')
        legend = self.g.battlefield('nicol-bolas')
        opp_legend = self.g.battlefield('chromium', owner=1)
        self.g.battlefield('scryb-sprites')

        self.g.activate_ability(card.activated_abilities[0])
        self.assertEqual(1, self.gs.mana_pools[0].available_mana['W'])
        self.g.next_turn()

        self.g.validate_targeting(card, [legend, opp_legend], True, 1)

        self.g.activate_ability(card.activated_abilities[1], opp_legend)
        self.assertIn(opp_legend, self.gs.hands[1])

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
        card = self.g.battlefield('kei-takahashi')
        target = self.g.battlefield('grizzly-bears')
        self.g.activate_ability(card.activated_abilities[0], target)

        bolt = self.g.hand('lightning-bolt', owner=1)
        self.g.cast_and_accept(bolt, target, bolt.abilities[0], 1)
        self.assertEqual(1, target.damage_received_this_turn)

        self.g.next_turn()
        bolt = self.g.hand('lightning-bolt', owner=1)
        self.g.cast_and_accept(bolt, target, bolt.abilities[0], 1)
        self.assertIn(target, self.g.gy[0])

    def test_keldon_warlord(self):
        """Keldon Warlord's power and toughness are each equal to the number of non-Wall creatures you control."""
        self.g.battlefield('grizzly-bears')
        self.g.battlefield('wall-of-spears')
        self.g.battlefield('grizzly-bears', owner=1)
        card = self.g.battlefield('keldon-warlord')
        self.assertEqual((2, 2), (card.power, card.toughness))

    def test_khabal_ghoul(self):
        """At each end step, put a +1/+1 counter on this creature for each creature that died this turn."""
        card = self.g.battlefield('khabal-ghoul')
        c1 = self.g.battlefield('merfolk-assassin')
        self.gs.pile_mgr.destroy(c1)
        self.gs.phase_mgr.set_phase(Phase.END_STEP)
        self.assertEqual(1, card.counters.get_count(PLUS_ONE))

        self.g.next_turn(True)
        c2 = self.g.battlefield('scryb-sprites')
        c3 = self.g.battlefield('scryb-sprites')
        self.gs.pile_mgr.destroy(c2)
        self.gs.pile_mgr.destroy(c3)
        self.gs.phase_mgr.set_phase(Phase.END_STEP)
        self.assertEqual(3, card.counters.get_count(PLUS_ONE))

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
        card = self.g.battlefield('king-suleiman')
        djinn = self.g.battlefield('erhnam-djinn')
        efreet = self.g.battlefield('junun-efreet', owner=1)
        self.g.battlefield('grizzly-bears')

        self.g.validate_targeting(card, [djinn, efreet], True)

        self.g.activate_ability(card.activated_abilities[0], efreet)
        self.assertIn(efreet, self.g.gy[1])
        self.assertIn(djinn, self.gs.boards[0])

    def test_kird_ape(self):
        """This creature gets +1/+2 as long as you control a Forest."""
        card = self.g.battlefield('kird-ape')
        self.assertEqual(card.base_pt, (card.power, card.toughness))

        self.g.battlefield('forest', owner=1)
        self.assertEqual(card.base_pt, (card.power, card.toughness))

        forest = self.g.battlefield('forest')
        self.assertEqual((card.props.power + 1, card.props.toughness + 2), (card.power, card.toughness))

        self.gs.pile_mgr.destroy(forest)
        self.assertEqual(card.base_pt, (card.power, card.toughness))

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
        card = self.g.battlefield('kobold-drill-sergeant')
        kobold = self.g.battlefield('kobold-overlord')
        opp_kobold = self.g.battlefield('kobold-overlord', owner=1)
        non = self.g.battlefield('ornithopter')

        self.assertEqual((card.props.power, card.props.toughness), (card.power, card.toughness))
        self.assertEqual((kobold.props.power, kobold.props.toughness + 1), (kobold.power, kobold.toughness))
        self.assertEqual((opp_kobold.props.power, opp_kobold.props.toughness), (opp_kobold.power, opp_kobold.toughness))
        self.assertEqual((non.props.power, non.props.toughness), (non.power, non.toughness))
        self.assertIn(KW.TRAMPLE, kobold.keyword_abilities)
        self.assertNotIn(KW.TRAMPLE, card.keyword_abilities)

    def test_kobold_overlord(self):
        """First strike Other Kobold creatures you control have first strike."""
        card = self.g.battlefield('kobold-overlord')
        kobold = self.g.battlefield('kobold-drill-sergeant')
        opp_kobold = self.g.battlefield('kobold-drill-sergeant', owner=1)
        non = self.g.battlefield('ornithopter')

        self.assertIn(KW.FIRST_STRIKE, kobold.keyword_abilities)
        self.assertIn(KW.FIRST_STRIKE, card.keyword_abilities)
        self.assertNotIn(KW.FIRST_STRIKE, non.keyword_abilities)

    def test_kobold_taskmaster(self):
        """Other Kobold creatures you control get +1/+0."""
        card = self.g.battlefield('kobold-taskmaster')
        kobold = self.g.battlefield('kobold-overlord')
        opp_kobold = self.g.battlefield('kobold-overlord', owner=1)
        non = self.g.battlefield('ornithopter')

        self.assertEqual((card.props.power, card.props.toughness), (card.power, card.toughness))
        self.assertEqual((kobold.props.power + 1, kobold.props.toughness), (kobold.power, kobold.toughness))
        self.assertEqual((opp_kobold.props.power, opp_kobold.props.toughness), (opp_kobold.power, opp_kobold.toughness))
        self.assertEqual((non.props.power, non.props.toughness), (non.power, non.toughness))

    def test_kormus_bell(self):
        """All Swamps are 1/1 black creatures that are still lands."""
        card = self.g.battlefield('kormus-bell')
        swamp = self.g.battlefield('swamp')
        island = self.g.battlefield('island')
        opp_swamp = self.g.battlefield('swamp', owner=1)

        self.assertEqual((1, 1), (swamp.power, swamp.toughness))
        self.assertEqual((0, 0), (island.power, island.toughness))
        self.assertEqual((1, 1), (opp_swamp.power, opp_swamp.toughness))

        self.g.next_turn()
        self.assertTrue(self.gs.perm_querier.can_attack(swamp))
        self.assertFalse(self.gs.perm_querier.can_attack(island))
        self.assertTrue(self.gs.perm_querier.can_attack(opp_swamp))

    def test_kry_shield(self):
        """{2}, {T}: Prevent all damage that would be dealt EOT by target creature you control.
        That creature gets +0/+X until end of turn, where X is its mana value."""
        card = self.g.battlefield('kry-shield')
        self.g.mana('WW')
        target = self.g.battlefield('grizzly-bears')
        self.g.activate_ability(card.activated_abilities[0], target)

        self.g.combat(target, None)
        self.assertEqual([20, 20], self.gs.life)
        self.assertEqual((2, 4), (target.power, target.toughness))

    def test_kudzu(self):
        """When host becomes tapped, destroy it. Host may attach this Aura to a land of their choice."""
        # TODO: aura is already sent to graveyard upon its host being destroyed, just like creature-bond
        card = self.g.hand('kudzu')
        target = self.g.battlefield('island', owner=1)
        swamp = self.g.battlefield('swamp')
        self.g.battlefield('plains', owner=1)

        self.gs.mana_pools[0].add_floating('G', 3)
        self.g.cast_and_accept(card, target, card.abilities[0], add_lots_of_mana=False)
        target.tap()
        self.assertIn(target, self.g.gy[1])

        self.assertEqual(2, len(self.gs.pending_choice.get_actions()))  # can attach to either swamp or plains
        attach_to_swamp = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(attach_to_swamp)
        self.assertIs(card.host, swamp)
        self.assertIn(card, swamp.auras)
        self.assertIsNone(self.gs.pending_choice)


if __name__ == '__main__':
    unittest.main()
