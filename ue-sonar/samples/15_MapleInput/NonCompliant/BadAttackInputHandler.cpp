// Category 15: MapleInput — NON-COMPLIANT InputHandler (triggers UE-INPUT-001)
#include "AbilitySystemComponent.h"
#include "GameFramework/Character.h"

void UBadAttackInputHandler::HandleTriggeredEvent_Implementation(
    UAbilitySystemComponent* ASC,
    ACharacter* OwnerChar,
    UAnimMontage* AttackMontage) const
{
    if (IsValid(ASC))
    {
        ASC->ApplyGameplayEffectToSelf(nullptr, 1.0f, ASC->MakeEffectContext());
    }
    if (IsValid(OwnerChar) && IsValid(AttackMontage))
    {
        OwnerChar->LaunchCharacter(FVector(400.0, 0.0, 200.0), true, true);
    }
}
