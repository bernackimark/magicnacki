import unittest

from models.actions.ability_pipeline import AbilityPipeline
from models.actions.cast import CastPermanentAction
from models.cost import SacCardCost, SacSelfCost
from models.events_all import EndStepEvent, CombatEndEvent
from models.game_card.counter_tokens import STUN, CHARGE
from models.systems.phase import Phase
from models.constants import Zone, KW
from tests.setup_helpers import TestGame

class TestCardsG(unittest.TestCase):
    def setUp(self):
        self.g = TestGame()
        self.gs = self.g.gs

    def test_gabriel_angelfire(self):
        """At your upkeep, choose flying, first strike, trample, or rampage 3.
        GA gains that ability until your next upkeep"""
        card = self.g.battlefield('gabriel-angelfire')

        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        gain_trample = self.gs.pending_choice.get_actions()[2]
        self.gs.choice_mgr.choose(gain_trample)
        self.assertIn(KW.TRAMPLE, card.keyword_abilities)

        self.g.next_turn(True)
        self.assertIn(KW.TRAMPLE, card.keyword_abilities)

        self.g.next_turn(True)
        self.assertIn(KW.TRAMPLE, card.keyword_abilities)

        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        gain_fs = self.gs.choice_mgr.get_actions()[1]
        self.gs.choice_mgr.choose(gain_fs)
        self.assertIn(KW.FIRST_STRIKE, card.keyword_abilities)
        self.assertNotIn(KW.TRAMPLE, card.keyword_abilities)
        self.assertIsNone(self.gs.pending_choice)

    def test_gaeas_avenger(self):
        """GA PT are each equal to 1 plus the number of artifacts your opponents control."""
        card = self.g.battlefield('gaeas-avenger')
        self.assertEqual((1, 1), (card.power, card.toughness))

        self.g.battlefield('sol-ring', owner=1)
        self.assertEqual((2, 2), (card.power, card.toughness))

        self.g.battlefield('sol-ring', owner=1)
        self.assertEqual((3, 3), (card.power, card.toughness))

        self.g.battlefield('sol-ring')
        self.assertEqual((3, 3), (card.power, card.toughness))

    def test_gaeas_liege(self):
        """As long as GL isn't attacking, PT are each = of Forests you control.
        As long as GL is attacking, PT are each equal = Forests defending player controls.
        {T}: Target land becomes a Forest until GL leaves the battlefield."""
        self.g.battlefield('forest')
        card = self.g.battlefield('gaeas-liege')
        f1 = self.g.battlefield('forest', owner=1)
        f2 = self.g.battlefield('forest', owner=1)
        island = self.g.battlefield('island', owner=1)
        self.assertEqual((1, 1), (card.power, card.toughness))

        com = self.gs.combat_mgr.create_combat(card)
        self.assertEqual((2, 2), (card.power, card.toughness))

        # turn island into forest
        aa_pipe = AbilityPipeline(0, self.gs, card, card.activated_abilities[0].eff_spec, targets=[island])
        aa_pipe.advance()
        aa_pipe.resolve_ability()
        self.assertTrue(['G'], island.mana_produced)
        self.assertIn(island, self.gs.card_filter.forests().in_play().result())
        self.assertNotIn(island, self.gs.card_filter.islands().in_play().result())

        # opp has no lands; PT should be 0/0
        self.gs.pile_mgr.destroy(f1)
        self.gs.pile_mgr.destroy(f2)
        self.gs.pile_mgr.destroy(island)
        self.assertIn(card, self.g.gy[0])

    def test_gaeas_touch_forest_to_battlefield(self):
        """{0}: You may put a basic Forest card from your hand onto the battlefield.
        Activate only as a sorcery and only once each turn."""
        card = self.g.battlefield('gaeas-touch')
        aa = card.activated_abilities[1]
        self.g.mana('G')
        self.g.next_turn()
        forest = self.g.hand('forest')
        self.g.activate_ability(aa, forest)
        self.assertTrue(self.gs.mana_pools[0].can_pay('GG'))
        self.g.hand('forest')
        ability = AbilityPipeline(0, self.gs, card, aa.eff_spec)
        self.assertFalse(ability.can_begin())

    def test_gaeas_touch_add_gg(self):
        """Sacrifice this enchantment: Add {GG}."""
        card = self.g.battlefield('gaeas-touch')
        aa = card.activated_abilities[0]
        self.g.activate_ability(aa, 0)
        self.assertTrue(self.gs.mana_pools[0].can_pay('GG'))
        self.assertIn(card, self.g.gy[0])

    def test_gaseous_form(self):
        """Prevent all combat damage that would be dealt to and dealt by enchanted creature"""
        host = self.g.battlefield('merfolk-of-the-pearl-trident')
        card = self.g.battlefield('gaseous-form')
        self.g.attach(card, host)
        blocker = self.g.battlefield('scryb-sprites')
        self.g.next_turn()
        self.g.combat(host, blocker)
        self.assertTrue(host.zone == Zone.BATTLEFIELD)
        self.assertTrue(blocker.zone == Zone.BATTLEFIELD)

    def test_gate_to_phyrexia(self):
        """Sacrifice a creature: Destroy target artifact. Activate only during your upkeep and only once each turn."""
        card = self.g.battlefield('gate-to-phyrexia')
        sac = self.g.battlefield('grizzly-bears')
        self.g.battlefield('savannah-lions')
        artifact = self.g.battlefield('sol-ring', owner=1)
        a2 = self.g.battlefield('juggernaut', owner=1)

        # not upkeep; can't activate
        self.gs.phase_mgr.set_phase(Phase.MAIN)
        self.assertEqual([], self.gs.get_available_activated_abilities(card))

        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual(1, len(self.gs.get_available_activated_abilities(card)))

        pipe = AbilityPipeline(0, self.gs, card, card.activated_abilities[0].eff_spec, targets=[artifact],
                               selected_extra_costs=[SacCardCost(selected_card=sac)])
        pipe.advance()
        pipe.resolve_ability()
        self.assertIn(sac, self.g.gy[0])
        self.assertIn(artifact, self.g.gy[1])

        # max activations is respected
        self.assertEqual([], self.gs.get_available_activated_abilities(card))

    def test_gauntlet_of_might(self):
        """Red creatures get +1/+1. Whenever a Mountain is tapped for mana, its controller adds an additional {R}"""
        self.g.battlefield('gauntlet-of-might')
        goblin = self.g.battlefield('monss-goblin-raiders')  # 1/1
        self.assertEqual((2, 2), (goblin.power, goblin.toughness))

        # mountain tapped for mana, extra {R} added
        mountain = self.g.battlefield('mountain')
        bolt = self.g.hand('lightning-bolt')
        self.g.cast_and_accept(bolt, 1, bolt.abilities[0], add_lots_of_mana=False)
        self.assertTrue(mountain.is_tapped)
        self.assertEqual(1, self.gs.mana_pools[0].available_mana['R'])

        # plains tapped for mana, doesn't add {W} & doesn't add {R}
        plains = self.g.battlefield('plains')
        holy_day = self.g.hand('holy-day')
        self.g.cast_and_accept(holy_day, eff_spec=holy_day.abilities[0], add_lots_of_mana=False)
        self.assertTrue(plains.is_tapped)
        self.assertEqual(0, self.gs.mana_pools[0].available_mana['W'])
        self.assertEqual(1, self.gs.mana_pools[0].available_mana['R'])

    def test_gauntlets_of_chaos(self):
        """{5}, Sac GOT: Exchange control of target artifact, creature, or land you control with
        target permanent opp controls that shares one of those types with it.
        If those permanents are exchanged this way, destroy all Auras attached to them."""
        self.g.mana('WWWWW')
        self.g.mana('W', owner=1)
        card = self.g.battlefield('gauntlets-of-chaos')
        aa = card.activated_abilities[0]
        aura = self.g.hand('holy-strength', owner=1)
        your_card = self.g.battlefield('ornithopter')
        opp_card = self.g.battlefield('grizzly-bears', owner=1)
        self.g.cast_and_accept(aura, opp_card, aura.abilities[0], owner=1, add_lots_of_mana=False)
        self.g.battlefield('sol-ring', owner=1)

        self.g.activate_ability(aa)
        select_ornithopter = self.gs.pending_choice.get_actions()[-1]
        self.gs.choice_mgr.choose(select_ornithopter)

        self.assertEqual(2, len(self.gs.pending_choice.get_actions()))  # grizzly-bears & sol-ring, not plains
        select_grizzly_bears = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(select_grizzly_bears)

        self.assertEqual(0, opp_card.owner_id)
        self.assertEqual(1, your_card.owner_id)
        self.assertIn(aura, self.g.gy[1])
        self.assertIsNone(self.gs.pending_choice)

    def test_ghazban_ogre(self):
        """At your upkeep, transfer ownership of GO to the player with _solo_ the most life"""
        card = self.g.battlefield('ghazban-ogre')
        self.gs.score_mgr.decrement_life(0, 1, None)
        self.assertEqual(0, card.owner_id)

        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual(1, card.owner_id)

        self.gs.score_mgr.decrement_life(1, 1, None)
        self.g.next_turn()
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual(1, card.owner_id)

        self.gs.score_mgr.decrement_life(1, 1, None)
        self.g.next_turn(True)
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual(1, card.owner_id)

        self.g.next_turn(True)
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual(0, card.owner_id)

    def test_ghost_ship(self):
        """Flying {UUU}: Regenerate this creature."""
        card = self.g.battlefield('ghost-ship')
        self.g.mana('UUU')

        self.g.activate_ability(card.activated_abilities[0])
        self.assertEqual(0, self.gs.mana_pools[0].available_mana['U'])

        self.gs.pile_mgr.destroy(card)
        self.assertIn(card, self.gs.boards[0])

    def test_ghosts_of_the_damned(self):
        """{T}: Target creature gets -1/-0 until end of turn."""
        card = self.g.battlefield('ghosts-of-the-damned')
        target = self.g.battlefield('merfolk-of-the-pearl-trident', owner=1)

        self.g.activate_ability(card.activated_abilities[0], target)
        self.assertTrue(card.is_tapped)
        self.assertEqual((0, 1), (target.power, target.toughness))

        self.g.next_turn(True)
        self.assertEqual((1, 1), (target.power, target.toughness))

    def test_giant_growth(self):
        """Target creature gets +3/+3 until end of turn."""
        card = self.g.card('giant-growth')
        target = self.g.battlefield('grizzly-bears')  # 2/2
        card.abilities[0].effect.resolve(self.gs, card, target)
        self.assertEqual((5, 5), (target.power, target.toughness))

        self.g.next_turn()
        self.assertEqual((2, 2), (target.power, target.toughness))

    def test_giant_shark(self):
        """Islandhome. Whenever GS combats a creature that's been dealt damage this turn, GS gets +2/+0 & trample EOT"""
        self.g.mana('U')
        card = self.g.battlefield('giant-shark')  # 4/4
        blocker = self.g.battlefield('wall-of-air', owner=1)  # 1/5
        bolt = self.g.hand('lightning-bolt')

        com = self.gs.combat_mgr.create_combat(card)
        com.add_blocker(blocker)
        self.gs.phase_mgr.set_phase(Phase.PRE_COMBAT_DAMAGE)
        self.gs.combat_mgr.handle_damage_step(False)
        self.assertIn(blocker, self.gs.boards[1])

        self.g.next_turn()
        bolt.abilities[0].effect.resolve(self.gs, bolt, blocker)
        self.assertEqual(3, blocker.damage_received_this_turn)

        com = self.gs.combat_mgr.create_combat(card)
        com.add_blocker(blocker)
        self.gs.phase_mgr.set_phase(Phase.PRE_COMBAT_DAMAGE)
        self.gs.combat_mgr.handle_damage_step(False)
        self.assertEqual((6, 4), (card.power, card.toughness))
        self.assertEqual([20, 16], self.gs.life)
        self.assertIn(KW.TRAMPLE, card.keyword_abilities)
        self.assertIn(blocker, self.g.gy[1])

        self.g.next_turn()
        self.assertEqual((4, 4), (card.power, card.toughness))

    def test_giant_slug(self):
        """{5}: At your next upkeep, GS gains landwalk of any type until the end of that turn."""
        card = self.g.battlefield('giant-slug')
        aa = card.activated_abilities[0]
        self.g.mana('UUUUU')
        self.g.activate_ability(aa, card)
        self.g.next_turn()
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual(5, len(self.gs.pending_choice.get_actions()))

    def test_giant_strength(self):
        """Enchant creature Enchanted creature gets +2/+2."""
        card = self.g.hand('giant-strength')
        host = self.g.battlefield('grizzly-bears')  # 2/2
        self.g.cast_and_accept(card, host, card.abilities[0])
        self.assertEqual((4, 4), (host.power, host.toughness))

    def test_giant_tortoise(self):
        """This creature gets +0/+3 as long as it's untapped."""
        card = self.g.battlefield('giant-tortoise')
        self.assertEqual((card.props.power, card.props.toughness + 3), (card.power, card.toughness))
        card.tap()
        self.assertEqual((card.props.power, card.props.toughness), (card.power, card.toughness))

    def test_giant_turtle(self):
        """This creature can't attack if it attacked during your last turn."""
        card = self.g.battlefield('giant-turtle')

        self.g.next_turn()
        self.assertTrue(self.gs.perm_querier.can_attack(card))
        self.g.combat(card, None)

        self.g.next_turn()
        self.assertFalse(self.gs.perm_querier.can_attack(card))

        self.g.next_turn()
        self.assertTrue(self.gs.perm_querier.can_attack(card))

    def test_glasses_of_urza(self):
        """{T}: Look at target player's hand."""
        card = self.g.battlefield('glasses-of-urza')
        opp_card = self.gs.hands[1][0]
        self.assertFalse(opp_card.is_face_up)

        self.g.activate_ability(card.activated_abilities[0], 1)
        self.assertTrue(opp_card.is_face_up)

    def test_gloom(self):
        """White spells cost {3} more to cast. Activated abilities of white enchantments cost {3} more to activate."""
        self.g.mana('W', owner=1)
        self.g.clear_hands()
        wolves = self.g.hand('tundra-wolves')

        self.g.next_turn(True)
        self.assertTrue(self.gs.perm_querier.can_cast(wolves, 1))

        self.g.battlefield('gloom')
        self.assertFalse(self.gs.perm_querier.can_cast(wolves, 1))

    def test_glyph_of_delusion(self):
        """Put X glyph counters on target creature that target Wall blocked this turn; X = power of blocked creature.
        The creature gains 'This creature doesn't untap during your untap step if it has a glyph counter on it' &
        'At your upkeep, remove a glyph counter from this creature.'"""
        card = self.g.hand('glyph-of-delusion')
        wall = self.g.battlefield('wall-of-wood')  # 0/3
        wolves = self.g.battlefield('tundra-wolves', owner=1)  # 1/1

        self.g.next_turn(True)
        self.g.combat(wolves, wall)

        self.g.cast_and_accept(card, wall, card.abilities[0])
        self.assertEqual(1, wolves.counters.get_count(STUN))

        self.g.next_turn()
        self.assertEqual(Phase.UNTAP, self.gs.phase_mgr.phase)
        self.assertTrue(wolves.is_tapped, "Something is wrong with removing stun counters in phase manager")
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual(0, wolves.counters.get_count(STUN))

        self.g.next_turn()
        self.assertFalse(wolves.is_tapped)

    def test_glyph_of_destruction(self):
        """Target blocking Wall you control gets +10/+0 until end of combat.
        Prevent all damage that would be dealt to it this turn. Destroy it at the beginning of the next end step."""
        card = self.g.hand('glyph-of-destruction')
        wall = self.g.battlefield('wall-of-bone')
        attacker = self.g.battlefield('grizzly-bears', owner=1)  # 2/2

        self.g.next_turn(True)
        self.gs.combat_mgr.create_combat(attacker)
        com = self.gs.combat_mgr.get_combat(attacker)
        com.add_blocker(wall)
        self.g.cast_and_accept(card, wall, card.abilities[0])
        self.assertTrue(wall.power > 9)
        self.gs.combat_mgr.handle_damage_step(False)
        self.assertEqual(0, wall.damage_dealt_this_turn)
        self.gs.event_mgr.emit(EndStepEvent(0))
        self.assertIn(wall, self.g.gy[0])

    def test_glyph_of_doom(self):
        """At combat end, destroy all creatures that were blocked by that target wall this turn."""
        card = self.g.hand('glyph-of-doom')
        wall = self.g.battlefield('wall-of-brambles')  # 2/3
        attacker = self.g.battlefield('craw-wurm', owner=1)  # 6/4

        self.g.next_turn(True)
        self.g.cast_and_accept(card, wall, card.abilities[0])
        self.g.combat(attacker, wall)
        self.gs.event_mgr.emit(CombatEndEvent(0))
        self.assertIn(attacker, self.g.gy[1])

    def test_glyph_of_life(self):
        """Whenever target wall is dealt damage by an attacking creature this turn, you gain that much life."""
        card = self.g.hand('glyph-of-life')
        wall = self.g.battlefield('wall-of-brambles')  # 2/3
        attacker = self.g.battlefield('craw-wurm', owner=1)  # 6/4

        self.g.next_turn(True)
        self.g.cast_and_accept(card, wall, card.abilities[0])
        self.assertTrue(self.g.card_has_a_registered_listener(card))
        self.assertTrue(attacker.zone == Zone.BATTLEFIELD)
        self.assertTrue(wall.zone == Zone.BATTLEFIELD)
        self.g.combat(attacker, wall)
        self.assertEqual(26, self.gs.life[0])

    def test_glyph_of_reincarnation(self):
        """Cast this spell only after combat. Destroy all creatures blocked by target Wall this turn w/o regen.
        For each creature that died this way, put a creature card from the graveyard of the player who controlled
        that creature the last time it became blocked by that Wall onto the battlefield under its owner's control."""
        card = self.g.hand('glyph-of-reincarnation')
        wall = self.g.battlefield('wall-of-wood')  # 0/3
        attacker = self.g.battlefield('savannah-lions', owner=1)  # 2/1
        _ = self.g.graveyard('tundra-wolves', owner=1)
        angel = self.g.graveyard('serra-angel', owner=1)

        self.g.next_turn()
        self.g.combat(attacker, wall)
        self.g.cast_and_accept(card, wall, card.abilities[0])
        reanimate_angel = self.gs.pending_choice.get_actions()[1]
        self.gs.choice_mgr.choose(reanimate_angel)
        self.assertIn(angel, self.gs.boards[1])
        self.assertIn(attacker, self.g.gy[1])

    def test_goblin_balloon_brigade(self):
        """{R}: This creature gains flying until end of turn."""
        card = self.g.battlefield('goblin-balloon-brigade')
        self.g.mana('R')
        self.g.activate_ability(card.activated_abilities[0])
        self.assertIn(KW.FLYING, card.keyword_abilities)

        self.g.next_turn()
        self.assertNotIn(KW.FLYING, card.keyword_abilities)

    def test_goblin_caves_host_becomes_non_basic_mountain(self):
        """Enchant land As long as enchanted land is a basic Mountain, Goblin creatures get +0/+2."""
        card = self.g.hand('goblin-caves')
        host = self.g.battlefield('mountain')
        self.g.cast_and_accept(card, host, card.abilities[0])

        goblin = self.g.battlefield('monss-goblin-raiders')
        self.assertEqual((1, 3), (goblin.power, goblin.toughness))

        terrain = self.g.hand('phantasmal-terrain')
        self.g.cast_and_accept(terrain, host, terrain.abilities[0])
        self.assertEqual((1, 1), (goblin.power, goblin.toughness))

    def test_goblin_caves_host_becomes_basic_mountain(self):
        """Enchant land As long as enchanted land is a basic Mountain, Goblin creatures get +0/+2."""
        card = self.g.hand('goblin-caves')
        host = self.g.battlefield('maze-of-ith')
        self.g.cast_and_accept(card, host, card.abilities[0])

        goblin = self.g.battlefield('monss-goblin-raiders')
        self.assertEqual((1, 1), (goblin.power, goblin.toughness))

        self.g.battlefield('blood-moon')  # all non-basic lands become mountains
        self.assertEqual((1, 3), (goblin.power, goblin.toughness))

    def test_goblin_digging_team(self):
        """{T}, Sacrifice this creature: Destroy target Wall."""
        card = self.g.battlefield('goblin-digging-team')
        wall = self.g.battlefield('wall-of-wood', owner=1)
        non_wall = self.g.battlefield('grizzly-bears', owner=1)

        # validate targeting
        aa = card.activated_abilities[0]
        targets = aa.eff_spec.target_spec.get_targets(self.gs, card, aa.eff_spec)
        self.assertIn(wall, targets)
        self.assertNotIn(non_wall, targets)

        pipe = AbilityPipeline(0, self.gs, card, aa.eff_spec, targets=[wall],
                               selected_extra_costs=[SacSelfCost()])
        pipe.advance()
        pipe.resolve_ability()

        self.assertIn(card, self.g.gy[0])
        self.assertIn(wall, self.g.gy[1])

    def test_goblin_king(self):
        """Other Goblins get +1/+1 and have mountainwalk."""
        card = self.g.battlefield('goblin-king')
        monss = self.g.battlefield('monss-goblin-raiders')
        opp_goblin = self.g.battlefield('goblin-digging-team', owner=1)

        self.assertEqual((2, 2), (monss.power, monss.toughness))
        self.assertIn(KW.MOUNTAINWALK, monss.keyword_abilities)

        self.assertEqual((card.props.power, card.props.toughness), (card.power, card.toughness))
        self.assertNotIn(KW.MOUNTAINWALK, card.keyword_abilities)

        self.assertEqual((2, 2), (opp_goblin.power, opp_goblin.toughness))
        self.assertIn(KW.MOUNTAINWALK, opp_goblin.keyword_abilities)

    def test_goblin_rock_sled(self):
        """GRS doesn't untap during your untap step if it attacked during your last turn.
        GRS can't attack unless defending player controls a Mountain."""
        card = self.g.battlefield('goblin-rock-sled')
        opp_mountain = self.g.battlefield('mountain', owner=1)

        self.g.next_turn()
        self.assertTrue(self.gs.perm_querier.can_attack(card))
        self.g.combat(card, None)
        card.tap()

        self.g.next_turn()
        self.assertTrue(card.is_tapped)

        self.g.next_turn()
        self.assertFalse(card.is_tapped)
        self.assertTrue(self.gs.perm_querier.can_attack(card))
        self.gs.pile_mgr.destroy(opp_mountain)
        self.assertFalse(self.gs.perm_querier.can_attack(card))

    def test_goblin_shrine(self):
        """As long as host is a basic Mountain, all Goblins get +1/+0. When GS LTB, it deals 1 damage to each Goblin"""
        card = self.g.hand('goblin-shrine')
        host = self.g.battlefield('mountain')
        self.g.cast_and_accept(card, host, card.abilities[0])
        goblin = self.g.battlefield('monss-goblin-raiders')  # 1/1
        self.assertEqual(2, goblin.power)
        self.gs.pile_mgr.destroy(card)
        self.assertIn(goblin, self.g.gy[0])

    def test_goblin_wizard(self):
        """{T}: You may put a Goblin permanent card from your hand onto the battlefield.
        {R}: Target Goblin gains protection from white EOT."""
        self.g.clear_hands()
        card = self.g.battlefield('goblin-wizard')
        monss = self.g.hand('monss-goblin-raiders')
        non_goblin = self.g.hand('savannah-lions')
        self.g.mana('R')

        # goblin to board: validate targeting
        eff_spec = card.activated_abilities[0].eff_spec
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertIn(monss, targets)
        self.assertNotIn(non_goblin, targets)

        eff_spec.effect.resolve(self.gs, card, monss)
        self.assertIn(monss, self.gs.boards[0])

        card.activated_abilities[1].eff_spec.effect.resolve(self.gs, card, monss)
        self.assertIn(KW.PROTECTION_FROM_WHITE, monss.keyword_abilities)

    def test_goblins_of_the_flarg(self):
        """When you control a Dwarf, sacrifice this creature."""
        card = self.g.battlefield('goblins-of-the-flarg')
        dwarf = self.g.hand('dwarven-warriors')
        self.g.mana_for(dwarf)

        CastPermanentAction(0, self.gs, dwarf).play()
        self.assertIn(dwarf, self.gs.boards[0])
        self.assertIn(card, self.g.gy[0])

    def test_golgothian_sylex(self):
        """{1}, {T}: Each nontoken permanent with a name originally printed in the Antiquities expansion is sac'ed"""
        card = self.g.battlefield('golgothian-sylex')
        antiquity = self.g.battlefield('wall-of-spears')
        non_antiquity = self.g.battlefield('savannah-lions')
        self.g.mana('W')
        self.g.activate_ability(card.activated_abilities[0])
        self.assertIn(antiquity, self.g.gy[0])
        self.assertNotIn(non_antiquity, self.g.gy[0])

    def test_gosta_dirk(self):
        """First strike Creatures with islandwalk can be blocked as though they didn't have islandwalk."""
        card = self.g.battlefield('gosta-dirk')
        self.g.mana('U', owner=1)
        attacker = self.g.battlefield('segovian-leviathan')  # islandwalker
        blocker = self.g.battlefield('savannah-lions', owner=1)

        self.assertTrue(self.gs.perm_querier.can_block(blocker, attacker))
        self.gs.pile_mgr.destroy(card)
        self.assertFalse(self.gs.perm_querier.can_block(blocker, attacker))

    def test_granite_gargoyle(self):
        """Flying {R}: This creature gets +0/+1 until end of turn."""
        card = self.g.battlefield('granite-gargoyle')
        card.activated_abilities[0].eff_spec.effect.resolve(self.gs, card)
        self.assertEqual((card.props.power, card.props.toughness + 1), (card.power, card.toughness))

        self.g.next_turn()
        self.assertEqual((card.props.power, card.props.toughness), (card.power, card.toughness))

    def test_grapeshot_catapult(self):
        """{T}: This creature deals 1 damage to target creature with flying."""
        card = self.g.battlefield('grapeshot-catapult')
        flier = self.g.battlefield('scryb-sprites')
        non_flier = self.g.battlefield('savannah-lions')

        # validate targeting
        eff_spec = card.activated_abilities[0].eff_spec
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertIn(flier, targets)
        self.assertNotIn(non_flier, targets)

        eff_spec.effect.resolve(self.gs, card, flier)
        self.assertIn(flier, self.g.gy[0])

    def test_grave_robbers(self):
        """{B}, {T}: Exile target artifact card from a graveyard. You gain 2 life."""
        card = self.g.battlefield('grave-robbers')
        l1 = self.g.graveyard('sol-ring')
        l2 = self.g.graveyard('juggernaut', owner=1)
        self.g.graveyard('savannah-lions', owner=1)
        self.g.battlefield('sol-ring')

        # validate targeting
        eff_spec = card.activated_abilities[0].eff_spec
        targets = eff_spec.target_spec.get_targets(self.gs, card, eff_spec)
        self.assertEqual([l1, l2], targets)

        eff_spec.effect.resolve(self.gs, card, l2)
        self.assertIn(l2, self.gs.exiles[1])
        self.assertEqual([22, 20], self.gs.life)

    def test_gravity_sphere(self):
        """All creatures lose flying."""
        card = self.g.battlefield('gravity-sphere')
        flier = self.g.battlefield('serra-angel')
        self.assertNotIn(KW.FLYING, flier.keyword_abilities)

        non_flier = self.g.battlefield('savannah-lions')
        jump = self.g.hand('jump')
        jump.abilities[0].effect.resolve(self.gs, jump, non_flier)
        self.assertNotIn(KW.FLYING, flier.keyword_abilities)

    def test_great_defender(self):
        """Target creature gets +0/+X until end of turn, where X is its mana value."""
        card = self.g.hand('great-defender')
        target = self.g.battlefield('grizzly-bears')
        card.abilities[0].effect.resolve(self.gs, card, target)
        self.assertEqual((2, 4), (target.power, target.toughness))

        self.g.next_turn()
        self.assertEqual((2, 2), (target.power, target.toughness))

    def test_great_wall(self):
        """Creatures with plainswalk can be blocked as though they didn't have plainswalk."""
        card = self.g.battlefield('great-wall')
        self.g.mana('W', owner=1)
        attacker = self.g.battlefield('righteous-avengers')  # plainswalker
        blocker = self.g.battlefield('savannah-lions', owner=1)

        self.assertTrue(self.gs.perm_querier.can_block(blocker, attacker))
        self.gs.pile_mgr.destroy(card)
        self.assertFalse(self.gs.perm_querier.can_block(blocker, attacker))

    def test_greater_realm_of_preservation(self):
        """{1W}: The next time a black or red source of your choice would deal you damage EOT, prevent that damage."""
        card = self.g.battlefield('greater-realm-of-preservation')
        bolt = self.g.hand('lightning-bolt', owner=1)
        self.g.mana('WW')
        self.g.mana('R', owner=1)

        bolt_pipe = AbilityPipeline(1, self.gs, bolt, bolt.abilities[0], targets=[0])
        bolt_pipe.advance()
        self.g.activate_ability(card.activated_abilities[0], bolt)
        bolt_pipe.resolve_ability()
        self.assertEqual([20, 20], self.gs.life)

    def test_greed(self):
        """{B}, Pay 2 life: Draw a card."""
        self.g.clear_hands()
        card = self.g.battlefield('greed')
        self.g.mana('B')
        self.g.activate_ability(card.activated_abilities[0])
        self.assertEqual(18, self.gs.life[0])
        self.assertEqual(1, len(self.gs.hands[0]))

    def test_green_mana_battery(self):
        """{2}, {T}: Put a charge counter on GMB.
        {T}, Remove x charge counters from this artifact: Add {G}, + {G} * x"""
        card = self.g.battlefield('green-mana-battery')
        self.g.mana('BB')
        self.g.activate_ability(card.activated_abilities[0], 0)
        self.assertEqual(1, card.counters.get_count(CHARGE))

        self.g.next_turn()
        self.g.activate_ability(card.activated_abilities[0], 0)
        self.assertEqual(2, card.counters.get_count(CHARGE))

        self.g.next_turn()
        pipeline = AbilityPipeline(0, self.gs, card, card.activated_abilities[1].eff_spec, x_value=2)
        pipeline.advance()
        pipeline.resolve_ability()
        self.assertEqual(0, card.counters.get_count(CHARGE))
        self.assertEqual(3, self.gs.mana_pools[0].available_mana['G'])

    def test_green_ward(self):
        """Enchant creature Enchanted creature has protection from green. This effect doesn't remove this Aura."""
        card = self.g.hand('green-ward')
        host = self.g.battlefield('savannah-lions')
        self.g.cast_and_accept(card, host, card.abilities[0])
        self.assertIn(KW.PROTECTION_FROM_GREEN, host.keyword_abilities)

    def test_guardian_angel(self):
        """Prevent the next X damage that would be dealt to any target EOT.
        EOT, you may pay {1} any time you could cast an instant to prevent the next 1 damage that would be dealt to
        that permanent or player EOT."""
        card = self.g.hand('guardian-angel')  # XW
        self.g.mana('WWWW')
        bolt = self.g.hand('lightning-bolt', owner=1)
        self.g.mana_for(bolt)
        bolt2 = self.g.hand('lightning-bolt', owner=1)
        self.g.mana_for(bolt2)

        pipe = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[0], x_value=1)
        pipe.advance()
        pipe.resolve_ability()

        bolt_pipe = AbilityPipeline(1, self.gs, bolt, bolt.abilities[0], targets=[0])
        bolt_pipe.advance()
        bolt_pipe.resolve_ability()
        self.assertEqual(18, self.gs.life[0])

        pipe2 = self.gs.get_player_emblems(0)[0]
        pipe2.targets = [0]
        pipe2.advance()
        pipe2.resolve_ability()

        bolt_pipe2 = AbilityPipeline(1, self.gs, bolt2, bolt2.abilities[0], targets=[0])
        bolt_pipe2.advance()
        bolt_pipe2.resolve_ability()
        self.assertEqual(16, self.gs.life[0])

    def test_guardian_beast(self):
        """As long as GB is untapped, noncreature artifacts you control can't be enchanted, they have indestructible, &
        other players can't gain control of them. This effect doesn't remove Auras already attached."""
        # TODO: other players can't gain control of them
        card = self.g.battlefield('guardian-beast')
        protected = self.g.battlefield('sol-ring')
        artifact_destroyer = self.g.hand('disenchant')
        artifact_aura = self.g.hand('artifact-possession')
        self.g.mana('BBBWWW')

        self.assertFalse(self.gs.perm_querier.can_target(protected, artifact_aura))
        card.tap()
        self.assertTrue(self.gs.perm_querier.can_target(protected, artifact_aura))

        card.untap()
        destroy_pipeline = AbilityPipeline(0, self.gs, artifact_destroyer, artifact_destroyer.abilities[0],
                                           targets=[protected])
        destroy_pipeline.advance()
        destroy_pipeline.resolve_ability()
        self.assertIn(protected, self.gs.boards[0])

    def test_gwendlyn_di_corci(self):
        """{T}: Target player discards a card at random. Activate only during your turn."""
        card = self.g.battlefield('gwendlyn-di-corci')

        self.g.next_turn()
        self.assertEqual(1, len(self.gs.get_available_activated_abilities(card)))

        self.g.next_turn(True)
        self.assertEqual(0, len(self.gs.get_available_activated_abilities(card)))

        self.g.next_turn(True)
        opp_hand_len = len(self.gs.hands[1])
        self.g.activate_ability(card.activated_abilities[0], 1)
        self.assertEqual(opp_hand_len - 1, len(self.gs.hands[1]))


if __name__ == '__main__':
    unittest.main()
