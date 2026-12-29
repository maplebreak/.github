// Category 18: MapleInteraction — NON-COMPLIANT Global ECC_Pawn Ignore & Unpaired Lease (triggers UE-INTERACT-002, UE-INTERACT-003)
#include "Components/PrimitiveComponent.h"

void UBadPairedInteractionCoordinator::BeginPairedGrab(UPrimitiveComponent* Capsule, AActor* Victim)
{
    if (IsValid(Capsule) && IsValid(Victim))
    {
        Capsule->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
        Capsule->IgnoreActorWhenMoving(Victim, true);
    }
}
