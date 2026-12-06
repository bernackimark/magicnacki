from __future__ import annotations
import math
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from models.choice_actions_all import ChoiceAction
from models.choice_options import CO
from models.constants import KW, Zone
from models.game_card.counter_tokens import STORAGE, SCREAM, MIRE
from models.effects.base import Resolver, RTarget, ResContext
from models.effects.listeners_generic import DestroyAtEndStepIfItAttacked, LTBTandem, ExileOnDeath
from models.effects.listeners_mod_queries import OwnershipModQuery, ManaProdAlter
from models.effects.listeners_permission import PreventRegenerationEOT
from models.effects.resolvers_generic import CreateTokenCreature, SetSubType
from models.game_card.modifiers import PTMod, KWAMod, SubTypeMod
from models.utils import flip

if TYPE_CHECKING:
    from game_state import GameState
    from models.game_card.game_card import GameCard
    from models.systems.mana import ManaPool


class AladdinsLamp(Resolver):
    def resolve(self, gs: GameState, source: GameCard, t: RTarget = None, context: ResContext = None) -> None:
        from models.effects.listeners_draw_discard import AladdinsLampListener
        listener = AladdinsLampListener(context.x_value)
        gs.event_mgr.register(listener, source)

class AllHallowsEve(Resolver):
    """Exile AHE with 2 scream counters on it. At your upkeep, if this card is in exile with >=1 scream counters,
    remove a scream counter from it.
    If there's 0 scream counters, move it into your gy & all players' creatures from their gy to the battlefield."""
    def resolve(self, gs: GameState, source: GameCard, t: RTarget = None, context: ResContext = None) -> None:
        from models.effects.listeners_upkeep import AllHallowsEveUpkeep
        gs.pile_mgr.exile(source)
        source.counters.add_counter(SCREAM, 2)
        listener = AllHallowsEveUpkeep()
        gs.event_mgr.register(listener, source)

class Amnesia(Resolver):
    """Target player reveals their hand and discards all nonland cards"""

    @Resolver.target_required
    def resolve(self, gs: GameState, source: GameCard, t: RTarget = None, context: ResContext = None):
        for c in gs.pile_mgr.hands[t][:]:
            c.reveal()
            if 'Land' not in c.card_types:
                gs.pile_mgr.discard(c, source)

class Backdraft(Resolver):
    """Choose a player who cast one or more sorcery spells this turn. B deals damage to that player =
    1/2 damage (rounded down) dealt by one of those sorceries."""
    from models.events_all import DamageResolvedEvent

    def can_cast(self, gs: GameState, source: GameCard) -> bool:
        damage_events = self._this_turn_sorceries(gs)
        casters = sorted({e.source.owner_id for e in damage_events})
        print(f"Can Backdraft be cast? {bool(casters)}")
        return bool(casters)

    @Resolver.target_required
    def resolve(self, gs: GameState, source: GameCard, t: RTarget = None, context: ResContext = None) -> None:
        damage_events = self._this_turn_sorceries(gs)
        damage_owners_and_amounts = sorted({(e.source.owner_id, e.amt // 2) for e in damage_events})
        options = [CO(f'{source.props.name} deals {amt} deals to {owner}',
                      lambda o=owner, a=amt: gs.apply_damage(source, amt, owner))
                   for owner, amt in damage_owners_and_amounts]
        gs.choice_mgr.queue(ChoiceAction(options))

    @staticmethod
    def _this_turn_sorceries(gs) -> list[DamageResolvedEvent]:
        from models.events_all import DamageResolvedEvent
        return [e for e in gs.event_mgr.get_events(gs.turn_mgr.turn_number, DamageResolvedEvent)]

class Balance(Resolver):
    """The player who owns more lands must sac lands down to the count owned by the player with the fewest;
    Discard in the same manner for cards in hand; sac in the same manner for creatures;
    If a player has no cards in that category, all are disposed; if the players are tied, move to the next category"""

    class _State:
        def __init__(self, gs: GameState, source: GameCard):
            self.gs = gs
            self.source = source

            self.category = 'land'
            self.keep_count = None
            self.selections = [None, None]
            self.is_done = False

        def handle(self):
            if self.is_done:
                return

            if self.keep_count is None:
                self.keep_count = self._get_keep_count()

            for p_id in (0, 1):
                if self.selections[p_id] is None:
                    cards = self._get_cards(p_id)

                    if self.keep_count == 0:
                        self.selections[p_id] = []
                        continue

                    if len(cards) <= self.keep_count:
                        self.selections[p_id] = list(cards)
                        continue

                    self._queue_selection(p_id)
                    return

            self._process_selections()
            self.advance()
            return self.handle()

        def _get_cards(self, p_id: int) -> list[GameCard]:
            if self.category == 'land':
                return self.gs.card_filter.on_player_board(p_id).lands().result()
            if self.category == 'creature':
                return self.gs.card_filter.on_player_board(p_id).creatures().result()
            if self.category == 'hand':
                return self.gs.pile_mgr.hands[p_id]

        def _get_keep_count(self) -> int:
            if self.category == 'land':
                counts = [len(self.gs.card_filter.on_player_board(p).lands().result()) for p in (0, 1)]
            elif self.category == 'creature':
                counts = [len(self.gs.card_filter.on_player_board(p).creatures().result()) for p in (0, 1)]
            else:
                counts = [len(self.gs.pile_mgr.hands[p]) for p in (0, 1)]
            return min(counts)

        def _queue_selection(self, p_id: int):
            cards = self._get_cards(p_id)

            options = [CO(f"Keep {c}", self._make_selection_callback(p_id, c)) for c in cards]

            if p_id != self.gs.action_on_idx:
                self.gs.action_on_idx = p_id

            self.gs.choice_mgr.queue(ChoiceAction(options))

        def _make_selection_callback(self, p_id: int, card: GameCard):
            return lambda: self._select_card(p_id, card)

        def _select_card(self, p_id: int, card: GameCard):
            if self.selections[p_id] is None:
                self.selections[p_id] = []

            self.selections[p_id].append(card)

            # Still need to select more cards.
            if len(self.selections[p_id]) < self.keep_count:
                self.gs.choice_mgr.complete()
                return self._queue_selection(p_id)

            # This player's selection is complete.
            self.gs.choice_mgr.complete()
            self.handle()

        def _process_selections(self):
            for p_id in (0, 1):
                cards = self._get_cards(p_id)
                kept = self.selections[p_id]
                sacrificed = [c for c in cards if c not in kept]

                if self.category == 'land':
                    for c in sacrificed:
                        self.gs.pile_mgr.sacrifice(c)

                elif self.category == 'creature':
                    for c in sacrificed:
                        self.gs.pile_mgr.sacrifice(c)

                elif self.category == 'hand':
                    for c in sacrificed:
                        print("DISCARDING", c)
                        self.gs.pile_mgr.discard(c)

        def advance(self):
            if self.category == 'land':
                self.category = 'hand'
            elif self.category == 'hand':
                self.category = 'creature'
            else:
                self.is_done = True
                return

            self.keep_count = None
            self.selections = [None, None]

    def resolve(self, gs: GameState, source: GameCard, t: RTarget = None, context: ResContext = None):
        state = self._State(gs, source)
        state.handle()

class Banshee(Resolver):
    """{X}, {T}: This creature deals half X damage, rounded down, to any target, and half X damage, rounded up to you"""

    @Resolver.target_required
    def resolve(self, gs: GameState, source: GameCard, t: RTarget = None, context: ResContext = None):
        x = context.x_value
        damage_to_target = x // 2
        damage_to_you = x - damage_to_target
        gs.apply_damage(source, damage_to_target, t)
        gs.apply_damage(source, damage_to_you, source.owner_id)

class Berserk(Resolver):
    """Cast this spell only before the combat damage step.
    Target creature gains trample and gets +X/+0 until end of turn, where X is its power.
    At end step, destroy that creature if it attacked this turn."""

    @Resolver.target_required
    def resolve(self, gs: GameState, source: GameCard, t: RTarget = None, context: ResContext = None):
        t.modifiers.append(PTMod(s=source, p_adj=t.power, expires='EOT'))
        t.modifiers.append(KWAMod(s=source, item=KW.TRAMPLE, expires='EOT'))
        gs.event_mgr.register(DestroyAtEndStepIfItAttacked(t), source)

class BloodLust(Resolver):
    """Target creature gains +4/-4 until end of turn. If this reduces creature's toughness < 1, toughness = 1."""
    @Resolver.target_required
    def resolve(self, gs: GameState, source: GameCard, t: RTarget = None, context: ResContext = None):
        new_toughness = max(1, t.toughness - 4)
        toughness_mod = new_toughness - t.toughness
        t.modifiers.append(PTMod(s=source, p_adj=4, t_adj=toughness_mod, expires='EOT'))

class BottleOfSuleiman(Resolver):
    """{1}, Sac: Flip a coin. If you win the flip, create a 5/5 colorless Djinn artifact creature token with flying.
    If you lose the flip, this artifact deals 5 damage to you."""
    def resolve(self, gs: GameState, source: GameCard, t: RTarget = None, context: ResContext = None):
        result: str = gs.randomize_event(source.owner_id, ['heads', 'tails'])
        if result == 'heads':
            CreateTokenCreature('djinn').resolve(gs, source)
        else:
            gs.apply_damage(source, 5, source.owner_id)

class ChainLightning(Resolver):
    """CL deals 3 damage to any target. Then that player/target's owner may pay {RR}.
    If the player does, they may copy this spell and may choose a new target for that copy."""
    @Resolver.target_required
    def resolve(self, gs: GameState, source: GameCard, t: RTarget = None, context: ResContext = None) -> None:
        gs.apply_damage(source, 3, t)
        player_idx = t if isinstance(t, int) else t.controller_id
        if not gs.mana_pools[player_idx].can_pay('RR'):
            return

        options = [CO('Pay {RR} and copy Chain Lightning', lambda p=player_idx, target=t: self._copy(gs, source, p))]
        gs.action_on_idx = player_idx
        gs.choice_mgr.queue(ChoiceAction(options, may=True))

    def _copy(self, gs, s, player_idx):
        gs.choice_mgr.complete()
        gs.mana_pools[player_idx].pay('RR')

        targets = gs.card_filter.in_play().creatures().result() + [0, 1]
        options = [CO(f'{s.props.name} deals 3 damage to {t}',
                      lambda chosen_target=t: self._resolve_copy(gs, s, chosen_target)) for t in targets]
        gs.action_on_idx = player_idx
        gs.choice_mgr.queue(ChoiceAction(options))

    def _resolve_copy(self, gs, source, target):
        gs.choice_mgr.complete()
        # Resolve the copy's damage & recur
        self.resolve(gs, source, target)


class ChaosOrb(Resolver):
    """{1}, {T}, Sac: Choose an opponent's non-token permanent. If random di roll is 1-4, destroy target."""
    @Resolver.target_required
    def resolve(self, gs: GameState, source: GameCard, t: RTarget = None, context: ResContext = None):
        result: int = gs.randomize_event(source.owner_id, [1, 2, 3, 4, 5, 6])
        if result <= 4:
            gs.pile_mgr.destroy(t)

class CityOfShadowsAddMana(Resolver):
    """{T}: Add {C} for each storage counter on this land"""
    def can_activate(self, gs: GameState, source: GameCard) -> bool:
        return source.counters.get_count(STORAGE) > 0

    def resolve(self, gs: GameState, source: GameCard, t: RTarget = None, context: ResContext = None):
        cnt = source.counters.get_count(STORAGE)
        gs.mana_pools[source.owner_id].add_floating('C', cnt)

class Cleansing(Resolver):
    """For each land, destroy that land unless any player pays 1 life"""
    @dataclass
    class CleansingState:
        lands: list[GameCard]
        land_idx: int = 0
        player_cnt_acted_on_this_land: int = 0
        saved_lands: list[GameCard] = field(default_factory=list)

        @property
        def active_land(self) -> GameCard:
            return self.lands[self.land_idx]

    def resolve(self, gs: GameState, source: GameCard, t: RTarget = None, context: ResContext = None):
        lands = gs.card_filter.in_play().lands().result()
        if not lands:
            return

        state = Cleansing.CleansingState(lands)
        self.queue_next_choice(gs, source, state)

    def queue_next_choice(self, gs: GameState, source: GameCard, state: CleansingState):
        # Finished all lands
        if state.land_idx >= len(state.lands):
            print('Entering exit flow')
            for land in state.lands:
                if land not in state.saved_lands:
                    gs.pile_mgr.destroy(land)
            gs.choice_mgr.clear_current()
            return

        # Move to next land if both players declined to save or someone did save it
        if state.player_cnt_acted_on_this_land >= 2 or state.active_land in state.saved_lands:
            print('Moving to next card')
            state.land_idx += 1
            state.player_cnt_acted_on_this_land = 0
            self.queue_next_choice(gs, source, state)
            return

        options = [CO(f"Pay 1 life to save Player #{state.active_land.owner_id}'s {state.active_land}",
                      lambda: self.pay_cleansing(gs, source.owner_id, source, state)),
                   CO(f"Decline saving Player #{state.active_land.owner_id}'s {state.active_land}",
                      lambda: self.decline_cleansing(gs, source, state))]
        gs.choice_mgr.queue(ChoiceAction(options))

    def decline_cleansing(self, gs: GameState, s: GameCard, state: CleansingState):
        state.player_cnt_acted_on_this_land += 1
        # Ask the next player
        gs.action_on_idx = flip(gs.action_on_idx)
        self.queue_next_choice(gs, s, state)

    def pay_cleansing(self, gs: GameState, p_id: int, s: GameCard, state: CleansingState):
        gs.score_mgr.decrement_life(p_id, 1, s)
        state.saved_lands.append(state.active_land)

        # Move immediately to next land
        state.land_idx += 1
        state.player_cnt_acted_on_this_land = 0
        gs.action_on_idx = flip(gs.action_on_idx)
        self.queue_next_choice(gs, s, state)

class Crumble(Resolver):
    """Destroy target artifact. It can't be regenerated. That artifact's controller gains life = its MV.
    Can't use Do pattern yet because Destroy doesn't return the target to GainLife (who needs the target's MV)"""
    @Resolver.target_required
    def resolve(self, gs: GameState, source: GameCard, t: RTarget = None, context: ResContext = None):
        gs.pile_mgr.destroy(t, allow_regeneration=False)
        gs.score_mgr.increment_life(t.owner_id, t.props.mana_value, source)

class CuombajjWitches(Resolver):
    """{T}: CW deals 1 damage to any target and 1 damage to any target of an opponent's choice"""
    @Resolver.target_required
    def resolve(self, gs: GameState, s: GameCard, t: RTarget = None, context: ResContext = None):
        gs.apply_damage(s, 1, t)
        targets = gs.card_filter.in_play().creatures().result() + [0, 1]
        options = [CO(f'{s.props.name} deals 1 damage to {target}',
                      lambda chosen_target=target: gs.apply_damage(s, 1, chosen_target)) for target in targets]
        gs.choice_mgr.queue(ChoiceAction(options))

class CyclopeanTomb(Resolver):
    """Put a mire counter on target non-Swamp land; it's a Swamp for as long as it has a mire counter on it ... """
    @Resolver.target_required
    def resolve(self, gs: GameState, source: GameCard, t: RTarget = None, context: ResContext = None) -> None:
        t.counters.add_counter(MIRE)
        t.modifiers.append(SubTypeMod(s=source, item='Swamp', add_or_remove='add'))

class DanceOfMany(Resolver):
    """When DOM ETB, create a token copy of target nontoken creature -- copies its original props w/o mods ...
    When DOM LTB, exile the token. When the token LTB, sac DOM"""
    @Resolver.target_required
    def resolve(self, gs: GameState, source: GameCard, t: RTarget = None, context: ResContext = None):
        from models.game_card.game_card import GameCard
        the_copy = GameCard(t.props, source.owner_id, is_token=True)
        the_copy.game_state = gs
        the_copy.zone = t.zone
        the_copy.turn_entered_for_owner = gs.turn_mgr.turn_number
        gs.pile_mgr.boards[source.owner_id].append(the_copy)
        gs.event_mgr.register_card(the_copy)
        gs.event_mgr.register(LTBTandem([source, the_copy]), source)

class Detonate(Resolver):
    """Destroy target artifact with MV X (no regen allowed). D deals X damage to that artifact's controller.
    Note: if X does not match the target MV, the effect will fizzle."""
    @Resolver.target_required
    def resolve(self, gs: GameState, source: GameCard, t: RTarget = None, context: ResContext = None) -> None:
        x = context.x_value
        if x != t.props.mana_value:
            return
        gs.pile_mgr.destroy(t, allow_regeneration=False)
        gs.apply_damage(source, x, t.owner_id)

class DiamondValley(Resolver):
    """{T}, Sacrifice a creature: You gain life equal to the sacrificed creature's toughness"""
    def resolve(self, gs: GameState, source: GameCard, t: RTarget = None, context: ResContext = None) -> None:
        amt = context.cost_results[0].paid_cards[0].toughness
        gs.score_mgr.increment_life(source.owner_id, amt, source)

class Disharmony(Resolver):
    """Cast this spell only during combat before blockers are declared.
    Untap target attacking creature and remove it from combat. Gain control of that creature until end of turn."""
    @Resolver.target_required
    def resolve(self, gs: GameState, source: GameCard, t: RTarget = None, context: ResContext = None):
        t.untap()
        gs.combat_mgr.remove_from_combat(t)
        gs.event_mgr.register(OwnershipModQuery(t, eot=True), source)

class Disintegrate(Resolver):
    """D deals X damage to any target. If it's a creature, no regen allow EOT, & if it would die EOT, exile instead."""
    @Resolver.target_required
    def resolve(self, gs: GameState, source: GameCard, t: RTarget = None, context: ResContext = None):
        damage_amt = context.x_value
        if not damage_amt:
            raise ValueError(f'{source.props.name} needs an X value')
        if not isinstance(t, int):
            gs.event_mgr.register(ExileOnDeath(t, eot=True), source)
            gs.event_mgr.register(PreventRegenerationEOT(t), source)
        gs.apply_damage(source, damage_amt, t)

class DrainLife(Resolver):
    """Spend only black mana on X (at large).
    Drain Life deals X damage to any target. You gain life equal to the damage dealt, but not more life than:
    the player's life total before the damage was dealt (if you targeted a player) or,
    the creature's toughness (if you targeted a creature)."""
    @Resolver.target_required
    def resolve(self, gs: GameState, source: GameCard, t: RTarget = None, context: ResContext = None) -> None:
        x = context.x_value
        gs.apply_damage(source, x, t)
        life_gain = min(x, gs.life[t]) if isinstance(t, int) else min(x, t.toughness)
        gs.score_mgr.increment_life(source.owner_id, life_gain, source)

class DrainPower(Resolver):
    """Opp activates a mana ability of each land they control. (If it produces multiple types, opp chooses which mana.)
    Then that player loses all unspent mana & you add the mana lost this way."""
    def resolve(self, gs: GameState, source: GameCard, t: RTarget = None, context: ResContext = None):
        opp = flip(source.owner_id)
        mana_lands = [land for land in gs.card_filter.on_player_board(opp).lands().untapped().result()[:]
                      if land.mana_produced]
        if any(len(land.mana_produced) > 1 for land in mana_lands):
            multi_lands = [land for land in mana_lands if len(land.mana_produced) > 1]
            state = DrainPower._MultiManaState(opp, multi_lands)
            self.queue_next_choice(gs, state)
        else:
            for land in mana_lands:
                land.tap()
                gs.mana_pools[source.owner_id].add_floating(land.mana_produced[0])
            return

    @dataclass
    class _MultiManaState:
        """State that tracks giving players selections for which mana each multi-land should produce.
         Is not used if giving player controls no untapped multi-lands"""
        giving_player: int
        multi_lands: list[GameCard] = field(default_factory=list)
        selected_lands_and_color: list[tuple[GameCard, str]] = field(default_factory=list)

        @property
        def remaining(self) -> list[GameCard]:
            return [land for land in self.multi_lands
                    if land not in [sel_land for sel_land, _ in self.selected_lands_and_color]]

        @property
        def current_card(self) -> GameCard:
            return self.remaining[0]

    def queue_next_choice(self, gs: GameState, state: _MultiManaState):
        if not state.remaining:
            options = [CO("Finish selecting mana colors", lambda: self._finish_selecting(gs, state))]
        else:
            options = [CO(f"Select {color} for {state.current_card}",
                          lambda col=color: self._select_color(gs, state, state.current_card, col))
                       for color in state.current_card.mana_produced]
        gs.choice_mgr.queue(ChoiceAction(options))

    def _select_color(self, gs: GameState, state: _MultiManaState, card: GameCard, color: str):
        state.selected_lands_and_color.append((card, color))
        self.queue_next_choice(gs, state)

    @staticmethod
    def _finish_selecting(gs: GameState, state: _MultiManaState):
        """Tap & add mana for all manually selected cards; do the same for all other untapped mana producers"""
        receiving_mana_pool = gs.mana_pools[flip(state.giving_player)]
        for land, color in state.selected_lands_and_color:
            land.tap()
            receiving_mana_pool.add_floating(color)
        for land in gs.card_filter.on_player_board(state.giving_player).lands().untapped().result()[:]:
            if not land.mana_produced:
                continue
            land.tap()
            receiving_mana_pool.add_floating(land.mana_produced[0])

class DrafnasRestoration(Resolver):
    """Put any number of target artifact cards from target player's graveyard on top of their library in ANY ORDER"""
    @dataclass
    class DrafnasRestorationState:
        all_artifacts_in_target_gy: list[GameCard]
        selected_cards: list[GameCard] = field(default_factory=list)

    @Resolver.target_required
    def resolve(self, gs: GameState, source: GameCard, t: RTarget = None, context: ResContext = None):
        all_cards = gs.card_filter.in_player_graveyard(t).artifacts().result()
        if not all_cards:
            return

        state = DrafnasRestoration.DrafnasRestorationState(all_cards)
        self.queue_next_choice(gs, state)

    def queue_next_choice(self, gs: GameState, state: DrafnasRestorationState):
        if len(state.selected_cards) >= len(state.all_artifacts_in_target_gy):
            options = [CO("Finish selecting artifacts", lambda: self.finish_selecting(gs, state))]
        else:
            remaining = [c for c in state.all_artifacts_in_target_gy if c not in state.selected_cards]
            options = [CO("Finish selecting artifacts", lambda: self.finish_selecting(gs, state))] + \
                      [CO(f"Move {c} to library; subsequent artifacts will be placed above this card",
                          lambda c=c: self.select_card(gs, state, c)) for c in remaining]
        gs.choice_mgr.queue(ChoiceAction(options))

    @staticmethod
    def finish_selecting(gs: GameState, state: DrafnasRestorationState):
        for card in state.selected_cards:
            gs.pile_mgr.move_card(card, Zone.LIBRARY)

    def select_card(self, gs: GameState, state: DrafnasRestorationState, card: GameCard):
        state.selected_cards.append(card)
        self.queue_next_choice(gs, state)

class Earthbind(Resolver):
    @Resolver.target_required
    def resolve(self, gs: GameState, source: GameCard, t: RTarget = None, context: ResContext = None):
        if KW.FLYING in t.keyword_abilities:
            gs.apply_damage(source, 2, t)
            t.modifiers.append(KWAMod(s=source, add_or_remove='remove', item=KW.FLYING))

class EaterOfTheDead(Resolver):
    """If EOTD is tapped, exile target creature card from a graveyard and untap this creature"""

    @Resolver.target_required
    def resolve(self, gs: GameState, source: GameCard, t: RTarget = None, context: ResContext = None):
        if not source.is_tapped:
            return
        gs.pile_mgr.exile(t)
        source.untap()

class EnchantmentAlteration(Resolver):
    """Attach target Aura attached to a creature or land to another permanent of that type"""
    @Resolver.target_required
    def resolve(self, gs: GameState, source: GameCard, t: RTarget = None, context: ResContext = None):
        if t.host.is_creature:
            available_hosts = [c for c in gs.card_filter.in_play().creatures().result() if c is not t.host]
        elif t.host.is_land:
            available_hosts = [c for c in gs.card_filter.in_play().lands().result() if c is not t.host]
        else:
            return
        options = [CO(f'Attach {t} to {host}', lambda: self.attach(t, host)) for host in available_hosts]
        gs.choice_mgr.queue(ChoiceAction(options))

    @staticmethod
    def attach(aura: GameCard, host: GameCard):
        aura.host = host
        host.auras.append(aura)

class EternalFlame(Resolver):
    """ET deals X damage to opp & round(x/2) to you; X = Mountains you control"""
    def resolve(self, gs: GameState, source: GameCard, t: RTarget = None, context: ResContext = None):
        opp = flip(source.owner_id)
        amt = len(gs.card_filter.on_player_board(source.owner_id).mountains().result())
        gs.apply_damage(source, amt, opp)
        gs.apply_damage(source, math.ceil(amt/2), source.owner_id)

class Eureka(Resolver):
    """Both players may take any permanent in their hand and put it directly into play.
    Players take turns playing one card from their hand until neither wants to play more permanents.
    No other spells/effects of any kind may be used while E is in effect. If a spell has an X in casting cost, X=0."""
    @dataclass
    class EurekaState:
        current_player: int
        players_who_are_done: list[int] = field(default_factory=list)

    def resolve(self, gs: GameState, source: GameCard, t: RTarget = None, context: ResContext = None):
        all_perms = [[c for c in h if c.is_permanent] for h in gs.hands]
        if not all_perms:
            return

        state = Eureka.EurekaState(gs.player_turn_idx)
        self.queue_next_choice(gs, state)

    def queue_next_choice(self, gs: GameState, state: EurekaState):
        if sorted(state.players_who_are_done) == [0, 1]:
            gs.choice_mgr.clear_current()
            return

        if state.current_player in state.players_who_are_done:
            state.current_player = flip(state.current_player)
            self.queue_next_choice(gs, state)
            return

        gs.action_on_idx = state.current_player

        perms_in_hand = [c for c in gs.hands[state.current_player] if c.is_permanent]
        options = [CO(f"Play {c} to your board", lambda c=c: self.play_card(gs, gs.action_on_idx, state, c))
                   for c in perms_in_hand] + \
                  [CO("Finish playing permanents to your board",
                      lambda: self.finish_playing(gs, gs.action_on_idx, state))]
        choice = ChoiceAction(options)
        gs.choice_mgr.queue(choice)

    def finish_playing(self, gs: GameState, p_id: int, state: EurekaState):
        state.players_who_are_done.append(p_id)
        state.current_player = flip(p_id)
        gs.choice_mgr.clear_current()
        self.queue_next_choice(gs, state)

    def play_card(self, gs: GameState, p_id: int, state: EurekaState, card: GameCard):
        gs.pile_mgr.move_card(card, Zone.BATTLEFIELD, cause='eureka', emit_zone_event=False)
        state.current_player = flip(p_id)
        gs.choice_mgr.clear_current()
        self.queue_next_choice(gs, state)

class EvilPresence(Resolver):
    @Resolver.target_required
    def resolve(self, gs: GameState, source: GameCard, t: RTarget = None, context: ResContext = None):
        SetSubType('Swamp').resolve(gs, source, t)
        gs.event_mgr.register(ManaProdAlter('B', lambda gs, s: [t]), source)
