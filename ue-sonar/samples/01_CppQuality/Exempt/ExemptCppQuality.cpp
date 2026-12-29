// Category 01: C++ Quality & Maintainability — EXEMPT Reference
// Verifies zero false positives on:
// 1. Engine const_cast bridge (GetPredictionData_Client / FGameplayCueParameters)
// 2. Pure read-only check(IsValid(...)) / check(Arr.Num() > 0)
// 3. Guarded GetWorld() deref after IsValid / if check
// 4. Explicit SONAR-EXEMPT audited comment for special sentinel float
#include "CoreMinimal.h"

void UExemptCppQuality::DemonstrateLegitimateExemptions(const UObject* InObj, const TArray<int32>& Arr, float Sentinel) const
{
    check(IsValid(InObj));
    check(Arr.Num() > 0);
    checkf(InObj && InObj->Implements<UCombatDamageManagerInterface>(), TEXT("Pure template interface query is read-only"));

    OnAbilityEnded.AddLambda([InstanceDataRef = Context.GetInstanceDataStructRef(*this)](const FAbilityEndedData& Data) mutable
    {
        (void)InstanceDataRef;
        (void)Data;
    });

    if (IsValid(GetWorld()) && GetWorld()->GetTimeSeconds() > 0.0f)
    {
        FGameplayCueParameters Params;
        UObject* NonConstSource = const_cast<UObject*>(Params.SourceObject.Get());
        (void)NonConstSource;
    }

    // SONAR-EXEMPT(CPP-S5007): Exact -1.0f sentinel defined by animation timeline API
    if (Sentinel == -1.0f)
    {
        return;
    }
}
