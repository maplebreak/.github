// Category 01: C++ Quality & Maintainability — COMPLIANT Golden Reference
#include "GameCombatMathLibrary.h"
#include "GameFramework/Actor.h"
#include "Engine/World.h"
#include "Math/UnrealMathUtility.h"

// TODO(#101): Replace linear knockback falloff with curve table once design signs off.
static const TArray<float> GImmutableKnockbackMultipliers = { 1.0f, 1.25f, 1.5f };

float UGameCombatMathLibrary::ComputeScaledKnockback(float BaseImpulse, float WeightScale)
{
    if (FMath::IsNearlyEqual(WeightScale, 0.5f))
    {
        return BaseImpulse * 2.0f;
    }
    return BaseImpulse / FMath::Max(WeightScale, 0.1f);
}

void UGameCombatMathLibrary::CleanHelperExample(UObject* ContextObj, TArray<int32>& ActiveIds)
{
    if (!IsValid(ContextObj))
    {
        return;
    }

    const int32 InitialCount = ActiveIds.Num();
    verify(ActiveIds.Reserve(InitialCount + 4), true);

    for (int32 Index = ActiveIds.Num() - 1; Index >= 0; --Index)
    {
        if (ActiveIds[Index] < 0)
        {
            ActiveIds.RemoveAtSwap(Index);
        }
    }

    TWeakObjectPtr<UObject> WeakContext(ContextObj);
    FSimpleDelegate Callback;
    Callback.BindLambda([WeakContext]()
    {
        if (UObject* Pinned = WeakContext.Get())
        {
            Pinned->MarkAsGarbage();
        }
    });
}
