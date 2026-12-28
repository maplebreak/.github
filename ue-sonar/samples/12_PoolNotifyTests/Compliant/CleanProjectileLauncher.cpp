// Category 12: Actor Pool, Notify Bus & Honest Tests — COMPLIANT Runtime
// Uses UMapleCombatActorPoolComponent instead of raw SpawnActor<*Projectile*>.
#include "Components/ActorComponent.h"

void UCleanProjectileLauncher::LaunchFromPool(UMapleCombatActorPoolComponent* Pool, TSubclassOf<AActor> ProjClass, const FTransform& SpawnTM)
{
    if (IsValid(Pool))
    {
        Pool->AcquireActor(ProjClass, SpawnTM);
    }
}
