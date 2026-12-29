// Category 18: MapleInteraction — COMPLIANT Server-Authoritative ExecuteInteraction
#include "CleanInteractableDoor.h"

bool ACleanInteractableDoor::ExecuteInteraction_Implementation(AActor* Interactor)
{
    if (!HasAuthority() || !IsValid(Interactor))
    {
        return false;
    }
    SetActorLocation(GetActorLocation() + FVector(0.0, 0.0, 120.0));
    return true;
}
