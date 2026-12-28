// Category 04: UInterface & L2/L3 DAG — EXEMPT Reference
// C++-only UINTERFACE(meta=(CannotImplementInterfaceInBlueprint)) has no Execute_* thunks,
// so direct Cast<ICombatAttackAbilityInterface> is strictly exempt from UE-MAPLE-001.
#pragma once

#include "CoreMinimal.h"
#include "UObject/Interface.h"

UINTERFACE(MinimalAPI, meta = (CannotImplementInterfaceInBlueprint))
class UCombatAttackAbilityInterface : public UInterface
{
    GENERATED_BODY()
};

class ICombatAttackAbilityInterface
{
    GENERATED_BODY()
public:
    virtual void NotifyHitConfirmed() = 0;
};
