import unittest
from unittest.mock import patch

from models.actions.ability_pipeline import AbilityPipeline
from models.actions.ability_pipeline_support import AbilityAction
from models.constants import KW
from models.cost import SacCardCost
from models.game_card.counter_tokens import HUNGER
from models.events_all import UpkeepEvent
from models.systems.phase import Phase
from tests.setup_helpers import TestGame


class TestCardsF(unittest.TestCase):
    def setUp(self):
        self.g = TestGame()
        self.gs = self.g.gs

    def test_fallen_angel(self):
        """Flying Sacrifice a creature: This creature gets +2/+1 until end of turn."""
        card = self.g.battlefield('fallen-angel')
        sac = self.g.battlefield('grizzly-bears')

        pipe = AbilityPipeline(0, self.gs, card, card.activated_abilities[0].eff_spec,
                               selected_extra_costs=[SacCardCost(selected_card=sac)])
        pipe.advance()
        pipe.resolve_ability()

        self.assertEqual(2 + card.props.power, card.power)
        self.assertEqual(1 + card.props.toughness, card.toughness)

        self.g.next_turn(True)
        self.assertEqual((card.props.power, card.props.toughness), (card.power, card.toughness))

    def test_falling_star_hit(self):
        """(This version) Select an opponent's creature. If a di roll is 1-5, deal 3 damage to it.
        (Printed card: Flip FS onto the playing area from >= 1 ft. FS deals 3 damage to each creature it lands on.
        Tap all creatures dealt damage by FS. If FS doesn't turn completely over at least once, it has no effect.)"""
        card = self.g.card('falling-star')
        target = self.g.battlefield('grizzly-bears', owner=1)

        with patch.object(self.gs, 'randomize_event', return_value=3):
            card.abilities[0].effect.resolve(self.gs, card, target)
        self.assertIn(target, self.g.gy[1])

    def test_falling_star_miss(self):
        """(This version) Select an opponent's creature. If a di roll is 1-5, deal 3 damage to it.
        (Printed card: Flip FS onto the playing area from >= 1 ft. FS deals 3 damage to each creature it lands on.
        Tap all creatures dealt damage by FS. If FS doesn't turn completely over at least once, it has no effect.)"""
        card = self.g.card('falling-star')
        target = self.g.battlefield('grizzly-bears', owner=1)

        with patch.object(self.gs, 'randomize_event', return_value=6):
            card.abilities[0].effect.resolve(self.gs, card, target)
        self.assertNotIn(target, self.g.gy[1])

    def test_false_orders(self):
        """Cast this spell only during the declare blockers step.
        Remove target creature defending player controls from combat.
        Creatures it was blocking that had become blocked by only that creature this combat become unblocked.
        You may have it block an attacking creature of your choice."""
        raise NotImplementedError()

    def test_farmstead(self):
        """Host has 'At your upkeep, you may pay {WW} to gain 1 life.'"""
        card = self.g.hand('farmstead')
        host = self.g.battlefield('plains')
        self.g.cast_and_accept(card, host, eff_spec=card.abilities[0])
        self.assertTrue(card.host is host)

        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        pay_ww = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(pay_ww)
        self.assertEqual(21, self.gs.life[0])
        self.assertIsNone(self.gs.pending_choice)

    def test_fastbond(self):
        """You may play any number of lands on each of your turns.
        For any land after the first in a turn, F deals 1 damage to you."""
        self.g.clear_hands()
        card = self.g.hand('fastbond')
        self.g.mana('G')
        forest = self.g.hand('forest')
        island = self.g.hand('island')
        plains = self.g.hand('plains')

        self.g.next_turn()
        pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0])
        pipeline.advance()
        pipeline.resolve_ability()

        self.g.cast_and_accept(forest, add_lots_of_mana=False)
        self.assertEqual(20, self.gs.life[0])
        self.assertTrue(self.gs.perm_querier.can_cast(island, 0))

        self.g.cast_and_accept(island, add_lots_of_mana=False)
        self.assertEqual(19, self.gs.life[0])

        self.gs.pile_mgr.destroy(card)
        self.assertFalse(self.gs.perm_querier.can_cast(plains, 0))

    def test_fasting(self):
        """At your upkeep, put a hunger counter on F. Destroy F if it has >=5 hunger counters.
        If you would begin your draw step, you may skip that step instead to gain 2 life.
        When you draw a card, destroy F."""
        card = self.g.battlefield('fasting')
        self.gs.event_mgr.emit(UpkeepEvent(0))
        self.assertEqual(1, card.counters.get_count(HUNGER))
        skip_draw_gain_life = self.gs.pending_choice.get_actions()[0]
        skip_draw_gain_life.play()

        self.g.next_turn()
        self.assertEqual(7, len(self.gs.pile_mgr.hands[0]))
        self.assertEqual(22, self.gs.life[0])

        self.gs.event_mgr.emit(UpkeepEvent(0))
        do_not_skip_draw = self.gs.pending_choice.get_actions()[1]
        do_not_skip_draw.play()
        self.gs.phase_mgr.set_phase(Phase.DRAW)
        self.assertEqual(8, len(self.gs.pile_mgr.hands[0]))
        self.assertIn(card, self.g.gy[0])

    def test_fear(self):
        """Host has fear (It can't be blocked except by artifact creatures and/or black creatures.)"""
        card = self.g.hand('fear')
        host = self.g.battlefield('grizzly-bears')
        self.g.cast_and_accept(card, host, card.abilities[0])
        self.assertTrue(self.g.card_has_a_registered_listener(card))

        artifact = self.g.battlefield('ornithopter', owner=1)
        black = self.g.battlefield('will-o-the-wisp', owner=1)
        illegal = self.g.battlefield('serra-angel', owner=1)

        can_block = self.gs.perm_querier.can_block
        self.assertTrue(can_block(artifact, host))
        self.assertTrue(can_block(black, host))
        self.assertFalse(can_block(illegal, host))

    def test_feedback(self):
        """At host's upkeep, F deals 1 damage to that player."""
        card = self.g.hand('feedback')
        host = self.g.battlefield('scryb-sprites', owner=1)
        self.g.cast_and_accept(card, host, card.abilities[0])

        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual([20, 20], self.gs.life)

        self.g.next_turn(True)
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual([20, 19], self.gs.life)

    def test_feint(self):
        """Tap all creatures blocking target attacking creature.
        Prevent all combat damage that would be dealt this turn by that creature and each creature blocking it."""
        card = self.g.card('feint')
        self.g.mana_for(card)
        attacker = self.g.battlefield('air-elemental')
        blocker = self.g.battlefield('serra-angel', owner=1)

        com = self.gs.combat_mgr.create_combat(attacker)
        com.add_blocker(blocker)

        card.abilities[0].effect.resolve(self.gs, card, attacker)

        self.gs.combat_mgr.handle_damage_step(False)
        self.assertTrue(blocker.is_tapped)
        self.assertIn(attacker, self.gs.boards[0])
        self.assertIn(blocker, self.gs.boards[1])

    def test_feldons_cane(self):
        """Shuffle your graveyard into your library"""
        card = self.g.battlefield('feldons-cane')
        aa = card.activated_abilities[0]
        gy1 = self.g.graveyard('lightning-bolt')
        gy2 = self.g.graveyard('ball-lightning')
        self.gs.pile_mgr.libraries[0].clear()
        self.g.activate_ability(aa)
        self.assertIn(gy1, self.gs.pile_mgr.libraries[0])
        self.assertEqual(0, len(self.g.gy[0]))

    def test_fellwar_stone_1(self):
        """{T}: Add one mana of any color that a land an opponent controls could produce"""
        fellwar_stone = self.g.battlefield('fellwar-stone')
        self.g.battlefield('plains', owner=1)
        fellwar_stone.activated_abilities[0].eff_spec.effect.resolve(self.gs, fellwar_stone, None)  # type: ignore
        self.assertEqual(1, len(self.gs.pending_choice.get_actions()))

    def test_fellwar_stone_2(self):
        """{T}: Add one mana of any color that a land an opponent controls could produce"""
        fellwar_stone = self.g.battlefield('fellwar-stone')
        self.g.battlefield('birds-of-paradise', owner=1)
        fellwar_stone.activated_abilities[0].eff_spec.effect.resolve(self.gs, fellwar_stone, None)  # type: ignore
        self.assertEqual(5, len(self.gs.pending_choice.get_actions()))

    def test_festival(self):
        """Cast this spell only during an opponent's upkeep. Creatures can't attack this turn."""
        card = self.g.hand('festival')
        self.g.mana('WWWW')
        self.assertNotIn(card, [a.source for a in self.gs.available_actions_from_hand()
                                if isinstance(a, AbilityPipeline)])
        attacker = self.g.battlefield('grizzly-bears', owner=1)
        self.g.next_turn(True)

        self.g.cast_and_accept(card, None, card.abilities[0])
        self.assertFalse(self.gs.perm_querier.can_attack(attacker))

    def test_field_of_dreams(self):
        """Players play with the top card of their libraries revealed"""
        card = self.g.battlefield('field-of-dreams')
        self.g.resolve_spell(card)
        top_card = self.gs.pile_mgr.libraries[0][0]
        self.assertTrue(top_card.is_face_up)
        self.gs.pile_mgr.draw(0)
        top_card = self.gs.pile_mgr.libraries[0][0]
        self.assertTrue(top_card.is_face_up)

    def test_fire_and_brimstone(self):
        """Fire and Brimstone deals 4 damage to opponent who attacked this turn and 4 damage to you."""
        card = self.g.hand('fire-and-brimstone')
        card.abilities[0].effect.resolve(self.gs, card)
        self.assertEqual([16, 20], self.gs.life)

        self.g.next_turn(True)
        attacker = self.g.battlefield('scryb-sprites', owner=1)  # 1/1
        self.g.combat(attacker, None)

        card.abilities[0].effect.resolve(self.gs, card)
        self.assertEqual([11, 16], self.gs.life)

    def test_fire_drake(self):
        """Flying {R}: This creature gets +1/+0 until end of turn. Activate only once each turn."""
        card = self.g.battlefield('fire-drake')
        self.g.mana('RR')
        aa = card.activated_abilities[0]

        self.assertTrue(aa.eff_spec.effect.can_activate(self.gs, card))
        self.g.activate_ability(aa)
        self.assertEqual(1 + card.props.power, card.power)
        self.assertFalse(aa.eff_spec.effect.can_activate(self.gs, card),
                         "Instead, look for available activated abilities via GameState")

        self.g.next_turn()
        self.assertTrue(aa.eff_spec.effect.can_activate(self.gs, card))
        self.assertEqual(card.props.power, card.power)

    def test_fire_sprites(self):
        """Flying {G}, {T}: Add {R}."""
        card = self.g.battlefield('fire-sprites')
        self.g.mana('G')
        self.g.activate_ability(card.activated_abilities[0])
        self.assertEqual(1, self.gs.mana_pools[0].available_mana['R'])
        self.assertEqual(0, self.gs.mana_pools[0].available_mana['G'])

    def test_fireball_one_target(self):
        """This spell costs {1} more to cast for each target beyond the first.
        F deals X damage divided evenly, rounded down, among any number of targets."""
        card = self.g.hand('fireball')  # XR
        self.g.mana('RRR')
        bears = self.g.battlefield('grizzly-bears', owner=1)  # 2/2

        pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0], x_value=2, targets=[bears])
        pipeline.advance()
        pipeline.resolve_ability()
        self.assertIn(bears, self.g.gy[1])

    def test_fireball_multi_target(self):
        """This spell costs {1} more to cast for each target beyond the first.
        F deals X damage divided evenly, rounded down, among any number of targets."""
        card = self.g.hand('fireball')  # XR
        self.g.mana('R' * 6)
        bears = self.g.battlefield('grizzly-bears', owner=1)  # 2/2
        lions = self.g.battlefield('savannah-lions', owner=1)  # 2/1

        pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0], x_value=4, targets=[bears, lions])
        pipeline.advance()
        pipeline.resolve_ability()
        self.assertIn(lions, self.g.gy[1])
        self.assertIn(bears, self.g.gy[1])
        self.assertEqual(0, len(self.gs.card_filter.on_player_board(0).untapped().mountains().result()))

    def test_fireball_couldnt_pay_the_1_extra(self):
        """This spell costs {1} more to cast for each target beyond the first.
        F deals X damage divided evenly, rounded down, among any number of targets."""
        # Casting uses the R and x=4, tapping all lands; since there is no mana to pay the extra {1}; spell fizzles
        card = self.g.hand('fireball')  # XR
        self.g.mana('R' * 5)
        bears = self.g.battlefield('grizzly-bears', owner=1)  # 2/2
        lions = self.g.battlefield('savannah-lions', owner=1)  # 2/1

        pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0], x_value=4, targets=[bears, lions])
        pipeline.advance()
        pipeline.resolve_ability()
        self.assertNotIn(lions, self.g.gy[1])
        self.assertNotIn(bears, self.g.gy[1])
        self.assertEqual(0, len(self.gs.card_filter.on_player_board(0).untapped().mountains().result()))

    def test_firebreathing(self):
        """Enchant creature {R}: Enchanted creature gets +1/+0 until end of turn."""
        card = self.g.hand('firebreathing')
        host = self.g.battlefield('scryb-sprites')  # 1/1
        self.g.cast_and_accept(card, host, card.abilities[0])
        self.g.mana('RR')

        self.g.activate_ability(card.activated_abilities[0])
        self.g.activate_ability(card.activated_abilities[0])
        self.assertEqual((3, 1), (host.power, host.toughness))

    def test_firestorm_phoenix(self):
        """If this card would die, bounce it instead; it cannot be re-summoned this turn"""
        self.gs.hands[0].clear()
        card = self.g.battlefield('firestorm-phoenix')  # 3/2
        bolt = self.g.hand('lightning-bolt')
        self.g.mana('RRRRRRRRRRRRR')
        self.g.cast_and_accept(bolt, card, bolt.abilities[0])
        self.assertIn(card, self.gs.hands[0])
        self.assertFalse(any(a.source is card for a in self.gs.available_actions_from_hand()))

        self.g.next_turn()
        self.assertTrue(any(a.source is card for a in self.gs.available_actions_from_hand()))

    def test_fishliver_oil(self):
        """Host has islandwalk"""
        card = self.g.hand('fishliver-oil')
        host = self.g.battlefield('grizzly-bears')
        blocker = self.g.battlefield('lord-of-atlantis', owner=1)
        self.g.cast_and_accept(card, host, card.abilities[0])

        can_block = self.gs.perm_querier.can_block
        self.assertTrue(can_block(blocker, host))

        self.g.mana('U', owner=1)
        self.assertFalse(can_block(blocker, host))

        self.gs.pile_mgr.destroy(card)
        self.assertTrue(can_block(blocker, host))

    def test_fissure(self):
        """Destroy target creature or land. It can't be regenerated."""
        card = self.g.hand('fissure')
        creature = self.g.battlefield('will-o-the-wisp', owner=1)  # {B}: Regenerate
        land = self.g.battlefield('plains', owner=1)
        artifact = self.g.battlefield('sol-ring', owner=1)
        self.g.mana('B', owner=1)

        # validate targeting
        targets = card.abilities[0].target_spec.get_targets(self.gs, card, card.abilities[0])
        self.assertIn(creature, targets)
        self.assertIn(land, targets)
        self.assertNotIn(artifact, targets)

        # will-o-the-wisp activated regen shield, but it should not be heeded
        self.g.activate_ability(creature.activated_abilities[0], owner=1)
        card.abilities[0].effect.resolve(self.gs, card, creature)
        self.assertIn(creature, self.g.gy[1])

    def test_flash_counter(self):
        """Counter target instant spell."""
        card = self.g.hand('flash-counter')
        instant = self.g.hand('lightning-bolt', owner=1)
        sorcery = self.g.hand('tsunami', owner=1)
        self.g.mana_for(card)
        self.g.mana_for(instant)
        self.g.mana_for(sorcery)
        swamp = self.g.battlefield('swamp')

        instant_pipe = AbilityPipeline(1, self.gs, instant, instant.abilities[0], targets=[0])
        instant_pipe.advance()
        sorcery_pipe = AbilityPipeline(1, self.gs, sorcery, sorcery.abilities[0])
        sorcery_pipe.advance()

        # validate targeting
        targets = card.abilities[0].target_spec.get_targets(self.gs, card, card.abilities[0])
        sources_on_stack = [action.source for action in targets if isinstance(action, AbilityAction)]
        self.assertIn(instant, sources_on_stack)
        self.assertNotIn(sorcery, sources_on_stack)

        card_pipe = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[targets[0]])
        card_pipe.advance()
        self.g.resolve_stack()

        self.assertEqual([20, 20], self.gs.life)
        self.assertEqual(0, len(self.gs.card_filter.in_play().islands().result()))
        self.assertIn(card, self.g.gy[0])
        self.assertIn(instant, self.g.gy[1])
        self.assertIn(sorcery, self.g.gy[1])

    def test_flash_flood_a(self):
        """Choose one - * Destroy target red permanent. * Return target Mountain to its owner's hand."""
        card = self.g.hand('flash-flood')
        red_perm = self.g.battlefield('monss-goblin-raiders', owner=1)
        illegal = self.g.battlefield('air-elemental', owner=1)
        self.g.mana_for(card)

        # validate targeting
        targets = card.abilities[0].target_spec.get_targets(self.gs, card, card.abilities[0])
        self.assertIn(red_perm, targets)
        self.assertNotIn(illegal, targets)

        card.abilities[0].effect.resolve(self.gs, card, red_perm)
        self.assertIn(red_perm, self.g.gy[1])

    def test_flash_flood_b(self):
        """Choose one - * Destroy target red permanent. * Return target Mountain to its owner's hand."""
        card = self.g.hand('flash-flood')
        dual_mountain = self.g.battlefield('plateau')
        mountain = self.g.battlefield('mountain', owner=1)
        illegal = self.g.battlefield('island', owner=1)

        # validate targeting
        targets = card.abilities[1].target_spec.get_targets(self.gs, card, card.abilities[1])
        self.assertIn(dual_mountain, targets)
        self.assertIn(mountain, targets)
        self.assertNotIn(illegal, targets)

        card.abilities[1].effect.resolve(self.gs, card, mountain)
        self.assertIn(mountain, self.gs.hands[1])

    def test_flashfires(self):
        """Destroy all Plains."""
        card = self.g.hand('flashfires')
        dual_plains = self.g.battlefield('plateau')
        plains = self.g.battlefield('plains', owner=1)
        swamp = self.g.battlefield('swamp', owner=1)

        card.abilities[0].effect.resolve(self.gs, card)
        self.assertIn(dual_plains, self.g.gy[0])
        self.assertIn(plains, self.g.gy[1])
        self.assertIn(swamp, self.gs.boards[1])

    def test_flight(self):
        """Enchant creature Enchanted creature has flying."""
        card = self.g.hand('flight')
        host = self.g.battlefield('grizzly-bears')
        self.g.cast_and_accept(card, host, card.abilities[0])
        self.assertIn(KW.FLYING, host.keyword_abilities)

        self.gs.pile_mgr.destroy(card)
        self.assertNotIn(KW.FLYING, host.keyword_abilities)

    def test_flood(self):
        """{UU}: Tap target creature without flying."""
        card = self.g.battlefield('flood')
        non_flier = self.g.battlefield('grizzly-bears', owner=1)
        flier = self.g.battlefield('serra-angel', owner=1)
        non_creature = self.g.battlefield('sol-ring', owner=1)
        self.g.mana('UU')

        # validate targeting
        targets = card.activated_abilities[0].eff_spec.target_spec.get_targets(self.gs, card,
                                                                               card.activated_abilities[0].eff_spec)
        self.assertIn(non_flier, targets)
        self.assertNotIn(flier, targets)
        self.assertNotIn(non_creature, targets)

        self.g.activate_ability(card.activated_abilities[0], non_flier)
        self.assertTrue(non_flier.is_tapped)

    def test_floral_spuzzem(self):
        """Whenever FS attacks & isn't blocked, you may destroy target opp artifact & FS assigns no combat damage EOT"""
        card = self.g.battlefield('floral-spuzzem')
        opp_art = self.g.battlefield('sol-ring', owner=1)
        your_art = self.g.battlefield('ornithopter')

        self.gs.combat_mgr.create_combat(card)
        self.gs.phase_mgr.set_phase(Phase.COMBAT_DAMAGE)
        self.assertTrue(any('SOL RING' in a.description for a in self.gs.pending_choice.get_actions()))
        self.assertFalse(any('ORNITHOPTER' in a.description for a in self.gs.pending_choice.get_actions()))

        destroy_and_forego = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(destroy_and_forego)
        self.assertEqual([20, 20], self.gs.life,
                         "phase.py CombatDamagePhase emits the event; "
                         "listeners_combat.py FloralSpuzzem correctly presents the choice to the user; "
                         "but CombatDamagePhase.on_enter() completes & assigns the damage before user selects the "
                         "callback in FloralSpuzzem")

        self.assertIn(opp_art, self.g.gy[1])
        self.assertIn(your_art, self.gs.boards[0])
        self.assertIsNone(self.gs.pending_choice)

    def test_flying_carpet(self):
        """{2}, {T}: Target creature gains flying until end of turn."""
        card = self.g.battlefield('flying-carpet')
        non_flier = self.g.battlefield('grizzly-bears')
        flier = self.g.battlefield('serra-angel')
        non_creature = self.g.battlefield('sol-ring')

        # validate targeting
        targets = card.activated_abilities[0].eff_spec.target_spec.get_targets(self.gs, card,
                                                                               card.activated_abilities[0].eff_spec)
        self.assertIn(non_flier, targets)
        self.assertIn(flier, targets)
        self.assertNotIn(non_creature, targets)

        card.activated_abilities[0].eff_spec.effect.resolve(self.gs, card, non_flier)
        self.assertIn(KW.FLYING, non_flier.keyword_abilities)

        self.g.next_turn()
        self.assertNotIn(KW.FLYING, non_flier.keyword_abilities)

    def test_fog(self):
        """Prevent all combat damage this turn"""
        card = self.g.hand('fog')
        attacker = self.g.battlefield('grizzly-bears', owner=1)  # 2/2
        bolt = self.g.hand('lightning-bolt', owner=1)

        self.g.next_turn(True)
        self.g.cast_and_accept(card, None, card.abilities[0])
        self.assertTrue(self.g.card_has_a_registered_listener(card))
        self.g.combat(attacker, None)
        self.assertEqual(20, self.gs.life[0])

        self.g.cast_and_accept(bolt, 0, bolt.abilities[0], owner=1)
        self.assertEqual(17, self.gs.life[0])  # doesn't prevent non-combat damage

        self.g.next_turn()
        self.g.combat(attacker, None)
        self.assertEqual(15, self.gs.life[0])  # effect wears off EOT

    def test_force_of_nature(self):
        """At your upkeep, this creature deals 8 damage to you unless you pay {GGGG}"""
        self.g.battlefield('force-of-nature')
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual(12, self.gs.life[0])

        self.g.mana('GGGGG')  # five forests
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        pay_gggg = self.gs.pending_choice.get_actions()[0]
        pay_gggg.play()
        self.assertEqual(1, len([c for c in self.gs.pile_mgr.boards[0]
                                 if c.props.slug == 'forest' and not c.is_tapped]))

    def test_force_spike_1(self):
        """Counter target spell unless its controller pays {1} ... This is the counter test"""
        card = self.g.hand('force-spike')
        bolt = self.g.hand('lightning-bolt', owner=1)
        self.g.mana('U')
        self.g.mana('RR', owner=1)

        bolt_pipeline = AbilityPipeline(1, self.gs, bolt, bolt.abilities[0], targets=[0])
        bolt_pipeline.advance()
        self.assertIn(bolt_pipeline, [a.pipeline for a in self.gs.action_stack.actions if isinstance(a, AbilityAction)])
        bolt_stack_action = next(a for a in self.gs.action_stack.actions)

        card_pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[bolt_stack_action])
        card_pipeline.advance()
        card_pipeline.resolve_ability()
        allow_bolt_countered = self.gs.pending_choice.get_actions()[1]
        allow_bolt_countered.play()
        self.assertTrue(20, self.gs.life[1])
        self.assertTrue(self.gs.pending_choice is None)

    def test_force_spike_2(self):
        """Counter target spell unless its controller pays {1} ... This is the pay mana test"""
        card = self.g.hand('force-spike')
        bolt = self.g.hand('lightning-bolt', owner=1)
        self.g.mana('U')
        self.g.mana('RR', owner=1)

        bolt_pipeline = AbilityPipeline(1, self.gs, bolt, bolt.abilities[0], targets=[0])
        bolt_pipeline.advance()
        self.assertIn(bolt_pipeline, [a.pipeline for a in self.gs.action_stack.actions if isinstance(a, AbilityAction)])
        bolt_stack_action = next(a for a in self.gs.action_stack.actions)

        card_pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[bolt_stack_action])
        card_pipeline.advance()
        card_pipeline.resolve_ability()
        pay_mana_to_prevent_counter = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(pay_mana_to_prevent_counter)

        # Force Spike is gone; Lightning Bolt remains.
        self.assertTrue(any(a.source is bolt for a in self.gs.action_stack.actions))
        self.assertFalse(any(a.source is card for a in self.gs.action_stack.actions))

        # Both players pass priority.
        self.gs.get_available_actions(self.gs.action_on_idx)[0].play()
        self.gs.get_available_actions(self.gs.action_on_idx)[0].play()

        self.assertEqual(17, self.gs.life[0])
        self.assertIsNone(self.gs.pending_choice)

    def test_forcefield(self):
        """{1}: The next time an unblocked creature of your choice would deal combat damage to you this turn,
        prevent all but 1 of that damage"""
        ff = self.g.battlefield('forcefield', owner=1)
        self.g.mana('U', owner=1)
        attacker = self.g.battlefield('grizzly-bears')  # 2/2
        self.gs.combat_mgr.create_combat(attacker)
        self.g.activate_ability(ff.activated_abilities[0], attacker, 1)
        self.gs.combat_mgr.handle_damage_step(False)
        self.assertEqual(19, self.gs.life[1])

    def test_forethought_amulet(self):
        """At your upkeep, pay {3} or sac FA. If an instant or sorcery source would deal >=3 damage to you,
        it deals 2 damage to you instead."""
        card = self.g.battlefield('forethought-amulet')
        self.g.mana('UUUUUUUU')
        self.gs.event_mgr.emit(UpkeepEvent(0))
        pay_mana = self.gs.pending_choice.get_actions()[0]
        pay_mana.play()

        self.g.next_turn(True)
        bolt = self.g.hand('lightning-bolt', owner=1)
        self.g.cast_and_accept(bolt, 0, bolt.abilities[0], owner=1)
        self.assertEqual(18, self.gs.life[0])

        self.g.next_turn(True)
        self.gs.event_mgr.emit(UpkeepEvent(0))
        sac_fa = self.gs.pending_choice.get_actions()[1]
        sac_fa.play()
        self.assertIn(card, self.g.gy[0])

    def test_fountain_of_youth(self):
        """{2}, {T}: You gain 1 life."""
        card = self.g.battlefield('fountain-of-youth')
        self.g.mana('WW')
        aa = card.activated_abilities[0]

        self.g.activate_ability(aa)
        self.assertEqual([21, 20], self.gs.life)

    def test_frankensteins_monster(self):
        """As FM enters, exile X creatures from your gy. If you can't, put FM into in gy instead of battlefield. X >= 0.
        For each creature card exiled this way, this creature enters with a +2/+0, +1/+1, or +0/+2 counter on it."""
        card = self.g.hand('frankensteins-monster')  # 0/1
        c1 = self.g.graveyard('savannah-lions')
        c2 = self.g.graveyard('tundra-wolves')
        self.g.mana('BBBB')

        pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0], x_value=2)
        pipeline.advance()
        pipeline.resolve_ability()

        reanimate_c1 = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(reanimate_c1)
        add_0_2 = self.gs.pending_choice.get_actions()[-1]
        self.gs.choice_mgr.choose(add_0_2)
        reanimate_c2 = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(reanimate_c2)
        add_1_1 = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(add_1_1)

        self.assertIn(c1, self.gs.boards[0])
        self.assertIn(c2, self.gs.boards[0])
        self.assertEqual((1, 4), (card.power, card.toughness))
        self.assertIsNone(self.gs.pending_choice)

    def test_frankensteins_monster_x_eq_0(self):
        """As FM enters, exile X creatures from your gy. If you can't, put FM into in gy instead of battlefield. X >= 0.
        For each creature card exiled this way, this creature enters with a +2/+0, +1/+1, or +0/+2 counter on it."""
        card = self.g.hand('frankensteins-monster')  # 0/1
        self.g.mana('BB')

        pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0], x_value=0)
        pipeline.advance()
        pipeline.resolve_ability()
        self.assertEqual((0, 1), (card.power, card.toughness))
        self.assertIn(card, self.gs.boards[0])

    def test_frankensteins_monster_cant_exile_x(self):
        """As FM enters, exile X creatures from your gy. If you can't, put FM into in gy instead of battlefield ... """
        card = self.g.hand('frankensteins-monster')  # 0/1
        self.g.mana('BBBB')

        pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0], x_value=2)
        pipeline.advance()
        pipeline.resolve_ability()
        self.assertIn(card, self.g.gy[0])

    def test_frozen_shade(self):
        """{B}: This creature gets +1/+1 until end of turn."""
        card = self.g.battlefield('frozen-shade')
        self.g.mana('BB')
        aa = card.activated_abilities[0]

        self.g.activate_ability(aa)
        self.g.activate_ability(aa)
        self.assertEqual((2 + card.props.power, 2 + card.props.toughness), (card.power, card.toughness))

        self.g.next_turn(True)
        self.assertEqual((card.props.power, card.props.toughness), (card.power, card.toughness))

    def test_fungusaur(self):
        """Whenever this creature is dealt damage, put a +1/+1 counter on it."""
        card = self.g.battlefield('fungusaur')  # 2/2
        timmy = self.g.battlefield('prodigal-sorcerer', owner=1)
        timmy.activated_abilities[0].eff_spec.effect.resolve(self.gs, timmy, card)

        self.assertEqual(1, card.damage_received_this_turn)
        self.assertEqual((3, 3), (card.power, card.toughness))

        self.g.next_turn()
        self.assertEqual((3, 3), (card.power, card.toughness))


if __name__ == '__main__':
    unittest.main()

