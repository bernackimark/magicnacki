import unittest

from models.actions.ability_pipeline import AbilityPipeline
from models.actions.cast import CastWithNoSpellEffect
from models.constants import KW
from models.cost import ExileCardCost
from models.events_all import EndStepEvent
from models.systems.phase import Phase
from tests.exceptions_for_tests import ListenerRegistrationOutsideOfBattlefield, ManaError, OneOffError
from tests.setup_helpers import TestGame

class TestCardsN(unittest.TestCase):
    def setUp(self):
        self.g = TestGame()
        self.gs = self.g.gs

    def test_nafs_asp_pays_path(self):
        """Whenever NA deals damage to opp, at any point up to opp's next draw phase, opp pays {1} or loses 1 life"""
        [h.clear() for h in self.gs.hands]
        card = self.g.battlefield('nafs-asp')  # 1/1
        plains = self.g.battlefield('plains', owner=1)

        self.gs.phase_mgr.set_phase(Phase.MAIN)
        self.g.combat(card, None)
        self.assertEqual(19, self.gs.life[1])

        emblem = self.gs.emblem_mgr.emblems[0]
        pipeline = AbilityPipeline(1, self.gs, card, emblem.eff_spec, is_emblem=True)
        pipeline.advance()
        pipeline.resolve_ability()
        self.assertTrue(plains.is_tapped)

        self.g.next_turn(True)
        self.gs.phase_mgr.set_phase(Phase.DRAW)
        self.assertEqual(19, self.gs.life[1])

    def test_nafs_asp_unpaid_path(self):
        """Whenever NA deals damage to opp, at any point up to opp's next draw phase, opp pays {1} or loses 1 life"""
        [h.clear() for h in self.gs.hands]
        card = self.g.battlefield('nafs-asp')  # 1/1

        self.gs.phase_mgr.set_phase(Phase.MAIN)
        self.g.combat(card, None)
        self.assertEqual(19, self.gs.life[1])

        self.g.next_turn(True)
        self.gs.phase_mgr.set_phase(Phase.DRAW)
        self.assertEqual(18, self.gs.life[1])
        self.assertEqual(0, len(self.gs.emblem_mgr.emblems))

    def test_nameless_race(self):
        """As NR ETB, pay any amount of life <=
        the count of white nontoken permanents your opponents control + count of white cards in their graveyards.
        NR's power and toughness are each equal to the life paid as it entered."""
        card = self.g.hand('nameless-race')
        self.g.mana_for(card)
        self.g.battlefield('white-knight', owner=1)
        self.g.graveyard('serra-angel', owner=1)
        self.g.battlefield('white-knight')
        self.g.battlefield('serra-angel')

        self.g.cast_and_accept(card)

        self.assertEqual(3, len(self.gs.pending_choice.get_actions()))  # Pay 0, 1, or 2 life
        pay_2_for_a_2_2 = self.gs.pending_choice.get_actions()[-1]
        self.gs.choice_mgr.choose(pay_2_for_a_2_2)
        self.assertEqual([18, 20], self.gs.life)
        self.assertEqual((2, 2), (card.power, card.toughness))
        self.assertIsNone(self.gs.pending_choice)

    def test_natural_selection(self):
        """Look at the top 3 cards of target player's library, then put them back in any order.
        You may have that player shuffle."""
        self.gs.pile_mgr.libraries[1].clear()
        card = self.g.hand('natural-selection')
        c1 = self.g.library('aladdins-ring', owner=1)
        c2 = self.g.library('barls-cage', owner=1)
        c3 = self.g.library('candelabra-of-tawnos', owner=1)

        self.g.cast_and_accept(card, 1)
        order_cba = self.gs.pending_choice.get_actions()[-2]
        self.gs.choice_mgr.choose(order_cba)
        self.assertEqual([c3, c2, c1], self.gs.pile_mgr.libraries[1])

    def test_nebuchadnezzar(self):
        """{X}, {T}: Choose a card name. Opp reveals X cards at random from their hand.
        Then that player discards all cards with that name revealed this way."""
        self.gs.hands[1].clear()
        island = self.g.hand('island', owner=1)
        swamp1 = self.g.hand('swamp', owner=1)
        swamp2 = self.g.hand('swamp', owner=1)
        card = self.g.battlefield('nebuchadnezzar')
        aa = card.activated_abilities[0]
        self.g.mana('BBB')

        self.g.activate_ability(aa, x_value=3)

        name_swamp = next(a for a in self.gs.pending_choice.get_actions() if a.description == 'Name Swamp')
        self.gs.choice_mgr.choose(name_swamp)
        self.assertIn(swamp1, self.g.gy[1])
        self.assertIn(swamp2, self.g.gy[1])
        self.assertIn(island, self.gs.hands[1])

        self.g.next_turn()
        self.gs.hands[1].clear()
        island = self.g.hand('island', owner=1)
        pipeline = AbilityPipeline(0, self.gs, card, aa.eff_spec, x_value=1)
        pipeline.advance()
        pipeline.resolve_ability()

        name_swamp = next(a for a in self.gs.pending_choice.get_actions() if a.description == 'Name Swamp')
        self.gs.choice_mgr.choose(name_swamp)
        self.assertIn(island, self.gs.hands[1])

    def test_necropolis(self):
        """Exile a creature card from your graveyard: Put X +0/+1 counters on this creature, X = the exiled card's MV"""
        self.g.graveyard('merfolk-of-the-pearl-trident')  # U
        air_elemental = self.g.graveyard('air-elemental')  # 3UU
        card = self.g.battlefield('necropolis')  # 0/1
        aa = card.activated_abilities[0]

        pipeline = AbilityPipeline(0, self.gs, card, aa.eff_spec, targets=[card])
        exile_air_elemental = ExileCardCost(selected_card=air_elemental)
        pipeline.cost_results = [exile_air_elemental.pay(self.gs, card)]
        pipeline.advance()
        pipeline.resolve_ability()

        self.assertEqual(card.toughness, 6)
        self.assertIn(air_elemental, self.gs.exiles[0])

    def test_nether_shadow(self):
        """At your upkeep, if NS is in your gy w >=3 creatures above it, you may put this card onto the battlefield"""
        card = self.g.battlefield('nether-shadow')
        self.gs.pile_mgr.destroy(card)
        self.g.graveyard('ornithopter')
        self.g.graveyard('grizzly-bears')

        # not enough creatures above NS
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertIsNone(self.gs.pending_choice)

        # enough above NS, give owner option to reanimate
        self.g.graveyard('shivan-dragon')
        print('Dragon in gy')
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        reanimate_nether_shadow = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(reanimate_nether_shadow)
        self.assertIn(card, self.gs.boards[0])

        raise ListenerRegistrationOutsideOfBattlefield("If NS never ETB, listener is never registered")

    def test_nether_void(self):
        """Whenever a player casts a spell, counter it unless that player pays {3}"""
        self.g.battlefield('nether-void')
        target1 = self.g.hand('merfolk-of-the-pearl-trident')
        self.g.mana('U')
        add_to_stack_action = CastWithNoSpellEffect(0, self.gs, target1)
        add_to_stack_action.play()
        self.assertIn(target1, self.g.gy[0])  # not enough mana to prevent nether-void counter
        self.assertFalse(len(self.gs.action_stack.actions))

        target2 = self.g.hand('lightning-bolt')
        self.g.mana('RRRR')
        ap = AbilityPipeline(0, self.gs, target2, target2.abilities[0], targets=[1])
        ap.finish()
        ap.resolve_ability()
        pay_mana_to_prevent_counter_action = self.gs.pending_choice.get_actions()[0]
        pay_mana_to_prevent_counter_action.play()

        self.assertEqual(17, self.gs.life[1])
        self.assertTrue(all(c.is_tapped for c in self.gs.card_filter.on_player_board(0).mountains().result()))

    def test_nettling_imp(self):
        """{T}: Choose target non-Wall creature the active player has controlled continuously since BOT.
        That creature attacks this turn if able. Destroy at end step if it didn't attack this turn.
        Activate only during an opponent's turn, before attackers are declared."""
        card = self.g.battlefield('nettling-imp')
        aa = card.activated_abilities[0]
        legal_target = self.g.battlefield('savannah-lions', owner=1)
        legal_target_2 = self.g.battlefield('tundra-wolves', owner=1)
        illegal_target_1 = self.g.battlefield('wall-of-brambles', owner=1)

        self.g.next_turn(True)
        illegal_target_2 = self.g.battlefield('merfolk-of-the-pearl-trident', owner=1)
        targets = aa.eff_spec.target_spec.get_targets(self.gs, card)
        self.assertIn(legal_target, targets)
        self.assertNotIn(illegal_target_1, targets)
        self.assertNotIn(illegal_target_2, targets)

        self.assertNotIn(KW.GOAD, legal_target.keyword_abilities)
        self.g.activate_ability(aa, legal_target)
        self.assertIn(KW.GOAD, legal_target.keyword_abilities)

        self.g.next_turn()
        festival = self.g.hand('festival')  # no creatures may attack
        self.g.cast_and_accept(festival, None, festival.abilities[0])
        self.g.activate_ability(aa, legal_target_2)
        self.gs.event_mgr.emit(EndStepEvent(1))
        self.assertIn(legal_target_2, self.g.gy[1])

    def test_nevinyrrals_disk(self):
        """This artifact enters tapped. {1}, {T}: Destroy all artifacts, creatures, and enchantments."""
        card = self.g.hand('nevinyrrals-disk')
        art = self.g.battlefield('sol-ring')
        creature = self.g.battlefield('savannah-lions', owner=1)
        enchant = self.g.battlefield('bad-moon')
        land = self.g.battlefield('plains', owner=1)
        self.g.cast_and_accept(card)
        self.assertTrue(card.is_tapped)

        self.g.next_turn()
        self.g.activate_ability(card.activated_abilities[0])
        self.assertIn(art, self.g.gy[0])
        self.assertIn(creature, self.g.gy[1])
        self.assertIn(enchant, self.g.gy[0])
        self.assertNotIn(land, self.g.gy[1])
        self.assertIn(card, self.g.gy[0])

    def test_niall_silvain(self):
        """{GGGG}, {T}: Regenerate target creature."""
        card = self.g.battlefield('niall-silvain')
        self.g.mana('GGGG')
        target = self.g.battlefield('grizzly-bears')
        bolt = self.g.hand('lightning-bolt', owner=1)

        self.g.activate_ability(card.activated_abilities[0], target)
        self.g.cast_and_accept(bolt, target, bolt.abilities[0])
        self.assertIn(target, self.gs.boards[0])
        self.assertTrue(target.is_tapped)

    def test_nicol_bolas(self):
        """At your upkeep, sac NB unless you pay {UBR}. Whenever NB deals damage to an opp, opp discards their hand."""
        card = self.g.battlefield('nicol-bolas')
        self.g.mana('UBR')

        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        pay_ubr = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(pay_ubr)

        self.g.combat(card, None)
        self.assertEqual(0, len(self.gs.hands[1]))

    def test_nightmare(self):
        """N's power and toughness are each equal to the number of Swamps you control."""
        swamp = self.g.battlefield('swamp')
        self.g.battlefield('swamp', owner=1)
        card = self.g.battlefield('nightmare')

        self.assertEqual((1, 1), (card.power, card.toughness))
        self.gs.pile_mgr.destroy(swamp)
        self.assertIn(card, self.g.gy[0])

    def test_north_star(self):
        """For 1 spell EOT, you may spend mana as though it were mana of any type to pay that spell's mana cost.
        (Additional costs are still paid normally.) (see readme.md)"""
        self.gs.hands[0].clear()
        card = self.g.battlefield('north-star')
        aa = card.activated_abilities[0]
        self.g.mana('BBBB')
        self.g.mana('R')
        wolves = self.g.hand('tundra-wolves')  # W
        bolt = self.g.hand('lightning-bolt')  # R

        self.gs.phase_mgr.set_phase(Phase.MAIN)
        pipeline = AbilityPipeline(0, self.gs, card, aa.eff_spec)
        pipeline.advance()
        pipeline.resolve_ability()
        self.assertTrue(self.g.card_has_a_registered_listener(card))

        self.gs.action_on_idx = 0
        print(self.gs.available_actions_from_hand())
        raise ManaError("Fails in GameState line 252 (self.mana_pools[self.action_on_idx].can_pay(c.casting_cost)), "
                        "which probably nevers queries for mana produced")

    def test_northern_paladin(self):
        """{WW}, {T}: Destroy target black permanent."""
        card = self.g.battlefield('northern-paladin')
        self.g.mana('WW')
        target = self.g.battlefield('bog-wraith', owner=1)
        self.g.battlefield('black-knight', owner=1)

        self.g.validate_targeting(card, [target], True)

        self.g.activate_ability(card.activated_abilities[0], target)
        self.assertIn(target, self.g.gy[1])

    def test_nova_pentacle(self):
        """{3}, {T}: The next time a source of your choice would deal damage to you this turn,
        that damage is dealt to target creature of an opponent's choice instead"""
        self.g.clear_hands()
        card = self.g.battlefield('nova-pentacle')
        aa = card.activated_abilities[0]
        self.g.mana('WWW')
        random_creature = self.g.battlefield('grizzly-bears', owner=1)
        bolt = self.g.hand('lightning-bolt', owner=1)
        self.g.mana('R', owner=1)

        self.g.next_turn(True)
        bolt_pipeline = AbilityPipeline(1, self.gs, bolt, bolt.abilities[0], targets=[0])
        bolt_pipeline.advance()

        # creates a listener for DamageProposedEvent where the source is the target source
        ## (do I instead need to seek out in-flight DameProposedEvents?
        nova_pipeline = AbilityPipeline(0, self.gs, card, aa.eff_spec,
                                        targets=[bolt_pipeline])  # doesn't this need to be the AbilityItem on stack?
        nova_pipeline.advance()
        nova_pipeline.resolve_ability()
        self.assertTrue(self.g.card_has_a_registered_listener(card))

        # The Listener is created, listening to DamageProposedEvent ...
        # however: that event has already been emitted; we don't trigger DamageProposedEvent a second time,
        #### Is that true?  bolt_pipeline.advance() creates DamageProposedEvent??
        # so NovaPentacle's on_event(DamageProposedEvent) is never called ...
        # This isn't specific to this Effect its true for any Listener so ...
        # Create this test again in a generic test script

        bolt_pipeline.resolve_ability()

        raise OneOffError()

        self.assertIn(random_creature, self.g.gy[1])
        self.assertEqual([20, 20], self.gs.life)


if __name__ == '__main__':
    unittest.main()
