import unittest

from models.actions.ability_pipeline import AbilityPipeline
from models.constants import KW
from models.cost import SacCardCost, RemoveCounterCost
from models.events_all import StateBasedEvent
from models.game_card.counter_tokens import CARRION
from models.systems.phase import Phase
from tests.exceptions_for_tests import OneOffError
from tests.setup_helpers import TestGame

class TestCardsO(unittest.TestCase):
    def setUp(self):
        self.g = TestGame()
        self.gs = self.g.gs

    def test_oasis(self):
        """{T}: Prevent the next 1 damage that would be dealt to target creature this turn."""
        card = self.g.battlefield('oasis')
        target = self.g.battlefield('wall-of-spears')  # 2/3
        bolt = self.g.hand('lightning-bolt', owner=1)

        self.g.activate_ability(card.activated_abilities[0], target)
        self.g.cast_and_accept(bolt, target, bolt.abilities[0], 1)
        self.assertEqual(2, target.damage_received_this_turn)
        self.assertIn(target, self.gs.boards[0])

    def test_obelisk_of_undoing(self):
        """{6}, {T}: Return target permanent you both own and control to your hand"""
        card = self.g.battlefield('obelisk-of-undoing')
        aa = card.activated_abilities[0]
        self.g.mana('UUUUUUUUU')
        target = self.g.battlefield('merfolk-of-the-pearl-trident')
        self.g.activate_ability(aa, target)
        self.assertNotIn(target, self.gs.pile_mgr.boards[0])

        illegal_target = self.g.battlefield('grizzly-bears', owner=1)
        self.assertNotIn(illegal_target, aa.eff_spec.target_spec.get_targets(self.gs, card))

    def test_old_man_of_the_sea(self):
        """You may choose not to untap this creature during your untap step.
        {T}: Gain control of target creature with power <= OMOTS's power for as long as:
        this creature remains tapped and that creature's power remains <= OMOTS's power."""
        card = self.g.battlefield('old-man-of-the-sea')  # 2/3
        aa = card.activated_abilities[0]
        target = self.g.battlefield('scryb-sprites', owner=1)  # 1/1
        self.g.next_turn()
        self.g.activate_ability(aa, target)
        self.assertEqual(0, target.owner_id)

        self.g.next_turn()
        card.untap()
        self.assertEqual(1, target.owner_id)

        self.g.activate_ability(aa, target)
        self.assertEqual(0, target.owner_id)
        pump = self.g.hand('giant-growth')
        pump.abilities[0].effect.resolve(self.gs, pump, target)

        print('---------')
        print(card.power, target.power)  # this correctly indicates that OMOTS's power is 5
        self.gs.event_mgr.emit(StateBasedEvent())
        print(card.power, target.power)  # this correctly indicates that OMOTS's power is 5
        self.assertEqual(1, target.owner_id, 'Target should have been returned to original owner when pumped')
        self.assertIn(target, self.gs.boards[1])

    def test_onulet(self):
        """When this creature dies, you gain 2 life."""
        card = self.g.battlefield('onulet')
        self.gs.pile_mgr.destroy(card)
        self.assertEqual([22, 20], self.gs.life)

    def test_orc_general(self):
        """{T}, Sacrifice another Orc or Goblin: Other Orc creatures get +1/+1 until end of turn."""
        card = self.g.battlefield('orc-general')
        sac = self.g.battlefield('orcish-artillery')
        orc = self.g.battlefield('orcish-artillery')
        opp_orc = self.g.battlefield('orcish-artillery', owner=1)

        pipe = AbilityPipeline(0, self.gs, card, card.activated_abilities[0].eff_spec,
                               selected_extra_costs=[SacCardCost(selected_card=sac)])
        pipe.advance()
        pipe.resolve_ability()

        self.assertEqual((orc.props.power + 1, orc.props.toughness + 1), (orc.power, orc.toughness))
        self.assertEqual((opp_orc.props.power + 1, opp_orc.props.toughness + 1), (opp_orc.power, opp_orc.toughness))

        self.g.next_turn(True)
        self.assertEqual((orc.props.power, orc.props.toughness), (orc.power, orc.toughness))
        self.assertEqual((opp_orc.props.power, opp_orc.props.toughness), (opp_orc.power, opp_orc.toughness))

    def test_orcish_artillery(self):
        """{T}: This creature deals 2 damage to any target and 3 damage to you"""
        card = self.g.battlefield('orcish-artillery')
        aa = card.activated_abilities[0]
        target = self.g.battlefield('grizzly-bears', owner=1)  # 2/2

        self.g.next_turn()
        self.g.activate_ability(aa, target)
        self.assertIn(target, self.g.gy[1])

        self.g.next_turn()
        self.g.activate_ability(aa, 1)
        self.assertEqual([14, 18], self.gs.life)

    def test_orcish_mechanics(self):
        """{T}, Sacrifice an artifact: This creature deals 2 damage to any target."""
        card = self.g.battlefield('orcish-mechanics')
        sac = self.g.battlefield('sol-ring')

        pipe = AbilityPipeline(0, self.gs, card, card.activated_abilities[0].eff_spec, targets=[1],
                               selected_extra_costs=[SacCardCost(selected_card=sac)])
        pipe.advance()
        pipe.resolve_ability()

        self.assertIn(sac, self.g.gy[0])
        self.assertEqual([20, 18], self.gs.life)

    def test_orcish_oriflamme(self):
        """Attacking creatures you control get +1/+0."""
        self.g.battlefield('orcish-oriflamme')
        attacker = self.g.battlefield('grizzly-bears')  # 2/2
        non = self.g.battlefield('grizzly-bears')  # 2/2

        self.gs.combat_mgr.create_combat(attacker)
        self.assertEqual((3, 2), (attacker.power, attacker.toughness))
        self.assertEqual((2, 2), (non.power, non.toughness))

        self.g.next_turn()
        self.assertEqual((2, 2), (attacker.power, attacker.toughness))

    def test_osai_vultures(self):
        """At each end step, if a creature died this turn, put a carrion counter on OV.
        Remove two carrion counters from this creature: OV gets +1/+1 until end of turn."""
        card = self.g.battlefield('osai-vultures')
        c1 = self.g.battlefield('grizzly-bears')
        c2 = self.g.battlefield('grizzly-bears', owner=1)
        self.gs.pile_mgr.destroy(c1)
        self.gs.pile_mgr.destroy(c2)

        pipe = AbilityPipeline(0, self.gs, card, card.activated_abilities[0].eff_spec,
                               selected_extra_costs=[RemoveCounterCost(CARRION, 2)])
        self.assertFalse(pipe.can_begin())
        self.assertEqual(0, card.counters.get_count(CARRION))

        self.gs.phase_mgr.set_phase(Phase.END_STEP)
        self.assertEqual(1, card.counters.get_count(CARRION))
        self.assertFalse(pipe.can_begin())

        self.g.next_turn(True)
        c3 = self.g.battlefield('ornithopter', owner=1)
        self.gs.pile_mgr.destroy(c3)
        self.gs.phase_mgr.set_phase(Phase.END_STEP)
        self.assertEqual(2, card.counters.get_count(CARRION))

        self.assertTrue(pipe.can_begin())
        pipe.advance()
        pipe.resolve_ability()

        self.assertEqual(0, card.counters.get_count(CARRION))
        self.assertEqual((card.props.power + 1, card.props.toughness + 1), (card.power, card.toughness))

        self.g.next_turn()
        self.assertEqual((card.props.power, card.props.toughness), (card.power, card.toughness))

    def test_oubliette(self):
        """When O ETB, target creature phases out until O LTB. Tap that creature as it phases in this way.
        (Auras and Equipment phase out with it. While permanents are phased out, treat as though they don't exist.)"""
        raise OneOffError()


if __name__ == '__main__':
    unittest.main()
