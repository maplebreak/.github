// Category 03: Movement & CMC — COMPLIANT Reference
// MaxWalkSpeed set only in constructor; dynamic speed derived purely in GetMaxSpeed();
// symmetric FSavedMove SetMoveFor + PrepMoveFor; simulation time only.
#include "GameFramework/CharacterMovementComponent.h"

UGameCharacterMovementComponent::UGameCharacterMovementComponent()
{
    MaxWalkSpeed = 480.0f;
}

float UGameCharacterMovementComponent::GetMaxSpeed() const
{
    const float BaseSpeed = Super::GetMaxSpeed();
    if (IsCrouching())
    {
        return FMath::Min(BaseSpeed, MaxWalkSpeedCrouched);
    }
    return bWantsToSprint ? BaseSpeed * 1.4f : BaseSpeed;
}

void FSavedMove_GameCharacter::SetMoveFor(ACharacter* Character, float InDeltaTime, FVector const& NewAccel, FNetworkPredictionData_Client_Character& ClientData)
{
    Super::SetMoveFor(Character, InDeltaTime, NewAccel, ClientData);
    if (const UGameCharacterMovementComponent* CMC = Cast<UGameCharacterMovementComponent>(Character->GetCharacterMovement()))
    {
        bSavedWantsToSprint = CMC->bWantsToSprint;
    }
}

void FSavedMove_GameCharacter::PrepMoveFor(ACharacter* Character)
{
    Super::PrepMoveFor(Character);
    if (UGameCharacterMovementComponent* CMC = Cast<UGameCharacterMovementComponent>(Character->GetCharacterMovement()))
    {
        CMC->bWantsToSprint = bSavedWantsToSprint;
    }
}
