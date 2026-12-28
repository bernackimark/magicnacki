import unittest
from os import pipe

from models.actions.ability_pipeline import AbilityPipeline
from models.actions.ability_pipeline_support import AbilityAction
from models.actions.cast import CastWithNoSpellEffect
from models.events_all import EndStepEvent, CombatEndEvent, DrawStepEvent, AttackEvent
from models.systems.phase import Phase
from models.constants import Zone, KW
from tests.setup_helpers import TestGame

class TestCardsI(unittest.TestCase):
    def setUp(self):
        self.g = TestGame()
        self.gs = self.g.gs

    def test_ichneumon_druid(self):
        """Whenever an opponent casts an instant spell other than the first instant spell that player casts each turn,
        ID deals 4 damage to that player."""
        self.g.battlefield('ichneumon-druid')
        self.g.mana('RR', owner=1)
        bolt = self.g.hand('lightning-bolt', owner=1)
        bolt_2 = self.g.hand('lightning-bolt', owner=1)
        self.g.cast_and_accept(bolt, 0, bolt.abilities[0], owner=1)
        self.g.cast_and_accept(bolt_2, 0, bolt_2.abilities[0], owner=1)
        self.assertEqual(16, self.gs.life[1])

    def test_icy_manipulator(self):
        """{1}, {T}: Tap target artifact, creature, or land."""
        card = self.g.battlefield('icy-manipulator')
        artifact = self.g.battlefield('sol-ring')
        creature = self.g.battlefield('grizzly-bears', owner=1)
        land = self.g.battlefield('island', owner=1)
        enchantment = self.g.battlefield('bad-moon')
        self.g.mana('W')

        # validate targeting
        eff_spec = card.activated_abilities[0].eff_spec
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertIn(artifact, targets)
        self.assertIn(creature, targets)
        self.assertIn(land, targets)
        self.assertNotIn(enchantment, targets)

        self.g.activate_ability(card.activated_abilities[0], creature)
        self.assertTrue(creature.is_tapped)
        self.assertFalse(land.is_tapped)


    def test_ice_storm(self):
        """Destroy target land."""
        card = self.g.hand('ice-storm')
        your_land = self.g.battlefield('island')
        opp_land = self.g.battlefield('plains', owner=1)
        non = self.g.battlefield('grizzly-bears', owner=1)

        # validate targeting
        targets = card.abilities[0].target_spec.get_targets(self.gs, card, card.abilities[0])
        self.assertIn(your_land, targets)
        self.assertIn(opp_land, targets)
        self.assertNotIn(non, targets)

        self.g.cast_and_accept(card, opp_land, card.abilities[0])
        self.assertIn(opp_land, self.g.gy[1])
        self.assertIn(your_land, self.gs.boards[0])

    def test_ifh_biff_efreet(self):
        """{G}: IBE deals 1 damage to each creature with flying & each player. Any player may activate this ability."""
        card = self.g.battlefield('ifh-biff-efreet')
        self.g.mana('G')
        self.g.mana('G', owner=1)
        flier = self.g.battlefield('scryb-sprites')  # 1/1
        non_flier = self.g.battlefield('merfolk-of-the-pearl-trident')  # 1/1

        self.gs.phase_mgr.set_phase(Phase.MAIN)
        for a in self.gs.get_available_actions(1):
            print(type(a), a)
        self.assertTrue(any(a.source is card for a in self.gs.get_available_actions(1)
                            if isinstance(a, AbilityPipeline)))

        self.g.activate_ability(card.activated_abilities[0], None, 1)
        self.assertIn(flier, self.g.gy[0])
        self.assertIn(non_flier, self.gs.boards[0])
        self.assertEqual([19, 19], self.gs.life)

    def test_immolation(self):
        """Enchant creature Enchanted creature gets +2/-2."""
        card = self.g.hand('immolation')
        host = self.g.battlefield('grizzly-bears', owner=1)  # 2/2
        self.g.cast_and_accept(card, host, card.abilities[0])
        self.assertIn(host, self.g.gy[1])

    def test_in_the_eye_of_chaos(self):
        """Whenever a player casts an instant spell, counter it unless that player pays {X}, where X = its mana value"""
        self.g.battlefield('in-the-eye-of-chaos')
        self.g.mana('WWWWWWWWWW')
        instant = self.g.hand('swords-to-plowshares')
        creature = self.g.battlefield('grizzly-bears')

        instant_pipeline = AbilityPipeline(0, self.gs, instant, instant.abilities[0], targets=[creature])
        instant_pipeline.advance()
        pay_mana_to_not_have_countered = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(pay_mana_to_not_have_countered)
        instant_pipeline.resolve_ability()
        self.assertIn(creature, self.gs.exiles[0])

        sorcery = self.g.hand('wrath-of-god')
        creature = self.g.battlefield('monss-goblin-raiders')
        sorcery_pipeline = AbilityPipeline(0, self.gs, sorcery, sorcery.abilities[0], targets=[creature])
        sorcery_pipeline.advance()
        self.assertFalse(self.gs.pending_choice)

    def test_indestructible_aura(self):
        """Prevent all damage that would be dealt to target creature this turn."""
        card = self.g.hand('indestructible-aura')
        target = self.g.battlefield('grizzly-bears')
        bolt = self.g.hand('lightning-bolt', owner=1)
        bolt2 = self.g.hand('lightning-bolt', owner=1)
        self.g.cast_and_accept(card, target, card.abilities[0])
        self.g.cast_and_accept(bolt, target, bolt.abilities[0])
        self.g.cast_and_accept(bolt2, target, bolt2.abilities[0])
        self.assertIn(target, self.gs.boards[0])

        self.g.next_turn()
        bolt3 = self.g.hand('lightning-bolt', owner=1)
        self.g.cast_and_accept(bolt3, target, bolt3.abilities[0])
        self.assertIn(target, self.g.gy[0])

    def test_infernal_medusa(self):
        """Whenever IM blocks a creature, destroy that creature at end of combat.
        Whenever IM becomes blocked by a non-Wall creature, destroy that creature at end of combat."""

        # GenTrig(On(CombatEndEvent).where(EC().self_is_blocker())
        # ^ since CombatEndEvent doesn't carry info about each combat, it can't pass the combat info to EC

        card = self.g.battlefield('infernal-medusa')  # 2/4
        attacker = self.g.battlefield('gwendlyn-di-corci', owner=1)  # 3/5
        non_wall_blocker = self.g.battlefield('gwendlyn-di-corci', owner=1)  # 3/5
        wall_blocker = self.g.battlefield('wall-of-spears', owner=1)  # 2/3

        self.g.next_turn(True)
        self.g.combat(attacker, card)
        self.gs.phase_mgr.set_phase(Phase.COMBAT_END)
        self.assertIn(card, self.gs.boards[0])
        self.assertIn(attacker, self.g.gy[1])

        self.g.next_turn(True)
        self.g.combat(card, non_wall_blocker)
        self.gs.phase_mgr.set_phase(Phase.COMBAT_END)
        self.assertIn(non_wall_blocker, self.g.gy[1])
        self.assertIn(card, self.gs.boards[0])

        self.g.next_turn()
        self.g.combat(card, wall_blocker)
        self.gs.phase_mgr.set_phase(Phase.COMBAT_END)
        self.assertNotIn(wall_blocker, self.g.gy[1])
        self.assertIn(card, self.gs.boards[0])

    def test_inferno(self):
        """Inferno deals 6 damage to each creature and each player."""
        card = self.g.hand('inferno')
        self.g.mana_for(card)
        bears = self.g.battlefield('grizzly-bears', owner=1)
        colossus = self.g.battlefield('colossus-of-sardia', owner=1)
        self.g.cast_and_accept(card, None, card.abilities[0])
        self.assertIn(bears, self.g.gy[1])
        self.assertIn(colossus, self.gs.boards[1])

    def test_infinite_authority(self):
        """Whenever host combats a creature with toughness <= 3, destroy the other creature at end of combat.
        At end step, if that creature was destroyed this way, put a +1/+1 counter on the first creature."""
        card = self.g.hand('infinite-authority')
        host = self.g.battlefield('grizzly-bears')  # 2/2
        blocker = self.g.battlefield('cuombajj-witches', owner=1)  # 1/3
        self.g.mana_for(card)

        pipe = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[host])
        pipe.advance()
        pipe.resolve_ability()

        self.g.combat(host, blocker)
        self.gs.phase_mgr.set_phase(Phase.COMBAT_END)
        self.assertIn(blocker, self.g.gy[1])

        self.gs.phase_mgr.set_phase(Phase.END_STEP)
        self.assertEqual((3, 3), (host.power, host.toughness))

    def test_instill_energy(self):
        """Enchanted creature can attack as though it had haste.
        {0}: Untap enchanted creature. Activate only during your turn and only once each turn."""
        host = self.g.battlefield('merfolk-of-the-pearl-trident')
        card = self.g.hand('instill-energy')
        self.g.cast_and_accept(card, host, card.abilities[0])
        give_haste_eff_spec = card.abilities[0]
        aa = card.activated_abilities[0]
        give_haste_eff_spec.effect.resolve(self.gs, card, host)
        self.assertTrue(self.gs.perm_querier.can_attack(host))

        card.tap()
        self.g.activate_ability(aa, host)
        self.assertFalse(host.is_tapped)

        card.tap()
        ability = AbilityPipeline(0, self.gs, card, aa.eff_spec)
        self.assertFalse(ability.can_begin(), 'Should not be able to activate 2x in a turn')

    def test_invisibility(self):
        """Enchant creature Enchanted creature can't be blocked except by Walls."""
        card = self.g.hand('invisibility')
        host = self.g.battlefield('savannah-lions')
        wall = self.g.battlefield('wall-of-wood', owner=1)
        non_wall = self.g.battlefield('savannah-lions', owner=1)
        self.g.cast_and_accept(card, host, card.abilities[0])

        can_block = self.gs.perm_querier.can_block
        self.assertTrue(can_block(wall, host))
        self.assertFalse(can_block(non_wall, host))

    def test_inquisition(self):
        """Target player reveals their hand. I deals damage = the number of white cards in their hand."""
        self.g.clear_hands()
        card = self.g.hand('inquisition')
        white = self.g.hand('white-knight', owner=1)
        non_white = self.g.hand('juggernaut', owner=1)
        self.g.cast_and_accept(card, 1, card.abilities[0])
        self.assertTrue(white.is_face_up)
        self.assertTrue(non_white.is_face_up)
        self.assertEqual([20, 19], self.gs.life)

    def test_invoke_prejudice(self):
        """Whenever an opponent casts a creature spell that DOESN'T SHARE A COLOR with a creature you control,
        counter that spell unless that player pays {X}, X = its mana value"""
        self.g.battlefield('invoke-prejudice')
        self.g.battlefield('grizzly-bears')
        self.g.battlefield('will-o-the-wisp')
        unaffected = self.g.hand('chromium', owner=1)  # WUB
        affected = self.g.hand('savannah-lions', owner=1)
        self.g.mana('WWWWUUUUBBBB', owner=1)

        unaffected_pipeline = AbilityPipeline(1, self.gs, unaffected, unaffected.abilities[0])
        unaffected_pipeline.advance()
        self.assertFalse(self.gs.pending_choice)
        unaffected_pipeline.resolve_ability()

        CastWithNoSpellEffect(1, self.gs, affected).play()
        self.assertTrue(self.gs.pending_choice.get_actions())

    def test_iron_star(self):
        """Whenever a player casts a red spell, you may pay {1}. If you do, you gain 1 life."""
        self.g.battlefield('iron-star')
        self.g.mana('RR')
        bolt = self.g.hand('lightning-bolt')
        self.g.mana_for(bolt)
        bolt2 = self.g.hand('lightning-bolt', owner=1)
        self.g.mana_for(bolt2)

        pipe = AbilityPipeline(0, self.gs, bolt, bolt.abilities[0], targets=[1])
        pipe.advance()
        pipe.resolve_ability()

        pay_1 = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(pay_1)
        self.assertEqual([21, 17], self.gs.life)
        self.assertEqual(1, self.gs.mana_pools[0].available_mana['R'])
        self.assertIsNone(self.gs.pending_choice)

        pipe2 = AbilityPipeline(1, self.gs, bolt2, bolt2.abilities[0], targets=[0])
        pipe2.advance()
        pipe2.resolve_ability()

        pay_1 = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(pay_1)
        self.assertEqual([19, 17], self.gs.life)
        self.assertEqual(0, self.gs.mana_pools[0].available_mana['R'])
        self.assertIsNone(self.gs.pending_choice)

    def test_ironclaw_orcs(self):
        """This creature can't block creatures with power 2 or greater."""
        card = self.g.battlefield('ironclaw-orcs')
        bears = self.g.battlefield('grizzly-bears', owner=1)
        merfolk = self.g.battlefield('merfolk-of-the-pearl-trident', owner=1)

        self.g.next_turn(True)
        can_block = self.gs.perm_querier.can_block
        self.assertFalse(can_block(card, bears))
        self.assertTrue(can_block(card, merfolk))

    def test_island_fish_jasconius(self):
        """Islandhome. IFJ doesn't untap during your untap step. At your upkeep, you may pay {UUU} to untap IFJ."""
        self.g.mana('UUU')
        card = self.g.battlefield('island-fish-jasconius')
        card.tap()

        self.g.next_turn()
        self.assertTrue(card.is_tapped)
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        pay_uuu = self.gs.pending_choice.get_actions()[1]
        self.gs.choice_mgr.choose(pay_uuu)
        self.assertFalse(card.is_tapped)

        self.assertFalse(self.gs.perm_querier.can_attack(card))
        self.g.mana('U', owner=1)
        self.assertTrue(self.gs.perm_querier.can_attack(card))

    def test_island_of_wak_wak(self):
        """{T}: Target creature with flying has base power 0 until end of turn."""
        card = self.g.battlefield('island-of-wak-wak')
        flier = self.g.battlefield('scryb-sprites', owner=1)
        self.g.battlefield('savannah-lions', owner=1)

        # validate targeting
        eff_spec = card.activated_abilities[0].eff_spec
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertEqual([flier], targets)

        self.g.activate_ability(card.activated_abilities[0], flier)
        self.assertEqual((0, 1), (flier.power, flier.toughness))

        self.g.next_turn()
        self.assertEqual((1, 1), (flier.power, flier.toughness))

    def test_island_sanctuary(self):
        """At your draw step, you may skip your draw and until your next turn,
        you can only be attacked by creatures with flying and/or islandwalk"""
        self.g.battlefield('island-sanctuary')
        illegal_attacker = self.g.battlefield('grizzly-bears', owner=1)
        legal_attacker = self.g.battlefield('scryb-sprites', owner=1)
        hand_len = len(self.gs.hands[0])

        self.g.next_turn()
        self.gs.event_mgr.emit(DrawStepEvent(0))
        self.assertEqual(hand_len, len(self.gs.hands[0]))
        skip_draw_and_gain_protection_action = self.gs.pending_choice.get_actions()[0]
        skip_draw_and_gain_protection_action.play()

        self.g.next_turn(True)
        self.assertTrue(self.gs.perm_querier.can_attack(legal_attacker))
        self.assertFalse(self.gs.perm_querier.can_attack(illegal_attacker))

        self.g.next_turn(True)
        self.gs.phase_mgr.set_phase(Phase.DRAW)
        do_nothing_action = self.gs.pending_choice.get_actions()[1]
        do_nothing_action.play()
        self.assertEqual(8, len(self.gs.hands[0]))
        self.gs.hands[0].clear()

        self.g.next_turn(True)
        self.assertTrue(self.gs.perm_querier.can_attack(legal_attacker))
        self.assertTrue(self.gs.perm_querier.can_attack(illegal_attacker))

    def test_ivory_cup(self):
        """Whenever a player casts a white spell, you may pay {1}. If you do, you gain 1 life."""
        self.g.battlefield('ivory-cup')
        self.g.mana('WW')
        white = self.g.hand('holy-day')
        self.g.mana_for(white)
        non_white = self.g.hand('lightning-bolt', owner=1)
        self.g.mana_for(non_white)

        pipe = AbilityPipeline(0, self.gs, white, white.abilities[0], targets=[1])
        pipe.advance()
        pipe.resolve_ability()

        pay_1 = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(pay_1)
        self.assertEqual([21, 20], self.gs.life)
        self.assertIsNone(self.gs.pending_choice)

        pipe2 = AbilityPipeline(1, self.gs, non_white, non_white.abilities[0], targets=[0])
        pipe2.advance()
        pipe2.resolve_ability()

        self.assertEqual([18, 20], self.gs.life)
        self.assertIsNone(self.gs.pending_choice)

    def test_ivory_guardians(self):
        """Creatures named Ivory Guardians get +1/+1 as long as an opponent controls a nontoken red permanent.
        Ruling: The abilities from multiple IGs are cumulative. Ex: if you control two different IGs, each IG is 5/5."""
        card = self.g.battlefield('ivory-guardians')  # 3/3
        opp_ig = self.g.battlefield('ivory-guardians', owner=1)
        self.g.battlefield('ironclaw-orcs')
        self.assertEqual((3, 3), (card.power, card.toughness))
        self.assertEqual((5, 5), (opp_ig.power, opp_ig.toughness))

        self.g.battlefield('ironclaw-orcs', owner=1)
        self.assertEqual((5, 5), (card.power, card.toughness))
        self.assertEqual((5, 5), (opp_ig.power, opp_ig.toughness))

        self.gs.pile_mgr.destroy(opp_ig)
        self.assertEqual((4, 4), (card.power, card.toughness))

    def test_ivory_tower(self):
        """At the beginning of your upkeep, you gain X life, where X is the number of cards in your hand minus 4."""
        card = self.g.battlefield('ivory-tower')
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual([23, 20], self.gs.life)

        self.g.next_turn(True)
        self.assertEqual([23, 20], self.gs.life)


if __name__ == '__main__':
    unittest.main()
