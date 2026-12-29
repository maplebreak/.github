// Category 18: MapleInteraction — COMPLIANT Symmetric Paired Collision Lease
#include "Components/PrimitiveComponent.h"

void UCleanPairedInteractionCoordinator::AcquirePeerLease(UPrimitiveComponent* Prim, AActor* Peer)
{
    if (IsValid(Prim) && IsValid(Peer))
    {
        Prim->IgnoreActorWhenMoving(Peer, true);
    }
}

void UCleanPairedInteractionCoordinator::ReleasePeerLease(UPrimitiveComponent* Prim, AActor* Peer)
{
    if (IsValid(Prim) && IsValid(Peer))
    {
        Prim->IgnoreActorWhenMoving(Peer, false);
    }
}
