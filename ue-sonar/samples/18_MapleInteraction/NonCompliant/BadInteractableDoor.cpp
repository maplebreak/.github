// Category 18: MapleInteraction — NON-COMPLIANT Unchecked Authority Execution (triggers UE-INTERACT-001)
#include "BadInteractableDoor.h"

bool ABadInteractableDoor::ExecuteInteraction_Implementation(AActor* Interactor)
{
    if (!IsValid(Interactor))
    {
        return false;
    }
    SetActorLocation(GetActorLocation() + FVector(0.0, 0.0, 120.0));
    return true;
}
