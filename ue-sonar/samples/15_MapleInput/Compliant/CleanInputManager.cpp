// Category 15: MapleInput — COMPLIANT Centralized InputManager Reference
// Security allowlist and paired AddMappingContext/RemoveMappingContext live in UMapleInputManagerComponent.
#include "Components/MapleInputManagerComponent.h"
#include "EnhancedInputSubsystems.h"

bool UCleanInputManagerComponent::IsServerGameplayEventAllowed(const FGameplayTag& EventTag) const
{
    return EventTag.IsValid() && AllowedServerEventTags.HasTagExact(EventTag);
}

void UCleanInputManagerComponent::BindContext(UEnhancedInputLocalPlayerSubsystem* Subsys, const UInputMappingContext* Context)
{
    if (IsValid(Subsys) && IsValid(Context))
    {
        Subsys->AddMappingContext(Context, 1);
    }
}

void UCleanInputManagerComponent::UnbindContext(UEnhancedInputLocalPlayerSubsystem* Subsys, const UInputMappingContext* Context)
{
    if (IsValid(Subsys) && IsValid(Context))
    {
        Subsys->RemoveMappingContext(Context);
    }
}
