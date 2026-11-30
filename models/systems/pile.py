from __future__ import annotations
from copy import copy
from typing import TYPE_CHECKING

from models.constants import KW, Zone
from models.events_all import ZoneChangeEvent, DiesEvent, DiscardEvent, DrawCardEvent, CanRegenerateQueryEvent, \
    DrawCardAllowedQueryEvent, StateBasedEvent
from models.game_card.modifiers import RegenerationMod

if TYPE_CHECKING:
    from models.game_card.game_card import GameCard
    from game_state import GameState
    from models.systems.event import ListenerEntry

class PileManager:
    """Handles card location & movement across piles"""
    def __init__(self, gs: GameState):
        self._gs = gs
        self.libraries: list[list[GameCard]] = list(self._gs.all_player_cards)
        self.boards: list[list[GameCard]] = [[] for _ in range(self._gs.player_cnt)]
        self.graveyards: list[list[GameCard]] = [[] for _ in range(self._gs.player_cnt)]
        self.exiles: list[list[GameCard]] = [[] for _ in range(self._gs.player_cnt)]
        self.hands: list[list[GameCard]] = [[] for _ in range(self._gs.player_cnt)]
        
        # GameCard getting reference to GameState is a ChatGPT suggestion
        for lib in self.libraries:
            for c in lib:
                c.game_state = self._gs

    @property
    def all_cards(self) -> list[GameCard]:
        """Returns all cards, including tokens"""
        return ([c for lib in self.libraries for c in lib] + [c for h in self.hands for c in h] +
                [c for g in self.graveyards for c in g] + [c for e in self.exiles for c in e] +
                [c for b in self.boards for c in b])

    def move_card(self, card: GameCard, to_zone: Zone, *, cause: str | None = None, emit_zone_event: bool = True):
        if card.zone == to_zone:
            return

        from_zone = copy(card.zone)

        # Unregister effects, remove all mods if leaving battlefield
        if card.zone == Zone.BATTLEFIELD:
            self._leave_battlefield(card, to_zone)

        self._remove_from_zone(card, card.zone)
        self._add_to_zone(card, to_zone)
        card.zone = to_zone
        if emit_zone_event:
            self._gs.event_mgr.emit(ZoneChangeEvent(card, from_zone, to_zone, cause))

    def destroy(self, card: GameCard, allow_regeneration: bool = True):
        print('Entering destroy() for', card)
        # ask replacement system if destruction is prevented
        # as of now, this destruction replacement & damage are handled separately but could be unified later
        if KW.INDESTRUCTIBLE in card.keyword_abilities:
            return

        if allow_regeneration:
            event = CanRegenerateQueryEvent(card)
            self._gs.event_mgr.emit(event)
            if event.permission is not False:
                if event.permission is True:  # hard permission is rare, only used by clergy-of-the-nimbus
                    return
                shield = next((mod for mod in card.modifiers.get(RegenerationMod)), None)
                if shield:
                    card.modifiers.remove(shield)
                    card.tapped = True
                    card.damage_received_this_turn = 0
                    self._gs.combat_mgr.remove_from_combat(card)
                    print(f'{card} is regenerated')
                    return

        # capture all death triggers, as pertinent ones may be removed after cards are moved to GY
        death_triggers: list[ListenerEntry] = list(self._gs.event_mgr.event_listeners.get(DiesEvent, []))

        if card.zone != Zone.BATTLEFIELD:
            return  # a DiesEvent Listener may have sent the card somewhere else

        # snapshotting the card's auras here, as they will be detached before we emit;
        # capturing other "LastKnownInfo" may be useful in the future
        dies_event = DiesEvent(card, card.auras)

        self.move_card(card, Zone.GRAVEYARD, cause="destroy")

        # emitting after the listeners have been removed prevents recursion issues (ex: axelrod-gunnarson)
        self._gs.event_mgr.emit(dies_event)

        # process the captured death triggers
        for entry in death_triggers:
            print("Processing death trigger:", entry)
            entry.effect.on_event(self._gs, entry.source, dies_event)

        self._gs.turn_mgr.cards_that_died.append(card)
        print(f'{card} is destroyed')
        self._gs.game_history.append_non_action(self._gs, card=card, text=f'{card} is destroyed')

        self._gs.event_mgr.emit(StateBasedEvent())
        # this may need to go at the end of all movement methods (but not in .move_card(), it may reintroduce recursion)

    def sacrifice(self, card: GameCard):
        """In MTG Rules, a scarificed card does count as dying, since 'dying' is just short for 'goes to the graveyard';
        having Indestructible does not prevent a sacrifice; regeneration does not apply to sacrificed card"""
        print('Entering sacrifice() for', card)

        self._gs.event_mgr.emit(DiesEvent(card))
        if card.zone != Zone.BATTLEFIELD:
            return  # a DiesEvent Listener may have sent the card somewhere else
        self.move_card(card, Zone.GRAVEYARD, cause="sacrifice")
        self._gs.turn_mgr.cards_that_died.append(card)
        print(f'{card} is sacrificed')
        self._gs.game_history.append_non_action(self._gs, card=card, text=f'{card} is sacrificed')

    def exile(self, card: GameCard):
        self.move_card(card, Zone.EXILE, cause="exile")
        print(f'{card} is exiled')
        self._gs.game_history.append_non_action(self._gs, card=card, text=f'{card} is exiled')

    def bounce(self, card: GameCard):
        self.move_card(card, Zone.HAND, cause="bounce")
        print(f'{card} is bounced')
        self._gs.game_history.append_non_action(self._gs, card=card, text=f'{card} is bounced')

    def discard(self, card: GameCard, source: GameCard | None = None):
        self._gs.event_mgr.emit(DiscardEvent(card.orig_owner_id, card, source))
        self.move_card(card, Zone.GRAVEYARD, cause="discard")
        print(f'{card} is discarded')
        self._gs.game_history.append_non_action(self._gs, card=card, text=f'{card} is discarded')

    def discards(self, cards: list[GameCard], source: GameCard | None = None):
        for card in cards:
            self.discard(card, source)

    def mill(self, p_id: int, cnt: int = 1, print_output: bool = True):
        for _ in range(cnt):
            if not self._has_a_library(p_id):
                return
            top_lib_card = self.libraries[p_id][0]
            self.move_card(top_lib_card, Zone.GRAVEYARD, cause='mill')
            if print_output:
                print(f'Player #{p_id} mills')
            self._gs.game_history.append_non_action(self._gs, text=f'Player #{p_id} mills')

    def reanimate(self, card: GameCard):
        self.move_card(card, Zone.BATTLEFIELD, cause='reanimate')
        print(f'{card} is reanimated')
        self._gs.game_history.append_non_action(self._gs, card=card, text=f'{card} is renimated')

    def cast(self, card: GameCard):
        self.move_card(card, Zone.BATTLEFIELD, cause='cast')
        print(f'{card} is cast')
        self._gs.game_history.append_non_action(self._gs, card=card, text=f'{card} is cast')

    def draw(self, p_id: int, cnt: int = 1, print_output: bool = True):
        for _ in range(cnt):
            if not self._has_a_library(p_id):
                return
            top_lib_card = self.libraries[p_id][0]
            event = DrawCardAllowedQueryEvent(p_id, top_lib_card)
            self._gs.event_mgr.emit(event)
            if event.permission is False:
                print('Draw was disallowed')
                return
            self.move_card(top_lib_card, Zone.HAND, cause='draw')
            self._gs.event_mgr.emit(DrawCardEvent(p_id, top_lib_card))
            if print_output:
                print(f'Player #{p_id} draws')
            self._gs.game_history.append_non_action(self._gs, text=f'Player #{p_id} draws')

    def sort_hand(self, p_idx: int):
        self.hands[p_idx].sort(key=lambda x: x.props.mana_value)

    def _has_a_library(self, p_id) -> bool:
        if not self.libraries[p_id]:
            self._gs.winner = not p_id
            self._gs.is_game_over = True
            print(f'Player #{p_id} has been decked; Player #{not p_id} wins')
            return False
        return True

    def _add_to_zone(self, card: GameCard, zone: Zone):
        if card.is_token and zone != Zone.BATTLEFIELD:
            return
        match zone:
            case Zone.BATTLEFIELD:
                card.reveal()
                self.boards[card.owner_id].append(card)
                card.turn_entered_for_owner = self._gs.turn_mgr.turn_number
            case Zone.HAND:
                self.hands[card.orig_owner_id].append(card)
                self.sort_hand(card.orig_owner_id)
            case Zone.GRAVEYARD:
                card.reveal()
                self.graveyards[card.orig_owner_id].append(card)
            case Zone.EXILE:
                card.reveal()
                self.exiles[card.orig_owner_id].append(card)
            case Zone.LIBRARY:
                self.libraries[card.orig_owner_id].insert(0, card)

    def _remove_from_zone(self, card: GameCard, zone: Zone):
        match zone:
            case Zone.BATTLEFIELD:
                self.boards[card.owner_id].remove(card)
                if card.is_tapped:
                    card.is_tapped = False
            case Zone.HAND:
                self.hands[card.orig_owner_id].remove(card)
                self.sort_hand(card.orig_owner_id)
            case Zone.GRAVEYARD:
                self.graveyards[card.owner_id].remove(card)
            case Zone.EXILE:
                self.exiles[card.owner_id].remove(card)
            case Zone.LIBRARY:
                self.libraries[card.owner_id].remove(card)

    def _leave_battlefield(self, card: GameCard, to_zone: Zone):
        """Emit ZoneChangeEvent before unregistering its effects, doing so for the subject card;
        detach all attached GameCard auras; call GameCard.clear_all_mods()"""
        self._gs.combat_mgr.remove_from_combat(card)
        self._gs.event_mgr.emit(ZoneChangeEvent(card, card.zone, to_zone, cause='leave'))
        self._gs.event_mgr.unregister_effects(card)

        for aura in list(card.auras):
            self._gs.event_mgr.emit(ZoneChangeEvent(aura, aura.zone, Zone.GRAVEYARD, cause='detach_aura'))
            self.move_card(aura, Zone.GRAVEYARD, cause='detach_aura')
            self._gs.event_mgr.unregister_effects(aura)
        card.damage_dealt_this_turn = 0
        card.damage_received_this_turn = 0
        card.clear_all_mods()
