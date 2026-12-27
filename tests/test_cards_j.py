import unittest

from models.actions.ability_pipeline import AbilityPipeline
from models.constants import KW, Zone
from models.cost import DiscardLastCardDrawnThisTurn
from models.systems.phase import Phase
from tests.setup_helpers import TestGame

class TestCardsJ(unittest.TestCase):
    def setUp(self):
        self.g = TestGame()
        self.gs = self.g.gs

    def test_jacques_le_vert(self):
        """Green creatures you control get +0/+2."""
        card = self.g.battlefield('jacques-le-vert')
        bears = self.g.battlefield('grizzly-bears')
        opp_bears = self.g.battlefield('grizzly-bears', owner=1)
        non_green = self.g.battlefield('savannah-lions')

        self.assertEqual((2, 4), (bears.power, bears.toughness))
        self.assertEqual((2, 2), (opp_bears.power, opp_bears.toughness))
        self.assertEqual((2, 1), (non_green.power, non_green.toughness))

    def test_jade_monolith(self):
        """{1}: The next time a source of your choice would deal damage to target creature this turn,
        that source deals that damage to you instead"""
        # WARNING: I'm not actually checking for the source, it's any next damage to the protected target creature
        card = self.g.battlefield('jade-monolith')
        target = self.g.battlefield('grizzly-bears')
        bolt = self.g.hand('lightning-bolt', owner=1)
        self.g.mana('B')
        self.g.mana('R', owner=1)
        bolt_pipeline = AbilityPipeline(1, self.gs, bolt, bolt.abilities[0], targets=[target])
        bolt_pipeline.advance()
        self.g.activate_ability(card.activated_abilities[0], target)
        bolt_pipeline.resolve_ability()
        self.assertIn(target, self.gs.boards[0])
        self.assertEqual(17, self.gs.life[0])

    def test_jade_statue(self):
        """{2}: This artifact becomes a 3/6 Golem artifact creature until end of combat. Activate only during combat."""
        card = self.g.battlefield('jade-statue')
        self.g.mana('WW')
        self.assertEqual(0, len(self.gs.get_available_activated_abilities(card)))

        self.gs.phase_mgr.set_phase(Phase.DECLARE_ATTACKERS)
        self.assertEqual(1, len(self.gs.get_available_activated_abilities(card)))

        self.g.activate_ability(card.activated_abilities[0])
        self.assertEqual((3, 6), (card.power, card.toughness))
        self.g.combat(card, None)
        self.assertEqual([20, 17], self.gs.life)

        self.g.next_turn()
        self.assertEqual((0, 0), (card.power, card.toughness))

    def test_jalum_tome(self):
        """{2}, {T}: Draw a card, then discard a card."""
        card = self.g.battlefield('jalum-tome')
        self.g.mana('WW')
        card_cnt = len(self.gs.hands[0])

        self.g.activate_ability(card.activated_abilities[0])
        discard_first_card = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(discard_first_card)
        self.assertEqual(card_cnt, len(self.gs.hands[0]))
        self.assertIsNone(self.gs.pending_choice)

    def test_jandors_ring(self):
        """{2}, {T}, Discard the last card you drew this turn: Draw a card."""
        card = self.g.battlefield('jandors-ring')
        self.g.mana('WW')
        hand = self.gs.hands[0].copy()
        island = self.g.library('island')
        self.gs.pile_mgr.draw(0)

        pipe = AbilityPipeline(0, self.gs, card, card.activated_abilities[0].eff_spec,
                               selected_extra_costs=[DiscardLastCardDrawnThisTurn()])
        pipe.advance()
        pipe.resolve_ability()
        self.assertIn(island, self.g.gy[0])
        self.assertEqual(len(hand) + 1, len(self.gs.hands[0]))

    def test_jandors_saddlebags(self):
        """{3}, {T}: Untap target creature."""
        card = self.g.battlefield('jandors-saddlebags')
        tapped = self.g.battlefield('grizzly-bears')
        tapped.tap()
        self.g.battlefield('scryb-sprites')
        self.g.mana('WWW')

        # validate targeting
        eff_spec = card.activated_abilities[0].eff_spec
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertEqual([tapped], targets)

        self.g.activate_ability(card.activated_abilities[0], tapped)
        self.assertFalse(tapped.is_tapped)

    def test_jayemdae_tome(self):
        """{4}, {T}: Draw a card."""
        self.g.clear_hands()
        card = self.g.battlefield('jayemdae-tome')
        self.g.mana('WWWW')
        self.g.activate_ability(card.activated_abilities[0])
        self.assertEqual(1, len(self.gs.hands[0]))

    def test_jihad(self):
        """As J ETB, choose a color. White creatures get +2/+1 as long as opp controls a nontoken perm of that color.
        When opp controls no nontoken permanents of the chosen color, sac J."""
        card = self.g.hand('jihad')
        self.g.mana_for(card)
        wolves = self.g.battlefield('tundra-wolves')
        opp_blue_card = self.g.battlefield('merfolk-of-the-pearl-trident', owner=1)

        pipe = AbilityPipeline(0, self.gs, card, card.abilities[2])
        pipe.advance()
        pipe.resolve_ability()

        select_u = next(a for a in self.gs.pending_choice.get_actions() if 'U' in a.description)
        self.gs.choice_mgr.choose(select_u)
        self.assertEqual((3, 2), (wolves.power, wolves.toughness))

        self.gs.pile_mgr.destroy(opp_blue_card)
        self.assertEqual((1, 1), (wolves.power, wolves.toughness))
        self.assertIn(card, self.g.gy[0])

    def test_johan(self):
        """At your combat begin step, you may have J gain Defender & your creatures gain Vigilance EOT.
        If J becomes tapped, your creatures lose their Vigilance."""
        card = self.g.battlefield('johan')
        c1 = self.g.battlefield('grizzly-bears')
        c2 = self.g.battlefield('serendib-efreet')

        self.g.next_turn()
        self.gs.phase_mgr.set_phase(Phase.DECLARE_ATTACKERS)
        johan_action = self.gs.pending_choice.get_actions()[0]
        johan_action.play()
        self.assertIn('Defender', card.keyword_abilities)
        self.assertIn(KW.VIGILANCE, c1.keyword_abilities)

        card.tap()
        self.assertIn('Defender', card.keyword_abilities)
        self.assertNotIn(KW.VIGILANCE, c1.keyword_abilities)
        self.assertNotIn(KW.VIGILANCE, c2.keyword_abilities)

    def test_jovial_evil(self):
        """JE deals X damage to target opponent, where X is twice the number of white creatures that player controls"""
        self.g.battlefield('savannah-lions', owner=1)
        card = self.g.hand('jovial-evil')
        card.abilities[0].effect.resolve(self.gs, card, 1)
        self.assertEqual(18, self.gs.life[1])

    def test_juggernaut(self):
        """This creature attacks each combat if able. This creature can't be blocked by Walls."""
        card = self.g.battlefield('juggernaut')
        wall = self.g.battlefield('wall-of-spears', owner=1)
        non_wall = self.g.battlefield('scryb-sprites', owner=1)

        can_block = self.gs.perm_querier.can_block
        self.assertFalse(can_block(wall, card))
        self.assertTrue(can_block(non_wall, card))

        # Goad not applicable due to summoning sickness
        self.gs.phase_mgr.set_phase(Phase.MAIN)
        self.assertTrue(any(a.__repr__() == 'Move to End Step' for a in self.gs.get_available_actions(0)))

        # Canot move to end step due to active goad
        self.g.next_turn()
        self.gs.phase_mgr.set_phase(Phase.MAIN)
        self.assertFalse(any(a.__repr__() == 'Move to End Step' for a in self.gs.get_available_actions(0)))

    def test_jump(self):
        """Target creature gains flying until end of turn."""
        card = self.g.hand('jump')
        target = self.g.battlefield('grizzly-bears')
        self.g.cast_and_accept(card, target, card.abilities[0])
        self.assertIn(KW.FLYING, target.keyword_abilities)

        self.g.next_turn(True)
        self.assertNotIn(KW.FLYING, target.keyword_abilities)

    def test_junun_efreet(self):
        """Flying At the beginning of your upkeep, sacrifice this creature unless you pay {BB}."""
        card = self.g.battlefield('junun-efreet')
        self.g.mana('BB')

        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        pay_bb = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(pay_bb)
        self.assertEqual(0, self.gs.mana_pools[0].available_mana['B'])

        self.g.next_turn(True)
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertIsNone(self.gs.pending_choice)

        self.g.next_turn(True)
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        sac = self.gs.pending_choice.get_actions()[1]
        self.gs.choice_mgr.choose(sac)
        self.assertIn(card, self.g.gy[0])
        self.assertIsNone(self.gs.pending_choice)

    def test_juxtapose_players_have_both_types(self):
        """You & opp exchange control of the creature you each control with the greatest MV.
        Then exchange control of artifacts the same way.
        (If 2+ cards of that type are tied for greatest, their controller chooses one of them.)
        MTG ruling: 'If one player doesn't control of the types, the other type exchange is still valid'"""
        card = self.g.hand('juxtapose')
        self.g.mana('UUUU')
        p0_c1 = self.g.battlefield('merfolk-of-the-pearl-trident')  # MV = 2
        p0_c2 = self.g.battlefield('grizzly-bears')  # MV = 2
        p1_c1 = self.g.battlefield('serra-angel', owner=1)
        p0_a1 = self.g.battlefield('sol-ring')  # MV = 1
        p0_a2 = self.g.battlefield('meekstone')  # MV = 1
        p1_a1 = self.g.battlefield('pyramids', owner=1)

        card_pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0])
        card_pipeline.resolve_ability()
        self.assertEqual(0, p0_c1.owner_id)  # not exhanged
        self.assertEqual(0, p1_c1.owner_id)  # exchanged
        self.assertEqual(1, p0_c2.owner_id)  # exchanged

        select_sol_ring = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(select_sol_ring)
        self.assertIsNone(self.gs.pending_choice)
        self.assertEqual(1, p0_a1.owner_id)  # exchanged
        self.assertEqual(0, p0_a2.owner_id)  # unexchanged
        self.assertEqual(0, p1_a1.owner_id)  # exchanged
        self.assertIsNone(self.gs.pending_choice)

    def test_juxtapose_one_player_doesnt_have_a_type(self):
        """You & opp exchange control of the creature you each control with the greatest MV.
        Then exchange control of artifacts the same way.
        (If 2+ cards of that type are tied for greatest, their controller chooses one of them.)
        MTG ruling: 'If one player doesn't control of the types, the other type exchange is still valid'"""
        card = self.g.hand('juxtapose')
        self.g.mana('UUUU')
        p0_c1 = self.g.battlefield('merfolk-of-the-pearl-trident')
        p1_c1 = self.g.battlefield('serra-angel', owner=1)
        p1_a1 = self.g.battlefield('pyramids', owner=1)

        card_pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0])
        card_pipeline.resolve_ability()
        self.assertIn(p1_c1, self.gs.boards[0])  # THE CARD IS ON THE CORRECT BOARD; OwnershipModQuery could be busted?
        self.assertEqual(0, p1_c1.owner_id)  # exchanged
        self.assertEqual(1, p0_c1.owner_id)  # exchanged
        self.assertEqual(1, p1_a1.owner_id)  # not exchanged since Player #0 had no artifacts
        self.assertIsNone(self.gs.pending_choice)

    def test_juzam_djinn(self):
        """At the beginning of your upkeep, this creature deals 1 damage to you."""
        card = self.g.battlefield('juzam-djinn')
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual([19, 20], self.gs.life)

        self.g.next_turn(True)
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual([19, 20], self.gs.life)


if __name__ == '__main__':
    unittest.main()
