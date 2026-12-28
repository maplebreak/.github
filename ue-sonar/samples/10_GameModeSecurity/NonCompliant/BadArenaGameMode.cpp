// Category 10: GameMode, Net Security, Timers & DS — NON-COMPLIANT GameMode
// Triggers: UE-GM-001 (Fail-Open PreLogin), UE-LYRA-006 (SetTimer without ClearTimer),
//           UE-LYRA-009 (MID/Niagara without NM_DedicatedServer guard)
#include "GameFramework/GameModeBase.h"

// VIOLATION(UE-GM-001): PreLogin fails OPEN when FlowMode is None (returns without ErrorMessage)
void ABadArenaGameMode::PreLogin(const FString& Options, const FString& Address, const FUniqueNetIdRepl& UniqueId, FString& ErrorMessage)
{
    if (CurrentFlowMode == EGameWorldFlowMode::None)
    {
        return;
    }
}

void ABadArenaGameMode::SpawnRoundVisuals(UMaterialInterface* Mat)
{
    // VIOLATION(UE-LYRA-006): SetTimer without paired ClearTimer anywhere in file
    FTimerHandle OrphanHandle;
    if (UWorld* World = GetWorld(); IsValid(World))
    {
        World->GetTimerManager().SetTimer(OrphanHandle, this, &ABadArenaGameMode::OnExpired, 3.0f, false);
    }

    // VIOLATION(UE-LYRA-009): Creates MID in non-UI/non-GCN file without NM_DedicatedServer guard
    UMaterialInstanceDynamic::Create(Mat, this);
}
