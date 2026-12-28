// Category 12: Actor Pool, Notify Bus & Honest Tests — EXEMPT Netcode Test
// Pure GAS Tag Replication unit test (GasNetcode in filename) and <Project>.Rule.* match freeze tags
// are structurally exempt from UE-LYRA-010 combat-state cheat flagging.
#if WITH_DEV_AUTOMATION_TESTS

#include "Misc/AutomationTest.h"

BEGIN_DEFINE_SPEC(FGameGasNetcodeSpec, "Game.Netcode.TagReplication", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
END_DEFINE_SPEC(FGameGasNetcodeSpec)

void FGameGasNetcodeSpec::Define()
{
    It("Verifies UE 5.7 TagAndCountToAll replication API", [this]()
    {
        ASC->AddLooseGameplayTag(StateTag, 1, EGameplayTagReplicationState::TagAndCountToAll);
    });
}

#endif // WITH_DEV_AUTOMATION_TESTS
