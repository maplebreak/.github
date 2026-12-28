// Category 02: Pawn, CharacterBase & Vehicle — COMPLIANT Reference
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "Interfaces/CombatSystemInterface.h"

UCLASS()
class AGameRideableVehicle : public ACharacter, public ICombatSystemInterface
{
    GENERATED_BODY()

public:
    virtual UMapleCombatManagerComponent* GetCombatManager_Implementation() const override;
    virtual USkeletalMeshComponent* GetCombatMesh_Implementation() const override;
};
