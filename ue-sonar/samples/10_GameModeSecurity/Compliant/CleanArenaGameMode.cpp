// Category 10: GameMode, Net Security, Timers & DS — COMPLIANT Source
// Fail-Closed PreLogin, paired SetTimer/ClearTimer, and NM_DedicatedServer visual guard.
#include "GameFramework/GameModeBase.h"

void ACleanArenaGameMode::PreLogin(const FString& Options, const FString& Address, const FUniqueNetIdRepl& UniqueId, FString& ErrorMessage)
{
    Super::PreLogin(Options, Address, UniqueId, ErrorMessage);
    if (!ErrorMessage.IsEmpty())
    {
        return;
    }
    if (CurrentFlowMode == EGameWorldFlowMode::None)
    {
        ErrorMessage = TEXT("Match admission closed: world flow not initialized.");
        return;
    }
}

void ACleanArenaGameMode::StartRoundFX(UMaterialInterface* Mat)
{
    if (UWorld* World = GetWorld(); IsValid(World))
    {
        World->GetTimerManager().SetTimer(RoundTimerHandle, this, &ACleanArenaGameMode::EndRound, 10.0f, false);
    }
    if (!IsNetMode(NM_DedicatedServer))
    {
        UMaterialInstanceDynamic::Create(Mat, this);
    }
}

void ACleanArenaGameMode::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    if (UWorld* World = GetWorld(); IsValid(World))
    {
        World->GetTimerManager().ClearTimer(RoundTimerHandle);
    }
    Super::EndPlay(EndPlayReason);
}
