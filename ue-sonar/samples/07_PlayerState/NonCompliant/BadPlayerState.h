// Category 07: PlayerState & FFastArraySerializer — NON-COMPLIANT Header
// Triggers: ARCH-BOUNDARY-001 (visual SkeletalMeshComponent on PS),
//           UE-PS-001 (FFastArraySerializer missing WithNetDeltaSerializer trait),
//           UE-PS-002 (> 4 top-level Replicated properties bloating PlayerState)
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerState.h"
#include "Net/Serialization/FastArraySerializer.h"

// VIOLATION(UE-PS-001): Missing TStructOpsTypeTraits<FBrokenStatArray> WithNetDeltaSerializer = true
USTRUCT()
struct FBrokenStatArray : public FFastArraySerializer
{
    GENERATED_BODY()
};

UCLASS()
class ABadPlayerState : public APlayerState
{
    GENERATED_BODY()

public:
    // VIOLATION(ARCH-BOUNDARY-001): Visual mesh component on PlayerState
    UPROPERTY()
    TObjectPtr<USkeletalMeshComponent> IllegalMesh;

    // VIOLATION(UE-PS-002): > 4 top-level Replicated fields instead of modular UActorComponent
    UPROPERTY(Replicated)
    int32 Kills = 0;
    UPROPERTY(Replicated)
    int32 Deaths = 0;
    UPROPERTY(Replicated)
    int32 Assists = 0;
    UPROPERTY(Replicated)
    int32 DamageDealt = 0;
    UPROPERTY(Replicated)
    bool bLobbyReady = false;
};
