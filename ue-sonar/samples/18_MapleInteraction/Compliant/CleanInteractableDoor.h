// Category 18: MapleInteraction — COMPLIANT Target Interface & Authority Reference
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Interfaces/InteractionTargetInterface.h"
#include "CleanInteractableDoor.generated.h"

class UMapleInteractionTargetComponent;

UCLASS()
class ACleanInteractableDoor : public AActor, public IInteractionTargetInterface
{
    GENERATED_BODY()

public:
    virtual UMapleInteractionTargetComponent* GetInteractionTargetComponent_Implementation() const override
    {
        return InteractionTarget;
    }

    bool ExecuteInteraction_Implementation(AActor* Interactor);

private:
    UPROPERTY(VisibleAnywhere)
    TObjectPtr<UMapleInteractionTargetComponent> InteractionTarget;
};
