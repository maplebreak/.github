// Category 02: Pawn, CharacterBase & Vehicle — NON-COMPLIANT Vehicle Header (UE-PAWN-002)
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "Interfaces/CombatSystemInterface.h"

// VIOLATION(UE-PAWN-002): Implements ICombatSystemInterface without GetCombatMesh_Implementation
UCLASS()
class ABadRideableVehicle : public ACharacter, public ICombatSystemInterface
{
    GENERATED_BODY()

public:
    void MountPilot(ACharacter* Pilot);
};
