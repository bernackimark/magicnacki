import unittest

from models.actions.ability_pipeline import AbilityPipeline
from models.constants import KW
from models.game_card.modifiers import KWAMod
from tests.setup_helpers import TestGame


class TestCardsE(unittest.TestCase):
    def setUp(self):
        self.g = TestGame()
        self.gs = self.g.gs

    def test_earthbind_host_has_flying(self):
        """When E ETB, if host has flying, E deals 2 damage to host and E gains 'Host loses flying.'"""
        card = self.g.hand('earthbind')
        host = self.g.battlefield('serra-angel', owner=1)
        self.g.mana_for(card)

        pipe = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[host])
        pipe.advance()
        pipe.resolve_ability()

        self.assertEqual(2, host.damage_received_this_turn)
        self.assertNotIn(KW.FLYING, host.keyword_abilities)

    def test_earthbind_host_doesnt_have_flying(self):
        """When E ETB, if host has flying, E deals 2 damage to host and E gains 'Host loses flying.'"""
        card = self.g.hand('earthbind')
        self.g.mana_for(card)
        host = self.g.battlefield('grizzly-bears', owner=1)

        pipe = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[host])
        pipe.advance()
        pipe.resolve_ability()

        self.assertEqual(0, host.damage_received_this_turn)
        self.assertNotIn(KW.FLYING, host.keyword_abilities)

        jump = self.g.hand('jump', owner=1)
        self.g.mana_for(jump)
        jump_pipe = AbilityPipeline(1, self.gs, jump, jump.abilities[0], targets=[host])
        jump_pipe.advance()
        jump_pipe.resolve_ability()
        self.assertIn(KW.FLYING, host.keyword_abilities)

    def test_earthquake(self):
        """Earthquake deals X damage to each creature without flying and each player."""
        card = self.g.hand('earthquake')  # XR
        self.g.mana('RRR')
        flier = self.g.battlefield('ornithopter', owner=1)  # 0/2
        non_flier = self.g.battlefield('grizzly-bears', owner=1)  # 2/2

        pipe = AbilityPipeline(0, self.gs, card, card.abilities[0], x_value=2)
        pipe.advance()
        pipe.resolve_ability()

        self.assertIn(flier, self.gs.boards[1])
        self.assertIn(non_flier, self.g.gy[1])
        self.assertEqual([18, 18], self.gs.life)

    def test_eater_of_the_dead(self):
        """{0}: If this creature is tapped, exile target creature card from a graveyard and untap this creature."""
        card = self.g.battlefield('eater-of-the-dead')
        gy1 = self.g.graveyard('grizzly-bears', owner=1)

        # not tapped; nothing should happen
        self.g.activate_ability(card.activated_abilities[0], gy1)
        self.assertIn(gy1, self.g.gy[1])
        self.assertFalse(card.is_tapped)

        # tapped
        card.tap()
        self.g.activate_ability(card.activated_abilities[0], gy1)
        self.assertIn(gy1, self.gs.exiles[1])
        self.assertFalse(card.is_tapped)

    def test_ebony_horse(self):
        """2T: Untap target attacking creature you control.
        Prevent all combat damage that would be dealt to and dealt by that creature EOT."""
        card = self.g.battlefield('ebony-horse')
        self.g.mana('UU')
        attacker = self.g.battlefield('grizzly-bears')
        blocker = self.g.battlefield('serra-angel', owner=1)
        non_attacker = self.g.battlefield('scryb-sprites')

        com = self.gs.combat_mgr.create_combat(attacker)
        com.add_blocker(blocker)

        # validate targeting
        eff_spec = card.activated_abilities[0].eff_spec
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertIn(attacker, targets)
        self.assertNotIn(blocker, targets)
        self.assertNotIn(non_attacker, targets)

        pipe = AbilityPipeline(0, self.gs, card, eff_spec, targets=[attacker])
        pipe.advance()
        pipe.resolve_ability()

        self.gs.combat_mgr.handle_damage_step(False)
        self.assertFalse(attacker.is_tapped)
        self.assertEqual(0, attacker.damage_received_this_turn)
        self.assertEqual(0, attacker.damage_dealt_this_turn)
        self.assertEqual(0, blocker.damage_received_this_turn)
        self.assertEqual(0, blocker.damage_dealt_this_turn)
        self.assertIn(attacker, self.gs.boards[0])

        # only prevents combat damage; bolt gets through
        bolt = self.g.hand('lightning-bolt', owner=1)
        self.g.cast_and_accept(bolt, attacker, bolt.abilities[0], owner=1)
        self.assertIn(attacker, self.g.gy[0])

    def test_el_hajjaj(self):
        """Whenever this creature deals damage, you gain that much life."""

    def test_elder_land_wurm(self):
        """Defender, trample When this creature blocks, it loses defender."""

    def test_elder_spawn(self):
        """At your upkeep, unless you sac an Island, sac ES & it deals 6 damage to you. Red creatures can't block ES"""

    def test_electric_eel(self):
        """When EE ETB, it deals 1 damage to you. {RR}: EE gets +2/+0 EOT and deals 1 damage to you."""

    def test_elephant_graveyard(self):
        """{T}: Add {C}. {T}: Regenerate target Elephant."""

    def test_elven_riders(self):
        """This creature can't be blocked except by Walls and/or creatures with flying."""

    def test_elves_of_deep_shadow(self):
        """{T}: Add {B}. This creature deals 1 damage to you."""

    def test_emerald_dragonfly(self):
        """Flying {GG}: This creature gains first strike until end of turn."""

    def test_enchanted_being(self):
        """"Prevent all combat damage that would be dealt to this creature by enchanted creatures"""
        card = self.g.battlefield('enchanted-being')  # 2/2
        attacker = self.g.battlefield('craw-wurm', owner=1)  # 6/4
        aura = self.g.hand('holy-strength', owner=1)
        self.g.cast_and_accept(aura, attacker, card.abilities[0], owner=1)
        self.assertTrue(attacker is aura.host)

        self.g.next_turn()
        self.g.combat(attacker, card)
        self.assertIn(card, self.gs.pile_mgr.boards[0])

    def test_enchantment_alteration(self):
        """Attach target Aura attached to a creature or land to another permanent of that type"""
        card = self.g.hand('enchantment-alteration')
        aura = self.g.hand('holy-strength')
        original_host = self.g.battlefield('grizzly-bears')  # 2/2
        self.g.cast_and_accept(aura, original_host, aura.abilities[0])

        illegal_host = self.g.battlefield('island')
        self.assertNotIn(illegal_host, card.abilities[0].target_spec.get_targets(self.gs, card))

        self.g.battlefield('merfolk-of-the-pearl-trident')
        self.g.cast_and_accept(card, aura, card.abilities[0])
        self.assertEqual(1, len(self.gs.pending_choice.get_actions()))

    def test_energy_flux(self):
        """All artifacts have 'At your upkeep, sacrifice this artifact unless you pay {2}.'"""

    def test_energy_tap(self):
        """Tap target untapped creature you control to add an amount of {C} equal to that creature's mana value."""
        card = self.g.card('energy-tap')
        self.g.mana('U')
        target = self.g.battlefield('grizzly-bears')  # MV = 2
        self.g.cast_and_accept(card, target, card.abilities[0], add_lots_of_mana=False)
        self.assertEqual(2, self.gs.mana_pools[0].available_mana.get('C'))

    def test_erg_raiders(self):
        """At your end step, if ER didn't attack, it deals you 2 damage unless it came under your control this turn."""

    def test_erhnam_djinn(self):
        """At your upkeep, target opp non-Wall gains forestwalk until your next upkeep"""

    def test_erosion(self):
        """At host's upkeep, destroy that land unless that player pays {1} or 1 life."""

    def test_eternal_flame(self):
        """EF deals X damage to opp and roundup(X/2) to you; X = Mountains you control."""

    def test_eternal_warrior(self):
        """Enchant creature Enchanted creature has vigilance."""

    def test_eureka(self):
        """Both players may take any permanent in their hand and put it directly into play.
        Players take turns playing one card from their hand until neither wants to play more permanents.
        No other spells/effects may be used while E is in effect. If a spell has an X in casting cost, X=0."""
        [h.clear() for h in self.gs.hands]
        card = self.g.hand('eureka')
        p0c1 = self.g.hand('merfolk-of-the-pearl-trident')
        self.g.hand('aladdins-lamp')
        self.g.hand('winter-orb', owner=1)
        p1c2 = self.g.hand('grizzly-bears', owner=1)
        self.g.cast_and_accept(card, None, card.abilities[0])

        merfolk_to_board = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(merfolk_to_board)
        self.assertIn(p0c1, self.gs.boards[0])

        grizzly_bears_to_board = self.gs.pending_choice.get_actions()[1]
        self.gs.choice_mgr.choose(grizzly_bears_to_board)
        self.assertIn(p1c2, self.gs.boards[1])

        p0_finish_playing = self.gs.pending_choice.get_actions()[-1]
        self.gs.choice_mgr.choose(p0_finish_playing)
        p1_finish_playing = self.gs.pending_choice.get_actions()[-1]
        self.gs.choice_mgr.choose(p1_finish_playing)
        self.assertFalse(self.gs.pending_choice)

    def test_evil_eye_of_orms_by_gore(self):
        """Non-Eye creatures you control can't attack. This creature can't be blocked except by Walls."""

    def test_evil_presence(self):
        """Enchant land Enchanted land is a Swamp."""

    def test_exorcist(self):
        """{1W}, {T}: Destroy target black creature."""

    def test_eye_for_an_eye(self):
        """The next time a source of your choice would deal damage to you this turn,
        instead that source deals that much damage to you and EYAE deals that much damage to that source's controller"""
        card = self.g.hand('eye-for-an-eye')
        attacker = self.g.battlefield('grizzly-bears', owner=1)  # 2/2

        self.g.next_turn(True)
        self.g.cast_and_accept(card, attacker, card.abilities[0])
        self.g.combat(attacker, None)
        self.assertEqual([18, 18], self.gs.life)


if __name__ == '__main__':
    unittest.main()

