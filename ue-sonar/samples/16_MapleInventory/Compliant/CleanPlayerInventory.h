// Category 16: MapleInventory — COMPLIANT PlayerState Inventory & Interface Reference
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerState.h"
#include "Interfaces/InventorySystemInterface.h"
#include "Components/MapleInventoryManagerComponent.h"
#include "CleanPlayerInventory.generated.h"

UCLASS()
class ACleanInventoryPlayerState : public APlayerState, public IInventorySystemInterface
{
    GENERATED_BODY()

public:
    ACleanInventoryPlayerState()
    {
        InventoryManager = CreateDefaultSubobject<UMapleInventoryManagerComponent>(TEXT("InventoryManager"));
        InventoryManager->SetInventoryReplicationMode(EInventoryReplicationMode::OwnerOnly);
    }

    virtual UMapleInventoryManagerComponent* GetInventoryManager_Implementation() const override
    {
        return InventoryManager;
    }

private:
    UPROPERTY(VisibleAnywhere)
    TObjectPtr<UMapleInventoryManagerComponent> InventoryManager;
};
