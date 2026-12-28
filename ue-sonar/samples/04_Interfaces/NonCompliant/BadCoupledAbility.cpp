// Category 04: UInterface & L2/L3 DAG — NON-COMPLIANT GameplayAbility
// Triggers: UE-MAPLE-003 (concrete Character include), UE-MAPLE-001 (raw Cast<ICombat*>),
//           UE-IFACE-001 (hard Cast<AGameHeroCharacter> / AGamePlayerCameraManager)
#include "Character/GameHeroCharacter.h"

void UBadCoupledAbility::OnTargetHit(AActor* TargetActor, APlayerController* PC)
{
    // VIOLATION(UE-MAPLE-001): Raw Cast<ICombat*Interface> bypasses Blueprint implementations
    ICombatDamageableInterface* Dmg = Cast<ICombatDamageableInterface>(TargetActor);

    // VIOLATION(UE-IFACE-001): Hard-casting to concrete HeroCharacter & PlayerCameraManager in GA
    AGameHeroCharacter* Hero = Cast<AGameHeroCharacter>(TargetActor);
    AGamePlayerCameraManager* Cam = Cast<AGamePlayerCameraManager>(PC->PlayerCameraManager);
    (void)Dmg;
    (void)Hero;
    (void)Cam;
}
