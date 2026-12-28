import unittest

from models.actions.ability_pipeline import AbilityPipeline
from models.actions.ability_pipeline_support import SelectXAction2
from models.actions.advance_phase import PassTheTurn
from models.constants import KW
from models.cost import SacCardCost
from models.game_card.counter_tokens import PLUS_ONE
from models.systems.phase import Phase
from tests.setup_helpers import TestGame

class TestCardsP(unittest.TestCase):
    def setUp(self):
        self.g = TestGame()
        self.gs = self.g.gs

    def test_palladia_mors(self):
        """Flying, trample At the beginning of your upkeep, sacrifice Palladia-Mors unless you pay {RGW}."""
        card = self.g.battlefield('palladia-mors')
        mountain = self.g.battlefield('mountain')
        self.g.battlefield('forest')
        self.g.battlefield('plains')

        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        pay_rgw = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(pay_rgw)
        self.assertIsNone(self.gs.pending_choice)

        self.g.next_turn()
        self.gs.pile_mgr.destroy(mountain)
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertIn(card, self.g.gy[0])  # not enough mana to pay its upkeep

    def test_paralyze(self):
        """When this Aura enters, tap host. Host doesn't untap during its untap step.
        At host's upkeep, that player may pay {4} to untap host."""
        card = self.g.battlefield('paralyze')
        host = self.g.battlefield('grizzly-bears', owner=1)
        self.g.mana('B')
        self.g.attach(card, host)
        card.abilities[2].effect.resolve(self.gs, card, host)
        self.assertTrue(host.is_tapped)

        self.g.mana('GGGG', owner=1)
        PassTheTurn(0, self.gs).play()
        self.assertTrue(host.is_tapped)
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertTrue(any(a.description.startswith('Leave ') for a in self.gs.pending_choice.get_actions()))

    def test_part_water(self):
        """[casting cost XXU] X target creatures gain islandwalk until end of turn."""
        card = self.g.hand('part-water')
        c_1 = self.g.battlefield('savannah-lions')
        self.g.battlefield('serendib-efreet')
        self.g.mana('UU')

        pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0], x_value=1)
        self.assertFalse(pipeline.can_begin())

        self.g.mana('U')
        self.assertTrue(pipeline.can_begin())

        self.g.next_turn()
        pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0])
        pipeline.targets.append(c_1)
        pipeline.advance()
        pipeline.resolve_ability()
        self.assertIn(KW.ISLANDWALK, c_1.keyword_abilities)

    def test_pavel_maliki(self):
        """{BR}: Pavel Maliki gets +1/+0 until end of turn."""
        card = self.g.battlefield('pavel-maliki')
        self.g.mana('BBRR')
        self.g.activate_ability(card.activated_abilities[0])
        self.g.activate_ability(card.activated_abilities[0])
        self.assertEqual((card.props.power + 2, card.props.toughness), (card.power, card.toughness))

        self.g.next_turn(True)
        self.assertEqual((card.props.power, card.props.toughness), (card.power, card.toughness))

    def test_pendelhaven(self):
        """{T}: Add {G}. {T}: Target 1/1 creature gets +1/+2 until end of turn."""
        card = self.g.battlefield('pendelhaven')
        aa = card.activated_abilities[1]
        illegal_target = self.g.battlefield('giant-spider')  # 2/4
        self.assertNotIn(illegal_target, aa.eff_spec.target_spec.get_targets(self.gs, card))

        legal_target = self.g.battlefield('merfolk-of-the-pearl-trident')  # 1/1
        self.g.activate_ability(aa, legal_target)
        self.assertEqual((2, 3), (legal_target.power, legal_target.toughness))

    def test_people_of_the_woods(self):
        """People of the Woods's toughness is equal to the number of Forests you control."""
        f1 = self.g.battlefield('forest')
        f2 = self.g.battlefield('forest')
        card = self.g.battlefield('people-of-the-woods')
        self.assertEqual(2, card.toughness)

        self.gs.pile_mgr.destroy(f1)
        self.assertEqual(1, card.toughness)

        self.gs.pile_mgr.destroy(f2)
        self.assertIn(card, self.g.gy[0])

    def test_personal_incarnation(self):
        """{0}: The next 1 damage that would be dealt to PI this turn is dealt to its owner instead.
        When PA dies, its owner loses half their life, rounded up."""
        card = self.g.battlefield('personal-incarnation')  # 6/6
        aa = card.activated_abilities[0]
        self.g.activate_ability(aa, card)
        self.g.activate_ability(aa, card)

        bolt = self.g.hand('lightning-bolt', owner=1)
        self.g.mana('R', owner=1)
        pipeline = AbilityPipeline(1, self.gs, bolt, bolt.abilities[0])
        pipeline.targets.append(card)
        pipeline.advance()
        pipeline.resolve_ability()
        self.assertEqual(1, card.damage_received_this_turn)
        self.assertEqual(18, self.gs.life[0])

    def test_pestilence(self):
        """At end step, if no creatures are on the battlefield, sac P.
        {B}: This enchantment deals 1 damage to each creature and each player."""
        card = self.g.battlefield('pestilence')
        wolves = self.g.battlefield('tundra-wolves', owner=1)  # 1/1
        bears = self.g.battlefield('grizzly-bears', owner=1)  # 2/2
        spears = self.g.battlefield('wall-of-spears', owner=1)  # 2/3
        self.g.mana('BBB')
        aa = card.activated_abilities[0]

        self.g.activate_ability(aa)
        self.assertEqual([wolves], self.g.gy[1])
        self.assertEqual([19, 19], self.gs.life)

        self.g.activate_ability(aa)
        self.assertEqual([wolves, bears], self.g.gy[1])
        self.assertEqual([18, 18], self.gs.life)

        self.g.activate_ability(aa)
        self.assertEqual([wolves, bears, spears], self.g.gy[1])
        self.assertEqual([17, 17], self.gs.life)

        self.gs.phase_mgr.set_phase(Phase.END_STEP)
        self.assertIn(card, self.g.gy[0])

    def test_petra_sphinx(self):
        """{T}: Target player chooses a card name, then reveals the top card of their library.
        If that card has the chosen name, put it into their hand. If it doesn't, put it into their graveyard."""
        self.gs.pile_mgr.libraries[0].clear()
        card = self.g.battlefield('petra-sphinx')
        aa = card.activated_abilities[0]

        swamp = self.g.library('swamp')
        island = self.g.library('island')
        self.g.activate_ability(aa, 0)
        name_swamp = self.gs.pending_choice.get_actions()[1]
        self.gs.choice_mgr.choose(name_swamp)
        self.assertIn(island, self.g.gy[0])

        card.untap()
        self.g.activate_ability(aa, 0)
        name_swamp = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(name_swamp)
        self.assertIn(swamp, self.gs.hands[0])

    def test_phantasmal_forces(self):
        """Flying At the beginning of your upkeep, sacrifice this creature unless you pay {U}."""
        card = self.g.battlefield('phantasmal-forces')
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertIn(card, self.g.gy[0])

    def test_phantasmal_terrain(self):
        """As this Aura enters, choose a basic land type. Host is the chosen type."""
        card = self.g.hand('phantasmal-terrain')
        target = self.g.battlefield('mountain', owner=1)
        self.g.cast_and_accept(card, target, card.abilities[0])
        convert_to_swamp = self.gs.pending_choice.get_actions()[4]
        convert_to_swamp.play()
        self.assertIn(target, self.gs.card_filter.on_player_board(1).swamps().result())

    def test_phyrexian_gremlins(self):
        """... {T}: Tap target artifact.
        It doesn't untap during its controller's untap step so long as PG remains tapped."""
        card = self.g.battlefield('phyrexian-gremlins')
        aa = card.activated_abilities[0]
        target = self.g.battlefield('sol-ring', owner=1)
        self.g.activate_ability(aa, target)
        self.assertTrue(target.is_tapped)

        self.g.next_turn(True)
        self.assertTrue(target.is_tapped)
        card.untap()

        self.g.next_turn()
        self.assertFalse(target.is_tapped)

    def test_piety(self):
        """Blocking creatures get +0/+3 until end of turn."""
        card = self.g.hand('piety')
        attacker = self.g.battlefield('grizzly-bears')
        blocker = self.g.battlefield('merfolk-of-the-pearl-trident', owner=1)

        self.g.cast_and_accept(card, None, card.abilities[0])
        self.g.combat(attacker, blocker)
        self.assertEqual((1, 4), (blocker.power, blocker.toughness))
        self.assertEqual(2, blocker.damage_received_this_turn)
        self.assertIn(blocker, self.gs.boards[1])

    def test_pirate_ship(self):
        """Islandhome. {T}: This creature deals 1 damage to any target."""
        island = self.g.battlefield('island')
        card = self.g.battlefield('pirate-ship')
        opp_island = self.g.battlefield('island', owner=1)

        self.g.next_turn()
        self.assertTrue(self.gs.perm_querier.can_attack(card))
        self.gs.pile_mgr.destroy(opp_island)
        self.assertFalse(self.gs.perm_querier.can_attack(card))

        self.g.activate_ability(card.activated_abilities[0], 1)
        self.assertEqual([20, 19], self.gs.life)

        self.gs.pile_mgr.destroy(island)
        self.assertIn(card, self.g.gy[0])

    def test_pit_scorpion(self):
        """Whenever PS deals damage to a player, that player gets a poison counter. (>= 10 poison counters is a loss)"""
        card = self.g.battlefield('pit-scorpion')
        for i in range(1, 11):
            self.g.next_turn()
            self.assertFalse(self.gs.is_game_over)
            self.g.combat(card, None)
            self.assertEqual(i, self.gs.score_mgr.poison_counters[1])
        self.assertTrue(self.gs.is_game_over)

    def test_pixie_queen(self):
        """Flying {GGG}, {T}: Target creature gains flying until end of turn."""
        card = self.g.battlefield('pixie-queen')
        target = self.g.battlefield('savannah-lions')
        self.g.mana('GGG')

        self.g.activate_ability(card.activated_abilities[0], target)
        self.assertIn(KW.FLYING, target.keyword_abilities)

        self.g.next_turn()
        self.assertNotIn(KW.FLYING, target.keyword_abilities)

    def test_plague_rats(self):
        """PR's power and toughness are each equal to the number of creatures named Plague Rats on the battlefield."""
        card = self.g.battlefield('plague-rats')
        self.assertEqual((1, 1), (card.power, card.toughness))

        opp_rats = self.g.battlefield('plague-rats', owner=1)
        self.assertEqual((2, 2), (card.power, card.toughness))
        self.assertEqual((2, 2), (opp_rats.power, opp_rats.toughness))

    def test_planar_gate(self):
        """Creature spells you cast cost {2} less to cast."""
        card = self.g.battlefield('planar-gate')
        angel = self.g.hand('serra-angel')  # 3WW
        self.g.mana('WWW')

        self.assertTrue(self.gs.perm_querier.can_cast(angel, 0))
        self.gs.pile_mgr.destroy(card)
        self.assertFalse(self.gs.perm_querier.can_cast(angel, 0))

    def test_plateau(self):
        """u003ciu003e({T}: Add {R} or {W}.)u003c/iu003e"""
        card = self.g.battlefield('plateau')

        self.g.activate_ability(card.activated_abilities[0])
        self.assertEqual(1, self.gs.mana_pools[0].available_mana['R'])

        self.g.activate_ability(card.activated_abilities[1])
        self.assertEqual(1, self.gs.mana_pools[0].available_mana['W'])

    def test_power_artifact(self):
        """Host's activated abilities cost {2} less to activate. This effect can't reduce that cost to < one mana"""

        raise NotImplementedError("AbilityPipeline.ability_cost only considers casting not acitvation")

        card = self.g.hand('power-artifact')
        i1 = self.g.battlefield('island')
        self.g.battlefield('island')
        host = self.g.battlefield('rakalite')  # {2}: Prevent next damage to a target
        self.g.cast_and_accept(card, host, card.abilities[0], add_lots_of_mana=False)

        self.g.next_turn()
        self.gs.pile_mgr.destroy(i1)
        self.assertEqual(1, self.gs.mana_pools[0].available_mana['U'])

        pipe = AbilityPipeline(0, self.gs, host, host.activated_abilities[0].eff_spec, targets=[0])
        self.assertTrue(pipe.can_begin())

        self.gs.pile_mgr.destroy(card)
        self.assertFalse(pipe.can_begin())

    def test_power_leak(self):
        """At host's upkeep, PL deals 2 damage to host owner. Host may pay X mana to prevent X of that damage."""
        card = self.g.battlefield('power-leak')
        host = self.g.battlefield('grizzly-bears')
        self.g.mana('GG')
        self.g.attach(card, host)
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual(3, len([a for a in self.gs.pending_choice.get_actions()
                                 if a.description.startswith('Pay ')]))

    def test_power_sink_1_controller_pays_path(self):
        """Counter target spell unless its controller pays {X}.
        If opponent doesn't, they tap all lands with mana abilities they control and lose all unspent mana."""
        card = self.g.hand('power-sink')  # casting_cost = XU
        self.g.mana('UUU')
        bolt = self.g.hand('lightning-bolt', owner=1)
        self.g.mana('RRR', owner=1)

        bolt_pipeline = AbilityPipeline(1, self.gs, bolt, bolt.abilities[0], targets=[0])
        bolt_pipeline.advance()
        bolt_stack_action = next(a for a in self.gs.action_stack.actions)
        card_pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[bolt_stack_action])
        x_action = SelectXAction2(0, self.gs, card_pipeline, 2)
        x_action.play()
        card_pipeline.advance()
        card_pipeline.resolve_ability()
        pay_mana_to_prevent_counter = self.gs.pending_choice.get_actions()[0]
        pay_mana_to_prevent_counter.play()
        bolt_stack_action.play()
        self.assertEqual(17, self.gs.life[0])

    def test_power_sink_2_spell_countered_path(self):
        """Counter target spell unless its controller pays {X}.
        If opponent doesn't, they tap all lands with mana abilities they control and lose all unspent mana."""
        card = self.g.hand('power-sink')  # casting_cost = XU
        self.g.mana('UUU')
        bolt = self.g.hand('lightning-bolt', owner=1)
        self.g.mana('RRR', owner=1)
        land_w_mana_ability = self.g.battlefield('hammerheim', owner=1)
        land_w_no_mana_ability = self.g.battlefield('maze-of-ith', owner=1)

        bolt_pipeline = AbilityPipeline(1, self.gs, bolt, bolt.abilities[0], targets=[0])
        bolt_pipeline.advance()
        bolt_stack_action = next(a for a in self.gs.action_stack.actions)
        card_pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[bolt_stack_action])
        x_action = SelectXAction2(0, self.gs, card_pipeline, 2)
        x_action.play()
        card_pipeline.advance()
        card_pipeline.resolve_ability()
        bolt_countered_tap_all_mana_lands = self.gs.pending_choice.get_actions()[1]
        self.gs.choice_mgr.choose(bolt_countered_tap_all_mana_lands)
        self.assertEqual(20, self.gs.life[0])
        self.assertTrue(land_w_mana_ability.is_tapped)
        self.assertFalse(land_w_no_mana_ability.is_tapped)

    def test_power_surge(self):
        """At each player's upkeep, PS deals X damage to that player;
        X = untapped land count they controlled at the beginning of this turn."""

        raise ValueError("Need to store the count on untapped lands at turn begin; a listener that adds info to card?")

        self.g.battlefield('power-surge')
        l1 = self.g.battlefield('island')
        self.g.battlefield('maze-of-ith')
        self.g.battlefield('taiga', owner=1)
        self.g.battlefield('mountain', owner=1)

        l1.tap()
        self.g.next_turn()
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual([19, 20], self.gs.life)

        self.g.next_turn(True)
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual([19, 18], self.gs.life)

    def test_powerleech(self):
        """Whenever an opp's artifact becomes tapped or an opponent activates an artifact's ability without {T}
        in its activation cost, you gain 1 life."""
        self.g.battlefield('powerleech')
        tapping_artifact = self.g.battlefield('sol-ring', owner=1)
        no_tap_artifact = self.g.battlefield('book-of-rass', owner=1)
        aa = no_tap_artifact.activated_abilities[0]
        not_an_artifact = self.g.battlefield('llanowar-elves', owner=1)
        self.g.mana('GGGGGGG', owner=1)
        self.g.next_turn()

        tapping_artifact.tap()
        self.assertEqual(21, self.gs.life[0])

        self.g.activate_ability(aa, owner=1)
        self.assertEqual(22, self.gs.life[0])

        not_an_artifact.tap()
        self.assertEqual(22, self.gs.life[0])

    def test_pradesh_gypsies(self):
        """{1G}, {T}: Target creature gets -2/-0 until end of turn."""
        card = self.g.battlefield('pradesh-gypsies')
        self.g.mana('GG')
        target = self.g.battlefield('merfolk-of-the-pearl-trident')

        self.g.activate_ability(card.activated_abilities[0], target)
        self.assertEqual((-1, 1), (target.power, target.toughness))

        self.g.next_turn()
        self.assertEqual((1, 1), (target.power, target.toughness))

    def test_preacher(self):
        """You may choose not to untap this creature during your untap step.
        {T}: For as long as P remains tapped, gain control of target creature of an opponent's choice they control."""
        card = self.g.battlefield('preacher')
        target = self.g.battlefield('grizzly-bears', owner=1)

        self.g.activate_ability(card.activated_abilities[0], target)
        self.assertEqual(0, target.owner_id)

        self.g.next_turn()
        leave_tapped = self.gs.pending_choice.get_actions()[1]
        self.gs.choice_mgr.choose(leave_tapped)
        self.assertTrue(card.is_tapped)
        self.assertEqual(0, target.owner_id)
        self.assertIsNone(self.gs.pending_choice)

        self.g.next_turn()
        untap = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(untap)
        self.assertFalse(card.is_tapped)
        self.assertEqual(1, target.owner_id)
        self.assertIsNone(self.gs.pending_choice)

    def test_presence_of_the_master(self):
        """Whenever a player casts an enchantment spell, counter it"""
        self.g.battlefield('presence-of-the-master')
        enchantment = self.g.hand('crusade', owner=1)
        self.g.mana('WW')
        ap = AbilityPipeline(1, self.gs, enchantment, enchantment.abilities[0])
        ap.advance()
        self.assertIn(enchantment, self.g.gy[1])

    def test_priest_of_yawgmoth(self):
        """{T}, Sacrifice an artifact: Add an amount of {B} equal to the sacrificed artifact's mana value."""
        card = self.g.battlefield('priest-of-yawgmoth')
        sac = self.g.battlefield('ornithopter')  # mv=0

        pipe = AbilityPipeline(0, self.gs, card, card.activated_abilities[0].eff_spec,
                               selected_extra_costs=[SacCardCost(selected_card=sac)])
        pipe.advance()
        pipe.resolve_ability()
        self.assertIn(sac, self.g.gy[0])
        self.assertEqual(0, self.gs.mana_pools[0].available_mana['B'])

        sac2 = self.g.battlefield('colossus-of-sardia')  # mv=9
        self.g.next_turn()

        pipe = AbilityPipeline(0, self.gs, card, card.activated_abilities[0].eff_spec,
                               selected_extra_costs=[SacCardCost(selected_card=sac2)])
        pipe.advance()
        pipe.resolve_ability()
        self.assertIn(sac2, self.g.gy[0])
        self.assertEqual(9, self.gs.mana_pools[0].available_mana['B'])

    def test_primal_clay_a(self):
        """As PC ETB, it becomes your choice of a 3/3 artifact creature, a 2/2 artifact creature with flying,
        or a 1/6 Wall artifact creature with defender in addition to its other types."""
        card = self.g.hand('primal-clay')
        self.g.cast_and_accept(card, None, card.abilities[0])

        choose_artifact = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(choose_artifact)
        self.assertEqual((3, 3), (card.power, card.toughness))
        self.assertIn(card, self.gs.card_filter.artifacts().result())
        self.assertIn(card, self.gs.card_filter.creatures().result())

    def test_primal_clay_b(self):
        """As PC ETB, it becomes your choice of a 3/3 artifact creature, a 2/2 artifact creature with flying,
        or a 1/6 Wall artifact creature with defender in addition to its other types."""
        card = self.g.hand('primal-clay')
        self.g.cast_and_accept(card, None, card.abilities[0])

        choose_flier = self.gs.pending_choice.get_actions()[1]
        self.gs.choice_mgr.choose(choose_flier)
        self.assertEqual((2, 2), (card.power, card.toughness))
        self.assertIn(KW.FLYING, card.keyword_abilities)
        self.assertIn(card, self.gs.card_filter.creatures().result())

    def test_primal_clay_c(self):
        """As PC ETB, it becomes your choice of a 3/3 artifact creature, a 2/2 artifact creature with flying,
        or a 1/6 Wall artifact creature with defender in addition to its other types."""
        card = self.g.hand('primal-clay')
        self.g.cast_and_accept(card, None, card.abilities[0])

        choose_wall = self.gs.pending_choice.get_actions()[2]
        self.gs.choice_mgr.choose(choose_wall)
        self.assertEqual((1, 6), (card.power, card.toughness))
        self.assertIn(KW.DEFENDER, card.keyword_abilities)
        self.assertIn(card, self.gs.card_filter.creatures().result())

    def test_primordial_ooze(self):
        """At your upkeep, put a +1/+1 counter on PO.
        Then you may pay {X}, X = +1/+1 counters on it. If you don't, tap this creature & it deals X damage to you."""
        card = self.g.battlefield('primordial-ooze')
        swamp = self.g.battlefield('swamp')
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual(1, card.counters.get_count(PLUS_ONE))

        pay_mana_action = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(pay_mana_action)
        self.assertTrue(swamp.is_tapped)

        self.g.next_turn()
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertTrue(card.is_tapped)
        self.assertEqual(18, self.gs.life[0])
        self.assertFalse(self.gs.pending_choice)

    def test_princess_lucrezia(self):
        """{T}: Add {U}."""
        card = self.g.battlefield('princess-lucrezia')
        self.g.activate_ability(card.activated_abilities[0])
        self.assertEqual(1, self.gs.mana_pools[0].available_mana['U'])
        self.assertTrue(card.is_tapped)

    def test_prodigal_sorcerer(self):
        """{T}: This creature deals 1 damage to any target."""
        card = self.g.battlefield('prodigal-sorcerer')
        self.g.activate_ability(card.activated_abilities[0], 1)
        self.assertEqual([20, 19], self.gs.life)

    def test_psionic_blast(self):
        """Deal 4 damage to any target & 2 to yourself"""
        card = self.g.hand('psionic-blast')
        self.g.mana('UUUU')
        pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[1])
        pipeline.advance()
        pipeline.resolve_ability()
        self.assertEqual([18, 16], self.gs.life)

    def test_psionic_entity(self):
        """{T}: This creature deals 2 damage to any target and 3 damage to itself."""
        card = self.g.battlefield('psionic-entity')  # 2/2
        self.g.activate_ability(card.activated_abilities[0], 1)
        self.assertEqual([20, 18], self.gs.life)
        self.assertIn(card, self.g.gy[0])

    def test_psychic_allergy(self):
        """As PA ETB, choose a color. At opp's upkeep, PA deals X damage to opp;
        X = nontoken perm count of the chosen color they control. At your upkeep, sac two Islands or destroy PA."""
        card = self.g.hand('psychic-allergy')
        self.g.cast_and_accept(card, None, card.abilities[2])

        choose_black = next(a for a in self.gs.pending_choice.get_actions() if a.description.endswith('B'))
        self.gs.choice_mgr.choose(choose_black)

        self.g.next_turn(True)
        self.g.battlefield('bad-moon', owner=1)
        self.g.battlefield('hypnotic-specter', owner=1)
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual([20, 18], self.gs.life)

        self.g.next_turn(True)
        island_cnt = len(self.gs.card_filter.on_player_board(0).islands().result())
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        sac_2_island = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(sac_2_island)
        self.assertEqual(island_cnt - 2, len(self.gs.card_filter.on_player_board(0).islands().result()))

    def test_psychic_purge(self):
        """... When a spell or ability an opp controls causes you to discard this card, that player loses 5 life."""
        # TODO: this card needs to be registered upon entry to hand and de-registered upon exit from hand
        # card = self.g.hand('psychic-purge')
        # spell_card = self.g.hand('wheel-of-fortune', owner=1)
        # self.g.mana('RRRRRR', owner=1)
        # pipeline = self.g.begin_cast(spell_card)
        # AcceptAction(0, self.gs).play()
        # self.assertEqual(15, self.gs.life[1])
        raise ValueError()

    def test_psychic_venom(self):
        """Enchant land Whenever enchanted land becomes tapped, this Aura deals 2 damage to that land's controller."""
        card = self.g.hand('psychic-venom')
        host = self.g.battlefield('taiga', owner=1)
        self.g.cast_and_accept(card, host, card.abilities[0])

        host.tap()
        self.assertEqual([20, 18], self.gs.life)

    def test_puppet_master(self):
        """When host dies, bounce host instead. You may pay {UUU} to bounce this aura."""
        card = self.g.hand('puppet-master')
        host = self.g.battlefield('grizzly-bears')
        self.g.cast_and_accept(card, host, card.abilities[0])
        self.assertTrue(self.gs.mana_pools[0].available_mana['U'] >= 3)
        self.gs.pile_mgr.destroy(host)
        bounce_aura = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(bounce_aura)
        self.assertIn(host, self.gs.hands[0])
        self.assertIn(card, self.gs.hands[0])

    def test_purelace(self):
        """Target spell or permanent becomes white. (Mana symbols on that permanent remain unchanged.)"""
        card = self.g.hand('purelace')
        target = self.g.battlefield('grizzly-bears', owner=1)
        self.g.cast_and_accept(card, target, card.abilities[0])
        self.assertEqual(['W'], target.colors)

    def test_pyramids_a(self):
        """{2}: Choose one - * Destroy target Aura attached to a land.
        * The next time target land would be destroyed this turn, remove all damage marked on it instead."""
        card = self.g.battlefield('pyramids')

        aura = self.g.hand('psychic-venom')
        host = self.g.battlefield('taiga', owner=1)
        self.g.cast_and_accept(aura, host, aura.abilities[0])

        aura_non = self.g.hand('holy-strength')
        host_non = self.g.battlefield('grizzly-bears')
        self.g.cast_and_accept(aura_non, host_non, aura_non.abilities[0])

        # validate targeting
        eff_spec = card.activated_abilities[0].eff_spec
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertEqual([aura], targets)

        self.g.activate_ability(card.activated_abilities[0], aura)
        self.assertIn(aura, self.g.gy[0])
        self.assertIn(host, self.gs.boards[1])

    def test_pyramids_b(self):
        """{2}: Choose one - * Destroy target Aura attached to a land.
        * The next time target land would be destroyed this turn, remove all damage marked on it instead."""
        card = self.g.battlefield('pyramids')
        island = self.g.battlefield('island')
        swamp = self.g.battlefield('swamp')
        self.g.battlefield('grizzly-bears')

        # validate targeting
        eff_spec = card.activated_abilities[1].eff_spec
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertEqual([island, swamp], targets)

        self.g.activate_ability(card.activated_abilities[1], island)
        stone_rain = self.g.hand('stone-rain')
        self.g.cast_and_accept(stone_rain, island, stone_rain.abilities[0])
        self.assertIn(island, self.gs.boards[0])

    def test_pyrotechnics(self):
        """Pyrotechnics deals 4 damage divided as you choose among any number of targets."""

        raise ValueError("After 1st target selected, it re-enters .advance() and since the ability doesn't NEED "
                         "more targets, it finishes instead of asking for more targets")

        card = self.g.hand('pyrotechnics')
        bears = self.g.battlefield('grizzly-bears', owner=1)

        pipe = AbilityPipeline(0, self.gs, card, card.abilities[0])
        pipe.advance()
        add_bears_as_target = self.gs.get_available_actions(0)[0]
        add_bears_as_target.play()
        print('ZZ', self.gs.get_available_actions(0))
        raise ValueError()


if __name__ == '__main__':
    unittest.main()
