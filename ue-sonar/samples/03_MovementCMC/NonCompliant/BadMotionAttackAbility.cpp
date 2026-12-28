// Category 03: Movement & CMC — NON-COMPLIANT GA calling legacy CMC imperative control (UE-CMC-004)
#include "Abilities/GameplayAbility.h"

void UBadMotionAttackAbility::ActivateAbility(
    const FGameplayAbilitySpecHandle Handle,
    const FGameplayAbilityActorInfo* ActorInfo,
    const FGameplayAbilityActivationInfo ActivationInfo,
    const FGameplayEventData* TriggerEventData)
{
    if (UGameCharacterMovementComponent* CMC = GetTypedMovement(ActorInfo))
    {
        // VIOLATION(UE-CMC-004): GA calls legacy imperative CMC motion control instead of MotionProfileMetaData
        CMC->StartCombatMovementControl(FVector::ForwardVector, 600.0f);
    }
}
