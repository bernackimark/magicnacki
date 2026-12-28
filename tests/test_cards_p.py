import unittest

from models.actions.ability_pipeline import AbilityPipeline
from models.actions.ability_pipeline_support import SelectXAction2
from models.actions.advance_phase import PassTheTurn
from models.constants import KW
from models.game_card.counter_tokens import PLUS_ONE
from models.systems.phase import Phase
from tests.setup_helpers import TestGame

class TestCardsP(unittest.TestCase):
    def setUp(self):
        self.g = TestGame()
        self.gs = self.g.gs

    def test_palladia_mors(self):
        """Flying, trample At the beginning of your upkeep, sacrifice Palladia-Mors unless you pay {RGW}."""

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

    def test_pirate_ship(self):
        """Islandhome. {T}: This creature deals 1 damage to any target."""

    def test_pit_scorpion(self):
        """Whenever PS deals damage to a player, that player gets a poison counter. (>= 10 poison counters is a loss)"""

    def test_pixie_queen(self):
        """Flying {GGG}, {T}: Target creature gains flying until end of turn."""

    def test_plague_rats(self):
        """PR's power and toughness are each equal to the number of creatures named Plague Rats on the battlefield."""

    def test_planar_gate(self):
        """Creature spells you cast cost {2} less to cast."""

    def test_plateau(self):
        """u003ciu003e({T}: Add {R} or {W}.)u003c/iu003e"""

    def test_power_artifact(self):
        """Host's activated abilities cost {2} less to activate. This effect can't reduce that cost to < one mana"""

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

    def test_preacher(self):
        """You may choose not to untap this creature during your untap step.
        {T}: For as long as P remains tapped, gain control of target creature of an opponent's choice they control."""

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

    def test_primal_clay(self):
        """As PC ETB, it becomes your choice of a 3/3 artifact creature, a 2/2 artifact creature with flying,
        or a 1/6 Wall artifact creature with defender in addition to its other types."""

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

    def test_prodigal_sorcerer(self):
        """{T}: This creature deals 1 damage to any target."""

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

    def test_psychic_allergy(self):
        """As PA ETB, choose a color. At opp's upkeep, PA deals X damage to opp;
        X = nontoken perm count of the chosen color they control. At your upkeep, sac two Islands or destroy PA."""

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

    def test_puppet_master(self):
        """When host dies, bounce host instead. You may pay {UUU} to bounce this aura."""
        card = self.g.hand('puppet-master')
        host = self.g.battlefield('grizzly-bears')
        self.g.cast_and_accept(card, host, card.abilities[0])
        self.gs.pile_mgr.destroy(host)
        bounce_aura = self.gs.pending_choice.get_actions()[0]
        bounce_aura.play()
        self.assertIn(host, self.gs.hands[0])
        self.assertIn(card, self.gs.hands[0])

    def test_purelace(self):
        """Target spell or permanent becomes white. (Mana symbols on that permanent remain unchanged.)"""

    def test_pyramids(self):
        """{2}: Choose one - * Destroy target Aura attached to a land.
        * The next time target land would be destroyed this turn, remove all damage marked on it instead."""

    def test_pyrotechnics(self):
        """Pyrotechnics deals 4 damage divided as you choose among any number of targets."""


if __name__ == '__main__':
    unittest.main()
