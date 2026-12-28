// Category 01: C++ Quality & Maintainability — NON-COMPLIANT Header (CPP-S5003)
#pragma once

#include "CoreMinimal.h"

namespace GameDamageHelpers
{
    // VIOLATION(CPP-S5003): Bare cross-file business namespace exporting free functions;
    // must be migrated to a UBlueprintFunctionLibrary subclass.
    float ComputeRawDamage(float BasePower, float Multiplier);
}
