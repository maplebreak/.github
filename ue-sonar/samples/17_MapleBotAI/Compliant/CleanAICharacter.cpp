// Category 17: MapleBot / AI — COMPLIANT AI Character with Minimal ASC Replication
#include "AbilitySystemComponent.h"

ACleanAICharacter::ACleanAICharacter()
{
    AbilitySystemComponent = CreateDefaultSubobject<UAbilitySystemComponent>(TEXT("AbilitySystemComponent"));
    AbilitySystemComponent->SetIsReplicated(true);
    AbilitySystemComponent->SetReplicationMode(EGameplayEffectReplicationMode::Minimal);
}
