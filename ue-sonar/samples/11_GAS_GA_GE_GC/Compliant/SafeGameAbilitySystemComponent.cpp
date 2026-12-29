// Category 11: GAS / GA / GE / GC — COMPLIANT Reference
// Uses ExecuteGameplayCueLocally, UE 5.7 AddLooseGameplayTags with EGameplayTagReplicationState,
// persistent PS-ASC guard on DestroyActiveState, and zero shadow montages or direct rotation writes.
#include "AbilitySystemComponent.h"

void USafeGameAbilitySystemComponent::DestroyActiveState()
{
    if (IsPersistentPlayerStateOwner())
    {
        return;
    }
    Super::DestroyActiveState();
}

void USafeGameAbilitySystemComponent::InitAbilityActorInfo(AActor* InOwnerActor, AActor* InAvatarActor)
{
    if (IsValid(InOwnerActor) && InOwnerActor != InAvatarActor)
    {
        ResetAvatarTransientState();
    }
    else
    {
        ResetAbilitySystemComponent();
    }
}

void USafeGameAbilitySystemComponent::ApplySafeState(const FGameplayTagContainer& Tags, const FGameplayTag& CueTag, const FGameplayCueParameters& Params)
{
    #if (ENGINE_MAJOR_VERSION > 5) || (ENGINE_MAJOR_VERSION == 5 && ENGINE_MINOR_VERSION >= 7)
    AddLooseGameplayTags(Tags, 1, EGameplayTagReplicationState::TagAndCountToAll);
    #else
    AddReplicatedLooseGameplayTags(Tags);
    #endif

    ExecuteGameplayCueLocally(CueTag, Params);
}
