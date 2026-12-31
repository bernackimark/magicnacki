import unittest

from models.actions.ability_pipeline import AbilityPipeline
from models.game_card.counter_tokens import STUN
from models.events_all import CastResolvedEvent, CombatEndEvent
from models.systems.phase import Phase
from tests.exceptions_for_tests import OneOffError, DualLand
from tests.setup_helpers import TestGame


class TestCardsV(unittest.TestCase):
    def setUp(self):
        self.g = TestGame()
        self.gs = self.g.gs

    def test_vaevictis_asmadi(self):
        """At your upkeep, sac VA unless you pay {BRG}.
        {B}: VA gets +1/+0 EOT. {R}: VA gets +1/+0 EOT. {G}: VA gets +1/+0 EOT."""

    def test_vampire_bats(self):
        """{B}: This creature gets +1/+0 until end of turn. Activate no more than twice each turn."""

    def test_venarian_gold(self):
        """When VG enters, tap host & put X stun counters on it."""
        card = self.g.hand('venarian-gold')
        self.g.mana('UUUUUUUU')
        host = self.g.battlefield('monss-goblin-raiders', owner=1)
        pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0], x_value=1, targets=[host])
        card.extras['x'] = 1
        pipeline.advance()
        pipeline.finish()
        pipeline.resolve_ability()
        self.assertTrue(host.is_tapped)
        self.assertEqual(1, host.counters.get_count(STUN))

        self.g.next_turn(True)
        self.assertTrue(host.is_tapped)

        self.g.next_turn()
        self.assertEqual(0, host.counters.get_count(STUN))
        self.assertFalse(host.is_tapped)

    def test_venom_vs_non_wall(self):
        """Whenever host blocks / becomes blocked by a non-Wall creature, destroy that creature at end of combat"""
        card = self.g.hand('venom')
        host = self.g.battlefield('grizzly-bears')
        self.g.cast_and_accept(card, host)
        blocker = self.g.battlefield('shivan-dragon', owner=1)
        self.g.next_turn()

        self.gs.combat_mgr.create_combat(host)
        com = self.gs.combat_mgr.get_combat(host)
        com.add_blocker(blocker)
        self.gs.phase_mgr.set_phase(Phase.PRE_COMBAT_DAMAGE)
        self.gs.event_mgr.emit(CombatEndEvent(0))
        self.assertIn(blocker, self.g.gy[1])

    def test_venom_vs_wall(self):
        """Whenever host blocks / becomes blocked by a non-Wall creature, destroy that creature at end of combat"""
        card = self.g.hand('venom')
        host = self.g.battlefield('grizzly-bears')
        self.g.cast_and_accept(card, host)
        blocker = self.g.battlefield('wall-of-brambles', owner=1)
        self.g.next_turn()

        self.gs.combat_mgr.create_combat(host)
        com = self.gs.combat_mgr.get_combat(host)
        com.blockers.append(blocker)
        self.gs.phase_mgr.set_phase(Phase.PRE_COMBAT_DAMAGE)
        self.gs.event_mgr.emit(CombatEndEvent(0))
        self.assertNotIn(blocker, self.g.gy[1])

    def test_verduran_enchantress(self):
        """Whenever you cast an enchantment spell, you may draw a card"""
        self.g.battlefield('verduran-enchantress')
        self.g.mana('UUUUU')
        enchantment = self.g.card('undertow')
        cast_event = CastResolvedEvent(enchantment, 0)
        self.gs.event_mgr.emit(cast_event)
        self.assertTrue(len([a for a in self.gs.pending_choice.options if a.description == 'Draw a card']))

    def test_vesuvan_doppelganger(self):
        """You may have VD enter as a copy of any creature on the battlefield (copy_color=False), and it has:
        'At your upkeep, you may have VD become a copy of target creature (- the color) & its has this ability'"""
        card = self.g.hand('vesuvan-doppelganger')  # 3UUU, 0/0
        self.g.mana('UUUUUU')
        self.g.battlefield('grizzly-bears')  # 2/2
        self.g.battlefield('savannah-lions')  # 2/1

        self.g.cast_and_accept(card, None, card.abilities[1])

        if not self.g.card_has_a_registered_listener(card):
            raise OneOffError("Because VD is going to the gy and getting resurrected; its listener ain't registering; "
                              "There was a recent other card (?nameless-race?shapeshifter? where "
                              "I temp gave it 1 toughness, follow that pattern")

        self.assertTrue(self.g.card_has_a_registered_listener(card))

        copy_bears = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(copy_bears)
        self.assertEqual((2, 2), (card.power, card.toughness))
        self.assertEqual(['U'], card.colors)

        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertIn(card, self.gs.boards[0])
        copy_lions = self.gs.pending_choice.get_actions()[1]
        self.gs.choice_mgr.choose(copy_lions)
        self.assertEqual((2, 1), (card.power, card.toughness))

    def test_vesuvan_doppelganger_dont_copy_a_card(self):
        """You may have VD enter as a copy of any creature on the battlefield (copy_color=False), and it has:
        'At your upkeep, you may have VD become a copy of target creature (- the color) & its has this ability'"""
        # Since VD's toughness is 0, this should go straight to the gy
        card = self.g.hand('vesuvan-doppelganger')  # 3UUU
        self.g.mana('UUUUUU')
        self.g.battlefield('grizzly-bears')  # unused

        self.g.cast_and_accept(card, None, card.abilities[1])

        decline_copy_go_to_gy = self.gs.pending_choice.get_actions()[-1]
        self.gs.choice_mgr.choose(decline_copy_go_to_gy)
        self.assertIn(card, self.g.gy[0])

    def test_veteran_bodyguard(self):
        """As long as VB is untapped,
        all damage that would be dealt to you by unblocked creatures is dealt to VB instead."""

    def test_visions(self):
        """Look at the top five cards of target player's library. You may then have that player shuffle that library."""

    def test_volcanic_eruption(self):
        """Destroy X target mountains. VE deals damage to all creatures & players = mountains put into a GY this way."""
        from models.effects.resolvers_generic import Regenerate
        card = self.g.hand('volcanic-eruption')  # XUUU
        self.g.mana('U' * 5)
        m1 = self.g.battlefield('mountain', owner=1)
        m2 = self.g.battlefield('mountain', owner=1)
        Regenerate().resolve(self.gs, m2, m2)

        self.g.cast_and_accept(card, [m1, m2], x_value=2)

        self.assertEqual([19, 19], self.gs.life)
        self.assertIn(m1, self.g.gy[1])
        self.assertIn(m2, self.gs.boards[1])

    def test_volcanic_island(self):
        """u003ciu003e({T}: Add {U} or {R}.)u003c/iu003e"""
        raise DualLand()

    def test_voodoo_doll(self):
        """At your upkeep, put a pin counter on VD.
        At your end step, if VD is untapped, destroy VD and it deals damage to you = of pin ctr count on it.
        {XX}, {T}: VD deals damage = pin ctr count on it to any target. X = pin counters on this artifact."""
        raise OneOffError("[* It needs to know that it's paying Pins & not mana]")

if __name__ == '__main__':
    unittest.main()
