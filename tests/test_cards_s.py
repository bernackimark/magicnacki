import unittest

from models.actions.ability_pipeline import AbilityPipeline
from models.actions.cast import CastPermanentAction
from models.actions.advance_phase import PassTheTurn
from models.constants import KW, Zone
from models.cost import SacCardCost, SacSelfCost, RemoveCounterCost, PayLifeCost
from models.effects.resolvers_p_to_z import Sindbad
from models.events_all import StateBasedEvent, EndStepEvent, BlockEvent
from models.game_card.counter_tokens import CORPSE, PLUS_ONE
from models.systems.phase import Phase
from tests.exceptions_for_tests import OneOffError, AurasLTBShouldBeRemovedFromHostAurasList, DuplicateRun, \
    AvailableManaOnlyConsidersBasicLands, TargetingMultipleAbilityPipelinePrematureToFinish, LKIError
from tests.setup_helpers import TestGame


class TestCardsS(unittest.TestCase):
    def setUp(self):
        self.g = TestGame()
        self.gs = self.g.gs

    def test_sacrifice(self):
        """Sac a creature to add {B} = to sac'd card MV"""
        mv_5_card = self.g.battlefield('serra-angel')
        card = self.g.hand('sacrifice')
        self.g.mana('B')
        pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0])
        sac = SacCardCost(selected_card=mv_5_card)
        pipeline.cost_results = [sac.pay(self.gs, card)]
        pipeline.finish()
        pipeline.resolve_ability()

        self.assertEqual(5, self.gs.mana_pools[0].available_mana.get('B'))
        self.assertIn(mv_5_card, self.g.gy[0])

    def test_safe_haven(self):
        """{2}, {T}: Exile target creature you control.
        At your upkeep, you may sacrifice SH to return each card exiled by SH to the battlefield."""
        card = self.g.battlefield('safe-haven')
        aa = card.activated_abilities[0]
        target = self.g.battlefield('phantom-monster')
        self.g.mana('BBBBBB')
        self.g.activate_ability(aa, target)
        self.assertIn(target, self.gs.pile_mgr.exiles[0])

        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.gs.pending_choice.get_actions()[0].play()
        self.assertIn(target, self.gs.pile_mgr.boards[0])

    def test_sage_of_lat_nam(self):
        """{T}, Sacrifice an artifact: Draw a card."""
        self.g.clear_hands()
        card = self.g.battlefield('sage-of-lat-nam')
        sac = self.g.battlefield('sol-ring')

        pipe = AbilityPipeline(0, self.gs, card, card.activated_abilities[0].eff_spec,
                               selected_extra_costs=[SacCardCost(selected_card=sac)])
        pipe.advance()
        pipe.resolve_ability()

        self.assertEqual(1, len(self.gs.hands[0]))
        self.assertIn(sac, self.g.gy[0])
        self.assertTrue(card.is_tapped)

    def test_samite_healer(self):
        """{T}: Prevent the next 1 damage that would be dealt to any target this turn."""
        card = self.g.battlefield('samite-healer')
        self.g.activate_ability(card.activated_abilities[0], 0)

        bolt = self.g.hand('lightning-bolt', owner=1)
        self.g.cast_and_accept(bolt, 0, bolt.abilities[0], 1)
        self.assertEqual([18, 20], self.gs.life)

    def test_sandals_of_abdallah(self):
        """{2}, {T}: Target creature gains islandwalk until EOT. When that creature dies this turn, destroy SOA."""
        card = self.g.battlefield('sandals-of-abdallah')
        aa = card.activated_abilities[0]
        target = self.g.battlefield('merfolk-of-the-pearl-trident')
        self.g.mana('UUUUUU')
        self.g.activate_ability(aa, target)
        self.assertIn(KW.ISLANDWALK, target.keyword_abilities)

        self.gs.pile_mgr.destroy(target)
        self.assertIn(card, self.g.gy[0])

    def test_sandstorm(self):
        """Sandstorm deals 1 damage to each attacking creature."""
        card = self.g.hand('sandstorm')
        a1 = self.g.battlefield('merfolk-of-the-pearl-trident', owner=1)
        a2 = self.g.battlefield('savannah-lions', owner=1)
        non = self.g.battlefield('tundra-wolves', owner=1)

        self.g.next_turn(True)
        self.gs.combat_mgr.create_combat(a1)
        self.gs.combat_mgr.create_combat(a2)

        self.g.cast_and_accept(card)
        self.assertIn(a1, self.g.gy[1])
        self.assertIn(a2, self.g.gy[1])
        self.assertNotIn(non, self.g.gy[1])

    def test_savaen_elves(self):
        """{GG}, {T}: Destroy target Aura attached to a land."""
        card = self.g.battlefield('savaen-elves')
        self.g.mana('GG')

        aura = self.g.battlefield('blight')
        swamp = self.g.battlefield('swamp')
        self.g.attach(aura, swamp)

        aura2 = self.g.battlefield('holy-strength')
        creature = self.g.battlefield('grizzly-bears')
        self.g.attach(aura2, creature)

        self.g.validate_targeting(card, [aura], True)

        self.g.activate_ability(card.activated_abilities[0], aura)
        self.assertIn(aura, self.g.gy[0])
        self.assertFalse(aura.host is swamp)

        if aura in swamp.auras:
            raise AurasLTBShouldBeRemovedFromHostAurasList("aura is still in swamp.auras")

        self.assertFalse(aura in swamp.auras)

    def test_savannah(self):
        """u003ciu003e({T}: Add {G} or {W}.)u003c/iu003e"""
        card = self.g.battlefield('savannah')

        self.g.activate_ability(card.activated_abilities[0])
        self.assertEqual(1, self.gs.mana_pools[0].available_mana['G'])
        self.assertEqual(0, self.gs.mana_pools[0].available_mana['W'])

        self.g.next_turn()
        self.g.activate_ability(card.activated_abilities[1])
        self.assertEqual(1, self.gs.mana_pools[0].available_mana['W'])

    def test_scarecrow(self):
        """{6}, {T}: Prevent all damage that would be dealt to you this turn by creatures with flying"""
        card = self.g.battlefield('scarecrow')
        aa = card.activated_abilities[0]
        self.g.mana('UUUUUUUU')
        flier = self.g.battlefield('air-elemental', owner=1)  # 4/4
        non_flier = self.g.battlefield('merfolk-of-the-pearl-trident', owner=1)
        PassTheTurn(0, self.gs).play()
        self.g.activate_ability(aa)
        self.g.combat(flier, None)
        self.g.combat(non_flier, None)
        self.assertEqual(19, self.gs.life[0])

    def test_scarwood_bandits(self):
        """2GT: Unless opponent pays {2}, gain control of target artifact for as long as SB stays on the battlefield ...
        I don't have a great way of adding an opponent's choice at the exact right time, I'm just creating a Listener
        to add a choice to the stack for the opponent"""
        card = self.g.battlefield('scarwood-bandits')
        aa = card.activated_abilities[0]
        target = self.g.battlefield('sol-ring', owner=1)
        self.g.mana('GGG')
        self.g.mana('WW', owner=1)

        self.g.next_turn()
        pipeline = AbilityPipeline(0, self.gs, card, aa.eff_spec, targets=[target])
        pipeline.advance()
        prevent_steal_action = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(prevent_steal_action)
        self.assertEqual(1, target.owner_id)
        self.assertIsNone(self.gs.pending_choice)

        self.g.next_turn()
        pipeline = AbilityPipeline(0, self.gs, card, aa.eff_spec, targets=[target])
        pipeline.advance()
        allow_steal_action = self.gs.pending_choice.get_actions()[-1]
        allow_steal_action.play()
        pipeline.resolve_ability()
        self.assertEqual(0, target.owner_id)

    def test_scarwood_hag(self):
        """{GGGG}, {T}: Target creature gains forestwalk EOT. {T}: Target creature loses forestwalk until EOT."""
        card = self.g.battlefield('scarwood-hag')
        give_aa = card.activated_abilities[0]
        lose_aa = card.activated_abilities[1]
        forest_walker = self.g.battlefield('cat-warriors')
        non_forest_walker = self.g.battlefield('merfolk-of-the-pearl-trident')
        self.g.mana('GGGGGGG')

        self.g.next_turn()
        self.g.activate_ability(give_aa, non_forest_walker)
        self.assertIn(KW.FORESTWALK, non_forest_walker.keyword_abilities)

        self.g.next_turn()
        self.g.activate_ability(lose_aa, forest_walker)
        self.assertNotIn(KW.FORESTWALK, forest_walker.keyword_abilities)

    def test_scavenger_folk(self):
        """{G}, {T}, Sacrifice this creature: Destroy target artifact."""
        card = self.g.battlefield('scavenger-folk')
        target = self.g.battlefield('sol-ring', owner=1)
        other_artifact = self.g.battlefield('juggernaut')
        self.g.battlefield('grizzly-bears')
        self.g.mana('G')

        self.g.validate_targeting(card, [other_artifact, target], True)

        pipe = AbilityPipeline(0, self.gs, card, card.activated_abilities[0].eff_spec, targets=[target],
                               selected_extra_costs=[SacSelfCost()])
        pipe.advance()
        pipe.resolve_ability()
        self.assertIn(target, self.g.gy[1])
        self.assertIn(card, self.g.gy[0])

    def test_scavenging_ghoul(self):
        """At each end step, put a corpse counter on SG for each creature that died this turn.
        Remove a corpse counter from this creature: Regenerate this creature."""
        card = self.g.battlefield('scavenging-ghoul')

        c1 = self.g.battlefield('ironclaw-orcs')
        c2 = self.g.battlefield('orc-general')
        self.gs.pile_mgr.destroy(c1)
        self.gs.pile_mgr.destroy(c2)
        self.gs.phase_mgr.set_phase(Phase.END_STEP)
        self.assertEqual(2, card.counters.get_count(CORPSE))

        self.g.next_turn(True)
        c3 = self.g.battlefield('kobold-taskmaster', owner=1)
        self.gs.pile_mgr.destroy(c3)
        self.gs.phase_mgr.set_phase(Phase.END_STEP)
        self.assertEqual(3, card.counters.get_count(CORPSE))

        pipe = AbilityPipeline(0, self.gs, card, card.activated_abilities[0].eff_spec,
                               selected_extra_costs=[RemoveCounterCost(CORPSE)])
        pipe.advance()
        pipe.resolve_ability()

        self.gs.pile_mgr.destroy(card)
        self.assertIn(card, self.gs.boards[0])

    def test_scrubland(self):
        """u003ciu003e({T}: Add {W} or {B}.)u003c/iu003e"""
        card = self.g.battlefield('scrubland')

        self.g.activate_ability(card.activated_abilities[0])
        self.assertEqual(1, self.gs.mana_pools[0].available_mana['W'])
        self.assertEqual(0, self.gs.mana_pools[0].available_mana['B'])

        self.g.next_turn()
        self.g.activate_ability(card.activated_abilities[1])
        self.assertEqual(1, self.gs.mana_pools[0].available_mana['B'])

    def test_sea_kings_blessing(self):
        """One or more target creatures become blue until end of turn."""
        card = self.g.hand('sea-kings-blessing')
        t1 = self.g.battlefield('grizzly-bears')
        t2 = self.g.battlefield('argothian-pixies', owner=1)

        self.g.cast_and_accept(card, [t1, t2])
        self.assertEqual(['U'], t1.colors)
        self.assertEqual(['U'], t2.colors)

        self.g.next_turn()
        self.assertEqual(['G'], t1.colors)
        self.assertEqual(['G'], t2.colors)

    def test_season_of_the_witch(self):
        """At your upkeep, sac SOTW unless you pay 2 life. At end step,
        destroy all untapped creatures that didn't attack this turn, except for creatures that couldn't attack."""
        self.g.battlefield('season-of-the-witch')
        wall = self.g.battlefield('wall-of-wood')
        has_haste = self.g.battlefield('nether-shadow')
        regular = self.g.battlefield('savannah-lions')
        gy = self.g.gy[0]
        self.gs.phase_mgr.set_phase(Phase.END_STEP)
        self.assertIn(has_haste, gy)
        self.assertNotIn(wall, gy)
        self.assertNotIn(regular, gy)

        self.g.next_turn()
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.gs.pending_choice.get_actions()[0].play()
        self.assertEqual(18, self.gs.life[0])

        self.gs.phase_mgr.set_phase(Phase.END_STEP)
        self.assertIn(regular, gy)
        self.assertNotIn(wall, gy)

    def test_sedge_troll(self):
        """This creature gets +1/+1 as long as you control a Swamp. {B}: Regenerate this creature."""
        card = self.g.battlefield('sedge-troll')
        self.g.battlefield('swamp')

        self.assertEqual((card.props.power + 1, card.props.toughness + 1), (card.power, card.toughness))

        self.g.activate_ability(card.activated_abilities[0])
        self.gs.pile_mgr.destroy(card)
        self.assertIn(card, self.gs.boards[0])
        self.assertTrue(card.is_tapped)

    def test_seeker(self):
        """Host can't be blocked except by artifact creatures and/or white creatures"""
        host = self.g.battlefield('giant-spider')
        card = self.g.battlefield('seeker')
        self.g.attach(card, host)
        ineligible_blocker = self.g.battlefield('grizzly-bears', owner=1)
        eligible_blocker = self.g.battlefield('savannah-lions', owner=1)
        self.assertFalse(self.gs.perm_querier.can_block(ineligible_blocker, host))
        self.assertTrue(self.gs.perm_querier.can_block(eligible_blocker, host))

    def test_sengir_vampire(self):
        """Whenever a creature dealt damage by this creature this turn dies, put a +1/+1 counter on this creature."""
        card = self.g.battlefield('sengir-vampire')  # 4/4
        blocker = self.g.battlefield('wall-of-air', owner=1)  # 1/5
        self.g.combat(card, blocker)

        bolt = self.g.hand('lightning-bolt')
        self.g.cast_and_accept(bolt, blocker, bolt.abilities[0])

        self.assertIn(blocker, self.g.gy[1])

        if card.counters.get_count(PLUS_ONE) > 1:
            raise DuplicateRun()

        self.assertEqual(1, card.counters.get_count(PLUS_ONE))

    def test_sentinel(self):
        """{0}: Change S's base T to 1 + power of target S's combatant. (This effect lasts indefinitely.)"""
        card = self.g.battlefield('sentinel')
        blocker = self.g.battlefield('wall-of-air', owner=1)  # 1/5

        com = self.gs.combat_mgr.create_combat(card)
        com.add_blocker(blocker)
        self.g.activate_ability(card.activated_abilities[0], blocker)
        self.assertEqual(2, card.toughness)

        self.g.next_turn()
        self.assertEqual(2, card.toughness)

    def test_serendib_djinn(self):
        """At your upkeep, sac a land. If you sac an Island, SD deals 3 damage to you.
        When you control no lands, sac SD."""
        self.g.mana('U')
        sd = self.g.battlefield('serendib-djinn')
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        print(self.gs.pending_choice.options[0])
        self.gs.pending_choice.options[0].play()
        self.gs.event_mgr.emit(StateBasedEvent())
        self.assertEqual(17, self.gs.life[0])
        self.assertIn(sd, self.g.gy[0])

    def test_serendib_efreet(self):
        """Flying At the beginning of your upkeep, this creature deals 1 damage to you."""
        card = self.g.battlefield('serendib-efreet')

        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual([19, 20], self.gs.life)

        self.g.next_turn(True)
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual([19, 20], self.gs.life)

    def test_serpent_generator(self):
        """{4}, {T}: Create a 1/1 colorless Snake artifact creature token w
        'Whenever this creature deals damage to a player, that player gets a poison counter.'"""
        self.g.mana('UUUUUUU')
        sg = self.g.battlefield('serpent-generator')
        self.g.activate_ability(sg.activated_abilities[0])
        snake = next(c for c in self.gs.pile_mgr.boards[0] if c.props.slug == 'snake')
        self.assertIn(snake, self.gs.pile_mgr.boards[0])
        PassTheTurn(0, self.gs).play()
        PassTheTurn(1, self.gs).play()
        self.gs.combat_mgr.create_combat(snake)
        self.gs.combat_mgr.handle_damage_step(False)
        self.assertEqual(1, self.gs.score_mgr.poison_counters[1])

    def test_shapeshifter(self):
        """As S ETB, choose a number 0-7. At your upkeep, you may choose a number between 0-7.
        S's power is equal to the last chosen number and its toughness is equal to 7 minus that number."""
        card = self.g.hand('shapeshifter')
        self.g.mana_for(card)

        pipe = AbilityPipeline(0, self.gs, card, card.abilities[0])
        pipe.advance()
        pipe.resolve_ability()

        power_to_1 = self.gs.pending_choice.get_actions()[1]
        self.gs.choice_mgr.choose(power_to_1)
        self.assertEqual((1, 6), (card.power, card.toughness))

        self.g.next_turn(True)
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertIsNone(self.gs.pending_choice)
        self.assertEqual((1, 6), (card.power, card.toughness))

        self.g.next_turn(True)
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        power_to_5 = self.gs.pending_choice.get_actions()[5]
        self.gs.choice_mgr.choose(power_to_5)
        self.assertEqual((5, 2), (card.power, card.toughness))
        self.assertIsNone(self.gs.pending_choice)

    def test_shatter(self):
        """Destroy target artifact."""
        card = self.g.hand('shatter')
        target = self.g.battlefield('sol-ring', owner=1)
        legal = self.g.battlefield('juggernaut')
        self.g.battlefield('grizzly-bears')

        self.g.validate_targeting(card, [legal, target])

        self.g.cast_and_accept(card, target)
        self.assertIn(target, self.g.gy[1])

    def test_shatterstorm(self):
        """Destroy all artifacts. They can't be regenerated."""
        card = self.g.hand('shatterstorm')
        a1 = self.g.battlefield('sol-ring', owner=1)
        a2 = self.g.battlefield('juggernaut')
        non = self.g.battlefield('grizzly-bears', owner=1)

        self.g.cast_and_accept(card)
        self.assertIn(a1, self.g.gy[1])
        self.assertIn(a2, self.g.gy[0])
        self.assertIn(non, self.gs.boards[1])

    def test_shield_wall(self):
        """Creatures you control get +0/+2 until end of turn."""
        card = self.g.hand('shield-wall')
        your_creature = self.g.battlefield('grizzly-bears')
        opp_creature = self.g.battlefield('grizzly-bears', owner=1)

        self.g.cast_and_accept(card)
        self.assertEqual((2, 4), (your_creature.power, your_creature.toughness))
        self.assertEqual((2, 2), (opp_creature.power, opp_creature.toughness))

        self.g.next_turn(True)
        self.assertEqual((2, 2), (your_creature.power, your_creature.toughness))

    def test_shimian_night_stalker(self):
        """All damage that would be dealt to you this turn by target attacking creature is dealt to SNS instead"""
        card = self.g.battlefield('shimian-night-stalker')
        aa = card.activated_abilities[0]
        self.g.mana('BBB')
        attacker = self.g.battlefield('grizzly-bears', owner=1)

        self.g.next_turn(True)
        self.g.validate_targeting(card, [], True)
        self.gs.combat_mgr.create_combat(attacker)
        self.g.validate_targeting(card, [attacker], True)

        self.g.activate_ability(aa, attacker)
        self.gs.combat_mgr.handle_damage_step(False)
        self.assertEqual(2, card.damage_received_this_turn)
        self.assertEqual(20, self.gs.life[0])

    def test_shivan_dragon(self):
        """Flying {R}: This creature gets +1/+0 until end of turn."""
        card = self.g.battlefield('shivan-dragon')  # 5/5
        self.g.mana('RR')
        self.g.activate_ability(card.activated_abilities[0])
        self.g.activate_ability(card.activated_abilities[0])
        self.assertEqual((7, 5), (card.power, card.toughness))

        self.g.next_turn()
        self.assertEqual((5, 5), (card.power, card.toughness))

    def test_silhouette(self):
        """Choose target creature. If a spell or ability that targets that creature would cause a source
        to deal damage to that creature EOT, prevent that damage."""
        raise OneOffError("This requires the damage target to know that the source card/ability/effect is "
                          "explicitly targeting it.")

    def test_simulacrum(self):
        """You gain life = damage dealt to you EOT.
        S deals damage to target creature you control = damage dealt to you EOT."""
        card = self.g.hand('simulacrum')
        shivan = self.g.battlefield('shivan-dragon')  # 5/5
        bears = self.g.battlefield('grizzly-bears', owner=1)
        bolt = self.g.hand('lightning-bolt', owner=1)

        self.g.next_turn()
        self.g.combat(bears, None)  # 2 damage
        self.g.cast_and_accept(bolt, 0, bolt.abilities[0], 1)  # 3 damage
        self.g.cast_and_accept(card)

        self.assertEqual(1, len(self.gs.pending_choice.get_actions()))

        choose_shivan = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(choose_shivan)
        self.assertEqual([20, 20], self.gs.life)
        self.assertIn(shivan, self.g.gy[0])

    def test_sindbad(self):
        """{T}: Draw a card and reveal it. If it isn't a land card, discard it."""
        card = self.g.battlefield('sindbad')
        land_atop_lib = self.g.library('island')
        Sindbad().resolve(self.gs, card, None)
        self.assertIn(land_atop_lib, self.gs.pile_mgr.hands[0])
        non_land_atop_lib = self.g.library('serendib-efreet')
        Sindbad().resolve(self.gs, card, None)
        self.assertIn(non_land_atop_lib, self.g.gy[0])

    def test_singing_tree(self):
        """{T}: Target attacking creature has base power 0 until end of turn."""
        card = self.g.battlefield('singing-tree')
        aura = self.g.battlefield('holy-strength', owner=1)  # 1/2
        host = self.g.battlefield('grizzly-bears', owner=1)  # 2/2
        self.g.cast_and_accept(aura, host, aura.abilities[0], 1)
        self.g.battlefield('shivan-dragon', owner=1)

        self.g.next_turn(True)
        self.gs.combat_mgr.create_combat(host)

        self.g.validate_targeting(card, [host], True)

        self.g.activate_ability(card.activated_abilities[0], host)
        self.gs.combat_mgr.handle_damage_step(False)
        self.assertEqual([19, 20], self.gs.life)

    def test_sinkhole(self):
        """Destroy target land."""
        card = self.g.hand('sinkhole')
        s1 = self.g.battlefield('swamp')
        s2 = self.g.battlefield('swamp')
        maze = self.g.battlefield('maze-of-ith', owner=1)
        self.g.battlefield('grizzly-bears', owner=1)

        self.g.validate_targeting(card, [s1, s2, maze])

        self.g.cast_and_accept(card, maze)
        self.assertIn(maze, self.g.gy[1])

    def test_sirens_call(self):
        """All non-Wall creatures the active player has controlled continuously since BOT must attack.
        Destroy at end step if it didn't attack this turn.
        Cast only during an opponent's turn, before attackers are declared."""
        card = self.g.hand('sirens-call')
        attacker = self.g.battlefield('savannah-lions', owner=1)
        non_attacker = self.g.battlefield('tundra-wolves', owner=1)
        wall = self.g.battlefield('wall-of-brambles', owner=1)
        self.assertFalse(any(a for a in self.gs.available_actions_from_hand()
                             if isinstance(a, AbilityPipeline) and a.source is card))

        self.g.next_turn(True)
        has_sickness = self.g.battlefield('merfolk-of-the-pearl-trident', owner=1)
        self.g.cast_and_accept(card)
        self.g.combat(attacker, None)
        self.gs.event_mgr.emit(EndStepEvent(1))
        self.assertNotIn(attacker, self.g.gy[1])
        self.assertIn(non_attacker, self.g.gy[1])
        self.assertNotIn(wall, self.g.gy[1])
        self.assertNotIn(has_sickness, self.g.gy[1])

    def test_sisters_of_the_flame(self):
        """{T}: Add {R}."""
        card = self.g.battlefield('sisters-of-the-flame')
        self.g.activate_ability(card.activated_abilities[0])
        self.assertTrue(card.is_tapped)
        self.assertEqual(1, self.gs.mana_pools[0].available_mana['R'])

    def test_skull_of_orm(self):
        """{5}, {T}: Return target enchantment card from your graveyard to your hand."""
        card = self.g.battlefield('skull-of-orm')
        self.g.mana('WWWWW')
        aura = self.g.graveyard('holy-strength')
        global_ = self.g.graveyard('bad-moon')
        self.g.graveyard('unholy-strength', owner=1)
        self.g.battlefield('phantasmal-terrain')

        self.g.validate_targeting(card, [aura, global_], True)

        self.g.activate_ability(card.activated_abilities[0], global_)
        self.assertTrue(card.is_tapped)
        self.assertIn(global_, self.gs.hands[0])

    def test_smoke(self):
        """Players can't untap more than one creature during their untap steps."""
        card = self.g.battlefield('smoke')
        c1 = self.g.battlefield('grizzly-bears')
        c2 = self.g.battlefield('scryb-sprites')
        c1.tap()
        c2.tap()

        self.g.next_turn()
        raise OneOffError("The Effect is dumb; it just untaps the first creature it encounters")

    def test_sol_ring(self):
        """{T}: Add {CC}."""
        card = self.g.battlefield('sol-ring')
        self.g.activate_ability(card.activated_abilities[0])
        self.assertTrue(card.is_tapped)
        self.assertEqual(2, self.gs.mana_pools[0].available_mana['C'])

    def test_solkanar_the_swamp_king(self):
        """Whenever a player casts a black spell, you gain 1 life."""
        card = self.g.battlefield('solkanar-the-swamp-king')

        your_black = self.g.hand('hypnotic-specter')
        self.g.cast_and_accept(your_black)
        self.assertEqual([21, 20], self.gs.life)

        non = self.g.hand('giant-growth')
        self.g.cast_and_accept(non, your_black)
        self.assertEqual([21, 20], self.gs.life)

        self.g.next_turn(True)
        opp_black = self.g.hand('dark-ritual', owner=1)
        self.g.cast_and_accept(opp_black, owner=1)
        self.assertEqual([22, 20], self.gs.life)

    def test_sorceress_queen(self):
        """{T}: Target creature other than this creature has base power and toughness 0/2 until end of turn."""
        card = self.g.battlefield('sorceress-queen')
        bears = self.g.battlefield('grizzly-bears')  # 2/2
        aura = self.g.hand('holy-strength')  # +1/+2
        self.g.cast_and_accept(aura, bears)
        wolves = self.g.battlefield('tundra-wolves', owner=1)

        self.g.validate_targeting(card, [bears, wolves], True)

        self.g.activate_ability(card.activated_abilities[0], bears)
        self.assertEqual((1, 4), (bears.power, bears.toughness))

    def test_sorrows_path_blockers_can_swap(self):
        """{T}: Choose two target blocking creatures controlled by opp. If each of those creatures could block the
        creature that the other is blocking, each blocks other's attacker.
        Whenever this land becomes tapped, it deals 2 damage to you and each creature you control."""
        card = self.g.battlefield('sorrows-path')
        aa = card.activated_abilities[0]
        a1 = self.g.battlefield('azure-drake')  # 2/4 flier
        a2 = self.g.battlefield('giant-spider')  # 2/4 non-flier
        b1 = self.g.battlefield('wall-of-air', owner=1)  # 1/5 flier
        b2 = self.g.battlefield('shivan-dragon', owner=1)  # 5/5 flier

        self.g.next_turn()
        self.gs.combat_mgr.create_combat(a1)
        self.gs.combat_mgr.add_blocker(a1, b1)
        self.gs.combat_mgr.create_combat(a2)
        self.gs.combat_mgr.add_blocker(a2, b2)

        self.g.activate_ability(card.activated_abilities[0], [b1, b2])

        self.gs.combat_mgr.handle_damage_step(False)

        if a1 not in self.g.gy[0]:
            raise OneOffError("[* see resolvers.SorrowsPath() ..."
                              "CanBlockRule(BaseRule), a card already blocking gets permission = False]")

        self.assertIn(a1, self.g.gy[0])
        self.assertNotIn(a2, self.g.gy[0])

    def test_sorrows_path_blockers_cannot_swap(self):
        """{T}: Choose two target blocking creatures controlled by opp. If each of those creatures could block the
        creature that the other is blocking, each blocks other's attacker.
        Whenever this land becomes tapped, it deals 2 damage to you and each creature you control."""
        card = self.g.battlefield('sorrows-path')
        aa = card.activated_abilities[0]
        a1 = self.g.battlefield('azure-drake')  # 2/4 flier
        a2 = self.g.battlefield('air-elemental')  # 4/4 flier
        b1 = self.g.battlefield('tundra-wolves', owner=1)  # 1/1 non-flier, making the blocker swap illegal
        b2 = self.g.battlefield('shivan-dragon', owner=1)  # 5/5 flier

        self.g.next_turn()
        self.gs.combat_mgr.create_combat(a1)
        self.gs.combat_mgr.add_blocker(a1, b1)
        self.gs.combat_mgr.create_combat(a2)
        self.gs.combat_mgr.add_blocker(a2, b2)

        pipeline = AbilityPipeline(0, self.gs, card, aa.eff_spec)
        pipeline.advance()
        choose_bears = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(choose_bears)
        choose_dragon = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(choose_dragon)
        pipeline.resolve_ability()

        self.gs.combat_mgr.handle_damage_step(False)
        self.assertEqual([a2], self.g.gy[0])
        self.assertEqual([b1], self.g.gy[1])

    def test_sorrows_path_any_tap_deals_damage(self):
        """... Whenever this land becomes tapped, it deals 2 damage to you and each creature you control.
        Testing this happens even when its primary ability isn't used"""
        card = self.g.battlefield('sorrows-path')
        creature = self.g.battlefield('scryb-sprites')
        card.tap()
        self.assertIn(creature, self.g.gy[0])
        self.assertEqual(18, self.gs.life[0])

    def test_soul_net(self):
        self.g.battlefield('soul-net')
        creature = self.g.battlefield('grizzly-bears')
        bolt = self.g.card('lightning-bolt')
        self.g.cast_and_accept(bolt, creature, bolt.abilities[0])
        self.assertTrue(any(a.description.startswith('Pay ') for a in self.gs.pending_choice.get_actions()))

    def test_spectral_cloak(self):
        """Enchanted creature has shroud as long as it's untapped. (It can't be the target of spells or abilities.)"""
        creature = self.g.battlefield('giant-spider')  # 4/4
        bolt = self.g.hand('lightning-bolt')

        self.g.validate_targeting(bolt, [creature, 0, 1])

        spectral_cloak = self.g.battlefield('spectral-cloak')
        self.g.attach(spectral_cloak, creature)

        self.g.validate_targeting(bolt, [0, 1])

    def test_spell_blast(self):
        """Counter target spell with mana value X. (For example, if that spell's mana cost is {3UU}, X is 5.)"""
        self.gs.hands[0].clear()
        card = self.g.hand('spell-blast')  # casting_cost = XU
        self.g.mana('UU')
        large_card = self.g.hand('shivan-dragon', owner=1)
        small_card = self.g.hand('monss-goblin-raiders', owner=1)

        self.g.next_turn(True)
        self.gs.action_stack.push(CastPermanentAction(1, self.gs, large_card), self.gs)
        self.assertEqual(0, self.gs.action_on_idx)
        print('A', self.gs.available_actions_from_hand())
        self.assertFalse(any(a.source is card for a in self.gs.available_actions_from_hand()))
        self.gs.action_stack.clear_()

        self.g.next_turn()
        self.gs.action_stack.push(CastPermanentAction(1, self.gs, small_card), self.gs)
        self.assertEqual(0, self.gs.action_on_idx)
        self.assertTrue(any(a.source is card for a in self.gs.available_actions_from_hand()))

    def test_spinal_villain(self):
        """{T}: Destroy target blue creature."""
        card = self.g.battlefield('spinal-villain')
        merfolk = self.g.battlefield('merfolk-assassin')
        self.g.battlefield('sunken-city')
        self.g.battlefield('grizzly-bears')
        opp_blue = self.g.battlefield('merfolk-of-the-pearl-trident', owner=1)

        self.g.validate_targeting(card, [merfolk, opp_blue], True)

        self.g.activate_ability(card.activated_abilities[0], opp_blue)
        self.assertTrue(card.is_tapped)
        self.assertIn(opp_blue, self.g.gy[1])

    def test_spirit_link(self):
        """Whenever enchanted creature deals damage, you gain that much life"""
        host = self.g.battlefield('giant-spider')  # 4/4
        spirit_link = self.g.battlefield('spirit-link')
        self.g.attach(spirit_link, host)
        self.gs.apply_damage(host, 4, 1, is_combat=True)
        self.assertEqual(24, self.gs.life[0])

    def test_sprit_shackle(self):
        """Whenever enchanted creature becomes tapped, put a -0/-2 counter on it"""
        host = self.g.battlefield('giant-spider')  # 4/4
        spirit_shackle = self.g.battlefield('spirit-shackle')
        self.g.attach(spirit_shackle, host)
        host.tap()
        self.assertEqual(2, host.toughness)

    def test_spiritual_sanctuary(self):
        """At the beginning of each player's upkeep, if that player controls a Plains, they gain 1 life."""
        card = self.g.battlefield('spiritual-sanctuary')

        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual([20, 20], self.gs.life)

        self.g.next_turn(True)
        self.g.battlefield('scrubland', owner=1)
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual([20, 21], self.gs.life)

        self.g.next_turn(True)
        self.g.battlefield('savannah')
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual([21, 21], self.gs.life)

    def test_spitting_slug_is_blocked(self):
        """Whenever SS is blocked, {1G} to grant SS first strike EOT, else each blocker gains first strike EOT"""
        card = self.g.battlefield('spitting-slug')  # 2/4
        blocker1 = self.g.battlefield('merfolk-of-the-pearl-trident', owner=1)  # 1/1
        blocker2 = self.g.battlefield('monss-goblin-raiders')  # 1/1
        self.gs.event_mgr.emit(BlockEvent(card, blocker1))
        self.gs.event_mgr.emit(BlockEvent(card, blocker2))
        self.assertIn('First Strike', blocker1.keyword_abilities)
        self.assertIn('First Strike', blocker2.keyword_abilities)

    def test_spitting_slug_is_blocker(self):
        """Whenever SS blocks, {1G} to grant SS first strike EOT, else attacker gains first strike EOT"""
        card = self.g.battlefield('spitting-slug')  # 2/4
        self.g.mana('GG')
        attacker = self.g.battlefield('phantom-monster', owner=1)  # 3/3
        self.gs.event_mgr.emit(BlockEvent(attacker, card))
        grant_fs_to_ss = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(grant_fs_to_ss)
        self.assertIn('First Strike', card.keyword_abilities)

    def test_staff_of_zegon(self):
        """{3}, {T}: Target creature gets -2/-0 until end of turn."""
        card = self.g.battlefield('staff-of-zegon')
        target = self.g.battlefield('grizzly-bears')
        self.g.activate_ability(card.activated_abilities[0], target)
        self.assertEqual((0, 2), (target.power, target.toughness))

        self.g.next_turn()
        self.assertEqual((2, 2), (target.power, target.toughness))

    def test_standing_stones(self):
        """{1}, {T}, Pay 1 life: Add one mana of any color."""
        card = self.g.battlefield('standing-stones')
        island = self.g.battlefield('island')

        pipe = AbilityPipeline(0, self.gs, card, card.activated_abilities[0].eff_spec,
                               selected_extra_costs=[PayLifeCost()])
        pipe.advance()
        pipe.resolve_ability()

        self.assertTrue(island.is_tapped)
        self.assertTrue(card.is_tapped)
        self.assertEqual([19, 20], self.gs.life)
        self.assertEqual(1, sum(self.gs.mana_pools[0].available_mana.values()))

    def test_stangg(self):
        """When S enters, create Stangg Twin, a legendary 3/4 red and green Human Warrior creature token.
        Exile that token when S leaves the battlefield. Sacrifice S when that token leaves the battlefield."""
        card = self.g.battlefield('stangg')
        self.g.resolve_spell(card)
        stangg_twin = next(c for c in self.gs.card_filter.on_player_board(0).result() if c is not card)
        self.assertIn(stangg_twin, self.gs.pile_mgr.boards[0])
        self.gs.pile_mgr.destroy(card)
        self.assertNotIn(stangg_twin, self.gs.pile_mgr.boards[0])

        card = self.g.battlefield('stangg')
        self.g.resolve_spell(card)
        stangg_twin = next(c for c in self.gs.card_filter.on_player_board(0).result() if c is not card)
        self.gs.pile_mgr.destroy(stangg_twin)
        self.assertNotIn(card, self.gs.pile_mgr.boards[0])

    def test_stasis(self):
        """Players skip their untap steps. At your upkeep, pay {U} or sac Stasis."""
        card = self.g.battlefield('stasis')
        self.g.mana('U')
        tapped_card = self.g.battlefield('nether-void')
        tapped_card.tap()
        self.g.battlefield('grizzly-bears')

        self.g.next_turn()  # this gets us to Upkeep; don't set phase to Upkeep again
        self.assertTrue(tapped_card.is_tapped)

        sac_stasis = self.gs.pending_choice.get_actions()[1]
        self.gs.choice_mgr.choose(sac_stasis)
        self.assertIn(card, self.g.gy[0])
        self.assertIsNone(self.gs.pending_choice, "Too many PayManaOr('U', SacSelf()) are being created")

        self.g.next_turn()
        self.assertFalse(tapped_card.is_tapped)

    def test_steal_artifact(self):
        """Enchant artifact You control enchanted artifact."""
        card = self.g.hand('steal-artifact')
        ring = self.g.battlefield('sol-ring', owner=1)
        self.g.battlefield('grizzly-bears', owner=1)
        self.g.battlefield('juggernaut')

        self.g.validate_targeting(card, [ring])

        self.g.cast_and_accept(card, ring)
        self.assertEqual(0, ring.owner_id)

    def test_stone_calendar(self):
        """Spells you cast cost {1} less to cast."""
        self.g.clear_hands()
        self.g.mana('G')
        bears = self.g.hand('grizzly-bears')
        self.gs.phase_mgr.set_phase(Phase.MAIN)
        self.assertEqual(0, len(self.gs.available_actions_from_hand()))

        self.g.battlefield('stone-calendar')
        self.assertEqual(1, len(self.gs.available_actions_from_hand()))

    def test_stone_giant(self):
        """{T}: Target creature you control with toughness < SG's power gains flying EOT. Destroy target at end step."""
        card = self.g.card('stone-giant')  # 3/4
        aa = card.activated_abilities[0]
        legal_target = self.g.battlefield('grizzly-bears')  # 2/2
        illegal_target = self.g.battlefield('sengir-vampire')  # 4/4
        self.assertIn(legal_target, aa.eff_spec.target_spec.get_targets(self.gs, card))
        self.assertNotIn(illegal_target, aa.eff_spec.target_spec.get_targets(self.gs, card))

        self.g.activate_ability(aa, legal_target)
        self.assertIn(KW.FLYING, legal_target.keyword_abilities)
        self.gs.event_mgr.emit(EndStepEvent(0))
        self.assertEqual(legal_target.zone, Zone.GRAVEYARD)

    def test_stone_rain(self):
        """Destroy target land."""
        card = self.g.hand('stone-rain')
        target = self.g.battlefield('maze-of-ith', owner=1)
        your_land = self.g.battlefield('library-of-alexandria')
        self.g.battlefield('sol-ring')

        self.g.validate_targeting(card, [target, your_land])

        self.g.cast_and_accept(card, target)
        self.assertIn(target, self.g.gy[1])

    def test_storm_seeker(self):
        """SS deals damage to target player equal to the number of cards in that player's hand"""
        card = self.g.hand('storm-seeker')
        self.g.cast_and_accept(card, 1)
        self.assertEqual(13, self.gs.life[1])

    def test_storm_world(self):
        """At each player's upkeep, SW deals X damage to that player; X = 4 - number of cards in their hand"""
        self.g.clear_hands()
        card = self.g.battlefield('storm-world')

        # 1 card in hand; 3 damage
        self.gs.pile_mgr.draw(0)
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual([17, 20], self.gs.life)

        # 0 cards in hand; 4 damage
        self.g.next_turn(True)
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual([17, 16], self.gs.life)

        # > 4 cards in hand; no damage
        self.g.next_turn(True)
        self.gs.pile_mgr.draw(0, 6)
        self.assertEqual([17, 16], self.gs.life)

    def test_stream_of_life(self):
        """Target player gains X life."""
        card = self.g.hand('stream-of-life')  # XG
        self.g.mana('GGG')
        self.g.cast_and_accept(card, 0, x_value=2)
        self.assertEqual([22, 20], self.gs.life)

    def test_strip_mine(self):
        """{T}: Add {C}. {T}, Sacrifice this land: Destroy target land."""
        card = self.g.battlefield('strip-mine')

        self.g.activate_ability(card.activated_abilities[0])
        self.assertTrue(card.is_tapped)
        self.assertEqual(1, self.gs.mana_pools[0].available_mana['C'])

        self.g.next_turn()
        l1 = self.g.battlefield('library-of-alexandria', owner=1)
        l2 = self.g.battlefield('mishras-factory', owner=1)
        l3 = self.g.battlefield('taiga')
        self.g.battlefield('grizzly-bears')

        self.g.validate_targeting(card, [l1, l2, l3, card], True, 1)

        pipe = AbilityPipeline(0, self.gs, card, card.activated_abilities[1].eff_spec, targets=[l1],
                               selected_extra_costs=[SacSelfCost()])
        pipe.advance()
        pipe.resolve_ability()
        self.assertIn(l1, self.g.gy[1])

    def test_su_chi(self):
        """When this creature dies, add {CCCC}."""
        card = self.g.battlefield('su-chi')
        self.gs.pile_mgr.destroy(card)
        self.assertEqual(4, self.gs.mana_pools[0].available_mana['C'])

    def test_subdue(self):
        """Prevent all combat damage that would be dealt by target creature EOT.
        That creature gets +0/+X until end of turn, where X is its mana value."""
        card = self.g.hand('subdue')
        target = self.g.battlefield('shivan-dragon', owner=1)  # 5/5 mv=6

        self.g.next_turn(True)
        self.g.cast_and_accept(card, target)

        self.g.combat(target, None)
        self.assertEqual([20, 20], self.gs.life)
        self.assertEqual((5, 11), (target.power, target.toughness))

    def test_sunastian_falconer(self):
        """{T}: Add {CC}."""
        card = self.g.card('sunastian-falconer')
        self.g.activate_ability(card.activated_abilities[0])
        self.assertTrue(card.is_tapped)
        self.assertEqual(2, self.gs.mana_pools[0].available_mana['C'])

    def test_sunglasses_of_urza(self):
        """You may spend white mana as though it were red mana."""
        raise AvailableManaOnlyConsidersBasicLands()

    def test_sunken_city(self):
        """At the beginning of your upkeep, sacrifice this enchantment unless you pay {UU}. Blue creatures get +1/+1."""
        card = self.g.battlefield('sunken-city')
        i1 = self.g.battlefield('island')
        i2 = self.g.battlefield('island')
        merfolk = self.g.battlefield('merfolk-of-the-pearl-trident')  # 1/1
        sprites = self.g.battlefield('scryb-sprites')  # not blue

        self.assertEqual((2, 2), (merfolk.power, merfolk.toughness))
        self.assertEqual((1, 1), (sprites.power, sprites.toughness))

        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        pay_uu = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(pay_uu)

        self.g.next_turn(True)
        self.assertIsNone(self.gs.pending_choice)

        self.g.next_turn(True)
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        sac_city = self.gs.pending_choice.get_actions()[1]
        self.gs.choice_mgr.choose(sac_city)

        self.assertIn(card, self.g.gy[0])
        self.assertEqual((1, 1), (merfolk.power, merfolk.toughness))

    def test_sword_of_the_ages(self):
        """{T}, Sac SOTA & any number of your creatures: SOTA deals X damage to any target,
        X = total power of the sac'ed creatures. Exile SOTA and those creature cards."""
        card = self.g.battlefield('sword-of-the-ages')
        c1 = self.g.battlefield('tundra-wolves')  # 1/1
        c2 = self.g.battlefield('savannah-lions')  # 2/1
        target = self.g.battlefield('phantom-monster', owner=1)  # 3/3

        pipeline = AbilityPipeline(0, self.gs, card, card.activated_abilities[0].eff_spec, targets=[target],
                                   selected_extra_costs=[SacCardCost(selected_card=c1), SacCardCost(selected_card=c2)])
        pipeline.advance()
        pipeline.resolve_ability()
        self.assertIn(card, self.gs.exiles[0])
        self.assertIn(c2, self.gs.exiles[0])
        self.assertIn(target, self.g.gy[1])

    def test_swords_to_plowshares(self):
        """Exile target creature. Its controller gains life equal to its power."""
        card = self.g.hand('swords-to-plowshares')
        aura = self.g.hand('giant-growth')  # +3/+3
        lions = self.g.battlefield('savannah-lions')  # 2/1
        self.g.cast_and_accept(aura, lions)

        self.g.cast_and_accept(card, lions)
        self.assertIn(lions, self.gs.exiles[0])
        self.assertIn(aura, self.g.gy[0])

        if self.gs.life != [25, 20]:
            raise LKIError()

        self.assertEqual([25, 20], self.gs.life)

    def test_sylvan_library_2(self):
        """At your draw step, you may draw two additional cards.
        For each card beyond the first, pay 4 life or put the card on top of your library.
        This test draws 2 cards"""
        self.gs.hands[0].clear()
        self.gs.pile_mgr.libraries[0].clear()
        self.g.battlefield('sylvan-library')
        self.g.library('alabaster-potion')
        self.g.library('blue-elemental-blast')
        c3 = self.g.library('colossus-of-sardia')

        self.g.next_turn()
        self.gs.phase_mgr.set_phase(Phase.DRAW)
        yes_draw_extra_cards = self.gs.pending_choice.get_actions()[0]
        yes_draw_extra_cards.play()  # there are now a total of three cards drawn
        self.assertEqual(3, len(self.gs.hands[0]))

        draw_c2 = self.gs.pending_choice.get_actions()[1]
        self.gs.choice_mgr.choose(draw_c2)  # select blue-elemental-blast as the normal card drawn

        select_c1 = self.gs.pending_choice.get_actions()[1]
        self.gs.choice_mgr.choose(select_c1)  # select alabaster-potion as the card you want to engage with
        add_to_hand_for_4_life = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(add_to_hand_for_4_life)  # keep alabaster-potion in hand, decrement 4 life
        self.assertEqual(16, self.gs.life[0])

        select_c3 = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(select_c3)  # select colossus-of-sardia as the card you want to engage with (it's the only remaining card)
        place_atop_library = self.gs.pending_choice.get_actions()[-1]
        self.gs.choice_mgr.choose(place_atop_library)  # place colossus-of-sardia atop the library
        self.assertEqual(c3, self.gs.pile_mgr.libraries[0][0])

        self.assertIsNone(self.gs.pending_choice)

    def test_sylvan_paradise(self):
        """One or more target creatures become green until end of turn."""
        raise TargetingMultipleAbilityPipelinePrematureToFinish()

    def test_syphon_soul(self):
        """SS deals 2 damage to each other player. You gain life equal to the damage dealt this way."""
        card = self.g.hand('syphon-soul')
        card.abilities[0].effect.resolve(self.gs, card, 1)
        self.assertEqual([22, 18], self.gs.life)


if __name__ == '__main__':
    unittest.main()
