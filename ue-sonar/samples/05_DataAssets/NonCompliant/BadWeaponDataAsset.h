// Category 05: DataAssets, Soft Refs & GC — NON-COMPLIANT Header (UE-LYRA-005)
#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"

UCLASS()
class UBadWeaponDataAsset : public UPrimaryDataAsset
{
    GENERATED_BODY()

public:
    // VIOLATION(UE-LYRA-005): Missing UPROPERTY() leaves TObjectPtr invisible to GC
    TObjectPtr<UAnimMontage> UnmanagedMontage;

    UPROPERTY(EditDefaultsOnly)
    TObjectPtr<UAnimMontage> ManagedMontage;
};
