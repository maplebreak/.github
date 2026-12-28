// Category 01: C++ Quality & Maintainability — COMPLIANT Golden Reference
// Demonstrates explicit UE types, UBlueprintFunctionLibrary for shared helpers,
// TWeakObjectPtr lambdas, verify() for side-effect checks, reverse-index removal,
// FMath::IsNearlyEqual, native GameplayTags, and bCanEverTick=false when unused.
#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "NativeGameplayTags.h"
#include "GameCombatMathLibrary.generated.h"

namespace GameCombatTags
{
    UE_DECLARE_GAMEPLAY_TAG_EXTERN(State_Staggered);
}

UCLASS()
class UGameCombatMathLibrary : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()

public:
    UFUNCTION(BlueprintPure, Category = "Combat|Math")
    static float ComputeScaledKnockback(float BaseImpulse, float WeightScale);
};
