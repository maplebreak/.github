// Category 16: MapleInventory — NON-COMPLIANT Impure ItemFragment (triggers UE-INV-002)
#include "Engine/World.h"

void UBadEquipmentFragment::OnInspected(AActor* OwnerActor) const
{
    AGamePlayerCharacter* Hero = Cast<AGamePlayerCharacter>(OwnerActor);
    if (IsValid(Hero))
    {
        UWorld* World = Hero->GetWorld();
        if (IsValid(World))
        {
            World->SpawnActor<AActor>(VisualActorClass);
        }
    }
}
