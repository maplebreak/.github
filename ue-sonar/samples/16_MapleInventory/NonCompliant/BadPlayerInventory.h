// Category 16: MapleInventory — NON-COMPLIANT Player Inventory (triggers UE-INV-001, UE-INV-003)
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerState.h"
#include "Interfaces/InventorySystemInterface.h"
#include "Components/MapleInventoryManagerComponent.h"
#include "BadPlayerInventory.generated.h"

UCLASS()
class ABadInventoryPlayerState : public APlayerState, public IInventorySystemInterface
{
    GENERATED_BODY()

public:
    ABadInventoryPlayerState()
    {
        InventoryManager = CreateDefaultSubobject<UMapleInventoryManagerComponent>(TEXT("InventoryManager"));
        InventoryManager->SetInventoryReplicationMode(EInventoryReplicationMode::Everyone);
    }

private:
    UPROPERTY(VisibleAnywhere)
    TObjectPtr<UMapleInventoryManagerComponent> InventoryManager;
};
