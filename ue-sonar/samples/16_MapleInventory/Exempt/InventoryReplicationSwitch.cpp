// Category 16: MapleInventory — EXEMPT Enum Switch/Case & Shared Manager Reference
// Reading EInventoryReplicationMode::Everyone inside a switch/case (or setting it on a Shared container)
// MUST NOT trigger UE-INV-001.
#include "Components/MapleInventoryManagerComponent.h"

ELifetimeCondition UMapleInventoryManagerComponent::GetSubObjectReplicationCondition() const
{
    switch (ReplicationMode)
    {
        case EInventoryReplicationMode::Everyone:
            return COND_None;
        default:
            return COND_OwnerOnly;
    }
}
