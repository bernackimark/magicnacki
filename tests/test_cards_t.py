import unittest

from models.actions.ability_pipeline import AbilityPipeline
from models.constants import KW
from models.cost import SacCardCost, CostResult
from models.effects.resolvers_generic import Regenerate
from models.game_card.counter_tokens import HATCHLING, STUN, PLUS_ONE
from models.events_all import CastResolvedEvent, UpkeepEvent, CombatEndEvent, StateBasedEvent
from models.systems.phase import Phase
from tests.exceptions_for_tests import OneOffError, DualLand, TokenError, NeedsTestWritten
from tests.setup_helpers import TestGame


class TestCardsT(unittest.TestCase):
    def setUp(self):
        self.g = TestGame()
        self.gs = self.g.gs

    def test_tablet_of_epityr(self):
        """Whenever an artifact you control dies, {1}: Gain 1 life"""
        self.g.battlefield('tablet-of-epityr')
        self.g.mana('U')
        artifact = self.g.battlefield('sol-ring')
        self.gs.pile_mgr.destroy(artifact)
        pay_1_gain_1 = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(pay_1_gain_1)
        self.assertEqual(21, self.gs.life[0])

    def test_taiga(self):
        """u003ciu003e({T}: Add {R} or {G}.)u003c/iu003e"""
        raise DualLand()

    def test_takklemaggot(self):
        """At host's upkeep, put a -0/-1 counter on host.
        If they can, return T to the battlefield under your control attached to that creature.
        If they can't, return T to the battlefield under your control as a non-Aura enchantment &
        it loses 'enchant creature' and gains 'At host's upkeep, T deals 1 damage to that player.'"""
        card = self.g.hand('takklemaggot')
        self.g.mana('BBBB')
        lions = self.g.battlefield('savannah-lions', owner=1)  # 2/1
        merfolk = self.g.battlefield('merfolk-of-the-pearl-trident')  # 1/1
        wolves = self.g.battlefield('tundra-wolves', owner=1)

        # attach to lions; at lions' upkeep, toughness drops to 0, lions die
        self.g.cast_and_accept(card, lions)
        self.g.next_turn(True)
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.gs.event_mgr.emit(StateBasedEvent())  # <- should I really need to manually trigger this here?
        self.assertIn(lions, self.g.gy[1])

        # two targets remain: merfolk & wolves; choose merfolk;
        # at upkeep, merfolk dies, takkle is auto-attached to wolves (the sole remaining target)
        if not self.gs.pending_choice:
            raise OneOffError()

        attach_to_merfolk = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(attach_to_merfolk)
        self.assertIs(merfolk, card.host)
        self.g.next_turn(True)
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.gs.event_mgr.emit(StateBasedEvent())
        self.assertIn(merfolk, self.g.gy[0])

        # one target remains (still making user select the last remaining target); choose wolves
        # at upkeep, wolves die, takkle becomes a non-aura enchantment
        attach_to_wolves = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(attach_to_wolves)
        self.assertIs(wolves, card.host)
        self.g.next_turn(True)
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.gs.event_mgr.emit(StateBasedEvent())
        self.assertIn(wolves, self.g.gy[1])
        self.assertNotIn('Aura', card.card_sub_types,
                         "Notice how takkle's sub_types print as []; from where does it re-gain its 'Aura'?")

        # at next upkeep of the last host, deal that host 1 damage
        self.g.next_turn()
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual(19, self.gs.life[1])

    def test_tangle_kelp(self):
        """When this TK ETB, tap host.
        Host doesn't untap during its untap step if it attacked during host's last turn."""
        card = self.g.card('tangle-kelp')
        host = self.g.battlefield('grizzly-bears', owner=1)
        self.g.cast_and_accept(card, host)
        self.assertTrue(host.is_tapped)

        self.g.next_turn(True)
        self.assertFalse(host.is_tapped)

        self.g.combat(host, None)

        self.g.next_turn()
        self.assertTrue(host.is_tapped)

    def test_tatanias_song(self):
        """Each non-creature artifact loses all abilities & becomes an artifact creature w PT=MV.
        When TS LTB, this effect continues until end of turn."""
        raise OneOffError()

    def test_tawnoss_coffin(self):
        """You may choose not to untap TC during your untap step.
        3T: Exile target creature and all attached auras. Note the number & kind of counters that were on that creature.
        When TC leaves the battlefield or becomes untapped, return that exiled card to the battlefield under its owner's
        control tapped with the original counters & auras on it."""
        card = self.g.battlefield('tawnoss-coffin')
        aa = card.activated_abilities[0]
        self.g.mana('UUU')
        target = self.g.battlefield('tundra-wolves', owner=1)  # 1/1
        aura = self.g.hand('holy-strength', owner=1)  # +1/+2
        self.g.cast_and_accept(aura, target, aura.abilities[0], owner=1)
        target.counters.add_counter(PLUS_ONE)  # +1/+1

        self.g.activate_ability(aa, target)
        self.assertIn(target, self.gs.exiles[1])

        card.untap()
        self.assertIn(target, self.gs.boards[1])
        self.assertEqual(3, target.power)
        self.assertTrue(target.is_tapped)

    def test_tawnoss_wand(self):
        """{2}, {T}: Target creature with power 2 or less can't be blocked this turn."""
        card = self.g.battlefield('tawnoss-wand')
        target = self.g.battlefield('merfolk-assassin')
        blocker = self.g.battlefield('shivan-dragon', owner=1)
        self.g.battlefield('serra-angel')

        self.g.validate_targeting(card, [target], True)

        self.g.next_turn()
        self.g.activate_ability(card.activated_abilities[0], target)
        self.assertFalse(self.gs.perm_querier.can_block(blocker, target))

        self.g.next_turn()
        self.assertTrue(self.gs.perm_querier.can_block(blocker, target))

    def test_tawnoss_weaponry(self):
        """You may choose not to untap TW during your untap step.
        {2T}: Target creature gets +1/+1 for as long as TW remains tapped."""
        card = self.g.battlefield('tawnoss-weaponry')
        target = self.g.battlefield('grizzly-bears')
        self.g.activate_ability(card.activated_abilities[0], target)
        self.assertEqual((3, 3), (target.power, target.toughness))

        self.g.next_turn()
        self.assertTrue(card.is_tapped)
        leave_tapped = self.gs.pending_choice.get_actions()[1]
        self.gs.choice_mgr.choose(leave_tapped)
        self.assertEqual((3, 3), (target.power, target.toughness))

        self.g.next_turn()
        self.assertTrue(card.is_tapped)
        untap = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(untap)
        self.assertEqual((2, 2), (target.power, target.toughness))

    def test_telekinesis(self):
        """Tap target creature. Prevent all combat damage that would be dealt by that creature this turn.
        It doesn't untap during its controller's next two untap steps."""
        card = self.g.hand('telekinesis')
        target = self.g.battlefield('grizzly-bears', owner=1)

        self.g.next_turn(True)
        self.g.cast_and_accept(card, target)
        self.assertTrue(target.is_tapped)

        self.g.next_turn()
        self.assertTrue(target.is_tapped)

    def test_teleport(self):
        """Cast this spell only during the declare attackers step. Target creature can't be blocked this turn."""
        card = self.g.hand('teleport')
        attacker = self.g.battlefield('grizzly-bears')
        blocker = self.g.battlefield('scryb-sprites', owner=1)
        different_attacker = self.g.battlefield('merfolk-of-the-pearl-trident')

        self.g.next_turn()
        self.g.cast_and_accept(card, attacker)
        self.assertFalse(self.gs.perm_querier.can_block(blocker, attacker))
        self.assertTrue(self.gs.perm_querier.can_block(blocker, different_attacker))

    def test_terror(self):
        """Destroy target nonartifact, nonblack creature. It can't be regenerated."""
        card = self.g.hand('terror')
        target = self.g.battlefield('grizzly-bears', owner=1)
        legal = self.g.battlefield('grizzly-bears')
        self.g.battlefield('juggernaut')  # artifact
        self.g.battlefield('hypnotic-specter')  # black
        self.g.battlefield('solkanar-the-swamp-king')  # multicolored including black

        self.g.validate_targeting(card, [target, legal])

        Regenerate().resolve(self.gs, target, target)
        self.g.cast_and_accept(card, target)
        self.assertIn(target, self.g.gy[1])

    def test_tetravus(self):
        """T enters with 3 +1/+1 counters on it.
        At your upkeep, you may remove X +1/+1 counters from T to create X 1/1
        colorless Tetravite artifact creature tokens, who each fly & "This token can't be enchanted."
        At your upkeep, you may exile any number of tokens created with T to put that many +1/+1 counters on T."""
        card = self.g.hand('tetravus')
        self.g.cast_and_accept(card)
        self.gs.choice_mgr.clear_current()
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        create_2_tokens = self.gs.pending_choice.get_actions()[1]
        self.gs.choice_mgr.choose(create_2_tokens)
        self.assertEqual(2, len(self.gs.card_filter.by_slug('tetravite').result()))
        self.assertEqual(1, card.counters.get_count(PLUS_ONE))

        self.g.next_turn()
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        decline_creating_more_tetravites = self.gs.pending_choice.get_actions()[-1]
        self.gs.choice_mgr.choose(decline_creating_more_tetravites)
        exile_2_tetravites = self.gs.pending_choice.get_actions()[-2]
        self.gs.choice_mgr.choose(exile_2_tetravites)
        self.assertEqual(0, len(self.gs.card_filter.by_slug('tetravite').result()))
        self.assertEqual(3, card.counters.get_count(PLUS_ONE))

    def test_tetsuo_umezawa(self):
        """TU can't be the target of Aura spells. {UBBR}, {T}: Destroy target tapped or blocking creature."""
        card = self.g.card('tetsuo-umezawa')
        aa = card.activated_abilities[0]
        aura = self.g.hand('holy-strength')
        self.g.mana('WWWWUBBR')
        self.assertEqual(0, len(aura.abilities[0].target_spec.get_targets(self.gs, card)))

        self.g.next_turn()
        tapped_target = self.g.battlefield('grizzly-bears')
        tapped_target.tap()
        self.g.activate_ability(aa, tapped_target)
        self.assertIn(tapped_target, self.g.gy[0])

        self.g.next_turn()
        illegal_target = self.g.battlefield('savannah-lions')
        self.assertNotIn(illegal_target, aa.eff_spec.target_spec.get_targets(self.gs, card))

        self.g.next_turn()
        attacker = self.g.battlefield('azure-drake')  # 2/4
        blocker = self.g.battlefield('giant-spider')  # 2/4
        self.g.combat(attacker, blocker)
        self.assertIn(blocker, aa.eff_spec.target_spec.get_targets(self.gs, card))

    def test_the_abyss(self):
        """At each upkeep, destroy target nonartifact creature that player controls of their choice w/o regen"""
        self.g.battlefield('the-abyss')
        bears = self.g.battlefield('grizzly-bears')
        self.g.battlefield('savannah-lions')
        self.g.battlefield('juggernaut', owner=1)
        wolves = self.g.battlefield('tundra-wolves', owner=1)

        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        destroy_bears = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(destroy_bears)
        self.assertIn(bears, self.g.gy[0])

        self.g.next_turn(True)
        Regenerate().resolve(self.gs, wolves, wolves)
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual(1, len(self.gs.pending_choice.get_actions()))  # validate that juggernaut is not a target
        destroy_wolves = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(destroy_wolves)
        self.assertIn(wolves, self.g.gy[1])

    def test_the_brute(self):
        """Enchant creature Enchanted creature gets +1/+0. {RRR}: Regenerate enchanted creature."""
        card = self.g.hand('the-brute')
        host = self.g.battlefield('atog')  # 1/2
        self.g.cast_and_accept(card, host, card.abilities[1])
        self.assertEqual((2, 2), (host.power, host.toughness))

        self.g.activate_ability(card.activated_abilities[0], host)
        bolt = self.g.hand('lightning-bolt')
        self.g.cast_and_accept(bolt, host)
        self.assertIn(host, self.gs.boards[0])

    def test_the_fallen(self):
        """At your upkeep, TF deals 1 damage to each opponent and planeswalker it has dealt damage to this game."""
        card = self.g.battlefield('the-fallen')

        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual([20, 20], self.gs.life)
        self.g.combat(card, None)
        self.assertEqual([20, 20 - card.power], self.gs.life)

        self.g.next_turn()
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual([20, 20 - card.power - 1], self.gs.life)

    def test_the_hive(self):
        """{5}, {T}: Create a 1/1 colorless Insect artifact creature token with flying named Wasp"""
        card = self.g.battlefield('the-hive')
        self.g.activate_ability(card.activated_abilities[0])
        token = self.gs.card_filter.creatures().in_play().result()[0]

        if len(self.gs.card_filter.in_play().artifacts().result()) != 2:
            raise TokenError("Token not appearing as an artifact")

        self.assertEqual(2, len(self.gs.card_filter.in_play().artifacts().result()))
        self.assertEqual((1, 1), (token.power, token.toughness))
        self.assertIn(KW.FLYING, token.keyword_abilities)

    def test_the_rack(self):
        """At opp's upkeep, TR deals X damage to that player, where X is 3 minus the number of cards in their hand."""
        self.g.clear_hands()
        self.g.battlefield('the-rack')

        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual([20, 20], self.gs.life)

        # 2 cards in opp hand; 1 damage
        self.g.next_turn(True)
        self.gs.pile_mgr.draw(1, 2)
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual([20, 19], self.gs.life)

        # 3 cards in opp hand; 0 damage
        self.g.next_turn()
        self.gs.pile_mgr.draw(1)
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual([20, 19], self.gs.life)

    def test_the_tabernacle_at_pendrell_vale(self):
        """All creatures have 'At the beginning of your upkeep, pay {1} or destroy this creature'"""
        card = self.g.card('the-tabernacle-at-pendrell-vale')
        self.gs.event_mgr.register(card.abilities[0].effect, card)
        self.g.battlefield('merfolk-of-the-pearl-trident')
        self.g.battlefield('phantom-monster')
        self.g.mana('UUUU')
        self.gs.event_mgr.emit(UpkeepEvent(0))
        self.assertTrue(len(self.gs.pending_choice.get_actions()))

    def test_the_wretched(self):
        """At combat end, gain control of all creatures blocking TW for as long as you control TW"""
        card = self.g.battlefield('the-wretched')  # 2/5
        blocker = self.g.battlefield('serra-angel', owner=1)

        self.g.next_turn()
        self.gs.combat_mgr.create_combat(card)
        self.gs.combat_mgr.add_blocker(card, blocker)
        self.gs.combat_mgr.handle_damage_step(False)
        self.gs.phase_mgr.set_phase(Phase.COMBAT_END)
        self.assertEqual(0, blocker.owner_id)

        self.gs.pile_mgr.destroy(card)
        self.assertEqual(1, blocker.owner_id)

    def test_thicket_basilisk(self):
        """Whenever TB combats a non-Wall creature, destroy that creature at end of combat."""
        card = self.g.battlefield('thicket-basilisk')  # 2/4
        wall = self.g.battlefield('wall-of-spears', owner=1)  # 2/3
        non_wall = self.g.battlefield('war-mammoth', owner=1)  # 3/3

        self.g.combat(card, wall)
        self.assertIn(wall, self.gs.boards[1])

        self.g.next_turn()
        self.g.combat(card, non_wall)
        self.assertIn(non_wall, self.g.gy[1])

    def test_thoughtlace(self):
        """Target spell or permanent becomes blue. (Mana symbols on that permanent remain unchanged.)"""
        card = self.g.hand('thoughtlace')
        target = self.g.battlefield('atog', owner=1)
        ring = self.g.battlefield('sol-ring')

        self.g.validate_targeting(card, [target, ring])

        self.g.cast_and_accept(card, target)
        self.assertEqual(['U'], target.colors)

        card = self.g.hand('thoughtlace')
        self.g.cast_and_accept(card, ring)
        self.assertEqual(['U'], ring.colors)

    def test_throne_of_bone(self):
        """Whenever a player casts a black spell, you may pay {1}. If you do, you gain 1 life."""
        card = self.g.battlefield('throne-of-bone')
        non = self.g.hand('ancestral-recall', owner=1)
        black = self.g.hand('dark-ritual', owner=1)
        plains = self.g.battlefield('plains')

        self.g.cast_and_accept(non, 1, owner=1)
        self.assertIsNone(self.gs.pending_choice)

        self.g.cast_and_accept(black, owner=1)
        pay_1 = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(pay_1)
        self.assertTrue(plains.is_tapped)
        self.assertEqual([21, 20], self.gs.life)

    def test_time_elemental(self):
        """When TE attacks or blocks, at end of combat, sac it and it deals 5 damage to you.
        {2UU}, {T}: Return target permanent that isn't enchanted to its owner's hand."""
        card = self.g.battlefield('time-elemental')  # 0/2
        aura = self.g.hand('holy-strength', owner=1)
        enchanted = self.g.battlefield('ornithopter', owner=1)
        self.gs.mana_pools[1].add_floating('W', 1)
        self.g.cast_and_accept(aura, enchanted, owner=1, add_lots_of_mana=False)
        unenchanted = self.g.battlefield('merfolk-of-the-pearl-trident', owner=1)

        self.g.validate_targeting(card, [unenchanted, card, aura], True)

        self.g.activate_ability(card.activated_abilities[0], unenchanted)
        self.assertIn(unenchanted, self.gs.hands[1])

        self.g.next_turn()
        self.g.combat(card, None)
        self.gs.phase_mgr.set_phase(Phase.COMBAT_END)
        self.assertIn(card, self.g.gy[0])
        self.assertEqual([15, 20], self.gs.life)

    def test_time_vault(self):
        """This artifact enters tapped. This artifact doesn't untap during your untap step.
        If you would begin your turn while this artifact is tapped, you may: skip that turn & untap this artifact.
        {T}: Take an extra turn after this one."""
        self.g.mana('UUUUUUUUUU')
        card = self.g.battlefield('time-vault')
        self.g.resolve_spell(card, card)
        self.assertTrue(card.is_tapped)

        self.g.next_turn()
        skip_turn_and_untap_tv = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(skip_turn_and_untap_tv)
        self.assertEqual(1, self.gs.player_turn_idx)

        self.g.next_turn(True)
        self.g.activate_ability(card.activated_abilities[0])
        self.gs.phase_mgr.set_phase(Phase.PASS_THE_TURN)
        self.assertEqual(0, self.gs.player_turn_idx)
        self.assertTrue(card.is_tapped)

    def test_time_walk(self):
        """Take an extra turn after this one."""
        raise NeedsTestWritten()

    def test_timetwister(self):
        """Each player shuffles their hand & graveyard into their library, then draws seven cards.
        (Then put Timetwister into its owner's graveyard.)"""
        # this works 1/2 the time
        self.g.mana('UUUUU')
        self.g.gy[0].clear()
        self.g.graveyard('scryb-sprites')
        self.g.graveyard('serra-angel')
        hand_snapshot = self.gs.pile_mgr.hands[0][:]
        self.g.hand('island')
        self.g.hand('island')
        card = self.g.hand('timetwister')

        self.g.cast_and_accept(card)
        self.assertTrue(7, len(self.gs.pile_mgr.hands[0]))
        self.assertIn(card, self.g.gy[0])
        self.assertNotEqual(hand_snapshot, self.gs.pile_mgr.hands[0])

    def test_tivadars_crusade(self):
        """Destroy all Goblins."""
        card = self.g.hand('tivadars-crusade')
        goblin = self.g.battlefield('monss-goblin-raiders')
        opp_goblin = self.g.battlefield('monss-goblin-raiders', owner=1)
        non = self.g.battlefield('grizzly-bears', owner=1)

        self.g.cast_and_accept(card)
        self.assertIn(goblin, self.g.gy[0])
        self.assertIn(opp_goblin, self.g.gy[1])
        self.assertIn(non, self.gs.boards[1])

    def test_tor_wauki(self):
        """{T}: Tor Wauki deals 2 damage to target attacking or blocking creature."""
        card = self.g.battlefield('tor-wauki')
        attacker = self.g.battlefield('grizzly-bears')
        blocker = self.g.battlefield('grizzly-bears', owner=1)
        self.g.battlefield('atog')

        com = self.gs.combat_mgr.create_combat(attacker)
        com.add_blocker(blocker)

        self.g.validate_targeting(card, [attacker, blocker], True)

        self.g.activate_ability(card.activated_abilities[0], blocker)
        self.assertIn(blocker, self.g.gy[1])

        self.gs.combat_mgr.handle_damage_step(False)
        self.assertIn(attacker, self.gs.boards[0])
        self.assertTrue([20, 20], self.gs.life)

    def test_tormods_crypt(self):
        """{T}, Sacrifice this artifact: Exile target player's graveyard."""

    def test_touch_of_darkness(self):
        """One or more target creatures become black until end of turn."""

    def test_tower_of_coireall(self):
        """{T}: Target creature can't be blocked by Walls this turn."""

    def test_tracker(self):
        """{GGT}: T deals damage = its power to target creature. That creature deals damage equal to its power to T."""

    def test_tranquility(self):
        """Destroy all enchantments."""

    def test_transmutation(self):
        """Switch target creature's power and toughness until end of turn."""

    def test_transmute_artifact_1(self):
        """Sac an artifact: tutor an artifact. If that card's MV <= the sacrificed artifact's MV,
        put it onto the battlefield. If >, you may pay {X}, as the difference.
        If you do, put it onto the battlefield.
        If you don't, put it into its owner's graveyard.
        Shuffle."""
        self.gs.pile_mgr.libraries[0].clear()
        self.g.mana('UUUU')
        a2 = self.g.library('colossus-of-sardia')  # MV = 9
        sac = self.g.battlefield('chaos-orb')  # MV = 2
        card = self.g.hand('transmute-artifact')
        pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0],
                                   selected_extra_costs=[SacCardCost(selected_card=sac)],
                                   cost_results=[CostResult([sac])])
        pipeline.advance()
        pipeline.resolve_ability()
        select_a2 = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(select_a2)
        self.assertIn(a2, self.g.gy[0])

    def test_transmute_artifact_2(self):
        """Sac an artifact: tutor an artifact. If that card's MV <= the sacrificed artifact's MV,
        put it onto the battlefield. If >, you may pay {X}, as the difference.
        If you do, put it onto the battlefield.
        If you don't, put it into its owner's graveyard.
        Shuffle."""
        self.gs.pile_mgr.libraries[0].clear()
        self.g.mana('UUUU')
        a1 = self.g.library('sol-ring')  # MV = 1
        sac = self.g.battlefield('chaos-orb')  # MV = 2
        card = self.g.hand('transmute-artifact')
        pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0],
                                   selected_extra_costs=[SacCardCost(selected_card=sac)],
                                   cost_results=[CostResult([sac])])
        pipeline.advance()
        pipeline.resolve_ability()
        select_a1 = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(select_a1)
        self.assertIn(a1, self.gs.boards[0])

    def test_transmute_artifact_3(self):
        """Sac an artifact: tutor an artifact. If that card's MV <= the sacrificed artifact's MV,
        put it onto the battlefield. If >, you may pay {X}, as the difference.
        If you do, put it onto the battlefield.
        If you don't, put it into its owner's graveyard.
        Shuffle."""
        self.gs.pile_mgr.libraries[0].clear()
        self.g.mana('UUUU')
        a1 = self.g.library('basalt-monolith')  # MV = 3
        sac = self.g.battlefield('chaos-orb')  # MV = 2
        card = self.g.hand('transmute-artifact')
        pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0],
                                   selected_extra_costs=[SacCardCost(selected_card=sac)],
                                   cost_results=[CostResult([sac])])
        pipeline.advance()
        pipeline.resolve_ability()
        select_a1 = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(select_a1)
        pay_1_to_put_on_battlefield = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(pay_1_to_put_on_battlefield)
        self.assertIn(a1, self.gs.boards[0])
        self.assertIsNone(self.gs.pending_choice)

    def test_triassic_egg(self):
        """... Sac TE: Choose one. Activate only if there are two or more hatchling counters on this artifact.
        * You may put a creature card from your hand onto the battlefield.
        * Return target creature card from your graveyard to the battlefield."""
        self.gs.hands[0].clear()
        card = self.g.battlefield('triassic-egg')
        card.counters.add_counter(HATCHLING, 2)
        self.assertFalse(any(a.source is card for a in self.gs.add_activated_abilities_from_board()))

        card_in_hand = self.g.hand('grizzly-bears')
        self.g.graveyard('merfolk-of-the-pearl-trident')
        self.assertEqual(2, len(self.gs.add_activated_abilities_from_board()))

        hand_to_battlefield = self.gs.add_activated_abilities_from_board()[0]
        self.g.activate_ability(hand_to_battlefield, card_in_hand)
        self.assertIn(card, self.g.gy[0])
        self.assertIn(card_in_hand, self.gs.boards[0])

    def test_triskelion(self):
        """T ETB with 3 +1/+1 counters on it. Remove a +1/+1 counter from T: It deals 1 damage to any target."""

    def test_tropical_island(self):
        """u003ciu003e({T}: Add {G} or {U}.)u003c/iu003e"""

    def test_tsunami(self):
        """Destroy all Islands."""

    def test_tuknir_deathlock(self):
        """Flying {RG}, {T}: Target creature gets +2/+2 until end of turn."""

    def test_tundra(self):
        """u003ciu003e({T}: Add {W} or {U}.)u003c/iu003e"""

    def test_tunnel(self):
        """Destroy target Wall. It can't be regenerated."""

    def test_twiddle(self):
        """You may tap or untap target artifact, creature, or land."""

    def test_typhoon(self):
        """Typhoon deals damage to each opponent equal to the number of Islands that player controls."""


if __name__ == '__main__':
    unittest.main()
