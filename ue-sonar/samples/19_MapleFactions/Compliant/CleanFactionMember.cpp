// Category 19: MapleFactions — COMPLIANT Server-Authoritative Faction Registration
#include "CleanFactionMember.h"
#include "Components/NinjaFactionComponent.h"

void ACleanFactionMember::BeginPlay()
{
    Super::BeginPlay();
    if (HasAuthority() && IsValid(FactionComponent))
    {
        FactionComponent->AddFaction(DefaultFactionData, 0);
    }
}
