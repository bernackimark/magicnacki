import unittest
from unittest.mock import patch

from models.actions.ability_pipeline import AbilityPipeline
from models.actions.ability_pipeline_support import SelectXAction2
from models.actions.cast import CastPermanentAction, CastWithNoSpellEffect
from models.actions.stack_accept_counter import PassPriority
from models.constants import KW, Zone
from models.cost import SacCardCost, DiscardAtRandomCost, PayLifeCost
from models.game_card.counter_tokens import PLUS_ONE_ZERO, PUPA, STORAGE, WIND, MIRE
from models.events_all import CombatEndEvent, UpkeepEvent, DiscardStepEvent, StateBasedEvent
from models.game_card.modifiers import KWAMod
from models.systems.phase import Phase
from tests.setup_helpers import TestGame


class TestCardsC(unittest.TestCase):
    def setUp(self):
        self.g = TestGame()
        self.gs = self.g.gs

    def test_candelabra_of_tawnos(self):
        """{X}, {T}: Untap X target lands"""
        card = self.g.battlefield('candelabra-of-tawnos')
        aa = card.activated_abilities[0]
        swamp = self.g.battlefield('swamp')
        forest = self.g.battlefield('forest')
        self.assertFalse(aa.eff_spec.target_spec.get_targets(self.gs, card))
        swamp.tap()
        forest.tap()
        self.assertEqual(2, len(aa.eff_spec.target_spec.get_targets(self.gs, card)))

        self.g.battlefield('mountain')
        plains = self.g.battlefield('plains')
        pipeline = AbilityPipeline(0, self.gs, card, aa.eff_spec)
        pipeline.x_value = 2
        pipeline.targets.append(swamp)
        pipeline.targets.append(forest)
        pipeline.advance()
        pipeline.resolve_ability()
        self.assertFalse(swamp.is_tapped)
        self.assertTrue(plains.is_tapped)

        self.g.next_turn()
        self.assertEqual(0, len(aa.eff_spec.target_spec.get_targets(self.gs, card)))

    def test_carrion_ants(self):
        """{1}: This creature gets +1/+1 until end of turn."""
        card = self.g.battlefield('carrion-ants')
        p, t = card.power, card.toughness
        self.g.mana('B')
        self.g.activate_ability(card.activated_abilities[0], card)
        self.assertEqual((p + 1, t + 1), (card.power, card.toughness))

        self.g.next_turn(True)
        self.assertEqual((p, t), (card.power, card.toughness))

    def test_castle(self):
        """Untapped creatures you control get +0/+2."""
        card = self.g.battlefield('castle')
        wolves = self.g.battlefield('tundra-wolves')  # 1/1
        self.assertEqual((1, 3), (wolves.power, wolves.toughness))

        wolves.tap()
        self.assertEqual((1, 1), (wolves.power, wolves.toughness))

        wolves.untap()
        self.assertEqual((1, 3), (wolves.power, wolves.toughness))

        self.gs.pile_mgr.destroy(card)
        self.assertEqual((1, 1), (wolves.power, wolves.toughness))

    def test_cave_people(self):
        """Whenever this creature attacks, it gets +1/-2 until end of turn ..."""
        card = self.g.battlefield('cave-people')  # 1/4

        self.g.next_turn()
        self.gs.combat_mgr.create_combat(card)
        self.gs.phase_mgr.set_phase(Phase.DECLARE_BLOCKERS)
        self.assertEqual(2, card.power)

        self.g.next_turn()
        self.gs.phase_mgr.set_phase(Phase.DECLARE_BLOCKERS)
        self.assertEqual(1, card.power)

    def test_caverns_of_despair(self):
        """No more than two creatures can attack each combat. No more than two creatures can block each combat."""
        self.g.battlefield('caverns-of-despair')
        a1 = self.g.battlefield('scryb-sprites')
        a2 = self.g.battlefield('savannah-lions')
        a3 = self.g.battlefield('tundra-wolves')

        self.g.next_turn()
        self.gs.combat_mgr.create_combat(a1)
        self.assertTrue(self.gs.perm_querier.can_attack(a2))
        self.gs.combat_mgr.create_combat(a2)
        self.assertFalse(self.gs.perm_querier.can_attack(a3))

    def test_celestial_prism(self):
        """{2}, {T}: Add one mana of any color."""
        card = self.g.battlefield('celestial-prism')
        self.g.mana('RR')
        self.g.activate_ability(card.activated_abilities[0], 0)
        self.assertEqual(1, sum(self.gs.mana_pools[0].available_mana.values()))

    def test_chaos_orb(self):
        """{1}, {T}: A roll of 1-4 destroys the target."""
        chaos_orb = self.g.battlefield('chaos-orb')
        target = self.g.battlefield('grizzly-bears', owner=1)

        with patch.object(self.gs, 'randomize_event', return_value=6):
            chaos_orb.abilities[0].effect.resolve(self.gs, chaos_orb, target)
        self.assertNotIn(target, self.g.gy[1])

        with patch.object(self.gs, 'randomize_event', return_value=4):
            chaos_orb.abilities[0].effect.resolve(self.gs, chaos_orb, target)
        self.assertIn(target, self.g.gy[1])

    def test_chain_lightning_last_player_declines_copy(self):
        """CL deals 3 damage to any target. Then that player/target's owner may pay {RR}.
        If the player does, they may copy this spell and may choose a new target for that copy."""
        self.g.mana('RRRR')
        self.g.mana('RRRR', owner=1)
        card = self.g.hand('chain-lightning')

        pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[1])
        pipeline.advance()
        pipeline.resolve_ability()
        self.assertEqual(17, self.gs.life[1])
        self.assertEqual(1, self.gs.action_on_idx)

        pay_and_copy = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(pay_and_copy)
        damage_p0 = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(damage_p0)
        self.assertEqual(17, self.gs.life[0])

        pay_and_copy = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(pay_and_copy)
        damage_p1 = self.gs.pending_choice.get_actions()[1]
        self.gs.choice_mgr.choose(damage_p1)
        self.assertEqual(14, self.gs.life[1])

        decline_pay_and_copy = self.gs.pending_choice.get_actions()[1]
        self.gs.choice_mgr.choose(decline_pay_and_copy)
        self.assertIsNone(self.gs.pending_choice)

    def test_chain_lightning_last_player_cant_pay(self):
        """CL deals 3 damage to any target. Then that player/target's owner may pay {RR}.
        If the player does, they may copy this spell and may choose a new target for that copy."""
        self.g.mana('RRRR')
        card = self.g.hand('chain-lightning')

        pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[1])
        pipeline.advance()
        pipeline.resolve_ability()
        self.assertEqual(17, self.gs.life[1])
        self.assertEqual(1, self.gs.action_on_idx)
        self.assertIsNone(self.gs.pending_choice)

    def test_chains_of_mephistopheles(self):
        """If a player would draw a 2nd card in a turn ... If no cards in hand, mill; else, discard then draw."""
        self.gs.hands[0].clear()
        self.g.battlefield('chains-of-mephistopheles')

        self.g.next_turn()
        island = self.g.library('island')
        self.gs.pile_mgr.draw(0)
        self.g.cast_and_accept(island)

        # hand is empty; mill a card
        swamp = self.g.library('swamp')
        self.gs.pile_mgr.draw(0)
        self.assertIn(swamp, self.g.gy[0])

        # hand is not empty; discard then draw
        self.g.next_turn()
        mountain = self.g.library('mountain')
        _ = self.g.library('plains')
        forest = self.g.library('forest')
        self.gs.pile_mgr.move_card(forest, Zone.HAND, cause='setting_up_the_test', emit_zone_event=False)
        self.gs.pile_mgr.draw(0)  # now forest & plains in hand
        self.gs.pile_mgr.draw(0)  # this attempt to draw mountain should emit to the Listener & create a pending_choice
        discard_forest = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(discard_forest)
        self.assertIn(forest, self.g.gy[0])
        self.assertIn(mountain, self.gs.hands[0])

    def test_channel(self):
        """Until EOT, any time you could activate a mana ability, you may: pay 1 life: add {C}"""
        self.gs.hands[0].clear()
        self.g.mana('GG')
        self.gs.phase_mgr.set_phase(Phase.MAIN)

        card = self.g.hand('channel')
        pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0])
        pipeline.advance()
        pipeline.resolve_ability()
        self.g.resolve_stack()

        self.assertTrue(any(card is em.source for em in self.gs.emblem_mgr.emblems))
        channel_pipe = self.gs.get_available_actions(0)[-1]
        channel_pipe.selected_extra_costs.append(PayLifeCost())
        channel_pipe.advance()
        channel_pipe.resolve_ability()
        self.assertEqual(1, self.gs.mana_pools[0].available_mana['C'])
        self.assertEqual(19, self.gs.life[0], "Where are costs paid in Action.play()?")

    def test_chaoslace(self):
        """Target spell or permanent becomes red. (Its mana symbols remain unchanged.)"""
        card = self.g.hand('chaoslace')
        self.g.mana('R')
        bears = self.g.battlefield('grizzly-bears')
        self.g.cast_and_accept(card, bears, card.abilities[0], add_lots_of_mana=False)
        self.assertIn('R', bears.colors)

        self.g.next_turn()
        self.assertIn('R', bears.colors)
        self.assertIn(bears, self.gs.card_filter.red().in_play().result().copy())

    def test_chromium(self):
        """At your upkeep, sac C unless you pay {WUB}."""
        card = self.g.battlefield('chromium')
        self.g.mana('WUB')
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        pay_upkeep = self.gs.pending_choice.get_actions()[-1]
        self.gs.choice_mgr.choose(pay_upkeep)

        for land in self.gs.card_filter.in_play().lands().result()[:]:
            self.gs.pile_mgr.destroy(land)
        self.g.next_turn()
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertIn(card, self.g.gy[0])

    def test_circle_of_protection_artifacts(self):
        """{2}: The next time an artifact source of your choice would deal damage to you EOT, prevent that damage."""
        card = self.g.battlefield('circle-of-protection-artifacts')
        self.g.mana('WW')
        juggernaut = self.g.battlefield('juggernaut', owner=1)
        self.g.next_turn(True)

        self.gs.combat_mgr.create_combat(juggernaut)
        pipeline = AbilityPipeline(0, self.gs, card, card.activated_abilities[0].eff_spec, targets=[juggernaut])
        pipeline.advance()
        pipeline.resolve_ability()
        self.gs.combat_mgr.handle_damage_step(False)
        self.assertEqual(20, self.gs.life[0])

        self.g.next_turn()
        self.g.combat(juggernaut, None)
        self.assertEqual(15, self.gs.life[0])

    def test_circle_of_protection_black(self):
        """{1}: The next time a black source of your choice would deal damage to you EOT, prevent that damage."""
        card = self.g.battlefield('circle-of-protection-black')
        self.g.mana('B')
        rats = self.g.battlefield('bog-rats', owner=1)  # 1/1

        self.g.next_turn(True)
        self.g.activate_ability(card.activated_abilities[0], rats)
        self.g.combat(rats, None)
        self.assertEqual(20, self.gs.life[0])

    def test_circle_of_protection_blue(self):
        """{1}: The next time a blue source of your choice would deal damage to you EOT, prevent that damage."""
        card = self.g.battlefield('circle-of-protection-blue')
        self.g.mana('U')
        elemental = self.g.battlefield('air-elemental', owner=1)

        self.g.next_turn(True)
        self.g.activate_ability(card.activated_abilities[0], elemental)
        self.g.combat(elemental, None)
        self.assertEqual(20, self.gs.life[0])

    def test_circle_of_protection_green(self):
        """{1}: The next time a green source of your choice would deal damage to you EOT, prevent that damage."""
        card = self.g.battlefield('circle-of-protection-green')
        self.g.mana('G')
        mammoth = self.g.battlefield('war-mammoth', owner=1)  # 3/3
        rats = self.g.battlefield('bog-rats', owner=1)  # 1/1

        eff_spec = card.activated_abilities[0].eff_spec
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertIn(mammoth, targets)
        self.assertNotIn(rats, targets)

        self.g.next_turn(True)
        self.g.activate_ability(card.activated_abilities[0], mammoth)
        self.gs.combat_mgr.create_combat(mammoth)
        self.gs.combat_mgr.create_combat(rats)
        self.gs.combat_mgr.handle_damage_step(False)
        self.assertEqual(19, self.gs.life[0], "Is there something about WM's trample that's allowing the damage?")

    def test_circle_of_protection_red(self):
        """{1}: The next time a red source of your choice would deal damage to you EOT, prevent that damage."""
        card = self.g.battlefield('circle-of-protection-red')
        self.g.mana('R')
        bolt = self.g.hand('lightning-bolt', owner=1)
        self.g.mana('R', owner=1)

        bolt_pipe = AbilityPipeline(1, self.gs, bolt, bolt.abilities[0], targets=[0])
        bolt_pipe.advance()
        card_pipe = AbilityPipeline(0, self.gs, card, card.activated_abilities[0].eff_spec, targets=[bolt])
        card_pipe.advance()
        card_pipe.resolve_ability()
        bolt_pipe.resolve_ability()

        self.assertEqual(20, self.gs.life[0])

    def test_circle_of_protection_white(self):
        """{1}: The next time a white source of your choice would deal damage to you EOT, prevent that damage."""
        card = self.g.battlefield('circle-of-protection-white')
        self.g.mana('W')
        knight = self.g.battlefield('black-knight', owner=1)  # 2/2 Protection From White, First Strike
        wolves = self.g.battlefield('tundra-wolves', owner=1)  # 1/1 First Strike

        eff_spec = card.activated_abilities[0].eff_spec
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertNotIn(knight, targets)
        self.assertIn(wolves, targets)

        self.g.next_turn(True)
        self.g.activate_ability(card.activated_abilities[0], wolves)
        self.gs.combat_mgr.create_combat(knight)
        self.gs.combat_mgr.create_combat(wolves)
        self.gs.combat_mgr.handle_damage_step(True)
        self.assertEqual(18, self.gs.life[0],
                         "This works if the wolves combat happens first. "
                         "I think it's because PreventNextDamageTo expires itself, but it doesn't know that it's not "
                         "active against knight; it's supposed to be active against the wolves only. "
                         "Maybe create PreventNextDamageFromAndTo")

    def test_citanul_druid(self):
        """Whenever an opponent casts an artifact spell, put a +1/+1 counter on this creature."""
        card = self.g.battlefield('citanul-druid')
        p, t = card.power, card.toughness
        self.g.mana('GGG', owner=1)
        sol_ring = self.g.hand('sol-ring', owner=1)
        your_artifact = self.g.hand('ornithopter')
        their_non_artifact = self.g.hand('grizzly-bears', owner=1)

        CastPermanentAction(1, self.gs, sol_ring).play()
        self.assertEqual((p + 1, t + 1), (card.power, card.toughness))

        CastPermanentAction(0, self.gs, your_artifact).play()
        self.assertEqual((p + 1, t + 1), (card.power, card.toughness))

        CastPermanentAction(0, self.gs, their_non_artifact).play()
        self.assertEqual((p + 1, t + 1), (card.power, card.toughness))

    def test_city_in_a_bottle(self):
        """Whenever a nontoken permanent with a name originally printed in Arabian Nights is on battlefield, sac it"""
        an_card = self.g.battlefield('serendib-efreet')
        card = self.g.hand('city-in-a-bottle')
        self.g.cast_and_accept(card, None, card.abilities[2])
        self.gs.event_mgr.emit(StateBasedEvent())
        self.assertNotIn(an_card, self.gs.boards[0])

    def test_city_of_brass(self):
        """Whenever this land becomes tapped, it deals 1 damage to you. {T}: Add one mana of any color."""
        card = self.g.battlefield('city-of-brass')
        self.g.activate_ability(card.activated_abilities[0], 0)
        self.assertEqual(1, sum(self.gs.mana_pools[0].available_mana.values()))
        self.assertEqual(19, self.gs.life[0])

    def test_city_of_shadows(self):
        """{T}, Exile a creature you control: Put a storage counter COS.
        {T}: Add {C} * storage counters on SOC."""
        card = self.g.battlefield('city-of-shadows')
        aa2 = card.activated_abilities[1]
        self.assertFalse(aa2.eff_spec.effect.can_activate(self.gs, card))  # type: ignore

        aa1 = card.activated_abilities[0]
        creature = self.g.battlefield('savannah-lions')
        pipeline = AbilityPipeline(0, self.gs, card, aa1.eff_spec,
                                   selected_extra_costs=[SacCardCost(selected_card=creature)])
        pipeline.advance()
        pipeline.resolve_ability()
        self.assertEqual(1, card.counters.get_count(STORAGE))
        self.assertIn(creature, self.g.gy[0])

        self.g.next_turn()
        self.g.activate_ability(aa2)
        self.assertEqual(1, self.gs.mana_pools[0].available_mana.get('C'))

    def test_clay_statue(self):
        """{2}: Regenerate this creature."""
        card = self.g.battlefield('clay-statue')  # 3/1
        self.g.mana('GG')
        sorcerer = self.g.battlefield('prodigal-sorcerer', owner=1)

        sor_pipe = AbilityPipeline(1, self.gs, sorcerer, sorcerer.activated_abilities[0].eff_spec, targets=[card])
        sor_pipe.advance()
        card_pipe = AbilityPipeline(0, self.gs, card, card.activated_abilities[0].eff_spec)
        card_pipe.advance()  # Regenerate This Creature shouldn't require a target
        card_pipe.resolve_ability()
        sor_pipe.resolve_ability()
        self.assertIn(card, self.gs.boards[0])

    def test_cleanse(self):
        """Destroy all black creatures."""
        card = self.g.hand('cleanse')
        self.g.mana('WWWW')
        knight = self.g.battlefield('black-knight')  # Protection From White; should still be killed
        lions = self.g.battlefield('savannah-lions', owner=1)
        rats = self.g.battlefield('bog-rats', owner=1)

        pipe = AbilityPipeline(0, self.gs, card, card.abilities[0])
        pipe.advance()
        pipe.resolve_ability()

        self.assertIn(knight, self.g.gy[0])
        self.assertNotIn(lions, self.g.gy[1])
        self.assertIn(rats, self.g.gy[1])

    def test_cleansing(self):
        """For each land, destroy that land unless any player pays 1 life."""
        card = self.g.hand('cleansing')
        self.gs.mana_pools[0].add_floating('W', 3)
        mountain = self.g.battlefield('mountain')
        maze = self.g.battlefield('maze-of-ith', owner=1)

        pipe = AbilityPipeline(0, self.gs, card, card.abilities[0])
        pipe.advance()
        pipe.resolve_ability()

        # Mountain: Player 1 is asked to pay 1 to save or decline; they decline
        self.assertEqual(1, self.gs.action_on_idx)
        p1_decline_saving_mountain = self.gs.pending_choice.get_actions()[1]
        self.gs.choice_mgr.choose(p1_decline_saving_mountain)

        # Mountain: Player 1 is asked to pay 1 to save or decline; they pay 1 life to save it
        self.assertEqual(0, self.gs.action_on_idx)
        p0_saves_mountain = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(p0_saves_mountain)
        self.assertIn(mountain, self.gs.boards[0])
        self.assertEqual([19, 20], self.gs.life)

        # Maze: Player 1 declines to save
        self.assertEqual(1, self.gs.action_on_idx)
        p1_decline_saving_maze = self.gs.pending_choice.get_actions()[1]
        self.gs.choice_mgr.choose(p1_decline_saving_maze)

        # Maze: Player 0 declines to save; it is destroyed
        self.assertEqual(0, self.gs.action_on_idx)
        p0_decline_saving_maze = self.gs.pending_choice.get_actions()[1]
        self.gs.choice_mgr.choose(p0_decline_saving_maze)
        self.assertIn(maze, self.g.gy[1])

        self.assertIsNone(self.gs.pending_choice)

    def test_clergy_of_the_holy_nimbus(self):
        """If COTN would be destroyed, regenerate it.
        {1}: COTN can't be regenerated this turn. Only your opponents may activate this ability."""
        card = self.g.battlefield('clergy-of-the-holy-nimbus')
        self.gs.pile_mgr.destroy(card)
        self.assertIn(card, self.gs.boards[0])

        self.gs.pile_mgr.destroy(card, allow_regeneration=False)
        self.assertIn(card, self.g.gy[0])

        card = self.g.battlefield('clergy-of-the-holy-nimbus')
        aa = card.activated_abilities[0]
        self.g.next_turn(True)
        self.g.mana('G', owner=1)
        self.g.activate_ability(aa, card, owner=1)
        self.gs.pile_mgr.destroy(card)
        self.assertIn(card, self.g.gy[0])

    def test_clockwork_avian(self):
        """CA enters with four +1/+0 counters. At combat end, if CA attacked or blocked, remove a +1/+0 counter from it.
        {X}, {T}: Put up to X +1/+0 counters on CA. Can't exceed 4 such counters. Activate only during your upkeep."""
        card = self.g.battlefield('clockwork-avian')
        self.g.resolve_spell(card, card)
        aa = card.activated_abilities[0]
        self.assertEqual(4, card.counters.get_count(PLUS_ONE_ZERO))
        self.g.mana('UUUUUUUU')

        for i in range(1, 3):
            self.g.next_turn()
            self.g.combat(card, None)
            self.assertEqual(4 - i, card.counters.get_count(PLUS_ONE_ZERO))

        self.g.next_turn()
        pipeline = AbilityPipeline(0, self.gs, card, aa.eff_spec)
        pipeline.advance()
        x_options_cnt = len([a for a in self.gs.pending_choice.get_actions() if isinstance(a, SelectXAction2)])
        self.assertEqual(2, x_options_cnt)

    def test_clockwork_beast(self):
        """CA enters with 7 +1/+0 counters. At combat end, if CA attacked or blocked, remove a +1/+0 counter from it.
        {X}, {T}: Put up to X +1/+0 counters on CB. Can't exceed 7 such counters. Activate only during your upkeep."""
        card = self.g.battlefield('clockwork-beast')
        self.g.resolve_spell(card, card)
        aa = card.activated_abilities[0]
        self.assertEqual(7, card.counters.get_count(PLUS_ONE_ZERO))
        self.g.mana('UUUUUUUU')

        for i in range(1, 4):
            self.g.next_turn()
            self.g.combat(card, None)
            self.assertEqual(7 - i, card.counters.get_count(PLUS_ONE_ZERO))

        self.g.next_turn()
        pipeline = AbilityPipeline(0, self.gs, card, aa.eff_spec)
        pipeline.advance()
        x_options_cnt = len([a for a in self.gs.pending_choice.get_actions() if isinstance(a, SelectXAction2)])
        self.assertEqual(3, x_options_cnt, "Should only be able to activate for X=1, 2, or 3, due to counter cap of 7")

    def test_clone(self):
        """You may have this creature enter as a copy of any creature on the battlefield."""

    def test_coal_golem(self):
        """{3}, Sacrifice this creature: Add {RRR}."""
        card = self.g.battlefield('coal-golem')
        self.g.mana('GGG')

        # needing to target the owner for "AddMana" is stupid
        pipe = AbilityPipeline(0, self.gs, card, card.activated_abilities[0].eff_spec, targets=[0],
                               selected_extra_costs=[SacCardCost(selected_card=card)])
        pipe.advance()
        pipe.resolve_ability()
        self.assertIn(card, self.g.gy[0])
        self.assertEqual(3, self.gs.mana_pools[0].available_mana['R'])
        self.assertEqual(0, self.gs.mana_pools[0].available_mana['G'])

    def test_cockatrice(self):
        """Whenever C blocks or becomes blocked by a non-Wall creature, destroy that creature at end of combat."""
        card = self.g.battlefield('cockatrice')  # 2/4
        wall = self.g.battlefield('wall-of-air', owner=1)  # 1/5
        non_wall = self.g.battlefield('shivan-dragon', owner=1)  # 5/5

        self.g.combat(card, wall)
        self.gs.phase_mgr.set_phase(Phase.COMBAT_END)
        self.assertIn(card, self.gs.boards[0])
        self.assertIn(wall, self.gs.boards[1])

        self.g.next_turn()
        com = self.gs.combat_mgr.create_combat(non_wall)
        com.add_blocker(card)
        self.gs.combat_mgr.handle_damage_step(False)
        self.gs.phase_mgr.set_phase(Phase.COMBAT_END)
        self.assertIn(card, self.g.gy[0])
        self.assertIn(non_wall, self.g.gy[1],
                      "Cockatrice Doesn't Seem To Register Its Listener; it's destroyed before it")

    def test_cocoon(self):
        """Enchant creature you control. When this Aura enters, tap host & put 3 pupa counters on C.
        Host doesn't untap during your untap step if C has a pupa counter on it.
        At your upkeep, remove a pupa counter from C.
        If you can't, sac C, put a +1/+1 counter on host & host gains flying."""
        card = self.g.hand('cocoon')
        host = self.g.battlefield('savannah-lions')  # 2/1
        self.g.mana('GGG')
        self.g.cast_and_accept(card, host, card.abilities[0])
        self.assertTrue(host.is_tapped)
        self.assertEqual(3, card.counters.get_count(PUPA))

        for i in range(1, 4):
            self.g.next_turn()
            self.gs.event_mgr.emit(UpkeepEvent(0))
            self.assertEqual(3 - i, card.counters.get_count(PUPA))
            self.assertTrue(host.is_tapped)

        self.g.next_turn()
        self.gs.event_mgr.emit(UpkeepEvent(0))
        self.assertIn(card, self.g.gy[0])
        self.assertEqual(3, host.power)
        self.assertIn(KW.FLYING, host.keyword_abilities)

    def test_colossus_of_sardia(self):
        """COS doesn't untap during your untap step. {9}: Untap this creature. Activate only during your upkeep."""
        card = self.g.battlefield('colossus-of-sardia')
        self.g.mana('G' * 9)
        card.tap()

        self.g.next_turn()
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        pay_to_untap = self.gs.pending_choice.get_actions()[1]
        self.gs.choice_mgr.choose(pay_to_untap)
        self.assertFalse(card.is_tapped)

        card.tap()
        self.g.next_turn()
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        leave_tapped = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(leave_tapped)
        self.assertTrue(card.is_tapped)
        self.assertIsNone(self.gs.pending_choice)

    def test_concordant_crossroads(self):
        """All creatures have haste"""
        creature = self.g.battlefield('merfolk-of-the-pearl-trident')
        self.assertFalse(self.gs.perm_querier.can_attack(creature))
        self.g.battlefield('concordant-crossroads')
        self.assertTrue(self.gs.perm_querier.can_attack(creature))

    def test_consecrate_land(self):
        """Host has indestructible and can't be enchanted by other Auras"""
        card = self.g.hand('consecrate-land')
        host = self.g.battlefield('island')
        unprotected_land = self.g.battlefield('swamp')
        self.g.mana('W')

        ap = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[host])
        ap.advance()
        ap.resolve_ability()

        phantasmal_terrain = self.g.card('phantasmal-terrain')
        targets = phantasmal_terrain.abilities[0].target_spec.get_targets(self.gs, phantasmal_terrain)
        self.assertIn(unprotected_land, targets)
        self.assertNotIn(host, targets)

        stone_rain = self.g.card('stone-rain')
        stone_rain.abilities[0].effect.resolve(self.gs, stone_rain, host)
        self.assertNotIn(host, self.g.gy[0])

        stone_rain.abilities[0].effect.resolve(self.gs, stone_rain, unprotected_land)
        self.assertIn(unprotected_land, self.g.gy[0])

    def test_conservator(self):
        """{3}, {T}: Prevent the next 2 damage that would be dealt to you this turn."""
        card = self.g.battlefield('conservator')
        self.g.mana('WWW')
        bolt = self.g.hand('lightning-bolt', owner=1)
        self.g.mana('R', owner=1)

        bolt_pipe = AbilityPipeline(1, self.gs, bolt, bolt.abilities[0], targets=[0])
        bolt_pipe.advance()
        card_pipe = AbilityPipeline(0, self.gs, card, card.activated_abilities[0].eff_spec)
        card_pipe.advance()
        card_pipe.resolve_ability()
        bolt_pipe.resolve_ability()

        self.assertEqual(19, self.gs.life[0])

    def test_control_magic(self):
        """Enchant creature You control enchanted creature."""
        card = self.g.hand('control-magic')
        self.g.mana('UUUU')
        host = self.g.battlefield('savannah-lions', owner=1)

        pipe = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[host])
        pipe.advance()
        pipe.resolve_ability()
        self.assertEqual(0, host.owner_id)

        self.gs.pile_mgr.destroy(card)
        self.assertEqual(1, host.owner_id)

    def test_conversion(self):
        """At the beginning of your upkeep, sacrifice this enchantment unless you pay {WW}. All Mountains are Plains."""
        mountain = self.g.battlefield('mountain', owner=1)
        self.g.battlefield('conversion')
        self.assertEqual(['W'], mountain.mana_produced)
        self.assertEqual(1, self.gs.mana_pools[1].available_mana['W'],
                         "Available mana doesn't yet consider '.mana_produced; "
                         "only basic land mapping + floating mana")
        self.assertEqual(0, self.gs.mana_pools[1].available_mana['R'])

        self.g.next_turn()
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)  # No mana to pay upkeep cost; conversion is sac'ed
        self.assertEqual(0, self.gs.mana_pools[1].available_mana['W'])
        self.assertEqual(1, self.gs.mana_pools[1].available_mana['R'])

    def test_copper_tablet(self):
        """At the beginning of each player's upkeep, this artifact deals 1 damage to that player."""
        self.g.battlefield('copper-tablet')
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual([19, 20], self.gs.life)

        self.g.next_turn(True)
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual([19, 19], self.gs.life)

    def test_copy_artifact(self):
        """You may have CA enter as a copy of any artifact on the battlefield,
        except it's an enchantment in addition to its other types."""

    def test_coral_helm(self):
        """{3}, Discard a card at random: Target creature gets +2/+2 until end of turn."""
        card = self.g.battlefield('coral-helm')
        target = self.g.battlefield('tundra-wolves')  # 1/1
        self.g.mana('WWW')

        pipe = AbilityPipeline(0, self.gs, card, card.activated_abilities[0].eff_spec,
                               selected_extra_costs=[DiscardAtRandomCost()], targets=[target])
        pipe.advance()
        pipe.resolve_ability()
        self.assertEqual((3, 3), (target.power, target.toughness))

    def test_cosmic_horror(self):
        """At your upkeep, destroy CH unless you pay {3BBB}. If CH is destroyed this way, it deals 7 damage to you."""
        card = self.g.battlefield('cosmic-horror')
        self.g.mana('B' * 6)
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        pay_upkeep = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(pay_upkeep)

        self.g.next_turn()
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        destroy_ch = self.gs.pending_choice.get_actions()[-1]
        self.gs.choice_mgr.choose(destroy_ch)
        self.assertEqual(13, self.gs.life[0])
        self.assertIsNone(self.gs.pending_choice)

    def test_counterspell(self):
        """Counter target spell."""
        card = self.g.hand('counterspell')
        self.g.mana('UU')
        ring = self.g.hand('sol-ring', owner=1)
        self.g.mana('RR', owner=1)

        # push spell onto stack
        CastWithNoSpellEffect(1, self.gs, ring).play()

        # validate the spell can be targeted
        eff_spec = card.abilities[0]
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertIn(ring, [spell.source for spell in targets])  # type: ignore

        # push counterspell (countering sol-ring) onto the stack
        card_pipe = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[targets[0]])
        card_pipe.advance()

        # resolve the stack & validate sol-ring was countered
        self.g.resolve_stack()
        self.assertIn(ring, self.g.gy[1])

    def test_crevasse(self):
        """Creatures with mountainwalk can be blocked as though they didn't have mountainwalk."""
        card = self.g.battlefield('crevasse')
        self.g.mana('R')
        attacker = self.g.battlefield('savannah-lions')  # 2/1
        attacker.modifiers.append(KWAMod(s=attacker, item=KW.MOUNTAINWALK))
        blocker = self.g.battlefield('monss-goblin-raiders')

        self.g.next_turn(True)
        self.assertTrue(self.gs.perm_querier.can_block(blocker, attacker))

        self.gs.pile_mgr.destroy(card)
        self.assertFalse(self.gs.perm_querier.can_block(blocker, attacker))

    def test_creature_bond(self):
        """When host dies, this Aura deals damage equal to that creature's toughness to the creature's controller."""
        # TODO: By the time CreatureBond.on_event() is called, the source.host is None;
        #  I'm guessing the aura is detached already
        card = self.g.hand('creature-bond', owner=1)
        host = self.g.battlefield('merfolk-of-the-pearl-trident')  # 1/1
        pipe = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[host])
        pipe.advance()
        pipe.resolve_ability()
        self.gs.pile_mgr.destroy(host)
        self.assertEqual(self.gs.life[0], 19)

    def test_crimson_manticore(self):
        """Flying {R}, {T}: This creature deals 1 damage to target attacking or blocking creature."""
        card = self.g.battlefield('crimson-manticore')
        self.g.mana('R')
        raiders = self.g.battlefield('monss-goblin-raiders')  # 1/1
        bears = self.g.battlefield('grizzly-bears', owner=1)  # 2/2

        self.g.next_turn(True)
        self.g.combat(bears, raiders)
        self.g.activate_ability(card.activated_abilities[0], bears)
        self.assertIn(bears, self.g.gy[1])

        # test negative condition; cannot target a non-combatant
        self.g.next_turn()
        non_combatant = self.g.battlefield('serra-angel')
        eff_spec = card.activated_abilities[0].eff_spec
        self.assertNotIn(non_combatant, eff_spec.target_spec.get_targets(self.gs, card, eff_spec))

    def test_crumble(self):
        """Destroy target artifact. It can't be regenerated. That artifact's controller gains life = its MV."""
        card = self.g.card('crumble')
        target = self.g.battlefield('colossus-of-sardia', owner=1)  # MV = 9
        self.g.cast_and_accept(card, target, card.abilities[0])
        self.assertEqual(29, self.gs.life[1])

    def test_crusade(self):
        """White creatures get +1/+1."""
        wolves = self.g.battlefield('tundra-wolves')  # 1/1
        card = self.g.battlefield('crusade')
        their_wolves = self.g.battlefield('tundra-wolves', owner=1)
        bears = self.g.battlefield('grizzly-bears')  # 2/2 non-white

        self.assertEqual(2, wolves.power)
        self.assertEqual(2, their_wolves.power)
        self.assertEqual(2, bears.power)

        self.gs.pile_mgr.destroy(card)
        self.assertEqual(1, wolves.power)
        self.assertEqual(1, their_wolves.power)
        self.assertEqual(2, bears.power)

    def test_crystal_rod(self):
        """Whenever a player casts a blue spell, you may pay {1}. If you do, you gain 1 life."""
        self.g.battlefield('crystal-rod')
        random_target = self.g.battlefield('merfolk-of-the-pearl-trident')
        unsummon = self.g.hand('unsummon', owner=1)

        self.g.cast_and_accept(unsummon, random_target, unsummon.abilities[0], 1)
        self.assertIsNone(self.gs.pending_choice)  # no mana to pay {1}

        self.g.mana('R')
        ancestral = self.g.hand('ancestral-recall', owner=1)
        self.g.cast_and_accept(ancestral, 1, ancestral.abilities[0], 1)
        pay_1_for_1 = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(pay_1_for_1)
        self.assertEqual([21, 20], self.gs.life)
        self.assertEqual(0, self.gs.mana_pools[0].available_mana['R'])

    def test_cuombajj_witches(self):
        """{T}: CW deals 1 damage to any target and 1 damage to any target of an opponent's choice."""
        card = self.g.battlefield('cuombajj-witches')
        aa = card.activated_abilities[0]
        target = self.g.battlefield('savannah-lions', owner=1)
        self.g.activate_ability(aa, target)
        self.assertIn(target, self.g.gy[1])
        deal_1_damage_to_play_0 = self.gs.pending_choice.get_actions()[1]
        deal_1_damage_to_play_0.play()
        self.assertEqual(19, self.gs.life[0])

    def test_curse_artifact(self):
        """At host controller's upkeep, deal 2 damage to that player unless they sacrifice that artifact"""
        card = self.g.hand('curse-artifact')
        self.g.mana('BBBB')
        target = self.g.battlefield('sol-ring', owner=1)

        pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[target])
        pipeline.advance()
        pipeline.resolve_ability()

        self.g.next_turn(True)
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        take_2_damage = self.gs.pending_choice.get_actions()[0]
        take_2_damage.play()
        self.assertEqual(18, self.gs.life[1])

    def test_cursed_land(self):
        """At host's upkeep, this Aura deals 1 damage to that player."""
        card = self.g.hand('cursed-land')
        self.g.mana('BBBB')
        host = self.g.battlefield('taiga', owner=1)
        pipe = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[host])
        pipe.advance()
        pipe.resolve_ability()

        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual([20, 20], self.gs.life)

        self.g.next_turn(True)
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual([20, 19], self.gs.life)

    def test_cursed_rack(self):
        """Opponent's maximum hand size is four [at their discard phase]"""
        self.g.battlefield('cursed-rack')
        opp_hand = self.gs.hands[1]
        opp_hand.pop()
        self.assertTrue(len(opp_hand) == 6)
        self.g.next_turn(True)
        self.gs.event_mgr.emit(DiscardStepEvent(1))
        self.assertEqual(15, len(self.gs.pending_choice.get_actions()))  # 6 card hand x 2 selections = 15 combos

    def test_cyclone(self):
        """At your upkeep, add a wind counter, then pay {G} for each wind counter on it or sac.
        If you pay, Cyclone deals damage = its wind counters to each creature and each player."""
        card = self.g.battlefield('cyclone')
        forest = self.g.battlefield('forest')
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual(1, card.counters.get_count(WIND))

        pay_g_to_deal_damage = self.gs.pending_choice.get_actions()[0]
        pay_g_to_deal_damage.play()
        self.assertEqual(19, self.gs.life[0])

        self.g.next_turn()
        self.gs.pile_mgr.destroy(forest)
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertIn(card, self.g.gy[0])

    def test_cyclopean_mummy(self):
        """When this creature dies, exile it."""
        card = self.g.battlefield('cyclopean-mummy')
        self.gs.pile_mgr.destroy(card)
        self.assertIn(card, self.gs.exiles[0])

    def test_cyclopean_tomb(self):
        """Put a mire counter on target non-Swamp land; it's a Swamp for as long as it has a mire counter on it ...
        When CT is put into a graveyard from the battlefield: At of each of your upkeeps for the rest of the game,
        remove all mire counters from a land that this card placed a mire counter on"""
        card = self.g.battlefield('cyclopean-tomb')
        aa = card.activated_abilities[0]
        self.g.mana('BBBB')
        t1 = self.g.battlefield('maze-of-ith', owner=1)
        t2 = self.g.battlefield('island', owner=1)

        self.g.activate_ability(aa, t1)
        self.g.activate_ability(aa, t2)
        self.assertTrue(t1.counters.get_count(MIRE))
        self.assertTrue(t2.counters.get_count(MIRE))

        self.gs.pile_mgr.destroy(card)
        self.assertTrue(self.g.card_has_a_registered_listener(card))

        self.g.next_turn()
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        remove_mires_from_one_land = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(remove_mires_from_one_land)
        self.assertEqual(1, t1.counters.get_count(MIRE) + t2.counters.get_count(MIRE))

        self.g.next_turn()
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        remove_mires_from_one_land = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(remove_mires_from_one_land)
        self.assertEqual(0, t1.counters.get_count(MIRE) + t2.counters.get_count(MIRE))

        self.g.next_turn()
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertFalse(self.g.card_has_a_registered_listener(card))


if __name__ == '__main__':
    unittest.main()
