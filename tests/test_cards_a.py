import unittest

from models.actions.ability_pipeline import AbilityPipeline
from models.actions.ability_pipeline_support import SelectXAction2
from models.actions.cast import CastPermanentAction, CastWithNoSpellEffect
from models.actions.stack_accept_counter import PassPriority
from models.constants import KW, Zone
from models.cost import SacCardCost
from models.game_card.counter_tokens import PLUS_ONE_ZERO, PUPA, STORAGE, DOOM, WIND, STUN, SCREAM, MIRE, PLUS_ONE, \
    CHARGE
from models.effects.listeners_misc import ArtifactPossessionActivation
from models.effects.resolvers_a_to_e import BloodLust
from models.events_all import AbilityActivatedEvent, CombatEndEvent, UpkeepEvent, DiscardStepEvent, StateBasedEvent, \
    DrawStepEvent
from models.systems.phase import Phase
from tests.setup_helpers import TestGame


class TestCardsAtoC(unittest.TestCase):
    def setUp(self):
        self.g = TestGame()
        self.gs = self.g.gs

    def test_abomination(self):
        """Whenever A blocks or becomes blocked by a green or white creature, destroy that creature at end of combat."""
        card = self.g.battlefield('abomination')  # 2/6
        non_green_white = self.g.battlefield('juggernaut', owner=1)  # 5/3
        self.g.combat(card, non_green_white)
        self.assertNotIn(non_green_white, self.g.gy[1])

        self.g.next_turn(True)
        self.g.combat(non_green_white, card)
        self.assertNotIn(non_green_white, self.g.gy[1])

        self.g.next_turn(True)
        green = self.g.battlefield('war-mammoth', owner=1)  # 3/3
        self.g.combat(card, green)
        self.assertIn(green, self.g.gy[1])

    def test_abu_jafar(self):
        """When this creature dies, destroy all creatures blocking or blocked by it. They can't be regenerated."""
        card = self.g.battlefield('abu-jafar')  # 0/1
        blocker = self.g.battlefield('drudge-skeletons', owner=1)  # 1/1, {B}: Regenerate
        self.g.mana('B', owner=1)
        self.g.activate_ability(blocker.activated_abilities[0], blocker, 1)

        # despite abu-jafar having 0 power, its combatant is sent to the graveyard w its regeneration shield ignored
        com = self.gs.combat_mgr.create_combat(card)
        com.add_blocker(blocker)
        self.gs.combat_mgr.handle_damage_step(False)
        self.assertIn(blocker, self.g.gy[1])

        # test the negative condition; a creature besides abu-jafar allows the combatants regeneration
        self.g.next_turn()
        card = self.g.battlefield('monss-goblin-raiders')  # 1/1
        blocker = self.g.battlefield('drudge-skeletons', owner=1)  # 1/1, {B}: Regenerate
        self.g.mana('B', owner=1)
        self.g.activate_ability(blocker.activated_abilities[0], blocker, 1)

        com = self.gs.combat_mgr.create_combat(card)
        com.add_blocker(blocker)
        self.gs.combat_mgr.handle_damage_step(False)
        self.assertNotIn(blocker, self.g.gy[1])

    def test_acid_rain(self):
        """Destroy all Forests."""
        your_forest = self.g.battlefield('forest')
        their_forest = self.g.battlefield('forest', owner=1)
        taiga = self.g.battlefield('taiga')
        self.g.mana('U' * 4)
        bears = self.g.battlefield('grizzly-bears')
        card = self.g.hand('acid-rain')

        self.g.cast_and_accept(card, eff_spec=card.abilities[0], add_lots_of_mana=False)
        self.assertIn(your_forest, self.g.gy[0])
        self.assertIn(their_forest, self.g.gy[1])
        self.assertIn(taiga, self.g.gy[0])
        self.assertFalse(any(c.props.name == 'island' for c in self.g.gy[0]))
        self.assertNotIn(bears, self.g.gy[0])

    def test_active_volcano(self):
        """Choose one - * Destroy target blue permanent. * Return target Island to its owner's hand."""

    def test_adun_oakenshield(self):
        """{BRG}, {T}: Return target creature card from your graveyard to your hand."""
        card = self.g.battlefield('adun-oakenshield')
        legal = self.g.graveyard('grizzly-bears')
        illegal_1 = self.g.graveyard('sol-ring')
        illegal_2 = self.g.graveyard('savannah-lions', owner=1)
        self.g.mana('BRG')

        # validate targeting
        eff_spec = card.activated_abilities[0].eff_spec
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertIn(legal, targets)
        self.assertNotIn(illegal_1, targets)
        self.assertNotIn(illegal_2, targets)

        # bounce target
        eff_spec.effect.resolve(self.gs, card, legal)
        self.assertIn(legal, self.gs.hands[0])

    def test_aisling_leprechaun(self):
        """Whenever AL blocks or becomes blocked by a creature, that creature becomes green indefinitely"""
        card = self.g.battlefield('aisling-leprechaun')  # 1/1
        combatant = self.g.battlefield('savannah-lions')  # 2/1 White

        self.g.combat(card, combatant)
        self.assertEqual(['G'], combatant.colors)

        self.gs.pile_mgr.reanimate(combatant)
        self.assertEqual(['G'], combatant.colors)

        self.gs.pile_mgr.reanimate(card)
        self.assertEqual(['G'], combatant.colors)

    def test_akron_legionnaire(self):
        """Except for creatures named AL and artifact creatures, creatures you control can't attack."""
        card = self.g.battlefield('akron-legionnaire')
        can_attack = self.g.battlefield('ornithopter')
        cant_attack = self.g.battlefield('savannah-lions')

        self.g.next_turn()
        self.assertTrue(self.gs.perm_querier.can_attack(card))
        self.assertTrue(self.gs.perm_querier.can_attack(can_attack))
        self.assertFalse(self.gs.perm_querier.can_attack(cant_attack))

    def test_al_abaras_carpet(self):
        """{5}, {T}: Prevent all damage that would be dealt to you this turn by attacking creatures without flying."""
        card = self.g.battlefield('al-abaras-carpet')
        self.g.mana('U' * 5)
        non_flier = self.g.battlefield('savannah-lions', owner=1)  # 2/1
        flier = self.g.battlefield('serra-angel', owner=1)  # 4/4

        self.g.next_turn(True)
        self.gs.combat_mgr.create_combat(non_flier)
        self.gs.combat_mgr.create_combat(flier)
        self.g.activate_ability(card.activated_abilities[0])
        self.gs.combat_mgr.handle_damage_step(False)

        self.assertEqual(16, self.gs.life[0])

    def test_alabaster_potion(self):
        """Choose 1 - * Target player gains X life. * Prevent the next X damage that would be dealt to any target EOT"""

    def test_aladdin(self):
        """{1RR}, {T}: Gain control of target artifact for as long as you control this creature."""
        card = self.g.battlefield('aladdin')
        target = self.g.battlefield('sol-ring', owner=1)
        illegal_1 = self.g.battlefield('grizzly-bears', owner=1)
        illegal_2 = self.g.battlefield('savannah-lions')

        # validate targeting
        eff_spec = card.activated_abilities[0].eff_spec
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertIn(target, targets)
        self.assertNotIn(illegal_1, targets)
        self.assertNotIn(illegal_2, targets)

        # steal
        eff_spec.effect.resolve(self.gs, card, target)
        self.assertIn(target, self.gs.boards[0])

        # still stolen
        self.g.next_turn()
        self.assertIn(target, self.gs.boards[0])

        # returned
        self.gs.pile_mgr.destroy(card)
        self.assertIn(target, self.gs.boards[1])

    def test_aladdins_lamp(self):
        """The next time you would draw a card this turn, instead look at the top X (X > 0) cards of your library,
        put all but one of them on the bottom of your library in a random order, then draw a card."""
        card = self.g.battlefield('aladdins-lamp')
        aa = card.activated_abilities[0]
        self.g.mana('UUU')
        c3 = self.g.library('savannah-lions')
        c2 = self.g.library('grizzly-bears')
        c1 = self.g.library('shivan-dragon')

        pipeline = AbilityPipeline(0, self.gs, card, aa.eff_spec, x_value=3)
        pipeline.advance()
        pipeline.resolve_ability()

        self.gs.phase_mgr.set_phase(Phase.DRAW)
        dragon_atop_lib = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(dragon_atop_lib)
        self.assertIn(c1, self.gs.hands[0])
        bottom_2_cards = self.gs.pile_mgr.libraries[0][-2:]
        self.assertIn(c2, bottom_2_cards)
        self.assertIn(c3, bottom_2_cards)

    def test_aladdins_ring(self):
        """{8}, {T}: This artifact deals 4 damage to any target."""
        card = self.g.battlefield('aladdins-ring')
        target = self.g.battlefield('serra-angel', owner=1)  # 4/4

        # validate targeting
        eff_spec = card.activated_abilities[0].eff_spec
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertIn(target, targets)
        self.assertIn(0, targets)
        self.assertIn(1, targets)

        eff_spec.effect.resolve(self.gs, card, target)
        self.assertIn(target, self.g.gy[1])

    def test_ali_baba(self):
        """{R}: Tap target Wall."""
        card = self.g.battlefield('ali-baba')
        your_wall = self.g.battlefield('wall-of-water')
        their_wall = self.g.battlefield('wall-of-wood', owner=1)
        non_wall = self.g.battlefield('grizzly-bears', owner=1)

        # validate targeting
        eff_spec = card.activated_abilities[0].eff_spec
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertIn(your_wall, targets)
        self.assertIn(their_wall, targets)
        self.assertNotIn(non_wall, targets)

        eff_spec.effect.resolve(self.gs, card, their_wall)
        self.assertTrue(their_wall.is_tapped)

    def test_ali_from_cairo(self):
        """Damage that would reduce your life total to less than 1 reduces it to 1 instead."""
        card = self.g.battlefield('ali-from-cairo')
        random_source = self.g.battlefield('merfolk-of-the-pearl-trident', owner=1)

        # reduces life to 1 instead of -10
        self.gs.apply_damage(random_source, 30, 0)
        self.assertEqual(1, self.gs.life[0])

        # ali-from-cairo to graveyard, life loss proceeds as normal
        self.gs.pile_mgr.destroy(card)
        self.gs.apply_damage(random_source, 2, 0)
        self.assertEqual(-1, self.gs.life[0])

    def test_alchors_tomb(self):
        """{2}, {T}: Target permanent you control becomes the color of your choice. (This effect lasts indefinitely.)"""
        card = self.g.battlefield('alchors-tomb')
        aa = card.activated_abilities[0]  # sets color to G, since 'G' is the first element in COLOR_LETTERS
        target = self.g.battlefield('savannah-lions')
        illegal = self.g.battlefield('merfolk-of-the-pearl-trident', owner=1)

        # validate targeting
        eff_spec = aa.eff_spec
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertIn(target, targets)
        self.assertNotIn(illegal, targets)

        # execute color change
        eff_spec.effect.resolve(self.gs, card, target)
        self.assertEqual(['G'], target.colors)

        # send source to graveyard, validate target is still ['G'], reanimate source and re-check
        self.gs.pile_mgr.destroy(card)
        self.assertEqual(['G'], target.colors)
        self.gs.pile_mgr.reanimate(card)
        self.assertEqual(['G'], target.colors)

        # send target to graveyard, validate target is still ['G'], reanimate target and re-check
        self.gs.pile_mgr.destroy(target)
        self.assertEqual(['G'], target.colors)
        self.gs.pile_mgr.reanimate(target)
        self.assertEqual(['G'], target.colors)

    def test_all_hallows_eve(self):
        """Exile AHE with 2 scream counters on it. At your upkeep, if this card is in exile with >=1 scream counters,
        remove a scream counter from it.
        If there's 0 scream counters, move it into your gy & all players' creatures from their gy to the battlefield."""
        card = self.g.hand('all-hallows-eve')
        creature_in_gy = self.g.graveyard('grizzly-bears')
        self.g.cast_and_accept(card, eff_spec=card.abilities[0])
        self.assertTrue(self.g.card_has_a_registered_listener(card))
        self.assertIn(card, self.gs.exiles[0])
        self.assertEqual(2, card.counters.get_count(SCREAM))

        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual(1, card.counters.get_count(SCREAM))

        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual(0, card.counters.get_count(SCREAM))
        self.assertIn(card, self.g.gy[0])
        self.assertIn(creature_in_gy, self.gs.boards[0])
        self.assertFalse(self.g.card_has_a_registered_listener(card))

    def test_amnesia(self):
        """Target player reveals their hand and discards all nonland cards."""
        self.gs.hands[1].clear()
        land = self.g.hand('maze-of-ith', owner=1)
        non_land = self.g.hand('sol-ring', owner=1)
        card = self.g.hand('amnesia')

        eff_spec = card.abilities[0]
        eff_spec.effect.resolve(self.gs, card, 1)
        self.assertTrue(land.is_face_up)
        self.assertTrue(non_land.is_face_up)
        self.assertIn(non_land, self.g.gy[1])
        self.assertNotIn(land, self.g.gy[1])

    def test_amrou_kithkin(self):
        """This creature can't be blocked by creatures with power 3 or greater."""
        card = self.g.battlefield('amrou-kithkin')
        can_block = self.g.battlefield('savannah-lions', owner=1)  # 2/1
        cant_block = self.g.battlefield('serra-angel', owner=1)  # 4/4

        self.g.next_turn()
        self.assertTrue(self.gs.perm_querier.can_block(can_block, card))
        self.assertFalse(self.gs.perm_querier.can_block(cant_block, card))

    def test_amulet_of_kroog(self):
        """{2}, {T}: Prevent the next 1 damage that would be dealt to any target this turn."""
        card = self.g.battlefield('amulet-of-kroog')
        self.g.mana('WW')
        attacker = self.g.battlefield('savannah-lions', owner=1)  # 2/1
        target = self.g.battlefield('repentant-blacksmith')  # 1/2

        self.g.next_turn(True)
        pipeline = AbilityPipeline(0, self.gs, card, card.activated_abilities[0].eff_spec, targets=[target])
        pipeline.advance()
        pipeline.resolve_ability()

        self.g.combat(attacker, target)
        self.assertIn(attacker, self.g.gy[1])
        self.assertNotIn(target, self.g.gy[0])
        self.assertEqual(1, target.damage_received_this_turn)

    def test_ancestral_recall(self):
        """Target player draws three cards."""
        card = self.g.hand('ancestral-recall')
        eff_spec = card.abilities[0]
        eff_spec.effect.resolve(self.gs, card, 1)
        self.assertEqual(10, len(self.gs.hands[1]))

    def test_angelic_voices(self):
        """Creatures you control get +1/+1 as long as you control no nonartifact, nonwhite creatures."""
        self.g.battlefield('angelic-voices')
        wolves = self.g.battlefield('tundra-wolves')  # 1/1
        self.assertEqual((2, 2), (wolves.power, wolves.toughness))

        self.g.battlefield('ornithopter')  # artifact creature
        self.assertEqual((2, 2), (wolves.power, wolves.toughness))

        self.g.battlefield('grizzly-bears', owner=1)  # opponent can have nonartifact, nonwhite creatures
        self.assertEqual((2, 2), (wolves.power, wolves.toughness))

        other_creature = self.g.battlefield('bog-wraith')  # a nonartifact, nonwhite creature
        self.assertEqual((1, 1), (wolves.power, wolves.toughness))

        self.gs.pile_mgr.destroy(other_creature)
        self.assertEqual((2, 2), (wolves.power, wolves.toughness))

    def test_angus_mackenzie(self):
        """{GWUT}: Prevent all combat damage that would be dealt EOT. Activate only before the combat damage step."""
        card = self.g.battlefield('angus-mackenzie')
        aa = card.activated_abilities[0]
        self.g.mana('GWU')
        attacker = self.g.battlefield('grizzly-bears')
        self.g.activate_ability(aa)
        self.g.combat(attacker, None)
        self.assertEqual(20, self.gs.life[0])  # combat damage is prevented

        bolt = self.g.hand('lightning-bolt', owner=1)
        self.g.cast_and_accept(bolt, 0, bolt.abilities[0], 1)
        self.assertEqual(17, self.gs.life[0])  # non-combat damage is unaffected

        self.g.next_turn()
        self.assertEqual(1, len(self.gs.get_available_activated_abilities(card)))  # before combat damage
        self.gs.phase_mgr.set_phase(Phase.SECOND_MAIN)
        self.assertEqual(0, len(self.gs.get_available_activated_abilities(card)))  # after combat damage

    def test_angry_mob(self):
        """During your turn, AM's P & T are = 2 plus + Swamps your opponents control. On not your turn, AM is 2/2."""
        card = self.g.battlefield('angry-mob')
        self.g.battlefield('swamp')
        self.g.battlefield('swamp', owner=1)
        self.assertEqual((3, 3), (card.power, card.toughness))
        self.g.next_turn(True)
        self.assertEqual((2, 2), (card.power, card.toughness))

    def test_animate_artifact(self):
        card = self.g.hand('animate-artifact')
        host = self.g.battlefield('sol-ring')
        self.g.mana('UUUU')
        self.g.cast_and_accept(card, host, card.abilities[0])
        self.assertTrue(self.g.card_has_a_registered_listener(card))
        self.assertEqual(1, host.power)

    def test_animate_dead(self):
        card = self.g.hand('animate-dead')
        target = self.g.battlefield('grizzly-bears')  # 2/2
        bolt = self.g.hand('lightning-bolt')
        self.g.mana('BBB')
        self.g.cast_and_accept(bolt, target, bolt.abilities[0])
        self.assertIn(target, self.g.gy[0])

        pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0])
        pipeline.targets.append(target)
        pipeline.advance()
        pipeline.resolve_ability()
        self.assertIn(target, self.gs.boards[0])
        self.assertEqual(1, target.power)  # -1/0

    def test_animate_wall(self):
        card = self.g.hand('animate-wall')
        host = self.g.battlefield('wall-of-brambles')

        self.g.next_turn()
        self.assertFalse(self.gs.perm_querier.can_attack(host))
        self.g.cast_and_accept(card, host, card.abilities[0])
        self.assertTrue(self.gs.perm_querier.can_attack(host))

    def test_ankh_of_mishra(self):
        """Whenever a land enters, this artifact deals 2 damage to that land's controller."""
        self.g.battlefield('ankh-of-mishra')
        swamp = self.g.hand('swamp')
        CastPermanentAction(0, self.gs, swamp).play()
        maze = self.g.hand('maze-of-ith', owner=1)
        CastPermanentAction(1, self.gs, maze).play()
        self.assertEqual([18, 18], self.gs.life)

    def test_anti_aura_magic(self):
        card = self.g.hand('anti-magic-aura')
        host = self.g.battlefield('grizzly-bears')
        legal_target = self.g.battlefield('merfolk-of-the-pearl-trident')
        self.g.cast_and_accept(card, host, card.abilities[2])
        bolt = self.g.hand('lightning-bolt')
        self.assertTrue(self.gs.perm_querier.can_target(legal_target, bolt))
        self.assertFalse(self.gs.perm_querier.can_target(host, bolt))

    def test_apprentice_wizard(self):
        """{U}, {T}: Add {CCC}."""
        self.g.mana('U')
        card = self.g.battlefield('apprentice-wizard')
        self.g.activate_ability(card.activated_abilities[0], 0)
        self.assertEqual({'C': 3}, {k: v for k, v in self.gs.mana_pools[0].available_mana.items() if v})

    def test_arboria(self):
        """Creatures can't attack a player unless that player cast a spell or put a nontoken permanent onto
        the battlefield during their last turn."""
        card = self.g.battlefield('arboria')
        creature = self.g.battlefield('tundra-wolves')

        self.g.next_turn()
        self.g.battlefield('grizzly-bears', owner=1)
        self.assertFalse(self.gs.perm_querier.can_attack(creature))
        self.gs.pile_mgr.destroy(card)
        self.assertTrue(self.gs.perm_querier.can_attack(creature))

    def test_arcades_sabboth(self):
        """At your upkeep, sac AS unless you pay {GWU}. Each untapped non-attacking creature you control gets +0/+2.
        {W}: Arcades Sabboth gets +0/+1 until end of turn."""
        card = self.g.battlefield('arcades-sabboth')  # 7/7
        self.g.mana('GWWU')
        angel = self.g.battlefield('serra-angel')  # 4/4

        self.g.next_turn()
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        pay_upkeep = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(pay_upkeep)

        self.assertEqual(6, angel.toughness)
        self.g.combat(angel, None)
        self.assertEqual(4, angel.toughness)

        self.g.activate_ability(card.activated_abilities[0], target=card)
        self.assertEqual(10, card.toughness)

    def test_arena_of_the_ancients(self):
        """Legendary creatures don't untap during their untap steps. When AOTA enters, tap all legendary creatures."""
        legend = self.g.battlefield('arcades-sabboth')
        non_legend = self.g.battlefield('grizzly-bears')
        non_legend.tap()

        card = self.g.battlefield('arena-of-the-ancients')
        self.g.resolve_spell(card, spell=card.abilities[-1])
        self.assertTrue(legend.is_tapped)

        self.g.next_turn()
        self.assertFalse(non_legend.is_tapped)
        self.assertTrue(legend.is_tapped)

        self.gs.pile_mgr.destroy(card)
        self.g.next_turn()
        self.assertFalse(legend.is_tapped)

    def test_argivian_archaeologist(self):
        """{WW}, {T}: Return target artifact card from your graveyard to your hand."""
        card = self.g.battlefield('argivian-archaeologist')
        c1 = self.g.graveyard('scryb-sprites')
        c2 = self.g.graveyard('sol-ring')
        c3 = self.g.graveyard('juggernaut')
        self.g.mana('WW')

        eff_spec = card.activated_abilities[0].eff_spec
        self.assertNotIn(c1, eff_spec.target_spec.get_targets(self.gs, card, eff_spec))
        self.assertIn(c2, eff_spec.target_spec.get_targets(self.gs, card, eff_spec))
        self.assertIn(c3, eff_spec.target_spec.get_targets(self.gs, card, eff_spec))

        self.g.activate_ability(card.activated_abilities[0], c3)
        self.assertIn(c3, self.gs.hands[0])

    def test_argivian_blacksmith(self):
        """{T}: Prevent the next 2 damage that would be dealt to target artifact creature this turn."""
        card = self.g.battlefield('argivian-blacksmith')
        artifact_creature = self.g.battlefield('ornithopter')  # 0/2
        non_artifact_creature = self.g.battlefield('grizzly-bears')

        eff_spec = card.activated_abilities[0].eff_spec
        self.assertNotIn(non_artifact_creature, eff_spec.target_spec.get_targets(self.gs, card, eff_spec))
        self.assertIn(artifact_creature, eff_spec.target_spec.get_targets(self.gs, card, eff_spec))

        bolt = self.g.hand('lightning-bolt', owner=1)
        self.g.mana('R', owner=1)
        pipeline = AbilityPipeline(1, self.gs, bolt, bolt.abilities[0], targets=[artifact_creature])
        pipeline.advance()
        self.g.activate_ability(card.activated_abilities[0], artifact_creature)
        pipeline.resolve_ability()
        self.assertEqual(1, artifact_creature.damage_received_this_turn)

    def test_argothian_pixies(self):
        """AP can't be blocked by artifact creatures. Prevent all damage that would be dealt to AP by
        artifact creatures."""
        card = self.g.battlefield('argothian-pixies')
        juggernaut = self.g.battlefield('juggernaut', owner=1)
        self.assertFalse(self.gs.perm_querier.can_block(juggernaut, card))

        self.g.next_turn(True)
        self.g.combat(juggernaut, card)
        self.assertEqual(0, card.damage_received_this_turn)
        self.assertIn(card, self.gs.boards[0])

    def test_argothian_treefolk(self):
        """Prevent all damage that would be dealt to this creature by artifact sources."""
        card = self.g.battlefield('argothian-treefolk')  # 5/3
        juggernaut = self.g.battlefield('juggernaut', owner=1)  # 5/3

        self.g.next_turn(True)
        self.g.combat(juggernaut, card)
        self.assertIn(juggernaut, self.g.gy[1])
        self.assertNotIn(card, self.g.gy[0])

    def test_armageddon(self):
        """Destroy all lands."""
        card = self.g.hand('armageddon')
        self.g.mana('WWWW')
        l1 = self.g.battlefield('island')
        l2 = self.g.battlefield('maze-of-ith', owner=1)
        non_land = self.g.battlefield('scryb-sprites')
        self.g.cast_and_accept(card, eff_spec=card.abilities[0], add_lots_of_mana=False)
        self.assertIn(l1, self.g.gy[0])
        self.assertIn(l2, self.g.gy[1])
        self.assertNotIn(non_land, self.g.gy[0])

    def test_armageddon_clock(self):
        """At your upkeep, put a doom counter on AC.
        At your draw step, AC deals damage = its doom counters to each player.
        {4}: Remove a doom counter from AC. Any player may activate this ability but only during any upkeep step."""
        card = self.g.battlefield('armageddon-clock')
        self.gs.event_mgr.emit(UpkeepEvent(0))
        self.assertEqual(1, card.counters.get_count(DOOM))

        self.g.next_turn()
        self.gs.event_mgr.emit(DrawStepEvent(0))
        self.assertEqual([19, 19], self.gs.life)
        self.gs.event_mgr.emit(UpkeepEvent(0))

        self.g.next_turn()
        self.gs.event_mgr.emit(DrawStepEvent(0))
        self.assertEqual([17, 17], self.gs.life)
        self.g.mana('RRRR')
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual(0, self.gs.action_on_idx)
        self.assertTrue(any(a.source is card for a in self.gs.add_activated_abilities_from_board()))

        self.g.next_turn(True)
        self.g.mana('WWWW', owner=1)
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual(1, self.gs.action_on_idx)
        self.assertTrue(any(a.source is card for a in self.gs.add_activated_abilities_from_board()))

    def test_army_of_allah(self):
        """Attacking creatures get +2/+0 until end of turn."""
        card = self.g.hand('army-of-allah')
        angel = self.g.hand('serra-angel')  # 4/4

        self.gs.combat_mgr.create_combat(angel)
        self.g.cast_and_accept(card, eff_spec=card.abilities[0])
        self.assertEqual(6, angel.power)
        self.gs.combat_mgr.handle_damage_step(False)
        self.assertEqual(14, self.gs.life[1])

        self.g.next_turn(True)
        self.assertEqual(4, angel.power)

    def test_artifact_blast(self):
        """Counter target artifact spell."""
        card = self.g.battlefield('artifact-blast')
        self.g.mana('R')
        artifact = self.g.hand('sol-ring', owner=1)
        non_artifact = self.g.hand('grizzly-bears', owner=1)
        self.g.mana('RRGG', owner=1)

        # push artifact spell & non-artifact spell onto stack
        CastWithNoSpellEffect(1, self.gs, artifact).play()
        CastWithNoSpellEffect(1, self.gs, non_artifact).play()

        # validate that the artifact -- and non the non-artifact spell -- can be targeted
        eff_spec = card.abilities[0]
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertIn(artifact, [spell.source for spell in targets])  # type: ignore
        self.assertNotIn(non_artifact, [spell.source for spell in targets])  # type: ignore

        # push artifact-blast (countering the artifact spell) onto the stack
        card_pipe = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[targets[0]])
        card_pipe.advance()

        # resolve the stack & validate sol-ring was countered but grizzly-bears was not
        self.g.resolve_stack()
        self.assertIn(artifact, self.g.gy[1])
        self.assertIn(non_artifact, self.gs.boards[1])

    def test_artifact_possession(self):
        """Whenever enchanted artifact becomes tapped or a player activates an ability of enchanted artifact without {T}
        in its activation cost, this Aura deals 2 damage to that artifact's controller."""
        artifact = self.g.battlefield('barls-cage')  # Activated('3', ...)
        aura = self.g.card('artifact-possession')
        aura.host = artifact
        listener = ArtifactPossessionActivation()
        self.gs.event_mgr.register(listener, aura)
        aa = artifact.activated_abilities[0]
        self.gs.event_mgr.emit(AbilityActivatedEvent(0, aa))
        self.assertEqual(self.gs.life[0], 18)

    def test_artifact_ward(self):
        """Host can't be the target of abilities from artifact sources"""
        card = self.g.hand('artifact-ward')
        host = self.g.battlefield('merfolk-of-the-pearl-trident')
        self.g.cast_and_accept(card, host, card.abilities[0])

        legal_target = self.g.battlefield('air-elemental')
        artifact = self.g.battlefield('icy-manipulator', owner=1)
        self.g.mana('UUUUUU', owner=1)
        self.assertFalse(self.gs.perm_querier.can_target(host, artifact))
        self.assertTrue(self.gs.perm_querier.can_target(legal_target, artifact))

    def test_ashes_to_ashes(self):
        """Exile two target nonartifact creatures. Ashes to Ashes deals 5 damage to you."""
        card = self.g.hand('ashes-to-ashes')
        self.g.mana('BBBB')
        t1 = self.g.battlefield('grizzly-bears', owner=1)
        t2 = self.g.battlefield('scryb-sprites', owner=1)
        pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[t1, t2])
        pipeline.advance()
        pipeline.resolve_ability()
        self.assertEqual(15, self.gs.life[0])
        self.assertIn(t1, self.gs.exiles[1])
        self.assertIn(t2, self.gs.exiles[1])

    def test_ashnods_altar(self):
        """Sacrifice a creature: Add {CC}."""
        card = self.g.battlefield('ashnods-altar')
        c1 = self.g.battlefield('ornithopter')

        pipe = AbilityPipeline(0, self.gs, card, card.activated_abilities[0].eff_spec,
                               selected_extra_costs=[SacCardCost(selected_card=c1)])
        pipe.advance()
        pipe.resolve_ability()

        self.assertIn(c1, self.g.gy[0])
        self.assertEqual(2, self.gs.mana_pools[0].available_mana['C'])

    def test_ashnods_battle_gear(self):
        """You may choose not to untap ABG during your untap step.
        {2}, {T}: Target creature you control gets +2/-2 for as long as ABG remains tapped."""
        card = self.g.battlefield('ashnods-battle-gear')
        target = self.g.battlefield('air-elemental')  # 4/4
        self.g.mana('UU')
        self.g.activate_ability(card.activated_abilities[0], target)
        self.assertEqual((6, 2), (target.power, target.toughness))

        self.g.next_turn()
        leave_abg_tapped = self.gs.pending_choice.get_actions()[1]
        self.gs.choice_mgr.choose(leave_abg_tapped)
        self.assertEqual((6, 2), (target.power, target.toughness))

        self.g.next_turn()
        untap_abg = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(untap_abg)
        self.assertEqual((4, 4), (target.power, target.toughness))

    def test_ashnods_transmogrant(self):
        """{T}, Sacrifice AT: Put a +1/+1 counter on target nonartifact creature.
        That creature becomes an artifact in addition to its other types."""
        card = self.g.battlefield('ashnods-transmogrant')
        artifact = self.g.battlefield('ornithopter')
        non_artifact = self.g.battlefield('air-elemental')  # 4/4

        eff_spec = card.activated_abilities[0].eff_spec
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertNotIn(artifact, targets)
        self.assertIn(non_artifact, targets)

        self.g.activate_ability(card.activated_abilities[0], non_artifact)
        self.assertTrue(non_artifact.is_artifact)
        self.assertEqual((5, 5), (non_artifact.power, non_artifact.toughness))

    def test_aspect_of_wolf(self):
        """Host gets +X/+Y, X = your forest count // 2, Y = roundup(the number of Forests you control / 2)"""
        self.g.mana('GGG')
        host = self.g.battlefield('scryb-sprites')  # 1/1
        card = self.g.battlefield('aspect-of-wolf')
        self.g.attach(card, host)
        self.assertEqual((2, 3), (host.power, host.toughness))

        self.g.mana('GGG')
        self.assertEqual((4, 4), (host.power, host.toughness))

    def test_atog(self):
        """Sacrifice an artifact: This creature gets +2/+2 until end of turn."""
        card = self.g.battlefield('atog')  # 1/2
        a1 = self.g.battlefield('ornithopter')
        a2 = self.g.battlefield('sol-ring')

        pipe1 = AbilityPipeline(0, self.gs, card, card.activated_abilities[0].eff_spec, targets=[card],
                                selected_extra_costs=[SacCardCost(selected_card=a1)])
        pipe1.advance()
        pipe1.resolve_ability()

        pipe2 = AbilityPipeline(0, self.gs, card, card.activated_abilities[0].eff_spec, targets=[card],
                                selected_extra_costs=[SacCardCost(selected_card=a2)])
        pipe2.advance()
        pipe2.resolve_ability()

        self.assertEqual((5, 6), (card.power, card.toughness))
        self.g.next_turn()
        self.assertEqual((1, 2), (card.power, card.toughness))

    def test_avoid_fate(self):
        """Counter target instant or Aura spell that targets a permanent you control."""
        card = self.g.hand('avoid-fate')
        perm = self.g.battlefield('grizzly-bears')
        forest = self.g.battlefield('forest')
        self.g.mana('RRRRUUU', owner=1)
        illegal_1 = self.g.hand('stone-rain', owner=1)  # is a sorcery, not an instant or aura
        illegal_2 = self.g.hand('lightning-bolt', owner=1)  # is an instant but will target the player
        legal = self.g.hand('jump', owner=1)

        i1_pipe = AbilityPipeline(1, self.gs, illegal_1, illegal_1.abilities[0], targets=[forest])
        i1_pipe.advance()

        i2_pipe = AbilityPipeline(1, self.gs, illegal_2, illegal_2.abilities[0], targets=[0])
        i2_pipe.advance()

        legal_pipe = AbilityPipeline(1, self.gs, legal, legal.abilities[0], targets=[perm])
        legal_pipe.advance()

        # validate targets
        eff_spec = card.abilities[0]
        target_spells = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        target_spell_cards = [spell.source for spell in target_spells]  # type: ignore
        self.assertNotIn(illegal_1, target_spell_cards)
        self.assertNotIn(illegal_2, target_spell_cards)
        self.assertIn(legal, target_spell_cards)

        # push avoid-fate (countering jump) onto the stack
        card_pipe = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[target_spells[-1]])
        card_pipe.advance()

        # resolve the stack & validate jump was countered but stone-rain and lightning-bolt were not
        self.g.resolve_stack()
        self.assertNotIn(KW.FLYING, perm.keyword_abilities)  # jump was countered
        self.assertIn(forest, self.g.gy[0])  # stone-rain resolved
        self.assertEqual(17, self.gs.life[0])  # lightning-bolt

    def test_axelrod_gunnarson(self):
        """Whenever a creature dealt damage by AG dies EOT, you gain 1 life & AG deals 1 damage to [opponent]"""
        card = self.g.battlefield('axelrod-gunnarson')  # 5/5
        blocker = self.g.battlefield('air-elemental', owner=1)  # 4/4
        self.g.combat(card, blocker)
        self.assertIn(blocker, self.g.gy[1])
        self.assertEqual([21, 18], self.gs.life)
        """
        Damage Proposed Event DamageProposedEvent(source=AXELROD GUNNARSON (5/5) TRAMPLE, target=AIR ELEMENTAL (4/4) FLYING, amt=4, remaining=4, prevented=0, is_combat=True)
        Damage Resolved Event DamageResolvedEvent(source=AXELROD GUNNARSON (5/5) TRAMPLE, amt=4, target=AIR ELEMENTAL (4/4) FLYING, is_combat=True)
        ZeroToughnessSBR calls gs.pile_mgr.destroy() for AIR ELEMENTAL (4/4) FLYING <-- this shouldn't happen here ... it still needs to deal its damage to AG
        Entering destroy() for AIR ELEMENTAL (4/4) FLYING
        Emitting DiesEvent, possible responder Axelrod Gunnarson's AxelrodGunnarson
        Increasing player #0's life by 1. Life is now at [21, 20]
        Damage Proposed Event DamageProposedEvent(source=AXELROD GUNNARSON (5/5) TRAMPLE, target=1, amt=1, remaining=1, prevented=0, is_combat=False)
        Axelrod Gunnarson deals 1 damage to player #1. Life is now at [21, 19]
        Damage Resolved Event DamageResolvedEvent(source=AXELROD GUNNARSON (5/5) TRAMPLE, amt=1, target=1, is_combat=False)
        ZeroToughnessSBR calls gs.pile_mgr.destroy() for AIR ELEMENTAL (4/4) FLYING <--- why is this SBR being called again !!!!
        """


if __name__ == '__main__':
    unittest.main()
