import unittest

from models.actions.ability_pipeline import AbilityPipeline
from models.actions.ability_pipeline_support import SelectXAction2
from models.actions.cast import CastWithNoSpellEffect
from models.cost import SacCardCost
from models.game_card.modifiers import KWAMod
from models.systems.phase import Phase
from models.constants import Zone, KW
from tests.setup_helpers import TestGame


class TestCardsD(unittest.TestCase):
    def setUp(self):
        self.g = TestGame()
        self.gs = self.g.gs

    def test_dakkon_blackblade(self):
        """Dakkon Blackblade's power and toughness are each equal to the number of lands you control."""
        mountain = self.g.battlefield('mountain')
        self.g.battlefield('birds-of-paradise')
        taiga = self.g.battlefield('taiga')
        self.g.battlefield('forest', owner=1)
        card = self.g.battlefield('dakkon-blackblade')

        self.assertEqual((2, 2), (card.power, card.toughness))

        self.gs.pile_mgr.destroy(mountain)
        self.assertEqual((1, 1), (card.power, card.toughness))

        self.gs.pile_mgr.destroy(taiga)
        self.assertEqual(0, card.toughness)
        self.assertIn(card, self.g.gy[0])

    def test_damping_field(self):
        """Players can't untap more than one artifact during their untap steps."""
        self.g.battlefield('damping-field')
        a1 = self.g.battlefield('sol-ring')
        a1.tap()

        self.g.next_turn()
        self.assertFalse(a1.is_tapped)  # if only one tapped artifact, the choice is not offered

        a2 = self.g.battlefield('colossus-of-sardia')
        a1.tap()
        a2.tap()

        self.g.next_turn()
        untap_a1 = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(untap_a1)
        self.assertFalse(a1.is_tapped)
        self.assertTrue(a2.is_tapped)
        self.assertIsNone(self.gs.pending_choice)

        a1.tap()
        a2.tap()
        self.g.next_turn()
        self.assertTrue(a1.is_tapped)
        self.assertTrue(a2.is_tapped)
        leave_all_tapped = self.gs.pending_choice.get_actions()[-1]
        self.gs.choice_mgr.choose(leave_all_tapped)
        self.assertTrue(a1.is_tapped)
        self.assertTrue(a2.is_tapped)
        self.assertIsNone(self.gs.pending_choice)

    def test_dance_of_many(self):
        """... When DOM ETB, create a token copy of target nontoken creature -- copies its original props w/o mods ...
        When DOM LTB, exile the token. When the token LTB, sac DOM"""
        card = self.g.hand('dance-of-many')
        target = self.g.battlefield('grizzly-bears')  # 2/2
        aura = self.g.hand('holy-strength')  # +1/+2
        self.g.cast_and_accept(aura, target, aura.abilities[0])
        self.assertEqual(3, target.power)

        self.g.cast_and_accept(card, target, card.abilities[1])
        the_copy = next(c for c in self.gs.boards[0] if not c.is_land and c not in (card, target, aura))
        self.assertEqual(Zone.BATTLEFIELD, the_copy.zone)
        self.assertEqual(2, the_copy.power)

        self.g.next_turn()
        self.assertTrue(self.gs.perm_querier.can_attack(the_copy))

        self.gs.pile_mgr.sacrifice(card)
        self.assertNotIn(the_copy, self.gs.boards[0])

    def test_dark_heart_of_the_wood(self):
        """Sacrifice a Forest: You gain 3 life."""
        card = self.g.battlefield('dark-heart-of-the-wood')
        forest = self.g.battlefield('forest')

        pipe = AbilityPipeline(0, self.gs, card, card.activated_abilities[0].eff_spec,
                               selected_extra_costs=[SacCardCost(selected_card=forest)])
        pipe.advance()
        pipe.resolve_ability()
        self.assertEqual(23, self.gs.life[0])
        self.assertIn(forest, self.g.gy[0])

    def test_dark_ritual(self):
        """Add {BBB}."""
        card = self.g.hand('dark-ritual')
        self.g.mana('B')
        self.g.cast_and_accept(card, eff_spec=card.abilities[0], add_lots_of_mana=False)
        self.assertEqual(3, self.gs.mana_pools[0].available_mana['B'])

    def test_dark_sphere(self):
        """{T}, sac DS: The next time a source of your choice would deal damage to you this turn, prevent it // 2"""
        card = self.g.battlefield('dark-sphere')
        damager = self.g.battlefield('shivan-dragon', owner=1)  # 5/5

        self.g.next_turn(True)
        pipe = AbilityPipeline(0, self.gs, card, card.activated_abilities[0].eff_spec, targets=[damager],
                               selected_extra_costs=[SacCardCost(selected_card=card)])
        pipe.advance()
        pipe.resolve_ability()
        self.assertIn(card, self.g.gy[0])

        self.gs.combat_mgr.create_combat(damager)
        self.gs.combat_mgr.handle_damage_step(False)
        self.assertEqual(18, self.gs.life[0],
                         "dark-sphere definition is wrong & needs its own effect class; no current way to handle //2")

    def test_darkness(self):
        """Prevent all combat damage that would be dealt this turn."""
        card = self.g.hand('darkness')
        attacker = self.g.battlefield('serra-angel', owner=1)  # 4/4
        bolt = self.g.hand('lightning-bolt', owner=1)
        self.g.mana('R', owner=1)

        # prevent combast damage
        self.g.next_turn(True)
        self.g.cast_and_accept(card, eff_spec=card.abilities[0])
        self.gs.combat_mgr.create_combat(attacker)
        self.gs.combat_mgr.handle_damage_step(False)
        self.assertEqual(20, self.gs.life[0])

        # allow through non-combat damage
        self.g.cast_and_accept(bolt, 0, bolt.abilities[0], 1, False)
        self.assertEqual(17, self.gs.life[0])

    def test_davenant_archer(self):
        """{T}: This creature deals 1 damage to target attacking or blocking creature."""
        card = self.g.battlefield('davenant-archer')
        attacker = self.g.battlefield('scryb-sprites', owner=1)

        self.g.next_turn(True)
        eff_spec = card.activated_abilities[0].eff_spec
        self.assertNotIn(attacker, eff_spec.target_spec.get_targets(self.gs, card, eff_spec))
        self.gs.combat_mgr.create_combat(attacker)
        self.assertIn(attacker, eff_spec.target_spec.get_targets(self.gs, card, eff_spec))

        eff_spec.effect.resolve(self.gs, card, attacker)
        self.assertIn(attacker, self.g.gy[1])

        # extra test on combat manager to ensure a creature killed before combat damage doesn't deal its damage
        self.gs.combat_mgr.handle_damage_step(False)
        self.assertEqual(20, self.gs.life[0])

    def test_deadfall(self):
        """Creatures with forestwalk can be blocked as though they didn't have forestwalk."""
        card = self.g.battlefield('deadfall')
        self.g.mana('G')
        attacker = self.g.battlefield('savannah-lions')  # 2/1
        attacker.modifiers.append(KWAMod(s=attacker, item=KW.FORESTWALK))
        blocker = self.g.battlefield('monss-goblin-raiders')

        self.g.next_turn(True)
        self.assertTrue(self.gs.perm_querier.can_block(blocker, attacker))

        self.gs.pile_mgr.destroy(card)
        self.assertFalse(self.gs.perm_querier.can_block(blocker, attacker))

    def test_deathgrip(self):
        """{BB}: Counter target green spell."""
        card = self.g.battlefield('deathgrip')
        self.g.mana('BB')
        non_green = self.g.hand('sol-ring', owner=1)
        green = self.g.hand('grizzly-bears', owner=1)
        self.g.mana('RRGG', owner=1)

        # push green spell & non-green spell onto stack
        CastWithNoSpellEffect(1, self.gs, non_green).play()
        CastWithNoSpellEffect(1, self.gs, green).play()

        # validate that the green -- and non the non-green spell -- can be targeted
        eff_spec = card.abilities[0]
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertNotIn(non_green, [spell.source for spell in targets])  # type: ignore
        self.assertIn(green, [spell.source for spell in targets])  # type: ignore

        # push deathgrip (countering the green spell) onto the stack
        card_pipe = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[targets[0]])
        card_pipe.advance()

        # resolve the stack & validate sol-ring was not countered but grizzly-bears was
        self.g.resolve_stack()
        self.assertIn(green, self.g.gy[1])
        self.assertIn(non_green, self.gs.boards[1])

    def test_deathlace(self):
        """Target spell or permanent becomes black"""
        card = self.g.hand('deathlace')
        target = self.g.battlefield('aisling-leprechaun', owner=1)  # Green
        self.g.cast_and_accept(card, target, card.abilities[0])
        self.assertEqual(['B'], target.colors)

    def test_death_ward(self):
        """Regenerate target creature."""
        card = self.g.hand('death-ward')
        bolt = self.g.hand('lightning-bolt', owner=1)
        target = self.g.battlefield('grizzly-bears')
        self.g.mana('W')
        self.g.mana('R', owner=1)

        bolt_pipe = AbilityPipeline(1, self.gs, bolt, bolt.abilities[0], targets=[target])
        bolt_pipe.advance()
        pipe = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[target])
        pipe.advance()
        pipe.resolve_ability()
        bolt_pipe.resolve_ability()
        self.assertIn(target, self.gs.boards[0])
        self.assertEqual(0, card.damage_received_this_turn)

    def test_deep_water(self):
        """{U}: Until end of turn, if you tap a land you control for mana, it produces {U} instead of any other type."""
        card = self.g.battlefield('deep-water')
        island = self.g.battlefield('island')  # used to pay for the activated ability
        mountain = self.g.battlefield('mountain')
        opp_mountain = self.g.battlefield('mountain', owner=1)

        self.g.activate_ability(card.activated_abilities[0])
        self.assertTrue(island.is_tapped)
        self.assertEqual(['U'], mountain.mana_produced)
        self.assertEqual(['R'], opp_mountain.mana_produced)
        self.assertEqual(1, self.gs.mana_pools[0].available_mana['U'],
                         "ManaPool.available_mana doesn't yet know about mana alterations")

        self.g.next_turn()
        self.assertEqual(['R'], mountain.mana_produced)
        self.assertEqual(1, self.gs.mana_pools[0].available_mana['R'])

    def test_demonic_hordes(self):
        """... At your upkeep, pay {BBB} or tap this creature and sacrifice a land of an opponent's choice"""
        card = self.g.battlefield('demonic-hordes')

        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertTrue(card.is_tapped)

        card.untap()
        s1 = self.g.battlefield('swamp')
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertTrue(card.is_tapped)
        self.assertIn(s1, self.g.gy[0])

        card.untap()
        self.g.battlefield('swamp')
        self.g.battlefield('swamp')
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual(1, self.gs.action_on_idx)
        destroy_s1 = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(destroy_s1)
        self.assertTrue(card.is_tapped)
        self.assertEqual(2, len(self.g.gy[0]))
        self.assertIsNone(self.gs.pending_choice)
        self.assertEqual(0, self.gs.action_on_idx)

        card.untap()
        self.g.mana('BB')
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        pay_mana = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(pay_mana)
        self.assertEqual(0, self.gs.mana_pools[0].available_mana.get('B'))
        self.assertIsNone(self.gs.pending_choice)

    def test_demonic_torment(self):
        """Host can't attack. Prevent all combat damage that would be dealt by host."""
        card = self.g.hand('demonic-torment')
        host = self.g.battlefield('grizzly-bears')
        attacker = self.g.battlefield('merfolk-of-the-pearl-trident', owner=1)
        self.g.cast_and_accept(card, host, card.abilities[0])

        self.g.next_turn()
        self.assertFalse(self.gs.perm_querier.can_attack(host))

        self.g.next_turn(True)
        self.g.combat(attacker, host)
        self.assertIn(host, self.gs.pile_mgr.boards[0])

    def test_demonic_tutor(self):
        """Search your library for a card, put that card into your hand, then shuffle."""
        card = self.g.hand('demonic-tutor')
        second_card = self.gs.pile_mgr.libraries[0][1]
        lib_ids = (c.id_ for idx, c in enumerate(self.gs.pile_mgr.libraries[0]) if idx != 1)  # for later comparison

        self.g.cast_and_accept(card, eff_spec=card.abilities[0])
        tutor_second_card = self.gs.pending_choice.get_actions()[1]
        self.gs.choice_mgr.choose(tutor_second_card)

        self.assertIn(second_card, self.gs.hands[0])
        self.assertIsNone(self.gs.pending_choice)

        shuffled_lib_ids = (c.id_ for c in self.gs.pile_mgr.libraries[0])
        self.assertNotEqual(lib_ids, shuffled_lib_ids)

    def test_desert(self):
        """{T}: Add {C}. {T}: D deals 1 damage to target attacker. Activate only during the end of combat step."""
        self.g.clear_hands()
        card = self.g.battlefield('desert')
        self.g.activate_ability(card.activated_abilities[0])
        self.assertEqual(1, self.gs.mana_pools[0].available_mana['C'])
        self.gs.get_available_actions(1)[0].play()  # pass priority
        self.gs.get_available_actions(0)[0].play()  # pass priority
        card.untap()

        self.g.next_turn(True)
        attacker = self.g.battlefield('merfolk-of-the-pearl-trident', owner=1)

        # validate targeting
        eff_spec = card.activated_abilities[1].eff_spec
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertNotIn(attacker, targets)

        self.gs.combat_mgr.create_combat(attacker)
        self.gs.combat_mgr.handle_damage_step(False)
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertIn(attacker, targets)

        self.gs.phase_mgr.set_phase(Phase.COMBAT_END)
        self.gs.action_on_idx = 0
        self.assertEqual(2, len([a for a in self.gs.get_available_actions(0)
                                 if hasattr(a, 'description') and 'Activate ability for Desert' in a.description]),
                         "There is currently no way to set & phase at COMBAT_END w/o auto-prog to SECOND_MAIN")

    def test_desert_twister(self):
        """Destroy target permanent."""
        card = self.g.hand('desert-twister')
        self.g.mana('GGGGGG')
        t1 = self.g.battlefield('plains')
        t2 = self.g.battlefield('sol-ring', owner=1)
        t3 = self.g.battlefield('scryb-sprites', owner=1)
        t4 = self.g.battlefield('bad-moon', owner=1)

        # validate targeting
        eff_spec = card.abilities[0]
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertIn(t1, targets)
        self.assertIn(t2, targets)
        self.assertIn(t3, targets)
        self.assertIn(t4, targets)

        self.g.cast_and_accept(card, t4, card.abilities[0])
        self.assertIn(t4, self.g.gy[1])

    def test_detonate(self):
        """Destroy target artifact with MV X (no regen allowed). D deals X damage to that artifact's controller.
        Note: if X does not match the target MV, the effect will fizzle."""
        self.gs.hands[0].clear()
        card = self.g.hand('detonate')  # XR
        self.g.mana('R')
        mox = self.g.battlefield('mox-emerald', owner=1)  # MV=0

        # The target's MV matches X, proceed.  X=0
        pipeline_v_mox = AbilityPipeline(0, self.gs, card, card.abilities[0], x_value=0, targets=[mox])
        pipeline_v_mox.advance()
        pipeline_v_mox.resolve_ability()
        self.assertIn(mox, self.g.gy[1])
        self.assertEqual(20, self.gs.life[1])

        # The target's MV does not match X, fizzle
        card = self.g.hand('detonate')  # XR
        self.g.mana('R')
        juggernaut = self.g.battlefield('juggernaut', owner=1)  # MV=4
        pipeline_v_juggernaut = AbilityPipeline(0, self.gs, card, card.abilities[0], x_value=0, targets=[juggernaut])
        pipeline_v_juggernaut.advance()
        pipeline_v_juggernaut.resolve_ability()
        self.assertNotIn(juggernaut, self.g.gy[1])
        self.assertEqual(20, self.gs.life[1])

        # The target's MV matches X, proceed.  X>1
        self.gs.hands[0].clear()
        card = self.g.hand('detonate')  # XR
        self.g.mana('RRR')
        mine = self.g.battlefield('howling-mine', owner=1)  # MV=2
        pipeline_v_mine = AbilityPipeline(0, self.gs, card, card.abilities[0], x_value=2, targets=[mine])
        pipeline_v_mine.advance()
        pipeline_v_mine.resolve_ability()
        self.assertIn(mine, self.g.gy[1])
        self.assertEqual(18, self.gs.life[1])

    def test_diabolic_machine(self):
        """{3}: Regenerate this creature."""
        card = self.g.battlefield('diabolic-machine')  # 4/4
        twister = self.g.hand('desert-twister', owner=1)  # destroy target permanent
        self.g.mana('WWW')
        self.g.mana('GGGGGG', owner=1)

        twister_pipe = AbilityPipeline(1, self.gs, twister, twister.abilities[0], targets=[card])
        twister_pipe.advance()
        aa_pipe = AbilityPipeline(0, self.gs, card, card.activated_abilities[0].eff_spec)
        aa_pipe.advance()
        aa_pipe.resolve_ability()
        twister_pipe.resolve_ability()

        self.assertIn(card, self.gs.boards[0])
        self.assertTrue(card.is_tapped)
        self.assertIn(twister, self.g.gy[1])

    def test_diamond_valley(self):
        """{T}, Sacrifice a creature: You gain life equal to the sacrificed creature's toughness.
        (When DV resolves, it checks the sacrificed creature's last known information (LKI) on the battlefield.
        You gain life = total toughness at the exact moment it was sacrificed—not just its printed base toughness.)"""
        card = self.g.battlefield('diamond-valley')
        creature = self.g.battlefield('tundra-wolves')  # 1/1
        aura = self.g.hand('holy-strength')  # +1/+2
        self.g.cast_and_accept(aura, creature, aura.abilities[0])
        self.g.battlefield('crusade')  # +1/+1 global
        self.assertEqual(4, creature.toughness)

        pipe = AbilityPipeline(0, self.gs, card, card.activated_abilities[0].eff_spec,
                               selected_extra_costs=[SacCardCost(selected_card=creature)])
        pipe.advance()
        pipe.resolve_ability()
        self.assertEqual(24, self.gs.life[0],
                         "Fails because LKI only captures auras & is only used in .destroy(), not .sacrifice()")

    def test_dingus_egg(self):
        """Whenever a land is put into a graveyard from the battlefield, DE deals 2 damage to that land's controller."""
        card = self.g.battlefield('dingus-egg')
        your_land = self.g.battlefield('island')
        opp_land = self.g.battlefield('diamond-valley', owner=1)
        exiled_land = self.g.battlefield('forest')

        self.gs.pile_mgr.destroy(your_land)
        self.assertEqual([18, 20], self.gs.life,
                         "Two ZoneChangeEvents raised")
        """Entering destroy() for ISLAND
        Emitting ZoneChangeEvent, possible responder Dingus Egg's GenericEventListener
        Damage Proposed Event DamageProposedEvent(source=DINGUS EGG, target=0, amt=2, remaining=2, prevented=0, is_combat=False)
        Dingus Egg deals 2 damage to player #0. Life is now at [18, 20]
        Damage Resolved Event DamageResolvedEvent(source=DINGUS EGG, amt=2, target=0, is_combat=False)
        Emitting ZoneChangeEvent, possible responder Dingus Egg's GenericEventListener <-- SECOND EVENT RAISED
        Damage Proposed Event DamageProposedEvent(source=DINGUS EGG, target=0, amt=2, remaining=2, prevented=0, is_combat=False)
        Dingus Egg deals 2 damage to player #0. Life is now at [16, 20]
        Damage Resolved Event DamageResolvedEvent(source=DINGUS EGG, amt=2, target=0, is_combat=False)
        ISLAND is destroyed)"""

        self.gs.pile_mgr.destroy(opp_land)
        self.assertEqual([18, 18], self.gs.life)

        self.gs.pile_mgr.exile(exiled_land)
        self.assertEqual([18, 18], self.gs.life)

    def test_disharmony(self):
        """Cast this spell only during combat before blockers are declared.
        Untap target attacking creature and remove it from combat. Gain control of that creature EOT."""
        card = self.g.hand('disharmony')
        attacker = self.g.battlefield('grizzly-bears', owner=1)

        self.g.next_turn(True)
        self.gs.combat_mgr.create_combat(attacker)
        self.g.cast_and_accept(card, attacker, card.abilities[0])
        self.assertEqual(0, attacker.owner_id)

        self.g.next_turn(True)
        self.assertEqual(1, attacker.owner_id)

    def test_disintegrate(self):
        """D deals X damage to any target.
        If it's a creature, no regen allow EOT, & if it would die EOT, exile instead."""
        card = self.g.hand('disintegrate')
        self.g.mana('RRRRR')
        target = self.g.battlefield('will-o-the-wisp', owner=1)

        pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[target])
        x_action = SelectXAction2(0, self.gs, pipeline, 4)
        x_action.play()
        pipeline.advance()
        self.assertFalse(self.gs.pending_choice)
        pipeline.resolve_ability()
        self.assertIn(target, self.gs.exiles[1])

    def test_disrupting_scepter(self):
        """{3}, {T}: Target player discards a card. Activate only during your turn."""
        self.g.clear_hands()
        card = self.g.battlefield('disrupting-scepter')
        self.g.mana('WWW')
        c1 = self.g.hand('island', owner=1)
        c2 = self.g.hand('forest', owner=1)

        self.g.activate_ability(card.activated_abilities[0], 1)
        discard_forest = next(a for a in self.gs.pending_choice.get_actions() if 'FOREST' in a.description.upper())
        self.gs.choice_mgr.choose(discard_forest)
        self.assertIn(c2, self.g.gy[1])
        self.assertIn(c1, self.gs.hands[1])

    def test_disenchant(self):
        """Destroy target artifact or enchantment."""
        card = self.g.hand('disenchant')
        a = self.g.battlefield('ornithopter', owner=1)
        e = self.g.battlefield('crusade', owner=1)
        c = self.g.battlefield('scryb-sprites', owner=1)

        # validate targeting
        eff_spec = card.abilities[0]
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertIn(a, targets)
        self.assertIn(e, targets)
        self.assertNotIn(c, targets)

        self.g.cast_and_accept(card, e, card.abilities[0])
        self.assertIn(e, self.g.gy[1])

    def test_divine_offering(self):
        """Destroy target artifact. You gain life equal to its mana value."""
        card = self.g.hand('divine-offering')
        target = self.g.battlefield('colossus-of-sardia', owner=1)  # MV = 9
        card.abilities[0].effect.resolve(self.gs, card, target)
        self.assertIn(target, self.g.gy[1])
        self.assertEqual([29, 20], self.gs.life)

    def test_divine_transformation(self):
        """Enchant creature Enchanted creature gets +3/+3."""
        card = self.g.hand('divine-transformation')
        host = self.g.battlefield('savannah-lions')  # 2/1
        self.g.cast_and_accept(card, host, card.abilities[0])
        self.assertEqual((5, 4), (host.power, host.toughness))

        boomerang = self.g.hand('boomerang', owner=1)
        boomerang.abilities[0].effect.resolve(self.gs, boomerang, card)
        self.assertEqual((2, 1), (host.power, host.toughness))

    def test_drafnas_restoration(self):
        """Put any number of target artifact cards from target player's graveyard atop of their library in ANY ORDER"""
        card = self.g.hand('drafnas-restoration')
        aladdins_lamp = self.g.graveyard('aladdins-lamp')
        self.g.graveyard('basalt-monolith')
        colossus = self.g.graveyard('colossus-of-sardia')
        self.g.graveyard('dwarven-warriors')  # not an artifact
        self.g.cast_and_accept(card, 0, card.abilities[0])
        self.assertEqual(4, len(self.gs.pending_choice.get_actions()))  # 3 artifacts & finish action
        select_aladdins_lamp = next(a for a in self.gs.pending_choice.get_actions()
                                    if a.description.startswith('Move ALADDIN'))
        self.gs.choice_mgr.choose(select_aladdins_lamp)
        select_colossus = next(a for a in self.gs.pending_choice.get_actions()
                               if a.description.startswith('Move COLOSSUS'))
        self.gs.choice_mgr.choose(select_colossus)
        finish_action = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(finish_action)
        self.assertEqual([colossus, aladdins_lamp], self.gs.pile_mgr.libraries[0][:2])
        self.assertFalse(self.gs.pending_choice)

    def test_dragon_engine(self):
        """{2}: This creature gets +1/+0 until end of turn."""
        card = self.g.battlefield('dragon-engine')  # 1/3
        self.g.mana('WWWW')
        self.g.activate_ability(card.activated_abilities[0], card)
        self.g.activate_ability(card.activated_abilities[0], card)
        self.assertEqual((3, 3), (card.power, card.toughness))

        self.g.next_turn(True)
        self.assertEqual((1, 3), (card.power, card.toughness))

    def test_dragon_whelp(self):
        """{R}: DW gets +1/+0 until end of turn. If this ability has been activated > 3x EOT, sac DW at end step"""
        card = self.g.battlefield('dragon-whelp')    # 2/3
        self.g.mana('RRRR')

        for _ in range(4):
            pipe = AbilityPipeline(0, self.gs, card, card.activated_abilities[0].eff_spec, targets=[card])
            pipe.advance()
            pipe.resolve_ability()
        self.assertEqual((6, 3), (card.power, card.toughness))

        self.gs.phase_mgr.set_phase(Phase.END_STEP)
        self.assertIn(card, self.g.gy[0])

    def test_drain_life(self):
        """Spend only black mana on X (at large).
        Drain Life deals X damage to any target. You gain life equal to the damage dealt, but not more life than:
        the player's life total before the damage was dealt (if you targeted a player) or,
        the creature's toughness (if you targeted a creature)."""
        card_1 = self.g.hand('drain-life')
        card_2 = self.g.hand('drain-life')
        self.g.mana('B' * 100)

        damage_p1_pipeline = AbilityPipeline(0, self.gs, card_1, card_1.abilities[0], x_value=1, targets=[1])
        damage_p1_pipeline.advance()
        damage_p1_pipeline.resolve_ability()
        self.assertEqual([21, 19], self.gs.life)

        bears = self.g.battlefield('grizzly-bears', owner=1)  # 2/2
        damage_bears_pipe = AbilityPipeline(0, self.gs, card_2, card_2.abilities[0], x_value=4, targets=[bears])
        damage_bears_pipe.advance()
        damage_bears_pipe.resolve_ability()
        self.assertIn(bears, self.g.gy[1])
        self.assertEqual([23, 19], self.gs.life)

    def test_drain_power_simple(self):
        """Opp activates a mana ability of each land they control.
        Then that player loses all unspent mana, and you add the mana lost this way."""
        card = self.g.hand('drain-power')  # UU
        self.g.mana('UU')
        plains = self.g.battlefield('plains', owner=1)
        swamp = self.g.battlefield('swamp', owner=1)
        maze = self.g.battlefield('maze-of-ith', owner=1)

        pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0])
        pipeline.advance()
        pipeline.resolve_ability()

        self.assertTrue(swamp.is_tapped)
        self.assertTrue(plains.is_tapped)
        self.assertFalse(maze.is_tapped)
        self.assertEqual(0, sum(self.gs.mana_pools[1].available_mana.values()))
        self.assertEqual({'B': 1, 'W': 1}, {k: v for k, v in self.gs.mana_pools[0].available_mana.items() if v})

    def test_drain_power_multi_lands(self):
        """Opp activates a mana ability of each land they control.
        (If it produces multiple mana types, opp chooses which mana.)
        Then that player loses all unspent mana, and you add the mana lost this way."""
        card = self.g.hand('drain-power')  # UU
        self.g.mana('UU')
        self.g.battlefield('plains', owner=1)
        swamp = self.g.battlefield('swamp', owner=1)
        volcanic_island = self.g.battlefield('volcanic-island', owner=1)  # produces ['R', 'U']
        random_spell = self.g.hand('holy-day', owner=1)  # W

        pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0])
        pipeline.advance()

        # in response to drain-power, opponent uses up some of their mana
        cast_random_spell = AbilityPipeline(1, self.gs, random_spell, random_spell.abilities[0])
        cast_random_spell.advance()
        cast_random_spell.resolve_ability()

        # resolve drain-power, which produces choices since player controls a multi-land
        pipeline.resolve_ability()
        volcanic_produces_red = next(a for a in self.gs.pending_choice.get_actions() if 'Select R' in a.description)
        self.gs.choice_mgr.choose(volcanic_produces_red)
        finish_declaring_colors = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(finish_declaring_colors)

        self.assertTrue(swamp.is_tapped)
        self.assertTrue(volcanic_island.is_tapped)
        self.assertEqual(0, sum(self.gs.mana_pools[1].available_mana.values()))
        self.assertEqual({'B': 1, 'R': 1}, {k: v for k, v in self.gs.mana_pools[0].available_mana.items() if v})
        self.assertIsNone(self.gs.pending_choice)

    def test_dream_coat(self):
        """{0}: Host becomes the color or colors of your choice. Activate only once each turn."""
        # TODO: re-design the approach away from many color combos.  instead resolve then present via choice_mgr.
        card = self.g.battlefield('dream-coat')
        host = self.g.battlefield('juggernaut')
        self.g.attach(card, host)
        self.assertIs(card.host, host)

        pipe = AbilityPipeline(0, self.gs, card, card.activated_abilities[6].eff_spec, targets=[host])  # {('G', 'R')}
        pipe.advance()
        pipe.resolve_ability()
        self.assertEqual({'G', 'R'}, set(host.colors))

        self.assertFalse(card.activated_abilities[6].eff_spec.effect.can_activate(self.gs, card))
        # self.gs.phase_mgr.set_phase(Phase.END_TURN_EFFECTS)  # reset activations this turn

        self.g.next_turn(True)
        self.assertTrue(card.activated_abilities[6].eff_spec.effect.can_activate(self.gs, card))
        pipe = AbilityPipeline(0, self.gs, card,
                               card.activated_abilities[20].eff_spec, targets=[host])  # {('G', 'W', 'B')}
        pipe.advance()
        pipe.resolve_ability()
        self.assertEqual({'U', 'R', 'B'}, set(host.colors))

        self.gs.pile_mgr.destroy(host)
        print(host.colors)
        raise ValueError()

    def test_drop_of_honey(self):
        """At your upkeep, destroy the creature with the least power w/o regen.
        If two or more creatures are tied for least power, you choose one of them.
        When there are no creatures on the battlefield, sac DOH"""

    def test_drowned(self):
        """{B}: Regenerate this creature."""
        card = self.g.battlefield('drowned')
        self.g.mana('B')
        self.g.activate_ability(card.activated_abilities[0])
        bolt = self.g.hand('lightning-bolt', owner=1)
        self.g.cast_and_accept(bolt, card, bolt.abilities[0], 1)

        self.assertIn(card, self.gs.boards[0])
        self.assertTrue(card.is_tapped)
        self.assertEqual(0, card.damage_received_this_turn)

    def test_drudge_skeletons(self):
        """{B}: Regenerate this creature
        (The next time DS would be destroyed EOT, instead tap it, remove it from combat, and heal all damage on it.)"""
        card = self.g.battlefield('drudge-skeletons')
        self.g.mana('B')
        self.g.activate_ability(card.activated_abilities[0])
        bolt = self.g.hand('lightning-bolt', owner=1)
        self.g.cast_and_accept(bolt, card, bolt.abilities[0], 1)

        self.assertIn(card, self.gs.boards[0])
        self.assertTrue(card.is_tapped)
        self.assertEqual(0, card.damage_received_this_turn)

    def test_dust_to_dust(self):
        """Exile two target artifacts."""
        card = self.g.hand('dust-to-dust')
        self.g.mana('WWWW')
        a1 = self.g.battlefield('sol-ring', owner=1)
        a2 = self.g.battlefield('juggernaut', owner=1)
        non_a = self.g.battlefield('crusade', owner=1)

        # validate targeting
        eff_spec = card.abilities[0]
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertIn(a1, targets)
        self.assertIn(a2, targets)
        self.assertNotIn(non_a, targets)

        pipe = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[a1, a2])
        pipe.advance()
        pipe.resolve_ability()
        self.assertIn(a1, self.gs.exiles[1])
        self.assertIn(a2, self.gs.exiles[1])
        self.assertIn(non_a, self.gs.boards[1])

    def test_dwarven_demolition_team(self):
        """{T}: Destroy target Wall."""
        card = self.g.battlefield('dwarven-demolition-team')
        wall = self.g.battlefield('wall-of-brambles', owner=1)
        non_wall = self.g.battlefield('air-elemental', owner=1)

        # validate targeting
        eff_spec = card.activated_abilities[0].eff_spec
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertIn(wall, targets)
        self.assertNotIn(non_wall, targets)

        self.g.activate_ability(card.activated_abilities[0], wall)
        self.assertTrue(card.is_tapped)
        self.assertIn(wall, self.g.gy[1])

    def test_dwarven_song(self):
        """One or more target creatures become red until end of turn."""
        card = self.g.hand('dwarven-song')
        self.g.mana('RRRR')
        t1 = self.g.battlefield('grizzly-bears', owner=1)
        t2 = self.g.battlefield('ornithopter', owner=1)

        pipe = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[t1, t2])
        pipe.advance()
        pipe.resolve_ability()

        self.assertEqual(['R'], t1.colors)
        self.assertEqual(['R'], t2.colors)

        self.g.next_turn(True)
        self.assertEqual(['G'], t1.colors)
        self.assertEqual(['C'], t2.colors)

    def test_dwarven_warriors(self):
        """{T}: Target creature with power 2 or less can't be blocked this turn"""
        card = self.g.battlefield('dwarven-warriors')
        aa = card.activated_abilities[0]
        attacker = self.g.battlefield('merfolk-of-the-pearl-trident')  # 1/1
        blocker = self.g.battlefield('grizzly-bears', owner=1)

        self.g.next_turn()
        self.g.activate_ability(aa, attacker)
        self.assertFalse(self.gs.perm_querier.can_block(blocker, attacker))

    def test_dwarven_weaponsmith(self):
        """{T}, Sacrifice an artifact: Put a +1/+1 counter on target creature. Activate only during your upkeep."""
        card = self.g.battlefield('dwarven-weaponsmith')
        target = self.g.battlefield('scryb-sprites')  # 1/1
        sac = self.g.battlefield('sol-ring')

        # validate allowed phase
        self.g.next_turn()
        self.assertEqual(Phase.UNTAP, self.gs.phase_mgr.phase)
        self.assertFalse(any(a for a in self.gs.get_available_actions(0) if 'Dwarven Weaponsmith' in a.__repr__()))

        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertTrue(card.activated_abilities[0].eff_spec.effect.can_activate(self.gs, card))

        pipe = AbilityPipeline(0, self.gs, card, card.activated_abilities[0].eff_spec, targets=[target],
                               selected_extra_costs=[SacCardCost(selected_card=sac)])
        pipe.advance()
        pipe.resolve_ability()
        self.assertEqual((2, 2), (target.power, target.toughness))
        self.assertIn(sac, self.g.gy[0])

        self.g.next_turn()
        self.assertEqual((2, 2), (target.power, target.toughness))


if __name__ == '__main__':
    unittest.main()

