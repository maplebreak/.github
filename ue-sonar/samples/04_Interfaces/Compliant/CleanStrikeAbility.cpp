// Category 04: UInterface & L2/L3 DAG — COMPLIANT Reference
// Collaborates via Blueprint-safe Implements<U*>() + Execute_*; GA uses ActorInfo only;
// ASC stays strictly within L2 without L3 domain headers.
#include "Abilities/GameplayAbility.h"
#include "Interfaces/CombatDamageableInterface.h"

void UCleanStrikeAbility::ApplyHit(AActor* TargetActor) const
{
    if (IsValid(TargetActor) && TargetActor->Implements<UCombatDamageableInterface>())
    {
        ICombatDamageableInterface::Execute_ApplyCombatDamage(TargetActor, 25.0f);
    }
}
