// Category 18: MapleInteraction — NON-COMPLIANT Target Missing Interface Override (triggers UE-INTERACT-001)
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Interfaces/InteractionTargetInterface.h"
#include "BadInteractableDoor.generated.h"

UCLASS()
class ABadInteractableDoor : public AActor, public IInteractionTargetInterface
{
    GENERATED_BODY()

public:
    bool ExecuteInteraction_Implementation(AActor* Interactor);
};
