// Category 17: MapleBot / AI — NON-COMPLIANT AI Character with Mixed ASC (triggers UE-AI-002)
#include "AbilitySystemComponent.h"

ABadAICharacter::ABadAICharacter()
{
    AbilitySystemComponent = CreateDefaultSubobject<UAbilitySystemComponent>(TEXT("AbilitySystemComponent"));
    AbilitySystemComponent->SetIsReplicated(true);
    AbilitySystemComponent->SetReplicationMode(EGameplayEffectReplicationMode::Mixed);
}
