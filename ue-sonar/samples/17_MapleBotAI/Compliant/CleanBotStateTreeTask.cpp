// Category 17: MapleBot / AI — COMPLIANT StateTree Task using narrow interface
#include "Interfaces/BotSetupProviderInterface.h"

void FCleanBotStateTreeTask::EnterState(AActor* AgentActor) const
{
    if (IsValid(AgentActor) && AgentActor->Implements<UBotSetupProviderInterface>())
    {
        IBotSetupProviderInterface::Execute_GetBotSetupData(AgentActor);
    }
}
