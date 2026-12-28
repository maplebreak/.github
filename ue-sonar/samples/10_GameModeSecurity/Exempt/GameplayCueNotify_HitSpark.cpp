// Category 10: Dedicated Server — EXEMPT Reference
// GameplayCueNotify_Static / Actor runs exclusively on cosmetic clients;
// spawning Niagara without an explicit NM_DedicatedServer check is exempt from UE-LYRA-009.
#include "GameplayCueNotify_Static.h"
#include "NiagaraFunctionLibrary.h"

bool UGameplayCueNotify_HitSpark::OnExecute_Implementation(AActor* MyTarget, const FGameplayCueParameters& Parameters) const
{
    UNiagaraFunctionLibrary::SpawnSystemAtLocation(MyTarget, SparkNiagara, FVector::ZeroVector);
    return true;
}
