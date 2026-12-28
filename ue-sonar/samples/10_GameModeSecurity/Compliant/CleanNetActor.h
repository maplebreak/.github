// Category 10: GameMode, Net Security, Timers & DS — COMPLIANT Header
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"

UCLASS()
class ACleanNetActor : public AActor
{
    GENERATED_BODY()

public:
    UFUNCTION(Server, Reliable, WithValidation)
    void ServerSubmitIntent(FGameplayTag IntentTag);

    UFUNCTION(NetMulticast, Unreliable)
    void MulticastCosmeticCue();
};
