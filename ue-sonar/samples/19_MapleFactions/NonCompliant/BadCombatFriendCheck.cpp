// Category 19: MapleFactions — NON-COMPLIANT Hardcoded Player-vs-AI Team Check (triggers UE-FACTION-002)
#include "GameFramework/Pawn.h"

bool UBadCombatFriendCheck::IsFriendlyTarget(const APawn* InstigatorPawn, const APawn* TargetPawn)
{
    if (!IsValid(InstigatorPawn) || !IsValid(TargetPawn))
    {
        return false;
    }
    return InstigatorPawn->IsPlayerControlled() == TargetPawn->IsPlayerControlled();
}
