import unittest

from models.actions.ability_pipeline import AbilityPipeline
from models.actions.cast import CastWithNoSpellEffect
from models.events_all import EndStepEvent, CombatEndEvent, DrawStepEvent, AttackEvent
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

    def test_gaeas_liege(self):
        """As long as GL isn't attacking, PT are each = of Forests you control.
        As long as GL is attacking, PT are each equal = Forests defending player controls.
        {T}: Target land becomes a Forest until GL leaves the battlefield."""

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

    def test_ghost_ship(self):
        """Flying {UUU}: Regenerate this creature."""

    def test_ghosts_of_the_damned(self):
        """{T}: Target creature gets -1/-0 until end of turn."""

    def test_giant_growth(self):
        """Target creature gets +3/+3 until end of turn."""

    def test_giant_shark(self):
        """Islandhome. Whenever GS combats a creature that's been dealt damage this turn, GS gets +2/+0 & trample EOT"""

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

    def test_giant_tortoise(self):
        """This creature gets +0/+3 as long as it's untapped."""

    def test_giant_turtle(self):
        """This creature can't attack if it attacked during your last turn."""

    def test_glasses_of_urza(self):
        """{T}: Look at target player's hand."""

    def test_gloom(self):
        """White spells cost {3} more to cast. Activated abilities of white enchantments cost {3} more to activate."""

    def test_glyph_of_delusion(self):
        """Put X glyph counters on target creature that target Wall blocked this turn; X = power of blocked creature.
        The creature gains 'This creature doesn't untap during your untap step if it has a glyph counter on it' &
        'At your upkeep, remove a glyph counter from this creature.'"""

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

    def test_goblin_balloon_brigade(self):
        """{R}: This creature gains flying until end of turn."""

    def test_goblin_caves(self):
        """Enchant land As long as enchanted land is a basic Mountain, Goblin creatures get +0/+2."""

    def test_goblin_digging_team(self):
        """{T}, Sacrifice this creature: Destroy target Wall."""

    def test_goblin_king(self):
        """Other Goblins get +1/+1 and have mountainwalk."""

    def test_goblin_rock_sled(self):
        """GRS doesn't untap during your untap step if it attacked during your last turn.
        GRS can't attack unless defending player controls a Mountain."""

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

    def test_goblins_of_the_flarg(self):
        """When you control a Dwarf, sacrifice this creature."""

    def test_golgothian_sylex(self):
        """{1}, {T}: Each nontoken permanent with a name originally printed in the Antiquities expansion is sac'ed"""

    def test_gosta_dirk(self):
        """First strike Creatures with islandwalk can be blocked as though they didn't have islandwalk."""

    def test_granite_gargoyle(self):
        """Flying {R}: This creature gets +0/+1 until end of turn."""

    def test_grapeshot_catapult(self):
        """{T}: This creature deals 1 damage to target creature with flying."""

    def test_grave_robbers(self):
        """{B}, {T}: Exile target artifact card from a graveyard. You gain 2 life."""

    def test_gravity_sphere(self):
        """All creatures lose flying."""

    def test_great_defender(self):
        """Target creature gets +0/+X until end of turn, where X is its mana value."""

    def test_great_wall(self):
        """Creatures with plainswalk can be blocked as though they didn't have plainswalk."""

    def test_greater_realm_of_preservation(self):
        """{1W}: The next time a black or red source of your choice would deal you damage EOT, prevent that damage."""

    def test_greed(self):
        """{B}, Pay 2 life: Draw a card."""

    def test_green_mana_battery(self):
        """{2}, {T}: Put a charge counter on GMB.
        {T}, Remove x charge counters from this artifact: Add {G}, + {G} * x"""

    def test_green_ward(self):
        """Enchant creature Enchanted creature has protection from green. This effect doesn't remove this Aura."""

    def test_guardian_angel(self):
        """Prevent the next X damage that would be dealt to any target EOT.
        EOT, you may pay {1} any time you could cast an instant to prevent the next 1 damage that would be dealt to
        that permanent or player EOT."""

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


if __name__ == '__main__':
    unittest.main()
