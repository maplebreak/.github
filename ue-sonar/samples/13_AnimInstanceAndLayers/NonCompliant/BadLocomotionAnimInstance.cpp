// Category 13: AnimInstance & Linked Anim Layers — NON-COMPLIANT AnimInstance
// Triggers: UE-ANIM-001 (game-thread-only FindComponentByClass inside NativeThreadSafeUpdateAnimation),
//           UE-ANIM-002 (per-frame HasMatchingGameplayTag polling in anim update),
//           UE-ANIM-003 (RegisterGameplayTagEvent without NativeUninitializeAnimation + RemoveAll(this))
#include "Animation/AnimInstance.h"

void UBadLocomotionAnimInstance::NativeInitializeAnimation()
{
    Super::NativeInitializeAnimation();
    // VIOLATION(UE-ANIM-003): Subscribes RegisterGameplayTagEvent with no NativeUninitializeAnimation cleanup
    CachedASC->RegisterGameplayTagEvent(StaggerTag).AddUObject(this, &UBadLocomotionAnimInstance::OnStaggerChanged);
}

void UBadLocomotionAnimInstance::NativeThreadSafeUpdateAnimation(float DeltaSeconds)
{
    Super::NativeThreadSafeUpdateAnimation(DeltaSeconds);
    // VIOLATION(UE-ANIM-001): Game-thread-only FindComponentByClass called on animation worker thread
    UGameCombatComponent* Comp = TryGetPawnOwner()->FindComponentByClass<UGameCombatComponent>();
    (void)Comp;

    // VIOLATION(UE-ANIM-002): Polls HasMatchingGameplayTag every animation tick
    bIsStaggered = CachedASC->HasMatchingGameplayTag(StaggerTag);
}
