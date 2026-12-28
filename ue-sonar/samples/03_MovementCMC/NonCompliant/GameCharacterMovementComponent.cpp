// Category 03: Movement & CMC — NON-COMPLIANT CMC
// Triggers: ARCH-BOUNDARY-005 (2x: Vehicle include + MaxWalkSpeed outside GetMaxSpeed),
//           UE-CMC-001 (FPlatformTime::Seconds), UE-CMC-002 (AddActorWorldOffset),
//           UE-CMC-003 (SetMoveFor without PrepMoveFor)
#include "Combat/Vehicles/GameVehicleCore.h"

void UGameCharacterMovementComponent::OnSprintTagChanged(bool bSprinting)
{
    // VIOLATION(ARCH-BOUNDARY-005): Mutating MaxWalkSpeed outside GetMaxSpeed()/ctor
    MaxWalkSpeed = bSprinting ? 720.0f : 480.0f;

    // VIOLATION(UE-CMC-001): Wall-clock time breaks deterministic rollback
    const double NowSec = FPlatformTime::Seconds();
    if (NowSec > 0.0)
    {
        if (AActor* OwnerActor = UpdatedComponent->GetOwner())
        {
            // VIOLATION(UE-CMC-002): Dual displacement via AddActorWorldOffset
            OwnerActor->AddActorWorldOffset(FVector(10.0f, 0.0f, 0.0f), true);
        }
    }
}

// VIOLATION(UE-CMC-003): Asymmetric FSavedMove missing PrepMoveFor
void FSavedMove_GameCharacter::SetMoveFor(ACharacter* Character, float InDeltaTime, FVector const& NewAccel, FNetworkPredictionData_Client_Character& ClientData)
{
    Super::SetMoveFor(Character, InDeltaTime, NewAccel, ClientData);
}
