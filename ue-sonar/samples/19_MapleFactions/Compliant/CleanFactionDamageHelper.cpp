// Category 19: MapleFactions — COMPLIANT Combat Attitude Check via UMapleFactionFunctionLibrary
#include "MapleFactionFunctionLibrary.h"

bool UCleanCombatDamageFilter::ShouldIgnoreFriendlyHit(const AActor* InstigatorActor, const AActor* TargetActor)
{
    return UMapleFactionFunctionLibrary::IsFriendly(InstigatorActor, TargetActor);
}
