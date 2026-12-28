// Category 12: Automation Tests — NON-COMPLIANT Test
// Triggers: UE-LYRA-010 (LooseTag cheat), UE-TEST-001 (double PIE hang),
//           UE-TEST-002 (CreateWorld missing CreateNewWorldContext),
//           UE-TEST-003 (NullRHI Texture->GetSizeX()),
//           UE-TEST-004 (missing #if WITH_DEV_AUTOMATION_TESTS guard)
#include "Misc/AutomationTest.h"

// VIOLATION(UE-TEST-004): Missing #if WITH_DEV_AUTOMATION_TESTS Shipping exclusion guard
BEGIN_DEFINE_SPEC(FBadCombatSpec, "Game.Combat.BadSpec", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
END_DEFINE_SPEC(FBadCombatSpec)

void FBadCombatSpec::Define()
{
    It("Demonstrates every test anti-pattern", [this]()
    {
        // VIOLATION(UE-TEST-001): Combining AutomationOpenMap + FStartPIECommand deadlocks PIE
        AutomationOpenMap(TEXT("/Game/Maps/Arena"));
        ADD_LATENT_AUTOMATION_COMMAND(FStartPIECommand(true));

        // VIOLATION(UE-TEST-002): Transient UWorld::CreateWorld without CreateNewWorldContext
        UWorld* LeakyWorld = UWorld::CreateWorld(EWorldType::Game, false);
        (void)LeakyWorld;

        // VIOLATION(UE-LYRA-010): Injects combat state via LooseGameplayTag cheat instead of real input/GE
        ASC->AddLooseGameplayTag(GameTags::State::CounterReady);

        // VIOLATION(UE-TEST-003): Texture->GetSizeX() returns 0 under -NullRHI
        const int32 Width = IconTexture->GetSizeX();
        TestTrue(TEXT("Width > 0"), Width > 0);
    });
}
