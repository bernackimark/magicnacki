import unittest

from models.actions.ability_pipeline import AbilityPipeline
from models.actions.cast import CastWithNoSpellEffect
from models.events_all import EndStepEvent, CombatEndEvent, DrawStepEvent, AttackEvent
from models.systems.phase import Phase
from models.constants import Zone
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

    def test_ice_storm(self):
        """Destroy target land."""

    def test_ifh_biff_efreet(self):
        """{G}: IBE deals 1 damage to each creature with flying & each player. Any player may activate this ability."""

    def test_immolation(self):
        """Enchant creature Enchanted creature gets +2/-2."""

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

    def test_infernal_medusa(self):
        """Whenever IM blocks a creature, destroy that creature at end of combat.
        Whenever IM becomes blocked by a non-Wall creature, destroy that creature at end of combat."""

    def test_inferno(self):
        """Inferno deals 6 damage to each creature and each player."""

    def test_infinite_authority(self):
        """Whenever host combats a creature with toughness <= 3, destroy the other creature at end of combat.
        At end step, if that creature was destroyed this way, put a +1/+1 counter on the first creature."""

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

    def test_inquisition(self):
        """Target player reveals their hand. I deals damage = the number of white cards in their hand."""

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

    def test_ironclaw_orcs(self):
        """This creature can't block creatures with power 2 or greater."""

    def test_island_fish_jasconius(self):
        """Islandhome. IFJ doesn't untap during your untap step. At your upkeep, you may pay {UUU} to untap IFJ."""

    def test_island_of_wak_wak(self):
        """{T}: Target creature with flying has base power 0 until end of turn."""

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

    def test_ivory_guardians(self):
        """Creatures named Ivory Guardians get +1/+1 as long as an opponent controls a nontoken red permanent."""

    def test_ivory_tower(self):
        """At the beginning of your upkeep, you gain X life, where X is the number of cards in your hand minus 4."""


if __name__ == '__main__':
    unittest.main()
