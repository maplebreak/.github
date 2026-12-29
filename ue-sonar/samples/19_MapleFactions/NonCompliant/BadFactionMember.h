// Category 19: MapleFactions — NON-COMPLIANT Missing Interface Overrides (triggers UE-FACTION-001, UE-FACTION-003)
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "GenericTeamAgentInterface.h"
#include "Interfaces/FactionMemberInterface.h"
#include "BadFactionMember.generated.h"

class UNinjaFactionComponent;

UCLASS()
class ABadFactionMember : public ACharacter, public IFactionMemberInterface, public IGenericTeamAgentInterface
{
    GENERATED_BODY()

public:
    virtual void BeginPlay() override;

private:
    UPROPERTY(VisibleAnywhere)
    TObjectPtr<UNinjaFactionComponent> FactionComponent;
};
