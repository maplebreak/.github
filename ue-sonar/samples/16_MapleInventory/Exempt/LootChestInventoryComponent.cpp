// Category 16: MapleInventory — EXEMPT World Loot Chest (Everyone replication is valid for shared world chests)
#include "Components/MapleInventoryManagerComponent.h"

ULootChestInventoryComponent::ULootChestInventoryComponent()
{
    SetInventoryReplicationMode(EInventoryReplicationMode::Everyone);
}
