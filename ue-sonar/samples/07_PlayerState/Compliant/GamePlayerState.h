// Category 07: PlayerState & FFastArraySerializer — COMPLIANT Reference
// <= 4 top-level replicated anchors; modular FGameplayTagStackContainer with WithNetDeltaSerializer=true;
// zero visual/physics components on PlayerState.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerState.h"
#include "Net/Serialization/FastArraySerializer.h"

USTRUCT()
struct FGameStatTagStack : public FFastArraySerializerItem
{
    GENERATED_BODY()
    UPROPERTY()
    FGameplayTag Tag;
    UPROPERTY()
    int32 StackCount = 0;
};

USTRUCT()
struct FGameStatTagStackContainer : public FFastArraySerializer
{
    GENERATED_BODY()
    UPROPERTY()
    TArray<FGameStatTagStack> Stacks;
};

template<>
struct TStructOpsTypeTraits<FGameStatTagStackContainer> : public TStructOpsTypeTraitsBase2<FGameStatTagStackContainer>
{
    enum { WithNetDeltaSerializer = true };
};

UCLASS()
class AGamePlayerState : public APlayerState
{
    GENERATED_BODY()

public:
    UPROPERTY(Replicated)
    FGameStatTagStackContainer StatTags;

    UPROPERTY(Replicated)
    FName SelectedClassId;
};
