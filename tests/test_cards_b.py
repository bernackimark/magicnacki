import unittest

from models.actions.ability_pipeline import AbilityPipeline
from models.actions.cast import CastPermanentAction
from models.game_card.counter_tokens import STUN, CHARGE
from models.effects.resolvers_a_to_e import BloodLust
from models.systems.phase import Phase
from tests.exceptions_for_tests import DuplicateRun, DualLand, CombosToBecomeSuccessiveTargeting, SequencingIssue, \
    NeedsTestWritten, TokenError, AllowedActivatorsError
from tests.setup_helpers import TestGame


class TestCardsB(unittest.TestCase):
    def setUp(self):
        self.g = TestGame()
        self.gs = self.g.gs

    def test_backdraft(self):
        """Choose a player who cast one or more sorcery spells this turn. B deals damage to that player =
        1/2 damage (rounded down) dealt by one of those sorceries."""
        self.gs.hands[0].clear()
        self.g.mana('RR')
        self.g.mana('RRRR', owner=1)
        card = self.g.hand('backdraft')

        # not castable; no one has played a sorcery this turn
        self.gs.action_on_idx = 0
        castable_cards = {a.source for a in self.gs.available_actions_from_hand() if isinstance(a, AbilityPipeline)}
        self.assertNotIn(card, castable_cards)

        self.g.next_turn(True)

        # Player #1 deals 4 damage via sorcery (and 2 to itself)
        s1 = self.g.hand('eternal-flame', owner=1)
        self.g.cast_and_accept(s1, 0, s1.abilities[0], 1)

        if self.gs.life != [16, 18]:
            raise DuplicateRun()

        self.assertEqual([16, 18], self.gs.life)

        # Player #1 deals 9 damage via sorcery (and 5 to itself)
        s2 = self.g.hand('eternal-flame', owner=1)
        self.g.mana('RRRRR', owner=1)
        self.g.cast_and_accept(s2, 0, s2.abilities[0], 1, False)
        self.assertEqual([7, 13], self.gs.life)

        # force the action back onto P# 0
        self.gs.action_on_idx = 0

        # spell is now castable
        castable_cards = {a.source for a in self.gs.available_actions_from_hand()}
        self.assertIn(card, castable_cards)

        # cast Backdraft
        pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[1])
        pipeline.advance()
        pipeline.resolve_ability()

        # options are to deal 4//2 or 9//2 damage to Player #1 (the options are sorted by p_id, damage); deal 9//2
        deal_4_damage = self.gs.pending_choice.get_actions()[1]
        self.gs.choice_mgr.choose(deal_4_damage)
        self.assertEqual([7, 9], self.gs.life)

    def test_backfire(self):
        """Whenever host deals damage to you, this Aura deals that much damage to that creature's controller."""
        card = self.g.battlefield('backfire')
        host = self.g.battlefield('tundra-wolves', owner=1)  # 1/1
        self.g.attach(card, host)

        self.g.next_turn(True)
        self.g.combat(host, None)
        self.assertEqual([19, 19], self.gs.life)

    def test_backfire_your_own_creature(self):
        """Whenever host deals damage to you, this Aura deals that much damage to that creature's controller."""
        # This is a negative test; just ensuring that is host deals damage to another party, the effect doesn't trigger
        card = self.g.battlefield('backfire')
        host = self.g.battlefield('tundra-wolves')  # 1/1
        self.g.attach(card, host)
        self.g.combat(host, None)
        self.assertEqual([20, 19], self.gs.life)

    def test_bad_moon(self):
        """Black creatures get +1/+1."""
        card = self.g.battlefield('bad-moon')
        black = self.g.battlefield('hypnotic-specter')  # 2/2
        non_black = self.g.battlefield('savannah-lions')  # 2/1

        self.assertEqual((3, 3), (black.power, black.toughness))
        self.assertEqual((2, 1), (non_black.power, non_black.toughness))

        self.gs.pile_mgr.destroy(card)
        self.assertEqual((2, 2), (black.power, black.toughness))

    def test_badlands(self):
        """({T}: Add {B} or {R})"""
        raise DualLand()

    def test_balance(self):
        """The player who owns more lands must sac lands down to the count owned by the player with the fewest;
        Discard in the same manner for cards in hand; sac in the same manner for creatures;
        If a player has no cards in that cat, all are disposed; if the players are tied, move to the next category"""
        self.g.clear_hands()

        # Lands: [3, 1]; Hand: [0, 1]; Creatures: [1, 1]
        bears = self.g.hand('grizzly-bears', owner=1)
        swamp = self.g.battlefield('swamp')
        mountain = self.g.battlefield('mountain')
        plains = self.g.battlefield('plains')
        self.g.mana('BRW')
        self.g.mana('G', owner=1)
        self.g.battlefield('savannah-lions')
        self.g.battlefield('scryb-sprites', owner=1)

        card = self.g.hand('balance')
        pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0])
        pipeline.advance()
        pipeline.resolve_ability()
        self.assertNotIn(card, self.gs.hands[0])

        keep_swamp = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(keep_swamp)
        self.assertIn(swamp, self.gs.boards[0])
        self.assertIn(mountain, self.g.gy[0])
        self.assertIn(plains, self.g.gy[0])

        self.assertEqual(0, len(self.gs.hands[0]))

        self.assertNotIn(bears, self.gs.hands[1])
        self.assertIsNone(self.gs.pending_choice)

    def test_ball_lightning(self):
        """At the beginning of the end step, sac BL."""
        card = self.g.hand('ball-lightning')
        self.g.mana('RRR')
        CastPermanentAction(0, self.gs, card).play()
        self.assertTrue(self.gs.perm_querier.can_attack(card))

        self.gs.phase_mgr.set_phase(Phase.END_STEP)
        self.assertIn(card, self.g.gy[0])

    def test_banshee(self):
        """{X}, {T}: B deals X//2 to any target & roundup(X/2) to you."""
        card = self.g.battlefield('banshee')
        self.g.mana('BBBBB')
        self.g.activate_ability(card.activated_abilities[0], 1, x_value=5)

        self.assertEqual([17, 18], self.gs.life)

    def test_barls_cage(self):
        """{3}: Tap & add a stun counter to target creature"""
        card = self.g.battlefield('barls-cage')
        self.g.mana('UUU')
        aa = card.activated_abilities[0]
        target = self.g.battlefield('scryb-sprites', owner=1)
        self.g.activate_ability(aa, target)
        self.assertTrue(target.is_tapped)
        self.assertEqual(1, target.counters.get_count(STUN))

    def test_bartel_runeaxe(self):
        """Vigilance Bartel Runeaxe can't be the target of Aura spells."""
        card = self.g.battlefield('bartel-runeaxe')
        aura = self.g.hand('holy-strength')
        bolt = self.g.hand('lightning-bolt')
        self.assertFalse(self.gs.perm_querier.can_target(card, aura, eff_spec=aura.abilities[0]))
        self.assertTrue(self.gs.perm_querier.can_target(card, bolt, eff_spec=bolt.abilities[0]))

    def test_basalt_monolith(self):
        """This artifact doesn't untap during your untap step. {T}: Add {CCC}. {3}: Untap this artifact."""
        card = self.g.battlefield('basalt-monolith')
        self.g.activate_ability(card.activated_abilities[0], 0)
        self.assertEqual(3, self.gs.mana_pools[0].available_mana['C'])

        self.g.next_turn()
        self.assertTrue(card.is_tapped)

        self.g.mana('WWW')
        self.g.activate_ability(card.activated_abilities[1], card, add_mana=False)
        self.assertFalse(card.is_tapped)
        self.assertEqual(0, sum(self.gs.mana_pools[0].available_mana.values()))

    def test_bayou(self):
        """({T}: Add {B} or {G}.)"""

    def test_bazaar_of_baghdad(self):
        """{T}: Draw two cards, then discard three cards."""
        card = self.g.battlefield('bazaar-of-baghdad')
        self.g.activate_ability(card.activated_abilities[0])
        self.assertEqual(9, len(self.gs.hands[0]))

        raise CombosToBecomeSuccessiveTargeting("Using combos instead of DrawThenDiscard._State "
                                                "creates too many combos")

        print("Using combos instead of DrawThenDiscard._State creates too many combos",
              len(self.gs.pending_choice.get_actions()))
        raise ValueError("Address in resolvers_generic.py DrawThenDiscard")

    def test_beasts_of_bogardan(self):
        """Protection from red This creature gets +1/+1 as long as an opponent controls a nontoken white permanent."""
        card = self.g.battlefield('beasts-of-bogardan')  # 3/3
        opp_creature = self.g.battlefield('savannah-lions', owner=1)
        self.assertEqual((4, 4), (card.power, card.toughness))

        self.gs.pile_mgr.destroy(opp_creature)
        self.assertEqual((3, 3), (card.power, card.toughness))

        bolt = self.g.hand('lightning-bolt', owner=1)
        self.assertFalse(self.gs.perm_querier.can_target(card, bolt))

    def test_berserk(self):
        """Cast this spell only before the combat damage step. Target creature gains trample and gets +X/+0 EOT,
        where X is its power. At end step, destroy that creature if it attacked this turn."""
        self.gs.hands[0].clear()
        card = self.g.hand('berserk')
        target = self.g.battlefield('grizzly-bears')  # 2/2
        self.g.mana('GGG')
        self.gs.phase_mgr.set_phase(Phase.END_STEP)
        self.assertFalse(any(a for a in self.gs.available_actions_from_hand()
                             if isinstance(a, AbilityPipeline) and a.source is card))

        self.g.next_turn()
        card.abilities[0].effect.resolve(self.gs, card, target)
        self.g.combat(target, None)
        self.assertEqual(16, self.gs.life[1])
        self.gs.phase_mgr.set_phase(Phase.END_STEP)
        self.assertIn(target, self.g.gy[0])

    def test_birds_of_paradise(self):
        """Flying {T}: Add one mana of any color."""
        card = self.g.battlefield('birds-of-paradise')
        self.g.activate_ability(card.activated_abilities[0])
        self.assertEqual(1, sum(self.gs.mana_pools[0].available_mana.values()))

    def test_black_lotus(self):
        """{T}, Sacrifice this artifact: Add three mana of any one color."""
        card = self.g.battlefield('black-lotus')
        self.g.activate_ability(card.activated_abilities[0], 0)
        self.assertEqual(3, sum(self.gs.mana_pools[0].available_mana.values()))
        self.assertIn(card, self.g.gy[0])

    def test_black_mana_battery(self):
        """{2}, {T}: Put a charge counter on BMB.
        {T}, Remove X charge counters from BMB: Add {B}, then add {B} * X"""
        card = self.g.battlefield('black-mana-battery')
        self.g.mana('UU')
        self.g.activate_ability(card.activated_abilities[0], 0)
        self.assertEqual(1, card.counters.get_count(CHARGE))

        self.g.next_turn()
        self.g.activate_ability(card.activated_abilities[0], 0)
        self.assertEqual(2, card.counters.get_count(CHARGE))

        self.g.next_turn()
        self.g.activate_ability(card.activated_abilities[1], x_value=2)
        self.assertEqual(0, card.counters.get_count(CHARGE))
        self.assertEqual(3, self.gs.mana_pools[0].available_mana['B'])

    def test_black_vise(self):
        """As opponent's upkeep, this artifact deals X damage to that player, X is = cards in their hand minus 4"""
        card = self.g.battlefield('black-vise')
        self.g.next_turn(True)
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        self.assertEqual(17, self.gs.life[1])

    def test_black_ward(self):
        """Enchant creature Enchanted creature has protection from black. This effect doesn't remove this Aura."""
        card = self.g.hand('black-ward')
        host = self.g.battlefield('grizzly-bears')
        royal = self.g.battlefield('royal-assassin', owner=1)
        self.g.mana('W')

        host.tap()
        self.assertTrue(self.gs.perm_querier.can_target(host, royal, eff_spec=royal.activated_abilities[0]))

        pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[host])
        pipeline.advance()
        pipeline.resolve_ability()
        self.assertFalse(self.gs.perm_querier.can_target(host, royal, eff_spec=royal.activated_abilities[0]))

    def test_blazing_effigy(self):
        """When BE dies, it deals X damage to target creature.
        X = 3 + the amount of damage dealt to BE this turn by other sources named 'Blazing Effigy'."""
        card = self.g.battlefield('blazing-effigy')
        be2 = self.g.battlefield('blazing-effigy')
        target = self.g.battlefield('craw-wurm')  # 6/4
        self.gs.apply_damage(be2, 1, card)
        self.gs.pile_mgr.destroy(card)
        deal_4_damage_to_craw_wurm = self.gs.pending_choice.get_actions()[1]
        self.gs.choice_mgr.choose(deal_4_damage_to_craw_wurm)
        self.assertIn(target, self.g.gy[0])

    def test_blessing(self):
        """Enchant creature {W}: Enchanted creature gets +1/+1 until end of turn."""
        card = self.g.battlefield('blessing')
        host = self.g.battlefield('scryb-sprites')  # 1/1
        self.g.attach(card, host)
        self.g.mana('WW')
        self.assertEqual((1, 1), (host.power, host.toughness))

        self.g.activate_ability(card.activated_abilities[0], host)
        self.g.activate_ability(card.activated_abilities[0], host)
        self.assertEqual((3, 3), (host.power, host.toughness))

        self.g.next_turn()
        self.assertEqual((1, 1), (host.power, host.toughness))

    def test_blight(self):
        """Enchant land When enchanted land becomes tapped, destroy it."""
        card = self.g.battlefield('blight')
        host = self.g.battlefield('maze-of-ith', owner=1)
        self.g.attach(card, host)
        host.tap()
        self.assertIn(host, self.g.gy[1])
        self.assertIn(card, self.g.gy[0])

    def test_blood_lust(self):
        """If target creature has toughness 5 or greater, it gets +4/-4 until end of turn.
        Otherwise, it gets +4/-X until end of turn, where X is its toughness minus 1."""
        large_creature = self.g.battlefield('bartel-runeaxe')  # 6/5
        small_creature = self.g.battlefield('merfolk-of-the-pearl-trident')  # 1/1
        blood_lust = self.g.card('blood-lust', 1)
        BloodLust().resolve(self.gs, blood_lust, large_creature)
        BloodLust().resolve(self.gs, blood_lust, small_creature)
        self.assertEqual(large_creature.power, 10)
        self.assertEqual(large_creature.toughness, 1)
        self.assertEqual(small_creature.power, 5)
        self.assertEqual(small_creature.toughness, 1)

    def test_blood_moon(self):
        """Nonbasic lands are Mountains."""
        self.g.battlefield('blood-moon')
        maze = self.g.battlefield('maze-of-ith')
        island = self.g.battlefield('island')
        self.assertEqual(['R'], maze.mana_produced)
        self.assertEqual(1, len(self.gs.card_filter.mountains().in_play().result()))
        self.assertEqual(['U'], island.mana_produced)

    def test_blood_of_the_martyr(self):
        """EOT, if damage would be dealt to any creature, you may have that damage dealt to you instead."""
        card = self.g.hand('blood-of-the-martyr')
        self.g.cast_and_accept(card)
        t1 = self.g.battlefield('grizzly-bears')
        t2 = self.g.battlefield('scryb-sprites')

        blocker = self.g.battlefield('phantom-monster', owner=1)  # 3/3

        # bolt bears; decline redirection; bears to graveyard
        bolt = self.g.hand('lightning-bolt', owner=1)
        self.g.cast_and_accept(bolt, t1, owner=1)
        decline_redirect_to_you = self.gs.pending_choice.get_actions()[-1]
        self.gs.choice_mgr.choose(decline_redirect_to_you)
        self.assertIn(t1, self.g.gy[0])

        com = self.gs.combat_mgr.create_combat(t2)
        com.add_blocker(blocker)
        self.gs.combat_mgr.handle_damage_step(False)
        print('AAA', self.gs.pending_choice.get_actions())
        raise SequencingIssue("Combat damage is resolving before the option is presented to redirect")
        redirect_from_sprites_to_you = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(redirect_from_sprites_to_you)
        self.assertNotIn(t2, self.g.gy[0])
        self.assertEqual(17, self.gs.life[0])

    def test_blue_elemental_blast(self):
        """Choose one - * Counter target red spell. * Destroy target red permanent."""
        raise NeedsTestWritten()

    def test_blue_mana_battery(self):
        """{2}, {T}: Put a charge counter on BMB.
        {T}, Remove X charge counters from BMB: Add {U}, then add {U} * X"""
        card = self.g.battlefield('blue-mana-battery')
        self.g.mana('BB')
        self.g.activate_ability(card.activated_abilities[0], 0, add_mana=False)
        self.assertEqual(1, card.counters.get_count(CHARGE))

        self.g.next_turn()
        self.g.activate_ability(card.activated_abilities[0], 0, add_mana=False)
        self.assertEqual(2, card.counters.get_count(CHARGE))

        self.g.next_turn()
        self.g.activate_ability(card.activated_abilities[1], x_value=2, add_mana=False)
        self.assertEqual(0, card.counters.get_count(CHARGE))
        self.assertEqual(3, self.gs.mana_pools[0].available_mana['U'])

    def test_blue_ward(self):
        """Enchant creature Enchanted creature has protection from blue. This effect doesn't remove this Aura."""
        card = self.g.hand('blue-ward')
        host = self.g.battlefield('grizzly-bears')
        boomerang = self.g.hand('boomerang', owner=1)
        self.g.mana('W')

        self.assertTrue(self.gs.perm_querier.can_target(host, boomerang, eff_spec=boomerang.abilities[0]))

        pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[host])
        pipeline.advance()
        pipeline.resolve_ability()
        self.assertTrue(card.host is host)
        self.assertFalse(self.gs.perm_querier.can_target(host, boomerang, eff_spec=boomerang.abilities[0]))

    def test_bog_rats(self):
        """This creature can't be blocked by Walls."""
        card = self.g.battlefield('bog-rats')
        non_wall = self.g.battlefield('war-mammoth', owner=1)
        wall = self.g.battlefield('wall-of-wood', owner=1)
        self.assertTrue(self.gs.perm_querier.can_block(non_wall, card))
        self.assertFalse(self.gs.perm_querier.can_block(wall, card))

    def test_bone_flute(self):
        """2T: All creatures get -1/-0 until end of turn"""
        creature = self.g.battlefield('merfolk-of-the-pearl-trident')  # 1/1
        card = self.g.battlefield('bone-flute')
        aa = card.activated_abilities[0]
        self.g.mana('RRRR')
        self.g.activate_ability(aa)
        self.assertEqual(0, creature.power)

        self.g.next_turn()
        self.assertEqual(1, creature.power)

    def test_book_of_rass(self):
        """Draw a card for 2 damage"""
        self.gs.hands[0].clear()
        self.g.mana('UUUUUUUU')
        card = self.g.battlefield('book-of-rass')
        aa = card.activated_abilities[0]
        self.g.activate_ability(aa)
        self.assertEqual(1, len(self.gs.hands[0]))
        self.assertEqual(18, self.gs.life[0])

    def test_boomerang(self):
        """Return target permanent to its owner's hand."""
        card = self.g.hand('boomerang')
        self.g.mana('UU')
        target = self.g.battlefield('sol-ring', owner=1)
        my_perm = self.g.battlefield('savannah-lions')
        self.assertTrue(self.gs.perm_querier.can_target(target, card, card.abilities[0]))
        self.assertTrue(self.gs.perm_querier.can_target(my_perm, card, card.abilities[0]))

        pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[target])
        pipeline.advance()
        pipeline.resolve_ability()
        self.assertIn(target, self.gs.hands[1])

    def test_boris_devilboon(self):
        """{2BR}, {T}: Create a 1/1 black and red Demon creature token named Minor Demon."""
        card = self.g.battlefield('boris-devilboon')  # 3BR (2/2) Legendary Creature – Zombie Wizard
        self.g.mana('BBRR')
        self.g.activate_ability(card.activated_abilities[0])
        self.assertEqual(1, len(self.gs.card_filter.in_play().by_slug('minor-demon').result()))
        self.assertEqual(1, len(self.gs.card_filter.in_play().by_sub_type('Demon').result()))

        if len(self.gs.card_filter.in_play().black().result()) != 2:
            raise TokenError("card.py CardUniverse.create_tokens_from_json() ... tokens are never given a color(s)")

        self.assertEqual(2, len(self.gs.card_filter.in_play().black().result()))
        self.assertEqual(2, len(self.gs.card_filter.in_play().red().result()))

    def test_bottle_of_suleiman(self):
        """{1}, sac BOM: Flip a coin. If you win the flip, create a 5/5 colorless Djinn flying artifact creature.
        If you lose the flip, this artifact deals 5 damage to you."""
        raise NeedsTestWritten("Test not yet coded; logic should be there; use monkey patch")

    def test_braingeyser(self):
        """Target player draws X cards."""
        self.g.clear_hands()
        card = self.g.hand('braingeyser')
        self.g.cast_and_accept(card, 0, x_value=3)
        self.assertEqual(3, len(self.gs.hands[0]))

    def test_brainwash(self):
        """Enchant creature Enchanted creature can't attack unless its controller pays {3}."""
        card = self.g.hand('brainwash')
        host = self.g.battlefield('grizzly-bears', owner=1)
        self.g.mana('W')
        self.g.mana('GGG', owner=1)

        pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[host])
        pipeline.advance()
        pipeline.resolve_ability()
        self.assertTrue(card.host is host)
        self.gs.get_available_actions(1)[0].play()  # pass priority?
        self.gs.get_available_actions(0)[0].play()  # pass priority?

        self.g.next_turn(True)
        self.assertFalse(self.gs.perm_querier.can_attack(host))
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        print(self.gs.get_available_actions(1))  # [Move to End Step, Cast Plains, Cast Plains]
        raise AllowedActivatorsError("'brainwash': Activated('3', HostCanAttack(CF.host()), "
                                     "allowed_activators=A_FUNCS['host_owner']) ... AA not showing up for player 1")

    def test_brass_man(self):
        """This creature doesn't untap during your untap step. At your upkeep, you may pay {1} to untap BM."""
        card = self.g.battlefield('brass-man')
        self.g.mana('W')
        card.tap()

        self.g.next_turn()
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        pay_to_untap = self.gs.pending_choice.get_actions()[-1]
        self.gs.choice_mgr.choose(pay_to_untap)
        self.assertFalse(card.is_tapped)

        card.tap()
        self.g.next_turn()
        self.gs.phase_mgr.set_phase(Phase.UPKEEP)
        leave_tapped = self.gs.pending_choice.get_actions()[0]
        self.gs.choice_mgr.choose(leave_tapped)
        self.assertTrue(card.is_tapped)
        self.assertIsNone(self.gs.pending_choice)

    def test_brine_hag(self):
        """When BH dies, change base PT of all creatures that dealt damage to it this turn to 0/2 for as long as that
        creature remains on the battlefield; State-based rules do evaluate & the creature will almost definitely die"""
        card = self.g.battlefield('brine-hag')  # 2/2
        creature = self.g.battlefield('craw-wurm', owner=1)  # 6/4

        self.g.next_turn(True)
        self.gs.combat_mgr.create_combat(creature)
        self.gs.combat_mgr.add_blocker(creature, card)
        self.gs.combat_mgr.handle_damage_step(False)
        self.assertIn(creature, self.g.gy[1])

        card = self.g.battlefield('brine-hag')  # new brine-hag; last one wnet to the graveyard
        self.g.next_turn()
        globally_pumped_creature = self.g.battlefield('savannah-lions', owner=1)  # 2/1
        self.g.battlefield('crusade')
        self.g.battlefield('crusade')  # savannah-lions should now be 4/3
        self.gs.combat_mgr.create_combat(globally_pumped_creature)
        self.gs.combat_mgr.add_blocker(globally_pumped_creature, card)
        self.gs.combat_mgr.handle_damage_step(False)  # savannah-lions should now be (0/2) +1/+1 +1/+1 = 2/4
        self.assertIn(card, self.g.gy[0])
        self.assertEqual((2, 4), (globally_pumped_creature.power, globally_pumped_creature.toughness))
        self.assertIn(globally_pumped_creature, self.gs.boards[1])

    def test_bronze_horse(self):
        """If you control another creature, prevent all damage that would be dealt to BH by spells that target it"""
        # WARNING: this is a shortcut for "is the source a spell", since DamageProposedEvent doesn't carry eff_spec
        # This incorrectly handles instants/sorceries that deal damage w/o targeting
        card = self.g.battlefield('bronze-horse')  # 4/4
        bolt_1 = self.g.hand('lightning-bolt')

        self.g.cast_and_accept(bolt_1, card, eff_spec=bolt_1.abilities[0])  # BH's ability is off
        self.assertEqual(3, card.damage_received_this_turn)

        self.g.battlefield('grizzly-bears')  # BH's ability is on
        bolt_2 = self.g.hand('lightning-bolt')
        self.g.cast_and_accept(bolt_2, card, eff_spec=bolt_2.abilities[0])
        self.assertEqual(3, card.damage_received_this_turn)

        prodigal = self.g.battlefield('prodigal-sorcerer')
        aa = prodigal.activated_abilities[0]
        self.g.activate_ability(aa, card)  # BH's ability only covers spells not AAs
        self.assertIn(card, self.g.gy[0])

    def test_brothers_of_fire(self):
        """{1RR}: This creature deals 1 damage to any target and 1 damage to you."""
        card = self.g.battlefield('brothers-of-fire')
        aa = card.activated_abilities[0]
        self.g.mana('R' * 6)
        target = self.g.battlefield('grizzly-bears', owner=1)  # 2/2

        self.g.activate_ability(aa, target)
        self.g.activate_ability(aa, target)
        self.assertIn(target, self.g.gy[1])
        self.assertEqual(18, self.gs.life[0])

    def test_burrowing(self):
        """Host has mountainwalk"""
        card = self.g.hand('burrowing')
        host = self.g.battlefield('grizzly-bears')
        blocker = self.g.battlefield('shivan-dragon', owner=1)
        self.g.mana('RR')
        self.g.battlefield('mountain', owner=1)

        self.assertTrue(self.gs.perm_querier.can_block(blocker, host))

        pipeline = AbilityPipeline(0, self.gs, card, card.abilities[0], targets=[host])
        pipeline.advance()
        pipeline.resolve_ability()
        self.assertTrue(card.host is host)
        self.assertFalse(self.gs.perm_querier.can_block(blocker, host))


if __name__ == '__main__':
    unittest.main()
