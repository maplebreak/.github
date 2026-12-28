// Category 02: Pawn, CharacterBase & Vehicle — NON-COMPLIANT CharacterBase
// Triggers: ARCH-BOUNDARY-003, UE-MAPLE-005, UE-PAWN-003, UE-LYRA-008
#include "EngineUtils.h"

AGameCharacterBase::AGameCharacterBase()
{
    // VIOLATION(UE-PAWN-003): Hardcoding bAlwaysRelevant=true on Pawn/Character
    bAlwaysRelevant = true;
}

void AGameCharacterBase::InitializeAbilities()
{
    // VIOLATION(ARCH-BOUNDARY-003): Branching in CharacterBase instead of Player vs AI polymorphism
    if (UsesPlayerStateAbilitySystem())
    {
        // VIOLATION(UE-MAPLE-005): Subscribes Ready without paired OnAbilitySystemCleared
        OnAbilitySystemReady.AddUObject(this, &AGameCharacterBase::OnAscReady);
    }
}

void AGameCharacterBase::Tick(float DeltaTime)
{
    Super::Tick(DeltaTime);
    // VIOLATION(UE-LYRA-008): O(N) TActorIterator scan inside hot Tick()
    for (TActorIterator<AActor> It(GetWorld()); It; ++It)
    {
        (void)*It;
    }
}
