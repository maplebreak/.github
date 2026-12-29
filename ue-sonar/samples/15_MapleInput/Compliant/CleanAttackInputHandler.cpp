// Category 15: MapleInput — COMPLIANT Thin Stateless InputHandler Reference
// Handlers only translate EnhancedInput triggers + read-only context into GameplayEvents via UMapleInputManagerComponent.
#include "Components/MapleInputManagerComponent.h"
#include "GameplayTagContainer.h"
#include "MapleInputHandler.h"

void UCleanAttackInputHandler::HandleTriggeredEvent_Implementation(
    UMapleInputManagerComponent* Manager,
    const FInputActionValue& Value,
    const UInputAction* InputAction) const
{
    if (!IsValid(Manager) || !IsValid(InputAction))
    {
        return;
    }
    Manager->SendGameplayEventToOwner(ActionEventTag, Value, InputAction);
}
