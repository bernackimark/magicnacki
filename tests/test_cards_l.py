import unittest

from models.actions.ability_pipeline import AbilityPipeline
from models.constants import KW, Zone
from models.cost import DiscardACard
from models.game_card.card_filter_funcs import CF
from models.game_card.counter_tokens import MINUS_ZERO_ONE, MATRIX
from models.systems.phase import Phase
from tests.setup_helpers import TestGame

class TestCardsL(unittest.TestCase):
    def setUp(self):
        self.g = TestGame()
        self.gs = self.g.gs

    def test_lady_caleria(self):
        """{T}: Lady Caleria deals 3 damage to target attacking or blocking creature."""

    def test_lady_evangela(self):
        """{WB}, {T}: Prevent all combat damage that would be dealt by target creature this turn."""

    def test_lance(self):
        """Enchant creature Enchanted creature has first strike."""

    def test_land_equilibrium(self):
        """If an opponent who controls at least as many lands as you do would put a land onto the battlefield,
        that player instead puts that land onto the battlefield then sacrifices a land of their choice;
        the effect listens to ZoneChangeEvent where zone.to_zone == Zone.BATTLEFIELD"""
        self.g.battlefield('land-equilibrium')
        self.g.mana('RR')
        self.g.mana('BG', owner=1)
        opp_land = self.g.hand('island', owner=1)
        self.gs.pile_mgr.move_card(opp_land, Zone.BATTLEFIELD, cause='cast', emit_zone_event=True)
        self.assertEqual(3, len(self.gs.pending_choice.get_actions()), 'Should have options to sac one of 3 lands')

        self.gs.choice_mgr.clear_current()
        self.g.mana('RRRRR')
        opp_land = self.g.hand('swamp', owner=1)
        self.gs.pile_mgr.move_card(opp_land, Zone.BATTLEFIELD, cause='cast', emit_zone_event=True)
        self.assertEqual(None, self.gs.pending_choice, 'Should not trigger if you own more lands')

    def test_land_tax(self):
        """At your upkeep, if an opp controls more lands than you,
        you may search your library for up to 3 basic land cards, reveal them, put them into your hand, then shuffle."""

    def test_lands_edge_discard_a_land(self):
        """Discard a card: If the discarded card was a land card, LE deals 2 damage to target player ..."""
        self.gs.hands[0].clear()
        island = self.g.hand('island')
        card = self.g.battlefield('lands-edge')
        aa = card.activated_abilities[0]

        pipeline = AbilityPipeline(0, self.gs, card, aa.eff_spec, targets=[1],
                                   selected_extra_costs=[DiscardACard(CF.cards_in_your_hand(), selected_card=island)])
        pipeline.advance()
        pipeline.resolve_ability()
        self.assertIn(island, self.g.gy[0])
        self.assertEqual(18, self.gs.life[1])

    def test_lands_edge_discard_a_non_land(self):
        """Discard a card: If the discarded card was a land card, LE deals 2 damage to target player ..."""
        self.gs.hands[0].clear()
        lions = self.g.hand('savannah-lions')
        card = self.g.battlefield('lands-edge')
        aa = card.activated_abilities[0]

        pipeline = AbilityPipeline(0, self.gs, card, aa.eff_spec, targets=[1],
                                   selected_extra_costs=[DiscardACard(CF.cards_in_your_hand(), selected_card=lions)])
        pipeline.advance()
        pipeline.resolve_ability()
        self.assertIn(lions, self.g.gy[0])
        self.assertEqual(20, self.gs.life[1])

    def test_lesser_werewolf(self):
        """{B}: If LW's power is >= 1, it gets -1/-0 EOT &
        put a -0/-1 counter on target creature blocking or blocked by LW.
        Activate only during the declare blockers step."""
        card = self.g.battlefield('lesser-werewolf')  # 2/4
        aa = card.activated_abilities[0]
        blocker = self.g.battlefield('giant-spider', owner=1)  # 2/4
        self.g.mana('B')

        self.g.next_turn()
        ability = AbilityPipeline(0, self.gs, card, aa.eff_spec)
        self.assertFalse(ability.can_begin())
        self.gs.combat_mgr.create_combat(card)
        com = self.gs.combat_mgr.get_combat(card)
        com.blockers.append(blocker)
        self.gs.phase_mgr.set_phase(Phase.DECLARE_BLOCKERS)
        self.g.activate_ability(aa, blocker)
        self.assertEqual(1, card.power)
        self.assertEqual(1, blocker.counters.get_count(MINUS_ZERO_ONE))

        self.g.next_turn()
        self.assertEqual(2, card.power)

    def test_leviathan(self):
        """This creature enters tapped and doesn't untap during your untap step.
        At your upkeep, you may sac two Islands to untap this creature.
        This creature can't attack unless you sacrifice two Islands. (This cost is paid as attackers are declared.)"""
        card = self.g.hand('leviathan')
        self.g.mana('UUUUUUUUUUUUUUUUUUU')

        pipeline = AbilityPipeline(0, self.gs, card, card.spells[0], targets=[card])
        pipeline.advance()
        pipeline.resolve_ability()
        self.assertTrue(card.is_tapped)

        self.g.next_turn()
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        untap = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(untap)
        self.assertFalse(card.is_tapped)
        self.assertFalse(self.gs.perm_querier.can_attack(card))

        self.gs.phase_mgr.set_phase(Phase.MAIN)
        pay_to_attack = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(pay_to_attack)
        self.assertTrue(self.gs.perm_querier.can_attack(card))
        card.tap()

        self.g.next_turn()
        self.assertTrue(card.is_tapped)

    def test_ley_druid(self):
        """{T}: Untap target land."""

    def test_library_of_alexandria(self):
        """{T}: Add {C}.
        {T}: Draw a card. Activate only if you have exactly seven cards in hand."""
        card = self.g.battlefield('library-of-alexandria')
        aa_add_mana = card.activated_abilities[0]
        aa_draw_card = card.activated_abilities[1]

        self.g.activate_ability(aa_add_mana, 0)
        self.assertEqual(1, self.gs.mana_pools[0].available_mana.get('C'))

        self.g.next_turn()
        self.assertEqual(7, len(self.gs.pile_mgr.hands[0]))
        ability = AbilityPipeline(0, self.gs, card, aa_draw_card.eff_spec)
        self.assertTrue(ability.can_begin())
        self.g.activate_ability(aa_draw_card, 0)

        self.g.next_turn()
        self.assertTrue(8, len(self.gs.pile_mgr.hands[0]))
        ability = AbilityPipeline(0, self.gs, card, aa_draw_card.eff_spec)
        self.assertFalse(ability.can_begin())

    def test_library_of_leng_max_hand_size(self):
        """You have no maximum hand size."""
        h = self.gs.hands[0]
        self.gs.pile_mgr.draw(0, 1, print_output=False)
        self.assertEqual(8, len(h))

        # validates that discarding works normally
        move_to_end_step = self.gs.get_available_actions(0)[0]
        move_to_end_step.play()
        self.assertTrue(self.gs.get_available_actions(0)[0].description.startswith('Discard'))
        discard_card = self.gs.get_available_actions(0)[0]
        discard_card.play()

        self.g.next_turn()
        self.gs.pile_mgr.draw(0, 10, print_output=False)
        self.g.battlefield('library-of-leng')
        move_to_end_step = self.gs.get_available_actions(0)[0]
        move_to_end_step.play()
        self.assertTrue(1, self.gs.player_turn_idx)

    def test_library_of_leng_discard_listener(self):
        """If an effect causes you to discard a card, you may put it atop your library instead of your gy."""
        self.gs.hands[0].clear()
        card_in_hand = self.g.hand('island')
        self.g.battlefield('library-of-leng')

        self.gs.pile_mgr.discard(card_in_hand)
        move_atop_lib = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(move_atop_lib)
        self.assertIn(card_in_hand, self.gs.pile_mgr.libraries[0])
        self.assertEqual([], self.g.gy[0])

    def test_lich(self):
        """As L ETB, you lose life equal to your life total. You don't lose the game for having 0 or less life.
        If you would gain life, draw that many cards instead.
        Whenever you're dealt Y damage, sac Y nontoken permanents. If you can't, you lose the game ...
        (continued in another test)"""
        # play Lich; score = 0; game is not over
        hand = self.gs.hands[0]
        hand.clear()
        card = self.g.hand('lich')
        self.g.cast_and_accept(card, eff_spec=card.abilities[0])
        self.assertEqual(0, self.gs.life[0])
        self.assertFalse(self.gs.is_game_over)

        # try to gain 1 life; score is still 0; draw 1 card instead
        self.gs.score_mgr.increment_life(p_id=0, amt=1, source=None)
        self.assertEqual(0, self.gs.life[0])
        self.assertEqual(1, len(hand))

        # damage is dealt; sac that many perms
        bears = self.g.battlefield('grizzly-bears')
        random_source = self.g.battlefield('tundra-wolves', owner=1)
        self.gs.apply_damage(random_source, 1, 0)
        self.assertEqual(-1, self.gs.life[0])
        sac_bears = self.gs.pending_choice.get_actions()[-1]
        self.gs.choice_mgr.choose(sac_bears)
        self.assertIn(bears, self.g.gy[0])

        # damage is dealt; not enough perms; game is over
        self.gs.apply_damage(random_source, 15, 0)
        self.assertTrue(self.gs.is_game_over)

    def test_lich_2(self):
        """... When L is put into a graveyard from the battlefield, you lose the game."""
        # play Lich; score = 0; game is not over
        hand = self.gs.hands[0]
        hand.clear()
        card = self.g.hand('lich')
        self.g.cast_and_accept(card, eff_spec=card.abilities[0])
        self.assertEqual(0, self.gs.life[0])
        self.assertFalse(self.gs.is_game_over)

        # send Lich to gy; game is over
        self.gs.pile_mgr.destroy(card)
        self.assertTrue(self.gs.is_game_over)

    def test_life_chisel(self):
        """Sac a creature: You gain life = sacrificed creature's toughness. Activate only during your upkeep."""

    def test_life_matrix(self):
        """... Put a matrix counter on target creature & that creature gains
        'Remove a matrix counter from this creature: Regenerate this creature.' ..."""
        card = self.g.battlefield('life-matrix')
        aa = card.activated_abilities[0]
        creature = self.g.battlefield('grizzly-bears')  # vanilla creature w no abilities
        self.g.mana('WWWW')
        self.assertEqual([], creature.activated_abilities)

        self.g.activate_ability(aa, creature)
        self.assertEqual(1, creature.counters.get_count(MATRIX))
        self.assertEqual(1, len(creature.activated_abilities))

        self.gs.pile_mgr.destroy(card)
        self.assertEqual(1, len(creature.activated_abilities))  # verify the ability remains on card

    def test_lifeblood(self):
        """Whenever a Mountain an opponent controls becomes tapped, you gain 1 life."""

    def test_lifeforce(self):
        """{GG}: Counter target black spell."""

    def test_lifelace(self):
        """Target spell or permanent becomes green. (Mana symbols on that permanent remain unchanged.)"""

    def test_lifetap(self):
        """Whenever a Forest an opponent controls becomes tapped, you gain 1 life."""

    def test_lightning_bolt(self):
        """Lightning Bolt deals 3 damage to any target."""

    def test_living_armor(self):
        """{T}, sac LA: Put X +0/+1 counters on target creature, where X is that creature's mana value."""

    def test_living_artifact(self):
        """Whenever you're dealt damage, put that many vitality counters on this LA.
        At your upkeep, you may remove a vitality counter from this Aura. If you do, you gain 1 life."""

    def test_living_lands(self):
        """All Forests are 1/1 creatures that are still lands."""

    def test_living_plane(self):
        """All lands are 1/1 creatures that are still lands."""

    def test_living_wall(self):
        """Defender u003ciu003e(This creature can't attack.)u003c/iu003e {1}: Regenerate this creature."""

    def test_livonya_silone(self):
        """Legendary landwalk (This creature can't be blocked as long as defending player controls a legendary land.)"""

    def test_llanowar_elves(self):
        """{T}: Add {G}."""

    def test_lord_of_atlantis(self):
        """Other Merfolk get +1/+1 and have islandwalk"""

    def test_lord_of_the_pit(self):
        """At your upkeep, sac a creature other than this creature. If you can't, LOTP deals 7 damage to you."""

    def test_lord_magnus(self):
        """Creatures with plainswalk or forestwalk can be blocked as though they didn't have that walk"""

    def test_lure(self):
        """Enchant creature All creatures able to block enchanted creature do so."""

    def test_lurker(self):
        """This creature can't be the target of spells (not AAs) unless it attacked or blocked this turn"""
        card = self.g.battlefield('lurker')
        bolt = self.g.hand('lightning-bolt')
        orcish_artillery = self.g.battlefield('orcish-artillery')  # {T}: do damage to any target
        aa = orcish_artillery.activated_abilities[0]

        self.assertFalse(self.gs.perm_querier.can_target(card, bolt, eff_spec=bolt.abilities[0]))
        self.assertTrue(self.gs.perm_querier.can_target(card, orcish_artillery, eff_spec=aa.eff_spec))

        self.g.combat(card, None)
        self.assertTrue(self.gs.perm_querier.can_target(card, bolt, eff_spec=bolt.abilities[0]))


if __name__ == '__main__':
    unittest.main()
