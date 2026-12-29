// Category 19: MapleFactions — COMPLIANT Faction & GenericTeamAgent Interface Reference
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "GenericTeamAgentInterface.h"
#include "Interfaces/FactionMemberInterface.h"
#include "CleanFactionMember.generated.h"

class UNinjaFactionComponent;

UCLASS()
class ACleanFactionMember : public ACharacter, public IFactionMemberInterface, public IGenericTeamAgentInterface
{
    GENERATED_BODY()

public:
    virtual UNinjaFactionComponent* GetFactionComponent_Implementation() const override
    {
        return FactionComponent;
    }

    virtual FGenericTeamId GetGenericTeamId() const override
    {
        return TeamId;
    }

    virtual void BeginPlay() override;

private:
    UPROPERTY(VisibleAnywhere)
    TObjectPtr<UNinjaFactionComponent> FactionComponent;

    FGenericTeamId TeamId = FGenericTeamId(1);
};
