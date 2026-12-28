import unittest

from models.actions.ability_pipeline import AbilityPipeline
from models.constants import KW
from models.events_all import StateBasedEvent
from tests.setup_helpers import TestGame

class TestCardsO(unittest.TestCase):
    def setUp(self):
        self.g = TestGame()
        self.gs = self.g.gs

    def test_oasis(self):
        """{T}: Prevent the next 1 damage that would be dealt to target creature this turn."""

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

    def test_orc_general(self):
        """{T}, Sacrifice another Orc or Goblin: Other Orc creatures get +1/+1 until end of turn."""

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

    def test_orcish_oriflamme(self):
        """Attacking creatures you control get +1/+0."""

    def test_osai_vultures(self):
        """At each end step, if a creature died this turn, put a carrion counter on OV.
        Remove two carrion counters from this creature: OV gets +1/+1 until end of turn."""


if __name__ == '__main__':
    unittest.main()
