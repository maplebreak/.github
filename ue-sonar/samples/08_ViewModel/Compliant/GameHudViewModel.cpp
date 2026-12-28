// Category 08: MVVM ViewModel — COMPLIANT Reference
// Zero Widget pointers, zero Tick polling, event-driven FieldNotify, paired RemoveAll(this) cleanup.
#include "MVVMViewModelBase.h"

void UGameHudViewModel::InitializeFromState(UGameMatchStateComponent* MatchComp)
{
    if (!IsValid(MatchComp))
    {
        return;
    }
    MatchComp->OnScoreChanged.AddUObject(this, &UGameHudViewModel::HandleScoreChanged);
}

void UGameHudViewModel::DeinitializeFromState(UGameMatchStateComponent* MatchComp)
{
    if (IsValid(MatchComp))
    {
        MatchComp->OnScoreChanged.RemoveAll(this);
    }
}
