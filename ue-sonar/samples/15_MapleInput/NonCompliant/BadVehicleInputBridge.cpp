// Category 15: MapleInput — NON-COMPLIANT Unpaired IMC Injection (triggers UE-INPUT-003)
#include "EnhancedInputSubsystems.h"

void UBadVehicleInputBridge::MountInput(UEnhancedInputLocalPlayerSubsystem* Subsys, const UInputMappingContext* VehicleIMC)
{
    if (IsValid(Subsys) && IsValid(VehicleIMC))
    {
        Subsys->AddMappingContext(VehicleIMC, 5);
    }
}
