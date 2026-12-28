// Category 05: DataAssets, Soft Refs & GC — COMPLIANT Reference
// Uses UPROPERTY() TObjectPtr / TSoftObjectPtr + TWeakObjectPtr; stack-only helper outside USTRUCT.
#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "GameWeaponDataAsset.generated.h"

USTRUCT()
struct FGameWeaponSpec
{
    GENERATED_BODY()

    UPROPERTY(EditDefaultsOnly)
    TObjectPtr<UAnimMontage> PrimaryMontage = nullptr;
};

class FStackOnlyWeaponBuilder
{
    AActor* TransientOwner = nullptr;
};

UCLASS()
class UGameWeaponDataAsset : public UPrimaryDataAsset
{
    GENERATED_BODY()

public:
    UPROPERTY(EditDefaultsOnly)
    TSoftObjectPtr<UAnimMontage> HeavyMontage;

    TWeakObjectPtr<UStaticMeshComponent> WeakPreviewMesh;
};
