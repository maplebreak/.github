// Category 11: GAS / GA / GE / GC — NON-COMPLIANT Non-GA Component
// Triggers: UE-MAPLE-004 (shadow PlayAnimMontage outside GA/ASC/Preview),
//           UE-GAS-001 (Infinite DynamicGrantedTags GE + manual FTimer removal outside GA)
#include "GameplayEffect.h"

void UBadExternalCombatComponent::LockVictimWithHack(ACharacter* Target, UAbilitySystemComponent* TargetASC)
{
    // VIOLATION(UE-MAPLE-004): Shadow montage call outside GA/ASC/Preview
    Target->PlayAnimMontage(ShadowHitMontage);

    // VIOLATION(UE-GAS-001): Non-GA component creates Infinite DynamicGrantedTags GE + manual FTimer removal
    UGameplayEffect* LockGE = NewObject<UGameplayEffect>(this);
    LockGE->DurationPolicy = EGameplayEffectDurationType::Infinite;
    FGameplayEffectSpec Spec(LockGE, TargetASC->MakeEffectContext(), 1.0f);
    Spec.DynamicGrantedTags.AddTag(LockTag);
    ActiveLockHandle = TargetASC->ApplyGameplayEffectSpecToSelf(Spec);

    if (UWorld* World = GetWorld(); IsValid(World))
    {
        World->GetTimerManager().SetTimer(LockTimerHandle, this, &UBadExternalCombatComponent::ReleaseLock, 2.0f, false);
    }
}

void UBadExternalCombatComponent::ReleaseLock()
{
    if (UWorld* World = GetWorld(); IsValid(World))
    {
        World->GetTimerManager().ClearTimer(LockTimerHandle);
    }
}
