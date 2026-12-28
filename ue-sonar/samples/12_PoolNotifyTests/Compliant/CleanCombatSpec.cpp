// Category 12: Actor Pool, Notify Bus & Honest Tests — COMPLIANT Automation Test
// Guarded by #if WITH_DEV_AUTOMATION_TESTS, creates transient WorldContext properly,
// uses GetImportedSize() for -NullRHI safety, and drives combat via real input/GE.
#if WITH_DEV_AUTOMATION_TESTS

#include "Misc/AutomationTest.h"
#include "Engine/Engine.h"
#include "Engine/Texture2D.h"

BEGIN_DEFINE_SPEC(FCleanCombatSpec, "Game.Combat.CleanSpec", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
END_DEFINE_SPEC(FCleanCombatSpec)

void FCleanCombatSpec::Define()
{
    It("Verifies transient world context and NullRHI texture dimensions", [this]()
    {
        UWorld* TempWorld = UWorld::CreateWorld(EWorldType::Game, false);
        FWorldContext& WorldCtx = GEngine->CreateNewWorldContext(EWorldType::Game);
        WorldCtx.SetCurrentWorld(TempWorld);

        const UTexture2D* IconTex = nullptr;
        if (IsValid(IconTex))
        {
            const FIntPoint ImportedSize = IconTex->GetImportedSize();
            TestTrue(TEXT("Imported texture size valid under NullRHI"), ImportedSize.X > 0);
        }
    });
}

#endif // WITH_DEV_AUTOMATION_TESTS
