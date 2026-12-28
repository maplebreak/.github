// Category 05: DataAssets, Soft Refs & GC — NON-COMPLIANT Source (UE-LYRA-001 BLOCKER + UE-LYRA-002 P1)
#include "BadWeaponDataAsset.h"

UAnimMontage* UBadWeaponDataAsset::LoadWeaponMontageBadly() const
{
    // VIOLATION(UE-LYRA-001 BLOCKER): Hardcoded /Game/ path risks Shipping Cook drop
    // VIOLATION(UE-LYRA-002 CRITICAL): P1 combat-path synchronous LoadObject hitch
    return LoadObject<UAnimMontage>(nullptr, TEXT("/Game/Combat/AM_UncookedCombo.AM_UncookedCombo"));
}
