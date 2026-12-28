// Category 08: MVVM ViewModel — NON-COMPLIANT Source
// Triggers: UE-VM-001 (ViewModel holding UUserWidget), UE-VM-002 (Tick polling),
//           UE-VM-003 (AddUObject without RemoveAll/RemoveDynamic cleanup)
#include "MVVMViewModelBase.h"

void UBadHudViewModel::BindUnsafe(UUserWidget* OwningWidget, UGameMatchStateComponent* MatchComp)
{
    // VIOLATION(UE-VM-001): ViewModel directly holds/mutates UUserWidget
    CachedWidget = OwningWidget;

    // VIOLATION(UE-VM-003): Subscribes delegate without paired RemoveAll(this) teardown
    MatchComp->OnScoreChanged.AddUObject(this, &UBadHudViewModel::HandleScoreChanged);
}

// VIOLATION(UE-VM-002): ViewModel polls via Tick() instead of event-driven FieldNotify
void UBadHudViewModel::Tick(float DeltaTime)
{
    (void)DeltaTime;
}
