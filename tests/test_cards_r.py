import unittest

from models.actions.ability_pipeline import AbilityPipeline
from models.actions.cast import CastWithNoSpellEffect
from models.actions.advance_phase import PassTheTurn
from models.actions.stack_accept_counter import PassPriority
from models.constants import KW
from models.cost import RemoveCounterCost
from models.game_card.counter_tokens import PLUS_ONE, DREAM, CHARGE
from models.effects.resolvers_generic import RevealHands, Steal
from models.events_all import EndStepEvent, UpkeepEvent
from models.systems.phase import Phase
from tests.setup_helpers import TestGame


class TestCardsR(unittest.TestCase):
    def setUp(self):
        self.g = TestGame()
        self.gs = self.g.gs

    def test_rabid_wombat(self):
        """Vigilance This creature gets +2/+2 for each Aura attached to it."""
        card = self.g.battlefield('rabid-wombat')  # 0/1
        holy = self.g.hand('holy-strength')  # +1/+2
        unholy = self.g.hand('unholy-strength')  # +2/+1

        self.g.cast_and_accept(holy, card, holy.abilities[0])
        self.assertTrue((3, 5), (card.power, card.toughness))

        self.g.cast_and_accept(unholy, card, unholy.abilities[0])
        self.assertTrue((7, 7), (card.power, card.toughness))

    def test_radjan_spirit(self):
        """{T}: Target creature loses flying until end of turn."""
        card = self.g.battlefield('radjan-spirit')
        flier = self.g.battlefield('serra-angel', owner=1)
        non_flier = self.g.battlefield('grizzly-bears', owner=1)

        self.g.activate_ability(card.activated_abilities[0], flier)
        self.assertNotIn(KW.FLYING, flier.keyword_abilities)

        self.g.activate_ability(card.activated_abilities[0], non_flier)
        self.assertNotIn(KW.FLYING, non_flier.keyword_abilities)

    def test_rag_man(self):
        """{BBB}, {T}: Opp reveals their hand and discards a creature card at random. Activate only during your turn"""
        card = self.g.battlefield('rag-man')
        aa = card.activated_abilities[0]
        self.g.mana('BBBBBBBBB')
        opp_hand = self.gs.pile_mgr.hands[1]
        opp_hand.clear()
        self.g.hand('merfolk-of-the-pearl-trident', owner=1)
        self.g.hand('phantom-monster', owner=1)
        non_creature = self.g.hand('jump', owner=1)
        self.g.next_turn()

        self.g.activate_ability(aa, 1)
        self.assertIn(non_creature, opp_hand)
        self.assertEqual(2, len(opp_hand))
        self.g.next_turn()

        opp_hand.clear()
        self.g.hand('jump', owner=1)
        self.g.activate_ability(aa, 1)
        self.assertEqual(1, len(opp_hand))
        self.g.next_turn()

        opp_hand.clear()
        self.g.activate_ability(aa, 1)  # just make sure nothing blows up if the hand is empty

    def test_ragnar(self):
        """{GWU}, {T}: Regenerate target creature."""
        card = self.g.battlefield('ragnar')
        self.g.mana('GWU')
        target = self.g.battlefield('grizzly-bears')
        bolt = self.g.hand('lightning-bolt', owner=1)

        self.g.activate_ability(card.activated_abilities[0], target)
        self.g.cast_and_accept(bolt, target, bolt.abilities[0], 1)
        self.assertTrue(target.is_tapped)
        self.assertEqual(0, target.damage_received_this_turn)
        self.assertIn(target, self.gs.boards[0])

    def test_raise_dead(self):
        """Return target creature card from your graveyard to your hand."""
        card = self.g.hand('raise-dead')
        target = self.g.graveyard('grizzly-bears')
        self.g.graveyard('ornithopter', owner=1)
        self.g.graveyard('sol-ring')

        # validate targeting
        eff_spec = card.abilities[0]
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertEqual([target], targets)

        self.g.cast_and_accept(card, target, eff_spec)
        self.assertIn(target, self.gs.hands[0])

    def test_rakalite(self):
        """{2}: Prevent the next 1 damage that would be dealt to any target this turn. Bounce Rakalite at end step."""
        card = self.g.battlefield('rakalite')
        aa = card.activated_abilities[0]
        self.g.mana('BBBB')
        self.g.activate_ability(aa, 0)
        self.g.activate_ability(aa, 0)
        bolt = self.g.hand('lightning-bolt', owner=1)
        bolt.abilities[0].effect.resolve(self.gs, bolt, 0)
        self.assertEqual(19, self.gs.life[0])
        self.gs.phase_mgr.set_phase(Phase.END_STEP)
        self.assertIn(card, self.gs.pile_mgr.hands[0])

    def test_ramses_overdark(self):
        """{T}: Destroy target enchanted creature."""
        card = self.g.battlefield('ramses-overdark')
        aura = self.g.hand('holy-strength')
        host = self.g.battlefield('grizzly-bears')
        self.g.cast_and_accept(aura, host, aura.abilities[0])
        self.g.battlefield('scryb-sprites')

        # validate targeting
        eff_spec = card.activated_abilities[0].eff_spec
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertEqual([host], targets)

        self.g.activate_ability(card.activated_abilities[0], host)
        self.assertIn(host, self.g.gy[0])
        self.assertIn(aura, self.g.gy[0])

    def test_rapid_fire(self):
        """Cast this spell only before blockers are declared.
        Target creature gains first strike EOT. If it doesn't have rampage, that creature gains rampage 2 EOT."""
        card = self.g.hand('rapid-fire')
        self.g.mana_for(card)
        attacker = self.g.battlefield('grizzly-bears')

        self.gs.phase_mgr.set_phase(Phase.SECOND_MAIN)
        pipe = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[attacker])
        self.assertFalse(pipe.can_begin())

        self.g.next_turn()
        self.gs.combat_mgr.create_combat(attacker)
        self.g.cast_and_accept(card, attacker, card.abilities[0])
        self.assertIn(KW.FIRST_STRIKE, attacker.keyword_abilities)
        self.assertIn(KW.RAMPAGE_2, attacker.keyword_abilities)

        self.g.next_turn()
        self.assertEqual([], attacker.keyword_abilities)

    def test_rasputin_dreamweaver(self):
        """RD ETB w 7 dream counters.
        Remove a dream counter from RD: Add {C}.
        Remove a dream counter from RD: Prevent the next 1 damage that would be dealt to R EOT.
        At your upkeep, if RD started the turn untapped, add a dream ctr. RD can't have > 7 dream counters on it."""
        card = self.g.hand('rasputin-dreamweaver')  # 4/1
        self.g.cast_and_accept(card, None, card.abilities[4])
        self.assertEqual(7, card.counters.get_count(DREAM))

        # 7 dream counter max
        self.g.next_turn()
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual(7, card.counters.get_count(DREAM))

        # Dream counter for {C}
        add_c_pipe = AbilityPipeline(0, self.gs, card, card.activated_abilities[0].eff_spec,
                                     selected_extra_costs=[RemoveCounterCost(DREAM)])
        add_c_pipe.advance()
        add_c_pipe.resolve_ability()
        self.assertEqual(6, card.counters.get_count(DREAM))
        self.assertEqual(1, self.gs.mana_pools[0].available_mana['C'])

        # Dream counter for Prevent 1 Damage
        prevent_1 = AbilityPipeline(0, self.gs, card, card.activated_abilities[1].eff_spec,
                                    selected_extra_costs=[RemoveCounterCost(DREAM)])
        prevent_1.advance()
        prevent_1.resolve_ability()
        self.assertEqual(5, card.counters.get_count(DREAM))
        timmy = self.g.battlefield('prodigal-sorcerer', owner=1)
        self.g.cast_and_accept(timmy, card, timmy.activated_abilities[0].eff_spec, 1)
        self.assertEqual(0, card.damage_received_this_turn)
        self.assertIn(card, self.gs.boards[0])

        # Started turn untapped w fewer than 7 counters, add a counter
        card.untap()
        self.g.next_turn()
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual(6, card.counters.get_count(DREAM))

    def test_recall(self):
        """Discard X cards, then return X cards from your graveyard to your hand. Exile Recall."""
        self.gs.pile_mgr.hands[0].clear()
        card = self.g.hand('recall')
        h1 = self.g.hand('merfolk-of-the-pearl-trident')
        self.g.hand('monss-goblin-raiders')
        self.g.graveyard('serra-angel')
        gy2 = self.g.graveyard('shivan-dragon')
        self.g.mana('UUUUUUUUU')

        card_pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0], x_value=2)
        card_pipeline.resolve_ability()
        discard_h1 = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(discard_h1)
        discard_h2 = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(discard_h2)
        reanimate_gy1 = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(reanimate_gy1)
        reanimate_gy2 = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(reanimate_gy2)

        self.assertIn(h1, self.g.gy[0])
        self.assertIn(gy2, self.gs.hands[0])
        self.assertIsNone(self.gs.pending_choice)

    def test_reconstruction(self):
        """Return target artifact card from your graveyard to your hand."""
        card = self.g.hand('reconstruction')
        target = self.g.graveyard('sol-ring')
        self.g.graveyard('sol-ring', owner=1)
        self.g.graveyard('grizzly-bears')

        # validate targeting
        eff_spec = card.abilities[0]
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertEqual([target], targets)

        self.g.cast_and_accept(card, target, eff_spec)
        self.assertIn(target, self.gs.hands[0])

    def test_red_elemental_blast_a(self):
        """Choose one - * Counter target blue spell. * Destroy target blue permanent."""
        card = self.g.hand('red-elemental-blast')
        merfolk = self.g.hand('merfolk-assassin', owner=1)
        ring = self.g.hand('sol-ring', owner=1)
        self.g.mana_for(card)
        self.g.mana_for(merfolk)
        self.g.mana_for(ring)

        # push merfolk & ring onto stack
        CastWithNoSpellEffect(1, self.gs, merfolk).play()
        CastWithNoSpellEffect(1, self.gs, ring).play()

        # validate targeting
        eff_spec = card.abilities[0]
        target_cards = [spell.source for spell in eff_spec.target_spec.get_targets(self.gs, card, eff_spec)]
        self.assertEqual([merfolk], target_cards)
        target_spells = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)

        # push counterspell (countering merfolk) onto the stack
        card_pipe = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[target_spells[0]])
        card_pipe.advance()

        # resolve the stack & validate merfolk was countered but sol-ring was not
        self.g.resolve_stack()
        self.assertIn(merfolk, self.g.gy[1])
        self.assertIn(ring, self.gs.boards[1])

    def test_red_elemental_blast_b(self):
        """Choose one - * Counter target blue spell. * Destroy target blue permanent."""
        card = self.g.hand('red-elemental-blast')
        b1 = self.g.battlefield('merfolk-assassin', owner=1)
        b2 = self.g.battlefield('sunken-city', owner=1)
        self.g.battlefield('grizzly-bears', owner=1)

        # validate targeting
        eff_spec = card.abilities[1]
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertEqual([b1, b2], targets)

        self.g.cast_and_accept(card, b2, eff_spec)
        self.assertIn(b2, self.g.gy[1])

    def test_red_mana_battery(self):
        """{2}, {T}: Put a charge counter on RMB.
        {T}, Remove any number of charge counters from RMB: Add {R} + {R} * each charge counter removed this way."""
        card = self.g.battlefield('red-mana-battery')
        self.g.mana('WW')
        self.g.activate_ability(card.activated_abilities[0], 0)
        self.assertEqual(1, card.counters.get_count(CHARGE))

        self.g.next_turn()
        self.g.activate_ability(card.activated_abilities[0], 0)
        self.assertEqual(2, card.counters.get_count(CHARGE))

        self.g.next_turn()
        pipeline = AbilityPipeline(0, self.gs, card, card.activated_abilities[1].eff_spec, x_value=2)
        pipeline.advance()
        pipeline.resolve_ability()
        self.assertEqual(0, card.counters.get_count(CHARGE))
        self.assertEqual(3, self.gs.mana_pools[0].available_mana['R'])

    def test_red_ward(self):
        """Enchant creature Enchanted creature has protection from red. This effect doesn't remove this Aura."""
        card = self.g.hand('red-ward')
        host = self.g.battlefield('white-knight')
        self.g.cast_and_accept(card, host, card.abilities[0])
        self.assertIn(KW.PROTECTION_FROM_RED, host.keyword_abilities)
        self.assertIs(card.host, host)

    def test_reflecting_mirror(self):
        """{XX}, {T}: Change the target of target spell from you to your opponent, X = MV of that spell"""
        card = self.g.battlefield('reflecting-mirror')
        aa = card.activated_abilities[0]
        self.g.mana('W' * 30)
        self.g.mana('RR')
        bolt_1 = self.g.hand('lightning-bolt')
        random_creature = self.g.battlefield('savannah-lions')

        # can't activate: bolt doesn't target RM's owner
        bolt_v_creature = AbilityPipeline(0, self.gs, bolt_1, bolt_1.abilities[0], targets=[random_creature])
        bolt_v_creature.advance()
        self.assertFalse(aa.eff_spec.effect.can_activate(self.gs, card))  # spell must target you
        bolt_v_creature.resolve_ability()

        # can activate: bolt targets RM's owner & there's enough mana
        bolt_2 = self.g.hand('lightning-bolt')
        bolt_v_you = AbilityPipeline(0, self.gs, bolt_2, bolt_2.abilities[0], targets=[0])
        bolt_v_you.advance()
        bolt_on_stack = self.gs.action_stack.last_action
        self.assertTrue(aa.eff_spec.effect.can_activate(self.gs, card))  # enough mana & spell targets you
        aa_pipeline = AbilityPipeline(0, self.gs, card, aa.eff_spec, targets=[bolt_on_stack], x_value=1)
        aa_pipeline.advance()
        aa_pipeline.resolve_ability()
        bolt_v_you.resolve_ability()
        self.assertEqual([20, 17], self.gs.life)

        # can't activate: not enough mana (XXT) to activate
        self.g.next_turn()
        [self.gs.pile_mgr.destroy(c) for c in self.gs.card_filter.on_player_board(0).lands().result()]
        self.g.mana('R')
        bolt_3 = self.g.hand('lightning-bolt')
        bolt_v_you = AbilityPipeline(0, self.gs, bolt_3, bolt_3.abilities[0], targets=[0])
        bolt_v_you.advance()
        self.assertFalse(aa.eff_spec.effect.can_activate(self.gs, card))

    def test_regeneration(self):
        """{G}: Regenerate host.
        (The next time host would be destroyed EOT, instead tap & remove it from combat, and heal all damage on it.)"""
        card = self.g.hand('regeneration')
        host = self.g.battlefield('grizzly-bears')
        self.g.cast_and_accept(card, host, card.abilities[0])

        self.g.activate_ability(card.activated_abilities[0])
        blocker = self.g.battlefield('shivan-dragon', owner=1)
        self.g.combat(host, blocker)
        self.assertIn(host, self.gs.boards[0])
        self.assertTrue(host.is_tapped)
        self.assertEqual(0, host.damage_received_this_turn)

    def test_regrowth(self):
        """Return target card from your graveyard to your hand."""
        card = self.g.hand('regrowth')
        t1 = self.g.graveyard('grizzly-bears')
        t2 = self.g.graveyard('sol-ring')
        self.g.graveyard('ornithopter', owner=1)

        # validate targeting
        eff_spec = card.abilities[0]
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertEqual([t1, t2], targets)

        self.g.cast_and_accept(card, t2, eff_spec)
        self.assertIn(t2, self.gs.hands[0])

    def test_reincarnation(self):
        """Choose target creature. When that creature dies EOT, reanimate a creature from that creature's graveyard"""
        card = self.g.hand('reincarnation')
        gy1 = self.g.graveyard('serra-angel')
        self.g.graveyard('shivan-dragon')
        target = self.g.battlefield('merfolk-of-the-pearl-trident')
        self.g.cast_and_accept(card, target, card.abilities[0])
        self.gs.pile_mgr.destroy(target)

        reanimate_serra = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(reanimate_serra)

        self.assertIn(target, self.g.gy[0])
        self.assertIn(gy1, self.gs.boards[0])

    def test_relic_barrier(self):
        """{T}: Tap target artifact."""
        card = self.g.battlefield('relic-barrier')
        target = self.g.battlefield('sol-ring', owner=1)
        self.g.battlefield('grizzly-bears', owner=1)

        # validate targeting
        eff_spec = card.activated_abilities[0].eff_spec
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertEqual([card, target], targets)

        self.g.activate_ability(card.activated_abilities[0], target)
        self.assertTrue(target.is_tapped)

    def test_relic_bind(self):
        """Enchant artifact an opponent controls; Whenever host becomes tapped, choose one -
        * This Aura deals 1 damage to target player. * Target player gains 1 life."""
        card = self.g.hand('relic-bind')
        host = self.g.battlefield('sol-ring', owner=1)
        self.g.cast_and_accept(card, host, card.abilities[0])

        host.tap()
        p1_gain_one_life = self.gs.pending_choice.get_actions()[2]
        self.gs.choice_mgr.choose(p1_gain_one_life)
        self.assertEqual(21, self.gs.life[0])

    def test_remove_enchantments(self):
        """Return to your hand:
        1) all enchantments you both own & control,
        2) all Auras you own attached to perms you control,
        3) all Auras you own attached to attacking creatures your opponents control.
        Then destroy all:
        4) all other Auras attached to permanents you control,
        5) other enchantments you control,
        6) all other Auras attached to attacking creatures your opponents control."""
        your_hand = self.gs.hands[0]
        card = self.g.hand('remove-enchantments')
        self.g.mana('WW')
        c1 = self.g.battlefield('sunken-city')
        h2 = self.g.battlefield('island')
        c2 = self.g.battlefield('phantasmal-terrain')
        self.g.attach(c2, h2)
        attacker = self.g.battlefield('craw-wurm', owner=1)
        self.gs.combat_mgr.create_combat(attacker)
        c3 = self.g.battlefield('weakness')
        self.g.attach(c3, attacker)
        c4 = self.g.battlefield('weakness', owner=1)
        h4 = self.g.battlefield('shivan-dragon')
        self.g.attach(c4, h4)
        c5 = self.g.battlefield('kismet', owner=1)
        stealer = self.g.battlefield('merfolk-of-the-pearl-trident')
        Steal().resolve(self.gs, stealer, c5)
        c6 = self.g.battlefield('holy-strength', owner=1)
        self.g.attach(c6, attacker)
        unaffected = self.g.battlefield('crusade')
        Steal().resolve(self.gs, attacker, unaffected)

        self.g.cast_and_accept(card, eff_spec=card.abilities[0], add_lots_of_mana=False)
        self.assertIn(c1, your_hand)
        self.assertIn(c2, your_hand)
        self.assertIn(c3, your_hand)
        self.assertIn(c4, self.g.gy[1])
        self.assertIn(c5, self.g.gy[1])
        self.assertIn(c6, self.g.gy[1])
        self.assertIn(unaffected, self.gs.boards[1])

    def test_remove_soul(self):
        """Counter target creature spell."""
        card = self.g.hand('remove-soul')
        merfolk = self.g.hand('merfolk-assassin', owner=1)
        ring = self.g.hand('sol-ring', owner=1)
        self.g.mana_for(card)
        self.g.mana_for(merfolk)
        self.g.mana_for(ring)

        # push merfolk & ring onto stack
        CastWithNoSpellEffect(1, self.gs, merfolk).play()
        CastWithNoSpellEffect(1, self.gs, ring).play()

        # validate targeting
        eff_spec = card.abilities[0]
        target_cards = [spell.source for spell in eff_spec.target_spec.get_targets(self.gs, card, eff_spec)]
        self.assertEqual([merfolk], target_cards)
        target_spells = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)

        # push counterspell (countering merfolk) onto the stack
        card_pipe = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[target_spells[0]])
        card_pipe.advance()

        # resolve the stack & validate merfolk was countered but sol-ring was not
        self.g.resolve_stack()
        self.assertIn(merfolk, self.g.gy[1])
        self.assertIn(ring, self.gs.boards[1])

    def test_reset(self):
        """Cast this spell only during an opponent's turn after their upkeep step. Untap all lands you control."""
        card = self.g.hand('reset')
        island_1 = self.g.battlefield('island')
        self.g.battlefield('island')
        self.assertNotIn(card, [a.source for a in self.gs.available_actions_from_hand()
                                if isinstance(a, AbilityPipeline)])

        PassTheTurn(0, self.gs).play()
        island_1.tap()
        self.assertTrue(island_1.is_tapped)
        self.gs.phase_mgr.set_phase(Phase.MAIN)
        card.abilities[0].effect.resolve(self.gs, card)
        self.assertFalse(island_1.is_tapped)

    def test_resurrection(self):
        """Return target creature card from your graveyard to the battlefield."""
        card = self.g.hand('resurrection')
        target = self.g.graveyard('grizzly-bears')
        self.g.graveyard('ornithopter', owner=1)
        self.g.graveyard('sol-ring')

        # validate targeting
        eff_spec = card.abilities[0]
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertEqual([target], targets)

        self.g.cast_and_accept(card, target, eff_spec)
        self.assertIn(target, self.gs.boards[0])

    def test_revelation(self):
        """Players play with their hands revealed"""
        card = self.g.card('revelation')
        RevealHands().resolve(self.gs, card)
        self.gs.event_mgr.register(card.abilities[0].effect, card)
        hand = self.gs.pile_mgr.hands[0]
        self.assertTrue(all(c.is_face_up for c in hand))
        self.gs.pile_mgr.draw(0, 1)
        self.assertTrue(all(c.is_face_up for c in hand))

    def test_reverberation(self):
        """All damage that would be dealt this turn by target sorcery spell is redirected to that spell's controller"""
        card = self.g.hand('reverberation')
        self.g.mana('UUUU')
        sorcery = self.g.hand('hurricane', owner=1)  # deals X to each flier & player
        self.g.mana('GGG', owner=1)

        sorcery_pipeline = AbilityPipeline(1, self.gs, sorcery, sorcery.abilities[0], x_value=2)
        sorcery_pipeline.advance()
        sorcery_spell = self.gs.action_stack.last_action

        card_pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[sorcery_spell])
        card_pipeline.advance()
        card_pipeline.resolve_ability()

        sorcery_pipeline.resolve_ability()
        self.assertEqual(16, self.gs.life[1])

    def test_reverse_damage(self):
        """The next time a source of your choice would deal damage to you this turn, prevent that damage.
        You gain life equal to the damage prevented this way."""
        damage_dealer = self.g.battlefield('grizzly-bears', owner=1)
        PassTheTurn(0, self.gs).play()
        card = self.g.card('reverse-damage')
        self.g.cast_and_accept(card, damage_dealer, card.abilities[0])
        self.g.combat(damage_dealer, None)
        self.assertEqual(22, self.gs.life[0])

    def test_reverse_polarity(self):
        """You gain X life, where X is twice the damage dealt to you so far this turn by artifacts."""
        card = self.g.hand('reverse-polarity')
        a1 = self.g.battlefield('juggernaut', owner=1)
        a2 = self.g.battlefield('sol-ring')

        # juggernaut deals 2 random damage & sol-ring deals 3 random damage to P#0
        self.gs.apply_damage(a1, 2, 0)
        self.gs.apply_damage(a2, 3, 0)

        self.g.cast_and_accept(card, None, card.abilities[0])
        self.assertEqual([25, 20], self.gs.life)  # 20 - 5 + 10 = 25

    def test_ring_of_immortals(self):
        """{3}, {T}: Counter target instant or Aura spell that targets a permanent you control."""
        card = self.g.battlefield('ring-of-immortals')
        disenchant = self.g.hand('disenchant', owner=1)
        aura = self.g.hand('animate-artifact', owner=1)
        non = self.g.hand('fissure', owner=1)
        opp_swamp = self.g.battlefield('swamp', owner=1)
        self.g.mana('WWW')
        self.g.mana_for(card)
        self.g.mana_for(disenchant)
        self.g.mana_for(aura)
        self.g.mana_for(non)

        # push disenchant, animate-artifact, fissure onto stack
        disenchant_pipe = AbilityPipeline(1, self.gs, disenchant, disenchant.abilities[0], targets=[card])
        disenchant_pipe.advance()
        aura_pipe = AbilityPipeline(1, self.gs, aura, aura.abilities[0], targets=[card])
        aura_pipe.advance()
        fissure_pipe = AbilityPipeline(1, self.gs, non, non.abilities[0], targets=[opp_swamp])
        fissure_pipe.advance()

        # validate targeting; disenchant & animate-artifact are legal; fissure is not
        eff_spec = card.abilities[0]
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertEqual([disenchant, aura], [t.source for t in targets])

        # push ring-of-immortal counter (countering disenchant) onto the stack
        card_pipe = AbilityPipeline(0, self.gs, card, card.activated_abilities[0].eff_spec, targets=[targets[0]])
        card_pipe.advance()

        # resolve the stack & validate disenchant was countered but power-artifact & fissure got through
        self.g.resolve_stack()
        self.assertIn(card, self.gs.boards[0])
        self.assertIs(aura.host, card)
        self.assertIn(opp_swamp, self.g.gy[1])

    def test_righteousness(self):
        """Target blocking creature gets +7/+7 until end of turn."""
        card = self.g.hand('righteousness')
        attacker = self.g.battlefield('grizzly-bears')
        blocker = self.g.battlefield('merfolk-of-the-pearl-trident')  # 1/1
        com = self.gs.combat_mgr.create_combat(attacker)
        com.add_blocker(blocker)

        # validate targeting
        eff_spec = card.abilities[0]
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertEqual([blocker], targets)

        self.g.cast_and_accept(card, blocker, eff_spec)
        self.assertEqual((8, 8), (blocker.power, blocker.toughness))

    def test_riptide(self):
        """Tap all blue creatures."""
        card = self.g.hand('riptide')
        merfolk = self.g.battlefield('merfolk-assassin')
        opp_merfolk = self.g.battlefield('merfolk-assassin', owner=1)
        city = self.g.battlefield('sunken-city')
        bears = self.g.battlefield('grizzly-bears')

        self.g.cast_and_accept(card, None, card.abilities[0])
        self.assertTrue(merfolk.is_tapped)
        self.assertTrue(opp_merfolk.is_tapped)
        self.assertFalse(city.is_tapped)
        self.assertFalse(bears.is_tapped)

    def test_riven_turnbull(self):
        """{T}: Add {B}."""
        card = self.g.battlefield('riven-turnbull')
        self.g.activate_ability(card.activated_abilities[0])
        self.assertEqual(1, self.gs.mana_pools[0].available_mana['B'])
        self.assertTrue(card.is_tapped)

    def test_rock_hydra(self):
        """XRR RH enters with X +1/+1 counters.
        For each 1 damage that would be dealt to this creature, if it has a +1/+1 counter on it, remove a +1/+1 counter
        & prevent that 1 damage.
        {R}: Prevent the next 1 damage that would be dealt to RH EOT.
        {RRR}: Add a +1/+1 counter on this creature. Activate only during your upkeep."""
        card = self.g.hand('rock-hydra')
        self.g.mana('RRRRRR')
        pipeline = AbilityPipeline(0, self.gs, card, card.abilities[3])
        pipeline.advance()
        possible_actions = self.gs.pending_choice.get_actions()
        self.assertEqual({1, 2, 3, 4}, {a.x for a in possible_actions})

        pipeline.x_value = 4
        pipeline.resolve_ability()  # RH = 4/4
        self.assertEqual(4, card.counters.get_count(PLUS_ONE))

        bolt = self.g.hand('lightning-bolt', owner=1)
        self.g.cast_and_accept(bolt, card, bolt.abilities[0], 1)
        self.assertEqual(0, card.damage_received_this_turn)
        self.assertEqual(1, card.counters.get_count(PLUS_ONE))  # RH = 1/1
        self.assertEqual(1, card.power)

        self.g.mana('RRR')
        aa_add_ctr = card.activated_abilities[1]
        self.g.activate_ability(aa_add_ctr, card)
        self.assertEqual(2, card.counters.get_count(PLUS_ONE))  # RH = 2/2

        random_source = self.g.battlefield('merfolk-of-the-pearl-trident', owner=1)
        self.g.next_turn(True)
        self.g.mana('R')
        aa_prevent = card.activated_abilities[0]
        self.g.activate_ability(aa_prevent, card)
        self.g.combat(random_source, card)
        self.assertEqual(0, card.damage_received_this_turn)

    def test_rocket_launcher(self):
        """{2}: RL deals 1 damage to any target. Destroy this artifact at end step.
        Activate only if you've controlled this artifact continuously since the beginning of your most recent turn."""
        card = self.g.battlefield('rocket-launcher')
        aa = card.activated_abilities[0]
        self.g.mana('RR')
        can_activate_effect = aa.eff_spec.effect.can_activate(self.gs, card)
        self.assertFalse(can_activate_effect)

        self.g.next_turn()
        self.g.activate_ability(aa, 1)
        self.assertEqual(19, self.gs.life[1])

        self.gs.event_mgr.emit(EndStepEvent(0))
        self.assertIn(card, self.g.gy[0])

    def test_rod_of_ruin(self):
        """{3}, {T}: This artifact deals 1 damage to any target."""
        card = self.g.battlefield('rod-of-ruin')
        timmy = self.g.battlefield('prodigal-sorcerer', owner=1)
        self.g.mana('WWW')

        # validate targeting
        eff_spec = card.activated_abilities[0].eff_spec
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertEqual([timmy, 0, 1], targets)

        self.g.activate_ability(card.activated_abilities[0], timmy)
        self.assertIn(timmy, self.g.gy[1])

    def test_rohgahh_of_kher_keep(self):
        """At your upkeep, you may pay {RRR} or: tap ROKK, all Kobolds of Kher Keep & opponent gains control of them.
        Creatures you control named Kobolds of Kher Keep get +2/+2."""
        card = self.g.battlefield('rohgahh-of-kher-keep')
        kobold = self.g.battlefield('kobolds-of-kher-keep')  # 0/1
        self.assertEqual(2, kobold.power)

        self.g.mana('RRR')
        self.gs.event_mgr.emit(UpkeepEvent(0))
        the_bad_option = self.gs.pending_choice.get_actions()[1]
        self.gs.choice_mgr.choose(the_bad_option)
        self.assertTrue(card.is_tapped)
        self.assertTrue(kobold.is_tapped)
        self.assertEqual(1, card.owner_id)
        self.assertEqual(1, kobold.owner_id)

    def test_royal_assassin(self):
        """{T}: Destroy target tapped creature."""
        card = self.g.battlefield('royal-assassin')
        lions = self.g.battlefield('savannah-lions')
        bears = self.g.battlefield('grizzly-bears', owner=1)
        self.g.battlefield('osai-vultures', owner=1)
        lions.tap()
        bears.tap()

        # validate targeting
        eff_spec = card.activated_abilities[0].eff_spec
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertEqual([lions, bears], targets)

        self.g.cast_and_accept(card, bears, eff_spec)
        self.assertIn(bears, self.g.gy[1])

    def test_rubinia_soulsinger(self):
        """You may choose not to untap Rubinia Soulsinger during your untap step.
        {T}: Gain control of target creature for as long as you control RS and RS remains tapped."""
        card = self.g.battlefield('rubinia-soulsinger')
        aa = card.activated_abilities[0]
        target = self.g.battlefield('air-elemental', owner=1)
        self.g.next_turn()
        self.g.activate_ability(aa, target)
        self.assertEqual(0, target.owner_id)

        self.g.next_turn()
        self.assertTrue(any(a for a in self.gs.pending_choice.get_actions() if a.description.startswith('Untap rubin')))

        card.untap()
        self.assertEqual(1, target.owner_id)

        self.g.next_turn()
        self.g.activate_ability(aa, target)
        self.assertEqual(0, target.owner_id)
        self.gs.pile_mgr.destroy(card)
        self.assertEqual(1, target.owner_id)

    def test_rukh_egg(self):
        """When RE dies, create a 4/4 red Bird creature token with flying at the beginning of the next end step."""
        card = self.g.battlefield('rukh-egg')
        self.gs.pile_mgr.destroy(card)

        self.assertEqual(0, len(self.gs.card_filter.in_play().creatures().result()))
        self.gs.phase_mgr.set_phase(Phase.END_STEP)
        self.assertEqual(1, len(self.gs.card_filter.by_slug('rukh').result()))

    def test_rust(self):
        """Counter target activated ability from an artifact source. (Mana abilities can't be targeted.)"""
        self.gs.hands[0].clear()
        card = self.g.hand('rust')
        standard_counterspell = self.g.hand('counterspell')
        self.g.mana('GUU')
        self.g.mana('W' * 10, owner=1)
        self.g.next_turn(True)

        # spell is an artifact but not an AA
        artifact = self.g.hand('relic-barrier', owner=1)  # {T}: Tap target artifact
        aa = artifact.activated_abilities[0]
        CastWithNoSpellEffect(1, self.gs, artifact).play()
        castable_cards = [a.source for a in self.gs.get_available_actions(0) if isinstance(a, AbilityPipeline)]
        self.assertIn(standard_counterspell, castable_cards)
        self.assertNotIn(card, castable_cards)

        PassPriority(0, self.gs).play()
        PassPriority(1, self.gs).play()
        self.assertEqual([], self.gs.action_stack.actions)

        # spell is an artifact activated ability
        target_for_aa = self.g.battlefield('ornithopter', owner=1)
        pipeline = AbilityPipeline(1, self.gs, artifact, eff_spec=aa.eff_spec, targets=[target_for_aa])
        pipeline.advance()
        castable_cards = [a.source for a in self.gs.get_available_actions(0) if isinstance(a, AbilityPipeline)]
        self.assertNotIn(standard_counterspell, castable_cards)
        self.assertIn(card, castable_cards)


if __name__ == '__main__':
    unittest.main()
