// Category 10: GameMode, Net Security — NON-COMPLIANT Header (UE-LYRA-003 BLOCKER x2)
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"

UCLASS()
class ABadNetActor : public AActor
{
    GENERATED_BODY()

public:
    // VIOLATION(UE-LYRA-003 BLOCKER): Server RPC missing WithValidation
    UFUNCTION(Server, Reliable)
    void ServerUnvalidatedCheat(int32 Value);

    // VIOLATION(UE-LYRA-003 BLOCKER): Reliable NetMulticast risks disconnecting clients
    UFUNCTION(NetMulticast, Reliable)
    void MulticastReliableSpam();
};
