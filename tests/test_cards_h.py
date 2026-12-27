import unittest

from models.actions.ability_pipeline import AbilityPipeline
from models.actions.cast import CastWithNoSpellEffect
from models.cost import SacCardCost
from models.events_all import EndStepEvent, CombatEndEvent, DrawStepEvent, AttackEvent
from models.systems.phase import Phase
from models.constants import Zone, KW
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
        self.gs.choice_mgr.choose(set_pt_eq_to_sengir)
        self.assertEqual(4, card.power)

        self.g.next_turn()
        self.gs.pile_mgr.destroy(creature1)
        self.gs.pile_mgr.destroy(creature2)
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual(3, card.power)

    def test_hammerheim(self):
        """{T}: Add {R}. {T}: Target creature loses all landwalk abilities until end of turn."""
        card = self.g.battlefield('hammerheim')
        self.g.activate_ability(card.activated_abilities[0])
        self.assertEqual(1, self.gs.mana_pools[0].available_mana['R'])

        walker = self.g.battlefield('segovian-leviathan', owner=1)
        self.assertIn(KW.ISLANDWALK, walker.keyword_abilities)
        self.g.activate_ability(card.activated_abilities[1], walker)
        self.assertNotIn(KW.ISLANDWALK, walker.keyword_abilities)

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
        card = self.g.hand('healing-salve')
        self.g.cast_and_accept(card, 0, card.abilities[0])
        self.assertEqual(23, self.gs.life[0])

        card = self.g.hand('healing-salve')
        self.g.cast_and_accept(card, 0, card.abilities[1])

        bolt = self.g.hand('lightning-bolt', owner=1)
        self.g.cast_and_accept(bolt, 0, bolt.abilities[0])
        self.assertEqual(23, self.gs.life[0])

    def test_heavens_gate(self):
        """One or more target creatures become white until end of turn."""
        card = self.g.hand('heavens-gate')
        t1 = self.g.battlefield('grizzly-bears')
        t2 = self.g.battlefield('shivan-dragon', owner=1)

        pipe = AbilityPipeline(0, self.gs, card, card.abilities[0])
        pipe.advance()
        add_bears = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(add_bears)
        """This target spec has an unlimited count, so choosing the 1st target shouldn't drive the spell to resolution; 
        AbilityPipeline .advance() & .needs_targets could use a re-write"""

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
        card = self.g.hand('hell-swarm')
        bears = self.g.battlefield('grizzly-bears')  # 2/2
        lions = self.g.battlefield('savannah-lions', owner=1)  # 2/1
        self.g.cast_and_accept(card, eff_spec=card.abilities[0])
        self.assertEqual((1, 2), (bears.power, bears.toughness))
        self.assertEqual((1, 1), (lions.power, lions.toughness))

        self.g.next_turn(True)
        self.assertEqual((2, 2), (bears.power, bears.toughness))
        self.assertEqual((2, 1), (lions.power, lions.toughness))

    def test_hells_caretaker(self):
        """{T}, sac a creature: Reanimate target creature card from your gy. Activate only during your upkeep."""
        card = self.g.battlefield('hells-caretaker')
        sac = self.g.battlefield('grizzly-bears')
        gy1 = self.g.graveyard('serra-angel')
        gy2 = self.g.graveyard('shivan-dragon')
        self.g.graveyard('juggernaut', owner=1)
        self.g.next_turn()

        # validate targeting
        eff_spec = card.activated_abilities[0].eff_spec
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertEqual([gy1, gy2], targets)

        # validate activation window
        self.assertEqual(0, len(self.gs.get_available_activated_abilities(card)))
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual(1, len(self.gs.get_available_activated_abilities(card)))

        pipe = AbilityPipeline(0, self.gs, card, eff_spec, targets=[gy2],
                               selected_extra_costs=[SacCardCost(selected_card=sac)])
        pipe.advance()
        pipe.resolve_ability()
        self.assertIn(sac, self.g.gy[0])
        self.assertIn(gy2, self.gs.boards[0])
        self.assertIn(gy1, self.g.gy[0])

    def test_hidden_path(self):
        """Green creatures have forestwalk"""
        card = self.g.battlefield('hidden-path')
        green = self.g.battlefield('grizzly-bears')
        non_green = self.g.battlefield('savannah-lions')
        blocker = self.g.battlefield('merfolk-of-the-pearl-trident', owner=1)

        can_block = self.gs.perm_querier.can_block
        self.assertTrue(can_block(blocker, green))
        self.assertTrue(can_block(blocker, non_green))

        self.g.mana('G', owner=1)
        self.assertFalse(can_block(blocker, green))
        self.assertTrue(can_block(blocker, non_green))

        self.gs.pile_mgr.destroy(card)
        self.assertTrue(can_block(blocker, green))

    def test_holy_armor(self):
        """Enchant creature Enchanted creature gets +0/+2. {W}: Enchanted creature gets +0/+1 until end of turn."""
        card = self.g.hand('holy-armor')
        host = self.g.battlefield('tundra-wolves')  # 1/1
        self.g.cast_and_accept(card, host, card.abilities[0])
        self.assertEqual((1, 3), (host.power, host.toughness))

        self.g.activate_ability(card.activated_abilities[0])
        self.assertEqual((1, 4), (host.power, host.toughness))

    def test_holy_day(self):
        """Prevent all combat damage that would be dealt this turn."""
        card = self.g.hand('holy-day')
        attacker = self.g.battlefield('grizzly-bears')
        bolt = self.g.battlefield('lightning-bolt')
        self.g.cast_and_accept(card, None, card.abilities[0])

        self.g.combat(attacker, None)  # damage prevented by holy-day
        self.g.cast_and_accept(bolt, 1, bolt.abilities[0])  # non-damage still gets through
        self.assertEqual(17, self.gs.life[1])

    def test_holy_light(self):
        """Nonwhite creatures get -1/-1 until end of turn."""
        card = self.g.hand('holy-light')
        white = self.g.battlefield('savannah-lions')
        non_white = self.g.battlefield('scryb-sprites', owner=1)  # 1/1
        self.g.cast_and_accept(card, None, card.abilities[0])
        self.assertIn(white, self.gs.boards[0])
        self.assertIn(non_white, self.g.gy[1])

    def test_holy_strength(self):
        """Enchant creature Enchanted creature gets +1/+2."""
        card = self.g.hand('holy-strength')
        host = self.g.battlefield('ornithopter')  # 0/2
        self.g.cast_and_accept(card, host, card.abilities[0])
        self.assertEqual((1, 4), (host.power, host.toughness))

        self.gs.pile_mgr.destroy(card)
        self.assertEqual((0, 2), (host.power, host.toughness))

    def test_horn_of_deafening(self):
        """{2}, {T}: Prevent all combat damage that would be dealt by target creature this turn."""
        card = self.g.battlefield('horn-of-deafening')
        target_attacker = self.g.battlefield('savannah-lions', owner=1)
        untargeted_attacker = self.g.battlefield('scryb-sprites', owner=1)  # 1/1
        bolt = self.g.hand('lightning-bolt', owner=1)
        self.g.mana('WW')

        self.g.next_turn(True)
        self.g.activate_ability(card.activated_abilities[0], target_attacker)

        self.gs.combat_mgr.create_combat(target_attacker)
        self.gs.combat_mgr.create_combat(untargeted_attacker)
        self.gs.combat_mgr.handle_damage_step(False)
        self.assertEqual(19, self.gs.life[0])

        self.g.cast_and_accept(bolt, 0, bolt.abilities[0], 1)
        self.assertEqual(16, self.gs.life[0])

    def test_horror_of_horrors(self):
        """Sacrifice a Swamp: Regenerate target black creature
        The next time that creature would be destroyed EOT, instead tap, remove from combat, and heal all its damage"""
        card = self.g.battlefield('horror-of-horrors')
        attacker = self.g.battlefield('plague-rats')
        blocker = self.g.battlefield('shivan-dragon', owner=1)
        swamp = self.g.battlefield('swamp')

        pipe = AbilityPipeline(0, self.gs, card, card.activated_abilities[0].eff_spec, targets=[attacker],
                               selected_extra_costs=[SacCardCost(selected_card=swamp)])
        pipe.advance()
        pipe.resolve_ability()

        self.g.combat(attacker, blocker)
        self.assertIn(attacker, self.gs.boards[0])
        self.assertTrue(attacker.is_tapped)
        self.assertEqual(0, attacker.damage_received_this_turn)

    def test_howl_from_beyond(self):
        """Target creature gets +X/+0 until end of turn."""
        card = self.g.hand('howl-from-beyond')  # XB
        target = self.g.battlefield('grizzly-bears')
        self.g.mana('BBB')

        pipe = AbilityPipeline(0, self.gs, card, card.abilities[0], x_value=2, targets=[target])
        pipe.advance()
        pipe.resolve_ability()
        self.assertEqual((4, 2), (target.power, target.toughness))

    def test_howling_mine(self):
        """At each player's draw step, if this artifact is untapped, that player draws an additional card."""
        self.g.clear_hands()
        card = self.g.battlefield('howling-mine')

        card.tap()
        self.gs.phase_mgr.set_phase(Phase.DRAW)
        self.assertEqual(1, len(self.gs.hands[0]))

        self.g.next_turn(True)
        card.untap()
        self.gs.phase_mgr.set_phase(Phase.DRAW)
        self.assertEqual(2, len(self.gs.hands[1]))

    def test_hurkyls_recall(self):
        """Return all artifacts target player owns to their hand."""
        self.g.clear_hands()
        card = self.g.hand('hurkyls-recall')
        ring = self.g.battlefield('sol-ring')
        orni = self.g.battlefield('ornithopter', owner=1)
        mine = self.g.battlefield('howling-mine', owner=1)
        bear = self.g.battlefield('grizzly-bears', owner=1)

        self.g.cast_and_accept(card, 1, card.abilities[0])
        self.assertIn(ring, self.gs.boards[0])
        self.assertIn(orni, self.gs.hands[1])
        self.assertIn(mine, self.gs.hands[1])
        self.assertIn(bear, self.gs.boards[1])

    def test_hurr_jackal(self):
        """{T}: Target creature can't be regenerated this turn."""
        card = self.g.battlefield('hurr-jackal')
        wisp = self.g.battlefield('will-o-the-wisp')
        blocker = self.g.battlefield('serra-angel', owner=1)
        self.g.mana('B')

        self.g.activate_ability(card.activated_abilities[0], wisp)  # Prevent wisp regeneration
        self.g.activate_ability(wisp.activated_abilities[0])  # Regenerate wisp
        self.g.combat(wisp, blocker)
        self.assertIn(wisp, self.g.gy[0])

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
        card = self.g.battlefield('hyperion-blacksmith')
        ring = self.g.battlefield('sol-ring', owner=1)
        self.g.battlefield('ornithopter')
        self.g.next_turn()

        # validate targeting
        eff_spec = card.activated_abilities[0].eff_spec
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertEqual([ring], targets)

        self.g.activate_ability(card.activated_abilities[0], ring)
        self.assertTrue(ring.is_tapped)

        self.g.activate_ability(card.activated_abilities[1], ring)
        self.assertFalse(ring.is_tapped)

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
