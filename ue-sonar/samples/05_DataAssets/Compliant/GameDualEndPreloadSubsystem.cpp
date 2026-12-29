// Category 05: DataAssets, Soft Refs & GC — COMPLIANT Lyra Dual-End Async Preload Reference
// Demonstrates Lyra Route 1B best practice:
//   1. Dedicated Server collects ONLY gameplay skeletons/montages (zero client textures/cosmetics).
//   2. Client asynchronously preloads visual/cosmetic/accessory catalogs via StreamableManager.
//   3. Hot-path readers resolve O(1) via TSoftObjectPtr::Get() with zero LoadSynchronous().
//   4. Symmetric FStreamableHandle::ReleaseHandle() in Deinitialize() prevents leak across worlds.
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "Subsystems/WorldSubsystem.h"

void UGameDualEndPreloadSubsystem::PreloadMatchCatalogAsync(
    const TArray<FSoftObjectPath>& ServerGameplayPaths,
    const TArray<FSoftObjectPath>& ClientVisualPaths)
{
    UWorld* World = GetWorld();
    if (!IsValid(World))
    {
        return;
    }

    const bool bIsDedicatedServer = (World->GetNetMode() == NM_DedicatedServer);
    const TArray<FSoftObjectPath>& TargetPaths = bIsDedicatedServer ? ServerGameplayPaths : ClientVisualPaths;
    if (TargetPaths.IsEmpty())
    {
        bPreloadReady = true;
        return;
    }

    if (ActivePreloadHandle.IsValid())
    {
        ActivePreloadHandle->ReleaseHandle();
        ActivePreloadHandle.Reset();
    }

    FStreamableManager& Streamable = UAssetManager::GetStreamableManager();
    ActivePreloadHandle = Streamable.RequestAsyncLoad(
        TargetPaths,
        FStreamableDelegate::CreateWeakLambda(this, [this]()
        {
            bPreloadReady = true;
            OnMatchCatalogPreloaded.Broadcast();
        }),
        FStreamableManager::AsyncLoadHighPriority);
}

USkeletalMesh* UGameDualEndPreloadSubsystem::ResolveCachedMeshHotPath(const TSoftObjectPtr<USkeletalMesh>& SoftMesh) const
{
    // Hot path strictly reads resident pointer via Get(); never invokes LoadSynchronous().
    return SoftMesh.Get();
}

void UGameDualEndPreloadSubsystem::Deinitialize()
{
    if (ActivePreloadHandle.IsValid())
    {
        ActivePreloadHandle->ReleaseHandle();
        ActivePreloadHandle.Reset();
    }
    Super::Deinitialize();
}
