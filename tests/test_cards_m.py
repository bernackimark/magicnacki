import unittest
from unittest.mock import patch

from models.actions.ability_pipeline import AbilityPipeline
from models.actions.cast import CastWithNoSpellEffect
from models.constants import KW
from models.cost import ExileCardCost, SacCardCost
from models.events_all import UpkeepEvent, StateBasedEvent, DrawStepEvent, AttackEvent
from models.systems.phase import Phase
from tests.setup_helpers import TestGame

class TestCardsM(unittest.TestCase):
    def setUp(self):
        self.g = TestGame()
        self.gs = self.g.gs

    def test_magnetic_mountain(self):
        """Blue creatures don't untap during their controllers' untap steps.
        At each player's upkeep, that player may choose any # of their tapped blue creatures & pay {4} to untap it."""
        self.g.battlefield('magnetic-mountain')
        blue1 = self.g.battlefield('serendib-efreet')
        blue2 = self.g.battlefield('merfolk-of-the-pearl-trident')
        non_blue = self.g.battlefield('grizzly-bears')
        self.g.mana('UUUUUUUU')
        blue1.tap()
        blue2.tap()
        non_blue.tap()

        self.g.next_turn()
        self.assertTrue(blue1.is_tapped)
        self.assertFalse(non_blue.is_tapped)

        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        first_blue_untap = self.gs.pending_choice.get_actions()[1]
        self.gs.choice_mgr.choose(first_blue_untap)
        self.assertFalse(blue1.is_tapped)

        dont_untap_anymore = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(dont_untap_anymore)
        self.assertTrue(blue2.is_tapped)
        self.assertFalse(self.gs.pending_choice)

    def test_mana_clash(self):
        """You and target opponent each flip a coin. MC deals 1 damage to each player whose coin comes up tails.
        Repeat this process until both players' coins come up heads on the same flip."""
        card = self.g.hand('mana-clash')

        mock_results = iter([
            'tails', 'heads',  # P#0 tails, P#1 heads
            'tails', 'tails',  # Both tails
            'heads', 'tails',  # P#0 heads, P#1 tails
            'heads', 'heads',  # Both heads; stop
        ])

        # noinspection unresolved-references
        with patch.object(self.gs, 'randomize_event', side_effect=lambda *args, **kwargs: next(mock_results)):
            self.g.cast_and_accept(card, None, card.abilities[0])

        self.assertEqual([18, 18], self.gs.life)

    def test_mana_drain(self):
        """Counter target spell. At your next main phase, add an amount of {C} equal to that spell's mana value."""
        card = self.g.hand('mana-drain')
        self.g.mana_for(card)
        ring = self.g.hand('sol-ring', owner=1)  # mv=1
        self.g.mana_for(ring)

        # push spell onto stack
        CastWithNoSpellEffect(1, self.gs, ring).play()

        # validate the spell can be targeted
        eff_spec = card.abilities[0]
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertIn(ring, [spell.source for spell in targets])

        # push mana-drain (countering sol-ring) onto the stack; resolve; validate sol-ring was countered
        card_pipe = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[targets[0]])
        card_pipe.advance()
        card_pipe.resolve_ability()
        self.assertIn(ring, self.g.gy[1])

        self.g.next_turn()
        self.gs.phase_mgr.set_phase(Phase.MAIN)
        self.assertEqual(1, self.gs.mana_pools[0].available_mana['C'])

        self.g.next_turn()
        self.gs.phase_mgr.set_phase(Phase.MAIN)
        self.assertEqual(0, self.gs.mana_pools[0].available_mana['C'])

    def test_mana_flare(self):
        """Whenever a player taps a land for mana, it produces one additional mana of the same type."""
        self.g.battlefield('mana-flare')
        holy_day = self.g.hand('holy-day')
        self.g.mana('W')

        # a land is tapped for mana
        pipeline = AbilityPipeline(0, self.gs, holy_day, holy_day.abilities[0])
        pipeline.advance()
        pipeline.resolve_ability()
        self.assertEqual(1, self.gs.mana_pools[0].available_mana['W'])

        # a land tapped but not for mana
        land = self.g.battlefield('island')
        land.tap()
        self.assertEqual(0, self.gs.mana_pools[0].available_mana['U'])

    def test_mana_matrix(self):
        """Instant and enchantment spells you cast cost {2} less to cast."""
        self.g.battlefield('mana-matrix')
        armageddon = self.g.hand('armageddon')  # used to clear lands after each test

        self.g.mana('RRR')
        fissure = self.g.hand('fissure')  # 3RR instant
        self.assertTrue(self.gs.perm_querier.can_cast(fissure, 0))

        armageddon.abilities[0].effect.resolve(self.gs, armageddon)
        self.g.mana('WW')
        moat = self.g.hand('moat')  # 2WW enchantment
        self.assertTrue(self.gs.perm_querier.can_cast(moat, 0))

        armageddon.abilities[0].effect.resolve(self.gs, armageddon)
        self.g.mana('UUU')
        non = self.g.hand('air-elemental')  # 3UU creature
        self.assertFalse(self.gs.perm_querier.can_cast(non, 0))

    def test_mana_short(self):
        """Tap all lands target player controls and that player loses all unspent mana."""
        card = self.g.hand('mana-short')
        self.g.mana_for(card)
        bolt = self.g.hand('lightning-bolt', owner=1)
        self.g.mana('RR', owner=1)

        pipe = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[1])
        pipe.advance()
        bolt_pipe = AbilityPipeline(1, self.gs, bolt, bolt.abilities[0], targets=[0])
        bolt_pipe.advance()
        bolt_pipe.resolve_ability()

        self.assertEqual(1, self.gs.mana_pools[1].available_mana['R'])
        pipe.resolve_ability()
        self.assertEqual(0, self.gs.mana_pools[1].available_mana['R'])

    def test_mana_vault(self):
        """... MV doesn't untap during your untap step. At your upkeep, you may pay {4} to untap this artifact.
        At your draw step, if this artifact is tapped, it deals 1 damage to you ..."""
        card = self.g.battlefield('mana-vault')
        card.tap()
        self.g.mana('RRRR')

        self.g.next_turn()
        self.assertTrue(card.is_tapped)
        self.gs.event_mgr.emit(DrawStepEvent(0))
        self.assertTrue(19, self.gs.life[0])

        self.gs.event_mgr.emit(UpkeepEvent(0))
        pay_to_untap = self.gs.pending_choice.get_actions()[1]
        self.gs.choice_mgr.choose(pay_to_untap)
        self.assertFalse(card.is_tapped)

    def test_mana_vortex(self):
        """When you cast MV, counter it unless you sacrifice a land.
        At each player's upkeep, that player sacs a land of their choice.
        When there are no lands on the battlefield, sac MV."""
        card = self.g.hand('mana-vortex')
        island_to_sac = self.g.battlefield('island')
        self.g.cast_and_accept(card, island_to_sac, card.abilities[0])
        self.assertIn(island_to_sac, self.g.gy[0])

        opp_land = self.g.battlefield('swamp', owner=1)
        for my_land in self.gs.card_filter.on_player_board(0).lands().result()[::]:
            self.gs.pile_mgr.destroy(my_land)
        print('Total Lands in play', len(self.gs.card_filter.in_play().lands().result()))

        self.g.next_turn(True)
        self.gs.event_mgr.emit(UpkeepEvent(0))
        self.assertIn(opp_land, self.g.gy[1])
        self.gs.event_mgr.emit(StateBasedEvent())
        self.assertIn(card, self.g.gy[0])

    def test_manabarbs(self):
        """Whenever a player taps a land for mana, M deals 1 damage to that player"""
        self.g.battlefield('manabarbs')
        holy_day = self.g.hand('holy-day')
        self.g.mana('W')

        # a land is tapped for mana
        pipeline = AbilityPipeline(0, self.gs, holy_day, holy_day.abilities[0])
        pipeline.advance()
        pipeline.resolve_ability()
        self.assertEqual(19, self.gs.life[0])

        # a land tapped but not for mana
        land = self.g.battlefield('island')
        land.tap()
        self.assertEqual(19, self.gs.life[0])

    def test_marble_priest(self):
        """All Walls able to block this creature do so. Prevent all combat damage that would be dealt to MP by Walls."""
        raise ValueError("This will fail until I resolve infinite recursion with Lure as an example")

    def test_marsh_gas(self):
        """All creatures get -2/-0 until end of turn."""
        card = self.g.hand('marsh-gas')
        bears = self.g.battlefield('grizzly-bears')
        sprites = self.g.battlefield('scryb-sprites', owner=1)
        self.g.cast_and_accept(card, None, card.abilities[0])
        self.assertEqual((0, 2), (bears.power, bears.toughness))
        self.assertEqual((-1, 1), (sprites.power, sprites.toughness))

    def test_marsh_viper(self):
        """Whenever MV deals damage to a player, that player gets two poison counters. (>= 10 poison = a loss)"""
        card = self.g.battlefield('marsh-viper')

        for i in range(1, 6):
            self.g.next_turn()
            self.g.combat(card, None)
            print('ZZZ', i, self.gs.score_mgr.poison_counters[1])
            self.assertEqual(i * 2, self.gs.score_mgr.poison_counters[1])

        self.assertTrue(self.gs.is_game_over)

    def test_martyrs_cry(self):
        """Exile all white creatures. For each creature exiled this way, its controller draws a card."""
        self.g.clear_hands()
        card = self.g.hand('martyrs-cry')
        white1 = self.g.battlefield('white-knight')
        white2 = self.g.battlefield('savannah-lions')
        non = self.g.battlefield('crusade')
        opp_white = self.g.battlefield('white-knight', owner=1)

        self.g.cast_and_accept(card, None, card.abilities[0])
        self.assertIn(white1, self.gs.exiles[0])
        self.assertIn(white2, self.gs.exiles[0])
        self.assertIn(non, self.gs.boards[0])
        self.assertIn(opp_white, self.gs.exiles[1])
        self.assertEqual(2, len(self.gs.hands[0]))
        self.assertEqual(1, len(self.gs.hands[1]))

    def test_martyrs_of_korlis(self):
        """As long as MOK is untapped, all damage that would be dealt to you by artifacts is dealt to MOK instead"""
        card = self.g.battlefield('martyrs-of-korlis')  # 1/6
        attacker = self.g.battlefield('colossus-of-sardia', owner=1)  # 9/9

        self.g.next_turn(True)
        card.tap()
        self.g.combat(attacker, None)
        self.assertEqual(11, self.gs.life[0])

        self.g.next_turn()
        card.untap()
        self.g.combat(attacker, None)
        self.assertEqual(11, self.gs.life[0])
        self.assertIn(card, self.g.gy[0])

    def test_maze_of_ith(self):
        """{T}: Untap target attacker. Prevent all combat damage that would be dealt to and  by that creature EOT."""
        card = self.g.battlefield('maze-of-ith')
        aa = card.activated_abilities[0]
        attacker = self.g.battlefield('shivan-dragon', owner=1)

        self.g.next_turn(True)
        self.gs.combat_mgr.create_combat(attacker)
        self.g.activate_ability(aa, attacker)
        self.gs.combat_mgr.handle_damage_step(False)
        self.assertFalse(attacker.is_tapped)
        self.assertEqual(20, self.gs.life[0])

    def test_meekstone(self):
        """Creatures with power 3 or greater don't untap during their controllers' untap steps."""
        card = self.g.battlefield('meekstone')
        bears = self.g.battlefield('grizzly-bears')
        dragon = self.g.battlefield('shivan-dragon', owner=1)
        bears.tap()
        dragon.tap()

        self.g.next_turn(True)
        self.assertTrue(dragon.is_tapped)

        self.g.next_turn(True)
        self.assertFalse(bears.is_tapped)

    def test_merchant_ship(self):
        """Islandhome. Whenever this creature attacks and isn't blocked, you gain 2 life."""
        island = self.g.battlefield('island')
        card = self.g.battlefield('merchant-ship')

        self.g.next_turn()
        self.assertFalse(self.gs.perm_querier.can_attack(card))
        self.g.mana('U', owner=1)
        self.assertTrue(self.gs.perm_querier.can_attack(card))

        self.g.combat(card, None)
        self.assertEqual(22, self.gs.life[0])

        self.gs.pile_mgr.destroy(island)
        self.assertIn(card, self.g.gy[0])

    def test_merfolk_assassin(self):
        """{T}: Destroy target creature with islandwalk."""
        card = self.g.battlefield('merfolk-assassin')
        islandwalker = self.g.battlefield('segovian-leviathan', owner=1)
        self.g.battlefield('grizzly-bears', owner=1)

        # validate targeting
        eff_spec = card.activated_abilities[0].eff_spec
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertEqual([islandwalker], targets)

        self.g.activate_ability(card.activated_abilities[0], islandwalker)
        self.assertIn(islandwalker, self.g.gy[1])

    def test_metamorphosis(self):
        """As an additional cost to cast this spell, sac a creature.
        Add X mana of any one color, X = 1 + sac'ed creature's MV.
        Spend this mana only to cast creature spells. <- This part is at large"""
        card = self.g.hand('metamorphosis')
        self.g.mana('G')
        sac_target = self.g.battlefield('tundra-wolves')  # MV=1

        pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0],
                                   selected_extra_costs=[SacCardCost(selected_card=sac_target)])
        pipeline.advance()
        pipeline.resolve_ability()
        add_mana = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(add_mana)
        self.assertEqual(2, sum(self.gs.mana_pools[0].available_mana.values()))

    def test_mightstone(self):
        """Attacking creatures get +1/+0."""
        card = self.g.hand('mightstone')
        attacker = self.g.battlefield('serra-angel')
        non = self.g.battlefield('serra-angel')

        self.gs.combat_mgr.create_combat(attacker)
        self.g.cast_and_accept(card, None, card.abilities[0])
        self.assertEqual((5, 4), (attacker.power, attacker.toughness))
        self.assertEqual((4, 4), (non.power, non.toughness))

    def test_mijae_djinn(self):
        """Whenever MD attacks, flip a coin. If you lose the flip, remove this creature from combat and tap it."""
        card = self.g.battlefield('mijae-djinn')

        # noinspection unresolved-references
        with patch.object(self.gs, 'randomize_event', return_value='heads'):
            self.gs.combat_mgr.create_combat(card)
            self.gs.event_mgr.emit(AttackEvent(card))
            self.gs.combat_mgr.handle_damage_step(False)
            self.assertEqual(20 - card.power, self.gs.life[1])

        self.g.next_turn()

        # noinspection unresolved-references
        with patch.object(self.gs, 'randomize_event', return_value='tails'):
            self.gs.combat_mgr.create_combat(card)
            self.gs.event_mgr.emit(AttackEvent(card))
            self.gs.combat_mgr.handle_damage_step(False)
            self.assertEqual(20 - card.power, self.gs.life[1])
            self.assertTrue(card.is_tapped)

    def test_millstone(self):
        """{2}, {T}: Target player mills two cards."""
        card = self.g.battlefield('millstone')
        self.g.mana('WW')
        lib_cnt = len(self.gs.pile_mgr.libraries[1])
        self.g.activate_ability(card.activated_abilities[0], 1)
        self.assertEqual(lib_cnt - 2, len(self.gs.pile_mgr.libraries[1]))
        self.assertEqual(2, len(self.g.gy[1]))

    def test_mind_bomb(self):
        """Each player may discard <= 3 cards. MB deals damage to each player = 3 - card count discarded this way."""
        self.gs.pile_mgr.hands[0].clear()
        card = self.g.hand('mind-bomb')
        self.g.cast_and_accept(card, eff_spec=card.abilities[0])

        # Hand card count: [0, 7]
        discard_card = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(discard_card)
        discard_card = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(discard_card)
        finish_discarding = self.gs.pending_choice.get_actions()[-1]
        self.gs.choice_mgr.choose(finish_discarding)

        self.assertEqual(5, len(self.gs.hands[1]))
        self.assertEqual([17, 19], self.gs.life)

    def test_mind_twist(self):
        """Target player discards X cards at random."""
        card = self.g.hand('mind-twist')  # XB
        self.g.mana('BBB')
        hand_len = len(self.gs.hands[1])

        pipe = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[1], x_value=2)
        pipe.advance()
        pipe.resolve_ability()

        self.assertEqual(hand_len - 2, len(self.gs.hands[1]))
        self.assertEqual(2, len(self.g.gy[1]))

    def test_miracle_worker(self):
        """{T}: Destroy target Aura attached to a creature you control."""
        card = self.g.battlefield('miracle-worker')
        aura1 = self.g.battlefield('holy-strength')
        aura2 = self.g.battlefield('weakness', owner=1)
        host = self.g.battlefield('grizzly-bears')
        aura_non = self.g.battlefield('unholy-strength')
        host_non = self.g.battlefield('scryb-sprites', owner=1)
        self.g.attach(aura1, host)
        self.g.attach(aura2, host)
        self.g.attach(aura_non, host_non)

        # validate targeting
        eff_spec = card.activated_abilities[0].eff_spec
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertEqual([aura1, aura2], targets)

        self.g.activate_ability(card.activated_abilities[0], aura2)
        self.assertIn(aura2, self.g.gy[1])

    def test_mirror_universe(self):
        """{T}, Sacrifice this artifact: Exchange life totals with target opponent. Activate only during your upkeep."""
        card = self.g.battlefield('mirror-universe')
        aa = card.activated_abilities[0]
        self.gs.apply_damage(card, 1, 1)  # life = [20, 19]
        self.g.activate_ability(aa)
        self.assertIn(card, self.g.gy[0])
        self.assertEqual([19, 20], self.gs.life)

    def test_mishras_factory(self):
        """{T}: Add {C}.
        {1}: MF becomes a 2/2 Assembly-Worker artifact creature EOT. It's still a land.
        {T}: Target Assembly-Worker creature gets +1/+1 EOT."""
        card = self.g.battlefield('mishras-factory')
        plains = self.g.battlefield('plains')

        # {T}: Add {C}
        self.g.activate_ability(card.activated_abilities[0])
        self.assertEqual(1, self.gs.mana_pools[0].available_mana['C'])

        # {1}: MF becomes a 2/2 Assembly-Worker artifact creature EOT. It's still a land.
        self.g.next_turn()
        self.g.activate_ability(card.activated_abilities[1])
        self.assertIn(card, self.gs.card_filter.creatures().in_play().result())
        self.assertIn(card, self.gs.card_filter.lands().in_play().result())
        self.assertEqual((2, 2), (card.power, card.toughness))
        self.g.next_turn()
        self.assertNotIn(card, self.gs.card_filter.creatures().in_play().result())
        self.assertEqual((0, 0), (card.power, card.toughness))

        # {T}: Target Assembly-Worker creature gets +1/+1 EOT
        self.g.next_turn()
        plains.untap()  # Why isn't this handled by .next_turn()?
        other_mf = self.g.battlefield('mishras-factory')
        self.g.activate_ability(other_mf.activated_abilities[1])
        self.assertEqual((2, 2), (other_mf.power, other_mf.toughness))
        self.g.activate_ability(card.activated_abilities[2], other_mf)
        self.assertEqual((3, 3), (other_mf.power, other_mf.toughness))
        self.g.next_turn()
        self.assertEqual((0, 0), (other_mf.power, other_mf.toughness))

    def test_mishras_workshop(self):
        """{T}: Add {CCC}. Spend this mana only to cast artifact spells."""
        raise NotImplementedError("Restricted Mana Usage")

    def test_moat(self):
        """Creatures without flying can't attack."""
        card = self.g.battlefield('moat')
        flier = self.g.battlefield('serra-angel')
        non_flier = self.g.battlefield('grizzly-bears')

        self.g.next_turn()
        can_attack = self.gs.perm_querier.can_attack
        self.assertFalse(can_attack(flier))
        self.assertTrue(can_attack(non_flier))

    def test_mold_demon(self):
        """When this creature enters, sacrifice it unless you sacrifice two Swamps"""
        card = self.g.card('mold-demon')
        self.g.battlefield('swamp', cnt=9)
        self.g.cast_and_accept(card, None, card.abilities[0])
        swamp_cnt_before = len(self.gs.card_filter.on_player_board(0).swamps().result())
        sac_two_swamps = self.gs.pending_choice.get_actions()[0]
        sac_two_swamps.play()
        swamp_cnt_after = len(self.gs.card_filter.on_player_board(0).swamps().result())
        self.assertEqual(2, swamp_cnt_before - swamp_cnt_after)

    def test_morale(self):
        """Attacking creatures get +1/+1 until end of turn."""
        card = self.g.hand('morale')
        attacker = self.g.battlefield('serra-angel')  # 4/4
        non_attacker = self.g.battlefield('grizzly-bears')  # 2/2

        self.g.cast_and_accept(card, None, card.abilities[0])
        self.gs.combat_mgr.create_combat(attacker)
        self.assertEqual((5, 5), (attacker.power, attacker.toughness))
        self.assertEqual((2, 2), (non_attacker.power, non_attacker.toughness))

        self.g.next_turn()
        self.assertEqual((4, 4), (attacker.power, attacker.toughness))

    def test_mox_emerald(self):
        """{T}: Add {G}."""
        card = self.g.battlefield('mox-emerald')
        self.g.activate_ability(card.activated_abilities[0])
        self.assertEqual(1, self.gs.mana_pools[0].available_mana['G'])

    def test_mox_jet(self):
        """{T}: Add {B}."""
        card = self.g.battlefield('mox-jet')
        self.g.activate_ability(card.activated_abilities[0])
        self.assertEqual(1, self.gs.mana_pools[0].available_mana['B'])

    def test_mox_pearl(self):
        """{T}: Add {W}."""
        card = self.g.battlefield('mox-pearl')
        self.g.activate_ability(card.activated_abilities[0])
        self.assertEqual(1, self.gs.mana_pools[0].available_mana['W'])

    def test_mox_ruby(self):
        """{T}: Add {R}."""
        card = self.g.battlefield('mox-ruby')
        self.g.activate_ability(card.activated_abilities[0])
        self.assertEqual(1, self.gs.mana_pools[0].available_mana['R'])

    def test_mox_sapphire(self):
        """{T}: Add {U}."""
        card = self.g.battlefield('mox-sapphire')
        self.g.activate_ability(card.activated_abilities[0])
        self.assertEqual(1, self.gs.mana_pools[0].available_mana['U'])

    def test_murk_dwellers(self):
        """Whenever this creature attacks and isn't blocked, it gets +2/+0 until end of combat."""
        card = self.g.battlefield('murk-dwellers')
        self.gs.combat_mgr.create_combat(card)
        self.gs.phase_mgr.set_phase(Phase.COMBAT_DAMAGE)
        self.gs.combat_mgr.handle_damage_step(False)
        self.assertEqual((card.props.power + 2, card.props.toughness), (card.power, card.toughness))

        self.g.next_turn()
        self.assertEqual((card.props.power, card.props.toughness), (card.power, card.toughness))

if __name__ == '__main__':
    unittest.main()
