// Category 17: MapleBot / AI — COMPLIANT AIController + Minimal ASC + StateTree Task Reference
#include "AI/MapleBotAIController.h"
#include "Components/MapleBotStateTreeComponent.h"

void ACleanBotAIController::OnPossess(APawn* InPawn)
{
    Super::OnPossess(InPawn);
    if (IsValid(BotStateTreeComp) && IsValid(DefaultStateTree))
    {
        BotStateTreeComp->StartTree(DefaultStateTree);
    }
}
