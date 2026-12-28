// Category 04: UInterface & L2/L3 DAG — EXEMPT Reference Source
#include "CombatAttackAbilityInterface.h"

void FExemptInterfaceUser::DispatchCppOnly(UObject* AbilityObj)
{
    if (ICombatAttackAbilityInterface* NativeIface = Cast<ICombatAttackAbilityInterface>(AbilityObj))
    {
        NativeIface->NotifyHitConfirmed();
    }
}
