// Category 11: GAS / GA / GE / GC — NON-COMPLIANT GameplayAbility
// Triggers: UE-LYRA-004 (3x: ExecuteGameplayCue, AddReplicatedLooseGameplayTag, ResetAbilitySystemComponent),
//           ARCH-BOUNDARY-006 (SetActorRotation in GA)
#include "Abilities/GameplayAbility.h"

void UBadGasAbility::ActivateBadly(UAbilitySystemComponent* ASC, AActor* Avatar, const FGameplayTag& Tag)
{
    // VIOLATION(UE-LYRA-004): Replicated ExecuteGameplayCue strips RawMagnitude in Mixed mode
    ASC->ExecuteGameplayCue(Tag);

    // VIOLATION(UE-LYRA-004): Deprecated UE 5.7 ReplicatedLooseGameplayTag API
    ASC->AddReplicatedLooseGameplayTag(Tag);

    // VIOLATION(UE-LYRA-004): Irreversible teardown on persistent PS-ASC
    ASC->ResetAbilitySystemComponent();

    // VIOLATION(ARCH-BOUNDARY-006): GA mutates Actor rotation directly instead of CMC
    Avatar->SetActorRotation(FRotator::ZeroRotator);
}
