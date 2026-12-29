// Category 19: MapleFactions — NON-COMPLIANT Unchecked Faction Mutation in BeginPlay (triggers UE-FACTION-001)
#include "BadFactionMember.h"
#include "Components/NinjaFactionComponent.h"

void ABadFactionMember::BeginPlay()
{
    Super::BeginPlay();
    if (IsValid(FactionComponent))
    {
        FactionComponent->AddFaction(DefaultFactionData, 0);
    }
}
