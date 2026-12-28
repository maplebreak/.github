// Category 02: Pawn, CharacterBase & Vehicle — COMPLIANT Reference
// Polymorphic CharacterBase thin shell (<=180L), paired Ready/Cleared ASC lifecycle,
// default distance-culled net relevancy, and zero per-frame TActorIterator scans.
#include "GameFramework/Character.h"

AGameCharacterBase::AGameCharacterBase()
{
    bAlwaysRelevant = false;
    PrimaryActorTick.bCanEverTick = false;
}

void AGameCharacterBase::BindAbilityLifecycle(UGameCombatComponent* Comp)
{
    if (!IsValid(Comp))
    {
        return;
    }
    OnAbilitySystemReady.AddUObject(Comp, &UGameCombatComponent::HandleAbilitySystemReady);
    OnAbilitySystemCleared.AddUObject(Comp, &UGameCombatComponent::HandleAbilitySystemCleared);
}
