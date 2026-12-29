// Category 11: GAS / GA / GE / GC — EXEMPT Multi-TU ASC Lifecycle Reference
// Split translation units implementing U*AbilitySystemComponent::* methods (e.g. to obey <= 800L
// monolith caps) retain full ASC montage-transition ownership and are exempt from UE-MAPLE-004.
#include "AbilitySystemComponent.h"
#include "Animation/AnimInstance.h"

void UGameAbilitySystemComponent::StopActiveMontageForLifecycleTransition(UAbilitySystemComponent* TargetASC)
{
    if (IsValid(TargetASC))
    {
        TargetASC->CurrentMontageStop();
    }
}

void UGameAbilitySystemComponent::ResyncReplicatedMontageAfterSkeletonSwap(UAbilitySystemComponent* TargetASC, const float PlayRate)
{
    if (!IsValid(TargetASC) || !TargetASC->AbilityActorInfo.IsValid())
    {
        return;
    }
    UAnimMontage* RepMontage = TargetASC->GetCurrentMontage();
    UAnimInstance* AnimInst = TargetASC->AbilityActorInfo->GetAnimInstance();
    if (IsValid(RepMontage) && IsValid(AnimInst) && !AnimInst->Montage_IsPlaying(RepMontage))
    {
        AnimInst->Montage_Play(RepMontage, PlayRate);
    }
}
