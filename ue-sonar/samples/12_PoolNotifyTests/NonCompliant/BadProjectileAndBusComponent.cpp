// Category 12: Actor Pool & Notify Bus — NON-COMPLIANT Runtime
// Triggers: UE-MAPLE-002 (unpooled SpawnActor<*Projectile*>),
//           UE-POOL-001 (non-GA subscribing GenericGameplayEventCallbacks)
#include "AbilitySystemComponent.h"

void UBadProjectileAndBusComponent::FireAndHijack(UWorld* World, UAbilitySystemComponent* ASC, TSubclassOf<AGameProjectile> ProjCls)
{
    // VIOLATION(UE-MAPLE-002): Direct SpawnActor<*Projectile*> bypasses UMapleCombatActorPoolComponent
    World->SpawnActor<AGameProjectile>(ProjCls, FVector::ZeroVector, FRotator::ZeroRotator);

    // VIOLATION(UE-POOL-001): Non-GA component hijacks AnimNotify GameplayEvent bus directly
    ASC->GenericGameplayEventCallbacks.FindOrAdd(HitEventTag).AddUObject(this, &UBadProjectileAndBusComponent::OnHijackedEvent);
}
