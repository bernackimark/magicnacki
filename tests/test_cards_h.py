import unittest

from models.actions.ability_pipeline import AbilityPipeline
from models.actions.cast import CastWithNoSpellEffect
from models.events_all import EndStepEvent, CombatEndEvent, DrawStepEvent, AttackEvent
from models.systems.phase import Phase
from models.constants import Zone
from tests.setup_helpers import TestGame

class TestCardsH(unittest.TestCase):
    def setUp(self):
        self.g = TestGame()
        self.gs = self.g.gs

    def test_halfdane(self):
        """H's base PT = (3, 3)
        At your upkeep, change H's base PT = PT of target creature other than H until end of your NEXT upkeep
        If no legal targets, H's base PT = (3, 3)"""
        card = self.g.battlefield('halfdane')
        self.assertEqual((3, 3), card.base_pt)
        creature1 = self.g.battlefield('sengir-vampire')  # 4/4
        creature2 = self.g.battlefield('grizzly-bears')  # 2/2
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        set_pt_eq_to_sengir = self.gs.pending_choice.get_actions()[0]
        print(set_pt_eq_to_sengir)
        set_pt_eq_to_sengir.play()
        self.assertEqual(4, card.power)

        self.g.next_turn()
        self.gs.pile_mgr.destroy(creature1)
        self.gs.pile_mgr.destroy(creature2)
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual(3, card.power)

    def test_hammerheim(self):
        """{T}: Add {R}. {T}: Target creature loses all landwalk abilities until end of turn."""

    def test_hasran_ogress(self):
        """Whenever this creature attacks, it deals 3 damage to you unless you pay {2}"""
        card = self.g.battlefield('hasran-ogress')
        self.g.mana('GG')

        self.g.next_turn()
        self.gs.event_mgr.emit(AttackEvent(card))
        take_3_damage = self.gs.pending_choice.get_actions()[-1]
        self.gs.choice_mgr.choose(take_3_damage)
        self.assertEqual(17, self.gs.life[0])

    def test_haunting_wind(self):
        """Whenever an artifact becomes tapped or a player activates an artifact's ability
        without {T} in its activation cost, HW deals 1 damage to that artifact's controller."""
        self.g.battlefield('haunting-wind')
        artifact_1 = self.g.battlefield('sol-ring', owner=1)
        artifact_1.tap()
        self.assertEqual(19, self.gs.life[1], '1 damage should be dealt for a tap unrelated to AA')

        artifact_2 = self.g.battlefield('aladdins-ring', owner=1)
        aa = artifact_2.activated_abilities[0]  # {8}, {T}
        self.g.mana('UUUUUUUUUUU')
        self.g.activate_ability(aa, 0)
        self.assertEqual(18, self.gs.life[1], '1 damage should be dealt for AA w tap')

        artifact_3 = self.g.battlefield('jade-statue', owner=1)
        aa = artifact_3.activated_abilities[0]  # {2}
        self.g.mana('RRRR')
        self.g.activate_ability(aa, artifact_3)
        self.assertEqual(17, self.gs.life[1], '1 damage should be dealt for AA w/o tap')

        non_artifact = self.g.battlefield('dragon-whelp')
        aa = non_artifact.activated_abilities[0]
        self.g.mana('R')
        self.g.activate_ability(aa, non_artifact)
        self.assertEqual(17, self.gs.life[1], '0 damage should be dealt for a non-artifact')

    def test_hazezon_tamar(self):
        """When Hazezon enters, create X 1/1 Sand Warrior creature tokens that are RGW at your next upkeep,
        where X is the number of lands you control at that time.
        When Hazezon leaves the battlefield, exile all Sand Warriors"""
        self.g.mana('W')
        card = self.g.battlefield('hazezon-tamar')
        self.assertEqual(1, len(self.gs.card_filter.on_player_board(0).creatures().result()))

        self.g.next_turn()
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual(2, len(self.gs.card_filter.on_player_board(0).creatures().result()))

        self.gs.pile_mgr.destroy(card)
        self.assertEqual(0, len(self.gs.card_filter.on_player_board(0).creatures().result()))

    def test_healing_salve(self):
        """Choose 1 - * Target player gains 3 life. * Prevent next 3 damage that would be dealt to any target EOT."""

    def test_heavens_gate(self):
        """One or more target creatures become white until end of turn."""

    def test_hellfire(self):
        """Destroy all nonblack creatures. H deals X plus 3 damage to you, X = creature count that died this way."""
        card = self.g.hand('hellfire')
        self.g.mana('BBBBBBBB')
        regen_creature = self.g.battlefield('sedge-troll', owner=1)
        aa = regen_creature.activated_abilities[0]
        self.g.mana('B', owner=1)

        pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0])
        pipeline.advance()

        regen_pipeline = AbilityPipeline(1, self.gs, regen_creature, aa.eff_spec, targets=[regen_creature])
        regen_pipeline.advance()

        regen_pipeline.resolve_ability()
        pipeline.resolve_ability()

        self.assertNotIn(regen_creature, self.g.gy[0])
        self.assertEqual(17, self.gs.life[0])

    def test_hell_swarm(self):
        """All creatures get -1/-0 until end of turn."""

    def test_hells_caretaker(self):
        """{T}, sac a creature: Reanimate target creature card from your gy. Activate only during your upkeep."""

    def test_hidden_path(self):
        """Green creatures have forestwalk"""

    def test_holy_armor(self):
        """Enchant creature Enchanted creature gets +0/+2. {W}: Enchanted creature gets +0/+1 until end of turn."""

    def test_holy_day(self):
        """Prevent all combat damage that would be dealt this turn."""

    def test_holy_light(self):
        """Nonwhite creatures get -1/-1 until end of turn."""

    def test_holy_strength(self):
        """Enchant creature Enchanted creature gets +1/+2."""

    def test_horn_of_deafening(self):
        """{2}, {T}: Prevent all combat damage that would be dealt by target creature this turn."""

    def test_horror_of_horrors(self):
        """Sacrifice a Swamp: Regenerate target black creature
        The next time that creature would be destroyed EOT, instead tap, remove from combat, and heal all its damage"""

    def test_howl_from_beyond(self):
        """Target creature gets +X/+0 until end of turn."""

    def test_howling_mine(self):
        """At each player's draw step, if this artifact is untapped, that player draws an additional card."""

    def test_hurkyls_recall(self):
        """Return all artifacts target player owns to their hand."""

    def test_hurr_jackal(self):
        """{T}: Target creature can't be regenerated this turn."""

    def test_hurricane(self):
        """Hurricane deals X damage to each creature with flying and each player"""
        card = self.g.card('hurricane')
        self.g.mana('GGG')
        flier = self.g.battlefield('ornithopter')  # 0/2
        pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0], x_value=2)
        pipeline.advance()
        pipeline.resolve_ability()
        self.assertIn(flier, self.g.gy[0])
        self.assertEqual(18, self.gs.life[1])

    def test_hyperion_blacksmith(self):
        """{T}: You may tap or untap target artifact an opponent controls."""

    def test_hypnotic_specter(self):
        """When HS deals damage to an opp, opp discards a card at random"""
        card = self.g.battlefield('hypnotic-specter')

        self.g.next_turn()
        opp_card_cnt = len(self.gs.hands[1])
        self.gs.combat_mgr.create_combat(card)
        self.gs.combat_mgr.handle_damage_step(False)
        self.assertEqual(len(self.gs.hands[1]), opp_card_cnt - 1)


if __name__ == '__main__':
    unittest.main()
