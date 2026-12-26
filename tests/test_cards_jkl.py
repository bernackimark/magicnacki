import unittest

from models.actions.ability_pipeline import AbilityPipeline
from models.constants import KW, Zone
from models.cost import DiscardACard
from models.game_card.card_filter_funcs import CF
from models.game_card.counter_tokens import MINUS_ZERO_ONE, MATRIX
from models.systems.phase import Phase
from tests.setup_helpers import TestGame

class TestCardsJKL(unittest.TestCase):
    def setUp(self):
        self.g = TestGame()
        self.gs = self.g.gs

    def test_jacques_le_vert(self):
        """Green creatures you control get +0/+2."""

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

    def test_jalum_tome(self):
        """{2}, {T}: Draw a card, then discard a card."""

    def test_jandors_ring(self):
        """{2}, {T}, Discard the last card you drew this turn: Draw a card."""

    def test_jandors_saddlebags(self):
        """{3}, {T}: Untap target creature."""

    def test_jayemdae_tome(self):
        """{4}, {T}: Draw a card."""

    def test_jihad(self):
        """As J ETB, choose a color. White creatures get +2/+1 as long as opp controls a nontoken perm of that color.
        When opp controls no nontoken permanents of the chosen color, sac J."""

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
        card.abilities[0].effect.resolve(self.gs, card, 1)  # type: ignore
        self.assertEqual(18, self.gs.life[1])

    def test_juggernaut(self):
        """This creature attacks each combat if able. This creature can't be blocked by Walls."""

    def test_jump(self):
        """Target creature gains flying until end of turn."""

    def test_junun_efreet(self):
        """Flying At the beginning of your upkeep, sacrifice this creature unless you pay {BB}."""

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
