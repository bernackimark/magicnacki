class AllowedActivatorsError(Exception):
    ...

class AvailableManaOnlyConsidersBasicLands(Exception):
    ...

class CombosToBecomeSuccessiveTargeting(Exception):
    ...

class ConvertGenericDefinitionToDedicatedEffect(Exception):
    ...

class DualLand(Exception):
    ...

class DuplicateRun(Exception):
    ...

class EffectStateError(Exception):
    ...

class IdentityIssue(Exception):
    ...

class NeedsTestWritten(Exception):
    ...

class SequencingIssue(Exception):
    ...

class StunCounterIssue(Exception):
    ...

class TargetingMultipleAbilityPipelinePrematureToFinish(Exception):
    """If the target spec has an unlimited count (or maybe just more than one),
    in AbilityPipeline.advance(), choosing the 1st target advances to .finish() &
    .needs_targets could use a re-write"""

class TokenError(Exception):
    ...
