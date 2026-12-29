// Category 17: MapleBot / AI — NON-COMPLIANT AIController Tick Combat Mutation (triggers UE-AI-001)
#include "AbilitySystemComponent.h"

void ABadBotAIController::Tick(const float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (IsValid(CachedASC) && IsValid(TargetASC))
    {
        CachedASC->ApplyGameplayEffectToTarget(nullptr, TargetASC, 1.0f, CachedASC->MakeEffectContext());
    }
}
