// Category 13: AnimInstance & Linked Anim Layers — COMPLIANT Reference
// Uses event-driven RegisterGameplayTagEvent bound in NativeInitializeAnimation,
// symmetrically unbound in NativeUninitializeAnimation via RemoveAll(this),
// and computes pure thread-safe math in NativeThreadSafeUpdateAnimation.
#include "Animation/AnimInstance.h"

void UGameLocomotionAnimInstance::NativeInitializeAnimation()
{
    Super::NativeInitializeAnimation();
    if (UAbilitySystemComponent* ASC = CachedASC.Get())
    {
        ASC->RegisterGameplayTagEvent(StaggerTag).AddUObject(this, &UGameLocomotionAnimInstance::OnStaggerTagChanged);
    }
}

void UGameLocomotionAnimInstance::NativeUninitializeAnimation()
{
    if (UAbilitySystemComponent* ASC = CachedASC.Get())
    {
        ASC->RegisterGameplayTagEvent(StaggerTag).RemoveAll(this);
    }
    Super::NativeUninitializeAnimation();
}

void UGameLocomotionAnimInstance::NativeThreadSafeUpdateAnimation(float DeltaSeconds)
{
    Super::NativeThreadSafeUpdateAnimation(DeltaSeconds);
    GroundSpeed = CachedVelocity.Size2D();
    bIsMoving = GroundSpeed > 3.0f;
}
