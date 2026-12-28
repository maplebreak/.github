// Category 09: Widgets & CommonUI — NON-COMPLIANT Business Widget
// Triggers: ARCH-BOUNDARY-008 (direct ASC access), UE-LYRA-007 (SetInputMode + raw UButton),
//           UE-LYRA-002 (P2 sync LoadSynchronous), UE-UI-001 (NativeTick gameplay state polling)
#include "CommonActivatableWidget.h"

void UBadSettingsModal::OpenModal(APlayerController* PC)
{
    // VIOLATION(UE-LYRA-007): Direct SetInputMode & raw UButton construction
    PC->SetInputMode(FInputModeUIOnly());
    UButton* RawBtn = NewObject<UButton>(this);
    (void)RawBtn;

    // VIOLATION(UE-LYRA-002 P2): Synchronous UI asset load
    BannerTextureSoft.LoadSynchronous();

    // VIOLATION(ARCH-BOUNDARY-008): Business widget directly reads ASC instead of MVVM ViewModel
    UAbilitySystemComponent* ASC = GetAbilitySystemComponent();
    (void)ASC;
}

// VIOLATION(UE-UI-001): Business widget polls pawn state in NativeTick
void UBadSettingsModal::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
    Super::NativeTick(MyGeometry, InDeltaTime);
    APawn* Pawn = GetOwningPlayerPawn();
    (void)Pawn;
}
