// Category 15: MapleInput — NON-COMPLIANT InputHandler (triggers UE-INPUT-002)
#pragma once

#include "CoreMinimal.h"
#include "GameplayTagContainer.h"
#include "MapleInputHandler.h"
#include "BadAttackInputHandler.generated.h"

UCLASS()
class UBadAttackInputHandler : public UMapleInputHandler
{
    GENERATED_BODY()

public:
    UPROPERTY(EditDefaultsOnly)
    FGameplayTagContainer AllowedEventTags;

    UFUNCTION(Server, Reliable, WithValidation)
    void ServerFireFromHandler(FGameplayTag Tag);
};
