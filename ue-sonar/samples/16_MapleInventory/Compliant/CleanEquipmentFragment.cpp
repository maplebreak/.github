// Category 16: MapleInventory — COMPLIANT Pure Data ItemFragment Reference
#include "GameplayTagContainer.h"

bool UCleanEquipmentFragment::CanEquipForTags(const FGameplayTagContainer& OwnerTags) const
{
    return RequiredOwnerTags.IsEmpty() || RequiredOwnerTags.Matches(OwnerTags);
}
