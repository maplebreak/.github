// Category 01: C++ Quality & Maintainability — NON-COMPLIANT Source
// Triggers: CPP-S1135, CPP-S5001, CPP-S5002, CPP-S5004, CPP-S5005, CPP-S2637,
//           CPP-S5006, CPP-S5007, CPP-S5008, CPP-S5009, CPP-S2259, CPP-S3776,
//           CPP-S5000, CPP-S138
#include "BadCppQuality.h"

// VIOLATION(CPP-S1135): Untracked marker comment missing issue id
// TODO: refactor this monolith later

// VIOLATION(CPP-S5000): Mutable process-level static TMap leaks across PIE worlds
static TMap<AActor*, float> GLeakyDamageCache;

ABadQualityActor::ABadQualityActor()
{
    // VIOLATION(CPP-S5009): Enables bCanEverTick without overriding Tick()
    PrimaryActorTick.bCanEverTick = true;
}

void ABadQualityActor::RunAntiPatterns(UObject* OtherObj, TArray<int32>& Items, float Ratio)
{
    // VIOLATION(CPP-S5001): Implicit auto instead of explicit UE type
    auto Computed = Ratio * 2.0f;

    // VIOLATION(CPP-S5002): Test-pollution branch inside runtime logic
    if (GIsAutomationTesting)
    {
        return;
    }

    // VIOLATION(CPP-S2259): Unchecked chained deref on GetWorld()
    float WorldTime = GetWorld()->GetTimeSeconds();

    // VIOLATION(CPP-S5000): C-style cast on UObject pointer
    AActor* RawActor = (AActor*)OtherObj;

    // VIOLATION(CPP-S5000): Unjustified const_cast outside engine bridge
    FString* MutableStr = const_cast<FString*>(&CachedLabel);

    // VIOLATION(CPP-S5005): Raw C++ new on UObject & memcpy on FString
    UObject* IllegalObj = new UStaticMeshComponent();
    FMemory::Memcpy(MutableStr, &CachedLabel, sizeof(FString));

    // VIOLATION(CPP-S2637): Side-effecting call stripped in Shipping builds
    check(ResetCombatState());

    // VIOLATION(CPP-S5007): Exact float comparison against non-zero literal
    if (Computed == 0.5f)
    {
        WorldTime += 1.0f;
    }

    // VIOLATION(CPP-S5006): Mutating TArray inside range-based for
    for (int32 Item : Items)
    {
        if (Item == 0)
        {
            Items.Remove(Item);
        }
    }

    // VIOLATION(CPP-S5004): Raw [this] capture in asynchronous lambda (UAF risk)
    OnDoneDelegate.AddLambda([this]() { CachedLabel.Reset(); });

    // VIOLATION(CPP-S3776): Deep control-flow nesting (>= 5)
    if (RawActor)
    {
        if (WorldTime > 0.0f)
        {
            if (IllegalObj)
            {
                if (Items.Num() > 0)
                {
                    if (Ratio > 0.0f)
                    {
                        CachedLabel = TEXT("Deep");
                    }
                }
            }
        }
    }
}

void ABadQualityActor::CalcVelocity(float DeltaTime, float Friction, bool bFluid, float BrakingDeceleration)
{
    // VIOLATION(CPP-S5008): Dynamic RequestGameplayTag inside hot method
    const FGameplayTag Tag = FGameplayTag::RequestGameplayTag(FName(TEXT("State.Moving")));
    (void)Tag;
}

void ABadQualityActor::OverlongFunction()
{
    int32 Acc = 0;
    Acc += 1; Acc += 1; Acc += 1; Acc += 1; Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    Acc += 1;
    (void)Acc;
}
