from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from models.choice_actions_all import ChoiceAction
from models.choice_options import CO
from models.constants import KW
from models.game_card.counter_tokens import PLUS_ONE, VITALITY
from models.effects.base import Listener, Activated
from models.events_all import DamageProposedEvent, DamageResolvedEvent, Event
from models.systems.emblem import Emblem
from models.utils import flip

if TYPE_CHECKING:
    from models.game_card.game_card import GameCard
    from game_state import GameState


# --- DAMAGE PROPOSED EVENT ---
class BloodOfTheMartyr(Listener):
    """Until EOT, if damage would be dealt to any creature, you may have that damage dealt to you instead"""
    listens_to = DamageProposedEvent
    expires = 'EOT'

    def on_event(self, gs: GameState, source: GameCard, event: DamageProposedEvent) -> None:
        if not event.target.is_creature:
            return
        # from models.actions.damage import RedirectDamageToYouAction
        options = [CO(f'Redirect all damage from {event.target} to you', lambda: self.redirect(source, event))]
        # options = [RedirectDamageToYouAction(source.owner_id, gs, source, event)]
        gs.choice_mgr.queue(ChoiceAction(options, may=True))

    @staticmethod
    def redirect(source: GameCard, event: DamageProposedEvent):
        event.target = source.owner_id

class BronzeHorse(Listener):
    """If you control another creature, prevent all damage that would be dealt to BH by spells that target it"""
    listens_to = DamageProposedEvent

    def on_event(self, gs: GameState, source: GameCard, event: DamageProposedEvent) -> None:
        # WARNING: this is a shortcut for "is the source a spell", since DamageProposedEvent doesn't carry eff_spec
        # This incorrectly handles instants/sorceries that deal damage w/o targeting
        if not [c for c in gs.card_filter.on_player_board(source.owner_id).creatures().result() if c is not source]:
            return
        if 'Sorcery' not in event.source.card_types and 'Instant' not in event.source.card_types:
            return
        event.prevented += event.remaining
        event.remaining = 0

class Forcefield(Listener):
    """(1): Next time an unblocked creature of your choice would deal you combat damage this turn, reduce damage to 1"""
    listens_to = DamageProposedEvent
    expires = 'EOT'

    def __init__(self):
        self.target: GameCard | None = None

    def initialize(self, gs: GameState, source: GameCard, targets: Any):
        self.target = targets[0]

    def on_event(self, gs: GameState, source: GameCard, event: DamageProposedEvent):
        if self.is_expired:
            return
        if event.target != source.owner_id or event.source is not self.target or not event.is_combat:
            return

        if event.remaining > 1:
            event.prevented += event.remaining - 1
            event.remaining = 1

        self.is_expired = True

class ForethoughtAmulet(Listener):
    """If an instant or sorcery source would deal 3 or more damage to you, it deals 2 damage to you instead"""
    listens_to = DamageProposedEvent

    def on_event(self, gs: GameState, source: GameCard, event: DamageProposedEvent) -> None:
        if event.target is not source.owner_id or event.remaining < 3:
            return
        if not event.source.is_instant and not event.source.is_sorcery:
            return
        prevention_amt = event.amt - 2
        event.prevented += prevention_amt
        event.remaining -= prevention_amt

class GaseousForm(Listener):
    """Prevent all combat damage that would be dealt this turn by enchanted creature and each creature blocking it."""
    listens_to = DamageProposedEvent

    def on_event(self, gs: GameState, source: GameCard, event: DamageProposedEvent) -> None:
        if source.host not in (event.source, event.target) or not event.is_combat:
            return
        event.prevented += event.remaining
        event.remaining = 0

class NovaPentacleListener(Listener):
    """{3}, {T}: The next time a source of your choice would deal damage to you this turn,
    that damage is dealt to target creature of an opponent's choice instead"""
    listens_to = DamageProposedEvent
    expires = 'EOT'

    def __init__(self, damage_dealer: GameCard, damage_receiver: int):
        self.damage_dealer = damage_dealer
        self.damage_receiver = damage_receiver

    def on_event(self, gs: GameState, source: GameCard, event: DamageProposedEvent) -> None:
        if event.source is not self.damage_dealer or event.target != self.damage_receiver:
            return
        creatures = gs.card_filter.in_play().creatures().result()
        if not creatures:
            return
        options = [CO(f'Redirect damage to {c}', lambda creature=c: self._redirect(event, creature)) for c in creatures]
        gs.choice_mgr.queue(ChoiceAction(options))

    @staticmethod
    def _redirect(event: DamageProposedEvent, creature: GameCard):
        event.target = creature
        print("I am redirecting damage to", event.target)

class ReverseDamage(Listener):
    """The next time a source of your choice would deal damage to you this turn, prevent that damage.
    You gain life equal to the damage prevented this way."""
    listens_to = DamageProposedEvent
    expires = 'EOT'

    def __init__(self):
        self.target: GameCard | None = None

    def initialize(self, gs: GameState, source: GameCard, targets: Any):
        self.target = targets[0]

    def on_event(self, gs: GameState, source: GameCard, event: DamageProposedEvent) -> None:
        if event.source is not self.target:
            return
        the_damage_amt = event.remaining
        event.prevented += event.remaining
        event.remaining = 0
        self.is_expired = True
        gs.score_mgr.increment_life(source.owner_id, the_damage_amt, source)

class RockHydraAutoDamagePrevent(Listener):
    """For each 1 damage that would be dealt to this creature, if it has a +1/+1 counter on it,
    remove a +1/+1 counter from it and prevent that 1 damage."""
    listens_to = DamageProposedEvent

    def on_event(self, gs: GameState, source: GameCard, event: DamageProposedEvent) -> None:
        if event.target is not source:
            return
        counter_cnt = source.counters.get_count(PLUS_ONE)
        iterations = min(event.remaining, counter_cnt)
        for _ in range(iterations):
            source.counters.remove_counter(PLUS_ONE)
            event.prevented += 1
            event.remaining -= 1


# --- DAMAGE RESOLVED EVENT ---
class Backfire(Listener):
    """Whenever host deals damage to you, this Aura deals that much damage to that creature's controller"""
    listens_to = DamageResolvedEvent

    def on_event(self, gs: GameState, source: GameCard, event: DamageResolvedEvent):
        if event.source is source.host and event.target == source.owner_id:
            gs.apply_damage(source, event.amt, source.host.owner_id)

class ElHajjaj(Listener):
    """Whenever this creature deals damage, you gain that much life (this triggered the stack and is not lifelink)"""
    listens_to = DamageResolvedEvent

    def on_event(self, gs: GameState, source: GameCard, event: DamageResolvedEvent):
        if event.source is source and event.amt > 0:
            gs.score_mgr.increment_life(source.owner_id, event.amt, source)

class EyeForAnEye(Listener):
    """The next time a source of your choice would deal damage to you this turn, also deal damage to source's owner."""
    listens_to = DamageResolvedEvent
    expires = 'EOT'

    def __init__(self):
        self.target: GameCard | None = None

    def initialize(self, gs: GameState, source: GameCard, targets: Any):
        self.target = targets[0]

    def on_event(self, gs: GameState, source: GameCard, event: DamageResolvedEvent) -> None:
        if self.is_expired or event.source is not self.target or event.target != source.owner_id:
            return
        self.is_expired = True
        gs.apply_damage(source, event.amt, event.source.owner_id)

class GlyphOfLife(Listener):
    """Whenever target wall is dealt damage by an attacker this turn, gain that much life."""
    listens_to = DamageResolvedEvent
    expires = 'EOT'

    def __init__(self):
        self.target: GameCard | None = None

    def initialize(self, gs: GameState, source: GameCard, targets: Any):
        self.target = targets[0]

    def on_event(self, gs: GameState, s: GameCard, event: DamageResolvedEvent):
        if event.target is not self.target or not event.is_combat:
            return
        gs.score_mgr.increment_life(s.owner_id, event.amt, s)
        self.is_expired = True

class LichDamageSac(Listener):
    """... Whenever you're dealt Y damage, sac Y nontoken permanents. If you can't, you lose the game ..."""
    listens_to = DamageResolvedEvent

    def on_event(self, gs: GameState, source: GameCard, event: DamageResolvedEvent) -> None:
        your_perms = gs.card_filter.non_token().permanents().on_player_board(source.owner_id).result()

        if event.amt > len(your_perms):
            gs.is_game_over = True
            gs.winner = flip(source.owner_id)
            return

        if event.amt == len(your_perms):
            for perm in your_perms:
                gs.pile_mgr.sacrifice(perm)
            return

        LichDamageSac._State(source.owner_id, gs, event.amt)

    @dataclass
    class _State:
        owner_id: int
        gs: GameState
        must_sac_cnt: int
        selected: list[GameCard] = field(default_factory=list)

        def __post_init__(self):
            self.queue_next_choice()

        def queue_next_choice(self):
            options = [CO(f'Sacrifice {c}', lambda card=c: self.select_card(card))
                       for c in self.gs.card_filter.non_token().permanents().on_player_board(self.owner_id).result()]
            self.gs.choice_mgr.queue(ChoiceAction(options))

        def select_card(self, c: GameCard):
            self.selected.append(c)
            if len(self.selected) >= self.must_sac_cnt:
                for c in self.selected:
                    self.gs.pile_mgr.sacrifice(c)
                self.gs.choice_mgr.complete()
            else:
                self.queue_next_choice()

class LivingArtifactOnDamage(Listener):
    """Enchant artifact Whenever you're dealt damage, put that many vitality counters on this Aura ...
    You can target opponent artifacts. The controller of the Aura controls the Living Artifact ability"""
    listens_to = DamageResolvedEvent

    def on_event(self, gs: GameState, source: GameCard, event: DamageResolvedEvent):
        if not source.host or event.target is not source.host.owner_id:
            return
        source.counters.add_counter(VITALITY, event.amt)

class NafsAsp(Listener):
    """Whenever NA deals damage to opp, at any point up to their next draw phase, opp pays {1} or loses 1 life.
    Once this DamageResolvedEvent listener triggers:
        1) create NafsAspUnpaid(Listener): triggers at opp's Draw Step, deals 1 damage, removes Emblem, removes itself
        2) create emblem allowing opp to pay 1 to remove NafsAspUnpaid"""
    listens_to = DamageResolvedEvent

    def on_event(self, gs: GameState, source: GameCard, event: DamageResolvedEvent) -> None:
        paying_player = flip(source.owner_id)
        if event.source is not source or event.target != paying_player:
            return
        from models.effects.resolvers_generic import RemoveListener
        from models.effects.listeners_draw_discard import NafsAspUnpaid
        listener = NafsAspUnpaid(paying_player)
        gs.event_mgr.register(listener, source)
        em = Emblem(paying_player, source, Activated('1', RemoveListener(listener), text='Remove Emblem'))
        gs.emblem_mgr.add_emblem(em)

class SpiritLink(Listener):
    """Whenever host deals damage, you gain that much life"""
    listens_to = DamageResolvedEvent

    def on_event(self, gs: GameState, source: GameCard, event: DamageResolvedEvent):
        if event.source is source.host and event.amt > 0:
            gs.score_mgr.increment_life(source.owner_id, event.amt, source)
