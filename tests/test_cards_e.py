import unittest

from tests.setup_helpers import TestGame


class TestCardsE(unittest.TestCase):
    def setUp(self):
        self.g = TestGame()
        self.gs = self.g.gs

    def test_earthbind(self):
        """When E ETB, if host has flying, E deals 2 damage to host and E gains 'Host loses flying.'"""

    def test_earthquake(self):
        """Earthquake deals X damage to each creature without flying and each player."""

    def test_eater_of_the_dead(self):
        """{0}: If this creature is tapped, exile target creature card from a graveyard and untap this creature."""

    def test_ebony_horse(self):
        """Untap target attacking creature you control.
        Prevent all combat damage that would be dealt to and dealt by that creature EOT."""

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

